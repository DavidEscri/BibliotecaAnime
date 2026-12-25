__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "media_mode.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El anime y el manga vistos desde el hub: el interruptor, sus nombres y lo que la barra necesita de cada uno.

Aquí no se importa nada del manga: este módulo se carga siempre, y quien no entre en
ese modo no paga nada por él.
"""

import os
import sqlite3

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Dict, List

from APIs.common.models import MediaType, ProviderInfo
from APIs.common.provider_base import ProviderRegistry
from gui.theme import ANIME_ACCENT, MANGA_ACCENT, Accent
from utils.buttons.utilsButtons import SidebarButton
from utils.utils import get_resource_path


#: Si la aplicación ofrece el modo manga. Con BIBLIOTECA_MANGA=0 se apaga y ni el selector existe: sirve para
#: comprobar que el anime no nota nada.
MANGA_ENABLED: bool = os.environ.get("BIBLIOTECA_MANGA") != "0"

#: Cómo se llama cada medio en el selector.
MEDIA_NAMES: Dict[MediaType, str] = {MediaType.ANIME: "Anime", MediaType.MANGA: "Manga"}

#: El acento de cada medio, para lo que enseña los dos a la vez.
MEDIA_ACCENTS: Dict[MediaType, Accent] = {MediaType.ANIME: ANIME_ACCENT, MediaType.MANGA: MANGA_ACCENT}

#: La vista común a los dos medios.
START_TITLE: str = "Inicio"


def _is_in_manga_library(sql: str, params: tuple = ()) -> bool:
    """Mira si una consulta encuentra algo en la biblioteca de manga, sin cargar nada de ese modo. Vale desde un hilo.

    :return: False también si la biblioteca no existe todavía: no se crea.
    """
    path = Path(get_resource_path("resources/DB/DB_Mangas.db"))
    if not path.is_file():
        return False
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1)
        try:
            return connection.execute(sql, params).fetchone() is not None
        finally:
            connection.close()
    except sqlite3.Error as exc:
        print(f"No se ha podido mirar en la biblioteca de manga: {exc}")
        return False


def has_mangas() -> bool:
    """:return: True si el usuario tiene algún manga guardado o empezado."""
    return _is_in_manga_library("SELECT 1 FROM MANGAS LIMIT 1")


def is_manga_known(anime_provider_id: str, anime_id: str) -> bool:
    """:param anime_provider_id: Valor de AnimeProviderId.
    :return: True si ya se buscó el manga de ese anime.
    """
    return _is_in_manga_library("SELECT 1 FROM MEDIA_LINKS WHERE anime_provider_id = ? AND anime_id = ? LIMIT 1",
                                (anime_provider_id, anime_id))


class DestinationKey(Enum):
    """Una vista de la barra lateral.

    Se navega por clave y no por etiqueta: «Favoritos» existe en los dos medios, y
    «Viendo» se llama de otra forma en el manga.
    """
    #: Es la misma en los dos medios.
    START = "start"
    HOME = "home"
    FAVOURITES = "favourites"
    WATCHING = "watching"
    PENDING = "pending"
    FINISHED = "finished"
    SEARCH = "search"


#: Vistas del modo manga. Están aquí porque la barra las enseña mientras se carga lo demás.
MANGA_TITLES: Dict[DestinationKey, str] = {
    DestinationKey.START:      START_TITLE,
    DestinationKey.HOME:       "Nuevos capítulos",
    DestinationKey.FAVOURITES: "Favoritos",
    DestinationKey.WATCHING:   "Leyendo",
    DestinationKey.PENDING:    "Pendientes",
    DestinationKey.FINISHED:   "Finalizados",
    DestinationKey.SEARCH:     "Buscar",
}


@dataclass(frozen=True)
class MediaContext:
    """Un medio visto desde la barra lateral: adónde lleva, qué cuenta y qué proveedores ofrece."""

    media: MediaType
    #: Las vistas, en el orden en que se ven.
    destinations: Dict[DestinationKey, SidebarButton]
    #: Contador de cada vista. La que no esté aquí se pinta sin número.
    counters: Dict[DestinationKey, Callable[[], int]]
    provider_mgr: ProviderRegistry
    #: Los proveedores que ofrece el desplegable, que pueden no ser todos los del gestor.
    list_providers: Callable[[], List[ProviderInfo]]
    #: Rótulo del desplegable, en mayúsculas.
    provider_label: str
    #: Se llama con el nombre del proveedor elegido en el desplegable.
    on_provider_change: Callable[[str], None]
    on_toggle_pin: Callable[[], None]
    #: Si el proveedor en uso es el que el usuario ha fijado.
    is_pinned: Callable[[], bool]
    accent: Accent
