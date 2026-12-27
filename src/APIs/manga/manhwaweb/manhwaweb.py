"""
manhwaweb.com, a través de la API JSON que usa su propia web.

Particularidades del sitio:
- Las imágenes, carátulas incluidas, dan 403 sin el Referer de la web.
- En algunas obras los enlaces de capítulo llevan otro id que el de la obra; con
  el de la obra contesta igual.
- Mezcla novelas con los mangas: no se enseñan.
- Lo que es para adultos va marcado y las novedades vienen ya separadas. Es más de un tercio
  de su catálogo y se puede pedir suelto: sirve para saber qué es para adultos en otro sitio.
- Una ficha puede existir sin ningún capítulo.
- A las obras sin carátula les pone un cartel que lo dice.
- Las fechas de lo antiguo son las de una carga masiva.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.manga.manhwaweb"
__module__ = "manhwaweb.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import time
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from APIs.common.manga_models import (Capability, ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo,
                                      MangaOrder, MangaProviderId, PublicationStatus, SearchPage)
from APIs.common.manga_provider_mgr import AdultContentError, MangaProvider, UnsupportedError
from APIs.common.manga_rules import chapter_key, clean_text
from utils.site_client import BROWSER_USER_AGENT, SiteClient, SiteError

BASE_URL = "https://manhwaweb.com"
API_URL = "https://api.manhwaweb.com"

_GENRE_CODES: Dict[MangaGenre, int] = {
    MangaGenre.ACCIÓN: 3,
    MangaGenre.APOCALÍPTICO: 38,
    MangaGenre.ARTES_MARCIALES: 39,
    MangaGenre.AVENTURA: 29,
    MangaGenre.CIENCIA_FICCIÓN: 33,
    MangaGenre.COMEDIA: 18,
    MangaGenre.CULTIVO: 35,
    MangaGenre.DRAMA: 1,
    MangaGenre.ECCHI: 30,
    MangaGenre.ESCOLARES: 15,
    MangaGenre.FANTASÍA: 23,
    MangaGenre.GORE: 34,
    MangaGenre.HAREM: 6,
    MangaGenre.MAGIA: 49,
    MangaGenre.MILITAR: 12,
    MangaGenre.MISTERIO: 46,
    MangaGenre.PSICOLÓGICO: 43,
    MangaGenre.RECUENTOS_DE_LA_VIDA: 42,
    MangaGenre.REENCARNACIÓN: 41,
    MangaGenre.ROMANCE: 2,
    MangaGenre.SISTEMA_DE_NIVELES: 37,
    MangaGenre.SOBRENATURAL: 31,
    MangaGenre.SUPERPODERES: 40,
    MangaGenre.TERROR: 32,
    MangaGenre.THRILLER: 44,
    MangaGenre.TRAGEDIA: 25,
    MangaGenre.VENGANZA: 5,
    MangaGenre.YAOI: 45,
    MangaGenre.YURI: 27,
}
_GENRES_FROM_CODE = {code: genre for genre, code in _GENRE_CODES.items()}

# La demografía va en su propio parámetro y solo admite una.
_DEMOGRAPHICS: Dict[MangaGenre, str] = {MangaGenre.JOSEI: "josei", MangaGenre.SEINEN: "seinen",
                                        MangaGenre.SHOUJO: "shojo", MangaGenre.SHOUNEN: "shonen"}
_GENRES_FROM_DEMOGRAPHIC = {slug: genre for genre, slug in _DEMOGRAPHICS.items()}

_ORDERS = {MangaOrder.RELEVANCE: ("popularidad", "desc"), MangaOrder.POPULARITY: ("popularidad", "desc"),
           MangaOrder.TITLE: ("alfabetico", "asc")}

_STATUSES = {"publicandose": PublicationStatus.ONGOING, "finalizado": PublicationStatus.FINISHED,
             "pausado": PublicationStatus.PAUSED, "cancelado": PublicationStatus.CANCELLED}
_FORMATS = {"manga": MangaFormat.MANGA, "manhwa": MangaFormat.MANHWA, "manhua": MangaFormat.MANHUA,
            "one_shot": MangaFormat.ONE_SHOT}
_FORMAT_CODES = {work_format: code for code, work_format in _FORMATS.items()}
_NOVEL = "novela"
_NO_COVER = "sin_portada"

_LATEST_CHAPTERS = 3
_MARKED_DAYS = 7
# Muy por encima de las que tiene: solo evita un recorrido sin fin si la paginación cambia.
_MAX_PAGES = 200


class ManhwaWeb(MangaProvider):
    """Proveedor de manhwaweb.com. El id de una obra es su real_id."""

    PROVIDER_ID = MangaProviderId.MANHWAWEB
    PROVIDER_NAME = "ManhwaWeb"
    PROVIDER_SHORT_NAME = "MW"
    BASE_URL = BASE_URL
    CAPABILITIES = frozenset({Capability.LATEST, Capability.GENRES, Capability.FORMATS, Capability.ORDER_TITLE,
                              Capability.ORDER_POPULARITY})

    def __init__(self):
        self.__client = SiteClient(API_URL, BROWSER_USER_AGENT, self.REQUEST_SPACING_S,
                                   headers={"Referer": f"{BASE_URL}/", "Accept-Language": "es-ES,es;q=0.9"})
        #: Los títulos de lo que marca como para adultos, y de qué día es la lista.
        self.__marked: Tuple[Optional[date], List[Tuple[Tuple[str, ...], bool]]] = (None, [])

    # ------------------------------------------------------------------
    # Contrato
    # ------------------------------------------------------------------

    def get_latest_updates(self, page: int = 1) -> SearchPage:
        """Novedades en español, agrupadas por obra. No hay página 2.

        El sitio lista capítulos sueltos sin su versión, así que chapter_id es el
        de la primera: para abrir uno, mejor buscar su clave en la ficha.
        """
        if page > 1:
            return SearchPage([])
        works: Dict[str, MangaInfo] = {}
        for entry in self.__json("/latest/new-manhwa")["manhwas"]["manhwas_esp"]:
            if entry.get("_tipo") == _NOVEL:
                continue
            manga_id = entry["id_manhwa"]
            work = works.setdefault(manga_id, MangaInfo(
                id=manga_id, title=clean_text(entry["name_manhwa"]), web_url=self.__web_url(manga_id),
                cover_url=self.__cover_url(entry.get("img")), format=_FORMATS.get(entry.get("_tipo")), latest_chapters=[]))
            if len(work.latest_chapters) < _LATEST_CHAPTERS:
                chapter_id = f"{manga_id}-{entry['chapter']}_01"
                work.latest_chapters.append(ChapterInfo(
                    key=chapter_key(entry["chapter"]), number=str(entry["chapter"]), chapter_id=chapter_id,
                    web_url=f"{BASE_URL}/leer/{chapter_id}", group=clean_text(entry.get("gru_name")) or None,
                    published_at=self.__date(entry.get("create")), released_at=self.__moment(entry.get("create"))))
                work.last_chapter = work.latest_chapters[0].key
        return SearchPage(list(works.values()))

    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        return self.__library(page, MangaOrder.RELEVANCE, query=query)

    def search_by_genres_and_order(self, genres: List[MangaGenre], order: MangaOrder = MangaOrder.RELEVANCE,
                                   page: int = 1, work_format: Optional[MangaFormat] = None) -> SearchPage:
        if order not in _ORDERS:
            raise UnsupportedError("ManhwaWeb no ordena por lo más reciente")
        codes, demographic = self.__genre_params(genres)
        return self.__library(page, order, genres=codes, demographic=demographic, kind=_FORMAT_CODES.get(work_format, ""))

    def can_combine(self, genres: List[MangaGenre]) -> bool:
        try:
            self.__genre_params(genres)
        except UnsupportedError:
            return False
        return True

    @staticmethod
    def __genre_params(genres: List[MangaGenre]) -> Tuple[str, str]:
        """:return: Los géneros y la demografía como los pide su catálogo. Lanza UnsupportedError si no puede con ellos."""
        demographics = [_DEMOGRAPHICS[genre] for genre in genres if genre in _DEMOGRAPHICS]
        if len(demographics) > 1:
            raise UnsupportedError("ManhwaWeb no combina dos demografías")
        others = [genre for genre in genres if genre not in _DEMOGRAPHICS]
        unknown = [genre.value for genre in others if genre not in _GENRE_CODES]
        if unknown:
            raise UnsupportedError(f"ManhwaWeb no filtra por el género «{unknown[0]}»")
        return "a".join(str(_GENRE_CODES[genre]) for genre in others), "".join(demographics)

    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha con todos sus capítulos, en una sola petición. Lanza AdultContentError si es para adultos."""
        data = self.__json(f"/manhwa/see/{manga_id}")
        if data.get("_erotico") == "si":
            raise AdultContentError("es para adultos y no se enseña")
        real_id = data["real_id"]
        chapters = [chapter for entry in reversed(data["chapters"]) for chapter in self.__versions(real_id, entry)]
        title = clean_text(data["the_real_name"])
        alternatives = map(clean_text, [data.get("name_esp"), *(data.get("others_name") or []), data.get("name_raw")])
        # En la ficha los géneros llegan como {"18": "Comedia"}.
        codes = [int(code) for category in data.get("_categoris") or [] for code in category]
        return MangaInfo(
            id=real_id, title=title, web_url=self.__web_url(real_id), cover_url=self.__cover_url(data.get("_imagen")),
            alt_titles=[text for text in dict.fromkeys(alternatives) if text and text != title],
            synopsis=(data.get("_sinopsis") or "").strip() or None,
            genres=self.__genres(codes, data.get("_demografi")),
            authors=self.__names(data.get("autor")), artists=self.__names(data.get("artista")),
            format=_FORMATS.get(data.get("_tipo")), declared_status=_STATUSES.get(data.get("_status")),
            last_chapter=chapters[0].key if chapters else None, chapters=chapters)

    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        data = self.__json(f"/chapters/see_new/{chapter.chapter_id}")
        return ChapterPages(urls=list(data["img"]), headers=self.image_headers(), provider_id=self.PROVIDER_ID,
                            chapter_key=chapter.key, web_url=chapter.web_url)

    def image_headers(self) -> Dict[str, str]:
        """:return: Las de la web: sin el Referer, sus imágenes dan 403."""
        return {"User-Agent": BROWSER_USER_AGENT, "Referer": f"{BASE_URL}/"}

    # ------------------------------------------------------------------
    # Lo que marca como para adultos
    # ------------------------------------------------------------------

    def refresh_marked(self) -> bool:
        """Recorre su catálogo para adultos. Son unas 42 peticiones."""
        listed_on, _ = self.__marked
        if listed_on is not None and (date.today() - listed_on).days < _MARKED_DAYS:
            return False
        marked: List[Tuple[Tuple[str, ...], bool]] = []
        school = _GENRE_CODES[MangaGenre.ESCOLARES]
        for page in range(_MAX_PAGES):
            data = self.__catalogue_page(page, MangaOrder.TITLE, adults=True)
            # La novela de la que sale un manga se llama igual y puede ser mucho más explícita.
            marked += [(tuple(dict.fromkeys(filter(None, (clean_text(entry["the_real_name"]), clean_text(entry.get("name_esp")))))),
                        school in (entry.get("_categoris") or []))
                       for entry in data["data"] if entry.get("_erotico") == "si" and entry.get("_tipo") != _NOVEL]
            if not data["next"]:
                break
        if not marked:
            raise SiteError("parse", "su catálogo para adultos no tiene la forma esperada")
        self.__marked = date.today(), marked
        return True

    def marked_adults(self) -> List[Tuple[Tuple[str, ...], bool]]:
        return self.__marked[1]

    def export_state(self) -> Optional[dict]:
        listed_on, marked = self.__marked
        return {"marked_on": listed_on.isoformat(), "marked": [[list(titles), in_school] for titles, in_school in marked]} if listed_on is not None else None

    def restore_state(self, state: Optional[dict]) -> None:
        try:
            marked = [(tuple(titles), in_school) for titles, in_school in state["marked"]]
            # En el estado de otra versión eran solo los títulos, y faltaban los que no son manhwa: se vuelve a pedir.
            if all(isinstance(in_school, bool) for _, in_school in marked):
                self.__marked = date.fromisoformat(state["marked_on"]), marked
        except (KeyError, TypeError, ValueError):
            pass

    # ------------------------------------------------------------------
    # Lectura del JSON
    # ------------------------------------------------------------------

    def __json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        response = self.__client.get(path, params=params)
        try:
            data = response.json()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise SiteError("parse", "no ha contestado con los datos esperados")
        return data

    def __library(self, page: int, order: MangaOrder, query: str = "", genres: str = "",
                  demographic: str = "", kind: str = "") -> SearchPage:
        """Una página del catálogo, ya sin lo que no se enseña."""
        data = self.__catalogue_page(page - 1, order, query=query, genres=genres, demographic=demographic, kind=kind)
        items = [MangaInfo(
            id=entry["real_id"], title=clean_text(entry["the_real_name"]), web_url=self.__web_url(entry["real_id"]),
            cover_url=self.__cover_url(entry.get("_imagen")),
            alt_titles=[name for name in [clean_text(entry.get("name_esp"))] if name and name != clean_text(entry["the_real_name"])],
            genres=self.__genres(entry.get("_categoris") or [], entry.get("_demografi")),
            format=_FORMATS.get(entry.get("_tipo")), declared_status=_STATUSES.get(entry.get("_status")),
            last_chapter=chapter_key(entry["_numero_cap"]) if entry.get("_numero_cap") else None)
            for entry in data["data"] if entry.get("_erotico") != "si" and entry.get("_tipo") != _NOVEL]
        return SearchPage(items, bool(data["next"]))

    def __catalogue_page(self, page: int, order: MangaOrder, query: str = "", genres: str = "",
                         demographic: str = "", kind: str = "", adults: bool = False) -> Dict[str, Any]:
        """:param page: Desde 0, como las cuenta el sitio.
        :param adults: Si se piden las que son para adultos, y solo ellas.
        """
        order_item, order_dir = _ORDERS[order]
        return self.__json("/manhwa/library", {
            "buscar": query, "tipo": kind, "demografia": demographic, "estado": "", "erotico": "si" if adults else "no", "generes": genres,
            "order_item": order_item, "order_dir": order_dir, "page": page})

    def __versions(self, real_id: str, entry: Dict[str, Any]) -> Iterable[ChapterInfo]:
        """Las versiones publicadas de un capítulo, una por grupo que lo ha traducido."""
        for version in entry.get("versions") or []:
            created = version.get("create")
            # Sin fecha, o con una futura, el capítulo está preparado pero no publicado.
            if not version.get("link") or not created or created / 1000 > time.time():
                continue
            suffix = version["link"].rstrip("/").rsplit("-", 1)[-1]
            yield ChapterInfo(
                key=chapter_key(entry["chapter"]), number=str(entry["chapter"]), chapter_id=f"{real_id}-{suffix}",
                web_url=version["link"], group=", ".join(self.__names(version.get("joint")) or []) or None,
                published_at=self.__date(created))

    @staticmethod
    def __genres(codes: Iterable[int], demographic: Optional[str]) -> List[str]:
        genres = [_GENRES_FROM_CODE.get(code) for code in codes] + [_GENRES_FROM_DEMOGRAPHIC.get(demographic)]
        return [genre.value for genre in dict.fromkeys(genres) if genre is not None]

    @staticmethod
    def __cover_url(url: Optional[str]) -> Optional[str]:
        """:return: La carátula, o None si es el cartel que ponen a las que no la tienen: así se usa la de otro sitio."""
        return url if url and _NO_COVER not in url else None

    @staticmethod
    def __names(people: Optional[List[Dict[str, Any]]]) -> Optional[List[str]]:
        """:return: Nombres sin repetir; None si el sitio no dice ninguno."""
        return list(dict.fromkeys(filter(None, (clean_text(person.get("name")) for person in people or [])))) or None

    @staticmethod
    def __date(milliseconds: Optional[int]) -> Optional[str]:
        return date.fromtimestamp(milliseconds / 1000).isoformat() if milliseconds else None

    @staticmethod
    def __moment(milliseconds: Optional[int]) -> Optional[str]:
        return datetime.fromtimestamp(milliseconds / 1000).isoformat(timespec="minutes") if milliseconds else None

    @staticmethod
    def __web_url(real_id: str) -> str:
        return f"{BASE_URL}/manhwa/{real_id}"


class ManhwaWebSingleton:
    __instance = None

    def __new__(cls):
        if ManhwaWebSingleton.__instance is None:
            ManhwaWebSingleton.__instance = ManhwaWeb()
        return ManhwaWebSingleton.__instance
