"""
Contrato de los proveedores de manga y gestor que les pregunta.

A diferencia del de anime, este gestor no prueba un sitio detrás de otro: una obra
se busca en todos y se junta. Por eso pregunta a uno concreto y distingue «no hay»
de «ha fallado». Quién combina las respuestas es cosa de quien lo usa.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.common"
__module__ = "manga_provider_mgr.py"
__version__ = "0.4"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, FrozenSet, List, Optional, Tuple

from APIs.common.manga_models import (BarredWork, Capability, ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo,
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

#: Lo que no se enseña nunca, se pida lo que se pida: los dos géneros, y los dos temas en una obra para adultos.
NEVER_GENRES = frozenset({"lolicon", "shotacon"})
NEVER_THEMES = frozenset({"loli", "shota"})

#: La misma marca, cuando el sitio la pone en el título.
_ADULT_TITLE = re.compile(r"(?i)\+\s?18\b|\br-?18\b")


class MangaProvider(ProviderBase, ABC):
    """Contrato que debe cumplir cualquier proveedor de manga.

    Un método lanza si algo falla y devuelve vacío solo si el sitio contestó que
    no hay: nunca al revés. Quita siempre los capítulos que no están en español, y
    traduce los géneros a MangaGenre. También quita lo que es para adultos, salvo que
    includes_adults diga lo contrario: entonces lo da marcado con is_adult.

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

    #: True si sabe dar lo que es para adultos sin lo que no se enseña nunca. Quien no lo distinga, no da nada de ello.
    SEPARATES_ADULTS: bool = False

    #: Si se ha pedido que dé también lo que es para adultos. Lo pone el gestor, y solo a quien sabe.
    includes_adults: bool = False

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
        """Pide lo imprescindible para listar, si falta. Por defecto, nada.

        Un listado lo llama solo; adelantarlo en segundo plano ahorra esa espera. Lo que pueda llegar
        después es cosa de keep_up().

        :return: True si ha cambiado lo que devuelve export_state().
        """
        return False

    def keep_up(self) -> bool:
        """Pone al día una parte de lo que el sitio necesita saber, si es vieja o quedó para después. Por defecto, nada.

        Va por partes para que lo aprendido con cada una se vea enseguida, y un fallo no eche a perder lo demás.

        :return: True si ha cambiado lo que devuelve export_state() y puede quedar más.
        """
        return False

    def is_ready(self) -> bool:
        """:return: False si va a tener que hacer prepare() antes de su primer listado, que entonces tarda."""
        return True

    def is_known_adult(self, manga_id: str) -> bool:
        """:return: True si ya se sabe que esa obra del sitio es para adultos. No sale a la red."""
        return False

    def never_shows(self, manga_id: str) -> bool:
        """:return: True si ya se sabe que esa obra del sitio no se puede enseñar en ningún caso. No sale a la red."""
        return False

    def refresh_barred(self) -> bool:
        """Pone al día sus obras que no se enseñan nunca, si falta la lista o es vieja. Por defecto, nada.

        :return: True si ha cambiado.
        """
        return False

    def barred(self) -> Dict[str, BarredWork]:
        """Las obras que el sitio pone entre lo que no se enseña nunca. No sale a la red.

        Sirven para reconocerlas en los demás sitios, que casi nunca lo dicen.

        :return: Las obras por su id.
        """
        return {}

    def settle_barred(self, manga_id: str, is_adult: Optional[bool]) -> None:
        """Anota lo que se ha averiguado de una de barred() que no era segura.

        :param is_adult: None si se ha preguntado y no se ha podido saber.
        """

    def refresh_marked(self) -> bool:
        """Pone al día la lista de las obras que el sitio marca como para adultos, si falta o es vieja. Por defecto, nada.

        :return: True si ha cambiado.
        """
        return False

    def marked_adults(self) -> List[Tuple[Tuple[str, ...], bool]]:
        """Los títulos de cada obra que el sitio marca como para adultos y si pasa en un centro de estudios. No sale a la red.

        Sirven para reconocerlas en los demás sitios; las suyas ya no las da.
        """
        return []

    def refresh_rated(self) -> bool:
        """Pone al día la clasificación de los manhwa «boys' love», si falta o es vieja. Por defecto, nada.

        :return: True si ha cambiado.
        """
        return False

    def rated_boys_love(self) -> List[Tuple[Tuple[str, ...], bool, bool]]:
        """Los manhwa «boys' love» que tiene clasificados: sus títulos, si es para adultos y si pasa en un centro de estudios.

        No sale a la red. Van aparte porque aquí el sitio es de fiar en los dos sentidos, y en lo demás no.
        """
        return []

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

    def settle_cast(self, manga_id: str, is_among_adults: bool) -> None:
        """Anota si se sabe que los personajes de una sospechosa son adultos."""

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
        self.__includes_adults = False

    @property
    def includes_adults(self) -> bool:
        """:return: Si se da también lo que es para adultos, de los sitios que saben separarlo."""
        return self.__includes_adults

    def set_includes_adults(self, included: bool) -> None:
        """Dice si dar también lo que es para adultos. Vale para los proveedores ya registrados."""
        self.__includes_adults = included
        for provider in self._providers.values():
            provider.includes_adults = included and provider.SEPARATES_ADULTS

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

    def __stamp(self, value: Any, provider_id: MangaProviderId) -> None:
        """Marca de quién es cada obra y capítulo, y repasa lo que ningún proveedor debería dejar pasar.

        :param value: Resultado del proveedor; se modifica en el sitio.
        """
        if isinstance(value, SearchPage):
            value.items = [item for item in value.items if self.__may_pass(item, provider_id)]
            for item in value.items:
                self.__stamp(item, provider_id)
        elif isinstance(value, MangaInfo):
            if not self.__may_pass(value, provider_id):
                raise AdultContentError("es para adultos y no se enseña")
            value.provider_id = provider_id
            if value.chapters:
                self.__stamp(value.chapters, provider_id)
            for chapter in value.latest_chapters or []:
                chapter.provider_id = provider_id
        elif isinstance(value, list) and value:
            if isinstance(value[0], MangaInfo):
                value[:] = [item for item in value if self.__may_pass(item, provider_id)]
                for item in value:
                    self.__stamp(item, provider_id)
            elif isinstance(value[0], ChapterInfo):
                number_single_chapter(value)
                for chapter in value:
                    chapter.provider_id = provider_id

    def __may_pass(self, info: MangaInfo, provider_id: MangaProviderId) -> bool:
        """Marca una obra si es para adultos: lo dice el proveedor, un género que ha quedado sin traducir o su título.

        :return: False si no hay que darla. Se mira al llegar: puede haber cambiado desde que se pidió.
        """
        genres = set(info.genres or [])
        info.is_adult = info.is_adult or not ADULT_GENRES.isdisjoint(genres) or _ADULT_TITLE.search(info.title) is not None
        return not info.is_adult or (
            self.__includes_adults and self._providers[provider_id].SEPARATES_ADULTS and (NEVER_GENRES | NEVER_THEMES).isdisjoint(genres))


class MangaProviderManagerSingleton:
    __instance = None

    def __new__(cls):
        if MangaProviderManagerSingleton.__instance is None:
            MangaProviderManagerSingleton.__instance = MangaProviderManager()
        return MangaProviderManagerSingleton.__instance
