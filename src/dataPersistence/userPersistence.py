__author__ = "Jose David Escribano Orts"
__subsystem__ = "DataPersistence"
__module__ = "userPersistence.py"
__version__ = "0.7"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import json
import os
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Tuple

from utils.db.sqlite import ServiceDB, TableSchema
from utils.utils import get_resource_path


# ---------------------------------------------------------------------------
# Enums de dominio
# ---------------------------------------------------------------------------
class UserSettingField(Enum):
    """Define las columnas de la tabla USER_SETTINGS junto con su tipo SQLite.

    Cada miembro expone dos propiedades:
      - ``column``   → nombre de la columna en la BD.
      - ``sql_type`` → tipo SQLite usado al crear la tabla.
    """
    SETTING_KEY   = ("setting_key",   "VARCHAR(100)")
    SETTING_VALUE = ("setting_value", "TEXT")
    UPDATED_AT    = ("updated_at",    "VARCHAR(30)")

    @property
    def column(self) -> str:
        return self.value[0]

    @property
    def sql_type(self) -> str:
        return self.value[1]


class UserSettingKey(Enum):
    """Claves de configuración reconocidas.

    Añadir una preferencia nueva es añadir un miembro aquí: **no** hace falta
    tocar el esquema ni migrar la BD, porque la tabla es clave/valor.
    """
    #: PROVIDER_ID del proveedor de anime predeterminado ("animeav1", "animeflv"...).
    DEFAULT_ANIME_PROVIDER = "default_anime_provider"
    #: Barra lateral plegada ("1") o desplegada ("0").
    SIDEBAR_COLLAPSED = "sidebar_collapsed"
    #: Los últimos animes cuyos episodios se han marcado como vistos, separados
    #: por comas y el más reciente primero.
    LAST_WATCHED_ANIME_IDS = "last_watched_anime_ids"
    #: Criterio de orden de la pestaña «Favoritos»: "rating" o "title".
    FAVOURITES_ORDER = "favourites_order"
    #: Criterio de orden de la pestaña «Pendientes»: "shortest", "longest" o "title".
    PENDING_ORDER = "pending_order"
    #: PROVIDER_ID del proveedor de manga predeterminado.
    DEFAULT_MANGA_PROVIDER = "default_manga_provider"
    #: Medio que se estaba usando al cerrar: "anime" o "manga".
    LAST_MEDIA_MODE = "last_media_mode"
    #: Los mismos criterios de orden, para las pestañas de manga.
    MANGA_FAVOURITES_ORDER = "manga_favourites_order"
    MANGA_PENDING_ORDER = "manga_pending_order"
    #: Forma de leer, igual para todas las obras: "strip", "paged" o "double".
    READER_MODE = "reader_mode"
    #: Ancho de la tira, en píxeles lógicos.
    READER_WIDTH = "reader_width"
    #: Lo último que se ha abierto de los dos medios, "medio:clave" separados por
    #: comas y lo más reciente primero.
    LAST_OPENED_MEDIA = "last_opened_media"
    #: Mangas que se dieron por terminados y han vuelto, "obra=capítulo" separados
    #: por comas, hasta que el usuario haga algo con ellos.
    RETURNED_MANGA = "returned_manga"
    #: Hasta qué episodio se conocía cada anime que se sigue, la última vez que se abrió su
    #: ficha: un objeto JSON de anime_id a número. Lo que pase de ahí es nuevo.
    SEEN_ANIME_EPISODES = "seen_anime_episodes"
    #: Tema elegido: "system", "light" o "dark".
    APPEARANCE = "appearance"
    #: Si se enseña el contenido para adultos ("1") o no ("0").
    SHOWS_ADULTS = "shows_adults"
    #: Si ya se ha dicho que se es mayor de edad ("1").
    IS_OF_AGE = "is_of_age"


# ---------------------------------------------------------------------------
# Dataclass de registro
# ---------------------------------------------------------------------------
@dataclass
class UserSetting:
    """Representación tipada de una fila de la tabla USER_SETTINGS."""
    setting_key:   str
    setting_value: Optional[str] = None
    updated_at:    Optional[str] = None

    @classmethod
    def from_db_dict(cls, data: Dict[str, str]) -> "UserSetting":
        """Construye un ``UserSetting`` desde una fila devuelta por ``query_sql``."""
        return cls(
            setting_key   = data.get(UserSettingField.SETTING_KEY.column, ""),
            setting_value = data.get(UserSettingField.SETTING_VALUE.column),
            updated_at    = data.get(UserSettingField.UPDATED_AT.column),
        )


# ---------------------------------------------------------------------------
# Capa de persistencia
# ---------------------------------------------------------------------------
class UserPersistence(ServiceDB):
    DB_NAME     = "DB_user.db"
    TABLE_NAME  = "USER_SETTINGS"
    FIELDS      = [f.column   for f in UserSettingField]
    FIELD_TYPES = [f.sql_type for f in UserSettingField]
    PRIMARY_KEY = UserSettingField.SETTING_KEY.column

    #: Cuántos animes recuerda la banda «Retomar donde lo dejaste».
    MAX_LAST_WATCHED = 3

    #: Valores admitidos para FAVOURITES_ORDER. Son los que se **persisten**; el
    #: texto que se lee en el desplegable vive en la vista, porque es de la
    #: interfaz y puede cambiar sin invalidar lo guardado.
    FAVOURITES_ORDER_RATING = "rating"
    FAVOURITES_ORDER_TITLE  = "title"
    FAVOURITES_ORDERS = (FAVOURITES_ORDER_RATING, FAVOURITES_ORDER_TITLE)

    #: Valores admitidos para PENDING_ORDER, con el mismo reparto: aquí lo que se
    #: guarda, en la vista lo que se lee.
    PENDING_ORDER_SHORTEST = "shortest"
    PENDING_ORDER_LONGEST  = "longest"
    PENDING_ORDER_TITLE    = "title"
    PENDING_ORDERS = (PENDING_ORDER_SHORTEST, PENDING_ORDER_LONGEST, PENDING_ORDER_TITLE)

    #: Valores admitidos para LAST_MEDIA_MODE, READER_MODE y APPEARANCE; el primero es el de fábrica.
    MEDIA_MODES  = ("anime", "manga")
    READER_MODES = ("strip", "paged", "double")
    APPEARANCES  = ("system", "light", "dark")

    #: Cuántas obras recuerda LAST_OPENED_MEDIA entre los dos medios.
    MAX_LAST_OPENED = 12

    # Esquema declarado de la BD: **la fuente de verdad**. Toda tabla de
    # DB_user.db debe figurar aquí; validate_db_integrity() la creará o la
    # alineará en el siguiente arranque.
    SCHEMA: List[TableSchema] = [
        TableSchema(
            name        = TABLE_NAME,
            fields      = [(f.column, f.sql_type) for f in UserSettingField],
            primary_key = PRIMARY_KEY,
        ),
    ]

    def __init__(self):
        # `available` marca si la BD es usable. Si no lo es, la aplicación debe
        # seguir arrancando con los valores por defecto de código: perder una
        # preferencia no puede impedir usar la biblioteca.
        self.available: bool = False
        self.path_db: Optional[str] = None
        try:
            self.path_db = get_resource_path(f"resources/DB/{self.DB_NAME}")
            super().__init__(self.path_db)
        except Exception as e:
            print(f"Error al iniciar la base de datos {self.DB_NAME}: {e}")

    def start(self) -> bool:
        """Crea o alinea ``DB_user.db`` y deja la instancia lista para usarse.

        Nunca lanza: si algo falla, ``available`` queda a ``False`` y todas las
        lecturas devolverán el valor por defecto que se les pase.
        """
        try:
            # Si __init__ no pudo llegar a ServiceDB.__init__ (ruta inválida, sin
            # permisos para crear resources/DB...), no hay conexión que usar.
            if self.path_db is None or getattr(self, "_db", None) is None:
                print(f"La base de datos {self.DB_NAME} no está accesible; "
                      f"se usarán las preferencias por defecto")
                return False
            if not os.path.isfile(self.path_db):
                if not self._create_db_user():
                    raise Exception(f"Error al crear la base de datos {self.DB_NAME}")
            if not self.validate_db_integrity():
                print(f"Aviso: la base de datos {self.DB_NAME} no concuerda con el esquema "
                      f"declarado en código; se ignoran las preferencias guardadas")
                return False
            self.available = True
        except Exception as e:
            print(f"Error al empezar la base de datos {self.DB_NAME}: {e}")
            self.available = False
        return self.available

    # ------------------------------------------------------------------
    # Integridad de esquema
    # ------------------------------------------------------------------
    def validate_db_integrity(self) -> bool:
        """Verifica que la BD física concuerda con ``SCHEMA`` y la corrige si no.

        Mismo motor genérico que usa ``AnimesPersistence`` (``ServiceDB.validate_schema``),
        con las mismas garantías: es idempotente y hace una copia previa en
        ``resources/DB/backups/`` antes de la primera modificación. El nombre de la
        copia lleva el *stem* del fichero, así que no colisiona con las de
        ``DB_Animes.db``.

        :return: ``True`` si al terminar la BD concuerda con el esquema.
        """
        print(f"Validando la integridad de {self.DB_NAME}")
        return self.validate_schema(self.SCHEMA)

    # ------------------------------------------------------------------
    # Lectura y escritura de preferencias
    # ------------------------------------------------------------------
    def get_setting(self, key: UserSettingKey, default: Optional[str] = None) -> Optional[str]:
        """Devuelve el valor de una preferencia, o ``default`` si no está guardada."""
        if not self.available:
            return default
        sql = (
            f"SELECT * FROM {self.TABLE_NAME} "
            f"WHERE {UserSettingField.SETTING_KEY.column} = ?"
        )
        res, rows = self._db.query_sql(sql, (key.value,), self.FIELDS)
        if not res or not rows:
            return default
        setting = UserSetting.from_db_dict(rows[0])
        return setting.setting_value if setting.setting_value is not None else default

    def set_setting(self, key: UserSettingKey, value: Optional[str]) -> bool:
        """Guarda (o sobrescribe) el valor de una preferencia.

        Usa ``ON CONFLICT DO UPDATE`` sobre la clave primaria, así que sirve
        igual para la primera escritura y para las siguientes.
        """
        if not self.available:
            print(f"No se pudo guardar la preferencia {key.value}: {self.DB_NAME} no está disponible")
            return False
        return self._db.insert_sql(*self.__setting_statement(key, value))

    def __setting_statement(self, key: UserSettingKey, value: Optional[str]) -> Tuple[str, tuple]:
        """:return: La sentencia que guarda una preferencia, exista o no, y sus valores."""
        sql = (
            f"INSERT INTO {self.TABLE_NAME} "
            f"({UserSettingField.SETTING_KEY.column}, "
            f" {UserSettingField.SETTING_VALUE.column}, "
            f" {UserSettingField.UPDATED_AT.column}) "
            f"VALUES (?, ?, ?) "
            f"ON CONFLICT({UserSettingField.SETTING_KEY.column}) DO UPDATE SET "
            f"{UserSettingField.SETTING_VALUE.column} = excluded.{UserSettingField.SETTING_VALUE.column}, "
            f"{UserSettingField.UPDATED_AT.column}    = excluded.{UserSettingField.UPDATED_AT.column}"
        )
        return sql, (key.value, value, datetime.now().isoformat(timespec="seconds"))

    def get_all_settings(self) -> Dict[str, Optional[str]]:
        """Devuelve todas las preferencias guardadas como ``{clave: valor}``.

        Útil para depurar; incluye también claves que ya no estén en
        ``UserSettingKey`` (p.ej. de una versión anterior de la app).
        """
        if not self.available:
            return {}
        sql = f"SELECT * FROM {self.TABLE_NAME}"
        res, rows = self._db.query_sql(sql, tuple(), self.FIELDS)
        if not res or not rows:
            return {}
        settings = [UserSetting.from_db_dict(row) for row in rows]
        return {setting.setting_key: setting.setting_value for setting in settings}

    # ------------------------------------------------------------------
    # Atajos tipados
    # ------------------------------------------------------------------
    def get_default_provider_id(self) -> Optional[str]:
        """Devuelve el ``PROVIDER_ID`` del proveedor de anime predeterminado, o ``None``."""
        return self.get_setting(UserSettingKey.DEFAULT_ANIME_PROVIDER)

    def set_default_provider_id(self, provider_id: Optional[str]) -> bool:
        """Guarda el ``PROVIDER_ID`` del proveedor de anime predeterminado.

        ``None`` deja la preferencia sin valor (el usuario ha desfijado el
        proveedor), que ``get_default_provider_id()`` devuelve como ``None`` y la
        GUI interpreta como «usar el predeterminado del registro».
        """
        return self.set_setting(UserSettingKey.DEFAULT_ANIME_PROVIDER, provider_id)

    def get_sidebar_collapsed(self) -> bool:
        """Devuelve si la barra lateral quedó plegada la última vez.

        Sin preferencia guardada —o con la BD no disponible— devuelve ``False``:
        desplegada es el estado que enseña qué hace cada icono, así que es el
        que menos sorprende a quien abre la aplicación por primera vez.
        """
        return self.get_setting(UserSettingKey.SIDEBAR_COLLAPSED, "0") == "1"

    def set_sidebar_collapsed(self, collapsed: bool) -> bool:
        """Guarda si la barra lateral queda plegada.

        Se persiste como ``"1"`` / ``"0"`` y no como ``"True"`` / ``"False"``:
        la columna es TEXT y conviene que el valor sobreviva a leerlo desde
        cualquier sitio sin depender del ``repr`` de Python.
        """
        return self.set_setting(UserSettingKey.SIDEBAR_COLLAPSED, "1" if collapsed else "0")

    def get_last_watched_ids(self) -> List[str]:
        """Devuelve los últimos animes vistos, del más reciente al más antiguo.

        Son ``anime_id`` de la tabla ``ANIMES``, es decir, el *slug* del proveedor
        que guardó cada fila. Puede contener animes que ya no estén en la
        biblioteca (el usuario los quitó después de verlos): quien los pinte debe
        tolerar que ``get_anime_by_anime_id()`` devuelva ``None``.
        """
        raw = self.get_setting(UserSettingKey.LAST_WATCHED_ANIME_IDS, "")
        if not raw:
            return []
        # Los slugs no llevan comas, así que la coma vale de separador sin
        # necesidad de JSON. El filtro descarta cadenas vacías por si la
        # preferencia quedó con comas de más.
        return [anime_id for anime_id in (part.strip() for part in raw.split(",")) if anime_id]

    def push_last_watched_id(self, anime_id: str) -> bool:
        """Pone un anime el primero de la lista de «últimos vistos».

        Si ya estaba, **sube** en vez de duplicarse; la lista se recorta a
        ``MAX_LAST_WATCHED``. Se llama al marcar un episodio como visto, así que
        pasa muchas veces con el mismo identificador: si el anime ya era el
        primero no se escribe nada en la BD.

        Lo anota también en LAST_OPENED_MEDIA, en la misma transacción: en un disco
        mecánico cada escritura espera, y así sigue siendo una.
        """
        anime_id = str(anime_id)
        current, statements = self.get_last_watched_ids(), []
        if current[:1] != [anime_id]:
            updated = [anime_id] + [saved for saved in current if saved != anime_id]
            statements.append(self.__setting_statement(UserSettingKey.LAST_WATCHED_ANIME_IDS,
                                                       ",".join(updated[:self.MAX_LAST_WATCHED])))
        opened = self.__opened_first(self.MEDIA_MODES[0], anime_id)
        if opened is not None:
            statements.append(self.__setting_statement(UserSettingKey.LAST_OPENED_MEDIA, opened))
        if not statements:
            return True
        return self.available and self._db.run_transaction(statements)

    def get_favourites_order(self) -> str:
        """Devuelve el criterio de orden de «Favoritos»: ``"rating"`` o ``"title"``.

        Por defecto ``"rating"``. Un valor guardado que no se reconozca se
        trata como si no hubiera preferencia.

        :return: Criterio de orden guardado, o ``FAVOURITES_ORDER_RATING`` por defecto.
        """
        value = self.get_setting(UserSettingKey.FAVOURITES_ORDER, self.FAVOURITES_ORDER_RATING)
        if value not in self.FAVOURITES_ORDERS:
            return self.FAVOURITES_ORDER_RATING
        return value

    def set_favourites_order(self, order: str) -> bool:
        """Guarda el criterio de orden de «Favoritos». Ignora valores desconocidos."""
        if order not in self.FAVOURITES_ORDERS:
            print(f"Criterio de orden de favoritos desconocido: {order!r}")
            return False
        return self.set_setting(UserSettingKey.FAVOURITES_ORDER, order)

    def get_pending_order(self) -> str:
        """Devuelve el criterio de orden de «Pendientes»: ``"shortest"``, ``"longest"`` o ``"title"``.

        Por defecto ``"shortest"``. Un valor guardado que no se reconozca se
        trata como si no hubiera preferencia.

        :return: Criterio de orden guardado, o ``PENDING_ORDER_SHORTEST`` por defecto.
        """
        value = self.get_setting(UserSettingKey.PENDING_ORDER, self.PENDING_ORDER_SHORTEST)
        if value not in self.PENDING_ORDERS:
            return self.PENDING_ORDER_SHORTEST
        return value

    def set_pending_order(self, order: str) -> bool:
        """Guarda el criterio de orden de «Pendientes». Ignora valores desconocidos."""
        if order not in self.PENDING_ORDERS:
            print(f"Criterio de orden de pendientes desconocido: {order!r}")
            return False
        return self.set_setting(UserSettingKey.PENDING_ORDER, order)

    # ------------------------------------------------------------------
    # Atajos tipados del manga y de los dos medios
    # ------------------------------------------------------------------
    def get_default_manga_provider_id(self) -> Optional[str]:
        """:return: PROVIDER_ID del proveedor de manga predeterminado, o None."""
        return self.get_setting(UserSettingKey.DEFAULT_MANGA_PROVIDER)

    def set_default_manga_provider_id(self, provider_id: Optional[str]) -> bool:
        """:param provider_id: Proveedor que se fija; None lo desfija."""
        return self.set_setting(UserSettingKey.DEFAULT_MANGA_PROVIDER, provider_id)

    def get_appearance(self) -> str:
        """:return: Uno de APPEARANCES; por defecto, el de Windows."""
        return self.__get_choice(UserSettingKey.APPEARANCE, self.APPEARANCES)

    def set_appearance(self, appearance: str) -> bool:
        return self.__set_choice(UserSettingKey.APPEARANCE, self.APPEARANCES, appearance)

    def get_shows_adults(self) -> bool:
        """:return: Si se enseña el contenido para adultos. Sin nada guardado, no."""
        return self.get_setting(UserSettingKey.SHOWS_ADULTS, "0") == "1"

    def set_shows_adults(self, shown: bool) -> bool:
        return self.set_setting(UserSettingKey.SHOWS_ADULTS, "1" if shown else "0")

    def get_is_of_age(self) -> bool:
        """:return: Si el usuario ya ha dicho que es mayor de edad."""
        return self.get_setting(UserSettingKey.IS_OF_AGE, "0") == "1"

    def set_is_of_age(self, is_of_age: bool) -> bool:
        return self.set_setting(UserSettingKey.IS_OF_AGE, "1" if is_of_age else "0")

    def get_last_media_mode(self) -> str:
        """:return: "anime" o "manga"; "anime" si no hay nada guardado."""
        return self.__get_choice(UserSettingKey.LAST_MEDIA_MODE, self.MEDIA_MODES)

    def set_last_media_mode(self, media: str) -> bool:
        return self.__set_choice(UserSettingKey.LAST_MEDIA_MODE, self.MEDIA_MODES, media)

    def get_manga_favourites_order(self) -> str:
        """:return: Uno de FAVOURITES_ORDERS; por defecto, por calificación."""
        return self.__get_choice(UserSettingKey.MANGA_FAVOURITES_ORDER, self.FAVOURITES_ORDERS)

    def set_manga_favourites_order(self, order: str) -> bool:
        return self.__set_choice(UserSettingKey.MANGA_FAVOURITES_ORDER, self.FAVOURITES_ORDERS, order)

    def get_manga_pending_order(self) -> str:
        """:return: Uno de PENDING_ORDERS; por defecto, los más cortos primero."""
        return self.__get_choice(UserSettingKey.MANGA_PENDING_ORDER, self.PENDING_ORDERS)

    def set_manga_pending_order(self, order: str) -> bool:
        return self.__set_choice(UserSettingKey.MANGA_PENDING_ORDER, self.PENDING_ORDERS, order)

    def get_reader_mode(self) -> str:
        """:return: Uno de READER_MODES; por defecto, en tira."""
        return self.__get_choice(UserSettingKey.READER_MODE, self.READER_MODES)

    def set_reader_mode(self, mode: str) -> bool:
        return self.__set_choice(UserSettingKey.READER_MODE, self.READER_MODES, mode)

    def get_reader_width(self) -> Optional[int]:
        """:return: Ancho guardado de la tira, sin comprobar que quepa; None para el del diseño."""
        raw = self.get_setting(UserSettingKey.READER_WIDTH)
        return int(raw) if raw and raw.isascii() and raw.isdigit() else None

    def set_reader_width(self, width: Optional[int]) -> bool:
        return self.set_setting(UserSettingKey.READER_WIDTH, None if width is None else str(int(width)))

    def get_last_opened_media(self) -> List[Tuple[str, str]]:
        """Lo último que se ha abierto, de lo más reciente a lo más antiguo.

        Puede haber obras que ya no estén en la biblioteca: quien lo pinte las descarta.

        :return: Pares (medio, clave): el anime_id de un anime o el número de obra de un manga.
        """
        pairs = (part.strip().partition(":") for part in (self.get_setting(UserSettingKey.LAST_OPENED_MEDIA) or "").split(","))
        return [(media, key) for media, _, key in pairs if media in self.MEDIA_MODES and key]

    def get_returned_manga(self) -> Dict[int, str]:
        """:return: Las obras que han vuelto, con la clave del capítulo con el que lo hicieron."""
        pairs = (part.partition("=") for part in (self.get_setting(UserSettingKey.RETURNED_MANGA) or "").split(","))
        return {int(work_id): key for work_id, _, key in pairs if work_id.isascii() and work_id.isdigit() and key}

    def set_returned_manga(self, returned: Dict[int, str]) -> bool:
        return self.set_setting(UserSettingKey.RETURNED_MANGA,
                                ",".join(f"{work_id}={key}" for work_id, key in returned.items()) or None)

    def get_seen_episodes(self) -> Dict[str, int]:
        """:return: Hasta qué episodio se conocía cada anime, por anime_id. Vacío si no hay nada o no se entiende."""
        try:
            seen = json.loads(self.get_setting(UserSettingKey.SEEN_ANIME_EPISODES) or "{}")
            return {str(anime_id): int(episode) for anime_id, episode in seen.items()}
        except (ValueError, TypeError, AttributeError):
            print("No se entiende hasta qué episodio se conocía cada anime; se empieza de cero")
            return {}

    def set_seen_episodes(self, seen: Dict[str, int]) -> bool:
        return self.set_setting(UserSettingKey.SEEN_ANIME_EPISODES,
                                json.dumps(seen, ensure_ascii=False, separators=(",", ":")) if seen else None)

    def push_last_opened_media(self, media: str, key: str) -> bool:
        """Pone una obra la primera de lo último que se ha abierto. Si ya lo era, no escribe nada.

        :param media: Uno de MEDIA_MODES.
        :param key: anime_id, o el número de obra como texto.
        """
        if media not in self.MEDIA_MODES or not key or "," in str(key):
            print(f"No se puede recordar lo abierto: {media!r}, {key!r}")
            return False
        opened = self.__opened_first(media, str(key))
        return opened is None or self.set_setting(UserSettingKey.LAST_OPENED_MEDIA, opened)

    def __opened_first(self, media: str, key: str) -> Optional[str]:
        """:return: El valor de LAST_OPENED_MEDIA con esa obra la primera, o None si ya lo era."""
        opened, current = (media, key), self.get_last_opened_media()
        if current[:1] == [opened]:
            return None
        updated = [opened] + [saved for saved in current if saved != opened]
        return ",".join(":".join(pair) for pair in updated[:self.MAX_LAST_OPENED])

    # ------------------------------------------------------------------
    # Métodos privados de apoyo
    # ------------------------------------------------------------------
    def __get_choice(self, key: UserSettingKey, choices: Tuple[str, ...]) -> str:
        """:return: El valor guardado si es uno de los admitidos; si no, el primero de ellos."""
        value = self.get_setting(key)
        return value if value in choices else choices[0]

    def __set_choice(self, key: UserSettingKey, choices: Tuple[str, ...], value: str) -> bool:
        """:return: False, sin guardar nada, si el valor no es de los admitidos."""
        if value not in choices:
            print(f"Valor desconocido para {key.value}: {value!r}")
            return False
        return self.set_setting(key, value)

    def _create_db_user(self) -> bool:
        """Crea la BD desde cero con todas las tablas declaradas en ``SCHEMA``."""
        print(f"Creando base de datos {self.DB_NAME}")
        for table_schema in self.SCHEMA:
            if not self._db.create_db(table_schema.create_sql()):
                print(f"Error al crear la tabla {table_schema.name} en {self.path_db}")
                return False
            print(f"Tabla {table_schema.name} creada en {self.path_db}")
        return True


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------
class UserPersistenceSingleton:
    __instance: Optional[UserPersistence] = None

    def __new__(cls) -> UserPersistence:
        if cls.__instance is None:
            cls.__instance = UserPersistence()
        return cls.__instance
