__author__ = "Jose David Escribano Orts"
__subsystem__ = "DataPersistence"
__module__ = "library_status.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from enum import Enum


class LibraryStatus(Enum):
    """Sección de la biblioteca en la que está una obra, sea anime o manga.

    El valor es el nombre de su columna. FAVOURITE es independiente; las otras
    tres se excluyen entre sí.
    """
    FAVOURITE = "is_favourite"
    WATCHING  = "is_watching"
    FINISHED  = "is_finished"
    PENDING   = "is_pending"
