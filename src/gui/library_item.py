__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "library_item.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una obra de la biblioteca tal y como se pinta, sea anime o manga.

Es lo único que reciben de la biblioteca las vistas y los componentes. Viene con
la carátula localizada y las frases del progreso ya compuestas, así que quien
pinta no sabe de episodios ni de capítulos, ni consulta la BD o el disco.

Es inmutable y se compara con ``==``: una lista de estas es la firma con la que
una vista decide si su página conservada sigue valiendo.
"""

from dataclasses import dataclass
from typing import Any, FrozenSet, Optional, Tuple

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus


@dataclass(frozen=True)
class Progress:
    """Por dónde va el usuario en una obra, en números y en las frases que se leen."""

    #: Unidades vistas o leídas de las que tiene la obra.
    done: int
    #: Unidades que tiene la obra; 0 si no se sabe.
    total: int
    #: Unidades marcadas, estén o no en la lista de la obra.
    marked: int
    #: De 0 a 1.
    fraction: float
    #: Pie de una fila de la cascada: «12 de 24 episodios».
    caption: str
    #: Pie de una tarjeta de «Retomar»: «Siguiente: episodio 13 de 24».
    next_caption: str
    #: Pie del panel lateral, y su versión corta para cuando no cabe.
    left_caption: str
    left_short: str
    #: Texto de la píldora de la fila, o None si ya no queda nada por delante.
    row_action: Optional[str]
    #: Texto del botón del panel lateral.
    resume_action: str
    #: Duración de la obra («24 episodios»), vacía si no se sabe.
    length: str
    #: Lo que ha salido y aún no se ha mirado («1 nuevo»), vacío si no hay nada.
    news: str = ""


@dataclass(frozen=True)
class ReadingPlace:
    """El sitio exacto en el que se dejó una obra, para la tarjeta grande de la portada de manga."""

    #: Cuándo: «Lo dejaste anoche».
    when: str
    #: Por cuál: «Capítulo 49 de 89».
    unit: str
    #: Por dónde de él: «Por el 42 % del capítulo». Si no se ha empezado, lo leído de la obra.
    position: str
    #: Tomo, vacío si no se sabe.
    volume: str
    #: Marcas de la regla y cuántas van llenas.
    steps: int
    done_steps: int


@dataclass(frozen=True)
class LibraryItem:
    """Una obra guardada, lista para pintar."""

    media: MediaType
    #: Identificador de la fila dentro de su biblioteca.
    key: str
    title: str
    #: Otros títulos por los que también la encuentra el buscador de la pestaña.
    alt_titles: Tuple[str, ...]
    #: Géneros tal y como están guardados.
    genres: Tuple[str, ...]
    #: Carátula en disco, o None si no la hay.
    poster_path: Optional[str]
    #: Nombre del proveedor de la fila, vacío si no se sabe.
    provider_name: str
    statuses: FrozenSet[LibraryStatus]
    #: Calificación de 0 a 10, o None si está sin calificar.
    rating: Optional[int]
    progress: Progress
    #: Por dónde retomarla. None si no se ha empezado, no queda nada o el medio no lo dice.
    place: Optional[ReadingPlace] = None


def statuses_of(record: Any) -> FrozenSet[LibraryStatus]:
    """Estados activos de una fila guardada.

    :param record: Fila de cualquiera de las dos bibliotecas: las dos llaman a sus
        columnas de estado como el valor de LibraryStatus.
    :return: Conjunto de estados, vacío si no tiene ninguno.
    """
    return frozenset(status for status in LibraryStatus if getattr(record, status.value))
