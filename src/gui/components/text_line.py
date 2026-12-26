__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "text_line.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una línea con trozos de distinta fuente y color: «Proveedor: **AnimeAV1** · En tu biblioteca»."""

from dataclasses import dataclass, replace
from typing import List, Sequence

import customtkinter as ctk

from gui.components.painted_frame import PaintedFrame
from gui.theme import ColorToken, Theme

#: Alto por defecto, el mismo que el de una etiqueta de CustomTkinter.
LINE_H = 28


@dataclass(frozen=True)
class TextPart:
    """Un trozo de la línea.

    :ivar gap: Separación con el trozo anterior, a escala 1.
    """

    text: str
    font: ctk.CTkFont
    color: ColorToken
    gap: int = 0


class TextLine(PaintedFrame):
    """Los trozos, uno detrás de otro y sin partirse. Mide lo que ocupan."""

    def __init__(self, parent, parts: Sequence[TextPart], height: int = LINE_H):
        """
        :param height: Alto a escala 1. Crece si la letra no cabe.
        """
        self.__parts: List[TextPart] = list(parts)
        self.__height = height
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__fit()

    def set_text(self, index: int, text: str) -> None:
        """Cambia el texto de un trozo."""
        self.set_texts(*(text if position == index else part.text for position, part in enumerate(self.__parts)))

    def set_texts(self, *texts: str) -> None:
        """Cambia los textos de todos los trozos."""
        if any(part.text != text for part, text in zip(self.__parts, texts)):
            self.__parts = [replace(part, text=text) for part, text in zip(self.__parts, texts)]
            self.__fit()
            self._repaint()

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    def __width_of(self, part: TextPart) -> int:
        """:return: Ancho de un trozo, en píxeles. Vacío ocupa uno, como una etiqueta."""
        return max(1, self._text_width(self._font_of(part.font), part.text))

    def __fit(self) -> None:
        width = sum(self._px(part.gap) + self.__width_of(part) for part in self.__parts)
        height = max(self._px(self.__height), *(self._line_height(self._font_of(part.font)) for part in self.__parts))
        self._set_pixel_size(width, height)

    def _paint(self, width: int, height: int) -> None:
        x = 0
        for part in self.__parts:
            font = self._font_of(part.font)
            x += self._px(part.gap)
            if part.text:
                self._draw_text(x, (height - self._line_height(font)) // 2, part.text, font, part.color)
            x += self.__width_of(part)
