"""
heavenmanga.com: HTML para buscar y para la ficha, y un JSON con todos los capítulos.

Particularidades del sitio:
- Muchas imágenes están en servidores ajenos y algunas ya no existen: un capítulo
  de su lista puede no poder leerse.
- Dice «Ongoing» en todas las obras, también en las acabadas.
- Mezcla novelas con los mangas, a veces con el mismo título, y solo lo dice su ficha.
- Un capítulo puede tener varias versiones, y las inglesas solo se distinguen por
  acabar en «-en».
- Su portada no trae fechas ni carátulas, y los listados por género no dicen qué es
  para adultos. Por eso aquí solo se busca por título, donde sí lo dice.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.manga.heavenmanga"
__module__ = "heavenmanga.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import html
import json
import re
from typing import Dict, Iterable, List, Optional
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Tag

from APIs.common.manga_models import (ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo, MangaProviderId,
                                      SearchPage)
from APIs.common.manga_provider_mgr import ADULT_GENRES, AdultContentError, MangaProvider, NotShownError
from APIs.common.manga_rules import chapter_key, clean_text
from APIs.common.provider_base import ProviderRegistry
from utils.site_client import BROWSER_USER_AGENT, SiteClient, SiteError

BASE_URL = "https://heavenmanga.com"

# Cómo se escriben sus géneros, en la dirección o en el texto. Tiene varios repetidos.
_GENRES: Dict[str, MangaGenre] = {
    "accion": MangaGenre.ACCIÓN, "apocaliptico": MangaGenre.APOCALÍPTICO, "artes-marciales": MangaGenre.ARTES_MARCIALES,
    "aventura": MangaGenre.AVENTURA, "ciencia-ficcion": MangaGenre.CIENCIA_FICCIÓN, "comedia": MangaGenre.COMEDIA,
    "humor": MangaGenre.COMEDIA, "crimen": MangaGenre.CRIMEN, "cultivacion": MangaGenre.CULTIVO,
    "demonio": MangaGenre.DEMONIOS, "deporte": MangaGenre.DEPORTES, "drama": MangaGenre.DRAMA, "ecchi": MangaGenre.ECCHI,
    "vida-de-escuela": MangaGenre.ESCOLARES, "school-life": MangaGenre.ESCOLARES, "fantasia": MangaGenre.FANTASÍA,
    "gore": MangaGenre.GORE, "harem": MangaGenre.HAREM, "historico": MangaGenre.HISTÓRICO,
    "historia": MangaGenre.HISTÓRICO, "josei": MangaGenre.JOSEI, "magia": MangaGenre.MAGIA, "mecha": MangaGenre.MECHA,
    "militar": MangaGenre.MILITAR, "misterio": MangaGenre.MISTERIO, "musica": MangaGenre.MÚSICA,
    "parodia": MangaGenre.PARODIA, "psicologico": MangaGenre.PSICOLÓGICO,
    "recuentos-de-la-vida": MangaGenre.RECUENTOS_DE_LA_VIDA, "slice-of-life": MangaGenre.RECUENTOS_DE_LA_VIDA,
    "reencarnacion": MangaGenre.REENCARNACIÓN, "romance": MangaGenre.ROMANCE, "samurai": MangaGenre.SAMURAI,
    "seinen": MangaGenre.SEINEN, "shoujo": MangaGenre.SHOUJO, "shojo": MangaGenre.SHOUJO, "shounen": MangaGenre.SHOUNEN,
    "shonen": MangaGenre.SHOUNEN, "sistema": MangaGenre.SISTEMA_DE_NIVELES, "sobrenatural": MangaGenre.SOBRENATURAL,
    "supernatural": MangaGenre.SOBRENATURAL, "superpoder": MangaGenre.SUPERPODERES,
    "superpoderes": MangaGenre.SUPERPODERES, "super-poderes": MangaGenre.SUPERPODERES,
    "supervivencia": MangaGenre.SUPERVIVENCIA, "horror": MangaGenre.TERROR, "thriller": MangaGenre.THRILLER,
    "tragedia": MangaGenre.TRAGEDIA, "vampiro": MangaGenre.VAMPIROS, "venganza": MangaGenre.VENGANZA,
    "boys-love": MangaGenre.YAOI, "yaoi": MangaGenre.YAOI, "girls-love": MangaGenre.YURI, "yuri": MangaGenre.YURI,
    "zombie": MangaGenre.ZOMBIS,
}
_FORMATS = {"manga": MangaFormat.MANGA, "manhwa": MangaFormat.MANHWA, "manhua": MangaFormat.MANHUA}

_ENGLISH = re.compile(r"-en$")
_GROUP = re.compile(r'greenSpan">\s*([^<]*?)\s*<')
_PAGE_URL = re.compile(r'"imgURL"\s*:\s*("(?:[^"\\]|\\.)*")')

# La lista de capítulos es la de una tabla de DataTables, y sin estos parámetros no contesta.
_CHAPTERS_QUERY = {
    "columns[0][data]": "number", "columns[0][orderable]": "true", "columns[1][data]": "created_at",
    "columns[1][searchable]": "true", "order[0][column]": 1, "order[0][dir]": "desc", "start": 0, "length": 10000}
# Servidores ajenos que ya no sirven ninguna de las páginas que enlaza.
_DEAD_HOSTS = frozenset({"cdn.rinconandropple.com", "i.ibb.co", "image.issuu.com"})
# Con mil capítulos son varios megas y tarda más de 10 s en prepararlos.
_CHAPTERS_TIMEOUT = (5, 60)


class HeavenManga(MangaProvider):
    """Proveedor de heavenmanga.com. El id de una obra es su slug."""

    PROVIDER_ID = MangaProviderId.HEAVENMANGA
    PROVIDER_NAME = "HeavenManga"
    PROVIDER_SHORT_NAME = "HM"
    BASE_URL = BASE_URL
    DECLARES_STATUS = False
    HOSTS_ITS_IMAGES = False

    def __init__(self):
        self.__client = SiteClient(BASE_URL, BROWSER_USER_AGENT, self.REQUEST_SPACING_S,
                                   headers={"Accept-Language": "es-ES,es;q=0.9"})

    # ------------------------------------------------------------------
    # Contrato
    # ------------------------------------------------------------------

    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        """Busca por título. Lo da todo en una página."""
        if page > 1:
            return SearchPage([])
        soup = self.__soup("/buscar", {"query": query})
        if soup.select_one("form[action*=buscar], input[name=query]") is None:
            raise SiteError("parse", "la búsqueda no tiene la forma esperada")
        items: Dict[str, MangaInfo] = {}
        for card in soup.select("div.c-tabs-item__content"):
            # El primer bloque envuelve a todos los demás.
            if card.select_one("div.c-tabs-item__content") is not None:
                continue
            link = card.select_one(".post-title a[href*='/manga/']")
            genres = self.__genres(self.__field(card, "generos"))
            if link is None or not ADULT_GENRES.isdisjoint(genres):
                continue
            chapter, cover = card.select_one(".latest-chap a"), card.select_one("img[data-src]")
            manga_id = self.__last_part(link["href"])
            items.setdefault(manga_id, MangaInfo(
                id=manga_id, title=clean_text(link.get_text()), web_url=self.__web_url(manga_id),
                cover_url=cover["data-src"] if cover else None, alt_titles=self.__names(self.__field(card, "titulo alt")),
                genres=genres, authors=self.__names(self.__field(card, "autor(es)")),
                last_chapter=chapter_key(self.__last_part(chapter["href"])) if chapter else None))
        return SearchPage(list(items.values()))

    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha sin capítulos: van aparte. Lanza AdultContentError si es para adultos y NotShownError si es una novela."""
        soup = self.__soup(f"/manga/{manga_id}")
        summary = soup.select_one("div.tab-summary")
        # A algunas les pone delante un aviso de edad, y su <h1> es el primero de la página.
        title = soup.select_one(".post-title h1, .post-title h2, .post-title h3") or soup.select_one("h1")
        if summary is None or title is None:
            raise SiteError("parse", "la ficha no tiene la forma esperada")
        genres = self.__genres(self.__last_part(link["href"]).removesuffix(".html")
                               for link in summary.select(".genres-content a[href*='/genero/']"))
        if not ADULT_GENRES.isdisjoint(genres):
            raise AdultContentError("es para adultos y no se enseña")
        kind = " ".join(self.__field(summary, "type")).lower()
        if kind == "novela":
            raise NotShownError("la tiene como novela, no como manga")
        cover, synopsis = summary.select_one("img[data-src]"), soup.select("div.description-summary p")
        return MangaInfo(
            id=manga_id, title=clean_text(title.get_text()), web_url=self.__web_url(manga_id),
            cover_url=cover["data-src"] if cover else None, alt_titles=self.__names(self.__field(summary, "titulo alt")),
            # El texto trae las tildes escapadas dos veces.
            synopsis="\n\n".join(filter(None, (html.unescape(p.get_text()).strip() for p in synopsis))) or None,
            genres=genres, authors=self.__names(self.__field(summary, "autor(es)")),
            artists=self.__names(self.__field(summary, "artist(s)")),
            format=_FORMATS.get(kind))

    def get_chapters(self, manga_id: str) -> List[ChapterInfo]:
        response = self.__client.get(f"/manga/{manga_id}", params=_CHAPTERS_QUERY,
                                     headers={"X-Requested-With": "XMLHttpRequest"}, timeout=_CHAPTERS_TIMEOUT)
        try:
            rows = response.json()["data"]
        except (ValueError, KeyError, TypeError):
            raise SiteError("parse", "la lista de capítulos no tiene la forma esperada") from None
        chapters = []
        for row in rows:
            slug = clean_text(row["slug"])
            if _ENGLISH.search(slug):
                continue
            group = _GROUP.search(row.get("number") or "")
            name = clean_text(html.unescape(group[1])) if group else ""
            chapters.append(ChapterInfo(
                key=chapter_key(slug), number=slug, chapter_id=str(row["id"]), web_url=f"{BASE_URL}/manga/ver/{row['id']}",
                group=name if name and "anonimo" not in name.lower() else None,
                published_at=(row.get("created_at") or "")[:10] or None))
        return chapters

    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        text = self.__client.get(f"/manga/ver/{chapter.chapter_id}").text
        if "pUrl" not in text:
            raise SiteError("parse", "el capítulo no tiene la forma esperada")
        urls = [json.loads(url) for url in _PAGE_URL.findall(text)]
        if all(urlsplit(url).hostname in _DEAD_HOSTS for url in urls):
            # Decirlo ya ahorra la espera de intentar bajarlas antes de probar en otro sitio.
            urls = []
        # Sin Referer: casi todas están en servidores que no son suyos.
        return ChapterPages(urls=urls, headers=self.image_headers(),
                            provider_id=self.PROVIDER_ID, chapter_key=chapter.key, web_url=chapter.web_url)

    def image_headers(self) -> Dict[str, str]:
        return {"User-Agent": BROWSER_USER_AGENT}

    # ------------------------------------------------------------------
    # Lectura del HTML
    # ------------------------------------------------------------------

    def __soup(self, path: str, params: Optional[Dict[str, str]] = None) -> BeautifulSoup:
        return BeautifulSoup(self.__client.get(path, params=params).text, "html.parser")

    @staticmethod
    def __field(node: Tag, name: str) -> List[str]:
        """:return: Los valores de un dato de la ficha, que van separados por comas; vacío si no lo trae."""
        for item in node.select(".post-content_item"):
            heading, content = item.select_one(".summary-heading"), item.select_one(".summary-content")
            if heading and content and clean_text(heading.get_text()).lower() == name:
                return [text for text in map(clean_text, content.get_text().split(",")) if text]
        return []

    @staticmethod
    def __names(values: List[str]) -> Optional[List[str]]:
        """:return: Los nombres; None si no hay ninguno o el sitio dice que no lo sabe."""
        return [value for value in values if value.lower() != "desconocido"] or None

    @staticmethod
    def __genres(names: Iterable[str]) -> List[str]:
        """:return: Los géneros del catálogo común y, sin traducir, los que marcan una obra como para adultos."""
        genres = []
        for name in names:
            slug = ProviderRegistry.normalize_title(name.replace("-", " ")).replace(" ", "-")
            # Algunas direcciones llevan una ese de más: «crimens», «artes-marcialess».
            genre = _GENRES.get(slug) or _GENRES.get(slug.removesuffix("s"))
            if genre is not None:
                genres.append(genre.value)
            elif slug in ADULT_GENRES:
                genres.append(slug)
        return list(dict.fromkeys(genres))

    @staticmethod
    def __last_part(url: str) -> str:
        return url.rstrip("/").rsplit("/", 1)[-1]

    @staticmethod
    def __web_url(manga_id: str) -> str:
        return f"{BASE_URL}/manga/{manga_id}"


class HeavenMangaSingleton:
    __instance = None

    def __new__(cls):
        if HeavenMangaSingleton.__instance is None:
            HeavenMangaSingleton.__instance = HeavenManga()
        return HeavenMangaSingleton.__instance
