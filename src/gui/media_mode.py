__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "media_mode.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Los destinos de la barra lateral, comunes a los dos medios."""

from enum import Enum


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
