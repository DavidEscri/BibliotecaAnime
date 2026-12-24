"""
inmanga.com: búsqueda y ficha en HTML, y los capítulos en un JSON.

Particularidades del sitio:
- Sus listados están parados desde diciembre de 2025: ni la portada ni el último
  capítulo de una tarjeta son de fiar. La lista de capítulos sí está al día.
- El filtro por género no filtra.
- El JSON da los ids de capítulo en mayúsculas y las imágenes los piden en minúsculas.
- No dice ni autores, ni géneros, ni quién lo ha traducido.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.manga.inmanga"
__module__ = "inmanga.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import json
import re
from typing import Dict, List

from bs4 import BeautifulSoup

from APIs.common.manga_models import ChapterInfo, ChapterPages, MangaInfo, MangaProviderId, SearchPage
from APIs.common.manga_provider_mgr import MangaProvider
from APIs.common.manga_rules import chapter_key, clean_text
from utils.site_client import BROWSER_USER_AGENT, SiteClient, SiteError

BASE_URL = "https://inmanga.com"
IMAGES_URL = "https://cdn1.intomanga.com/i/m"

_PAGE_SIZE = 20
_AJAX = {"X-Requested-With": "XMLHttpRequest"}
# La dirección lleva el nombre de la obra, pero el sitio solo mira el id.
_ANY_NAME = "manga"
_FRIENDLY_NAME = re.compile(r"/ver/manga/([^/\"']+)/chapterNumber/")


class InManga(MangaProvider):
    """Proveedor de inmanga.com. El id de una obra es su UUID."""

    PROVIDER_ID = MangaProviderId.INMANGA
    PROVIDER_NAME = "InManga"
    PROVIDER_SHORT_NAME = "IM"
    BASE_URL = BASE_URL
    # Hay obras acabadas hace años que siguen «En emisión».
    DECLARES_STATUS = False

    def __init__(self):
        self.__client = SiteClient(BASE_URL, BROWSER_USER_AGENT, self.REQUEST_SPACING_S,
                                   headers={"Accept-Language": "es-ES,es;q=0.9"})

    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        response = self.__client.post("/manga/getMangasConsultResult", headers=_AJAX, data={
            "filter[generes][]": "-1", "filter[queryString]": query, "filter[skip]": (page - 1) * _PAGE_SIZE,
            "filter[take]": _PAGE_SIZE, "filter[sortby]": "1", "filter[broadcastStatus]": "0",
            "filter[onlyFavorites]": "false", "d": ""})
        cards = BeautifulSoup(response.text, "html.parser").select("a.manga-result")
        # Sin resultados contesta con un aviso muy corto; una página entera es otra cosa.
        if not cards and "<html" in response.text.lower():
            raise SiteError("parse", "la búsqueda no tiene la forma esperada")
        items = []
        for card in cards:
            manga_id = card["href"].rstrip("/").rsplit("/", 1)[-1].lower()
            items.append(MangaInfo(id=manga_id, title=clean_text(card.select_one("h4").get_text()),
                                   web_url=f"{BASE_URL}{card['href']}", cover_url=self.__cover_url(manga_id)))
        return SearchPage(items, len(cards) == _PAGE_SIZE)

    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha sin capítulos: van aparte."""
        text = self.__client.get(f"/ver/manga/{_ANY_NAME}/{manga_id}").text
        soup = BeautifulSoup(text, "html.parser")
        title = soup.select_one("div.col-md-9 h1")
        if title is None:
            raise SiteError("parse", "la ficha no tiene la forma esperada")
        synopsis, name = soup.select_one("div.col-md-9 div.panel-body"), _FRIENDLY_NAME.search(text)
        return MangaInfo(id=manga_id, title=clean_text(title.get_text()), cover_url=self.__cover_url(manga_id),
                         web_url=f"{BASE_URL}/ver/manga/{name[1] if name else _ANY_NAME}/{manga_id}",
                         synopsis=synopsis.get_text().strip() or None if synopsis else None)

    def get_chapters(self, manga_id: str) -> List[ChapterInfo]:
        response = self.__client.get("/chapter/getall", params={"mangaIdentification": manga_id}, headers=_AJAX)
        try:
            # El JSON lleva dentro otro, como texto.
            answer = json.loads(response.json()["data"])
            rows = answer["result"]
        except (ValueError, KeyError, TypeError):
            raise SiteError("parse", "la lista de capítulos no tiene la forma esperada") from None
        if not answer.get("success"):
            raise SiteError("http", "dice que no existe", 404)
        chapters = []
        for row in rows:
            number, chapter_id = str(row["Number"]), row["Identification"].lower()
            key = chapter_key(number)
            chapters.append(ChapterInfo(
                key=key, number=number, chapter_id=chapter_id, published_at=(row.get("RegistrationDate") or "")[:10] or None,
                web_url=f"{BASE_URL}/ver/manga/{_ANY_NAME}/{key}/{chapter_id}"))
        return chapters

    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        text = self.__client.get("/chapter/chapterIndexControls", params={"identification": chapter.chapter_id}).text
        soup = BeautifulSoup(text, "html.parser")
        if soup.select_one("#ChapterIdentification") is None:
            raise SiteError("parse", "el capítulo no tiene la forma esperada")
        return ChapterPages(urls=[f"{IMAGES_URL}/{manga_id}/c/{chapter.chapter_id}/o/{image['id']}.jpg"
                                  for image in soup.select("img.ImageContainer[data-pagenumber]")],
                            headers=self.image_headers(), provider_id=self.PROVIDER_ID, chapter_key=chapter.key,
                            web_url=chapter.web_url)

    def image_headers(self) -> Dict[str, str]:
        return {"User-Agent": BROWSER_USER_AGENT, "Referer": f"{BASE_URL}/"}

    @staticmethod
    def __cover_url(manga_id: str) -> str:
        return f"{IMAGES_URL}/{manga_id}/t/o/{manga_id}.jpg"


class InMangaSingleton:
    __instance = None

    def __new__(cls):
        if InMangaSingleton.__instance is None:
            InMangaSingleton.__instance = InManga()
        return InMangaSingleton.__instance
