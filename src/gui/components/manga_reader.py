"""
Lector de páginas: enseña un capítulo en tira, por páginas o a doble página sobre un
solo lienzo.

Es solo el motor. Qué capítulo se lee, dónde se guarda el sitio y qué hacer cuando
algo falla lo decide quien lo compone, a través de los avisos. Dentro del lienzo todo
son píxeles de pantalla, y el sitio se recuerda como página y fracción, nunca en
píxeles: así sobrevive a cambiar de tamaño, de modo o de escala.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "manga_reader.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import math
import time
import tkinter
from dataclasses import dataclass
from enum import Enum
from typing import AbstractSet, Callable, Dict, List, Optional, Set, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from APIs.common.manga_models import ChapterPages
from gui.components.page_pipeline import TILE_H, PageFailure, PagePipeline, TileKey, new_cache_dir
from gui.theme import ColorToken, Metrics, Theme

#: Mosaicos seguidos que se piden juntos: una tira no se decodifica entera por cada uno.
TILE_BLOCK = 3
#: Pantallas que se mantienen preparadas por detrás y por delante del sentido en que se avanza.
SCREENS_BEHIND = 0.75
SCREENS_AHEAD = 2.0
#: Páginas que se bajan más allá de las que se están preparando.
PAGES_AHEAD = 3

#: Espera del bucle con mosaicos por pintar, con trabajo en marcha y sin nada que hacer.
BUSY_MS, WAITING_MS, IDLE_MS = 1, 8, 50
#: Duración de cada fotograma y constante de tiempo de la rueda suave.
GLIDE_MS = 8
GLIDE_TAU_S = 0.045
#: Lo que mueven, en píxeles a escala 1, una muesca de la rueda y las flechas de arriba y abajo.
WHEEL_PX = 120
ARROW_PX = 90
#: Parte de la pantalla que avanzan las flechas de los lados en tira.
SCREEN_STEP = 0.85
#: Tiempo mínimo entre dos páginas pasadas con la rueda.
WHEEL_PAGE_S = 0.18

ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.6, 2.4, 0.2

#: Tiempo que tiene que estar a la vista una página para darla por vista.
SEEN_AFTER_S = 0.5
#: Tiempo sin enseñar nada tras el que se da el capítulo por fallido.
OPEN_TIMEOUT_S = 30
#: Proporción alto/ancho a partir de la cual una imagen es una tira de páginas pegadas.
STRIP_RATIO = 2.0
#: Páginas cuya forma hace falta conocer para decir si un capítulo viene en tiras.
STRIP_SAMPLE = 3
#: Proporción que se supone a una página hasta que se conoce alguna.
DEFAULT_RATIO = 1.45
#: Movimiento a partir del cual pulsar deja de ser un clic y es arrastrar.
DRAG_PX = 5
#: Tiempo sin mover el ratón tras el que se esconde el puntero, si se ha pedido.
CURSOR_HIDE_MS = 2500
#: Hueco que queda por debajo de lo que va detrás de la última página, a escala 1.
END_PAD_PX = 40
#: Parte de la pantalla que puede ocupar, para que al llegar se siga viendo el final del capítulo.
END_SHARE = 0.7
_SUPERSAMPLE = 4

_COUNT_WORDS = {2: "dos", 3: "tres"}

Rect = Tuple[int, int, int, int]


def are_strips(sizes: List[Tuple[int, int]]) -> bool:
    """:param sizes: Ancho y alto de unas cuantas páginas de un capítulo.
    :return: Si vienen en tiras de páginas pegadas, en vez de sueltas.
    """
    ratios = sorted(height / width for width, height in sizes)
    return ratios[len(ratios) // 2] > STRIP_RATIO


class ReaderMode(Enum):
    """Forma de enseñar el capítulo. El valor es lo que se puede guardar como preferencia."""
    STRIP = "strip"
    PAGED = "paged"
    DOUBLE = "double"


class ReaderFit(Enum):
    """Tamaño de partida de una página en los modos por páginas."""
    HEIGHT = "height"
    WIDTH = "width"
    ORIGINAL = "original"


@dataclass(frozen=True)
class ReadingPosition:
    """Sitio exacto del capítulo: la página que se está leyendo, desde 0, y qué parte de ella se ha leído."""
    page: int = 0
    fraction: float = 0.0
    total: int = 0

    @property
    def ratio(self) -> float:
        """:return: Qué parte del capítulo se ha recorrido, de 0 a 1."""
        return min(1.0, (self.page + self.fraction) / self.total) if self.total else 0.0


@dataclass(frozen=True)
class ReadingSummary:
    """Lo que se ha leído de un capítulo: páginas vistas, páginas que han fallado y total."""
    seen: AbstractSet[int]
    failed: AbstractSet[int]
    total: int


def build_spreads(total: int, landscape: AbstractSet[int] = frozenset(), seams: AbstractSet[int] = frozenset(),
                  shifted: bool = False) -> List[Tuple[int, ...]]:
    """Reparte las páginas de un capítulo en pliegos de una o dos, cada uno de izquierda a derecha.

    Como en un tomo, la primera de cada pareja va a la derecha y la siguiente a su
    izquierda. La portada va sola y las apaisadas también. Un dibujo partido manda
    sobre el emparejamiento: sus dos mitades van siempre juntas.
    :param landscape: Páginas más anchas que altas.
    :param seams: Páginas que forman un dibujo con la siguiente.
    :param shifted: Empareja desde la primera, para cuando la portada no cuenta.
    """
    spreads: List[Tuple[int, ...]] = []
    page = 0
    while page < total:
        following = page + 1
        alone = ((page == 0 and not shifted) or page in landscape or following in landscape or following in seams)
        if following < total and (page in seams or not alone):
            spreads.append((following, page))
            page += 2
        else:
            spreads.append((page,))
            page += 1
    return spreads


class MangaReader(ctk.CTkFrame):
    """Lienzo que enseña las páginas de un capítulo y responde a la rueda, el ratón y las teclas.

    Se avanza con la flecha derecha en todos los modos. Solo existen los mosaicos cercanos a lo que se
    ve, así que la memoria no depende de lo largo que sea el capítulo. Sirve para
    varios capítulos seguidos, cada uno con su open(), y hay que cerrarlo con close().
    """

    def __init__(self, parent, on_ready: Optional[Callable[[], None]] = None,
                 on_page: Optional[Callable[[ReadingPosition], None]] = None,
                 on_end: Optional[Callable[[ReadingSummary], None]] = None,
                 on_past_end: Optional[Callable[[], None]] = None,
                 on_start: Optional[Callable[[], None]] = None,
                 on_error: Optional[Callable[[str], None]] = None,
                 on_tap: Optional[Callable[[], None]] = None,
                 on_layout: Optional[Callable[[], None]] = None,
                 background: ColorToken = Theme.VIDEO_BG):
        """
        :param on_ready: La página por la que se abrió ya está en su sitio. Antes no hay que guardar nada.
        :param on_page: Ha cambiado la página que se está leyendo.
        :param on_end: Se ha llegado al final. Se repite si se vuelve atrás y se llega otra vez.
        :param on_past_end: Se intenta seguir más allá del final, y de lo que haya puesto set_end(). La rueda, y una
            tecla que se deja pulsada, se paran antes.
        :param on_start: Se intenta ir antes del principio.
        :param on_error: El capítulo no enseña nada; el lector ya ha dejado de intentarlo.
        :param on_tap: Clic en el centro, o en cualquier sitio si se lee en tira.
        :param on_layout: Ha cambiado el modo, el tamaño o la forma de las páginas.
        :param background: Color de lo que no es página.
        """
        super().__init__(parent, corner_radius=0, fg_color=background)
        self.__on_ready, self.__on_page, self.__on_end = on_ready, on_page, on_end
        self.__on_past_end, self.__on_start, self.__on_error = on_past_end, on_start, on_error
        self.__on_tap, self.__on_layout = on_tap, on_layout
        self.__background = background

        self.__mode = ReaderMode.STRIP
        self.__fit = ReaderFit.HEIGHT
        self.__strip_width = Metrics.READER_STRIP_W
        self.__zoom = 1.0
        self.__shifted = False

        self.__pipeline: Optional[PagePipeline] = None
        #: Capítulo cuyo principio se está bajando por adelantado.
        self.__ahead: Optional[Tuple[ChapterPages, PagePipeline]] = None
        self.__end_card: Optional[tkinter.Misc] = None
        #: Tecla que sigue pulsada: Windows repite sus pulsaciones.
        self.__held_key: Optional[str] = None
        self.__hides_cursor = False
        self.__cursor_job: Optional[str] = None
        self.__loop_job: Optional[str] = None
        self.__glide_job: Optional[str] = None
        self.__reset_chapter(0)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.__view = tkinter.Canvas(self, highlightthickness=0, bd=0, bg=self._apply_appearance_mode(background))
        self.__view.grid(row=0, column=0, sticky="nsew")
        for sequence, handler in (
                ("<Configure>", self.__on_configure), ("<MouseWheel>", self.__on_wheel),
                ("<Control-MouseWheel>", self.__on_zoom_wheel), ("<ButtonPress-1>", self.__on_press),
                ("<B1-Motion>", self.__on_drag), ("<ButtonRelease-1>", self.__on_release), ("<Motion>", self.__on_motion),
                ("<Right>", lambda event: self.__step(1, self.__is_repeat(event))),
                ("<Left>", lambda event: self.__step(-1, self.__is_repeat(event))),
                ("<Down>", lambda _event: self.__on_arrow(1)), ("<Up>", lambda _event: self.__on_arrow(-1)),
                ("<Home>", lambda _event: self.go_to(0)), ("<End>", lambda _event: self.go_to_end()),
                ("<plus>", lambda _event: self.change_size(1)), ("<KP_Add>", lambda _event: self.change_size(1)),
                ("<minus>", lambda _event: self.change_size(-1)), ("<KP_Subtract>", lambda _event: self.change_size(-1)),
                ("<Key-0>", lambda _event: self.change_size(0)), ("<KP_0>", lambda _event: self.change_size(0))):
            self.__view.bind(sequence, self.__stopping(handler))
        for sequence in ("<KeyRelease>", "<FocusOut>"):
            self.__view.bind(sequence, lambda _event: self.__release_key(), add="+")

    def add_key(self, sequence: str, handler: Callable[[], None]) -> None:
        """Ata una tecla que solo funciona con el teclado en las páginas. Dejarla pulsada cuenta como una vez."""
        def _on_key(event) -> None:
            if not self.__is_repeat(event):
                handler()

        self.__view.bind(sequence, self.__stopping(_on_key))

    def __is_repeat(self, event) -> bool:
        """:return: True si la tecla ya estaba pulsada."""
        repeated, self.__held_key = self.__held_key == event.keysym, event.keysym
        return repeated

    def __release_key(self) -> None:
        self.__held_key = None

    @staticmethod
    def __stopping(handler: Callable) -> Callable:
        """:return: El manejador, sin que el evento siga hasta los atajos globales de otros paneles."""
        def handle(event):
            handler(event)
            return "break"
        return handle

    def __reset_chapter(self, total: int) -> None:
        """Deja el estado de un capítulo recién abierto."""
        self.__total = total
        self.__revision = -1
        self.__sizes: Dict[int, Tuple[int, int]] = {}
        self.__failures: Dict[int, PageFailure] = {}
        self.__seams: AbstractSet[int] = frozenset()
        self.__strips: Optional[bool] = None

        #: Dónde va cada página de las que forman la escena: (x, y, ancho, alto).
        self.__scene: Dict[int, Rect] = {}
        self.__spreads: List[Tuple[int, ...]] = []
        self.__spread = 0
        self.__top = self.__left = 0.0
        self.__height = self.__width = 1
        #: Dónde acaba la última página; con algo detrás, el lienzo sigue.
        self.__pages_height = 1
        #: Alto del lienzo con el que está colocado todo. Al cambiar la ventana va un paso por detrás del suyo.
        self.__view_h = 1
        #: Lo que va detrás de la última página, y si por páginas se está viendo.
        self.__end_item: Optional[int] = None
        self.__end_beside = False
        self.__at_end_card = False
        self.__direction = 1
        self.__glide_to: Optional[float] = None
        self.__glided_at = 0.0
        #: Sitio pedido al abrir, como lo da position(). Manda hasta que se ve o el usuario se mueve:
        #: con los altos aún supuestos, el lienzo puede ser más corto y recortarlo.
        self.__pinned: Optional[Tuple[int, float]] = None
        #: Sitio al que volver si se sale de la tira y se vuelve sin haber pasado de página.
        self.__strip_place: Optional[Tuple[int, float]] = None
        #: Página en la que se estaba antes de pasar a doble, donde comparte pliego con otra.
        self.__single_page: Optional[int] = None

        self.__live: Dict[TileKey, Tuple[ImageTk.PhotoImage, int]] = {}
        self.__needed: Set[TileKey] = set()
        #: Lo dibujado en el hueco de cada página, y el botón «Reintentar» de las que han fallado.
        self.__holes: Dict[int, List[int]] = {}
        self.__hole_state: Dict[int, tuple] = {}
        self.__buttons: Dict[int, Rect] = {}
        self.__notice_images: Dict[int, Tuple[ImageTk.PhotoImage, ...]] = {}

        self.__opened_at = time.monotonic()
        self.__opened_page = 0
        self.__moved = False
        self.__ready = self.__stopped = self.__end_told = False
        self.__told_page = -1
        self.__seen: Set[int] = set()
        self.__visible_since: Dict[int, float] = {}
        self.__seen_checked_at = 0.0
        self.__press: Optional[Tuple[int, int, float, float]] = None
        self.__dragging = False
        self.__wheel_sum = 0.0
        self.__wheel_page_at = 0.0

    # ------------------------------------------------------------------
    # Capítulo
    # ------------------------------------------------------------------

    def open(self, pages: ChapterPages, position: Optional[ReadingPosition] = None, mode: Optional[ReaderMode] = None) -> None:
        """Enseña un capítulo y suelta el anterior. El tamaño se conserva.

        :param pages: Páginas recién pedidas al sitio, o las que se dieron a prefetch().
        :param position: Sitio por el que abrir; por defecto, el principio.
        :param mode: Forma de leerlo; por defecto, la que haya. Si viene en tiras, acaba en tira.
        """
        ahead, self.__ahead = self.__ahead, None
        self.__release()
        total = len(pages.urls)
        self.__reset_chapter(total)
        if mode is not None and mode is not self.__mode:
            self.__mode, self.__zoom = mode, 1.0
        if ahead is not None and ahead[0] is not pages:
            ahead[1].close()
            ahead = None
        self.__pipeline = ahead[1] if ahead is not None else PagePipeline(pages, new_cache_dir())
        self.__pipeline.set_paged(self.__mode is not ReaderMode.STRIP, self.__mode is ReaderMode.DOUBLE)
        place = (0, 0.0)
        if position is not None and total:
            place = (min(max(0, position.page), total - 1), min(max(0.0, position.fraction), 1.0))
        self.__opened_page = place[0]
        self.__view.focus_set()
        self.__relayout(place)
        self.__loop_job = self.after(0, self.__loop)

    def close(self) -> None:
        """Para los hilos y suelta las imágenes. El capítulo desaparece del lienzo."""
        self.__release()
        self.__reset_chapter(0)

    def prefetch(self, pages: ChapterPages, count: int = 2) -> None:
        """Baja las primeras páginas de otro capítulo, para que open() las tenga ya. No decodifica nada.

        :param pages: Páginas del capítulo que viene; hay que dar las mismas a open().
        """
        if self.__ahead is not None:
            self.__ahead[1].close()
        pipeline = PagePipeline(pages, new_cache_dir())
        pipeline.want([], range(min(count, pipeline.total)))
        self.__ahead = (pages, pipeline)

    def __release(self) -> None:
        for job in (self.__loop_job, self.__glide_job, self.__cursor_job):
            if job is not None:
                self.after_cancel(job)
        self.__loop_job = self.__glide_job = self.__cursor_job = None
        if self.__ahead is not None:
            self.__ahead[1].close()
            self.__ahead = None
        self.__drop_end_card()
        if self.__pipeline is not None:
            self.__pipeline.close()
            self.__pipeline = None
        # Las imágenes de Tk se sueltan aquí y no cuando pase el recolector, que podría hacerlo desde otro hilo.
        self.__live.clear()
        self.__notice_images.clear()
        if self.__view.winfo_exists():
            self.__view.delete("all")
            self.__view.configure(cursor="")

    def destroy(self):
        self.__release()
        super().destroy()

    def __stop_with_error(self, reason: str) -> None:
        """El capítulo no se puede enseñar: deja de pedir y avisa."""
        self.__stopped = True
        if self.__pipeline is not None:
            self.__pipeline.close()
        print(f"El capítulo no se puede leer: {reason}")
        if self.__on_error is not None:
            self.__on_error(reason)

    # ------------------------------------------------------------------
    # Lo que se puede consultar
    # ------------------------------------------------------------------

    def position(self) -> ReadingPosition:
        """El sitio exacto por el que volver a abrir. Hasta on_ready(), el que se pidió.

        Se cuenta por la línea que se está leyendo y no por el borde de arriba: así la página es la
        misma que dicen los controles, y al final del capítulo es la última.
        """
        if self.__pinned is not None or self.__mode is not ReaderMode.STRIP or not self.__total:
            return ReadingPosition(*self.__place(), self.__total)
        line, last = self.__reading_line(), self.__total - 1
        page = next((page for page, (_x, y, _w, h) in self.__scene.items() if y + h > line), last)
        _x, y, _w, height = self.__scene[page]
        return ReadingPosition(page, min(1.0, max(0.0, (line - y) / height)), self.__total)

    def current_pages(self) -> List[int]:
        """:return: La página que se está leyendo, o las dos del pliego, desde 0 y en orden."""
        if self.__mode is not ReaderMode.STRIP:
            return sorted(self.__spreads[self.__spread]) if self.__spreads else [0]
        return [self.position().page]

    def __reading_line(self) -> float:
        """:return: Altura por la que se va leyendo una tira: arriba al empezar el capítulo y abajo al terminarlo."""
        return self.__top + self.__view_h * self.progress()

    def progress(self) -> float:
        """:return: Parte del capítulo ya recorrida, de 0 a 1."""
        if self.__mode is not ReaderMode.STRIP:
            return (max(self.__spreads[self.__spread]) + 1) / self.__total if self.__spreads else 0.0
        span = self.__pages_height - self.__view_h
        return min(1.0, self.__top / span) if span > 0 else 1.0

    def summary(self) -> ReadingSummary:
        """:return: Páginas vistas y páginas que han fallado hasta ahora."""
        self.__track_seen()
        return ReadingSummary(frozenset(self.__seen), frozenset(self.__failures), self.__total)

    @property
    def is_ready(self) -> bool:
        """:return: True desde on_ready(): lo que se ve es un sitio de verdad."""
        return self.__ready and not self.__stopped

    @property
    def moved(self) -> bool:
        """:return: Si el usuario se ha movido desde que se abrió el capítulo. Que lleguen páginas no cuenta."""
        return self.__moved

    def is_strips(self) -> Optional[bool]:
        """:return: Si el capítulo viene en tiras de páginas pegadas, que solo se leen en tira; None si aún no se sabe."""
        return self.__strips

    @property
    def mode(self) -> ReaderMode:
        return self.__mode

    @property
    def zoom(self) -> float:
        return self.__zoom

    @property
    def strip_width(self) -> int:
        return self.__strip_width

    @property
    def shifted(self) -> bool:
        return self.__shifted

    # ------------------------------------------------------------------
    # Lo que se puede cambiar
    # ------------------------------------------------------------------

    def set_mode(self, mode: ReaderMode) -> None:
        """Cambia la forma de leer sin perder la página. Un capítulo en tiras no sale de la tira."""
        if mode is self.__mode or (self.__strips and mode is not ReaderMode.STRIP):
            return
        place = self.__place()
        if self.__mode is ReaderMode.STRIP:
            self.__strip_place = place
            place = (place[0] if self.__pinned is not None else self.current_pages()[0], 0.0)
        elif mode is ReaderMode.STRIP and self.__strip_place is not None:
            place = self.__strip_place
        elif self.__single_page in self.current_pages():
            place = (self.__single_page, 0.0)
        if mode is not ReaderMode.STRIP:
            self.__single_page = place[0]
        self.__cancel_glide()
        self.__mode = mode
        self.__at_end_card = False
        self.__zoom = 1.0
        self.__wheel_sum = 0.0
        self.__left = math.inf
        self.__direction = 1
        if self.__pipeline is not None:
            self.__pipeline.set_paged(mode is not ReaderMode.STRIP, mode is ReaderMode.DOUBLE)
        self.__relayout(place)
        self.__tell_layout()

    def set_fit(self, fit: ReaderFit) -> None:
        """Cambia el tamaño de partida de los modos por páginas."""
        self.__fit = fit
        self.set_zoom(1.0)

    def set_strip_width(self, width: int) -> None:
        """:param width: Ancho de la tira a escala 1; se ajusta a los topes."""
        self.__strip_width = min(max(width, Metrics.READER_STRIP_MIN_W), Metrics.READER_STRIP_MAX_W)
        if self.__mode is ReaderMode.STRIP:
            self.__cancel_glide()
            self.__relayout_same_line()
        self.__tell_layout()

    def set_zoom(self, zoom: float, x: Optional[int] = None, y: Optional[int] = None) -> None:
        """Amplía o reduce en los modos por páginas.

        :param x: Punto del lienzo que no se mueve al ampliar; por defecto, el centro.
        :param y: Lo mismo, en vertical.
        """
        if self.__mode is ReaderMode.STRIP or not self.__scene or self.__at_end_card:
            return
        self.__cancel_glide()
        x = self.__view.winfo_width() / 2 if x is None else x
        y = self.__view.winfo_height() / 2 if y is None else y
        old_x, old_y, old_w, old_h = self.__scene_box()
        share_x, share_y = (self.__left + x - old_x) / old_w, (self.__top + y - old_y) / old_h
        self.__zoom = min(max(zoom, ZOOM_MIN), ZOOM_MAX)
        self.__relayout()
        new_x, new_y, new_w, new_h = self.__scene_box()
        self.__scroll_to(new_y + share_y * new_h - y, new_x + share_x * new_w - x)
        self.__tell_layout()

    def change_size(self, steps: int) -> None:
        """Más grande o más pequeño, según el modo. Con 0 vuelve al tamaño de partida."""
        if self.__mode is ReaderMode.STRIP:
            self.set_strip_width(self.__strip_width + steps * Metrics.READER_STRIP_STEP if steps else Metrics.READER_STRIP_W)
        else:
            self.set_zoom(round(self.__zoom + steps * ZOOM_STEP, 2) if steps else 1.0)

    def set_shifted(self, shifted: bool) -> None:
        """Corre una página las parejas de la doble página, por si no casan."""
        self.__shifted = shifted
        if self.__mode is ReaderMode.DOUBLE:
            self.__relayout()
        self.__tell_layout()

    def set_background(self, background: ColorToken) -> None:
        """Cambia el color de lo que no es página."""
        self.__background = background
        self.configure(fg_color=background)
        self.__view.configure(bg=self._apply_appearance_mode(background))

    def focus_pages(self, force: bool = False) -> None:
        """Da el teclado a las páginas.

        :param force: También si la ventana lo ha perdido, como al recrearse para la pantalla completa.
        """
        self.__view.focus_force() if force else self.__view.focus_set()

    def set_cursor_hiding(self, hides: bool) -> None:
        """Esconde el puntero cuando lleva un rato quieto sobre las páginas, o deja de hacerlo."""
        self.__hides_cursor = hides
        self.__set_cursor("")

    # ------------------------------------------------------------------
    # Lo que va detrás de la última página
    # ------------------------------------------------------------------

    @property
    def end_parent(self) -> tkinter.Misc:
        """:return: El padre que tiene que tener lo que se le dé a set_end()."""
        return self.__view

    @property
    def shows_end(self) -> bool:
        """:return: True si se está viendo entero lo que va detrás de la última página."""
        if self.__end_card is None:
            return False
        return self.__at_bottom() if self.__mode is ReaderMode.STRIP else self.__at_end_card

    def end_page_size(self) -> Tuple[int, int]:
        """:return: Ancho y alto, a escala 1, que tendría lo que se pusiera al lado de la última página."""
        width, height = next(iter(self.__end_scene(True).values()))[2:]
        return Metrics.to_logical(self, width), Metrics.to_logical(self, height)

    def set_end(self, card: tkinter.Misc, beside: bool = False) -> None:
        """Pone algo detrás de la última página: en tira, a continuación; por páginas, como una página más.

        El lector se lo queda: lo destruye al cambiarlo, al abrir otro capítulo y al cerrarse.

        :param card: Widget hijo de end_parent.
        :param beside: Por páginas, en el hueco de la izquierda de la última y a su tamaño, en vez de solo y centrado.
        """
        self.__drop_end_card()
        self.__end_card, self.__end_beside = card, beside
        self.__end_item = self.__view.create_window(0, 0, window=card, state="hidden")
        self.__forward_wheel(card)
        # Lo que mide depende de su texto, y puede cambiar estando a la vista.
        card.bind("<Configure>", lambda _event: self.after_idle(self.__place_end_again, card), add="+")
        card.update_idletasks()
        self.__relayout()

    def show_end(self) -> None:
        """Va a lo que haya puesto set_end()."""
        if self.__end_card is None or self.shows_end:
            return
        if self.__mode is ReaderMode.STRIP:
            self.__glide(self.__height)
            return
        self.__cancel_glide()
        self.__zoom, self.__at_end_card = 1.0, True
        self.__spread = len(self.__spreads) - 1
        self.__top = self.__left = 0.0
        self.__relayout()

    def __drop_end_card(self) -> None:
        card, self.__end_card = self.__end_card, None
        if self.__end_item is not None and self.__view.winfo_exists():
            self.__view.delete(self.__end_item)
        self.__end_item = None
        if card is not None and card.winfo_exists():
            card.destroy()

    def __forward_wheel(self, widget: tkinter.Misc) -> None:
        """Con el ratón encima de la tarjeta, la rueda sigue siendo la de las páginas."""
        tkinter.Misc.bind(widget, "<MouseWheel>", self.__stopping(self.__on_wheel))
        # El de CTkFrame se calla su propio lienzo, que es donde cae el ratón.
        for child in tkinter.Misc.winfo_children(widget):
            self.__forward_wheel(child)

    def __place_end_again(self, card: tkinter.Misc) -> None:
        if card is self.__end_card and card.winfo_exists() and self.__end_height() != self.__placed_end_height:
            self.__relayout()

    def __end_height(self) -> int:
        """:return: Alto que se añade al lienzo de una tira por lo que va detrás, en píxeles de pantalla."""
        if self.__end_card is None:
            return 0
        return max(self.__end_card.winfo_reqheight() + self.__px(END_PAD_PX), round(self.__view.winfo_height() * END_SHARE))

    def __place_end(self) -> None:
        """Coloca lo que va detrás de la última página según el modo, o lo esconde si no toca."""
        self.__placed_end_height = self.__end_height()
        if self.__end_item is None:
            return
        view, item = self.__view, self.__end_item
        view_w, view_h = view.winfo_width(), view.winfo_height()
        if self.__mode is ReaderMode.STRIP:
            view.itemconfigure(item, anchor="n", width=0, height=0, state="normal")
            view.coords(item, view_w // 2, self.__pages_height)
        elif not self.__at_end_card:
            view.itemconfigure(item, state="hidden")
        elif self.__end_beside:
            x, y, width, height = self.__scene[self.__total - 1]
            view.itemconfigure(item, anchor="nw", width=width, height=height, state="normal")
            view.coords(item, x - width, y)
        else:
            view.itemconfigure(item, anchor="center", width=0, height=0, state="normal")
            view.coords(item, view_w // 2, view_h // 2)

    # ------------------------------------------------------------------
    # Moverse
    # ------------------------------------------------------------------

    def go_next(self) -> None:
        """Una página más; en tira, casi una pantalla."""
        self.__step(1)

    def go_previous(self) -> None:
        """Una página menos; en tira, casi una pantalla."""
        self.__step(-1)

    def go_to(self, page: int, fraction: float = 0.0) -> None:
        """Va a un sitio del capítulo.

        :param page: Página, desde 0.
        :param fraction: Parte de la página que queda por encima. Solo cuenta en tira.
        """
        if not self.__total:
            return
        page = min(max(0, page), self.__total - 1)
        self.__moved = True
        self.__cancel_glide()
        self.__strip_place = self.__single_page = None
        if self.__mode is ReaderMode.STRIP and fraction >= 1.0 and self.__ready:
            # El final es el de las páginas, no el de lo que pueda ir detrás.
            self.__scroll_to(self.__scene[page][1] + self.__scene[page][3] - self.__view.winfo_height())
            return
        if self.__mode is ReaderMode.STRIP or not self.__spreads:
            self.__relayout((page, fraction))
        else:
            self.__show_spread(next(index for index, spread in enumerate(self.__spreads) if page in spread))

    def go_to_end(self) -> None:
        """Va al final del capítulo."""
        self.go_to(self.__total - 1, 1.0)

    def go_to_progress(self, progress: float) -> None:
        """Va a una parte del capítulo, para la barra de avance.

        :param progress: De 0 a 1, como lo da progress().
        """
        if self.__mode is ReaderMode.STRIP:
            self.__cancel_glide()
            self.__pinned, self.__moved = None, True
            self.__scroll_to(progress * (self.__pages_height - self.__view.winfo_height()))
        else:
            # La resta deshace el redondeo de quien dividió entre el total para llegar aquí.
            self.go_to(math.ceil(progress * self.__total - 1e-6) - 1)

    def retry(self, page: int) -> None:
        """Vuelve a pedir una página que falló, y solo esa."""
        if self.__pipeline is not None and not self.__stopped:
            self.__pipeline.retry(page)
            self.__refresh_pages()

    def __step(self, direction: int, held: bool = False) -> None:
        """Avanza o retrocede un paso.

        :param held: Viene de una tecla que se ha dejado pulsada: se para en los extremos del capítulo.
        """
        if not self.__total:
            return
        if self.__mode is ReaderMode.STRIP:
            if not (self.__at_bottom() if direction > 0 else self.__top <= 0):
                self.__glide(direction * self.__view.winfo_height() * SCREEN_STEP)
            elif not held:
                self.__tell_edge(direction)
            return
        if self.__at_end_card and direction < 0:
            self.__show_spread(self.__spread)
            return
        target = self.__spread + direction
        if 0 <= target < len(self.__spreads):
            self.__show_spread(target)
        elif held:
            return
        elif direction > 0 and self.__end_card is not None and not self.__at_end_card:
            self.show_end()
        else:
            self.__tell_edge(direction)

    def __tell_edge(self, direction: int) -> None:
        callback = self.__on_past_end if direction > 0 else self.__on_start
        if callback is not None:
            callback()

    def __show_spread(self, index: int) -> None:
        """Enseña un pliego a su tamaño de partida y por donde se empieza a leer: arriba a la derecha."""
        if index == self.__spread and self.__zoom == 1.0 and not self.__at_end_card:
            self.__scroll_to(0.0, math.inf)
            return
        self.__moved = True
        self.__cancel_glide()
        self.__strip_place = self.__single_page = None
        self.__direction = 1 if index >= self.__spread else -1
        self.__at_end_card = False
        self.__zoom = 1.0
        self.__top, self.__left = 0.0, math.inf
        self.__relayout((min(self.__spreads[index]), 0.0))

    def __at_bottom(self) -> bool:
        return self.__top >= self.__height - self.__view.winfo_height() - 1

    def __scroll_to(self, top: float, left: Optional[float] = None) -> None:
        """Coloca el lienzo y pide lo que haga falta alrededor."""
        height, width = self.__view.winfo_height(), self.__view.winfo_width()
        top = min(max(0.0, top), max(0.0, self.__height - height))
        if top != self.__top and self.__mode is ReaderMode.STRIP:
            self.__direction = 1 if top > self.__top else -1
        self.__top = top
        if left is not None:
            self.__left = min(max(0.0, left), max(0.0, self.__width - width))
        self.__view.yview_moveto(self.__top / self.__height)
        self.__view.xview_moveto(self.__left / self.__width)
        self.__request()
        self.__tell_page()

    def __glide(self, pixels: float) -> None:
        """Desplaza con suavidad; varias llamadas seguidas se suman."""
        self.__pinned, self.__moved = None, True
        start = self.__glide_to if self.__glide_to is not None else self.__top
        self.__glide_to = min(max(0.0, start + pixels), max(0.0, self.__height - self.__view.winfo_height()))
        if self.__glide_job is None:
            self.__glided_at = time.perf_counter()
            self.__glide_job = self.after(1, self.__glide_step)

    def __glide_step(self) -> None:
        self.__glide_job = None
        if self.__glide_to is None:
            return
        now = time.perf_counter()
        share = 1 - math.exp((self.__glided_at - now) / GLIDE_TAU_S)
        self.__glided_at = now
        remaining = self.__glide_to - self.__top
        if abs(remaining) < 1.5:
            target, self.__glide_to = self.__glide_to, None
            self.__scroll_to(target)
            return
        self.__scroll_to(self.__top + remaining * share)
        # Un aviso de __scroll_to puede haber cerrado el capítulo o ido a otro sitio.
        if self.__glide_to is not None:
            self.__glide_job = self.after(GLIDE_MS, self.__glide_step)

    def __cancel_glide(self) -> None:
        if self.__glide_job is not None:
            self.after_cancel(self.__glide_job)
        self.__glide_job = self.__glide_to = None

    # ------------------------------------------------------------------
    # Escena
    # ------------------------------------------------------------------

    def __px(self, logical: float) -> int:
        """:return: Una medida a escala 1, en píxeles de pantalla."""
        return round(logical * self._get_widget_scaling())

    def __place(self) -> Tuple[int, float]:
        """:return: Página y fracción que hay en el borde de arriba, o las pedidas si aún no se ven."""
        if self.__pinned is not None:
            return self.__pinned
        if self.__mode is not ReaderMode.STRIP:
            return (min(self.__spreads[self.__spread]) if self.__spreads else 0), 0.0
        if not self.__scene:
            return 0, 0.0
        # Con lo que va detrás ya arriba del todo no queda ninguna página: se cuenta desde la última.
        page = next((page for page, (_x, y, _w, h) in self.__scene.items() if y + h > self.__top), self.__total - 1)
        _x, y, _w, height = self.__scene[page]
        return page, max(0.0, (self.__top - y) / height)

    def __relayout_same_line(self) -> None:
        """Recoloca tras cambiar el ancho, la escala o la ventana, sin perder la línea por la que se iba."""
        if self.__mode is ReaderMode.STRIP and self.__ready and 0 < self.progress() < 1:
            position = self.position()
            self.__relayout((position.page, position.fraction), by_line=True)
        else:
            self.__relayout()

    def __relayout(self, place: Optional[Tuple[int, float]] = None, by_line: bool = False) -> None:
        """Recoloca todo tras cambiar algo de lo que dependen los tamaños.

        :param place: Sitio que tiene que quedar a la vista; por defecto, el de ahora.
        :param by_line: El sitio es el de la línea de lectura, como lo da position(), y no el del borde de arriba.
        """
        view_w, view_h = self.__view.winfo_width(), self.__view.winfo_height()
        if not self.__total:
            return
        if place is not None and not self.__ready:
            self.__pinned = place
        if view_w < 10:
            return
        page, fraction = self.__place() if place is None else place
        self.__view_h = view_h
        if self.__mode is ReaderMode.STRIP:
            glide_left = self.__glide_to - self.__top if self.__glide_to is not None else None
            self.__scene = self.__strip_scene(view_w)
            last = self.__scene[self.__total - 1]
            self.__pages_height, self.__width = last[1] + last[3], max(1, view_w)
            self.__height = self.__pages_height + self.__end_height()
            _x, y, _w, h = self.__scene[page]
            self.__top, self.__left = y + fraction * h, 0.0
            if by_line or self.__pinned is not None:
                # La línea de lectura baja por la pantalla con el avance: es progress() al revés.
                self.__top *= max(0, self.__pages_height - view_h) / self.__pages_height
            if glide_left is not None:
                # Quien iba al principio va al principio, cambie lo que cambie el alto de las páginas.
                self.__glide_to = self.__top + glide_left if self.__glide_to > 0 else 0.0
        else:
            self.__spreads = self.__make_spreads()
            self.__spread = next(index for index, spread in enumerate(self.__spreads) if page in spread)
            self.__scene = self.__end_scene(self.__end_beside) if self.__at_end_card else self.__spread_scene(self.__spread)
            self.__height = max([view_h, *(y + h for _x, y, _w, h in self.__scene.values())])
            self.__width = max([view_w, *(x + w for x, _y, w, _h in self.__scene.values())])
        self.__view.configure(scrollregion=(0, 0, self.__width, self.__height))
        self.__place_end()
        self.__paint_holes()
        for tile, (_photo, item) in self.__live.items():
            self.__put_tile(tile, item)
        self.__scroll_to(self.__top, self.__left)

    def __strip_scene(self, view_w: int) -> Dict[int, Rect]:
        """:return: Todas las páginas en columna, con un alto supuesto para las que no han llegado."""
        width = max(1, min(view_w, self.__px(self.__strip_width)))
        ratios = sorted(h / w for w, h in self.__sizes.values())
        guess = ratios[len(ratios) // 2] if ratios else DEFAULT_RATIO
        scene, y, x = {}, 0, (view_w - width) // 2
        for page in range(self.__total):
            size = self.__sizes.get(page)
            if size is not None:
                height = max(1, round(size[1] * width / size[0]))
            else:
                height = self.__px(Metrics.READER_NOTICE_H) if page in self.__failures else max(1, round(width * guess))
            scene[page] = (x, y, width, height)
            y += height
        return scene

    def __make_spreads(self) -> List[Tuple[int, ...]]:
        if self.__mode is ReaderMode.PAGED:
            return [(page,) for page in range(self.__total)]
        landscape = {page for page, (w, h) in self.__sizes.items() if w > h}
        return build_spreads(self.__total, landscape, self.__seams, self.__shifted)

    def __spread_scene(self, index: int) -> Dict[int, Rect]:
        """:return: Las páginas de un pliego, juntas, a la misma altura y centradas si caben."""
        view_w, view_h = max(1, self.__view.winfo_width()), max(1, self.__view.winfo_height())
        pages = self.__spreads[index]
        shapes = [self.__sizes[page][0] / self.__sizes[page][1] if page in self.__sizes else 1 / DEFAULT_RATIO for page in pages]
        if self.__fit is ReaderFit.WIDTH:
            height = view_w / sum(shapes)
        elif self.__fit is ReaderFit.ORIGINAL and pages[0] in self.__sizes:
            height = self.__sizes[pages[0]][1]
        else:
            height = min(view_h, view_w / sum(shapes))
        height = max(1, round(height * self.__zoom))
        widths = [max(1, round(height * shape)) for shape in shapes]
        scene, x, y = {}, max(0, (view_w - sum(widths)) // 2), max(0, (view_h - height) // 2)
        for page, width in zip(pages, widths):
            scene[page] = (x, y, width, height)
            x += width
        return scene

    def __end_scene(self, beside: bool) -> Dict[int, Rect]:
        """:return: Lo que se ve junto a lo que va detrás: la última página, a la derecha, o nada."""
        if not beside:
            return {}
        last = self.__total - 1
        view_w, view_h = max(1, self.__view.winfo_width()), max(1, self.__view.winfo_height())
        shape = self.__sizes[last][0] / self.__sizes[last][1] if last in self.__sizes else 1 / DEFAULT_RATIO
        height = max(1, round(min(view_h, view_w / 2 / shape)))
        width = max(1, round(height * shape))
        return {last: (view_w // 2, (view_h - height) // 2, width, height)}

    def __scene_box(self) -> Rect:
        """:return: Rectángulo que ocupa el pliego entero."""
        left, top = min(rect[0] for rect in self.__scene.values()), min(rect[1] for rect in self.__scene.values())
        right = max(rect[0] + rect[2] for rect in self.__scene.values())
        return left, top, right - left, max(rect[1] + rect[3] for rect in self.__scene.values()) - top

    def __put_tile(self, tile: TileKey, item: int) -> None:
        """Coloca un mosaico, o lo esconde si es de otro pliego o de otro tamaño."""
        rect = self.__scene.get(tile[0])
        if rect is not None and rect[2:] == tile[1:3]:
            self.__view.coords(item, rect[0], rect[1] + tile[3] * TILE_H)
            self.__view.itemconfigure(item, state="normal")
        else:
            self.__view.itemconfigure(item, state="hidden")

    # ------------------------------------------------------------------
    # Huecos: una página que aún no está o que no ha llegado
    # ------------------------------------------------------------------

    def __paint_holes(self) -> None:
        """Dibuja lo que se ve donde todavía no hay página, tocando solo lo que ha cambiado."""
        scale, appearance = self._get_widget_scaling(), ctk.get_appearance_mode()
        for page in [page for page in self.__holes if page not in self.__scene]:
            self.__erase_hole(page)
        for page, rect in self.__scene.items():
            state = (rect, self.__failures.get(page), scale, appearance)
            if self.__hole_state.get(page) == state:
                continue
            self.__erase_hole(page)
            self.__hole_state[page] = state
            self.__holes[page] = self.__draw_hole(page, rect, self.__failures.get(page))
            for item in reversed(self.__holes[page]):
                self.__view.tag_lower(item)

    def __erase_hole(self, page: int) -> None:
        for item in self.__holes.pop(page, ()):
            self.__view.delete(item)
        self.__hole_state.pop(page, None)
        self.__buttons.pop(page, None)
        self.__notice_images.pop(page, None)

    def __draw_hole(self, page: int, rect: Rect, failure: Optional[PageFailure]) -> List[int]:
        """:return: Los elementos del lienzo, de atrás adelante."""
        x, y, width, height = rect
        color = self._apply_appearance_mode
        view, center = self.__view, x + width // 2
        items = [view.create_rectangle(x, y, x + width - 1, y + height - 1, fill=color(Theme.CARD), outline=color(Theme.LINE))]
        if failure is None:
            items.append(view.create_text(center, y + min(height // 2, self.__px(300)), text=str(page + 1),
                                          fill=color(Theme.TXT_3), font=self.__canvas_font(Theme.T_CARD)))
            return items
        title, detail = self.__describe_failure(page, failure)
        button_w, button_h = (self.__px(side) for side in Metrics.READER_NOTICE_BUTTON)
        # En una tira, el centro de una página larga puede quedar fuera de la vista.
        middle = y + (min(height, self.__px(2 * Metrics.READER_NOTICE_H)) if self.__mode is ReaderMode.STRIP else height) // 2
        wrap = max(1, width - self.__px(40))
        items.append(view.create_text(center, middle - self.__px(52), text=title, width=wrap, justify="center",
                                      fill=color(Theme.TXT), font=self.__canvas_font(Theme.T_ROW)))
        items.append(view.create_text(center, middle - self.__px(14), text=detail, width=wrap, justify="center",
                                      fill=color(Theme.TXT_2), font=self.__canvas_font(Theme.T_UI)))
        left, top = center - button_w // 2, middle + self.__px(20)
        icon = ImageTk.PhotoImage(self.__reload_image(self.__px(30)), master=view)
        photo = ImageTk.PhotoImage(self.__button_image(button_w, button_h), master=view)
        self.__notice_images[page] = (icon, photo)
        self.__buttons[page] = (left, top, button_w, button_h)
        items.append(view.create_image(center, middle - self.__px(98), image=icon))
        items.append(view.create_image(left, top, image=photo, anchor="nw"))
        items.append(view.create_text(center, top + button_h // 2, text=f"Reintentar la {page + 1}",
                                      fill=color(Theme.MANGA_ACCENT_INK), font=self.__canvas_font((Theme.T_UI[0], True, False))))
        return items

    def __reload_image(self, side: int) -> Image.Image:
        """:return: Una flecha circular, sobre el color del hueco."""
        size = side * _SUPERSAMPLE
        big = Image.new("RGB", (size, size), self._apply_appearance_mode(Theme.CARD))
        draw, color = ImageDraw.Draw(big), self._apply_appearance_mode(Theme.TXT_3)
        draw.arc((size * 0.14, size * 0.14, size * 0.86, size * 0.86), start=-20, end=290, fill=color, width=round(size * 0.08))
        draw.polygon([(size * 0.58, size * 0.02), (size * 0.58, size * 0.36), (size * 0.84, size * 0.19)], fill=color)
        return big.resize((side, side), Image.LANCZOS)

    def __button_image(self, width: int, height: int) -> Image.Image:
        """:return: El fondo redondeado del botón, sobre el color del hueco."""
        big = Image.new("RGB", (width * _SUPERSAMPLE, height * _SUPERSAMPLE), self._apply_appearance_mode(Theme.CARD))
        radius = self.__px(Metrics.STATUS_BUTTON_RADIUS) * _SUPERSAMPLE
        ImageDraw.Draw(big).rounded_rectangle((0, 0, big.width - 1, big.height - 1), radius=radius,
                                              fill=self._apply_appearance_mode(Theme.MANGA_ACCENT))
        return big.resize((width, height), Image.LANCZOS)

    def __canvas_font(self, role: Tuple[int, bool, bool]) -> Tuple[str, int, str]:
        """:return: Un rol de Theme como fuente de Tk, ya a la escala de la pantalla."""
        return Theme.FAMILY, -self.__px(role[0]), "bold" if role[1] else "normal"

    @staticmethod
    def __describe_failure(page: int, failure: PageFailure) -> Tuple[str, str]:
        """:return: Título y explicación de una página que falta."""
        number = page + 1
        if failure.kind == "unreadable":
            return f"La página {number} no se puede leer", "Lo que ha llegado no es una imagen, o está incompleta."
        title = f"La página {number} no ha llegado"
        if failure.kind == "missing":
            return title, "El sitio dice que no la tiene."
        if failure.kind == "rejected":
            return title, "El sitio ha rechazado la descarga."
        times = _COUNT_WORDS.get(failure.attempts)
        return title, "Las demás siguen cargando." + (f" Se ha intentado {times} veces." if times else "")

    # ------------------------------------------------------------------
    # Mosaicos
    # ------------------------------------------------------------------

    def __tiles_between(self, scene: Dict[int, Rect], low: float, high: float) -> List[TileKey]:
        """:return: Mosaicos de una escena entre dos alturas, por bloques enteros."""
        tiles: List[TileKey] = []
        block = TILE_H * TILE_BLOCK
        for page, (_x, y, width, height) in scene.items():
            if y >= high or y + height <= low or page in self.__failures or page not in self.__sizes:
                continue
            first = max(0, int((low - y) // block)) * TILE_BLOCK
            last = min(math.ceil(height / TILE_H), (int((high - y - 1) // block) + 1) * TILE_BLOCK)
            tiles += [(page, width, height, index) for index in range(first, last)]
        return tiles

    def __request(self) -> None:
        """Dice al canal qué hace falta, lo visible primero, y suelta lo que ha quedado lejos."""
        if self.__pipeline is None or self.__stopped:
            return
        view_h = self.__view.winfo_height()
        if self.__mode is ReaderMode.STRIP:
            behind, ahead = (SCREENS_BEHIND, SCREENS_AHEAD) if self.__direction > 0 else (SCREENS_AHEAD, SCREENS_BEHIND)
        else:
            behind = ahead = 0.5
        low, high = self.__top - behind * view_h, self.__top + view_h + ahead * view_h
        center = self.__top + view_h / 2

        def urgency(tile: TileKey) -> float:
            offset = self.__scene[tile[0]][1] + (tile[3] + 0.5) * TILE_H - center
            backwards = offset * self.__direction < 0 and abs(offset) >= view_h
            return abs(offset) * 2 + view_h if backwards else abs(offset)

        tiles = sorted(self.__tiles_between(self.__scene, low, high), key=urgency)
        if self.__mode is ReaderMode.STRIP:
            near = [page for page, (_x, y, _w, h) in self.__scene.items() if y < high and y + h > low]
            near.sort(key=lambda page: abs(self.__scene[page][1] + self.__scene[page][3] / 2 - center)
                      if not self.__scene[page][1] <= center < self.__scene[page][1] + self.__scene[page][3] else 0)
        else:
            near = list(self.__scene) or list(self.__spreads[self.__spread])
            for index in (self.__spread + self.__direction, self.__spread + 2 * self.__direction, self.__spread - self.__direction):
                if 0 <= index < len(self.__spreads):
                    near += self.__spreads[index]
                    if self.__zoom == 1.0:
                        tiles += self.__tiles_between(self.__spread_scene(index), 0, view_h)
        edge = max(near, default=0) if self.__direction > 0 else min(near, default=0)
        beyond = [edge + step * self.__direction for step in range(1, PAGES_AHEAD + 1)]
        pages = near + [page for page in beyond if 0 <= page < self.__total]
        self.__needed = set(tiles)
        self.__pipeline.want([tile for tile in tiles if tile not in self.__live], pages)
        # Por páginas, lo anterior se queda hasta que lo nuevo esté entero.
        if self.__mode is ReaderMode.STRIP or not self.__scene or self.__covered():
            self.__drop_tiles()

    def __drop_tiles(self) -> None:
        for tile in [tile for tile in self.__live if tile not in self.__needed]:
            _photo, item = self.__live.pop(tile)
            self.__view.delete(item)

    def __visible_pages(self) -> List[int]:
        bottom = self.__top + self.__view.winfo_height()
        return [page for page, (_x, y, _w, h) in self.__scene.items() if y < bottom and y + h > self.__top]

    def __page_covered(self, page: int) -> bool:
        """:return: Si todo lo que se ve de una página tiene ya su imagen."""
        _x, y, width, height = self.__scene[page]
        low, high = max(self.__top, y), min(self.__top + self.__view.winfo_height(), y + height)
        first, last = int((low - y) // TILE_H), int((high - y - 0.001) // TILE_H)
        return all((page, width, height, index) in self.__live for index in range(first, last + 1))

    def __covered(self) -> bool:
        """:return: Si no hay huecos a la vista. Una página que ha fallado ya enseña lo que tiene que enseñar."""
        visible = self.__visible_pages()
        return bool(visible) and all(page in self.__failures or self.__page_covered(page) for page in visible)

    def is_settled(self) -> bool:
        """:return: Si lo que se ve está completo y no falta ningún mosaico por pintar."""
        return self.__covered()

    # ------------------------------------------------------------------
    # Bucle
    # ------------------------------------------------------------------

    def __loop(self) -> None:
        """Recoge un mosaico por vuelta: crear su imagen cuesta 5 ms y varios seguidos darían tirones."""
        self.__loop_job = None
        pipeline = self.__pipeline
        if pipeline is None or self.__stopped:
            return
        if pipeline.revision != self.__revision:
            self.__refresh_pages()
        result = pipeline.take()
        if result is not None:
            self.__place_tile(*result)
        self.__check_progress()
        # Un aviso puede haber cerrado el capítulo o abierto otro, que ya tiene su propio bucle.
        if self.__pipeline is not pipeline or self.__stopped:
            return
        self.__loop_job = self.after(BUSY_MS if result is not None else WAITING_MS if pipeline.busy() else IDLE_MS, self.__loop)

    def __refresh_pages(self) -> None:
        """Recoge tamaños, fallos y dibujos partidos nuevos, y recoloca si cambian algo."""
        pipeline = self.__pipeline
        self.__revision = pipeline.revision
        before = (self.__sizes, self.__failures, self.__seams)
        self.__sizes, self.__failures, self.__seams = pipeline.sizes(), pipeline.failed(), pipeline.seams()
        if before == (self.__sizes, self.__failures, self.__seams):
            return
        self.__check_strips()
        self.__relayout()

    def __check_strips(self) -> None:
        """Mira por la forma de las páginas si el capítulo viene en tiras, y entonces lo pasa a tira."""
        if self.__strips or len(self.__sizes) < min(STRIP_SAMPLE, self.__total):
            return
        strips = are_strips(list(self.__sizes.values()))
        if strips == self.__strips:
            return
        self.__strips = strips
        if strips and self.__mode is not ReaderMode.STRIP:
            self.set_mode(ReaderMode.STRIP)
        else:
            self.__tell_layout()

    def __place_tile(self, tile: TileKey, image: Image.Image) -> None:
        if tile not in self.__needed or tile in self.__live:
            return
        photo = ImageTk.PhotoImage(image, master=self.__view)
        item = self.__view.create_image(0, 0, image=photo, anchor="nw", state="hidden")
        self.__live[tile] = (photo, item)
        self.__put_tile(tile, item)
        if self.__mode is not ReaderMode.STRIP and self.__covered():
            self.__drop_tiles()

    # ------------------------------------------------------------------
    # Avisos
    # ------------------------------------------------------------------

    def __check_progress(self) -> None:
        """Mira si toca avisar de que está listo, de que ha fallado o de que se ha llegado al final."""
        if not self.__total:
            self.__stop_with_error("El sitio no ha dado ninguna página de este capítulo.")
            return
        if not self.__ready:
            first = [page for page in (self.__opened_page, self.__opened_page + 1) if page < self.__total]
            if not self.__seen and all(page in self.__failures for page in first):
                self.__stop_with_error("El sitio no está entregando las páginas de este capítulo.")
                return
            if self.__covered() and any(page not in self.__failures for page in self.__sizes):
                self.__ready = True
                self.__pinned = None
                self.__told_page = -1
                if self.__on_ready is not None:
                    self.__on_ready()
                self.__tell_page()
            elif time.monotonic() - self.__opened_at > OPEN_TIMEOUT_S:
                self.__stop_with_error("El sitio tarda demasiado en entregar las páginas.")
            return
        if time.monotonic() - self.__seen_checked_at > 0.1:
            self.__track_seen()
        reached = self.__reached_end()
        if reached and not self.__end_told:
            self.__end_told = True
            if self.__on_end is not None:
                self.__on_end(self.summary())
        elif not reached:
            self.__end_told = False

    def __reached_end(self) -> bool:
        """:return: Si se ve el final de verdad, y no el de un capítulo cuyo alto aún se supone."""
        last = self.__total - 1
        if last not in self.__sizes and last not in self.__failures:
            return False
        if self.__mode is ReaderMode.STRIP:
            # Con la tarjeta ya entera a la vista puede no quedar ninguna página.
            return self.progress() >= 1.0 and (self.__end_told or self.__covered())
        return self.__at_end_card or (last in self.__spreads[self.__spread] and self.__covered())

    def __track_seen(self) -> None:
        """Da por vista la página que lleva a la vista, y con imagen, el tiempo suficiente."""
        now = self.__seen_checked_at = time.monotonic()
        if not self.__ready:
            return
        shown = {page for page in self.__visible_pages() if page in self.__sizes and page not in self.__failures
                 and self.__page_covered(page)}
        self.__visible_since = {page: self.__visible_since.get(page, now) for page in shown}
        self.__seen |= {page for page, since in self.__visible_since.items() if now - since >= SEEN_AFTER_S}

    def __tell_page(self) -> None:
        if not self.__ready or self.__on_page is None:
            return
        page = self.current_pages()[0]
        if page != self.__told_page:
            self.__told_page = page
            self.__on_page(self.position())

    def __tell_layout(self) -> None:
        if self.__on_layout is not None:
            self.__on_layout()

    # ------------------------------------------------------------------
    # Ratón y teclado
    # ------------------------------------------------------------------

    def __on_configure(self, _event) -> None:
        self.__relayout_same_line()

    def __fits(self) -> bool:
        """:return: Si el pliego cabe entero de alto."""
        return self.__height <= self.__view.winfo_height()

    def __on_arrow(self, direction: int) -> None:
        self.__glide(direction * self.__px(ARROW_PX))

    def __on_wheel(self, event) -> None:
        """Desplaza; si la página cabe entera, la pasa.

        El panel táctil manda incrementos pequeños: se suman, sin división entera.
        """
        if not self.__total:
            return
        notches = -event.delta / 120
        if self.__mode is ReaderMode.STRIP or not self.__fits():
            self.__wheel_sum = 0.0
            self.__glide(notches * self.__px(WHEEL_PX))
            return
        if notches * self.__wheel_sum < 0:
            self.__wheel_sum = 0.0
        self.__wheel_sum += notches
        now = time.monotonic()
        if abs(self.__wheel_sum) >= 1 and now - self.__wheel_page_at >= WHEEL_PAGE_S:
            direction = 1 if self.__wheel_sum > 0 else -1
            self.__wheel_sum, self.__wheel_page_at = 0.0, now
            # La rueda llega hasta la tarjeta del final y ahí se para: el capítulo siguiente no empieza solo.
            self.__step(direction, held=self.__at_end_card and direction > 0)

    def __on_zoom_wheel(self, event) -> None:
        steps = event.delta / 120
        if self.__mode is ReaderMode.STRIP:
            self.set_strip_width(round(self.__strip_width + steps * Metrics.READER_STRIP_STEP))
        else:
            self.set_zoom(self.__zoom + steps * ZOOM_STEP, event.x, event.y)

    def __button_at(self, x: int, y: int) -> Optional[int]:
        """:return: La página cuyo «Reintentar» está bajo ese punto del lienzo."""
        x, y = x + self.__left, y + self.__top
        return next((page for page, (left, top, width, height) in self.__buttons.items()
                     if left <= x < left + width and top <= y < top + height), None)

    def __on_motion(self, event) -> None:
        self.__set_cursor("hand2" if self.__button_at(event.x, event.y) is not None else "")

    def __set_cursor(self, cursor: str) -> None:
        """Cambia el puntero y vuelve a contar el tiempo que falta para esconderlo."""
        if self.__cursor_job is not None:
            self.after_cancel(self.__cursor_job)
            self.__cursor_job = None
        if str(self.__view.cget("cursor")) != cursor:
            self.__view.configure(cursor=cursor)
        if self.__hides_cursor and cursor != "none":
            self.__cursor_job = self.after(CURSOR_HIDE_MS, self.__set_cursor, "none")

    def __on_press(self, event) -> None:
        self.__view.focus_set()
        self.__cancel_glide()
        self.__press = (event.x, event.y, self.__left, self.__top)
        self.__dragging = False

    def __on_drag(self, event) -> None:
        if self.__press is None:
            return
        x, y, left, top = self.__press
        if not self.__dragging and max(abs(event.x - x), abs(event.y - y)) < DRAG_PX:
            return
        self.__dragging = True
        self.__pinned, self.__moved = None, True
        self.__scroll_to(top - (event.y - y), left - (event.x - x))

    def __on_release(self, event) -> None:
        """Un clic sin arrastrar: reintenta, pasa de página por los lados o avisa si es en el centro."""
        press, self.__press = self.__press, None
        if press is None or self.__dragging or not self.__total:
            return
        page = self.__button_at(event.x, event.y)
        if page is not None:
            self.retry(page)
            return
        share = event.x / max(1, self.__view.winfo_width())
        if self.__mode is not ReaderMode.STRIP and share < 1 / 3:
            self.go_previous()
        elif self.__mode is not ReaderMode.STRIP and share > 2 / 3:
            self.go_next()
        elif self.__on_tap is not None:
            self.__on_tap()

    # ------------------------------------------------------------------
    # Tema y escala
    # ------------------------------------------------------------------

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self.__view.configure(bg=self._apply_appearance_mode(self.__background))
        self.__paint_holes()

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__cancel_glide()
        self.__relayout_same_line()
