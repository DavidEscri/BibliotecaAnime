"""
Contrato de los proveedores de manga y gestor que les pregunta.

A diferencia del de anime, este gestor no prueba un sitio detrás de otro: una obra
se busca en todos y se junta. Por eso pregunta a uno concreto y distingue «no hay»
de «ha fallado». Quién combina las respuestas es cosa de quien lo usa.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.common"
__module__ = "manga_provider_mgr.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, FrozenSet, List, Optional

from APIs.common.manga_models import (Capability, ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo,
                                      MangaOrder, MangaProviderId, RelatedManga, SearchPage, Suspect)
from APIs.common.manga_rules import number_single_chapter
from APIs.common.provider_base import ProviderBase, ProviderRegistry
from utils.site_client import SiteError


class UnsupportedError(Exception):
    """El sitio no sabe hacer lo que se le pide. No es un fallo suyo."""


class NotShownError(Exception):
    """El sitio tiene la obra, pero la aplicación no la enseña. El texto sigue al nombre del sitio."""


class AdultContentError(NotShownError):
    """La obra es para adultos."""


#: Géneros con los que un sitio marca expresamente una obra como +18. Solo eso: lo que
#: únicamente lo sugiere ("mature", "smut", "ecchi"…) no cuenta y la obra se enseña.
ADULT_GENRES = frozenset({"adult", "adulto", "adultos", "hentai", "erotico", "erotica", "lolicon", "shotacon",
                          "porn", "pornographic"})

#: La misma marca, cuando el sitio la pone en el título.
_ADULT_TITLE = re.compile(r"(?i)\+\s?18\b|\br-?18\b")


class MangaProvider(ProviderBase, ABC):
    """Contrato que debe cumplir cualquier proveedor de manga.

    Un método lanza si algo falla y devuelve vacío solo si el sitio contestó que
    no hay: nunca al revés. Quita siempre lo que es para adultos y los capítulos
    que no están en español, y traduce los géneros a MangaGenre.

    No hace ninguna petición al importarse ni al construirse.
    """

    ID_ENUM = MangaProviderId

    #: Lo que sabe hacer además de lo obligatorio.
    CAPABILITIES: FrozenSet[Capability] = frozenset()

    #: Segundos mínimos entre dos peticiones al sitio.
    REQUEST_SPACING_S: float = 1.0

    #: False si el estado de publicación que declara no es de fiar.
    DECLARES_STATUS: bool = True

    #: False si las fechas antiguas de sus capítulos son las de una carga masiva.
    DATES_ARE_REAL: bool = False

    #: False si enlaza imágenes de servidores ajenos, que pueden estar muertas.
    HOSTS_ITS_IMAGES: bool = True

    #: False si tiene tan pocas obras que no da para recomendar.
    LARGE_CATALOGUE: bool = True

    #: False si su web pone delante anuncios que engañan: para salir al navegador se prefiere otro sitio.
    CLEAN_WEBSITE: bool = True

    @abstractmethod
    def search_by_query(self, query: str, page: int = 1) -> SearchPage:
        """Busca obras por texto. Puede devolver ruido: comparar títulos es de quien llama.

        :param query: Texto de búsqueda.
        :param page: Página, desde 1.
        """

    @abstractmethod
    def get_manga_info(self, manga_id: str) -> MangaInfo:
        """Ficha de una obra. Trae los capítulos solo si vienen en la misma petición.

        :param manga_id: Identificador de la obra en el sitio.
        """

    @abstractmethod
    def get_chapter_pages(self, manga_id: str, chapter: ChapterInfo) -> ChapterPages:
        """Páginas de un capítulo. Se piden al abrirlo, no antes: hay direcciones que caducan.

        :param manga_id: Identificador de la obra en el sitio.
        :param chapter: Capítulo de ese mismo sitio.
        :return: Páginas; con urls vacío si el sitio no tiene ese capítulo.
        """

    def get_chapters(self, manga_id: str) -> List[ChapterInfo]:
        """Todos los capítulos en español de una obra. Por defecto, los que trae su ficha.

        :param manga_id: Identificador de la obra en el sitio.
        """
        return self.get_manga_info(manga_id).chapters or []

    def get_latest_updates(self, page: int = 1) -> SearchPage:
        """Obras con capítulos recientes, con ellos en latest_chapters. Exige Capability.LATEST.

        :param page: Página, desde 1.
        """
        raise UnsupportedError(f"{self.PROVIDER_NAME} no tiene portada de novedades")

    def search_by_genres_and_order(self, genres: List[MangaGenre], order: MangaOrder = MangaOrder.RELEVANCE,
                                   page: int = 1, work_format: Optional[MangaFormat] = None) -> SearchPage:
        """Catálogo con todos los géneros pedidos a la vez.

        Lanza UnsupportedError si no sabe filtrar por alguno, combinarlos, ordenar
        así o separar ese tipo de obra: devolver otra cosa sin decirlo sería peor.

        :param genres: Géneros que tiene que cumplir cada obra; vacío para todo el catálogo.
        :param order: Criterio de orden.
        :param page: Página, desde 1.
        :param work_format: Tipo de obra, o None para todos. Exige Capability.FORMATS, que
            asegura los tres orígenes: manga, manhwa y manhua.
        """
        raise UnsupportedError(f"{self.PROVIDER_NAME} no filtra por género")

    def can_combine(self, genres: List[MangaGenre]) -> bool:
        """:return: Si sabe buscar obras que cumplan todos esos géneros a la vez. No sale a la red."""
        return False

    def get_updates_since(self, since: str) -> List[MangaInfo]:
        """Obras actualizadas desde una fecha, en los sitios que saben contestarlo.

        :param since: Fecha en AAAA-MM-DD.
        """
        raise UnsupportedError(f"{self.PROVIDER_NAME} no lista novedades por fecha")

    def get_volumes(self, manga_id: str) -> Dict[str, List[str]]:
        """Qué capítulos lleva cada tomo. Exige Capability.VOLUMES.

        :param manga_id: Identificador de la obra en el sitio.
        :return: Claves de capítulo por tomo. Puede faltar una buena parte.
        """
        raise UnsupportedError(f"{self.PROVIDER_NAME} no sabe en qué tomo va cada capítulo")

    def get_related_covers(self, related: List[RelatedManga]) -> List[RelatedManga]:
        """Completa con su carátula las obras relacionadas de una ficha, si el sitio la da aparte.

        :param related: Lo que traía MangaInfo.related.
        :return: Las mismas y en el mismo orden.
        """
        return related

    def image_headers(self) -> Dict[str, str]:
        """:return: Cabeceras con las que hay que pedir sus carátulas."""
        return {"Referer": f"{self.BASE_URL}/"}

    def prepare(self) -> bool:
        """Pide lo que el sitio necesita saber para listar, si lo tiene sin hacer o viejo. Por defecto, nada.

        Un listado lo llama solo si le falta del todo; adelantarlo en segundo plano ahorra esa espera.

        :return: True si ha cambiado lo que devuelve export_state().
        """
        return False

    def refresh_suspects(self) -> bool:
        """Pone al día una parte de sus obras sospechosas, si falta o es vieja. Por defecto, nada.

        Son las que el sitio insinúa que son para adultos sin decirlo. Se enseñan: quitarlas depende de lo
        que diga otra fuente. Va por partes para que un fallo a medias no eche a perder lo anterior.

        :return: True si ha cambiado algo y puede quedar más.
        """
        return False

    def suspects(self) -> Dict[str, Suspect]:
        """:return: Las obras sospechosas por su id, en el orden en que conviene preguntar por ellas."""
        return {}

    def settle_suspect(self, manga_id: str, is_adult: Optional[bool]) -> None:
        """Anota lo que se ha averiguado de una sospechosa.

        :param is_adult: None si se ha preguntado y no se ha podido saber.
        """

    def export_state(self) -> Optional[dict]:
        """:return: Lo aprendido con prepare() y de las sospechosas, en tipos de JSON, para guardarlo entre sesiones; None si no hay nada."""
        return None

    def restore_state(self, state: Optional[dict]) -> None:
        """Recupera lo que devolvió export_state() en otra sesión. Lo que no entienda, lo ignora.

        :param state: Estado guardado; admite None.
        """


class Outcome(Enum):
    """Cómo acabó una pregunta a un sitio."""
    OK = "ok"
    EMPTY = "empty"
    FAILED = "failed"
    BLOCKED = "blocked"
    UNSUPPORTED = "unsupported"
    UNKNOWN_PROVIDER = "unknown-provider"


@dataclass
class Answer:
    """Respuesta de un sitio. detail es una frase sin sujeto («no contesta»), para enseñarla junto a su nombre."""
    outcome: Outcome
    value: Any = None
    provider_id: Optional[MangaProviderId] = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        """:return: True si trae datos."""
        return self.outcome is Outcome.OK


class MangaProviderManager(ProviderRegistry):
    """Registro de los proveedores de manga y único punto por el que se les pregunta."""

    #: Tiempo durante el que no se vuelve a tocar un sitio que ha rechazado una petición.
    PAUSE_S: float = 30 * 60

    def __init__(self):
        super().__init__()
        self.__lock = threading.Lock()
        self.__paused_until: Dict[MangaProviderId, float] = {}

    def ask(self, provider_id: MangaProviderId, method: str, *args) -> Answer:
        """Llama a un método de un proveedor y dice cómo ha ido. Nunca lanza ni pregunta a otro.

        Sale a la red en el hilo que llama. Un veto, un límite o un reto dejan ese
        sitio en pausa; un fallo de red, no.

        :param provider_id: Proveedor al que se pregunta.
        :param method: Nombre del método de MangaProvider.
        :return: Respuesta, con su resultado ya sellado con el proveedor.
        """
        provider = self._providers.get(provider_id)
        if provider is None:
            return self.__failure(Outcome.UNKNOWN_PROVIDER, provider_id, method, "no está registrado")
        if self.is_paused(provider_id):
            return Answer(Outcome.BLOCKED, None, provider_id, "está en pausa porque rechazó una petición hace poco")
        try:
            value = getattr(provider, method)(*args)
            self.__stamp(value, provider_id)
        except UnsupportedError as exc:
            return Answer(Outcome.UNSUPPORTED, None, provider_id, str(exc))
        except NotShownError as exc:
            return Answer(Outcome.EMPTY, None, provider_id, str(exc))
        except SiteError as exc:
            if exc.kind == "blocked":
                with self.__lock:
                    self.__paused_until[provider_id] = time.monotonic() + self.PAUSE_S
                return self.__failure(Outcome.BLOCKED, provider_id, method, str(exc))
            if exc.status in (404, 410):
                return Answer(Outcome.EMPTY, None, provider_id, "dice que no existe")
            return self.__failure(Outcome.FAILED, provider_id, method, str(exc))
        except Exception as exc:
            # Un cambio en la web suele salir por aquí: KeyError, AttributeError…
            return self.__failure(Outcome.FAILED, provider_id, method,
                                  f"ha contestado algo que no se entiende ({type(exc).__name__}: {exc})")
        return Answer(Outcome.EMPTY if self.__is_empty(value) else Outcome.OK, value, provider_id)

    def providers_with(self, capability: Capability) -> List[MangaProviderId]:
        """:return: Proveedores que saben hacer algo, con el predeterminado delante."""
        return [provider.PROVIDER_ID for provider in self._ordered_providers() if capability in provider.CAPABILITIES]

    def is_paused(self, provider_id: MangaProviderId) -> bool:
        """:return: True si el sitio rechazó una petición hace menos de PAUSE_S."""
        with self.__lock:
            return time.monotonic() < self.__paused_until.get(provider_id, float("-inf"))

    @staticmethod
    def __failure(outcome: Outcome, provider_id: Optional[MangaProviderId], method: str, detail: str) -> Answer:
        """Deja constancia del fallo en la consola y lo devuelve como respuesta."""
        print(f"[{getattr(provider_id, 'value', provider_id)}] Fallo en '{method}': {detail}")
        return Answer(outcome, None, provider_id, detail)

    @staticmethod
    def __is_empty(value: Any) -> bool:
        """:return: True si el sitio contestó que no hay nada. Una ficha sin capítulos no está vacía."""
        if isinstance(value, SearchPage):
            return not value.items
        if isinstance(value, ChapterPages):
            return not value.urls
        return value is None or value == [] or value == {}

    @classmethod
    def __stamp(cls, value: Any, provider_id: MangaProviderId) -> None:
        """Marca de quién es cada obra y capítulo, y repasa lo que ningún proveedor debería dejar pasar.

        :param value: Resultado del proveedor; se modifica en el sitio.
        """
        if isinstance(value, SearchPage):
            value.items = [item for item in value.items if not cls.__is_adult(item)]
            for item in value.items:
                cls.__stamp(item, provider_id)
        elif isinstance(value, MangaInfo):
            if cls.__is_adult(value):
                raise AdultContentError("es para adultos y no se enseña")
            value.provider_id = provider_id
            if value.chapters:
                cls.__stamp(value.chapters, provider_id)
            for chapter in value.latest_chapters or []:
                chapter.provider_id = provider_id
        elif isinstance(value, list) and value:
            if isinstance(value[0], MangaInfo):
                value[:] = [item for item in value if not cls.__is_adult(item)]
                for item in value:
                    cls.__stamp(item, provider_id)
            elif isinstance(value[0], ChapterInfo):
                number_single_chapter(value)
                for chapter in value:
                    chapter.provider_id = provider_id

    @staticmethod
    def __is_adult(info: MangaInfo) -> bool:
        """:return: True si a la obra le ha quedado algún género de adultos sin traducir o lo dice su título."""
        return not ADULT_GENRES.isdisjoint(info.genres or []) or _ADULT_TITLE.search(info.title) is not None


class MangaProviderManagerSingleton:
    __instance = None

    def __new__(cls):
        if MangaProviderManagerSingleton.__instance is None:
            MangaProviderManagerSingleton.__instance = MangaProviderManager()
        return MangaProviderManagerSingleton.__instance
