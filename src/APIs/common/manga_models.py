"""
Tipos comunes que devuelven todos los proveedores de manga. Ningún proveedor los
redefine: se importan siempre desde aquí.

En todos vale la misma regla: [] es «no tiene» y None es «no lo sé».
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.common"
__module__ = "manga_models.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional, Tuple

from APIs.common.models import PublicationStatus


class MangaProviderId(Enum):
    """Identificador de cada proveedor de manga, en el orden en que se prefieren.

    El valor es lo que se guarda en la base de datos: no se cambia nunca.
    LOCAL está reservado y no lo usa ningún proveedor.
    """
    LEERCAPITULO = "leercapitulo"
    MANHWAWEB = "manhwaweb"
    HEAVENMANGA = "heavenmanga"
    MANGADEX = "mangadex"
    INMANGA = "inmanga"
    ANIMEBBG = "animebbg"
    LOCAL = "local"


class MangaFormat(Enum):
    """Tipo de obra según su origen."""
    MANGA = "manga"
    MANHWA = "manhwa"
    MANHUA = "manhua"
    ONE_SHOT = "one-shot"


class MangaOrder(Enum):
    """Criterios de orden de un listado. RELEVANCE es el que ofrezca el sitio por defecto."""
    RELEVANCE = "relevance"
    TITLE = "title"
    POPULARITY = "popularity"
    RECENT = "recent"


class Capability(Enum):
    """Lo que un sitio sabe hacer además de buscar por texto y dar una ficha.

    FORMATS es filtrar su catálogo por el tipo de obra: manga, manhwa o manhua. VOLUMES,
    repartir los capítulos en tomos, y PAGE_SIZES, decir cuánto mide cada página de un
    capítulo sin tener que bajarlas.
    """
    LATEST = "latest"
    GENRES = "genres"
    FORMATS = "formats"
    ORDER_TITLE = "order-title"
    ORDER_POPULARITY = "order-popularity"
    ORDER_RECENT = "order-recent"
    VOLUMES = "volumes"
    PAGE_SIZES = "page-sizes"


class MangaGenre(Enum):
    """Catálogo común de géneros, con el mismo valor que AnimeGenreFilter donde coinciden.

    Solo están los géneros por los que saben filtrar al menos dos sitios. Cada
    proveedor traduce los suyos; quien consume la API nunca ve los slugs del sitio.
    """
    ACCIÓN = "accion"
    APOCALÍPTICO = "apocaliptico"
    ARTES_MARCIALES = "artes-marciales"
    AVENTURA = "aventura"
    CIENCIA_FICCIÓN = "ciencia-ficcion"
    COCINA = "cocina"
    COMEDIA = "comedia"
    CRIMEN = "crimen"
    CULTIVO = "cultivo"
    DEMONIOS = "demonios"
    DEPORTES = "deportes"
    DRAMA = "drama"
    ECCHI = "ecchi"
    ESCOLARES = "escolares"
    FANTASÍA = "fantasia"
    GORE = "gore"
    HAREM = "harem"
    HISTÓRICO = "historico"
    ISEKAI = "isekai"
    JOSEI = "josei"
    JUEGOS = "juegos"
    MAGIA = "magia"
    MECHA = "mecha"
    MEDICINA = "medicina"
    MILITAR = "militar"
    MISTERIO = "misterio"
    MÚSICA = "musica"
    PARODIA = "parodia"
    POLICÍA = "policia"
    PSICOLÓGICO = "psicologico"
    RECUENTOS_DE_LA_VIDA = "recuentos-de-la-vida"
    REENCARNACIÓN = "reencarnacion"
    ROMANCE = "romance"
    SAMURAI = "samurai"
    SEINEN = "seinen"
    SHOUJO = "shoujo"
    SHOUNEN = "shounen"
    SISTEMA_DE_NIVELES = "sistema-de-niveles"
    SOBRENATURAL = "sobrenatural"
    SUPERPODERES = "superpoderes"
    SUPERVIVENCIA = "supervivencia"
    TERROR = "terror"
    THRILLER = "thriller"
    TRAGEDIA = "tragedia"
    VAMPIROS = "vampiros"
    VENGANZA = "venganza"
    VIAJES_EN_EL_TIEMPO = "viajes-en-el-tiempo"
    YAOI = "yaoi"
    YURI = "yuri"
    ZOMBIS = "zombis"


@dataclass(frozen=True)
class ExternalIds:
    """Identificadores de una obra en catálogos ajenos a los proveedores."""
    anilist: Optional[int] = None
    mal: Optional[int] = None
    mangaupdates: Optional[int] = None


@dataclass
class ChapterInfo:
    """Capítulo de una obra en un sitio concreto.

    key es la clave normalizada con la que se compara entre sitios; number, el
    texto tal como lo da el sitio; chapter_id, lo que ese sitio necesita para dar
    las páginas. external_url indica que solo se lee en la web oficial. published_at
    es un día (AAAA-MM-DD) y released_at, el momento exacto en ISO-8601: solo lo
    llevan los capítulos de una portada, y si el sitio lo dice.
    """
    key: str
    number: Optional[str]
    chapter_id: str
    web_url: str
    title: Optional[str] = None
    volume: Optional[str] = None
    language: Optional[str] = None
    group: Optional[str] = None
    published_at: Optional[str] = None
    external_url: Optional[str] = None
    provider_id: Optional[MangaProviderId] = None
    released_at: Optional[str] = None


@dataclass
class RelatedManga:
    """Obra relacionada con otra; relation es el texto que da el sitio."""
    id: str
    title: str
    relation: str
    cover_url: Optional[str] = None
    year: Optional[int] = None
    is_adult: bool = False


@dataclass
class MangaInfo:
    """Obra tal como la sirve un proveedor.

    chapters es la lista completa y vale None si hay que pedirla aparte.
    latest_chapters son solo los últimos que enseña un listado: nunca sustituye a
    chapters. declared_status es lo que dice el sitio, una pista y no la verdad.
    by_name_only es lo que no llega a ser para adultos, pero su sitio solo enseña si
    se busca por su nombre.
    """
    id: str
    title: str
    web_url: str
    cover_url: Optional[str] = None
    alt_titles: Optional[List[str]] = None
    synopsis: Optional[str] = None
    genres: Optional[List[str]] = None
    authors: Optional[List[str]] = None
    artists: Optional[List[str]] = None
    format: Optional[MangaFormat] = None
    year: Optional[int] = None
    declared_status: Optional[PublicationStatus] = None
    external_ids: ExternalIds = field(default_factory=ExternalIds)
    last_chapter: Optional[str] = None
    chapters: Optional[List[ChapterInfo]] = None
    latest_chapters: Optional[List[ChapterInfo]] = None
    related: Optional[List[RelatedManga]] = None
    provider_id: Optional[MangaProviderId] = None
    is_adult: bool = False
    by_name_only: bool = False


@dataclass
class SearchPage:
    """Una página de un listado. No hay total: no todos los sitios lo dicen."""
    items: List[MangaInfo]
    has_more: bool = False


@dataclass(frozen=True)
class Suspect:
    """Obra que su sitio insinúa que es para adultos sin decirlo.

    is_adult es lo que se ha averiguado fuera, o None si no se sabe. checked_at es el día en
    que se preguntó, en AAAA-MM-DD; None si aún no se ha hecho. is_among_adults es si se sabe que
    sus personajes lo son, y None si no se ha preguntado: solo importa si in_school. is_boys_love,
    si es un manhwa de ese género: de esos hay otro sitio que dice cuáles son para adultos.
    """
    title: str
    is_adult: Optional[bool] = None
    checked_at: Optional[str] = None
    is_among_adults: Optional[bool] = None
    is_boys_love: bool = False
    in_school: bool = False


@dataclass(frozen=True)
class BarredWork:
    """Obra que no se enseña nunca, con lo que hace falta para reconocerla en otro sitio.

    is_adult es None si su sitio no dice claramente que sea para adultos y no se ha averiguado:
    mientras tanto no se enseña. Con False se ha sabido que no lo es, y sí se puede enseñar.
    """
    titles: Tuple[str, ...]
    anilist_id: Optional[int] = None
    is_adult: Optional[bool] = True


@dataclass
class PageReport:
    """Resultado de descargar una imagen, para los sitios que piden que se les cuente."""
    url: str
    success: bool
    cached: bool
    bytes: int
    duration_ms: int


@dataclass
class ChapterPages:
    """Páginas de un capítulo, con las cabeceras que exige ese sitio y ningún otro.

    Se piden al abrir el capítulo y nunca se guardan: hay direcciones que caducan.
    renew vuelve a pedirlas, report cuenta cómo fue una descarga y fetch sustituye
    a HTTP; los tres son opcionales. sizes es el ancho y el alto de cada página, si
    el sitio lo dice antes de bajarlas.
    """
    urls: List[str]
    headers: Dict[str, str]
    provider_id: MangaProviderId
    chapter_key: str
    web_url: str
    expires_at: Optional[float] = None
    renew: Optional[Callable[[], "ChapterPages"]] = None
    report: Optional[Callable[[PageReport], None]] = None
    fetch: Optional[Callable[[int], bytes]] = None
    sizes: Optional[List[Tuple[int, int]]] = None
