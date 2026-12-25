"""
animebbg.net, el catálogo de cómics de un foro XenForo. Todo HTML.

Particularidades del sitio:
- Su catálogo es pequeño, unos cientos de obras, pero suele tener en páginas sueltas
  lo que otros sirven en tiras pegadas.
- Dice cuánto mide cada página en el propio HTML, sin bajar ninguna.
- La ficha trae los capítulos de 100 en 100.
- Los adelantos cuestan créditos del sitio: no salen en la lista y aquí no se enseñan.
- Lo que es para adultos está oculto mientras no se pida expresamente, y no se pide.
- Con dos géneros da las obras que tengan cualquiera de ellos, no los dos.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.manga.animebbg"
__module__ = "animebbg.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from APIs.common.manga_models import (Capability, ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo,
                                      MangaOrder, MangaProviderId, PublicationStatus, SearchPage)
from APIs.common.manga_provider_mgr import MangaProvider, UnsupportedError
from APIs.common.manga_rules import chapter_key, clean_text
from utils.site_client import BROWSER_USER_AGENT, SiteClient, SiteError

BASE_URL = "https://animebbg.net"

_GENRE_CODES: Dict[MangaGenre, int] = {
    MangaGenre.ACCIÓN: 1,
    MangaGenre.APOCALÍPTICO: 43,
    MangaGenre.ARTES_MARCIALES: 24,
    MangaGenre.AVENTURA: 2,
    MangaGenre.CIENCIA_FICCIÓN: 4,
    MangaGenre.COCINA: 45,
    MangaGenre.COMEDIA: 5,
    MangaGenre.CRIMEN: 16,
    MangaGenre.CULTIVO: 26,
    MangaGenre.DEMONIOS: 27,
    MangaGenre.DEPORTES: 17,
    MangaGenre.DRAMA: 6,
    MangaGenre.ESCOLARES: 28,
    MangaGenre.FANTASÍA: 7,
    MangaGenre.HAREM: 29,
    MangaGenre.HISTÓRICO: 19,
    MangaGenre.ISEKAI: 30,
    MangaGenre.MAGIA: 31,
    MangaGenre.MECHA: 54,
    MangaGenre.MILITAR: 56,
    MangaGenre.MISTERIO: 9,
    MangaGenre.PSICOLÓGICO: 11,
    MangaGenre.RECUENTOS_DE_LA_VIDA: 13,
    MangaGenre.REENCARNACIÓN: 34,
    MangaGenre.ROMANCE: 12,
    MangaGenre.SAMURAI: 61,
    MangaGenre.SISTEMA_DE_NIVELES: 36,
    MangaGenre.SUPERPODERES: 37,
    MangaGenre.SUPERVIVENCIA: 38,
    MangaGenre.TERROR: 8,
    MangaGenre.THRILLER: 14,
    MangaGenre.TRAGEDIA: 21,
    MangaGenre.VENGANZA: 40,
    MangaGenre.VIAJES_EN_EL_TIEMPO: 64,
    MangaGenre.YAOI: 15,
    MangaGenre.YURI: 18,
    MangaGenre.ZOMBIS: 65,
}
# Cómo se lee cada género en una tarjeta o en una ficha; la demografía va aparte, como un sello.
_GENRES_FROM_NAME: Dict[str, MangaGenre] = {
    "acción": MangaGenre.ACCIÓN, "apocalíptico": MangaGenre.APOCALÍPTICO, "artes marciales": MangaGenre.ARTES_MARCIALES,
    "aventura": MangaGenre.AVENTURA, "ciencia ficción": MangaGenre.CIENCIA_FICCIÓN, "cocina": MangaGenre.COCINA,
    "comedia": MangaGenre.COMEDIA, "crimen": MangaGenre.CRIMEN, "cultivo": MangaGenre.CULTIVO, "wuxia": MangaGenre.CULTIVO,
    "demonio": MangaGenre.DEMONIOS, "deportes": MangaGenre.DEPORTES, "drama": MangaGenre.DRAMA,
    "escolar": MangaGenre.ESCOLARES, "fantasía": MangaGenre.FANTASÍA, "harem": MangaGenre.HAREM,
    "histórico": MangaGenre.HISTÓRICO, "isekai": MangaGenre.ISEKAI, "magia": MangaGenre.MAGIA, "mecha": MangaGenre.MECHA,
    "militar": MangaGenre.MILITAR, "misterio": MangaGenre.MISTERIO, "psicológico": MangaGenre.PSICOLÓGICO,
    "slice of life": MangaGenre.RECUENTOS_DE_LA_VIDA, "reencarnación": MangaGenre.REENCARNACIÓN,
    "romance": MangaGenre.ROMANCE, "samurái": MangaGenre.SAMURAI, "sistema": MangaGenre.SISTEMA_DE_NIVELES,
    "superpoderes": MangaGenre.SUPERPODERES, "supervivencia": MangaGenre.SUPERVIVENCIA, "horror": MangaGenre.TERROR,
    "thriller": MangaGenre.THRILLER, "tragedia": MangaGenre.TRAGEDIA, "venganza": MangaGenre.VENGANZA,
    "viaje en el tiempo": MangaGenre.VIAJES_EN_EL_TIEMPO, "boys' love": MangaGenre.YAOI, "girls' love": MangaGenre.YURI,
    "zombi": MangaGenre.ZOMBIS, "josei": MangaGenre.JOSEI, "seinen": MangaGenre.SEINEN, "shoujo": MangaGenre.SHOUJO,
    "shounen": MangaGenre.SHOUNEN,
}

_ORDERS = {MangaOrder.RELEVANCE: "follows", MangaOrder.POPULARITY: "follows", MangaOrder.TITLE: "az"}
_STATUSES = {"is-ongoing": PublicationStatus.ONGOING, "is-completed": PublicationStatus.FINISHED,
             "is-hiatus": PublicationStatus.PAUSED, "is-cancelled": PublicationStatus.CANCELLED}
_FORMATS = {"manga": MangaFormat.MANGA, "manhwa": MangaFormat.MANHWA, "manhua": MangaFormat.MANHUA}
_FORMAT_SLUGS = {work_format: slug for slug, work_format in _FORMATS.items()}

_LATEST_CHAPTERS = 3
#: Muy por encima de lo que tiene la obra más larga: solo evita un recorrido sin fin si cambia la paginación.
_MAX_CHAPTER_PAGES = 30
_CHAPTER_NUMBER = re.compile(r"(?i)cap\.?\s*(.+)$")


class AnimeBBG(MangaProvider):
    """Proveedor de animebbg.net. El id de una obra es «slug.número», como en su dirección."""

    PROVIDER_ID = MangaProviderId.ANIMEBBG
    PROVIDER_NAME = "AnimeBBG"
    PROVIDER_SHORT_NAME = "AB"
    BASE_URL = BASE_URL
    CAPABILITIES = frozenset({Capability.LATEST, Capability.GENRES, Capability.FORMATS, Capability.ORDER_TITLE,
                              Capability.ORDER_POPULARITY, Capability.PAGE_SIZES})
    LARGE_CATALOGUE = False

    def __init__(self):
        self.__client = SiteClient(BASE_URL, BROWSER_USER_AGENT, self.REQUEST_SPACING_S,
                                   headers={"Accept-Language": "es-ES,es;q=0.9"})

    # ------------------------------------------------------------------
    # Contrato
    # ------------------------------------------------------------------

    def get_latest_updates(self, page: int = 1) -> SearchPage:
        """Lo último publicado, sin los adelantos de pago. Son pocas obras y no hay página 2."""
        if page > 1:
            return SearchPage([])
        cards = self.__soup("/").select("#abbgUpdPanel-pub .h2-upd-card")
        if not cards:
            raise SiteError("parse", "la portada no tiene la forma esperada")
        items = []
        for card in cards:
            link = card.select_one(".h2-upd-title a")
            chapters = []
            for row in card.select(".h2-upd-ch a:not([data-abbg-unlock])")[:_LATEST_CHAPTERS]:
                number = clean_text(row.select_one(".num").get_text())
                day, moment = self.__date(row.select_one("time"))
                chapters.append(ChapterInfo(key=chapter_key(number), number=number, chapter_id=self.__last_part(row["href"]),
                                            web_url=urljoin(BASE_URL, row["href"]), published_at=day, released_at=moment))
            if chapters:
                items.append(MangaInfo(id=self.__last_part(link["href"]), title=clean_text(link.get_text()),
                                       web_url=urljoin(BASE_URL, link["href"]), cover_url=self.__cover_url(card),
                                       last_chapter=chapters[0].key, latest_chapters=chapters))
        return SearchPage(items)

    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        return self.__catalogue({"q": query}, page)

    def search_by_genres_and_order(self, genres: List[MangaGenre], order: MangaOrder = MangaOrder.RELEVANCE,
                                   page: int = 1, work_format: Optional[MangaFormat] = None) -> SearchPage:
        if order not in _ORDERS:
            raise UnsupportedError("AnimeBBG no ordena por lo más reciente")
        unknown = [genre.value for genre in genres if genre not in _GENRE_CODES]
        if unknown:
            raise UnsupportedError(f"AnimeBBG no filtra por el género «{unknown[0]}»")
        if len(genres) > 1:
            raise UnsupportedError("AnimeBBG no combina géneros")
        if work_format is not None and work_format not in _FORMAT_SLUGS:
            raise UnsupportedError(f"AnimeBBG no separa las obras de tipo «{work_format.value}»")
        return self.__catalogue({"order": _ORDERS[order], **({"genres[]": _GENRE_CODES[genres[0]]} if genres else {}),
                                 **({"origins[]": _FORMAT_SLUGS[work_format]} if work_format is not None else {})}, page)

    def can_combine(self, genres: List[MangaGenre]) -> bool:
        return len(genres) == 1 and genres[0] in _GENRE_CODES

    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha con todos sus capítulos. Es una petición por cada 100."""
        soup = self.__soup(f"/obras/{manga_id}/")
        title = soup.select_one("h1.abbgFicha-title")
        if title is None:
            raise SiteError("parse", "la ficha no tiene la forma esperada")
        chapters, page = self.__chapters(soup), soup
        for number in range(2, _MAX_CHAPTER_PAGES + 1):
            if page.select_one(".abbgChPagenav a.pageNav-jump--next") is None:
                break
            page = self.__soup(f"/obras/{manga_id}/", {"page": number})
            chapters += self.__chapters(page)

        header, synopsis = soup.select_one(".abbgFicha-hero") or soup, soup.select_one(".abbgFicha-synopsis")
        origin, alternatives = header.select_one(".abbgFlagWrap[title]"), header.select_one(".abbgFicha-heroSub")
        return MangaInfo(
            id=manga_id, title=clean_text(title.get_text()), web_url=f"{BASE_URL}/obras/{manga_id}/",
            cover_url=self.__cover_url(header.select_one(".abbgFicha-cover") or header),
            alt_titles=[text for text in map(clean_text, alternatives.get_text().split("·")) if text] if alternatives else [],
            synopsis=synopsis.get_text().strip() or None if synopsis else None,
            genres=self.__genres(header.select(".abbgFicha-badges .abbgChip, .abbgFicha-chips a")),
            authors=self.__people(header, ".abbgCredit-pair", "guionista", "autor"),
            artists=self.__people(header, ".abbgCredit-pair", "dibujante", "autor"),
            format=_FORMATS.get(origin["title"].lower()) if origin else None,
            declared_status=self.__status(header.select_one(".abbgChip--status")),
            last_chapter=chapters[0].key if chapters else None, chapters=chapters)

    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        soup = self.__soup(f"/obras/{manga_id}/leer/{chapter.chapter_id}/")
        images = soup.select("img.abbgReader-img[src]")
        if not images:
            raise SiteError("parse", "el capítulo no tiene la forma esperada")
        sizes = [(int(image.get("width") or 0), int(image.get("height") or 0)) for image in images]
        return ChapterPages(urls=[urljoin(BASE_URL, image["src"]) for image in images], headers=self.image_headers(),
                            provider_id=self.PROVIDER_ID, chapter_key=chapter.key, web_url=chapter.web_url,
                            sizes=sizes if all(width and height for width, height in sizes) else None)

    def image_headers(self) -> Dict[str, str]:
        return {"User-Agent": BROWSER_USER_AGENT, "Referer": f"{BASE_URL}/"}

    # ------------------------------------------------------------------
    # Lectura del HTML
    # ------------------------------------------------------------------

    def __soup(self, path: str, params: Optional[Dict[str, object]] = None) -> BeautifulSoup:
        return BeautifulSoup(self.__client.get(path, params=params).text, "html.parser")

    def __catalogue(self, params: Dict[str, object], page: int) -> SearchPage:
        soup = self.__soup("/obras/buscar/", {**params, **({"page": page} if page > 1 else {})})
        cards = soup.select(".search-comic")
        # Sin resultados siguen estando los filtros; si faltan, la página es otra cosa.
        if not cards and soup.select_one("button[data-facet=genres]") is None:
            raise SiteError("parse", "el catálogo no tiene la forma esperada")
        items = []
        for card in cards:
            link, origin = card.select_one("a.search-comic-link"), card.select_one(".abbgBib-row-pill-origin")
            items.append(MangaInfo(
                id=self.__last_part(link["href"]), title=clean_text(link.get_text()), web_url=urljoin(BASE_URL, link["href"]),
                cover_url=self.__cover_url(card), genres=self.__genres(card.select(".abbgBib-row-pill-demo, a.abbgBib-row-tag")),
                authors=self.__people(card, ".search-comic-credit", "guionista", "autor"),
                artists=self.__people(card, ".search-comic-credit", "dibujante", "autor"),
                format=_FORMATS.get(clean_text(origin.get_text()).lower()) if origin else None,
                declared_status=self.__status(card.select_one(".abbgBib-row-pill-status"))))
        return SearchPage(items, soup.select_one("a.pageNav-jump--next") is not None)

    def __chapters(self, soup: BeautifulSoup) -> List[ChapterInfo]:
        """:return: Los capítulos en español de una página de la ficha que se pueden leer sin pagar."""
        chapters = []
        for row in soup.select("li.abbgChRow"):
            link, number = row.select_one("a.abbgChRow-link"), row.select_one(".abbgChRow-num")
            language, group = row.select_one(".abbgChRow-flag"), row.select_one(".abbgChRow-secondary .abbgChRow-meta")
            if (link is None or number is None or link.has_attr("data-abbg-unlock")
                    or (language is not None and clean_text(language.get_text()).lower() not in ("", "es"))):
                continue
            text = clean_text(number.get_text())
            match, title = _CHAPTER_NUMBER.search(text), row.select_one(".abbgChRow-title")
            number_text = match[1] if match else text
            is_assigned = group is not None and not {"abbgChRow-meta--none", "abbgChRow-user"} & set(group.get("class", []))
            chapters.append(ChapterInfo(
                key=chapter_key(number_text), number=number_text, chapter_id=self.__last_part(link["href"]),
                web_url=urljoin(BASE_URL, link["href"]), volume=clean_text(row.get("data-volume")) or None,
                title=clean_text(title.get_text()).lstrip("— ") or None if title else None,
                group=clean_text(group.get_text()) or None if is_assigned else None,
                published_at=self.__date(row.select_one("time"))[0]))
        return chapters

    @staticmethod
    def __genres(nodes: Iterable[Tag]) -> List[str]:
        genres = (_GENRES_FROM_NAME.get(clean_text(node.get_text()).lower()) for node in nodes)
        return [genre.value for genre in dict.fromkeys(genres) if genre is not None]

    @staticmethod
    def __people(node: Tag, selector: str, *roles: str) -> Optional[List[str]]:
        """:param roles: Principio de los papeles que valen: quien lo hace todo figura solo como «Autor integral».
        :return: Nombres; None si no dice ninguno.
        """
        names: List[str] = []
        for credit in node.select(selector):
            role, _, people = clean_text(credit.get_text(" ")).lstrip("· ").partition(":")
            if role.lower().startswith(roles):
                links = credit.select("a")
                names += [clean_text(link.get_text()) for link in links] if links else map(clean_text, people.split(","))
        return list(dict.fromkeys(filter(None, names))) or None

    @staticmethod
    def __status(node: Optional[Tag]) -> Optional[PublicationStatus]:
        return next((_STATUSES[name] for name in node.get("class", []) if name in _STATUSES), None) if node else None

    @staticmethod
    def __date(node: Optional[Tag]) -> Tuple[Optional[str], Optional[str]]:
        """:return: Día y momento, en la hora de aquí, de un <time>."""
        if node is None or not node.get("datetime"):
            return None, None
        # Unas veces escribe la zona horaria con dos puntos y otras sin ellos.
        text = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", node["datetime"])
        moment = datetime.fromisoformat(text).astimezone().replace(tzinfo=None)
        return moment.date().isoformat(), moment.isoformat(timespec="minutes")

    @staticmethod
    def __cover_url(node: Tag) -> Optional[str]:
        image = node.select_one("picture.abbgCover-pic img[src]")
        return urljoin(BASE_URL, image["src"]) if image else None

    @staticmethod
    def __last_part(url: str) -> str:
        return url.rstrip("/").rsplit("/", 1)[-1]


class AnimeBBGSingleton:
    __instance = None

    def __new__(cls):
        if AnimeBBGSingleton.__instance is None:
            AnimeBBGSingleton.__instance = AnimeBBG()
        return AnimeBBGSingleton.__instance
