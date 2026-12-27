__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "media_source.py"
__version__ = "0.4"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""De dónde sacan las vistas lo que pintan: una biblioteca y un catálogo por medio.

Hay una clase por vista, no una por vista y medio: lo que cambia entre anime y
manga —las filas, qué hace cada clic y todas las frases— lo pone la fuente que
recibe la vista. Las fuentes no crean widgets, y se usan desde el hilo de Tk.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, Hashable, List, Optional, Sequence, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from gui.library_item import LibraryItem, StartContent
from gui.media_mode import DestinationKey
from gui.theme import Accent


# ----------------------------------------------------------------------
# Cómo se presenta un medio
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class EmptyTexts:
    """Lo que dice una vista cuando no tiene nada que enseñar."""

    message: str
    hint: str
    #: Texto del botón, o None para no ponerlo.
    action: Optional[str]
    #: Vista a la que lleva el botón; None si lo que hace es cosa de la propia vista.
    target: Optional[DestinationKey] = None


@dataclass(frozen=True)
class MediaTexts:
    """Las frases fijas de un medio. Las que llevan números las compone su fuente."""

    titles: Dict[DestinationKey, str]
    statuses: Dict[LibraryStatus, str]
    empty: Dict[DestinationKey, EmptyTexts]
    #: Etiqueta de la banda de la portada y del panel de «Viendo».
    resume_band: str
    side_panel: str
    #: Acción de una fila de «Pendientes».
    start: str
    #: Una pestaña cuyo buscador no encuentra nada.
    no_match: str
    #: «Inicio»: una obra, varias, sus unidades en mayúscula, y su hueco cuando no ha salido nada.
    one_work: str
    many_works: str
    units: str
    no_news_title: str
    no_news_text: str
    #: «Buscar»: dentro del campo, antes de la primera búsqueda y mientras se busca.
    search_placeholder: str
    search_intro: str
    searching: str


class MediaFace(ABC):
    """Lo que las vistas enseñan de un medio sin mirar sus datos."""

    media: MediaType
    texts: MediaTexts
    accent: Accent

    @abstractmethod
    def icon(self, destination: DestinationKey, size: Tuple[int, int]) -> ctk.CTkImage:
        """:return: Icono nuevo de una vista, al tamaño pedido."""


# ----------------------------------------------------------------------
# La biblioteca
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class LibraryNotice:
    """Algo que le ha pasado a una obra sin que el usuario lo pidiera, y lo que puede hacer."""
    item: LibraryItem
    title: str
    text: str
    #: Lo que se propone, y dejarlo como estaba.
    accept_text: str
    dismiss_text: str


class LibrarySource(MediaFace):
    """Lo guardado de un medio: qué hay en cada pestaña y qué se puede hacer con ello."""

    @abstractmethod
    def items(self, status: LibraryStatus) -> List[LibraryItem]:
        """:return: Las obras con ese estado, recién leídas."""

    @abstractmethod
    def recent_keys(self) -> List[str]:
        """:return: Últimas obras abiertas, la más reciente primero. Puede haber alguna que ya no esté guardada."""

    @abstractmethod
    def recently_opened(self) -> List[LibraryItem]:
        """:return: Las de ``recent_keys()`` que siguen guardadas."""

    @abstractmethod
    def subtitle(self, destination: DestinationKey, items: Sequence[LibraryItem]) -> str:
        """:return: La línea de debajo del título de una pestaña, para esas obras."""

    @abstractmethod
    def start_content(self) -> StartContent:
        """:return: Lo que pone esta biblioteca en «Inicio», recién leído y sin red."""

    @abstractmethod
    def open(self, key: str, at_next: bool = False, on_failed: Optional[Callable[[], None]] = None) -> None:
        """Abre la ficha de una obra guardada.

        :param key: Identificador de la obra.
        :param at_next: Si se abre por lo siguiente que toca, en vez de por arriba.
        :param on_failed: Se llama si no se ha podido, después de decirlo.
        """

    @abstractmethod
    def start(self, key: str) -> None:
        """«Empezar»: pasa la obra de pendientes a en curso y la abre por donde toca."""

    @abstractmethod
    def set_rating(self, key: str, rating: Optional[int]) -> bool:
        """:return: Si se ha podido guardar la calificación. None la quita."""

    @abstractmethod
    def get_order(self, destination: DestinationKey) -> str:
        """:return: Criterio de orden guardado de «Favoritos» o «Pendientes»."""

    @abstractmethod
    def set_order(self, destination: DestinationKey, order: str) -> None:
        """Guarda el criterio de orden de «Favoritos» o «Pendientes»."""

    def notices(self) -> List[LibraryNotice]:
        """:return: Lo que hay que contar encima de la lista de lo que se está viendo o leyendo. Por defecto, nada."""
        return []

    def answer_notice(self, key: str, accept: bool) -> None:
        """Lo que se contesta a uno de esos avisos.

        :param key: Obra de la que habla.
        :param accept: True si se acepta lo que propone.
        """

    def hide_from_resume(self, key: str) -> None:
        """Quita de «Inicio» una obra que se empezó sin guardarla, sin perder por dónde iba. Por defecto, nada:
        solo pasa en los medios que recuerdan lo que no se ha guardado.
        """

    @abstractmethod
    def check_news(self, retry: bool = False) -> None:
        """Pide en segundo plano que se compruebe si ha salido algo nuevo de todo lo que se sigue y lo pendiente.

        Lo que se miró hace poco no se vuelve a pedir.

        :param retry: Pregunta también a los sitios que se habían dado por caídos.
        """

    @abstractmethod
    def refresh(self, items: Sequence[LibraryItem], urgent: bool = False) -> None:
        """Pide en segundo plano que se compruebe si ha salido algo nuevo de esas obras.

        :param urgent: Las pone delante de la cola, en el orden dado.
        """

    @abstractmethod
    def subscribe(self, listener: Callable[[LibraryItem], None]) -> None:
        """Registra a quien hay que avisar, en el hilo de Tk, con cada obra que cambie al refrescarse."""

    @abstractmethod
    def search_online(self, text: str, items: Sequence[LibraryItem],
                      on_found: Callable[[List[str]], None]) -> None:
        """Busca en la red cuáles de esas obras responden a un texto. No bloquea.

        :param items: Obras de la pestaña entre las que buscar.
        :param on_found: Recibe en el hilo de Tk los ``key`` encontrados.
        """


# ----------------------------------------------------------------------
# El catálogo
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class CatalogItem:
    """Una obra tal como la enseña la portada o el buscador."""

    key: str
    title: str
    poster_path: Optional[str] = None
    #: Estado en la biblioteca, o None si no está guardada.
    status: Optional[LibraryStatus] = None
    #: Línea de apoyo bajo el título, o None para no ponerla.
    footer: Optional[str] = None
    #: Lo que la fuente necesita para abrirla. Las vistas no lo miran.
    payload: Any = None
    #: Título de otro resultado que puede ser la misma obra, si hay que preguntarlo.
    doubt: Optional[str] = None
    #: Si su carátula lleva la señal «+18».
    is_adult: bool = False


@dataclass(frozen=True)
class HomeState:
    """Lo que enseña la portada. Sin obras, o se están pidiendo o ningún proveedor ha respondido."""

    items: List[CatalogItem]
    subtitle: str
    is_loading: bool = False


@dataclass(frozen=True)
class SearchRequest:
    """Una búsqueda. El texto y los géneros no se combinan: manda el texto."""

    text: str
    genres: Tuple[Enum, ...]
    order: str
    page: int = 1


@dataclass(frozen=True)
class SearchPage:
    """Una página de resultados y la búsqueda que la pidió."""

    request: SearchRequest
    items: List[CatalogItem]
    #: La última página que hay. Con ``open_ended``, la última a la que ya se puede ir.
    last_page: int
    #: Si no se sabe cuántas páginas hay en total.
    open_ended: bool = False
    #: Nombres de los proveedores que todavía no han contestado.
    waiting: Tuple[str, ...] = ()
    #: Lo que haya que decir de los que no han podido con la búsqueda.
    notes: Tuple[str, ...] = ()
    #: Cuántos proveedores han contestado de verdad: que lo tienen, o que no.
    answered: int = 0
    #: Resultados que se han quitado porque no se enseñan.
    hidden: int = 0


class CatalogSource(MediaFace):
    """Lo que dan los proveedores de un medio: la portada y el buscador."""

    #: Última búsqueda hecha, para encontrarla igual al volver a la pestaña.
    last_search: Optional[SearchPage]
    #: Si hay que repetirla al volver, porque ha cambiado qué se enseña.
    is_outdated: bool = False

    @abstractmethod
    def home(self) -> HomeState:
        """:return: Lo que hay ahora mismo en la portada, sin pedir nada."""

    @abstractmethod
    def reload_home(self) -> None:
        """Vuelve a pedir la portada, y la repinta cuando llegue."""

    @abstractmethod
    def genres(self) -> List[Enum]:
        """:return: Géneros por los que se puede filtrar, en el orden en que se ofrecen."""

    @abstractmethod
    def orders(self) -> Dict[str, str]:
        """:return: Texto de cada criterio de orden. El primero es el de por defecto."""

    @abstractmethod
    def search(self, request: SearchRequest, on_page: Callable[[SearchPage], None]) -> None:
        """Busca en segundo plano.

        :param on_page: Recibe la página en el hilo de Tk. Puede llegar varias veces: cada
            una repite lo anterior, en el mismo orden, y le suma lo de otro proveedor. Quien
            la pinta es quien descarta las que lleguen tarde.
        """

    def load_covers(self, items: Sequence[CatalogItem], on_cover: Callable[[str, Image.Image], None]) -> None:
        """Baja en segundo plano las carátulas que falten. Por defecto, nada: las obras ya llegan con la suya.

        :param on_cover: Recibe en el hilo de Tk el ``key`` de la obra y su carátula.
        """

    @abstractmethod
    def with_library(self, items: Sequence[CatalogItem]) -> List[CatalogItem]:
        """Completa unos resultados con lo que hay ahora en la biblioteca y en el disco.

        :return: Los mismos resultados, con su estado y su carátula.
        """

    def answer_doubt(self, key: str, is_same: bool) -> Optional[SearchPage]:
        """Lo que contesta el usuario a si un resultado dudoso es la misma obra que otro.

        :return: La página de resultados ya corregida, o None si no hay nada que corregir.
        """
        return None

    @abstractmethod
    def library_signature(self) -> Hashable:
        """:return: Lo que decide ``with_library()``, para saber si unos resultados pintados siguen valiendo."""

    @abstractmethod
    def results_text(self, page: SearchPage, items: Sequence[CatalogItem]) -> str:
        """:return: La línea que resume una página de resultados; vacía si no hay ninguno."""

    @abstractmethod
    def no_results(self, page: SearchPage) -> EmptyTexts:
        """:return: Qué decir cuando una búsqueda acaba sin nada: que no lo hay o que no se ha podido preguntar."""

    @abstractmethod
    def open(self, item: CatalogItem) -> None:
        """Abre la ficha de una obra de la portada o de los resultados."""
