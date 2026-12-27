"""
Las filas de DB_Mangas.db y sus columnas: qué se guarda de cada obra y cómo se lee.

Regla común: [] es «no tiene» y None, «no se sabe». Lo que no se entienda al leer se
ignora con un aviso: un proveedor retirado o un dato roto no pueden impedir ver la biblioteca.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "DataPersistence"
__module__ = "manga_records.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import json
from dataclasses import dataclass, field, fields
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, ClassVar, Dict, List, Optional, Tuple, Type, TypeVar

from APIs.common.manga_models import (ChapterInfo, ExternalIds, MangaFormat, MangaInfo, MangaProviderId,
                                      PublicationStatus)
from APIs.common.manga_rules import Verdict
from APIs.common.models import AnimeProviderId
from dataPersistence.chapter_set import ChapterSet
from dataPersistence.library_status import LibraryStatus

#: Quién creó un vínculo o movió una obra. Lo del usuario no lo cambia nunca lo automático.
AUTO = "auto"
USER = "user"
APP = "app"
#: Un cruce entre un anime y un manga que el usuario ha dicho que no es: se guarda para no volver a proponerlo.
REJECTED = "rejected"


# ---------------------------------------------------------------------------
# Columnas de cada tabla: (nombre, tipo SQLite), en el orden en que están
# ---------------------------------------------------------------------------
class TableField(Enum):
    """Base de las columnas de una tabla. Añadir una es añadir un miembro: la migración sale sola."""

    @property
    def column(self) -> str:
        return self.value[0]

    @property
    def sql_type(self) -> str:
        return self.value[1]


class MangaField(TableField):
    """Tabla MANGAS: una fila por obra."""
    ID                     = ("id",                     "INTEGER")
    TITLE                  = ("title",                  "VARCHAR(200)")
    ALT_TITLES             = ("alt_titles",             "JSON")
    COVER_URL              = ("cover_url",              "VARCHAR(300)")
    WEB_URL                = ("web_url",                "VARCHAR(300)")
    SYNOPSIS               = ("synopsis",               "TEXT")
    GENRES                 = ("genres",                 "JSON")
    AUTHORS                = ("authors",                "JSON")
    ARTISTS                = ("artists",                "JSON")
    FORMAT                 = ("format",                 "VARCHAR(20)")
    YEAR                   = ("year",                   "INTEGER")
    MAIN_PROVIDER_ID       = ("main_provider_id",       "VARCHAR(50)")
    ANILIST_ID             = ("anilist_id",             "INTEGER")
    MAL_ID                 = ("mal_id",                 "INTEGER")
    MANGAUPDATES_ID        = ("mangaupdates_id",        "INTEGER")
    IDS_CHECKED_AT         = ("ids_checked_at",         "VARCHAR(30)")
    PUBLICATION_STATUS     = ("publication_status",     "VARCHAR(20)")
    PUBLICATION_CHECKED_AT = ("publication_checked_at", "VARCHAR(30)")
    PUBLICATION_REOPENED_AT = ("publication_reopened_at", "VARCHAR(30)")
    FINAL_CHAPTER          = ("final_chapter",          "INTEGER")
    CHAPTER_RANGES         = ("chapter_ranges",         "JSON")
    LAST_CHAPTER_KEY       = ("last_chapter_key",       "VARCHAR(100)")
    SEEN_UNTIL             = ("seen_until",             "VARCHAR(100)")
    READ_CHAPTERS          = ("read_chapters",          "JSON")
    LAST_READ_KEY          = ("last_read_key",          "VARCHAR(100)")
    LAST_READ_AT           = ("last_read_at",           "VARCHAR(30)")
    RESUME_HIDDEN          = ("resume_hidden",          "BOOLEAN")
    IS_FAVOURITE           = ("is_favourite",           "BOOLEAN")
    IS_WATCHING            = ("is_watching",            "BOOLEAN")
    IS_FINISHED            = ("is_finished",            "BOOLEAN")
    IS_PENDING             = ("is_pending",             "BOOLEAN")
    FINISHED_BY            = ("finished_by",            "VARCHAR(10)")
    AUTO_FINISH_DECLINED   = ("auto_finish_declined",   "INTEGER")
    RATING                 = ("rating",                 "INTEGER")
    VOLUMES                = ("volumes",                "JSON")
    NOT_FOUND_IN           = ("not_found_in",           "JSON")
    REJECTED_LINKS         = ("rejected_links",         "JSON")
    CREATED_AT             = ("created_at",             "VARCHAR(30)")
    UPDATED_AT             = ("updated_at",             "VARCHAR(30)")
    ANILIST_STATUS         = ("anilist_status",         "VARCHAR(20)")
    ANILIST_CHECKED_AT     = ("anilist_checked_at",     "VARCHAR(30)")
    IS_ADULT               = ("is_adult",               "BOOLEAN")


class MangaLinkField(TableField):
    """Tabla MANGA_LINKS: la obra en cada sitio.

    chapters va la última porque pesa: SQLite tendría que leerla entera para llegar
    a lo que hubiera detrás, y casi todas las consultas no la quieren.
    """
    PROVIDER_ID      = ("provider_id",      "VARCHAR(50)")
    MANGA_ID         = ("manga_id",         "VARCHAR(200)")
    WORK_ID          = ("work_id",          "INTEGER")
    WEB_URL          = ("web_url",          "VARCHAR(300)")
    TITLE            = ("title",            "VARCHAR(200)")
    ALT_TITLES       = ("alt_titles",       "JSON")
    DECLARED_STATUS  = ("declared_status",  "VARCHAR(20)")
    LAST_CHAPTER_KEY = ("last_chapter_key", "VARCHAR(100)")
    CHECKED_AT       = ("checked_at",       "VARCHAR(30)")
    ORIGIN           = ("origin",           "VARCHAR(10)")
    CHAPTERS         = ("chapters",         "JSON")


class ProgressField(TableField):
    """Tabla CHAPTER_PROGRESS: por dónde vas en cada capítulo que has abierto."""
    WORK_ID     = ("work_id",     "INTEGER")
    CHAPTER_KEY = ("chapter_key", "VARCHAR(100)")
    PAGE        = ("page",        "INTEGER")
    FRACTION    = ("fraction",    "REAL")
    TOTAL_PAGES = ("total_pages", "INTEGER")
    STRIPS      = ("strips",      "BOOLEAN")
    PROVIDER_ID = ("provider_id", "VARCHAR(50)")
    FINISHED_AT = ("finished_at", "VARCHAR(30)")
    UPDATED_AT  = ("updated_at",  "VARCHAR(30)")


class LatestField(TableField):
    """Tabla LATEST_SEEN: lo que ha ido saliendo en la portada de cada sitio."""
    PROVIDER_ID = ("provider_id", "VARCHAR(50)")
    MANGA_ID    = ("manga_id",    "VARCHAR(200)")
    TITLE       = ("title",       "VARCHAR(200)")
    COVER_URL   = ("cover_url",   "VARCHAR(300)")
    WEB_URL     = ("web_url",     "VARCHAR(300)")
    FORMAT      = ("format",      "VARCHAR(20)")
    CHAPTERS    = ("chapters",    "JSON")
    SEEN_AT     = ("seen_at",     "VARCHAR(30)")
    IS_ADULT    = ("is_adult",    "BOOLEAN")


class MediaLinkField(TableField):
    """Tabla MEDIA_LINKS: qué manga es el de cada anime, y al revés."""
    ANIME_PROVIDER_ID = ("anime_provider_id", "VARCHAR(50)")
    ANIME_ID          = ("anime_id",          "VARCHAR(100)")
    TARGET            = ("target",            "VARCHAR(50)")
    WORK_ID           = ("work_id",           "INTEGER")
    ANILIST_ANIME_ID  = ("anilist_anime_id",  "INTEGER")
    TITLE             = ("title",             "VARCHAR(200)")
    IS_PRIMARY        = ("is_primary",        "BOOLEAN")
    ORIGIN            = ("origin",            "VARCHAR(10)")
    CHECKED_AT        = ("checked_at",        "VARCHAR(30)")
    IS_MAIN_ANIME     = ("is_main_anime",     "BOOLEAN")
    MANGA_PROVIDER_ID = ("manga_provider_id", "VARCHAR(50)")
    MANGA_ID          = ("manga_id",          "VARCHAR(200)")
    COVER_URL         = ("cover_url",         "VARCHAR(300)")
    DETAIL            = ("detail",            "VARCHAR(100)")
    ANIME_TITLE       = ("anime_title",       "VARCHAR(200)")
    ANIME_COVER_URL   = ("anime_cover_url",   "VARCHAR(300)")
    ANIME_DETAIL      = ("anime_detail",      "VARCHAR(100)")
    STARTS_AT         = ("starts_at",         "VARCHAR(10)")


class ProviderStateField(TableField):
    """Tabla PROVIDER_STATE: lo que cada proveedor quiere recordar entre sesiones."""
    PROVIDER_ID = ("provider_id", "VARCHAR(50)")
    STATE       = ("state",       "JSON")
    UPDATED_AT  = ("updated_at",  "VARCHAR(30)")


# ---------------------------------------------------------------------------
# Conversiones
# ---------------------------------------------------------------------------
_E = TypeVar("_E", bound=Enum)


def to_enum(enum_type: Type[_E], raw: Any) -> Optional[_E]:
    """:return: El miembro con ese valor, o None si está vacío o ya no existe en el código."""
    if raw in (None, ""):
        return None
    try:
        return enum_type(raw)
    except ValueError:
        print(f"Valor desconocido en la biblioteca de manga: {raw!r} no es un {enum_type.__name__}; se ignora")
        return None


def to_value(member: Optional[Enum]) -> Optional[str]:
    return member.value if member is not None else None


def load_json(raw: Optional[str], expected: type) -> Any:
    """:return: El JSON de una columna, o None si está vacía o no es del tipo esperado."""
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        value = None
    if not isinstance(value, expected):
        print(f"JSON ilegible en la biblioteca de manga: {str(raw)[:60]!r}; se ignora")
        return None
    return value


def dump_json(value: Any) -> Optional[str]:
    """:return: JSON compacto y legible, o None. Distingue [] («no tiene») de None («no se sabe»)."""
    return None if value is None else json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def now(ago: timedelta = timedelta()) -> str:
    """:return: La hora local, o la de hace un rato, en ISO-8601. Con milésimas, para ordenar lo último leído."""
    return (datetime.now() - ago).isoformat(timespec="milliseconds")


#: Lo que se guarda de cada capítulo. Se omite lo que valga None, que es casi todo.
_CHAPTER_FIELDS = [f.name for f in fields(ChapterInfo) if f.name != "provider_id"]


def dump_chapters(chapters: Optional[List[ChapterInfo]]) -> Optional[str]:
    if chapters is None:
        return None
    return dump_json([{name: getattr(chapter, name) for name in _CHAPTER_FIELDS if getattr(chapter, name) is not None}
                  for chapter in chapters])


def load_chapters(raw: Optional[str], provider_id: Optional[MangaProviderId]) -> Optional[List[ChapterInfo]]:
    """:return: Los capítulos guardados, sellados con su proveedor; None si no hay lista."""
    rows = load_json(raw, list)
    if rows is None:
        return None
    return [ChapterInfo(**{"number": None, **{name: row[name] for name in _CHAPTER_FIELDS if name in row}},
                        provider_id=provider_id)
            for row in rows if isinstance(row, dict) and {"key", "chapter_id", "web_url"} <= row.keys()]


# ---------------------------------------------------------------------------
# Registros
# ---------------------------------------------------------------------------
@dataclass
class ChapterProgress:
    """Por dónde ibas en un capítulo. page empieza en 0.

    strips dice que venía en tiras pegadas, donde el sitio se cuenta en porcentaje.
    """
    chapter_key: str
    page:        int                       = 0
    fraction:    float                     = 0.0
    total_pages: int                       = 0
    strips:      bool                      = False
    provider_id: Optional[MangaProviderId] = None
    finished_at: Optional[str]             = None
    updated_at:  Optional[str]             = None

    @property
    def ratio(self) -> float:
        """:return: Qué parte del capítulo queda por encima, de 0 a 1."""
        return min(1.0, (self.page + self.fraction) / self.total_pages) if self.total_pages else 0.0

    @classmethod
    def from_db_dict(cls, data: Dict[str, Any]) -> "ChapterProgress":
        return cls(
            chapter_key = data[ProgressField.CHAPTER_KEY.column],
            page        = data[ProgressField.PAGE.column] or 0,
            fraction    = data[ProgressField.FRACTION.column] or 0.0,
            total_pages = data[ProgressField.TOTAL_PAGES.column] or 0,
            strips      = bool(data[ProgressField.STRIPS.column]),
            provider_id = to_enum(MangaProviderId, data[ProgressField.PROVIDER_ID.column]),
            finished_at = data[ProgressField.FINISHED_AT.column],
            updated_at  = data[ProgressField.UPDATED_AT.column],
        )


@dataclass
class Link:
    """La obra en un sitio. De info solo se conserva lo que hace falta para reconocerla y leerla.

    info.chapters vale None si la consulta no los ha traído o nunca se han pedido.
    """
    provider_id: MangaProviderId
    manga_id:    str
    info:        MangaInfo
    checked_at:  Optional[str] = None
    origin:      str           = AUTO

    @classmethod
    def from_info(cls, info: MangaInfo, origin: str = AUTO) -> "Link":
        """Vínculo recién traído de la red.

        :param info: Obra sellada con su proveedor.
        """
        return cls(info.provider_id, info.id, info, now(), origin)

    def to_db_dict(self, work_id: Any) -> Dict[TableField, Any]:
        last_chapter = ChapterSet(chapter.key for chapter in self.info.chapters or []).last_key()
        return {
            MangaLinkField.PROVIDER_ID:      self.provider_id.value,
            MangaLinkField.MANGA_ID:         self.manga_id,
            MangaLinkField.WORK_ID:          work_id,
            MangaLinkField.WEB_URL:          self.info.web_url or None,
            MangaLinkField.TITLE:            self.info.title or None,
            MangaLinkField.ALT_TITLES:       dump_json(self.info.alt_titles),
            MangaLinkField.DECLARED_STATUS:  to_value(self.info.declared_status),
            MangaLinkField.LAST_CHAPTER_KEY: last_chapter or self.info.last_chapter,
            MangaLinkField.CHECKED_AT:       self.checked_at,
            MangaLinkField.ORIGIN:           self.origin,
            # Una lista vacía no borra la que hubiera: el sitio puede estar a medias.
            MangaLinkField.CHAPTERS:         dump_chapters(self.info.chapters or None),
        }

    @classmethod
    def from_db_dict(cls, data: Dict[str, Any]) -> Optional["Link"]:
        """:return: El vínculo, o None si su proveedor ya no existe en el código."""
        provider_id = to_enum(MangaProviderId, data[MangaLinkField.PROVIDER_ID.column])
        if provider_id is None:
            return None
        manga_id = data[MangaLinkField.MANGA_ID.column]
        info = MangaInfo(
            id              = manga_id,
            title           = data[MangaLinkField.TITLE.column] or "",
            web_url         = data[MangaLinkField.WEB_URL.column] or "",
            alt_titles      = load_json(data[MangaLinkField.ALT_TITLES.column], list),
            declared_status = to_enum(PublicationStatus, data[MangaLinkField.DECLARED_STATUS.column]),
            last_chapter    = data[MangaLinkField.LAST_CHAPTER_KEY.column],
            chapters        = load_chapters(data.get(MangaLinkField.CHAPTERS.column), provider_id),
            provider_id     = provider_id,
        )
        return cls(provider_id, manga_id, info, data[MangaLinkField.CHECKED_AT.column],
                   data[MangaLinkField.ORIGIN.column] or AUTO)


@dataclass
class MediaLink:
    """Un anime y su manga, o la constancia de que se buscó y no había.

    target dice qué manga es: "al:<id de AniList>", "work:<fila de MANGAS>", "at:<sitio>:<id>"
    si solo se sabe dónde se lee, o NONE. Si lo que no tiene pareja es el manga,
    anime_provider_id vale None y anime_id, NONE. Un anime conocido solo por AniList también
    va sin proveedor, con anime_id "al:<id>".

    Hay dos «principales» porque son dos preguntas: is_primary es el manga que se enseña en
    la ficha de ese anime, e is_main_anime, el anime que se enseña en la de ese manga.
    manga_provider_id y manga_id dicen dónde se lee, si se ha llegado a encontrar.
    title, cover_url y detail son del manga; los del anime llevan su nombre delante, y
    starts_at es cuándo se estrena, en AAAA o AAAA-MM.
    """
    NONE: ClassVar[str] = "none"
    ANILIST: ClassVar[str] = "al:"
    SITE: ClassVar[str] = "at:"

    anime_provider_id: Optional[AnimeProviderId]
    anime_id:          str
    target:            str
    work_id:           Optional[int] = None
    anilist_anime_id:  Optional[int] = None
    title:             Optional[str] = None
    is_primary:        bool          = False
    origin:            str           = AUTO
    checked_at:        Optional[str] = None
    is_main_anime:     bool          = False
    manga_provider_id: Optional[MangaProviderId] = None
    manga_id:          Optional[str] = None
    cover_url:         Optional[str] = None
    detail:            Optional[str] = None
    anime_title:       Optional[str] = None
    anime_cover_url:   Optional[str] = None
    anime_detail:      Optional[str] = None
    starts_at:         Optional[str] = None

    @classmethod
    def target_of(cls, anilist_id: Optional[int], provider_id: Optional[MangaProviderId] = None, manga_id: str = "",
                  work_id: Optional[int] = None) -> str:
        """:return: Cómo se nombra un manga: por AniList si se sabe, y si no por su fila o por el sitio donde se lee."""
        if anilist_id:
            return f"{cls.ANILIST}{anilist_id}"
        return f"work:{work_id}" if work_id is not None else f"{cls.SITE}{to_value(provider_id)}:{manga_id}"

    @property
    def anilist_manga_id(self) -> Optional[int]:
        """:return: Id del manga en AniList, o None si no se conoce."""
        return int(self.target[len(self.ANILIST):]) if self.target.startswith(self.ANILIST) else None

    @property
    def is_none(self) -> bool:
        """:return: True si dice que no hay pareja, en vez de cuál es."""
        return self.NONE in (self.anime_id, self.target)

    @property
    def key(self) -> Tuple[str, str, str]:
        """:return: La clave primaria de la fila."""
        return to_value(self.anime_provider_id) or "", self.anime_id, self.target

    def to_db_dict(self) -> Dict[TableField, Any]:
        provider_id, anime_id, target = self.key
        return {
            MediaLinkField.ANIME_PROVIDER_ID: provider_id,
            MediaLinkField.ANIME_ID:          anime_id,
            MediaLinkField.TARGET:            target,
            MediaLinkField.WORK_ID:           self.work_id,
            MediaLinkField.ANILIST_ANIME_ID:  self.anilist_anime_id,
            MediaLinkField.TITLE:             self.title,
            MediaLinkField.IS_PRIMARY:        int(self.is_primary),
            MediaLinkField.ORIGIN:            self.origin,
            MediaLinkField.CHECKED_AT:        self.checked_at or now(),
            MediaLinkField.IS_MAIN_ANIME:     int(self.is_main_anime),
            MediaLinkField.MANGA_PROVIDER_ID: to_value(self.manga_provider_id),
            MediaLinkField.MANGA_ID:          self.manga_id,
            MediaLinkField.COVER_URL:         self.cover_url,
            MediaLinkField.DETAIL:            self.detail,
            MediaLinkField.ANIME_TITLE:       self.anime_title,
            MediaLinkField.ANIME_COVER_URL:   self.anime_cover_url,
            MediaLinkField.ANIME_DETAIL:      self.anime_detail,
            MediaLinkField.STARTS_AT:         self.starts_at,
        }

    @classmethod
    def from_db_dict(cls, data: Dict[str, Any]) -> Optional["MediaLink"]:
        """:return: El enlace, o None si su proveedor de anime ya no existe en el código."""
        raw_provider = data[MediaLinkField.ANIME_PROVIDER_ID.column]
        provider_id = to_enum(AnimeProviderId, raw_provider)
        if raw_provider and provider_id is None:
            return None
        return cls(
            anime_provider_id = provider_id,
            anime_id          = data[MediaLinkField.ANIME_ID.column],
            target            = data[MediaLinkField.TARGET.column],
            work_id           = data[MediaLinkField.WORK_ID.column],
            anilist_anime_id  = data[MediaLinkField.ANILIST_ANIME_ID.column],
            title             = data[MediaLinkField.TITLE.column],
            is_primary        = bool(data[MediaLinkField.IS_PRIMARY.column]),
            origin            = data[MediaLinkField.ORIGIN.column] or AUTO,
            checked_at        = data[MediaLinkField.CHECKED_AT.column],
            is_main_anime     = bool(data[MediaLinkField.IS_MAIN_ANIME.column]),
            manga_provider_id = to_enum(MangaProviderId, data[MediaLinkField.MANGA_PROVIDER_ID.column]),
            manga_id          = data[MediaLinkField.MANGA_ID.column],
            cover_url         = data[MediaLinkField.COVER_URL.column],
            detail            = data[MediaLinkField.DETAIL.column],
            anime_title       = data[MediaLinkField.ANIME_TITLE.column],
            anime_cover_url   = data[MediaLinkField.ANIME_COVER_URL.column],
            anime_detail      = data[MediaLinkField.ANIME_DETAIL.column],
            starts_at         = data[MediaLinkField.STARTS_AT.column],
        )


@dataclass
class MangaRecord:
    """Una fila de MANGAS con sus JSON abiertos, más el sitio exacto del último capítulo abierto.

    Basta para pintar una vista: ni consulta nada más ni necesita la lista de capítulos.
    """
    title:                  str
    alt_titles:             Optional[List[str]]          = None
    cover_url:              Optional[str]                = None
    web_url:                Optional[str]                = None
    synopsis:               Optional[str]                = None
    genres:                 Optional[List[str]]          = None
    authors:                Optional[List[str]]          = None
    artists:                Optional[List[str]]          = None
    format:                 Optional[MangaFormat]        = None
    year:                   Optional[int]                = None
    main_provider_id:       Optional[MangaProviderId]    = None
    external_ids:           ExternalIds                  = field(default_factory=ExternalIds)
    ids_checked_at:         Optional[str]                = None
    publication:            Verdict                      = field(default_factory=Verdict)
    publication_checked_at: Optional[str]                = None
    #: Los capítulos que existen entre todos los sitios.
    chapters:               ChapterSet                   = field(default_factory=ChapterSet)
    last_chapter_key:       Optional[str]                = None
    #: El último capítulo que había la última vez que se miró la ficha.
    seen_until:             Optional[str]                = None
    #: Lo leído. Es lo único que no se puede volver a pedir a ningún sitio.
    read:                   ChapterSet                   = field(default_factory=ChapterSet)
    last_read_key:          Optional[str]                = None
    last_read_at:           Optional[str]                = None
    resume_hidden:          bool                         = False
    is_favourite:           bool                         = False
    is_watching:            bool                         = False
    is_finished:            bool                         = False
    is_pending:             bool                         = False
    #: USER o APP: quién la dio por terminada. A lo del usuario no se le lleva la contraria.
    finished_by:            Optional[str]                = None
    #: El último número que había cuando el usuario deshizo un «terminada» automático.
    auto_finish_declined:   Optional[int]                = None
    #: De 0 a RATING_MAX, en medias estrellas. None es «sin calificar», que no es 0.
    rating:                 Optional[int]                = None
    volumes:                Dict[str, List[List[int]]]   = field(default_factory=dict)
    #: Dónde se buscó y no estaba, con la fecha.
    not_found_in:           Dict[MangaProviderId, str]   = field(default_factory=dict)
    #: Lo que el usuario dijo que no es esta obra: no se le vuelve a juntar.
    rejected_links:         Dict[MangaProviderId, List[str]] = field(default_factory=dict)
    created_at:             Optional[str]                = None
    updated_at:             Optional[str]                = None
    #: Lo que dice AniList de si ha acabado y cuándo se le preguntó: es un voto más, como el de un sitio.
    anilist_status:         Optional[PublicationStatus]  = None
    anilist_checked_at:     Optional[str]                = None
    #: Si se guardó con el contenido para adultos a la vista y era de ello: deja de verse al ocultarlo.
    is_adult:               bool                         = False
    id:                     Optional[int]                = None
    #: Sitio de last_read_key, si se ha abierto alguno.
    position:               Optional[ChapterProgress]    = None

    RATING_MAX: ClassVar[int] = 10

    @property
    def cover_name(self) -> str:
        """:return: Nombre de su carátula en disco. Lleva cuándo se creó porque una biblioteca nueva vuelve a contar desde el 1."""
        return f"{self.id}_{''.join(filter(str.isdigit, self.created_at))}" if self.created_at else str(self.id)

    # ------------------------------------------------------------------
    # Serialización
    # ------------------------------------------------------------------
    @classmethod
    def from_manga_info(cls, info: MangaInfo) -> "MangaRecord":
        """:return: Una obra sin estado ni progreso, con lo que cuenta de ella un proveedor."""
        chapters = ChapterSet(chapter.key for chapter in info.chapters or [])
        return cls(title=info.title, alt_titles=info.alt_titles, cover_url=info.cover_url, web_url=info.web_url,
                   synopsis=info.synopsis, genres=info.genres, authors=info.authors, artists=info.artists,
                   format=info.format, year=info.year, main_provider_id=info.provider_id,
                   external_ids=info.external_ids, chapters=chapters,
                   last_chapter_key=chapters.last_key() or info.last_chapter, is_adult=info.is_adult)

    def to_manga_info(self) -> MangaInfo:
        """:return: La obra como la daría un proveedor: para pintar su cabecera sin red o compararla con same_work()."""
        return MangaInfo(id=str(self.id), title=self.title, web_url=self.web_url or "", cover_url=self.cover_url,
                         alt_titles=self.alt_titles, synopsis=self.synopsis, genres=self.genres, authors=self.authors,
                         artists=self.artists, format=self.format, year=self.year, external_ids=self.external_ids,
                         last_chapter=self.last_chapter_key, provider_id=self.main_provider_id)

    def to_db_dict(self) -> Dict[TableField, Any]:
        """:return: Todas las columnas de la fila, menos id."""
        return {
            MangaField.TITLE:                   self.title,
            MangaField.ALT_TITLES:              dump_json(self.alt_titles),
            MangaField.COVER_URL:               self.cover_url,
            MangaField.WEB_URL:                 self.web_url,
            MangaField.SYNOPSIS:                self.synopsis,
            MangaField.GENRES:                  dump_json(self.genres),
            MangaField.AUTHORS:                 dump_json(self.authors),
            MangaField.ARTISTS:                 dump_json(self.artists),
            MangaField.FORMAT:                  to_value(self.format),
            MangaField.YEAR:                    self.year,
            MangaField.MAIN_PROVIDER_ID:        to_value(self.main_provider_id),
            MangaField.ANILIST_ID:              self.external_ids.anilist,
            MangaField.MAL_ID:                  self.external_ids.mal,
            MangaField.MANGAUPDATES_ID:         self.external_ids.mangaupdates,
            MangaField.IDS_CHECKED_AT:          self.ids_checked_at,
            MangaField.PUBLICATION_STATUS:      to_value(self.publication.status),
            MangaField.PUBLICATION_CHECKED_AT:  self.publication_checked_at,
            MangaField.PUBLICATION_REOPENED_AT: self.publication.reopened_at,
            MangaField.FINAL_CHAPTER:           self.publication.final_number,
            MangaField.CHAPTER_RANGES:          dump_json(self.chapters.to_json_value()),
            MangaField.LAST_CHAPTER_KEY:        self.last_chapter_key,
            MangaField.SEEN_UNTIL:              self.seen_until,
            MangaField.READ_CHAPTERS:           dump_json(self.read.to_json_value()),
            MangaField.LAST_READ_KEY:           self.last_read_key,
            MangaField.LAST_READ_AT:            self.last_read_at,
            MangaField.RESUME_HIDDEN:           int(self.resume_hidden),
            MangaField.IS_FAVOURITE:            int(self.is_favourite),
            MangaField.IS_WATCHING:             int(self.is_watching),
            MangaField.IS_FINISHED:             int(self.is_finished),
            MangaField.IS_PENDING:              int(self.is_pending),
            MangaField.FINISHED_BY:             self.finished_by,
            MangaField.AUTO_FINISH_DECLINED:    self.auto_finish_declined,
            MangaField.RATING:                  self.rating,
            MangaField.VOLUMES:                 dump_json(self.volumes),
            MangaField.NOT_FOUND_IN:            dump_json({p.value: day for p, day in self.not_found_in.items()}),
            MangaField.REJECTED_LINKS:          dump_json({p.value: ids for p, ids in self.rejected_links.items()}),
            MangaField.CREATED_AT:              self.created_at,
            MangaField.UPDATED_AT:              self.updated_at,
            MangaField.ANILIST_STATUS:          to_value(self.anilist_status),
            MangaField.ANILIST_CHECKED_AT:      self.anilist_checked_at,
            MangaField.IS_ADULT:                int(self.is_adult),
        }

    @classmethod
    def from_db_dict(cls, data: Dict[str, Any]) -> "MangaRecord":
        """:param data: Fila de MANGAS por nombre de columna. Una columna vacía o ilegible se queda en su valor por defecto."""
        def by_provider(column: TableField) -> Dict[MangaProviderId, Any]:
            pairs = ((to_enum(MangaProviderId, key), value) for key, value in (load_json(data[column.column], dict) or {}).items())
            return {provider_id: value for provider_id, value in pairs if provider_id is not None}

        rating = data[MangaField.RATING.column]
        return cls(
            id                     = data[MangaField.ID.column],
            title                  = data[MangaField.TITLE.column] or "",
            alt_titles             = load_json(data[MangaField.ALT_TITLES.column], list),
            cover_url              = data[MangaField.COVER_URL.column],
            web_url                = data[MangaField.WEB_URL.column],
            synopsis               = data[MangaField.SYNOPSIS.column],
            genres                 = load_json(data[MangaField.GENRES.column], list),
            authors                = load_json(data[MangaField.AUTHORS.column], list),
            artists                = load_json(data[MangaField.ARTISTS.column], list),
            format                 = to_enum(MangaFormat, data[MangaField.FORMAT.column]),
            year                   = data[MangaField.YEAR.column],
            main_provider_id       = to_enum(MangaProviderId, data[MangaField.MAIN_PROVIDER_ID.column]),
            external_ids           = ExternalIds(data[MangaField.ANILIST_ID.column], data[MangaField.MAL_ID.column],
                                                 data[MangaField.MANGAUPDATES_ID.column]),
            ids_checked_at         = data[MangaField.IDS_CHECKED_AT.column],
            publication            = Verdict(to_enum(PublicationStatus, data[MangaField.PUBLICATION_STATUS.column]),
                                             final_number=data[MangaField.FINAL_CHAPTER.column],
                                             reopened_at=data[MangaField.PUBLICATION_REOPENED_AT.column]),
            publication_checked_at = data[MangaField.PUBLICATION_CHECKED_AT.column],
            chapters               = ChapterSet.from_json_value(load_json(data[MangaField.CHAPTER_RANGES.column], dict)),
            last_chapter_key       = data[MangaField.LAST_CHAPTER_KEY.column],
            seen_until             = data[MangaField.SEEN_UNTIL.column],
            read                   = ChapterSet.from_json_value(load_json(data[MangaField.READ_CHAPTERS.column], dict)),
            last_read_key          = data[MangaField.LAST_READ_KEY.column],
            last_read_at           = data[MangaField.LAST_READ_AT.column],
            resume_hidden          = bool(data[MangaField.RESUME_HIDDEN.column]),
            is_favourite           = bool(data[MangaField.IS_FAVOURITE.column]),
            is_watching            = bool(data[MangaField.IS_WATCHING.column]),
            is_finished            = bool(data[MangaField.IS_FINISHED.column]),
            is_pending             = bool(data[MangaField.IS_PENDING.column]),
            finished_by            = data[MangaField.FINISHED_BY.column],
            auto_finish_declined   = data[MangaField.AUTO_FINISH_DECLINED.column],
            rating                 = rating if isinstance(rating, int) and 0 <= rating <= cls.RATING_MAX else None,
            volumes                = load_json(data[MangaField.VOLUMES.column], dict) or {},
            not_found_in           = by_provider(MangaField.NOT_FOUND_IN),
            rejected_links         = by_provider(MangaField.REJECTED_LINKS),
            created_at             = data[MangaField.CREATED_AT.column],
            updated_at             = data[MangaField.UPDATED_AT.column],
            anilist_status         = to_enum(PublicationStatus, data[MangaField.ANILIST_STATUS.column]),
            anilist_checked_at     = data[MangaField.ANILIST_CHECKED_AT.column],
            is_adult               = bool(data[MangaField.IS_ADULT.column]),
        )

    # ------------------------------------------------------------------
    # Progreso
    # ------------------------------------------------------------------
    @property
    def total_count(self) -> int:
        """:return: Capítulos que cuentan, entre todos los sitios."""
        return self.chapters.count()

    @property
    def read_count(self) -> int:
        """:return: Cuántos de ellos están leídos."""
        return self.chapters.count_read(self.read)

    @property
    def new_count(self) -> int:
        """:return: Cuántos han salido desde la última vez que se miró la ficha y siguen sin leer."""
        return self.chapters.count_new(self.seen_until, self.read)

    @property
    def library_status(self) -> Optional[LibraryStatus]:
        """:return: En cuál de las tres secciones que se excluyen está, o None."""
        return next((status for status in (LibraryStatus.WATCHING, LibraryStatus.FINISHED, LibraryStatus.PENDING)
                     if getattr(self, status.value)), None)

    def next_chapter(self) -> Optional[Tuple[str, Optional[ChapterProgress]]]:
        """Por dónde seguir: el capítulo que se dejó a medias o el siguiente sin leer.

        El siguiente se busca desde el último abierto, no desde el principio: quien
        empieza por el 86 después del anime no quiere oír «sigue por el 1».

        :return: Clave del capítulo y su sitio exacto (None si se empieza), o None si no queda nada por delante.
        """
        if self.position is not None and self.position.finished_at is None and self.last_read_key not in self.read:
            return self.last_read_key, self.position
        since = self.last_read_key
        if since is None or since.startswith("x:"):
            # Un extra sin número no dice por dónde se va: manda lo más avanzado que esté leído.
            since = self.read.last_key()
            if since is not None and since.startswith("x:"):
                since = None
        key = self.chapters.next_unread(self.read, since)
        return (key, None) if key is not None else None
