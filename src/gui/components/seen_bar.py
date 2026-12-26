__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "seen_bar.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Barra de lo que llevas de una obra, con su leyenda: «12 de 24 vistos»."""

from typing import Callable, Optional, Tuple

from gui.animation import BAR_MS, animator
from gui.components.painted_frame import PaintedFrame
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme

#: Alto de la leyenda, salvo que se pida otro.
CAPTION_H = 28
#: Separación entre la barra y su leyenda.
SEEN_GAP = 12
#: Lo mínimo que mide la barra, por larga que sea la leyenda.
SEEN_BAR_MIN_W = 120


class SeenBar(PaintedFrame):
    """La barra y la leyenda, repartidas en un ancho fijo. Vacía hasta el primer ``show()``."""

    def __init__(self, parent, block_width: int, accent: Accent = ANIME_ACCENT, caption_height: int = CAPTION_H):
        """
        :param block_width: Ancho del bloque entero, barra y leyenda.
        :param accent: Acento del medio al que pertenece.
        :param caption_height: Alto de la leyenda; menos, para que no lleve aire por arriba y por abajo.
        """
        self.__block_width = block_width
        self.__accent = accent
        self.__caption_height = caption_height
        #: Fracción llena y leyenda; None si no hay nada que contar.
        self.__shown: Optional[Tuple[float, str]] = None
        #: Hasta dónde se ve llena ahora mismo: al cambiar, va hasta su sitio poco a poco.
        self.__filled = 0.0
        #: Dibuja la barra donde quedó, llena hasta donde esté ahora.
        self.__draw_bar: Callable[[], None] = lambda: None
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)

    def show(self, done: int, total: int, caption: str) -> None:
        """Repinta la barra, si ha cambiado. Sin nada que contar, se queda vacía.

        :param caption: La leyenda, ya compuesta.
        """
        shown = (done / total, caption) if total else None
        if shown == self.__shown or not self.winfo_exists():
            return
        is_first, self.__shown = self.__shown is None, shown
        self.__fit()
        if shown is None:
            animator.cancel(self, "bar")
            self._repaint()
            return
        start = shown[0] if is_first else self.__filled

        def _step(t: float) -> None:
            self.__filled = start + (shown[0] - start) * t
            self._repaint_part("bar", self.__draw_bar)

        # La leyenda ya dice lo nuevo: lo que tarda en llegar es la barra.
        self.__filled = start
        self._repaint()
        if start != shown[0]:
            animator.run(self, "bar", BAR_MS, _step)

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    def __bar_width(self) -> int:
        """:return: Ancho de la barra, a escala 1. Se calcula, no se estira: el texto se queda con lo que necesita."""
        return max(SEEN_BAR_MIN_W, self.__block_width - Theme.font(*Theme.T_SUB).measure(self.__shown[1]) - SEEN_GAP)

    def __fit(self) -> None:
        if self.__shown is not None:
            font = self._font_of(Theme.font(*Theme.T_SUB))
            self._set_pixel_size(self._px(self.__bar_width()) + self._px(SEEN_GAP) + self._text_width(font, self.__shown[1]),
                                 max(self._px(self.__caption_height), self._line_height(font)))

    def _paint(self, width: int, height: int) -> None:
        if self.__shown is None:
            return
        caption = self.__shown[1]
        font = self._font_of(Theme.font(*Theme.T_SUB))
        bar_width, bar_height = self._px(self.__bar_width()), self._px(Metrics.PROGRESS_H)

        def _draw() -> None:
            self._draw_bar(0, (height - bar_height) // 2, bar_width, bar_height, Metrics.PROGRESS_RADIUS * self._get_widget_scaling(),
                           self.__filled, Theme.LINE, self.__accent.base)

        self.__draw_bar = _draw
        self._draw_part("bar", _draw)
        self._draw_text(bar_width + self._px(SEEN_GAP), (height - self._line_height(font)) // 2, caption, font, Theme.TXT_3)
