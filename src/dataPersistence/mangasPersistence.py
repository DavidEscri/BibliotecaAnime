"""
La biblioteca de manga: obras, sitios en los que están, por dónde vas y su puente con el anime.

La obra es nuestra y cada sitio es solo un vínculo suyo. El progreso, los estados y la
nota cuelgan de la obra y del número de capítulo, así que un sitio que cae, cambia de
direcciones o pierde capítulos no los toca.

Se escribe desde el hilo de Tk, como el resto de la biblioteca: varios métodos leen antes
de escribir y cuentan con que nadie escriba entre medias.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "DataPersistence"
__module__ = "mangasPersistence.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import os
import sqlite3
from dataclasses import replace
from datetime import timedelta
from sqlite3 import Connection
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from APIs.common.manga_models import ExternalIds, MangaFormat, MangaInfo, MangaProviderId, PublicationStatus
from APIs.common.manga_rules import ChapterEntry, Verdict, chapter_order
from APIs.common.models import AnimeProviderId
from dataPersistence.chapter_set import ChapterSet
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import (REJECTED, USER, ChapterProgress, LatestField, Link, MangaField, MangaLinkField, MangaRecord,
                                           MediaLink, MediaLinkField, ProgressField, ProviderStateField, TableField,
                                           dump_chapters, dump_json, load_chapters, load_json, now, to_enum, to_value)
from utils.db.sqlite import ServiceDB, TableSchema
from utils.utils import get_resource_path


# ---------------------------------------------------------------------------
# Escritura de sentencias
# ---------------------------------------------------------------------------
_Statement = Tuple[str, tuple]


def _upsert(table: str, values: Dict[TableField, Any], keys: Sequence[TableField] = (),
            keep_if_null: Sequence[TableField] = ()) -> _Statement:
    """Inserta una fila o, si ya existe, actualiza las columnas que se dan.

    :param keys: Columnas de la clave primaria; vacío para insertar sin más.
    :param keep_if_null: Columnas que conservan lo que tenían si ahora llegan vacías.
    """
    columns = [column.column for column in values]
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    if keys:
        changes = [f"{c.column} = COALESCE(excluded.{c.column}, {c.column})" if c in keep_if_null
                   else f"{c.column} = excluded.{c.column}" for c in values if c not in keys]
        sql += f" ON CONFLICT({', '.join(key.column for key in keys)}) DO UPDATE SET {', '.join(changes)}"
    return sql, tuple(values.values())


# ---------------------------------------------------------------------------
# Capa de persistencia
# ---------------------------------------------------------------------------
class MangasPersistence(ServiceDB):
    """Lectura y escritura de DB_Mangas.db. Ningún método lanza.

    Si la base de datos no se puede usar, available vale False: las lecturas salen
    vacías y las escrituras devuelven False. No crea nada hasta start().

    Usa el modo WAL y mantiene una conexión abierta hasta close(). Sin eso, guardar la
    página cada pocos segundos costaría más de 100 ms en un disco mecánico: un tirón al leer.
    """
    DB_NAME        = "DB_Mangas.db"
    TABLE_MANGAS   = "MANGAS"
    TABLE_LINKS    = "MANGA_LINKS"
    TABLE_PROGRESS = "CHAPTER_PROGRESS"
    TABLE_LATEST   = "LATEST_SEEN"
    TABLE_MEDIA    = "MEDIA_LINKS"
    TABLE_STATE    = "PROVIDER_STATE"

    #: Tiempo que se recuerda lo visto en una portada.
    LATEST_KEPT = timedelta(days=3)
    #: Tiempo tras el que un «no tiene pareja» deja de valer: hay adaptaciones que se anuncian después.
    NO_MATCH_KEPT = timedelta(days=30)

    # Las claves primarias compuestas son las que impiden el mismo vínculo dos veces.
    SCHEMA: List[TableSchema] = [
        TableSchema(TABLE_MANGAS, [f.value for f in MangaField], "id AUTOINCREMENT",
                    {f.column: 0 for f in (MangaField.RESUME_HIDDEN, MangaField.IS_FAVOURITE, MangaField.IS_WATCHING,
                                           MangaField.IS_FINISHED, MangaField.IS_PENDING, MangaField.IS_ADULT)}),
        TableSchema(TABLE_LINKS, [f.value for f in MangaLinkField], "provider_id, manga_id"),
        TableSchema(TABLE_PROGRESS, [f.value for f in ProgressField], "work_id, chapter_key"),
        TableSchema(TABLE_LATEST, [f.value for f in LatestField], "provider_id, manga_id"),
        TableSchema(TABLE_MEDIA, [f.value for f in MediaLinkField], "anime_provider_id, anime_id, target"),
        TableSchema(TABLE_STATE, [f.value for f in ProviderStateField], "provider_id"),
    ]

    def __init__(self):
        self.available: bool = False
        self.path_db: Optional[str] = None
        self.__anchor: Optional[Connection] = None
        self.__wal: bool = False
        try:
            self.path_db = get_resource_path(f"resources/DB/{self.DB_NAME}")
            super().__init__(self.path_db)
        except Exception as e:
            print(f"Error al iniciar la base de datos {self.DB_NAME}: {e}")

    def start(self) -> bool:
        """Crea o alinea la base de datos. Hasta que se llama, el fichero no existe.

        :return: True si se puede usar.
        """
        self.close()
        try:
            if getattr(self, "_db", None) is None:
                print(f"La base de datos {self.DB_NAME} no está accesible")
                return False
            print(f"Validando la integridad de {self.DB_NAME}")
            # Sin fichero no hay nada que copiar antes de crear las tablas.
            self.available = self.validate_schema(self.SCHEMA, backup=os.path.isfile(self.path_db))
            if not self.available:
                print(f"Aviso: {self.DB_NAME} no concuerda con el esquema declarado; no se usará para no estropearla")
                return False
            # Al cerrarse la última conexión, SQLite vuelca el WAL y espera al disco. Con ésta abierta, ninguna es la última.
            self.__anchor = sqlite3.connect(self.path_db, check_same_thread=False)
            self.__wal = self.__anchor.execute("PRAGMA journal_mode = WAL").fetchone()[0] == "wal"
            # Hasta que no lee algo, SQLite no la cuenta como abierta.
            self.__anchor.execute("SELECT name FROM sqlite_master").fetchall()
        except Exception as e:
            print(f"Error al empezar la base de datos {self.DB_NAME}: {e}")
        return self.available

    def close(self) -> None:
        """Junta lo pendiente en DB_Mangas.db y la suelta. Si la aplicación muere sin llamarla, no se pierde nada:
        queda en el fichero -wal de al lado y se recoge en el siguiente start().
        """
        self.available = False
        if self.__anchor is not None:
            self.__anchor.close()
            self.__anchor = None

    # ------------------------------------------------------------------
    # Acceso a la BD
    # ------------------------------------------------------------------
    def __query(self, table: str, columns: Sequence[TableField], where: str = "", params: tuple = ()) -> List[Dict[str, Any]]:
        """Lee columnas concretas de una tabla.

        :param where: Resto de la sentencia, desde WHERE u ORDER BY.
        :return: Filas por nombre de columna; vacío si falla.
        """
        if not self.available:
            return []
        names = [column.column for column in columns]
        found, rows = self._db.query_sql(f"SELECT {', '.join(names)} FROM {table} {where}", params, names)
        return rows if found else []

    def __records(self, where: str = "", params: tuple = ()) -> List[MangaRecord]:
        """Lee obras con el sitio exacto de su último capítulo abierto, en una sola consulta.

        :param where: Resto de la sentencia; las columnas de MANGAS van con el prefijo «m.».
        """
        if not self.available:
            return []
        own = [f"m.{f.column}" for f in MangaField]
        progress = [f"p.{f.column}" for f in ProgressField]
        sql = (f"SELECT {', '.join(own + progress)} FROM {self.TABLE_MANGAS} m LEFT JOIN {self.TABLE_PROGRESS} p "
               f"ON p.work_id = m.id AND p.chapter_key = m.last_read_key {where}")
        found, rows = self._db.query_sql(sql, params, own + progress)
        records = []
        for row in rows if found else []:
            record = MangaRecord.from_db_dict({name[2:]: row[name] for name in own})
            position = {name[2:]: row[name] for name in progress}
            if position[ProgressField.CHAPTER_KEY.column] is not None:
                record.position = ChapterProgress.from_db_dict(position)
            records.append(record)
        return records

    def __run(self, statements: List[_Statement], durable: bool = True) -> bool:
        """Escribe todo o nada.

        :param durable: False para lo que se guarda a menudo y no merece esperar al disco.
        """
        if not self.available:
            print(f"No se ha guardado: {self.DB_NAME} no está disponible")
            return False
        return self._db.run_transaction(statements, durable or not self.__wal)

    def __update_statement(self, work_id: int, values: Dict[MangaField, Any]) -> _Statement:
        values = {**values, MangaField.UPDATED_AT: now()}
        return (f"UPDATE {self.TABLE_MANGAS} SET {', '.join(f'{column.column} = ?' for column in values)} WHERE id = ?",
                (*values.values(), work_id))

    def __update(self, work_id: int, values: Dict[MangaField, Any]) -> bool:
        """Cambia columnas de una obra.

        :return: False si la obra no existe: el UPDATE daría por bueno no tocar ninguna fila.
        """
        return self.__exists(work_id) and self.__run([self.__update_statement(work_id, values)])

    def __exists(self, work_id: int) -> bool:
        return bool(self.__query(self.TABLE_MANGAS, [MangaField.ID], "WHERE id = ?", (work_id,)))

    # ------------------------------------------------------------------
    # Obras: consulta
    # ------------------------------------------------------------------
    def get_work(self, work_id: int) -> Optional[MangaRecord]:
        """:return: La obra, o None si no existe."""
        return next(iter(self.__records("WHERE m.id = ?", (work_id,))), None)

    def get_all(self) -> List[MangaRecord]:
        """:return: Todas las obras, también las que se han empezado sin guardarlas en ninguna sección."""
        return self.__records("ORDER BY m.id")

    def get_by_status(self, status: LibraryStatus) -> List[MangaRecord]:
        """:return: Las obras de una sección, en el orden en que entraron en la biblioteca."""
        return self.__records(f"WHERE m.{status.value} = 1 ORDER BY m.id")

    def get_recently_read(self, limit: int) -> List[MangaRecord]:
        """:return: Las últimas que se han abierto, la más reciente primero, sin las que se han quitado de «Retomar»."""
        return self.__records("WHERE m.last_read_at IS NOT NULL AND COALESCE(m.resume_hidden, 0) = 0 "
                              "ORDER BY m.last_read_at DESC LIMIT ?", (limit,))

    def find_by_link(self, provider_id: MangaProviderId, manga_id: str) -> Optional[int]:
        """:return: La obra a la que pertenece un id de un sitio, o None."""
        rows = self.__query(self.TABLE_LINKS, [MangaLinkField.WORK_ID], "WHERE provider_id = ? AND manga_id = ?",
                            (provider_id.value, manga_id))
        return rows[0][MangaLinkField.WORK_ID.column] if rows else None

    def find_by_external_ids(self, ids: ExternalIds) -> Optional[int]:
        """:return: La obra que lleva alguno de esos identificadores, o None."""
        known = [(column, value) for column, value in (("anilist_id", ids.anilist), ("mal_id", ids.mal),
                                                       ("mangaupdates_id", ids.mangaupdates)) if value]
        if not known:
            return None
        rows = self.__query(self.TABLE_MANGAS, [MangaField.ID],
                            f"WHERE {' OR '.join(f'{column} = ?' for column, _ in known)} ORDER BY id",
                            tuple(value for _, value in known))
        return rows[0][MangaField.ID.column] if rows else None

    # ------------------------------------------------------------------
    # Obras: alta y cambios
    # ------------------------------------------------------------------
    def create_work(self, info: MangaInfo, links: Sequence[Link] = ()) -> Optional[int]:
        """Da de alta una obra sin estado, con sus vínculos. Si ya está, no crea otra: le suma los que falten.

        Solo la reconoce por vínculo o por identificador externo. Compararla por
        título con toda la biblioteca es cosa de quien llama.

        :param info: Ficha de la que salen sus datos, sellada con su proveedor.
        :param links: Vínculos conocidos; si no hay, el de info.
        :return: Identificador de la obra, nueva o la que ya había; None si no se ha podido guardar.
        """
        by_provider: Dict[MangaProviderId, Link] = {}
        for link in links or ([Link.from_info(info)] if info.provider_id is not None else []):
            by_provider.setdefault(link.provider_id, link)
        if not by_provider:
            print(f"No se puede guardar {info.title!r}: no se sabe en qué sitio está")
            return None

        owners = (self.find_by_link(link.provider_id, link.manga_id) for link in by_provider.values())
        work_id = next((owner for owner in owners if owner is not None), None)
        if work_id is None:
            twin = self.get_work(self.find_by_external_ids(info.external_ids) or 0)
            if twin is not None and not any(link.manga_id in twin.rejected_links.get(link.provider_id, [])
                                            for link in by_provider.values()):
                work_id = twin.id
        if work_id is not None:
            for link in by_provider.values():
                self.save_link(work_id, link)
            return work_id

        record = MangaRecord.from_manga_info(info)
        record.created_at = record.updated_at = now()
        # La fila nueva es la de id más alto: AUTOINCREMENT no reutiliza ninguno.
        statements = [_upsert(self.TABLE_MANGAS, record.to_db_dict())]
        statements += [_upsert(self.TABLE_LINKS, link.to_db_dict(None)) for link in by_provider.values()]
        statements.append((f"UPDATE {self.TABLE_LINKS} SET work_id = (SELECT MAX(id) FROM {self.TABLE_MANGAS}) "
                           f"WHERE work_id IS NULL", ()))
        if not self.__run(statements):
            return None
        first = next(iter(by_provider.values()))
        return self.find_by_link(first.provider_id, first.manga_id)

    def fill_details(self, work_id: int, info: MangaInfo) -> bool:
        """Completa los datos de una obra que estuvieran vacíos. No cambia ninguno que ya tuviera.

        :param info: Ficha de la misma obra en cualquiera de sus sitios.
        """
        record = self.get_work(work_id)
        if record is None:
            return False
        current, offered = record.to_db_dict(), MangaRecord.from_manga_info(info).to_db_dict()
        wanted = (MangaField.TITLE, MangaField.ALT_TITLES, MangaField.COVER_URL, MangaField.WEB_URL, MangaField.SYNOPSIS,
                  MangaField.GENRES, MangaField.AUTHORS, MangaField.ARTISTS, MangaField.FORMAT, MangaField.YEAR,
                  MangaField.MAIN_PROVIDER_ID)
        missing = {column: offered[column] for column in wanted
                   if current[column] in (None, "", "[]") and offered[column] not in (None, "", "[]")}
        return not missing or self.__run([self.__update_statement(work_id, missing)])

    def save_external_ids(self, work_id: int, ids: ExternalIds) -> bool:
        """Anota los identificadores de una obra en otros catálogos y que se han buscado hoy.

        :param ids: Los que se conozcan; los demás se quedan como estaban. Vacío si no se han encontrado.
        :return: False si no existe, o si alguno es ya de otra obra: entonces solo se anota la fecha.
        """
        checked = {MangaField.IDS_CHECKED_AT: now()}
        owner = self.find_by_external_ids(ids)
        if owner not in (None, work_id):
            print(f"Los identificadores de la obra {work_id} son los de la {owner}: no se guardan")
            self.__update(work_id, checked)
            return False
        known = {column: value for column, value in ((MangaField.ANILIST_ID, ids.anilist), (MangaField.MAL_ID, ids.mal),
                                                     (MangaField.MANGAUPDATES_ID, ids.mangaupdates)) if value}
        return self.__update(work_id, {**known, **checked})

    def save_anilist_status(self, work_id: int, status: Optional[PublicationStatus]) -> bool:
        """Anota si AniList dice que ha acabado, y que se le ha preguntado hoy. No es el veredicto: es un voto."""
        return self.__update(work_id, {MangaField.ANILIST_STATUS: to_value(status), MangaField.ANILIST_CHECKED_AT: now()})

    def merge_works(self, work_id: int, absorbed_id: int) -> bool:
        """Junta en una dos filas que resultan ser la misma obra, sin perder nada de lo leído en ninguna.

        De los capítulos abiertos en las dos vale el sitio más reciente; de la sección y la
        nota, las de la que se queda, si las tiene. Después hay que rehacer la unión de
        capítulos con save_union().

        :param work_id: La que se queda.
        :param absorbed_id: La que desaparece.
        """
        kept, absorbed = self.get_work(work_id), self.get_work(absorbed_id)
        if kept is None or absorbed is None or work_id == absorbed_id:
            return False
        sites = {link.provider_id for link in self.get_links(work_id)}
        statements: List[_Statement] = []
        for link in self.get_links(absorbed_id):
            if link.provider_id in sites:
                # Un sitio solo puede servir la obra una vez: se queda la ficha que ya estaba.
                statements.append((f"DELETE FROM {self.TABLE_LINKS} WHERE provider_id = ? AND manga_id = ?",
                                   (link.provider_id.value, link.manga_id)))
            sites.add(link.provider_id)
        statements.append((f"UPDATE {self.TABLE_LINKS} SET work_id = ? WHERE work_id = ?", (work_id, absorbed_id)))

        own, other = self.get_progress(work_id), self.get_progress(absorbed_id)
        for key, progress in other.items():
            is_newer = key not in own or (progress.updated_at or "") > (own[key].updated_at or "")
            loser = work_id if is_newer else absorbed_id
            if key in own:
                statements.append((f"DELETE FROM {self.TABLE_PROGRESS} WHERE work_id = ? AND chapter_key = ?", (loser, key)))
        statements.append((f"UPDATE {self.TABLE_PROGRESS} SET work_id = ? WHERE work_id = ?", (work_id, absorbed_id)))

        kept.read.add(absorbed.read)
        latest = max((kept, absorbed), key=lambda record: record.last_read_at or "")
        current, offered, last = kept.to_db_dict(), absorbed.to_db_dict(), latest.to_db_dict()
        values = {column: last[column] for column in (MangaField.LAST_READ_KEY, MangaField.LAST_READ_AT, MangaField.RESUME_HIDDEN)}
        values[MangaField.READ_CHAPTERS] = current[MangaField.READ_CHAPTERS]
        values[MangaField.IS_FAVOURITE] = int(kept.is_favourite or absorbed.is_favourite)
        # Solo si lo eran las dos: la que ya se veía no puede desaparecer por juntarla.
        values[MangaField.IS_ADULT] = int(kept.is_adult and absorbed.is_adult)
        if kept.library_status is None:
            values.update({column: offered[column] for column in (MangaField.IS_WATCHING, MangaField.IS_FINISHED, MangaField.IS_PENDING,
                                                                  MangaField.FINISHED_BY)})
        for column in (MangaField.RATING, MangaField.ANILIST_ID, MangaField.MAL_ID, MangaField.MANGAUPDATES_ID, MangaField.SEEN_UNTIL):
            if current[column] is None and offered[column] is not None:
                values[column] = offered[column]
        # Lo que se descartó en una puede ser lo que se acaba de juntar.
        values[MangaField.REJECTED_LINKS] = dump_json({provider_id.value: ids for provider_id, ids in {
            **absorbed.rejected_links, **kept.rejected_links}.items() if provider_id not in sites})
        statements.append(self.__update_statement(work_id, values))
        statements.append((f"UPDATE {self.TABLE_MEDIA} SET work_id = ? WHERE work_id = ?", (work_id, absorbed_id)))
        statements.append((f"DELETE FROM {self.TABLE_MANGAS} WHERE id = ?", (absorbed_id,)))
        return self.__run(statements)

    def set_status(self, work_id: int, status: LibraryStatus, value: bool, by: str = USER) -> bool:
        """Activa o desactiva un estado, con las mismas reglas que en el anime.

        «Leyendo», «Finalizado» y «Pendiente» se excluyen; dejar de estar finalizada
        la pasa a pendiente. Favorito va por libre.

        :param by: USER o APP, para no deshacer después lo que decidió el usuario.
        :return: False si la obra no existe.
        """
        record = self.get_work(work_id)
        if record is None:
            return False
        if status is LibraryStatus.FAVOURITE:
            return self.__update(work_id, {MangaField.IS_FAVOURITE: int(value)})
        if value and record.library_status is status and by != USER:
            return True
        if value:
            current: Optional[LibraryStatus] = status
        elif record.library_status is not status:
            return True
        else:
            current = LibraryStatus.PENDING if status is LibraryStatus.FINISHED else None
        return self.__update(work_id, self.__exclusive(current, by))

    @staticmethod
    def __exclusive(status: Optional[LibraryStatus], by: str) -> Dict[MangaField, Any]:
        """:return: Las columnas que dejan la obra en una sola de las tres secciones, o en ninguna."""
        return {MangaField.IS_WATCHING: int(status is LibraryStatus.WATCHING),
                MangaField.IS_FINISHED: int(status is LibraryStatus.FINISHED),
                MangaField.IS_PENDING:  int(status is LibraryStatus.PENDING),
                MangaField.FINISHED_BY: by if status is LibraryStatus.FINISHED else None}

    def undo_auto_finish(self, work_id: int, previous: Optional[LibraryStatus]) -> bool:
        """Deshace que la aplicación diera la obra por terminada y anota con qué número se rechazó.

        :param previous: Sección en la que estaba antes, o None.
        """
        record = self.get_work(work_id)
        return record is not None and self.__update(work_id, {
            **self.__exclusive(previous, USER), MangaField.AUTO_FINISH_DECLINED: record.chapters.last_number()})

    def set_rating(self, work_id: int, rating: Optional[int]) -> bool:
        """Guarda la calificación personal, o la borra con None.

        :param rating: De 0 a MangaRecord.RATING_MAX.
        :return: False si la obra no existe o el valor está fuera de escala.
        """
        if rating is not None and not 0 <= rating <= MangaRecord.RATING_MAX:
            print(f"Calificación fuera de escala para la obra {work_id}: {rating}")
            return False
        return self.__update(work_id, {MangaField.RATING: rating})

    def set_resume_hidden(self, work_id: int, hidden: bool) -> bool:
        """Quita una obra de «Retomar» sin borrar su progreso. Vuelve sola al leer otra vez."""
        return self.__update(work_id, {MangaField.RESUME_HIDDEN: int(hidden)})

    def save_volumes(self, work_id: int, volumes: Dict[str, List[List[int]]]) -> bool:
        """:param volumes: Rangos de capítulos de cada tomo: {"10": [[48, 49]]}."""
        return self.__update(work_id, {MangaField.VOLUMES: dump_json(volumes)})

    def save_union(self, work_id: int, entries: List[ChapterEntry], verdict: Verdict) -> bool:
        """Guarda qué capítulos existen entre todos los sitios y si la obra ha acabado.

        :param entries: Resultado de merge_chapters(). Vacío no borra los que hubiera.
        :param verdict: Resultado de publication_verdict().
        """
        values = {MangaField.PUBLICATION_STATUS:      to_value(verdict.status),
                  MangaField.PUBLICATION_CHECKED_AT:  now(),
                  MangaField.PUBLICATION_REOPENED_AT: verdict.reopened_at,
                  MangaField.FINAL_CHAPTER:           verdict.final_number}
        if entries:
            chapters = ChapterSet(entry.key for entry in entries)
            values[MangaField.CHAPTER_RANGES] = dump_json(chapters.to_json_value())
            values[MangaField.LAST_CHAPTER_KEY] = chapters.last_key()
        return self.__update(work_id, values)

    def mark_seen(self, work_id: int) -> bool:
        """Anota que se ha visto la ficha: lo que hay hoy deja de ser nuevo."""
        return self.__exists(work_id) and self.__run([(
            f"UPDATE {self.TABLE_MANGAS} SET seen_until = last_chapter_key WHERE id = ?", (work_id,))])

    # ------------------------------------------------------------------
    # Vínculos con los sitios
    # ------------------------------------------------------------------
    def get_links(self, work_id: int) -> List[Link]:
        """:return: Los vínculos de una obra con todos sus capítulos, por orden de preferencia de los sitios."""
        rows = self.__query(self.TABLE_LINKS, list(MangaLinkField), "WHERE work_id = ?", (work_id,))
        return self.__sorted_links(map(Link.from_db_dict, rows))

    def get_links_by_work(self) -> Dict[int, List[Link]]:
        """:return: Los vínculos de toda la biblioteca, sin capítulos: para saber qué mirar o reconocer una obra."""
        columns = [column for column in MangaLinkField if column is not MangaLinkField.CHAPTERS]
        by_work: Dict[int, List[Optional[Link]]] = {}
        for row in self.__query(self.TABLE_LINKS, columns):
            by_work.setdefault(row[MangaLinkField.WORK_ID.column], []).append(Link.from_db_dict(row))
        return {work_id: self.__sorted_links(links) for work_id, links in by_work.items()}

    @staticmethod
    def __sorted_links(links: Iterable[Optional[Link]]) -> List[Link]:
        """:return: Los vínculos en el orden de MangaProviderId, sin los de proveedores retirados."""
        order = list(MangaProviderId)
        return sorted((link for link in links if link is not None), key=lambda link: order.index(link.provider_id))

    def save_link(self, work_id: int, link: Link) -> bool:
        """Añade un sitio a una obra o pone al día el que ya tenía. El progreso no se toca.

        Lo que llega vacío no borra lo guardado, capítulos incluidos. Un vínculo del
        usuario sigue siendo suyo aunque lo actualice la aplicación.

        :return: False si es de otra obra, si la obra ya está en ese sitio con otro id, o si el usuario dijo que no
            es la misma y no es él quien lo guarda.
        """
        record = self.get_work(work_id)
        if record is None:
            return False
        key = (link.provider_id.value, link.manga_id)
        values = link.to_db_dict(work_id)
        for row in self.__query(self.TABLE_LINKS, [MangaLinkField.WORK_ID, MangaLinkField.PROVIDER_ID,
                                                   MangaLinkField.MANGA_ID, MangaLinkField.ORIGIN],
                                "WHERE work_id = ? AND provider_id = ? OR provider_id = ? AND manga_id = ?",
                                (work_id, key[0], *key)):
            if (row["work_id"], row["provider_id"], row["manga_id"]) != (work_id, *key):
                print(f"No se vincula {key} a la obra {work_id}: "
                      + (f"es de la {row['work_id']}" if row["work_id"] != work_id else f"en ese sitio es {row['manga_id']}"))
                return False
            if row["origin"] == USER:
                values[MangaLinkField.ORIGIN] = USER
        rejected = record.rejected_links.get(link.provider_id, [])
        if link.manga_id in rejected and link.origin != USER:
            return False

        statements = [_upsert(self.TABLE_LINKS, values, (MangaLinkField.PROVIDER_ID, MangaLinkField.MANGA_ID), list(values))]
        if link.provider_id in record.not_found_in or link.manga_id in rejected:
            record.not_found_in.pop(link.provider_id, None)
            if link.manga_id in rejected:
                rejected.remove(link.manga_id)
            current = record.to_db_dict()
            statements.append(self.__update_statement(work_id, {
                column: current[column] for column in (MangaField.NOT_FOUND_IN, MangaField.REJECTED_LINKS)}))
        return self.__run(statements)

    def mark_checked(self, provider_id: MangaProviderId, manga_id: str) -> bool:
        """Anota que se acaba de mirar un vínculo y seguía igual. No espera al disco: perderlo solo cuesta otra petición."""
        return self.__run([(f"UPDATE {self.TABLE_LINKS} SET checked_at = ? WHERE provider_id = ? AND manga_id = ?",
                            (now(), provider_id.value, manga_id))], durable=False)

    def relocate_link(self, provider_id: MangaProviderId, old_id: str, new_id: str) -> bool:
        """Cambia el id de una obra en un sitio que los ha renombrado. El progreso no se entera.

        :return: False si el antiguo no existe o el nuevo ya es de un vínculo.
        """
        if self.find_by_link(provider_id, old_id) is None:
            return False
        if old_id != new_id and self.find_by_link(provider_id, new_id) is not None:
            print(f"No se cambia {old_id} por {new_id} en {provider_id.value}: ya está en uso")
            return False
        return self.__run([(f"UPDATE {self.TABLE_LINKS} SET manga_id = ? WHERE provider_id = ? AND manga_id = ?",
                            (new_id, provider_id.value, old_id))])

    def remove_link(self, provider_id: MangaProviderId, manga_id: str) -> bool:
        """Separa un sitio de su obra porque no es la misma, y lo recuerda para no volver a juntarlos solo.

        Después hay que rehacer la unión de capítulos con save_union().

        :return: False si no existe o es el único que tiene la obra, que se quedaría sin forma de leerse.
        """
        work_id = self.find_by_link(provider_id, manga_id)
        record = self.get_work(work_id) if work_id is not None else None
        if record is None:
            return False
        others = [link for link in self.get_links(work_id) if (link.provider_id, link.manga_id) != (provider_id, manga_id)]
        if not others:
            print(f"No se separa {manga_id} de la obra {work_id}: es el único sitio que tiene")
            return False
        record.rejected_links.setdefault(provider_id, []).append(manga_id)
        if record.main_provider_id is provider_id:
            record.main_provider_id = others[0].provider_id
        current = record.to_db_dict()
        return self.__run([
            (f"DELETE FROM {self.TABLE_LINKS} WHERE provider_id = ? AND manga_id = ?", (provider_id.value, manga_id)),
            self.__update_statement(work_id, {column: current[column] for column in
                                              (MangaField.REJECTED_LINKS, MangaField.MAIN_PROVIDER_ID)})])

    def reject_link(self, work_id: int, provider_id: MangaProviderId, manga_id: str) -> bool:
        """Recuerda que lo que hay en un sitio no es esta obra, aunque se parezca, para no volver a preguntarlo."""
        record = self.get_work(work_id)
        if record is None:
            return False
        rejected = record.rejected_links.setdefault(provider_id, [])
        if manga_id in rejected:
            return True
        rejected.append(manga_id)
        return self.__update(work_id, {MangaField.REJECTED_LINKS: record.to_db_dict()[MangaField.REJECTED_LINKS]})

    def mark_not_found(self, work_id: int, provider_id: MangaProviderId) -> bool:
        """Anota que hoy se ha buscado la obra en un sitio y no la tiene."""
        record = self.get_work(work_id)
        if record is None:
            return False
        record.not_found_in[provider_id] = now()
        return self.__update(work_id, {MangaField.NOT_FOUND_IN: record.to_db_dict()[MangaField.NOT_FOUND_IN]})

    # ------------------------------------------------------------------
    # Progreso
    # ------------------------------------------------------------------
    def get_progress(self, work_id: int) -> Dict[str, ChapterProgress]:
        """:return: El sitio de cada capítulo que se ha abierto de una obra, por su clave."""
        rows = self.__query(self.TABLE_PROGRESS, list(ProgressField), "WHERE work_id = ?", (work_id,))
        return {row[ProgressField.CHAPTER_KEY.column]: ChapterProgress.from_db_dict(row) for row in rows}

    def save_position(self, work_id: int, progress: ChapterProgress) -> bool:
        """Guarda por dónde va un capítulo y que es el último que se ha abierto. No lo marca como leído.

        Pensada para llamarla cada pocos segundos: no espera al disco.

        :param progress: Sitio exacto; sus fechas se ignoran.
        :return: False si la obra no existe.
        """
        return self.__exists(work_id) and self.__run([
            self.__progress_statement(work_id, progress, finished=False),
            self.__update_statement(work_id, self.__opened(progress))], durable=False)

    def finish_chapter(self, work_id: int, progress: ChapterProgress) -> bool:
        """Marca como leído un capítulo, y solo ese, al llegar a su final. No cambia la obra de sección.

        :param progress: Sitio en el que se ha quedado; sus fechas se ignoran.
        :return: False si la obra no existe.
        """
        record = self.get_work(work_id)
        if record is None:
            return False
        record.read.add([progress.chapter_key])
        return self.__run([
            self.__progress_statement(work_id, progress, finished=True),
            self.__update_statement(work_id, {**self.__opened(progress), **self.__read_column(record.read)})])

    def set_read(self, work_id: int, keys: Iterable[str], read: bool) -> Optional[List[str]]:
        """Marca o desmarca capítulos a mano. No cambia cuál fue el último que se abrió.

        Deshacer es llamarla otra vez con lo que devuelve y el valor contrario.

        :param keys: Capítulos; para «hasta aquí», todos los anteriores también.
        :return: Los que han cambiado de verdad, en orden; None si no se ha podido guardar.
        """
        record = self.get_work(work_id)
        if record is None:
            return None
        changed = sorted({key for key in keys if (key in record.read) is not read}, key=chapter_order)
        if not changed:
            return []
        statements: List[_Statement] = []
        if read:
            record.read.add(changed)
        else:
            record.read.discard(changed)
            # Su sitio es el final del capítulo: sin borrarlo, parecería que se dejó a medias en la última página.
            finished = {key for key, progress in self.get_progress(work_id).items() if progress.finished_at}
            statements = [(f"DELETE FROM {self.TABLE_PROGRESS} WHERE work_id = ? AND chapter_key = ?", (work_id, key))
                          for key in changed if key in finished]
        statements.append(self.__update_statement(work_id, self.__read_column(record.read)))
        return changed if self.__run(statements) else None

    @staticmethod
    def __read_column(read: ChapterSet) -> Dict[MangaField, Any]:
        return {MangaField.READ_CHAPTERS: dump_json(read.to_json_value())}

    @staticmethod
    def __opened(progress: ChapterProgress) -> Dict[MangaField, Any]:
        """:return: Las columnas de la obra que cambian al leer un capítulo."""
        return {MangaField.LAST_READ_KEY: progress.chapter_key, MangaField.LAST_READ_AT: now(), MangaField.RESUME_HIDDEN: 0}

    def __progress_statement(self, work_id: int, progress: ChapterProgress, finished: bool) -> _Statement:
        """Escribe el sitio de un capítulo. Releer uno terminado no le quita la fecha en que se terminó."""
        moment = now()
        return _upsert(self.TABLE_PROGRESS, {
            ProgressField.WORK_ID:     work_id,
            ProgressField.CHAPTER_KEY: progress.chapter_key,
            ProgressField.PAGE:        progress.page,
            ProgressField.FRACTION:    progress.fraction,
            ProgressField.TOTAL_PAGES: progress.total_pages,
            ProgressField.STRIPS:      int(progress.strips),
            ProgressField.PROVIDER_ID: to_value(progress.provider_id),
            ProgressField.FINISHED_AT: moment if finished else None,
            ProgressField.UPDATED_AT:  moment,
        }, (ProgressField.WORK_ID, ProgressField.CHAPTER_KEY), (ProgressField.FINISHED_AT, ProgressField.PROVIDER_ID))

    # ------------------------------------------------------------------
    # Portadas ya vistas y memoria de los proveedores
    # ------------------------------------------------------------------
    def save_latest(self, items: List[MangaInfo]) -> bool:
        """Recuerda lo que traía hoy una portada y olvida lo que lleve LATEST_KEPT sin salir.

        :param items: Obras selladas con su proveedor, con sus latest_chapters.
        """
        moment = now()
        statements: List[_Statement] = [(f"DELETE FROM {self.TABLE_LATEST} WHERE seen_at < ?", (now(self.LATEST_KEPT),))]
        statements += [_upsert(self.TABLE_LATEST, {
            LatestField.PROVIDER_ID: item.provider_id.value,
            LatestField.MANGA_ID:    item.id,
            LatestField.TITLE:       item.title,
            LatestField.COVER_URL:   item.cover_url,
            LatestField.WEB_URL:     item.web_url,
            LatestField.FORMAT:      to_value(item.format),
            LatestField.CHAPTERS:    dump_chapters(item.latest_chapters),
            LatestField.SEEN_AT:     moment,
            LatestField.IS_ADULT:    int(item.is_adult or item.by_name_only),
        }, (LatestField.PROVIDER_ID, LatestField.MANGA_ID)) for item in items if item.provider_id is not None]
        return self.__run(statements)

    def get_latest(self, provider_id: MangaProviderId) -> List[MangaInfo]:
        """:return: Lo que ha salido en la portada de un sitio estos días, lo último visto primero."""
        rows = self.__query(self.TABLE_LATEST, list(LatestField), "WHERE provider_id = ? AND seen_at >= ? ORDER BY seen_at DESC, rowid",
                            (provider_id.value, now(self.LATEST_KEPT)))
        return [MangaInfo(id=row["manga_id"], title=row["title"] or "", web_url=row["web_url"] or "", cover_url=row["cover_url"],
                          format=to_enum(MangaFormat, row["format"]), latest_chapters=load_chapters(row["chapters"], provider_id),
                          provider_id=provider_id, is_adult=bool(row["is_adult"])) for row in rows]

    def get_provider_state(self, provider_id: MangaProviderId) -> Optional[dict]:
        """:return: Lo que guardó save_provider_state(), para restore_state(); None si no hay nada."""
        rows = self.__query(self.TABLE_STATE, [ProviderStateField.STATE], "WHERE provider_id = ?", (provider_id.value,))
        return load_json(rows[0][ProviderStateField.STATE.column], dict) if rows else None

    def save_provider_state(self, provider_id: MangaProviderId, state: Optional[dict]) -> bool:
        """:param state: Lo que devuelve export_state(). None no borra lo que hubiera."""
        return state is None or self.__run([_upsert(self.TABLE_STATE, {
            ProviderStateField.PROVIDER_ID: provider_id.value, ProviderStateField.STATE: dump_json(state),
            ProviderStateField.UPDATED_AT: now()}, (ProviderStateField.PROVIDER_ID,))])

    # ------------------------------------------------------------------
    # Puente con el anime
    # ------------------------------------------------------------------
    def get_media_links(self, anime_provider_id: AnimeProviderId, anime_id: str) -> List[MediaLink]:
        """:return: Los mangas de un anime, el principal primero. Un «no tiene» vale como respuesta; vacío es que no se sabe."""
        return self.__live_links("anime_provider_id = ? AND anime_id = ?", (anime_provider_id.value, anime_id),
                                 MediaLinkField.IS_PRIMARY)

    def get_anime_links(self, work_id: Optional[int] = None, anilist_id: Optional[int] = None,
                        sites: Iterable[Tuple[MangaProviderId, str]] = ()) -> List[MediaLink]:
        """Los animes de un manga, con las mismas reglas que get_media_links().

        :param work_id: Su fila, si está en la biblioteca: con ella basta.
        :param anilist_id: Su id de AniList, si no está guardado.
        :param sites: Dónde se sabe que está, si no está guardado.
        """
        record = self.get_work(work_id) if work_id is not None else None
        sites = list(sites)
        if record is not None:
            anilist_id = record.external_ids.anilist or anilist_id
            sites += [(link.provider_id, link.manga_id) for link in self.get_links(work_id)]
        where, params = self.__is_manga(MediaLink.target_of(anilist_id) if anilist_id else None, work_id, sites)
        return self.__live_links(where, params, MediaLinkField.IS_MAIN_ANIME)

    @staticmethod
    def __is_manga(target: Optional[str], work_id: Optional[int], sites: Iterable[Tuple[Optional[MangaProviderId], Optional[str]]]
                   ) -> Tuple[str, tuple]:
        """:return: Condición y parámetros para las filas de un manga, se le nombre como se le nombre."""
        # Comparar con NULL nunca es cierto: lo que no se sabe no encuentra nada.
        where, params = "target = ? OR work_id = ? OR target = ?", [target, work_id, f"work:{work_id}"]
        for provider_id, manga_id in sites:
            if provider_id is not None and manga_id:
                where += " OR manga_provider_id = ? AND manga_id = ?"
                params += [provider_id.value, manga_id]
        return f"({where})", tuple(params)

    def __live_links(self, where: str, params: tuple, main: MediaLinkField) -> List[MediaLink]:
        """:return: Los cruces que cumplen where, sin los rechazados ni los «no tiene» automáticos caducados.

        :param main: Columna que dice cuál va primero, según de qué lado se mire.
        """
        rows = self.__query(self.TABLE_MEDIA, list(MediaLinkField),
                            f"WHERE {where} AND origin <> '{REJECTED}' ORDER BY {main.column} DESC, origin = '{USER}' DESC, rowid", params)
        oldest = now(self.NO_MATCH_KEPT)
        links = [link for link in map(MediaLink.from_db_dict, rows) if link is not None]
        return [link for link in links if not link.is_none or link.origin == USER or (link.checked_at or "") >= oldest]

    def save_media_links(self, links: List[MediaLink]) -> bool:
        """Guarda qué manga es el de un anime, o que no tiene. Lo que decidió el usuario no lo cambia lo automático.

        Encontrar pareja borra un «no tiene» anterior. Que el usuario diga que no tiene
        borra las que hubiera; que lo diga la aplicación, no. Cada marca de principal solo
        se cambia desde su lado: guardar los animes de un manga no toca cuál es el manga de cada uno.

        :param links: Cruces de uno o varios animes, todos con el mismo origen o no.
        """
        statements: List[_Statement] = []
        for link in links:
            provider_id, anime_id, target = link.key
            of_anime = ("(anime_provider_id = ? AND anime_id = ?)", (provider_id, anime_id))
            of_manga = self.__is_manga(target, link.work_id, [(link.manga_provider_id, link.manga_id)])
            # El dueño de un «no tiene» es el lado que se conoce: el anime o el manga.
            where, params = of_manga if anime_id == MediaLink.NONE else of_anime
            if link.origin != USER:
                known = self.__query(self.TABLE_MEDIA, [MediaLinkField.ANIME_PROVIDER_ID, MediaLinkField.ANIME_ID, MediaLinkField.TARGET,
                                                        MediaLinkField.ORIGIN], f"WHERE {of_anime[0]} OR {of_manga[0]}", of_anime[1] + of_manga[1])
                decided = [row for row in known if row["origin"] in (USER, REJECTED)]
                if any((row["anime_provider_id"], row["anime_id"], row["target"]) == link.key or MediaLink.NONE in (row["anime_id"], row["target"])
                       for row in decided):
                    continue
                if link.is_none and any(MediaLink.NONE not in (row["anime_id"], row["target"]) and row["origin"] != REJECTED for row in known):
                    continue
            elif link.is_none:
                statements.append((f"DELETE FROM {self.TABLE_MEDIA} WHERE {where} AND origin <> '{REJECTED}'", params))
            values = link.to_db_dict()
            for column, (side, side_params) in ((MediaLinkField.IS_PRIMARY, of_anime), (MediaLinkField.IS_MAIN_ANIME, of_manga)):
                if not values[column]:
                    del values[column]
                elif link.origin != USER and self.__query(self.TABLE_MEDIA, [column], f"WHERE {side} AND {column.column} = 1 AND origin = '{USER}'",
                                                          side_params):
                    values[column] = 0
                else:
                    statements.append((f"UPDATE {self.TABLE_MEDIA} SET {column.column} = 0 WHERE {side}", side_params))
            if not link.is_none:
                statements.append((f"DELETE FROM {self.TABLE_MEDIA} WHERE {of_anime[0]} AND target = ? OR anime_id = ? AND {of_manga[0]}",
                                   (*of_anime[1], MediaLink.NONE, MediaLink.NONE, *of_manga[1])))
                if link.anime_provider_id is not None and link.anilist_anime_id:
                    # Ya se sabe en qué sitio se ve: sobra la fila que solo lo conocía por AniList.
                    statements.append((f"DELETE FROM {self.TABLE_MEDIA} WHERE anime_provider_id = '' AND anime_id = ? AND target = ?",
                                       (f"{MediaLink.ANILIST}{link.anilist_anime_id}", target)))
            statements.append(_upsert(
                self.TABLE_MEDIA, values, (MediaLinkField.ANIME_PROVIDER_ID, MediaLinkField.ANIME_ID, MediaLinkField.TARGET),
                (MediaLinkField.WORK_ID, MediaLinkField.ANILIST_ANIME_ID, MediaLinkField.TITLE, MediaLinkField.MANGA_PROVIDER_ID,
                 MediaLinkField.MANGA_ID, MediaLinkField.COVER_URL, MediaLinkField.DETAIL, MediaLinkField.ANIME_TITLE,
                 MediaLinkField.ANIME_COVER_URL, MediaLinkField.ANIME_DETAIL, MediaLinkField.STARTS_AT)))
        return self.__run(statements)

    def reject_media_link(self, link: MediaLink) -> bool:
        """Recuerda que ese anime y ese manga no son la misma historia, para no volver a cruzarlos solo."""
        return self.__run([_upsert(
            self.TABLE_MEDIA, replace(link, origin=REJECTED, is_primary=False, is_main_anime=False).to_db_dict(),
            (MediaLinkField.ANIME_PROVIDER_ID, MediaLinkField.ANIME_ID, MediaLinkField.TARGET))])


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------
class MangasPersistenceSingleton:
    __instance: Optional[MangasPersistence] = None

    def __new__(cls) -> MangasPersistence:
        if cls.__instance is None:
            cls.__instance = MangasPersistence()
        return cls.__instance
