__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "episode_row.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una fila de la lista de episodios de la ficha de un anime."""

import math

from typing import Any, Callable, Optional, Tuple

from customtkinter import ScalingTracker, ThemeManager

from APIs.common.models import EpisodeInfo
from gui.animation import SWITCH_MS, animator, mix
from gui.components.painted_frame import PaintedFrame
from gui.theme import ColorToken, Metrics, Theme

EPISODE_PAD_X = 14
EPISODE_GAP = 16
EPISODE_NUMBER_W = 96

_CORNER_RADIUS = 8
#: Alto de los textos de la fila, y tamaño del interruptor «Visto» con su leyenda.
_LABEL_H = 28
_SWITCH_BLOCK = (100, 24)
_SWITCH = (36, 20)
_SWITCH_RADIUS = 10
_SWITCH_BORDER = 3
#: Entre el interruptor y su leyenda.
_SWITCH_GAP = 6
_SWITCH_TEXT = "Visto"

#: Izquierda, arriba, derecha y abajo, en píxeles.
_Box = Tuple[int, int, int, int]


class EpisodeRow(PaintedFrame):
    """Una fila de la lista de episodios: número, línea de estado e interruptor «Visto».

    La fila entera es pulsable y despliega los servidores debajo, salvo el
    interruptor: marcar un episodio no abre sus servidores sin querer.
    """

    __hovered: Optional["EpisodeRow"] = None

    def __init__(self, parent, episode_info: EpisodeInfo, watched: bool, state_text: str,
                 on_click: Callable[[EpisodeInfo], None],
                 on_toggle: Callable[[Any], None], **kwargs):
        """
        :param episode_info: episodio que representa la fila.
        :param watched: si ya está marcado como visto.
        :param state_text: la línea de apoyo («Siguiente para ti», «Sin ver»…).
        :param on_click: se llama con el episodio al pulsar la fila.
        :param on_toggle: se llama con el ``id`` del episodio al mover el
            interruptor. Quien marca es la ficha, no la fila: el marcado es
            **acumulativo** y toca a las demás.
        """
        self.episode_info = episode_info
        self.__on_click = on_click
        self.__on_toggle = on_toggle
        self.__watched = watched
        #: Dónde está el botón del interruptor, que se desliza: de 0, apagado, a 1.
        self.__switch_at = float(watched)
        self.__state_text = state_text
        self.__expanded = False
        self.__current = False
        self.__switch_hovered = False
        #: Dónde han quedado el interruptor entero, y sus dos partes que se pulsan.
        self.__switch_block: _Box = (0, 0, 0, 0)
        self.__switch_boxes: Tuple[_Box, ...] = ()
        #: Dibuja el interruptor donde quedó, con el botón donde esté ahora.
        self.__draw_switch: Callable[[], None] = lambda: None
        #: True desde que se marca con el ratón encima hasta que sale: enseña el color del estado nuevo, no el resalte.
        self.__just_toggled = False
        super().__init__(parent, width=2, height=self.__height_at(ScalingTracker.get_widget_scaling(parent)),
                         corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        self.bind("<Enter>", self.__handle_enter)
        self.bind("<Leave>", self.__handle_leave)
        self.bind("<Motion>", self.__handle_motion)
        self.bind("<Button-1>", self.__handle_click)
        self._canvas.configure(cursor="hand2")

    @staticmethod
    def __height_at(scaling: float) -> float:
        """:return: El alto que hay que pedir. El de la fila son píxeles, como los de cualquier fila de grid(), así que va entre la escala."""
        return max(Metrics.EPISODE_ROW_H, math.floor(_LABEL_H * scaling + 0.5)) / scaling

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self._set_dimensions(height=self.__height_at(self._get_widget_scaling()))

    # ------------------------------------------------------------------
    # Estado visible
    # ------------------------------------------------------------------
    @property
    def is_watched(self) -> bool:
        """:return: Cómo está el interruptor."""
        return self.__watched

    def set_watched(self, watched: bool, delay_ms: float = 0) -> None:
        """Pone el interruptor **sin** avisar a ``on_toggle``.

        :param delay_ms: Lo que tarda en empezar a moverse, para mover varios seguidos.
        """
        if watched == self.__watched:
            return
        self.__watched = watched
        start = self.__switch_at

        def _step(t: float) -> None:
            self.__switch_at = start + (watched - start) * t
            self._repaint_part("switch", self.__draw_switch)

        animator.run(self, "switch", SWITCH_MS, _step, delay_ms)

    def toggle(self) -> None:
        """Mueve el interruptor y avisa, como al pulsarlo."""
        self.__just_toggled = True
        self.set_watched(not self.__watched)
        self.__on_toggle(self.episode_info.id)

    def set_state_text(self, text: str) -> None:
        if text != self.__state_text:
            self.__state_text = text
            self._repaint()

    def set_expanded(self, expanded: bool) -> None:
        """Resalta la fila mientras sus servidores están desplegados."""
        if expanded != self.__expanded:
            self.__expanded = expanded
            self.__paint_highlight()

    def set_current(self, current: bool) -> None:
        """Resalta la fila del episodio que está en el reproductor, esté desplegada o no."""
        if current != self.__current:
            self.__current = current
            self.__paint_highlight()

    def __is_lit(self) -> bool:
        return self.__expanded or self.__current

    def __paint_highlight(self) -> None:
        if self.__is_lit():
            self.__set_background(Theme.CARD)
        else:
            self.__set_background(Theme.CARD_HOVER if self.__pointer_inside() else Theme.TRANSPARENT)

    def __set_background(self, color: ColorToken | str) -> None:
        """Pone el fondo. Solo se redondea cuando se ve: dibujar las esquinas es lo que más tarda de la fila."""
        self._fade_to(color, 0 if color == Theme.TRANSPARENT else _CORNER_RADIUS)

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int, height: int) -> None:
        number_font = self._font_of(Theme.font(Theme.T_UI[0], True))
        state_font = self._font_of(Theme.font(*Theme.T_META))
        number_text = f"Episodio {self.episode_info.id}"
        number_x = self._px(EPISODE_PAD_X)
        self._draw_text(number_x, self.__text_top(height, number_font), number_text, number_font,
                        Theme.ACCENT if self.__is_lit() else Theme.TXT)
        state_x = number_x + max(self._px(EPISODE_NUMBER_W), self._text_width(number_font, number_text)) + self._px(EPISODE_GAP)
        state_y = self.__text_top(height, state_font)
        self._draw_text(state_x, state_y, self.__state_text, state_font, Theme.TXT_3)
        limit = self.__switch_left(width) - self._px(EPISODE_GAP)
        if state_x + self._text_width(state_font, self.__state_text) > limit:
            # Con la ventana estrecha se corta antes del interruptor.
            self._draw_rectangle(limit, state_y, width // 2 * 2 - limit, self._line_height(state_font),
                                 self._bg_color if self._fg_color == Theme.TRANSPARENT else self._fg_color)
        self.__paint_switch(width, height)

    def __switch_width(self) -> int:
        """:return: Lo que ocupa el interruptor con su leyenda, en píxeles."""
        text_width = self._text_width(self._font_of(Theme.font(*Theme.T_UI)), _SWITCH_TEXT)
        return max(self._px(_SWITCH_BLOCK[0]), self._px(_SWITCH[0]) + self._px(_SWITCH_GAP) + text_width)

    def __switch_left(self, width: int) -> int:
        return width - self._px(EPISODE_PAD_X) - self.__switch_width()

    def __text_top(self, height: int, font: tuple) -> int:
        """:return: Dónde empieza un renglón centrado en la fila."""
        label_height, line_height = self._px(_LABEL_H), self._line_height(font)
        return (height - label_height) // 2 + (label_height - line_height) // 2

    def __paint_switch(self, width: int, height: int) -> None:
        font = self._font_of(Theme.font(*Theme.T_UI))
        scaling = self._get_widget_scaling()
        text_width, text_height = self._text_width(font, _SWITCH_TEXT), self._line_height(font)
        track_width, track_height = self._px(_SWITCH[0]), self._px(_SWITCH[1])
        text_offset = track_width + self._px(_SWITCH_GAP)
        block_width = self.__switch_width()
        block_height = max(self._px(_SWITCH_BLOCK[1]), text_height)

        left = self.__switch_left(width)
        top = (height - block_height) // 2
        track_y = top + (block_height - track_height) // 2
        text_x, text_y = left + text_offset, top + (block_height - text_height) // 2
        self.__switch_block = (left, top, left + block_width, top + block_height)
        self.__switch_boxes = ((left, track_y, left + track_width, track_y + track_height),
                               (text_x, text_y, text_x + text_width, text_y + text_height))

        def _draw() -> None:
            # El botón cambia de color con el estado: gris sobre la pista apagada, y el
            # color de «sobre acento» cuando está encendida.
            knob = mix(self._tone(Theme.TXT_3), self._tone(Theme.ACCENT_INK), self.__switch_at)
            if self.__switch_hovered and not self.__just_toggled:
                knob = ThemeManager.theme["CTkSwitch"]["button_hover_color"]
            self._draw_switch(left, track_y, _SWITCH[0] * scaling, _SWITCH[1] * scaling, _SWITCH_RADIUS * scaling,
                              round(_SWITCH_BORDER * scaling), self.__switch_at, Theme.LINE, Theme.ACCENT, knob)

        self.__draw_switch = _draw
        self._draw_part("switch", _draw)
        self._draw_text(text_x, text_y, _SWITCH_TEXT, font, Theme.TXT_3)

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    @staticmethod
    def __is_in(box: _Box, x: int, y: int) -> bool:
        return box[0] <= x < box[2] and box[1] <= y < box[3]

    def __is_on_switch(self, x: int, y: int) -> bool:
        return any(self.__is_in(box, x, y) for box in self.__switch_boxes)

    def __handle_click(self, event) -> None:
        if self.__is_on_switch(event.x, event.y):
            self.toggle()
        elif not self.__is_in(self.__switch_block, event.x, event.y):
            self.__on_click(self.episode_info)

    def __handle_motion(self, event) -> None:
        """Resalta el botón del interruptor."""
        self.__set_switch_hover(self.__is_on_switch(event.x, event.y))

    def __set_switch_hover(self, hovered: bool) -> None:
        if hovered != self.__switch_hovered:
            self.__switch_hovered, self.__just_toggled = hovered, False
            self._repaint()

    def __handle_enter(self, _event=None) -> None:
        previous = EpisodeRow.__hovered
        if previous is not None and previous is not self:
            previous.__release_hover()
        EpisodeRow.__hovered = self
        if not self.__is_lit():
            self.__set_background(Theme.CARD_HOVER)

    def __handle_leave(self, _event=None) -> None:
        self.__set_switch_hover(False)
        if self.__pointer_inside():
            return
        self.__release_hover()

    def __release_hover(self) -> None:
        """Apaga el resaltado, lo pida esta fila o la que se enciende después."""
        if EpisodeRow.__hovered is self:
            EpisodeRow.__hovered = None
        self.__switch_hovered = self.__just_toggled = False
        if not self.__is_lit() and self.winfo_exists():
            self.__set_background(Theme.TRANSPARENT)

    def __pointer_inside(self) -> bool:
        """``True`` si el puntero sigue dentro de la fila."""
        if not self.winfo_exists():
            return False
        pointer_x, pointer_y = self.winfo_pointerxy()
        left, top = self.winfo_rootx(), self.winfo_rooty()
        return (left <= pointer_x < left + self.winfo_width()
                and top <= pointer_y < top + self.winfo_height())
