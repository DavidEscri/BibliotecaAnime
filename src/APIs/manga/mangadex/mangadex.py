"""
mangadex.org, por su API pública.

Particularidades del sitio:
- Pide un User-Agent propio, que se le cite junto a los grupos y no pasar de unas
  5 peticiones por segundo.
- Retira obras: puede tener la ficha y no los capítulos, y aun así anunciarlos.
- Algunos capítulos solo se leen en la web oficial: llegan con esa dirección y sin páginas.
- La dirección de las páginas vale 15 minutos y hay que contarle cómo fue cada descarga
  que no sirva su propio dominio.
- «erotica» no es su marca de contenido para adultos, que es «pornographic»: la llevan
  obras como Berserk. Se encuentran buscándolas y no salen en los listados.
- Da de una vez, con dos etiquetas suyas, las obras que no se enseñan nunca. De las que solo
  son «erotica», muchas no son para adultos: esas quedan pendientes de lo que diga AniList.
- Es el único sitio que da identificadores externos, tomos y obras relacionadas.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.manga.mangadex"
__module__ = "mangadex.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import threading
import time
from dataclasses import replace
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

from APIs.common.manga_models import (BarredWork, Capability, ChapterInfo, ChapterPages, ExternalIds, MangaFormat, MangaGenre,
                                      MangaInfo, MangaOrder, MangaProviderId, PageReport, PublicationStatus,
                                      RelatedManga, SearchPage)
from APIs.common.manga_provider_mgr import NEVER_THEMES, AdultContentError, MangaProvider, NotShownError, UnsupportedError
from APIs.common.manga_rules import chapter_key, clean_text
from APIs.common.provider_base import has_native_letters
from utils.http_session import thread_session
from utils.site_client import SiteClient, SiteError

BASE_URL = "https://mangadex.org"
API_URL = "https://api.mangadex.org"
COVERS_URL = "https://uploads.mangadex.org/covers"
REPORT_URL = "https://api.mangadex.network/report"
USER_AGENT = "MiBiblioteca/0.8"

_TAGS: Dict[MangaGenre, str] = {
    MangaGenre.ACCIÓN: "391b0423-d847-456f-aff0-8b0cfc03066b",
    MangaGenre.APOCALÍPTICO: "9467335a-1b83-4497-9231-765337a00b96",
    MangaGenre.ARTES_MARCIALES: "799c202e-7daa-44eb-9cf7-8a3c0441531e",
    MangaGenre.AVENTURA: "87cc87cd-a395-47af-b27a-93258283bbc6",
    MangaGenre.CIENCIA_FICCIÓN: "256c8bd9-4904-4360-bf4f-508a76d67183",
    MangaGenre.COCINA: "ea2bc92d-1c26-4930-9b7c-d5c0dc1b6869",
    MangaGenre.COMEDIA: "4d32cc48-9f00-4cca-9b5a-a839f0764984",
    MangaGenre.CRIMEN: "5ca48985-9a9d-4bd8-be29-80dc0303db72",
    MangaGenre.CULTIVO: "acc803a4-c95a-4c22-86fc-eb6b582d82a2",
    MangaGenre.DEMONIOS: "39730448-9a5f-48a2-85b0-a70db87b1233",
    MangaGenre.DEPORTES: "69964a64-2f90-4d33-beeb-f3ed2875eb4c",
    MangaGenre.DRAMA: "b9af3a63-f058-46de-a9a0-e0c13906197a",
    MangaGenre.ESCOLARES: "caaa44eb-cd40-4177-b930-79d3ef2afe87",
    MangaGenre.FANTASÍA: "cdc58593-87dd-415e-bbc0-2ec27bf404cc",
    MangaGenre.GORE: "b29d6a3d-1569-4e7a-8caf-7557bc92cd5d",
    MangaGenre.HAREM: "aafb99c1-7f60-43fa-b75f-fc9502ce29c7",
    MangaGenre.HISTÓRICO: "33771934-028e-4cb3-8744-691e866a923e",
    MangaGenre.ISEKAI: "ace04997-f6bd-436e-b261-779182193d3d",
    MangaGenre.JUEGOS: "9438db5a-7e2a-4ac0-b39e-e0d95a34b8a8",
    MangaGenre.MAGIA: "a1f53773-c69a-4ce5-8cab-fffcd90b1565",
    MangaGenre.MECHA: "50880a9d-5440-4732-9afb-8f457127e836",
    MangaGenre.MEDICINA: "c8cbe35b-1b2b-4a3f-9c37-db84c4514856",
    MangaGenre.MILITAR: "ac72833b-c4e9-4878-b9db-6c8a4a99444a",
    MangaGenre.MISTERIO: "ee968100-4191-4968-93d3-f82d72be7e46",
    MangaGenre.MÚSICA: "f42fbf9e-188a-447b-9fdc-f19dc1e4d685",
    MangaGenre.POLICÍA: "df33b754-73a3-4c54-80e6-1a74a8058539",
    MangaGenre.PSICOLÓGICO: "3b60b75c-a2d7-4860-ab56-05f391bb889c",
    MangaGenre.RECUENTOS_DE_LA_VIDA: "e5301a23-ebd9-49dd-a0cb-2add944c7fe9",
    MangaGenre.REENCARNACIÓN: "0bc90acb-ccc1-44ca-a34a-b9f3a73259d0",
    MangaGenre.ROMANCE: "423e2eae-a7a2-4a8b-ac03-a8351462d71d",
    MangaGenre.SAMURAI: "81183756-1453-4c81-aa9e-f6e1b63be016",
    MangaGenre.SOBRENATURAL: "eabc5b4c-6aff-42f3-b657-3e90cbd00b75",
    MangaGenre.SUPERVIVENCIA: "5fff9cde-849c-4d78-aab0-0d52b2ee1d25",
    MangaGenre.TERROR: "cdad7e68-1419-41dd-bdce-27753074a640",
    MangaGenre.THRILLER: "07251805-a27e-4d59-b488-f0bfbec15168",
    MangaGenre.TRAGEDIA: "f8f62932-27da-4fe4-8ee1-6779a8c5edba",
    MangaGenre.VAMPIROS: "d7d1730f-6eb0-4ba6-9437-602cac38664c",
    MangaGenre.VIAJES_EN_EL_TIEMPO: "292e862b-2d17-4062-90a2-0356caa4ae27",
    MangaGenre.YAOI: "5920b825-4181-4a17-beeb-9918b0ff7a30",
    MangaGenre.YURI: "a3c67850-4684-404e-9b7f-c69850ee5da6",
    MangaGenre.ZOMBIS: "631ef465-9aba-4afb-b0fc-ea10efe274a8",
}
_GENRES_FROM_TAG = {tag: genre for genre, tag in _TAGS.items()}
_ONE_SHOT_TAG = "0234a31e-a729-4e28-9d6a-3f87c4966b9e"
#: Los dos temas de NEVER_THEMES.
_NEVER_TAGS = ["2d1f5d56-a1e5-4d0d-a961-2193588b08ec", "ddefd648-5140-4e5f-ba18-4eca4071d19b"]
_SCHOOL_TAG = _TAGS[MangaGenre.ESCOLARES]
_BARRED_DAYS = 7
_BARRED_SIZE = 100

# La demografía va en su propio parámetro y una obra solo tiene una.
_DEMOGRAPHICS = {MangaGenre.JOSEI: "josei", MangaGenre.SEINEN: "seinen", MangaGenre.SHOUJO: "shoujo",
                 MangaGenre.SHOUNEN: "shounen"}
_GENRES_FROM_DEMOGRAPHIC = {slug: genre for genre, slug in _DEMOGRAPHICS.items()}

_ORDERS = {MangaOrder.RELEVANCE: ("followedCount", "desc"), MangaOrder.POPULARITY: ("followedCount", "desc"),
           MangaOrder.TITLE: ("title", "asc"), MangaOrder.RECENT: ("latestUploadedChapter", "desc")}
_STATUSES = {"ongoing": PublicationStatus.ONGOING, "completed": PublicationStatus.FINISHED,
             "hiatus": PublicationStatus.PAUSED, "cancelled": PublicationStatus.CANCELLED}
_FORMATS = {"ja": MangaFormat.MANGA, "ko": MangaFormat.MANHWA, "zh": MangaFormat.MANHUA, "zh-hk": MangaFormat.MANHUA}

_SPANISH = ("es", "es-la")
#: Idiomas de los títulos alternativos, en el orden en que interesan; hay hasta en veinte.
_TITLE_LANGUAGES = (*_SPANISH, "en", "ja-ro", "ko-ro", "zh-ro", "ja", "ko", "zh", "zh-hk")

#: Lo que sale en portada y listados, y lo que además se encuentra buscándolo por su nombre.
_LISTED_RATINGS = ["safe", "suggestive"]
_KNOWN_RATINGS = [*_LISTED_RATINGS, "erotica"]
_ALL_RATINGS = [*_KNOWN_RATINGS, "pornographic"]
_BY_NAME_RATING = "erotica"
_ADULT_RATING = "pornographic"

_ORIGINAL_WORK = "Obra original"
#: Relaciones que se enseñan, con el nombre que se les da. Las obras de aficionados no están.
_RELATIONS = {
    "main_story": "Historia principal", "prequel": "Precuela", "sequel": "Secuela", "side_story": "Historia paralela",
    "spin_off": "Derivada", "preserialization": "Primera versión", "serialization": "Serie", "alternate_story": "Otra versión",
    "alternate_version": "Otra versión", "adapted_from": _ORIGINAL_WORK, "based_on": _ORIGINAL_WORK,
    "colored": "Edición a color", "monochrome": "Edición en blanco y negro", "shared_universe": "Mismo universo",
    "same_franchise": "Misma franquicia"}

_PAGE_SIZE = 30
_LATEST_SIZE = 100
_FEED_SIZE = 500
#: Tope de la API: no da nada más allá de esta posición.
_MAX_OFFSET = 10000
_LATEST_CHAPTERS = 3
#: Garantiza 15 minutos: se renueva un poco antes.
_PAGES_VALID_S = 14 * 60
_REPORT_TIMEOUT = (3, 3)


class MangaDex(MangaProvider):
    """Proveedor de mangadex.org. El id de una obra es su UUID."""

    PROVIDER_ID = MangaProviderId.MANGADEX
    PROVIDER_NAME = "MangaDex"
    PROVIDER_SHORT_NAME = "MD"
    BASE_URL = BASE_URL
    CAPABILITIES = frozenset({Capability.LATEST, Capability.GENRES, Capability.FORMATS, Capability.ORDER_TITLE,
                              Capability.ORDER_POPULARITY, Capability.ORDER_RECENT, Capability.VOLUMES})
    REQUEST_SPACING_S = 0.3
    DATES_ARE_REAL = True
    SEPARATES_ADULTS = True

    def __init__(self):
        self.__client = SiteClient(API_URL, USER_AGENT, self.REQUEST_SPACING_S)
        self.__barred_lock = threading.Lock()
        self.__barred: Dict[str, BarredWork] = {}
        self.__barred_on: Optional[date] = None
        #: Los manhwa «boys' love»: sus títulos, si es para adultos y si pasa en un centro de estudios. Y de qué día es la lista.
        self.__rated: List[Tuple[Tuple[str, ...], bool, bool]] = []
        self.__rated_on: Optional[date] = None
        #: Lo que marca como para adultos y tiene en español: sus títulos y si pasa en un centro de estudios.
        self.__marked: List[Tuple[Tuple[str, ...], bool]] = []
        self.__marked_on: Optional[date] = None

    # ------------------------------------------------------------------
    # Contrato
    # ------------------------------------------------------------------

    def get_latest_updates(self, page: int = 1) -> SearchPage:
        """Los últimos 100 capítulos en español, agrupados por obra: son unas 50. Cuesta dos peticiones."""
        data = self.__json("/chapter", {
            "limit": _LATEST_SIZE, "offset": (page - 1) * _LATEST_SIZE, "translatedLanguage[]": _SPANISH,
            "contentRating[]": self.__listed_ratings, "includeExternalUrl": 0, "includeEmptyPages": 0, "includeFuturePublishAt": 0,
            "order[publishAt]": "desc", "includes[]": "scanlation_group"})
        by_work: Dict[str, List[ChapterInfo]] = {}
        for entry in data["data"]:
            chapter, manga = self.__chapter(entry, with_moment=True), self.__related_to(entry, "manga")
            if chapter is None or not manga:
                continue
            chapters = by_work.setdefault(manga[0]["id"], [])
            # El mismo capítulo puede salir dos veces, traducido por dos grupos.
            if len(chapters) < _LATEST_CHAPTERS and all(other.key != chapter.key for other in chapters):
                chapters.append(chapter)
        if not by_work:
            return SearchPage([])
        works = self.__json("/manga", {"ids[]": list(by_work), "limit": _LATEST_SIZE, "contentRating[]": self.__listed_ratings,
                                       "includes[]": ["cover_art", "author", "artist"]})
        infos = {entry["id"]: self.__work(entry) for entry in works["data"] if not self.__is_never_shown(entry["attributes"])}
        items = []
        for manga_id, chapters in by_work.items():
            info = infos.get(manga_id)
            if info is not None:
                info.latest_chapters, info.last_chapter = chapters, chapters[0].key
                items.append(info)
        return SearchPage(items, self.__has_more(data))

    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        return self.__catalogue({"title": query, "order[relevance]": "desc",
                                 "contentRating[]": _ALL_RATINGS if self.includes_adults else _KNOWN_RATINGS}, page)

    def search_by_genres_and_order(self, genres: List[MangaGenre], order: MangaOrder = MangaOrder.RELEVANCE,
                                   page: int = 1, work_format: Optional[MangaFormat] = None) -> SearchPage:
        tags, demographic = self.__genre_params(genres)
        field, direction = _ORDERS[order]
        params: Dict[str, Any] = {f"order[{field}]": direction, "contentRating[]": self.__listed_ratings, "hasAvailableChapters": "true"}
        if tags:
            params.update({"includedTags[]": tags, "includedTagsMode": "AND"})
        if demographic:
            params["publicationDemographic[]"] = demographic
        if work_format is not None:
            # No tiene tipos: lo dice el idioma original.
            languages = [language for language, one in _FORMATS.items() if one is work_format]
            if not languages:
                raise UnsupportedError(f"MangaDex no separa las obras de tipo «{work_format.value}»")
            params["originalLanguage[]"] = languages
        return self.__catalogue(params, page)

    def can_combine(self, genres: List[MangaGenre]) -> bool:
        try:
            self.__genre_params(genres)
        except UnsupportedError:
            return False
        return True

    @staticmethod
    def __genre_params(genres: List[MangaGenre]) -> Tuple[List[str], str]:
        """:return: Las etiquetas y la demografía que pide su catálogo. Lanza UnsupportedError si no puede con ellas."""
        demographics = [_DEMOGRAPHICS[genre] for genre in genres if genre in _DEMOGRAPHICS]
        if len(demographics) > 1:
            raise UnsupportedError("MangaDex no combina dos demografías")
        others = [genre for genre in genres if genre not in _DEMOGRAPHICS]
        unknown = [genre.value for genre in others if genre not in _TAGS]
        if unknown:
            raise UnsupportedError(f"MangaDex no filtra por el género «{unknown[0]}»")
        return [_TAGS[genre] for genre in others], "".join(demographics)

    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha sin capítulos: van aparte. Lanza AdultContentError si es para adultos."""
        data = self.__json(f"/manga/{manga_id}", {"includes[]": ["cover_art", "author", "artist", "manga"]})["data"]
        if self.__is_never_shown(data["attributes"]):
            raise NotShownError("no se enseña")
        if data["attributes"]["contentRating"] == _ADULT_RATING and not self.includes_adults:
            raise AdultContentError("es para adultos y no se enseña")
        info = self.__work(data)
        info.related = self.__related(data)
        return info

    def get_chapters(self, manga_id: str) -> List[ChapterInfo]:
        """Una petición por cada 500 capítulos. Trae también los que solo se leen en la web oficial."""
        chapters: List[ChapterInfo] = []
        for offset in range(0, _MAX_OFFSET, _FEED_SIZE):
            data = self.__json(f"/manga/{manga_id}/feed", {
                "limit": _FEED_SIZE, "offset": offset, "translatedLanguage[]": _SPANISH,
                "contentRating[]": _ALL_RATINGS, "includeFuturePublishAt": 0,
                "order[volume]": "desc", "order[chapter]": "desc", "includes[]": "scanlation_group"})
            chapters += filter(None, map(self.__chapter, data["data"]))
            if not self.__has_more(data):
                break
        return chapters

    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        """Las páginas comprimidas: mismo tamaño en píxeles y la mitad de peso."""
        data = self.__json(f"/at-home/server/{chapter.chapter_id}")
        server, files = data["baseUrl"], data["chapter"]
        is_own = urlsplit(server).hostname.endswith("mangadex.org")
        return ChapterPages(
            urls=[f"{server}/data-saver/{files['hash']}/{name}" for name in files["dataSaver"]], headers=self.image_headers(),
            provider_id=self.PROVIDER_ID, chapter_key=chapter.key, web_url=chapter.web_url,
            expires_at=time.time() + _PAGES_VALID_S, renew=lambda: self.get_chapter_pages(manga_id, chapter),
            report=None if is_own else self.__report)

    def get_volumes(self, manga_id: str) -> Dict[str, List[str]]:
        # Sin filtrar por idioma: el reparto en tomos es el mismo, y en español faltan muchos capítulos.
        volumes = self.__json(f"/manga/{manga_id}/aggregate")["volumes"]
        # Sin nada que contar, la API da listas en vez de objetos.
        return {name: [chapter_key(number) for number in volume["chapters"]]
                for name, volume in (volumes.items() if isinstance(volumes, dict) else ())
                if name != "none" and isinstance(volume["chapters"], dict)}

    def get_related_covers(self, related: List[RelatedManga]) -> List[RelatedManga]:
        data = self.__json("/manga", {"ids[]": [work.id for work in related][:100], "limit": 100,
                                      "contentRating[]": _ALL_RATINGS if self.includes_adults else _KNOWN_RATINGS,
                                      "includes[]": "cover_art"})
        covers = {entry["id"]: self.__cover_url(entry) for entry in data["data"]}
        return [RelatedManga(work.id, work.title, work.relation, covers.get(work.id), work.year, work.is_adult) for work in related]

    def image_headers(self) -> Dict[str, str]:
        return {"User-Agent": USER_AGENT}

    @property
    def __listed_ratings(self) -> List[str]:
        """:return: Lo que se pide para la portada y los listados."""
        return _ALL_RATINGS if self.includes_adults else _LISTED_RATINGS

    @staticmethod
    def __is_never_shown(attributes: Dict[str, Any]) -> bool:
        """:return: True si no se enseña en ningún caso: lleva uno de esos temas y es algo más que sugerente, o es explícita y
        pasa en un instituto. Esa etiqueta abarca también universidades: ante la duda, no se enseña.
        """
        if attributes["contentRating"] == _ADULT_RATING and any(tag["id"] == _SCHOOL_TAG for tag in attributes.get("tags") or []):
            return True
        themes = {tag["attributes"]["name"].get("en", "").lower() for tag in attributes.get("tags") or []}
        return attributes["contentRating"] not in _LISTED_RATINGS and not NEVER_THEMES.isdisjoint(themes)

    # ------------------------------------------------------------------
    # Lo que no se enseña nunca, para reconocerlo en otros sitios
    # ------------------------------------------------------------------

    def refresh_barred(self) -> bool:
        """Pide la lista entera. Son 4 peticiones: de lo que es para adultos, solo lo que tiene en español, que lo demás son miles."""
        if self.__barred_on is not None and (date.today() - self.__barred_on).days < _BARRED_DAYS:
            return False
        listed: Dict[str, BarredWork] = {}
        for rating, filters in ((_BY_NAME_RATING, {}), (_ADULT_RATING, {"availableTranslatedLanguage[]": _SPANISH})):
            for offset in range(0, _MAX_OFFSET, _BARRED_SIZE):
                data = self.__json("/manga", {**filters, "includedTags[]": _NEVER_TAGS, "includedTagsMode": "OR", "contentRating[]": rating,
                                              "order[createdAt]": "asc", "limit": _BARRED_SIZE, "offset": offset})
                listed.update((entry["id"], self.__barred_work(entry)) for entry in data["data"])
                if not self.__has_more(data):
                    break
        if not listed:
            raise SiteError("parse", "su lista de lo que no se enseña no tiene la forma esperada")
        with self.__barred_lock:
            # Lo ya averiguado se conserva, salvo que ahora el sitio diga claramente que es para adultos.
            settled = {manga_id: one for manga_id, one in self.__barred.items() if one.is_adult is not None}
            self.__barred = {manga_id: one if one.is_adult else settled.get(manga_id, one) for manga_id, one in listed.items()}
            self.__barred_on = date.today()
        return True

    def __barred_work(self, entry: Dict[str, Any]) -> BarredWork:
        info = self.__work(entry)
        return BarredWork(self.__latin_titles(info), info.external_ids.anilist, True if info.is_adult else None)

    @staticmethod
    def __latin_titles(info: MangaInfo) -> Tuple[str, ...]:
        """:return: Los títulos que sirven para comparar, que son los que van en letras latinas."""
        return tuple(title for title in (info.title, *(info.alt_titles or [])) if not has_native_letters(title)) or (info.title,)

    def refresh_rated(self) -> bool:
        """Recorre los manhwa «boys' love» de todas las clasificaciones y en cualquier idioma. Son unas 25 peticiones."""
        if self.__rated_on is not None and (date.today() - self.__rated_on).days < _BARRED_DAYS:
            return False
        rated: List[Tuple[Tuple[str, ...], bool, bool]] = []
        # De una en una: así ninguna llega al tope de la API.
        for rating in _ALL_RATINGS:
            for offset in range(0, _MAX_OFFSET, _BARRED_SIZE):
                data = self.__json("/manga", {"includedTags[]": _TAGS[MangaGenre.YAOI], "originalLanguage[]": "ko", "contentRating[]": rating,
                                              "order[createdAt]": "asc", "limit": _BARRED_SIZE, "offset": offset})
                rated += [(self.__latin_titles(self.__work(entry)), rating not in _LISTED_RATINGS,
                           any(tag["id"] == _SCHOOL_TAG for tag in entry["attributes"]["tags"])) for entry in data["data"]]
                if not self.__has_more(data):
                    break
        if not rated:
            raise SiteError("parse", "su lista de manhwa no tiene la forma esperada")
        with self.__barred_lock:
            self.__rated, self.__rated_on = rated, date.today()
        return True

    def refresh_marked(self) -> bool:
        """Solo lo que tiene en español: lo demás son miles. Son unas 9 peticiones."""
        if self.__marked_on is not None and (date.today() - self.__marked_on).days < _BARRED_DAYS:
            return False
        marked: List[Tuple[Tuple[str, ...], bool]] = []
        for offset in range(0, _MAX_OFFSET, _BARRED_SIZE):
            data = self.__json("/manga", {"contentRating[]": _ADULT_RATING, "availableTranslatedLanguage[]": _SPANISH, "order[createdAt]": "asc",
                                          "limit": _BARRED_SIZE, "offset": offset})
            marked += [(self.__latin_titles(self.__work(entry)), any(tag["id"] == _SCHOOL_TAG for tag in entry["attributes"]["tags"]))
                       for entry in data["data"]]
            if not self.__has_more(data):
                break
        if not marked:
            raise SiteError("parse", "su lista de obras para adultos no tiene la forma esperada")
        with self.__barred_lock:
            self.__marked, self.__marked_on = marked, date.today()
        return True

    def marked_adults(self) -> List[Tuple[Tuple[str, ...], bool]]:
        with self.__barred_lock:
            return list(self.__marked)

    def rated_boys_love(self) -> List[Tuple[Tuple[str, ...], bool, bool]]:
        with self.__barred_lock:
            return list(self.__rated)

    def barred(self) -> Dict[str, BarredWork]:
        with self.__barred_lock:
            return dict(self.__barred)

    def settle_barred(self, manga_id: str, is_adult: Optional[bool]) -> None:
        with self.__barred_lock:
            one = self.__barred.get(manga_id)
            if one is not None:
                # Si no se ha podido saber, se olvida por qué id preguntar: volver a hacerlo daría lo mismo.
                self.__barred[manga_id] = replace(one, is_adult=is_adult, anilist_id=one.anilist_id if is_adult is not None else None)

    def export_state(self) -> Optional[dict]:
        with self.__barred_lock:
            if self.__barred_on is None and self.__rated_on is None and self.__marked_on is None:
                return None
            return {"barred_on": self.__barred_on.isoformat() if self.__barred_on is not None else None,
                    "marked_on": self.__marked_on.isoformat() if self.__marked_on is not None else None,
                    "marked": [[list(titles), in_school] for titles, in_school in self.__marked],
                    "rated_on": self.__rated_on.isoformat() if self.__rated_on is not None else None,
                    "rated": [[list(titles), is_adult, in_school] for titles, is_adult, in_school in self.__rated],
                    "barred": {manga_id: [list(one.titles), one.anilist_id, one.is_adult] for manga_id, one in self.__barred.items()}}

    def restore_state(self, state: Optional[dict]) -> None:
        try:
            day = date.fromisoformat(state["barred_on"])
            barred = {manga_id: BarredWork(tuple(titles), anilist_id, is_adult) for manga_id, (titles, anilist_id, is_adult) in state["barred"].items()}
            with self.__barred_lock:
                self.__barred, self.__barred_on = barred, day
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        try:
            day = date.fromisoformat(state["rated_on"])
            rated = [(tuple(titles), bool(is_adult), bool(in_school)) for titles, is_adult, in_school in state["rated"]]
            with self.__barred_lock:
                self.__rated, self.__rated_on = rated, day
        except (KeyError, TypeError, ValueError):
            pass
        try:
            day = date.fromisoformat(state["marked_on"])
            marked = [(tuple(titles), bool(in_school)) for titles, in_school in state["marked"]]
            with self.__barred_lock:
                self.__marked, self.__marked_on = marked, day
        except (KeyError, TypeError, ValueError):
            pass

    # ------------------------------------------------------------------
    # Lectura del JSON
    # ------------------------------------------------------------------

    def __json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        try:
            data = self.__client.get(path, params=params).json()
        except ValueError:
            data = None
        if not isinstance(data, dict) or data.get("result") != "ok":
            raise SiteError("parse", "no ha contestado con los datos esperados")
        return data

    @staticmethod
    def __has_more(data: Dict[str, Any]) -> bool:
        reached = data["offset"] + data["limit"]
        return reached < min(data["total"], _MAX_OFFSET)

    def __catalogue(self, params: Dict[str, Any], page: int) -> SearchPage:
        """Una página del catálogo, solo con obras que anuncian capítulos en español."""
        data = self.__json("/manga", {**params, "limit": _PAGE_SIZE, "offset": (page - 1) * _PAGE_SIZE,
                                      "availableTranslatedLanguage[]": _SPANISH, "includes[]": ["cover_art", "author", "artist"]})
        return SearchPage([self.__work(entry) for entry in data["data"] if not self.__is_never_shown(entry["attributes"])],
                          self.__has_more(data))

    def __work(self, entry: Dict[str, Any]) -> MangaInfo:
        attributes = entry["attributes"]
        title = clean_text(next(iter(attributes["title"].values())))
        by_language = [(language, clean_text(text)) for alternative in attributes["altTitles"] for language, text in alternative.items()
                       if language in _TITLE_LANGUAGES]
        by_language.sort(key=lambda item: _TITLE_LANGUAGES.index(item[0]))
        tags = [tag["id"] for tag in attributes["tags"]]
        genres = [*(_GENRES_FROM_TAG.get(tag) for tag in tags), _GENRES_FROM_DEMOGRAPHIC.get(attributes["publicationDemographic"])]
        description = attributes["description"] or {}
        return MangaInfo(
            id=entry["id"], title=title, web_url=f"{BASE_URL}/title/{entry['id']}", cover_url=self.__cover_url(entry),
            alt_titles=[text for text in dict.fromkeys(text for _, text in by_language) if text and text != title],
            # En español o nada: una sinopsis en inglés taparía la de otro sitio.
            synopsis=next((description[language].strip() for language in _SPANISH if description.get(language)), None),
            genres=[genre.value for genre in dict.fromkeys(genres) if genre is not None],
            authors=self.__people(entry, "author"), artists=self.__people(entry, "artist"),
            format=MangaFormat.ONE_SHOT if _ONE_SHOT_TAG in tags else _FORMATS.get(attributes["originalLanguage"]),
            year=attributes["year"], declared_status=_STATUSES.get(attributes["status"]),
            external_ids=self.__external_ids(attributes["links"] or {}),
            is_adult=attributes["contentRating"] == _ADULT_RATING, by_name_only=attributes["contentRating"] == _BY_NAME_RATING)

    def __chapter(self, entry: Dict[str, Any], with_moment: bool = False) -> Optional[ChapterInfo]:
        """:return: El capítulo, o None si está anunciado pero no se puede leer en ningún sitio."""
        attributes = entry["attributes"]
        if attributes.get("isUnavailable") or (not attributes["pages"] and not attributes["externalUrl"]):
            return None
        moment = datetime.fromisoformat(attributes["publishAt"]).astimezone().replace(tzinfo=None)
        groups = [clean_text(group["attributes"]["name"]) for group in self.__related_to(entry, "scanlation_group")
                  if group.get("attributes")]
        return ChapterInfo(
            key=chapter_key(attributes["chapter"]), number=attributes["chapter"], chapter_id=entry["id"],
            web_url=f"{BASE_URL}/chapter/{entry['id']}", title=clean_text(attributes["title"]) or None,
            volume=attributes["volume"], language=attributes["translatedLanguage"], group=", ".join(filter(None, groups)) or None,
            published_at=moment.date().isoformat(), external_url=attributes["externalUrl"] or None,
            released_at=moment.isoformat(timespec="minutes") if with_moment else None)

    def __related(self, entry: Dict[str, Any]) -> List[RelatedManga]:
        """Las relacionadas que tiene en español, sin las de aficionados. Las que son para adultos, marcadas y si se han pedido."""
        related: Dict[str, RelatedManga] = {}
        for work in self.__related_to(entry, "manga"):
            attributes, relation = work.get("attributes"), _RELATIONS.get(work.get("related"))
            is_adult = attributes is not None and attributes["contentRating"] == _ADULT_RATING
            if (attributes is None or relation is None or (is_adult and not self.includes_adults) or self.__is_never_shown(attributes)
                    or not set(_SPANISH) & set(attributes["availableTranslatedLanguages"] or [])):
                continue
            # Una obra puede estar enlazada dos veces; «Obra original» es entonces la que menos dice.
            if work["id"] not in related or related[work["id"]].relation == _ORIGINAL_WORK:
                related[work["id"]] = RelatedManga(work["id"], clean_text(next(iter(attributes["title"].values()))), relation,
                                                   year=attributes["year"], is_adult=is_adult)
        return list(related.values())

    @staticmethod
    def __related_to(entry: Dict[str, Any], kind: str) -> List[Dict[str, Any]]:
        return [other for other in entry["relationships"] if other["type"] == kind]

    def __people(self, entry: Dict[str, Any], role: str) -> Optional[List[str]]:
        names = (clean_text(person["attributes"]["name"]) for person in self.__related_to(entry, role) if person.get("attributes"))
        return list(dict.fromkeys(filter(None, names))) or None

    def __cover_url(self, entry: Dict[str, Any]) -> Optional[str]:
        """:return: La carátula reducida a 512 px de ancho."""
        cover = next((other for other in self.__related_to(entry, "cover_art") if other.get("attributes")), None)
        return f"{COVERS_URL}/{entry['id']}/{cover['attributes']['fileName']}.512.jpg" if cover else None

    @staticmethod
    def __external_ids(links: Dict[str, str]) -> ExternalIds:
        """MangaUpdates va en base 36. Los de menos de 7 cifras son de su web antigua y no se pueden convertir."""
        def _number(text: Optional[str], base: int = 10) -> Optional[int]:
            try:
                return int(text, base) if text else None
            except ValueError:
                return None

        updates = links.get("mu") or ""
        return ExternalIds(_number(links.get("al")), _number(links.get("mal")), _number(updates, 36) if len(updates) >= 7 else None)

    @staticmethod
    def __report(report: PageReport) -> None:
        """Cuenta cómo fue una descarga, como pide su red de servidores. Con un plazo corto y sin repetirlo.

        No pasa por el cliente: es otro servidor, y si tarda no puede frenar a las peticiones de verdad.
        """
        thread_session().post(REPORT_URL, headers={"User-Agent": USER_AGENT}, timeout=_REPORT_TIMEOUT, json={
            "url": report.url, "success": report.success, "cached": report.cached, "bytes": report.bytes,
            "duration": report.duration_ms})


class MangaDexSingleton:
    __instance = None

    def __new__(cls):
        if MangaDexSingleton.__instance is None:
            MangaDexSingleton.__instance = MangaDex()
        return MangaDexSingleton.__instance
