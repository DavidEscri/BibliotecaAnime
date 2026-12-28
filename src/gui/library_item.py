__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "library_item.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una obra de la biblioteca tal y como se pinta, sea anime o manga.

Es lo único que reciben de la biblioteca las vistas y los componentes. Viene con
la carátula localizada y las frases del progreso ya compuestas, así que quien
pinta no sabe de episodios ni de capítulos, ni consulta la BD o el disco.

Es inmutable y se compara con ``==``: una lista de estas es la firma con la que
una vista decide si su página conservada sigue valiendo.
"""

from dataclasses import dataclass
from typing import Any, FrozenSet, List, Optional, Sequence, Tuple

from APIs.common.models import MediaType
from APIs.common.provider_base import ProviderRegistry
from dataPersistence.library_status import LibraryStatus
from dataPersistence.userPersistence import UserPersistence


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
    #: Si su carátula lleva la señal «+18».
    is_adult: bool = False


@dataclass(frozen=True)
class ResumeItem:
    """Una obra a medias en «Inicio», con el sitio por el que se sigue."""

    item: LibraryItem
    #: Por dónde: «Episodio 13 de 24», «Capítulo 49 · por el 42 %».
    caption: str
    #: De 0 a 1: de la obra, o del capítulo si se dejó a medias.
    fraction: float
    #: Lo que ha salido y aún no se ha mirado: «1 nuevo». Vacío si no hay nada.
    news: str = ""
    #: Si se empezó sin guardarla: entonces se puede quitar de aquí.
    is_unsaved: bool = False


@dataclass(frozen=True)
class NewsItem:
    """Una obra de la que ha salido algo desde la última vez que se miró su ficha."""

    item: LibraryItem
    #: «Episodio 1180 · vas por el 1164».
    caption: str


@dataclass(frozen=True)
class StartContent:
    """Lo que pone una biblioteca en «Inicio». Todo sale de lo guardado."""

    #: Lo que se puede seguir, lo último que se abrió primero.
    resume: Tuple[ResumeItem, ...]
    news: Tuple[NewsItem, ...]
    #: Lo pendiente de empezar, en el orden que tenga elegido esa pestaña.
    pending: Tuple[LibraryItem, ...]
    #: Cuántas obras hay en curso.
    ongoing: int
    #: False si no hay ni una obra en la biblioteca.
    has_works: bool = True


def news_caption(name: str, many: str, count: int, is_pending: bool, ahead: int, reached: str) -> str:
    """Compone la línea de una novedad.

    :param name: Lo último que ha salido: «Episodio 1180».
    :param many: Lo mismo si han sido varios: «3 episodios, hasta el 1180».
    :param count: Cuántos son nuevos.
    :param ahead: Cuántos quedan por delante de donde se va, nuevos o no.
    :param reached: Número por el que se va, vacío si no se ha empezado.
    """
    if is_pending:
        where = "pendiente"
    elif not reached:
        where = "sin empezar"
    elif ahead <= count:
        where = "con él te pones al día" if count == 1 else "con ellos te pones al día"
    else:
        where = f"vas por el {reached}"
    return f"{name if count == 1 else many} · {where}"


def sort_pending(items: Sequence[LibraryItem], order: str) -> List[LibraryItem]:
    """Ordena lo pendiente. Una obra de la que no se sabe el total no es corta ni larga: va al final.

    :param order: Uno de UserPersistence.PENDING_ORDERS.
    """
    if order == UserPersistence.PENDING_ORDER_TITLE:
        return sorted(items, key=lambda item: ProviderRegistry.normalize_title(item.title))
    known = [item for item in items if item.progress.total]
    unknown = [item for item in items if not item.progress.total]
    known.sort(key=lambda item: item.progress.total, reverse=(order == UserPersistence.PENDING_ORDER_LONGEST))
    return known + unknown


def statuses_of(record: Any) -> FrozenSet[LibraryStatus]:
    """Estados activos de una fila guardada.

    :param record: Fila de cualquiera de las dos bibliotecas: las dos llaman a sus
        columnas de estado como el valor de LibraryStatus.
    :return: Conjunto de estados, vacío si no tiene ninguno.
    """
    return frozenset(status for status in LibraryStatus if getattr(record, status.value))
