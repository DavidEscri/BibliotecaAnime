__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "reading.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Lo que hay que decidir mientras se lee: cuándo se guarda el sitio, cuándo cuenta como leído y qué viene después.

Sin Tk. Las dos equivocaciones que más duelen son perder el sitio y dar por leído lo que solo se
ha saltado: por eso nada se guarda hasta que el lector se mueve, y llegar al final no basta.
"""

import time

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from APIs.common.manga_models import MangaProviderId, PublicationStatus
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import ChapterProgress
from gui.components.manga_reader import ReadingPosition, ReadingSummary
from gui.manga.work import Work

#: El sitio se guarda tras este rato sin moverse y, si no se para, cada tanto.
SAVE_AFTER_S = 2.0
SAVE_EVERY_S = 10.0
#: Parte de lo que se ha abierto que tiene que haberse visto para darlo por leído.
READ_SHARE = 0.8
#: Si se abre por la última página, parte de ella que hay que bajar para que cuente.
LAST_PAGE_SHARE = 0.2


def place_in(progress: Optional[ChapterProgress], total: int) -> Optional[ReadingPosition]:
    """Traduce un sitio guardado a un capítulo recién pedido.

    :param total: Páginas que da ahora el sitio. Si no son las de entonces, se va a la misma altura del capítulo.
    :return: Sitio por el que abrir, o None para el principio.
    """
    if progress is None or not total:
        return None
    if progress.total_pages == total:
        return ReadingPosition(progress.page, progress.fraction, total)
    page, fraction = divmod(progress.ratio * total, 1)
    return ReadingPosition(int(page), fraction, total) if page < total else ReadingPosition(total - 1, 1.0, total)


class ReadingLog:
    """La lectura de un capítulo en un sitio, desde que se ve hasta que se deja."""

    def __init__(self, work: Work, key: str, provider_id: MangaProviderId, opened: ReadingPosition):
        """
        :param opened: Sitio por el que ha abierto el lector.
        """
        self.__work = work
        self.__key = key
        self.__provider_id = provider_id
        self.__opened = opened
        self.__last = self.__saved = opened
        self.__moved_at = self.__saved_at = time.monotonic()

    def __progress(self, position: ReadingPosition, strips: bool) -> ChapterProgress:
        return ChapterProgress(self.__key, position.page, position.fraction, position.total, strips, self.__provider_id)

    def tick(self, position: ReadingPosition, strips: bool, moved: bool) -> None:
        """Hay que llamarla varias veces por segundo: guarda el sitio cuando toca.

        :param moved: Si el usuario se ha movido desde que se abrió. El sitio cambia un poco solo al llegar páginas.
        """
        if not moved:
            return
        now = time.monotonic()
        if position != self.__last:
            self.__last, self.__moved_at = position, now
        if position != self.__saved and (now - self.__moved_at >= SAVE_AFTER_S or now - self.__saved_at >= SAVE_EVERY_S):
            self.save(position, strips, moved)

    def save(self, position: ReadingPosition, strips: bool, moved: bool) -> None:
        """Guarda el sitio si ha cambiado. Abrir un capítulo y cerrarlo sin moverse no cambia por dónde ibas."""
        if moved and position != self.__saved:
            # Aunque falle: insistir en cada vuelta no lo arreglaría, y el siguiente intento está a unos segundos.
            self.__saved, self.__saved_at = position, time.monotonic()
            self.__work.save_place(self.__progress(position, strips))

    def is_read(self, summary: ReadingSummary, position: ReadingPosition, shown: Sequence[int]) -> bool:
        """Si haber llegado al final es haberlo leído, y no haber saltado hasta él.

        :param shown: Páginas que se ven ahora: la última puede no llevar el rato que hace falta para contar.
        """
        seen, total = summary.seen | set(shown), summary.total
        # Quien abre a medias ya leyó lo de antes; si ha vuelto atrás, se cuenta desde donde volvió.
        first = min(self.__opened.page, *seen)
        if total > 1 and first == total - 1 and position.fraction - self.__opened.fraction < LAST_PAGE_SHARE:
            # Se abrió ya por el final: si se hubiera llegado leyendo, constaría como leído.
            return False
        return sum(1 for page in range(first, total) if page in seen) >= READ_SHARE * (total - first)

    def finish(self, position: ReadingPosition, strips: bool) -> bool:
        """Marca el capítulo como leído.

        :return: False si no se ha podido guardar.
        """
        return self.__work.finish(self.__progress(position, strips))


class EndKind(Enum):
    """Qué hay detrás de un capítulo que se ha acabado."""
    NEXT = "next"
    #: El siguiente es una parte de éste, que puede ser el mismo en otra versión.
    PART = "part"
    #: No hay más, y la obra sigue o no se sabe si ha acabado.
    UP_TO_DATE = "up-to-date"
    #: No hay más: la obra ha acabado y está leída.
    FINISHED = "finished"


@dataclass(frozen=True)
class ChapterEnd:
    """El final de un capítulo: lo que tiene que contar la tarjeta que sale detrás de su última página."""
    kind: EndKind
    #: Capítulo por el que se sigue, o None.
    following: Optional[str]
    #: Primer capítulo que no es una parte de éste, si se puede saltar a él.
    skip_to: Optional[str]
    #: Primer y último número que faltan antes del siguiente número.
    missing: Optional[Tuple[int, int]]
    #: Números anteriores que se han quedado sin leer.
    unread_before: Tuple[int, ...]


def chapter_end(work: Work, key: str) -> ChapterEnd:
    """:return: Lo que hay detrás de un capítulo, con lo que se sabe ahora de la obra."""
    following, skip_to = work.following(key), work.following_number(key)
    is_last_number = skip_to is None
    if is_last_number and work.is_read_whole() and (work.publication.status is PublicationStatus.FINISHED
                                                    or LibraryStatus.FINISHED in work.statuses):
        kind = EndKind.FINISHED
    elif following is None:
        kind = EndKind.UP_TO_DATE
    else:
        kind = EndKind.PART if work.is_part(following) else EndKind.NEXT
    unread: List[int] = work.unread_before(key)
    return ChapterEnd(kind, following, skip_to if skip_to != following else None,
                      work.missing_before(key, skip_to) if skip_to is not None else None, tuple(unread))
