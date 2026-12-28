"""
anilist.co, por su API pública de GraphQL: qué anime y qué manga son la misma historia, de
qué géneros es cada uno y qué obras son para adultos.

Particularidades del servicio:
- Unas 30 peticiones por minuto; lo que queda y cuándo se renueva lo dice en sus cabeceras.
  Juntar varias preguntas en una petición no ahorra: cada una cuenta.
- La relación «SOURCE» solo existe en la versión 2 de relationType; en la otra, la obra de
  origen viene como «ADAPTATION».
- Una obra que no existe es un 404, no un fallo.

Solo se le manda el título o el identificador de una obra. Lo usan los dos medios: este módulo no
puede importar nada del manga, que no se carga hasta que se entra en él.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.metadata"
__module__ = "anilist.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import threading
import time

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, TypeVar

import requests

from APIs.common.models import MediaType, PublicationStatus
from APIs.common.provider_base import has_native_letters
from utils.site_client import SiteClient, SiteError

API_URL = "https://graphql.anilist.co"
USER_AGENT = "MiBiblioteca/0.8"

_NODE = ("id idMal type format status title{romaji english native} synonyms popularity "
         "startDate{year month} coverImage{large}")
_STAFF = "staff(perPage:6){edges{role node{name{full}}}}"
_RATING = "isAdult countryOfOrigin format genres tags{name} title{romaji english native} synonyms"
_TAGS = "genres tags{name rank isMediaSpoiler isGeneralSpoiler}"
_MEDIA = f"{_NODE} {_STAFF} {_TAGS} relations{{edges{{relationType(version:2) node{{{_NODE} {_STAFF}}}}}}}"

#: Papeles de quien escribe y de quien dibuja una obra. Traductores, rotulistas y ayudantes no son ninguno.
_AUTHOR_ROLES = ("story", "original story", "original creator")
_ARTIST_ROLES = ("art", "illustration")

_STATUSES = {"RELEASING": PublicationStatus.ONGOING, "FINISHED": PublicationStatus.FINISHED,
             "HIATUS": PublicationStatus.PAUSED, "CANCELLED": PublicationStatus.CANCELLED}

_T = TypeVar("_T")

#: Fecha de lo anunciado sin fecha: queda siempre en el futuro.
UNDATED = "9999"


@dataclass(frozen=True)
class MediaTag:
    """Algo que caracteriza a una obra, con cuánto la caracteriza: de 0 a 100, según los votos de los lectores."""
    name: str
    rank: int
    #: Si contarlo destripa la obra.
    is_spoiler: bool = False


@dataclass(frozen=True)
class MediaNode:
    """Un anime o un manga en AniList.

    starts_at es AAAA o AAAA-MM, UNDATED si está anunciado sin fecha y None si no se sabe.
    relations, genres y tags valen None si no se ha preguntado: solo los trae la obra que se pide,
    no las que cuelgan de ella.
    """
    id: int
    media: MediaType
    title: str
    mal_id: Optional[int] = None
    format: Optional[str] = None
    status: Optional[PublicationStatus] = None
    #: Los demás títulos, con el inglés y el original delante.
    alt_titles: Tuple[str, ...] = ()
    authors: Tuple[str, ...] = ()
    artists: Tuple[str, ...] = ()
    popularity: int = 0
    starts_at: Optional[str] = None
    cover_url: Optional[str] = None
    relations: Optional[Tuple[Tuple[str, "MediaNode"], ...]] = field(default=None, repr=False)
    genres: Optional[Tuple[str, ...]] = None
    tags: Optional[Tuple[MediaTag, ...]] = field(default=None, repr=False)

    @property
    def titles(self) -> Tuple[str, ...]:
        """:return: Todos sus títulos, el principal delante."""
        return self.title, *self.alt_titles

    @property
    def latin_titles(self) -> Tuple[str, ...]:
        """:return: Los títulos que se pueden escribir y comparar: sin los que van en japonés, coreano o chino."""
        return tuple(title for title in self.titles if not has_native_letters(title))

    @property
    def search_title(self) -> str:
        """:return: El título por el que buscarla en un sitio en español. A una obra coreana casi nadie la llama por su
        nombre romanizado: va el inglés.
        """
        is_korean = any("\uac00" <= char <= "\ud7a3" for title in self.alt_titles[:2] for char in title)
        latin = self.latin_titles
        return latin[1] if is_korean and len(latin) > 1 else self.title

    @property
    def year(self) -> Optional[int]:
        """:return: Año en que empieza, o None si no se sabe."""
        return int(self.starts_at[:4]) if self.starts_at and self.starts_at != UNDATED else None

    def is_released(self, today: str) -> bool:
        """:param today: Hoy, en AAAA-MM-DD.
        :return: False si está anunciado y aún no ha empezado.
        """
        return self.starts_at is None or self.starts_at <= today[:len(self.starts_at)]


@dataclass(frozen=True)
class MediaRating:
    """Lo que dice AniList de para quién es un manga o una novela, y los títulos con los que reconocerlo."""
    titles: Tuple[str, ...]
    is_adult: bool
    #: Código de dos letras: «JP», «KR»…
    country: Optional[str] = None
    format: Optional[str] = None
    genres: Tuple[str, ...] = ()
    tags: Tuple[str, ...] = ()


class AniListClient:
    """Pregunta a AniList. Todos los métodos salen a la red en el hilo que llama y lanzan SiteError si no puede contestar."""

    #: Segundos entre dos peticiones, para no pasar de 30 por minuto.
    REQUEST_SPACING_S: float = 2.1
    #: Espera tras un «demasiadas peticiones» que no diga cuánto.
    DEFAULT_PAUSE_S: float = 60
    #: Peticiones de cada minuto que lo que no corre prisa deja libres para lo demás.
    RESERVED: int = 8
    #: Las obras por las que se puede preguntar a la vez dando sus ids.
    IDS_PER_REQUEST: int = 50
    #: Lo que tarda en renovarse la cuenta de peticiones.
    LIMIT_WINDOW_S: float = 60

    def __init__(self):
        self.__client = SiteClient(API_URL, USER_AGENT, spacing_s=self.REQUEST_SPACING_S)
        self.__lock = threading.Lock()
        self.__paused_until: float = float("-inf")
        #: Preguntas que alguien está esperando ahora mismo.
        self.__urgent: int = 0
        #: Las que quedan en este minuto y desde cuándo se cuenta.
        self.__remaining: int = self.RESERVED + 1
        self.__window_at: float = float("-inf")
        #: Lo ya preguntado en esta sesión. Cambia tan poco que no merece caducar.
        self.__answers: Dict[Tuple[str, str], Any] = {}
        #: Un cerrojo por pregunta: si dos hilos hacen la misma a la vez, el segundo espera la respuesta del primero.
        self.__asking: Dict[Tuple[str, str], threading.Lock] = {}

    def by_id(self, anilist_id: int) -> Optional[MediaNode]:
        """:return: La obra con ese id de AniList y sus relaciones, o None si no existe."""
        return self.__remember(("id", str(anilist_id)), lambda: self.__one("query($id:Int){Media(id:$id){" + _MEDIA + "}}", {"id": anilist_id}))

    def anime_by_mal_id(self, mal_id: int) -> Optional[MediaNode]:
        """:return: El anime con ese id de MyAnimeList y sus relaciones, o None si AniList no lo tiene."""
        return self.__remember(("mal", str(mal_id)),
                               lambda: self.__one("query($id:Int){Media(idMal:$id,type:ANIME){" + _MEDIA + "}}", {"id": mal_id}))

    def search(self, title: str, media: MediaType) -> List[MediaNode]:
        """:return: Las obras de ese medio que se parecen al título, con sus relaciones. Siempre sale algo: hay que comparar."""
        return self.__remember((media.value, title), lambda: self.__search(title, media))

    def ratings(self, title: str) -> List[MediaRating]:
        """Los mangas y novelas que se parecen a un título, con lo que hace falta para saber si son para adultos.

        No corre prisa: quien pregunte por muchos tiene que esperar a has_room() cada vez.
        """
        data = self.__post("query($s:String){Page(perPage:10){media(search:$s,type:MANGA){" + _RATING + "}}}", {"s": title})
        try:
            return [_to_rating(raw) for raw in data["Page"]["media"]] if data is not None else []
        except (KeyError, TypeError, ValueError) as exc:
            raise SiteError("parse", "contesta algo que no se entiende") from exc

    def adult_flags(self, anilist_ids: Sequence[int]) -> Dict[int, bool]:
        """Si unos mangas son para adultos, por su id y en una sola petición. No corre prisa, como ratings().

        :param anilist_ids: Como mucho, IDS_PER_REQUEST.
        :return: Lo que dice de cada uno. Falta el que no exista.
        """
        data = self.__post("query($i:[Int]){Page(perPage:50){media(id_in:$i,type:MANGA){id isAdult}}}", {"i": list(anilist_ids)})
        try:
            return {int(raw["id"]): bool(raw["isAdult"]) for raw in data["Page"]["media"]} if data is not None else {}
        except (KeyError, TypeError, ValueError) as exc:
            raise SiteError("parse", "contesta algo que no se entiende") from exc

    def has_room(self) -> bool:
        """:return: Si se puede preguntar ya algo que no corre prisa sin quitarle el sitio a lo que sí."""
        with self.__lock:
            moment = time.monotonic()
            return (not self.__urgent and moment >= self.__paused_until
                    and (self.__remaining > self.RESERVED or moment - self.__window_at > self.LIMIT_WINDOW_S))

    def __remember(self, key: Tuple[str, str], ask: Callable[[], _T]) -> _T:
        with self.__lock:
            asking = self.__asking.setdefault(key, threading.Lock())
        with asking:
            if key not in self.__answers:
                self.__answers[key] = ask()
            return self.__answers[key]

    def __search(self, title: str, media: MediaType) -> List[MediaNode]:
        data = self.__ask("query($s:String,$t:MediaType){Page(perPage:8){media(search:$s,type:$t){" + _MEDIA + "}}}",
                          {"s": title, "t": media.name})
        try:
            return [_to_node(raw) for raw in data["Page"]["media"]] if data is not None else []
        except (KeyError, TypeError, ValueError) as exc:
            raise SiteError("parse", "contesta algo que no se entiende") from exc

    def __one(self, query: str, variables: Dict[str, Any]) -> Optional[MediaNode]:
        data = self.__ask(query, variables)
        try:
            return _to_node(data["Media"]) if data is not None and data["Media"] is not None else None
        except (KeyError, TypeError, ValueError) as exc:
            raise SiteError("parse", "contesta algo que no se entiende") from exc

    def __ask(self, query: str, variables: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Como __post(), pero apartando mientras tanto lo que no corre prisa."""
        with self.__lock:
            self.__urgent += 1
        try:
            return self.__post(query, variables)
        finally:
            with self.__lock:
                self.__urgent -= 1

    def __post(self, query: str, variables: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """:return: Los datos, o None si lo que se pide no existe."""
        with self.__lock:
            if time.monotonic() < self.__paused_until:
                raise SiteError("blocked", "ha pedido que se espere un poco")
        try:
            response = self.__client.post("", json={"query": query, "variables": variables})
        except SiteError as exc:
            if exc.status == 404:
                return None
            if exc.kind == "blocked":
                self.__pause(exc.retry_after or self.DEFAULT_PAUSE_S)
            raise
        self.__note_limit(response)
        try:
            return response.json()["data"]
        except (ValueError, KeyError, TypeError) as exc:
            raise SiteError("parse", "contesta algo que no se entiende") from exc

    def __pause(self, seconds: float) -> None:
        with self.__lock:
            self.__paused_until = time.monotonic() + seconds

    def __note_limit(self, response: requests.Response) -> None:
        """Anota cuántas peticiones quedan en este minuto. Si era la última, no se pide más hasta que se renueve."""
        remaining = response.headers.get("X-RateLimit-Remaining", "")
        if remaining.isdigit():
            with self.__lock:
                previous, self.__remaining = self.__remaining, int(remaining)
                # Si quedan más que antes es que la cuenta se ha renovado. Si debía haberlo hecho y no, se espera otro tanto.
                if self.__remaining > previous or time.monotonic() - self.__window_at > self.LIMIT_WINDOW_S:
                    self.__window_at = time.monotonic()
        if remaining == "0":
            self.__pause(self.DEFAULT_PAUSE_S)


def _titles(raw: Dict[str, Any]) -> List[str]:
    """:return: Todos los títulos de una obra sin repetir, con el romanizado, el inglés y el original delante."""
    names = raw["title"]
    titles = (names["romaji"], names["english"], names["native"], *(raw["synonyms"] or []))
    return list(dict.fromkeys(title for title in titles if title))


def _to_rating(raw: Dict[str, Any]) -> MediaRating:
    return MediaRating(tuple(_titles(raw)), bool(raw["isAdult"]), raw["countryOfOrigin"], raw["format"], tuple(raw["genres"] or ()),
                       tuple(tag["name"] for tag in raw.get("tags") or ()))


def _to_node(raw: Dict[str, Any]) -> MediaNode:
    titles = _titles(raw) or [""]
    start = raw["startDate"] or {}
    starts_at = None
    if start.get("year"):
        starts_at = f"{start['year']}-{start['month']:02}" if start.get("month") else str(start["year"])
    elif raw["status"] == "NOT_YET_RELEASED":
        starts_at = UNDATED
    relations = raw.get("relations")
    return MediaNode(
        id=int(raw["id"]),
        media=MediaType[raw["type"]],
        title=titles[0],
        mal_id=raw["idMal"],
        format=raw["format"],
        status=_STATUSES.get(raw["status"]),
        alt_titles=tuple(titles[1:]),
        authors=_people(raw, _AUTHOR_ROLES),
        artists=_people(raw, _ARTIST_ROLES),
        popularity=raw["popularity"] or 0,
        starts_at=starts_at,
        cover_url=(raw.get("coverImage") or {}).get("large"),
        relations=(None if relations is None
                   else tuple((edge["relationType"], _to_node(edge["node"])) for edge in relations["edges"])),
        genres=tuple(raw["genres"]) if raw.get("genres") is not None else None,
        tags=tuple(map(_to_tag, raw["tags"])) if raw.get("tags") is not None else None
    )


def _to_tag(raw: Dict[str, Any]) -> MediaTag:
    return MediaTag(raw["name"], int(raw["rank"] or 0), bool(raw["isMediaSpoiler"] or raw["isGeneralSpoiler"]))


def _people(raw: Dict[str, Any], roles: Tuple[str, ...]) -> Tuple[str, ...]:
    """:return: Quienes tienen alguno de esos papeles, solo o con otro: «Story & Art», «Art (vols 1-3)»…"""
    edges = (raw.get("staff") or {}).get("edges") or []
    return tuple(dict.fromkeys(edge["node"]["name"]["full"] for edge in edges
                               if any(part.strip() in roles for part in (edge["role"] or "").lower().split("(")[0].split("&"))))
