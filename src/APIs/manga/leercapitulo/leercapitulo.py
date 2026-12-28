"""
leercapitulo.co, todo HTML con clases propias (lc-*). La ficha trae la lista
completa de capítulos y la dirección de un capítulo se construye con su número.

Particularidades del sitio:
- Los ids de obra han cambiado ya una vez: no se puede dar por hecho que duren.
- Su buscador devuelve algo aunque la obra no esté; hay que comparar títulos.
- Un capítulo que no tiene redirige a la ficha, con un 200.
- Filtra por un género, un tema y una demografía a la vez, pero no por dos géneros.
- Las tarjetas de sus listados no dicen si la obra es para adultos. Para quitarlas
  se recorren sus catálogos de adultos una vez y se reutiliza la lista unos días.
- Si se le pide lo que es para adultos, antes solo hay que saber qué no se enseña nunca. Eso lo dicen
  dos géneros suyos y el cruce de los de adultos con dos temas: son pocas obras y pocas peticiones.
  Cuáles de las demás son para adultos se averigua después, para marcarlas.
- Marca como «smut» o «ecchi» mucha pornografía y también obras corrientes, y a los manhwa
  «boys-love» no les pone ni eso. Esas son sus sospechosas: las da aparte, y se enseñan
  mientras no se sepa más.
- Alguna obra está repetida en otro idioma y solo lo dice su título.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.manga.leercapitulo"
__module__ = "leercapitulo.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re
import threading
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qsl, urljoin, urlsplit

from bs4 import BeautifulSoup, Tag

from APIs.common.manga_models import (BarredWork, Capability, ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo,
                                      MangaOrder, MangaProviderId, PublicationStatus, SearchPage, Suspect)
from APIs.common.manga_provider_mgr import (ADULT_GENRES, NEVER_GENRES, NEVER_THEMES, AdultContentError, MangaProvider, NotShownError,
                                            UnsupportedError)
from APIs.common.manga_rules import chapter_key, clean_text
from utils.site_client import BROWSER_USER_AGENT, SiteClient, SiteError

BASE_URL = "https://www.leercapitulo.co"

# Parámetro y valor con los que filtra cada género. Varios están repetidos en inglés
# y en español como géneros distintos: se usa el que tiene más obras.
_GENRE_FILTERS: Dict[MangaGenre, Tuple[str, str]] = {
    MangaGenre.ACCIÓN: ("genre", "action"),
    MangaGenre.APOCALÍPTICO: ("theme", "post-apocalyptic"),
    MangaGenre.ARTES_MARCIALES: ("theme", "martial-arts"),
    MangaGenre.AVENTURA: ("genre", "adventure"),
    MangaGenre.CIENCIA_FICCIÓN: ("genre", "sci-fi"),
    MangaGenre.COCINA: ("theme", "cooking"),
    MangaGenre.COMEDIA: ("genre", "comedy"),
    MangaGenre.CRIMEN: ("genre", "crime"),
    MangaGenre.CULTIVO: ("genre", "wuxia"),
    MangaGenre.DEMONIOS: ("theme", "demons"),
    MangaGenre.DEPORTES: ("genre", "sports"),
    MangaGenre.DRAMA: ("genre", "drama"),
    MangaGenre.ECCHI: ("genre", "ecchi"),
    MangaGenre.ESCOLARES: ("theme", "school-life"),
    MangaGenre.FANTASÍA: ("genre", "fantasy"),
    MangaGenre.GORE: ("genre", "gore"),
    MangaGenre.HAREM: ("theme", "harem"),
    MangaGenre.HISTÓRICO: ("genre", "historical"),
    MangaGenre.ISEKAI: ("genre", "isekai"),
    MangaGenre.JOSEI: ("demographic", "josei"),
    MangaGenre.JUEGOS: ("theme", "video-games"),
    MangaGenre.MAGIA: ("theme", "magic"),
    MangaGenre.MECHA: ("genre", "mecha"),
    MangaGenre.MEDICINA: ("genre", "medical"),
    MangaGenre.MILITAR: ("theme", "military"),
    MangaGenre.MISTERIO: ("genre", "mystery"),
    MangaGenre.MÚSICA: ("theme", "music"),
    MangaGenre.PARODIA: ("genre", "parodia"),
    MangaGenre.POLICÍA: ("theme", "police"),
    MangaGenre.PSICOLÓGICO: ("genre", "psychological"),
    MangaGenre.RECUENTOS_DE_LA_VIDA: ("genre", "slice-of-life"),
    MangaGenre.REENCARNACIÓN: ("theme", "reincarnation"),
    MangaGenre.ROMANCE: ("genre", "romance"),
    MangaGenre.SAMURAI: ("theme", "samurai"),
    MangaGenre.SEINEN: ("demographic", "seinen"),
    MangaGenre.SHOUJO: ("demographic", "shojo"),
    MangaGenre.SHOUNEN: ("demographic", "shonen"),
    MangaGenre.SOBRENATURAL: ("theme", "supernatural"),
    MangaGenre.SUPERPODERES: ("genre", "superpoderes"),
    MangaGenre.SUPERVIVENCIA: ("theme", "survival"),
    MangaGenre.TERROR: ("genre", "horror"),
    MangaGenre.THRILLER: ("genre", "thriller"),
    MangaGenre.TRAGEDIA: ("genre", "tragedy"),
    MangaGenre.VAMPIROS: ("theme", "vampires"),
    MangaGenre.VIAJES_EN_EL_TIEMPO: ("theme", "time-travel"),
    MangaGenre.YAOI: ("genre", "boys-love"),
    MangaGenre.YURI: ("genre", "girls-love"),
    MangaGenre.ZOMBIS: ("theme", "zombies"),
}

# De vuelta, para leer una ficha: lo de arriba más las formas repetidas que no se usan para filtrar.
_GENRES_FROM_SLUG: Dict[str, MangaGenre] = {
    **{slug: genre for genre, (_, slug) in _GENRE_FILTERS.items()},
    "accion": MangaGenre.ACCIÓN, "apocaliptico": MangaGenre.APOCALÍPTICO, "artes-marciales": MangaGenre.ARTES_MARCIALES,
    "aventura": MangaGenre.AVENTURA, "ciencia-ficcion": MangaGenre.CIENCIA_FICCIÓN, "comedia": MangaGenre.COMEDIA,
    "crimen": MangaGenre.CRIMEN, "demonios": MangaGenre.DEMONIOS, "deporte": MangaGenre.DEPORTES,
    "fantasia": MangaGenre.FANTASÍA, "historia": MangaGenre.HISTÓRICO, "magia": MangaGenre.MAGIA,
    "militar": MangaGenre.MILITAR, "misterio": MangaGenre.MISTERIO, "musica": MangaGenre.MÚSICA,
    "policiaco": MangaGenre.POLICÍA, "psicologico": MangaGenre.PSICOLÓGICO,
    "recuentos-de-la-vida": MangaGenre.RECUENTOS_DE_LA_VIDA, "reencarnacion": MangaGenre.REENCARNACIÓN,
    "shoujo": MangaGenre.SHOUJO, "shounen": MangaGenre.SHOUNEN, "shoujo-ai": MangaGenre.YURI,
    "shounen-ai": MangaGenre.YAOI, "sobrenatural": MangaGenre.SOBRENATURAL, "superhero": MangaGenre.SUPERPODERES,
    "supervivencia": MangaGenre.SUPERVIVENCIA, "tragedia": MangaGenre.TRAGEDIA, "vampiros": MangaGenre.VAMPIROS,
    "vida-escolar": MangaGenre.ESCOLARES, "yaoi": MangaGenre.YAOI, "yuri": MangaGenre.YURI,
}

_ADULT_CATALOGUES = ("adult", "hentai", "lolicon", "shotacon")
_ADULT_INDEX_DAYS = 7
# Género y formato de los catálogos sospechosos. Delante los coreanos, que son los que más pornografía esconden.
_BOYS_LOVE_CATALOGUES = (("boys-love", "manhwa"), ("yaoi", "manhwa"))
_SUSPECT_CATALOGUES = (("smut", "manhwa"), ("ecchi", "manhwa"), ("smut", "manga"), ("ecchi", "manga"), *_BOYS_LOVE_CATALOGUES)
# El tema de las que pasan en un centro de estudios, sea un instituto o una universidad.
_SCHOOL_THEME = "school-life"
# Por encima de las 43 que tiene el mayor: solo evita un recorrido sin fin si la paginación cambia.
_MAX_PAGES = 80

_STATUSES = {"ongoing": PublicationStatus.ONGOING, "completed": PublicationStatus.FINISHED,
             "paused": PublicationStatus.PAUSED, "cancelled": PublicationStatus.CANCELLED}
_FORMATS = {"manga": MangaFormat.MANGA, "manhwa": MangaFormat.MANHWA, "manhua": MangaFormat.MANHUA}
_FORMAT_SLUGS = {work_format: slug for slug, work_format in _FORMATS.items()}

_OTHER_LANGUAGE = re.compile(r"(?i)\((?:català|catalán|english|inglés|português|français|italiano)\)|\benglish digital colou?r")

_LATEST_CHAPTERS = 3
_AGE = re.compile(r"(\d+)\s*(min|hour|day|week|month|year)")
_AGE_UNITS = {"min": timedelta(minutes=1), "hour": timedelta(hours=1), "day": timedelta(days=1),
              "week": timedelta(weeks=1), "month": timedelta(days=30), "year": timedelta(days=365)}


def _age(day: Optional[date]) -> float:
    """:return: Días que han pasado desde uno; infinito si no lo hay."""
    return (date.today() - day).days if day is not None else float("inf")


def _crossed(genres: Tuple[str, ...]) -> List[Dict[str, str]]:
    """:return: Los catálogos de esos géneros cruzados con cada tema que no se enseña."""
    return [{"genre": genre, "theme": theme} for genre in genres for theme in sorted(NEVER_THEMES)]


class LeerCapitulo(MangaProvider):
    """Proveedor de leercapitulo.co. El id de una obra es «código/slug», como en su dirección."""

    PROVIDER_ID = MangaProviderId.LEERCAPITULO
    PROVIDER_NAME = "LeerCapitulo"
    PROVIDER_SHORT_NAME = "LC"
    BASE_URL = BASE_URL
    CAPABILITIES = frozenset({Capability.LATEST, Capability.GENRES, Capability.FORMATS, Capability.ORDER_TITLE})
    # Encima de sus páginas sale un anuncio que imita un «No soy un robot».
    CLEAN_WEBSITE = False
    SEPARATES_ADULTS = True

    def __init__(self):
        self.__client = SiteClient(BASE_URL, BROWSER_USER_AGENT, self.REQUEST_SPACING_S,
                                   headers={"Accept-Language": "es-ES,es;q=0.9"})
        self.__adult_lock = threading.Lock()
        self.__adult_ids: Set[str] = set()
        self.__adult_ids_date: Optional[date] = None
        #: Las que son para adultos y no se enseñan nunca, y las sospechosas a las que les pasaría si lo fueran.
        self.__barred_lock = threading.Lock()
        self.__barred_titles: Dict[str, str] = {}
        self.__barred_ids_date: Optional[date] = None
        self.__barred_suspects: Set[str] = set()
        self.__barred_suspects_date: Optional[date] = None
        #: Las sospechosas que pasan en un centro de estudios. Es del mismo día que la anterior.
        self.__school_suspects: Set[str] = set()
        self.__suspect_lock = threading.Lock()
        #: Qué obras hay en cada catálogo sospechoso, y de qué día es la lista.
        self.__suspect_ids: Dict[str, Tuple[date, List[str]]] = {}
        self.__suspects: Dict[str, Suspect] = {}

    # ------------------------------------------------------------------
    # Contrato
    # ------------------------------------------------------------------

    def get_latest_updates(self, page: int = 1) -> SearchPage:
        """Novedades de la portada, con los tres últimos capítulos de cada obra. No hay página 2.

        El sitio dice la antigüedad («2 weeks») y no la fecha: la de cada capítulo es aproximada.
        """
        if page > 1:
            return SearchPage([])
        self.__ensure_ready()
        soup = self.__soup("/")
        releases = soup.select("article.lc-release")
        if not releases:
            raise SiteError("parse", "la portada no tiene la forma esperada")
        now = datetime.now()
        items = []
        for release in releases:
            link = release.select_one("a.lc-release-title")
            chapters = []
            for row in release.select(".lc-chapter-list li")[:_LATEST_CHAPTERS]:
                chapter_link, age = row.select_one("a.lc-chapter-link"), row.select_one(".lc-chapter-time")
                chapter = self.__chapter(chapter_link, None)
                chapter.published_at, chapter.released_at = self.__date_from_age(age.get_text() if age else "", now)
                chapters.append(chapter)
            items.append(MangaInfo(id=self.__manga_id(link["href"]), title=clean_text(link.get_text()),
                                   web_url=urljoin(BASE_URL, link["href"]), cover_url=self.__cover_url(release),
                                   last_chapter=chapters[0].key if chapters else None, latest_chapters=chapters))
        return SearchPage(self.__shown(items))

    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        return self.__catalogue({"q": query}, page)

    def search_by_genres_and_order(self, genres: List[MangaGenre], order: MangaOrder = MangaOrder.RELEVANCE,
                                   page: int = 1, work_format: Optional[MangaFormat] = None) -> SearchPage:
        if order not in (MangaOrder.RELEVANCE, MangaOrder.TITLE):
            raise UnsupportedError("LeerCapitulo solo ordena por título")
        params = self.__genre_params(genres)
        if work_format is not None:
            if work_format not in _FORMAT_SLUGS:
                raise UnsupportedError(f"LeerCapitulo no separa las obras de tipo «{work_format.value}»")
            params["type"] = _FORMAT_SLUGS[work_format]
        return self.__catalogue({**params, "sort": "az"}, page)

    def can_combine(self, genres: List[MangaGenre]) -> bool:
        try:
            self.__genre_params(genres)
        except UnsupportedError:
            return False
        return True

    @staticmethod
    def __genre_params(genres: List[MangaGenre]) -> Dict[str, str]:
        """:return: Los géneros como los pide su catálogo. Lanza UnsupportedError si no los tiene o no los combina."""
        params: Dict[str, str] = {}
        for genre in genres:
            if genre not in _GENRE_FILTERS:
                raise UnsupportedError(f"LeerCapitulo no filtra por el género «{genre.value}»")
            name, slug = _GENRE_FILTERS[genre]
            if name in params:
                raise UnsupportedError("LeerCapitulo no combina esos géneros")
            params[name] = slug
        return params

    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha con todos sus capítulos, en una sola petición. Lanza AdultContentError si es para adultos."""
        soup = self.__soup(f"/manga/{manga_id}/")
        title, facts = soup.select_one("h1"), self.__facts(soup)
        if title is None or not facts:
            raise SiteError("parse", "la ficha no tiene la forma esperada")
        slugs = [value for link in soup.select("a.badge[href]")
                 for name, value in parse_qsl(urlsplit(link["href"]).query) if name in ("genre", "theme")]
        is_adult = not ADULT_GENRES.isdisjoint(slugs)
        if not NEVER_GENRES.isdisjoint(slugs) or ((is_adult or self.__is_confirmed(manga_id)) and not NEVER_THEMES.isdisjoint(slugs)):
            raise NotShownError("no se enseña")
        if is_adult and not self.includes_adults:
            raise AdultContentError("es para adultos y no se enseña")
        demographic = facts.get("demografia", ("", ""))[1]

        rows = soup.select("a.lc-chapter-row")
        if not rows and facts.get("capitulos", ("0", ""))[0] != "0":
            raise SiteError("parse", "la lista de capítulos no tiene la forma esperada")
        chapters = []
        for row in rows:
            published_at = row.select_one(".d")
            chapters.append(self.__chapter(row, clean_text(published_at.get_text()) if published_at else None))

        alternatives, synopsis = soup.select_one("h1 + p.lc-muted"), soup.select("#sinopsis p")
        return MangaInfo(
            id=manga_id, title=clean_text(title.get_text()), web_url=f"{BASE_URL}/manga/{manga_id}/",
            # La suya y no la primera de la página, que es la de otra obra: al lado hay una lista de populares.
            cover_url=self.__cover_url(cover) if (cover := soup.select_one(".lc-cover-lg")) is not None else None,
            alt_titles=[text for text in map(clean_text, alternatives.get_text().split("·")) if text] if alternatives else [],
            synopsis="\n\n".join(text for text in (p.get_text().strip() for p in synopsis) if text) or None,
            genres=list(dict.fromkeys(_GENRES_FROM_SLUG[slug].value for slug in [*slugs, demographic]
                                      if slug in _GENRES_FROM_SLUG)),
            authors=self.__names(facts.get("autor")), artists=self.__names(facts.get("dibujo")),
            format=_FORMATS.get(facts.get("tipo", ("", ""))[1]),
            declared_status=_STATUSES.get(facts.get("estado", ("", ""))[1]),
            last_chapter=chapters[0].key if chapters else None, chapters=chapters, is_adult=is_adult)

    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        path = f"/leer/{manga_id}/{chapter.chapter_id}/"
        response = self.__client.get(path)
        images = BeautifulSoup(response.text, "html.parser").select("#lcPages img")
        # Si no tiene el capítulo, contesta con la ficha de la obra.
        if not images and not urlsplit(response.url).path.startswith("/manga/"):
            raise SiteError("parse", "el capítulo no tiene la forma esperada")
        return ChapterPages(urls=[urljoin(BASE_URL, image.get("data-src") or image["src"]) for image in images],
                            headers={"User-Agent": BROWSER_USER_AGENT, "Referer": f"{BASE_URL}/"},
                            provider_id=self.PROVIDER_ID, chapter_key=chapter.key, web_url=urljoin(BASE_URL, path))

    # ------------------------------------------------------------------
    # Obras para adultos
    # ------------------------------------------------------------------

    def prepare(self) -> bool:
        """Pide lo que hay que apartar antes de enseñar nada, si no se sabe.

        Con lo que es para adultos oculto, sus catálogos: unas 15 peticiones. Si se enseña, solo lo que no
        se puede ver nunca, que son 6: saber cuáles son las demás solo hace falta para marcarlas.
        """
        if self.is_ready():
            return False
        return self.__read_barred(_ADULT_INDEX_DAYS) if self.includes_adults else self.__read_adults()

    def keep_up(self) -> bool:
        if self.__adult_ids_date is None and self.__barred_ids_date is None:
            # Nadie le ha pedido todavía un listado.
            return False
        # También con ello oculto: así, enseñarlo solo cuesta volver a pedir la portada.
        return self.__read_barred(1 if self.includes_adults else _ADULT_INDEX_DAYS) or self.__read_adults() or self.__read_barred_suspects()

    def is_ready(self) -> bool:
        if self.includes_adults:
            return _age(self.__barred_ids_date) < _ADULT_INDEX_DAYS
        # Una lista vieja vale mientras se renueva.
        return self.__adult_ids_date is not None

    def __read_adults(self) -> bool:
        """:return: True si ha recorrido los catálogos de adultos, porque faltaban o han pasado unos días."""
        with self.__adult_lock:
            if _age(self.__adult_ids_date) < _ADULT_INDEX_DAYS:
                return False
            titles = self.__all_in([{"genre": genre} for genre in _ADULT_CATALOGUES])
            if not titles:
                raise SiteError("parse", "sus catálogos de adultos no tienen la forma esperada")
            self.__adult_ids, self.__adult_ids_date = set(titles), date.today()
            return True

    def __read_barred(self, max_days: int) -> bool:
        """:return: True si ha pedido qué obras para adultos no se enseñan nunca, porque no se sabía o es de hace esos días."""
        with self.__barred_lock:
            if _age(self.__barred_ids_date) < max_days:
                return False
            titles = self.__all_in([*({"genre": genre} for genre in sorted(NEVER_GENRES)), *_crossed(("adult", "hentai"))])
            if not titles:
                raise SiteError("parse", "sus catálogos no tienen la forma esperada")
            self.__barred_titles, self.__barred_ids_date = titles, date.today()
            return True

    def __read_barred_suspects(self) -> bool:
        """:return: True si ha pedido qué sospechosas no se enseñan si resultan ser para adultos."""
        with self.__barred_lock:
            if _age(self.__barred_suspects_date) < _ADULT_INDEX_DAYS:
                return False
            barred = set(self.__all_in(_crossed(("smut", "ecchi", "boys-love"))))
            self.__school_suspects = set(self.__all_in([
                {"genre": "smut", "theme": _SCHOOL_THEME}, {"genre": "ecchi", "theme": _SCHOOL_THEME},
                {"genre": "boys-love", "theme": _SCHOOL_THEME, "type": "manhwa"}]))
            self.__barred_suspects = barred
            self.__barred_suspects_date = date.today()
            return True

    def __all_in(self, catalogues: List[Dict[str, str]]) -> Dict[str, str]:
        """:return: Las obras que hay en alguno de esos catálogos: su id y su título."""
        return {manga_id: title for params in catalogues for manga_id, title in self.__whole_catalogue(params).items()}

    def refresh_barred(self) -> bool:
        return self.__read_barred(_ADULT_INDEX_DAYS)

    def barred(self) -> Dict[str, BarredWork]:
        return {manga_id: BarredWork((title,)) for manga_id, title in self.__barred_titles.items()}

    def is_known_adult(self, manga_id: str) -> bool:
        return manga_id in self.__adult_ids

    def never_shows(self, manga_id: str) -> bool:
        if manga_id in self.__barred_titles:
            return True
        # Con ellas ocultas ya no salen, y quitarlas aquí impediría encontrar una que se guardó antes de saberlo.
        if not self.includes_adults or not self.__is_confirmed(manga_id):
            return False
        # Una sospechosa confirmada no se enseña hasta saber si se puede.
        return self.__barred_suspects_date is None or manga_id in self.__barred_suspects

    def __is_confirmed(self, manga_id: str) -> bool:
        """:return: True si es una sospechosa que ha resultado ser para adultos."""
        suspect = self.__suspects.get(manga_id)
        return suspect is not None and suspect.is_adult is True

    def refresh_suspects(self) -> bool:
        """Recorre el primer catálogo sospechoso que falte o sea viejo. Son unas 122 peticiones entre todos."""
        for genre, kind in _SUSPECT_CATALOGUES:
            name = f"{genre}:{kind}"
            listed_on, _ = self.__suspect_ids.get(name, (date.min, []))
            if (date.today() - listed_on).days < _ADULT_INDEX_DAYS:
                continue
            titles = self.__whole_catalogue({"genre": genre, "type": kind, "sort": "az"})
            with self.__suspect_lock:
                self.__suspect_ids[name] = date.today(), list(titles)
                listed = dict.fromkeys(manga_id for catalogue in (f"{one}:{two}" for one, two in _SUSPECT_CATALOGUES)
                                       for manga_id in self.__suspect_ids.get(catalogue, (None, []))[1])
                # Lo ya averiguado se conserva; lo que ha salido de los catálogos se olvida.
                self.__suspects = {manga_id: self.__suspects.get(manga_id) or Suspect(titles[manga_id]) for manga_id in listed}
            return True
        return False

    def suspects(self) -> Dict[str, Suspect]:
        with self.__suspect_lock:
            boys_love = {manga_id for genre, kind in _BOYS_LOVE_CATALOGUES
                         for manga_id in self.__suspect_ids.get(f"{genre}:{kind}", (None, []))[1]}
            return {manga_id: replace(suspect, is_boys_love=manga_id in boys_love, in_school=manga_id in self.__school_suspects) for manga_id, suspect in self.__suspects.items()
                    if manga_id not in self.__adult_ids}

    def settle_suspect(self, manga_id: str, is_adult: Optional[bool]) -> None:
        with self.__suspect_lock:
            if manga_id in self.__suspects:
                self.__suspects[manga_id] = replace(self.__suspects[manga_id], is_adult=is_adult, checked_at=date.today().isoformat())

    def settle_cast(self, manga_id: str, is_among_adults: bool) -> None:
        with self.__suspect_lock:
            if manga_id in self.__suspects:
                self.__suspects[manga_id] = replace(self.__suspects[manga_id], is_among_adults=is_among_adults)

    def __whole_catalogue(self, params: Dict[str, str]) -> Dict[str, str]:
        """:return: Todas las obras de un catálogo, página a página: su id y su título."""
        titles: Dict[str, str] = {}
        for page in range(1, _MAX_PAGES + 1):
            cards, has_more = self.__cards(params, page)
            for link in (card.select_one("a.lc-card-name") for card in cards):
                titles[self.__manga_id(link["href"])] = clean_text(link.get_text())
            if not has_more:
                break
        return titles

    def export_state(self) -> Optional[dict]:
        if self.__adult_ids_date is None and self.__barred_ids_date is None:
            return None

        def _list(ids: Set[str], day: Optional[date]) -> list:
            return [day.isoformat() if day is not None else None, sorted(ids)]

        with self.__suspect_lock:
            return {"adult_ids": sorted(self.__adult_ids),
                    "date": self.__adult_ids_date.isoformat() if self.__adult_ids_date is not None else None,
                    "barred": [self.__barred_ids_date.isoformat() if self.__barred_ids_date is not None else None, self.__barred_titles],
                    "school_suspects": sorted(self.__school_suspects),
                    "barred_if_adult": _list(self.__barred_suspects, self.__barred_suspects_date),
                    "suspect_ids": {name: [listed_on.isoformat(), ids] for name, (listed_on, ids) in self.__suspect_ids.items()},
                    "suspects": {manga_id: [one.title, one.is_adult, one.checked_at, one.is_among_adults] for manga_id, one in self.__suspects.items()}}

    def restore_state(self, state: Optional[dict]) -> None:
        def _read(listed: list) -> Tuple[Set[str], Optional[date]]:
            day, ids = listed
            return set(map(str, ids)), date.fromisoformat(day) if day else None

        # Cada parte por su cuenta: una que falte, por ser el estado de otra versión, se vuelve a pedir.
        try:
            self.__adult_ids, self.__adult_ids_date = _read([state["date"], state["adult_ids"]])
        except (KeyError, TypeError, ValueError):
            pass
        try:
            school, barred = set(map(str, state["school_suspects"])), _read(state["barred_if_adult"])
            self.__school_suspects, (self.__barred_suspects, self.__barred_suspects_date) = school, barred
        except (KeyError, TypeError, ValueError):
            pass
        try:
            day, titles = state["barred"]
            titles, day = {str(manga_id): str(title) for manga_id, title in titles.items()}, date.fromisoformat(day) if day else None
            self.__barred_titles, self.__barred_ids_date = titles, day
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        try:
            suspect_ids = {name: (date.fromisoformat(day), list(listed)) for name, (day, listed) in state.get("suspect_ids", {}).items()}
            suspects = {manga_id: Suspect(*values) for manga_id, values in state.get("suspects", {}).items()}
        except (AttributeError, TypeError, ValueError):
            return
        with self.__suspect_lock:
            self.__suspect_ids, self.__suspects = suspect_ids, suspects

    def __ensure_ready(self) -> None:
        """Pide lo imprescindible para listar, si falta. Lo que sea viejo lo renueva keep_up()."""
        self.prepare()

    def __shown(self, items: List[MangaInfo]) -> List[MangaInfo]:
        """:return: Las obras de un listado que se pueden dar, con las que son para adultos marcadas si se han pedido."""
        # Se puede haber pedido con el listado ya en camino, sin saber aún qué no se enseña nunca.
        includes_adults = self.includes_adults and self.is_ready()
        shown = []
        for item in items:
            item.is_adult = item.id in self.__adult_ids
            if (includes_adults or not item.is_adult) and not self.never_shows(item.id) and not _OTHER_LANGUAGE.search(item.title):
                shown.append(item)
        return shown

    # ------------------------------------------------------------------
    # Lectura del HTML
    # ------------------------------------------------------------------

    def __soup(self, path: str, params: Optional[Dict[str, str]] = None) -> BeautifulSoup:
        return BeautifulSoup(self.__client.get(path, params=params).text, "html.parser")

    def __cards(self, params: Dict[str, str], page: int) -> Tuple[List[Tag], bool]:
        """:return: Tarjetas de una página del catálogo y si hay más."""
        soup = self.__soup("/manga/", {**params, **({"page": str(page)} if page > 1 else {})})
        cards = soup.select("article.lc-card")
        # Sin resultados sigue estando el formulario de filtros; si falta, la página es otra cosa.
        if not cards and soup.select_one("select[name=genre]") is None:
            raise SiteError("parse", "el catálogo no tiene la forma esperada")
        return cards, soup.select_one("a.page-link[rel=next]") is not None

    def __catalogue(self, params: Dict[str, str], page: int) -> SearchPage:
        """Una página del catálogo con los filtros dados, ya sin lo que no se enseña."""
        self.__ensure_ready()
        cards, has_more = self.__cards(params, page)
        items = []
        for card in cards:
            link, chapter, status = (card.select_one(css) for css in ("a.lc-card-name", "a.lc-chapter-link", "span.lc-muted"))
            badge = card.select_one(".lc-card-badge")
            items.append(MangaInfo(
                id=self.__manga_id(link["href"]), title=clean_text(link.get_text()),
                web_url=urljoin(BASE_URL, link["href"]), cover_url=self.__cover_url(card),
                format=_FORMATS.get(clean_text(badge.get_text()).lower()) if badge else None,
                declared_status=_STATUSES.get(clean_text(status.get_text()).lower()) if status else None,
                last_chapter=chapter_key(self.__chapter_number(chapter["href"])) if chapter else None))
        return SearchPage(self.__shown(items), has_more)

    def __chapter(self, link: Tag, published_at: Optional[str]) -> ChapterInfo:
        """Capítulo a partir de su enlace; el número solo está entero en la dirección."""
        number = self.__chapter_number(link["href"])
        return ChapterInfo(key=chapter_key(number), number=number, chapter_id=number,
                           web_url=urljoin(BASE_URL, link["href"]), published_at=published_at or None)

    @staticmethod
    def __chapter_number(href: str) -> str:
        """:return: Último tramo de /leer/<código>/<slug>/<número>/."""
        return href.rstrip("/").rsplit("/", 1)[-1]

    @staticmethod
    def __manga_id(href: str) -> str:
        """:return: «código/slug» de /manga/<código>/<slug>/."""
        return "/".join(urlsplit(href).path.strip("/").split("/")[1:3])

    @staticmethod
    def __cover_url(node: Tag) -> Optional[str]:
        image = node.select_one("img[src*='/covers/']")
        return urljoin(BASE_URL, image["src"]) if image else None

    @staticmethod
    def __facts(soup: BeautifulSoup) -> Dict[str, Tuple[str, str]]:
        """Los datos de la ficha: nombre en minúsculas → (texto, slug del enlace si lo lleva)."""
        facts = {}
        for item in soup.select(".lc-facts li"):
            name = item.select_one(".k")
            value = name.find_next_sibling() if name else None
            if value is not None:
                query = parse_qsl(urlsplit(value.get("href", "")).query)
                facts[clean_text(name.get_text()).lower()] = (clean_text(value.get_text()), query[0][1] if query else "")
        return facts

    @staticmethod
    def __names(fact: Optional[Tuple[str, str]]) -> Optional[List[str]]:
        """:return: Nombres separados por comas; None si la ficha no trae ese dato."""
        return [name for name in map(clean_text, fact[0].split(",")) if name] if fact else None

    @staticmethod
    def __date_from_age(age: str, now: datetime) -> Tuple[Optional[str], Optional[str]]:
        """:return: Día aproximado de «2 weeks» y, si la antigüedad va en horas o minutos, también el momento."""
        match = _AGE.search(age)
        if match is None:
            return None, None
        moment = now - int(match[1]) * _AGE_UNITS[match[2]]
        return moment.date().isoformat(), moment.isoformat(timespec="minutes") if match[2] in ("min", "hour") else None


class LeerCapituloSingleton:
    __instance = None

    def __new__(cls):
        if LeerCapituloSingleton.__instance is None:
            LeerCapituloSingleton.__instance = LeerCapitulo()
        return LeerCapituloSingleton.__instance
