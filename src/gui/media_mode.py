__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "media_mode.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Lo que la barra lateral necesita de un medio, y las claves de sus vistas."""

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Dict

from APIs.common.models import MediaType
from APIs.common.provider_base import ProviderRegistry
from gui.theme import Accent
from utils.buttons.utilsButtons import SidebarButton


class DestinationKey(Enum):
    """Una vista de la barra lateral.

    Se navega por clave y no por etiqueta: «Favoritos» existe en los dos medios, y
    «Viendo» se llama de otra forma en el manga.
    """
    HOME = "home"
    FAVOURITES = "favourites"
    WATCHING = "watching"
    PENDING = "pending"
    FINISHED = "finished"
    SEARCH = "search"


@dataclass(frozen=True)
class MediaContext:
    """Un medio visto desde la barra lateral: adónde lleva, qué cuenta y qué proveedores ofrece."""

    media: MediaType
    #: Las vistas, en el orden en que se ven.
    destinations: Dict[DestinationKey, SidebarButton]
    #: Contador de cada vista. La que no esté aquí se pinta sin número.
    counters: Dict[DestinationKey, Callable[[], int]]
    provider_mgr: ProviderRegistry
    #: Se llama con el nombre del proveedor elegido en el desplegable.
    on_provider_change: Callable[[str], None]
    on_toggle_pin: Callable[[], None]
    #: Si el proveedor en uso es el que el usuario ha fijado.
    is_pinned: Callable[[], bool]
    accent: Accent
