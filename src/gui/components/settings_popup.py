__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "settings_popup.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Los ajustes de la aplicación: una tarjeta que flota sobre la ventana."""

import tkinter

from typing import Callable, Tuple

from gui.components.blurred_popup import BlurredPopup, CardPen
from gui.theme import Accent, Metrics, Theme

#: Los temas que se pueden elegir y cómo se llaman, en el orden en que salen.
_THEMES: Tuple[Tuple[str, str], ...] = (("system", "Sistema"), ("light", "Claro"), ("dark", "Oscuro"))

_WIDTH = Metrics.SETTINGS_W
_PAD = 26
_HEAD_H, _ROW_H = 72, 60
_HEIGHT = _HEAD_H + _ROW_H + 24
#: Selector de tema: ancho, alto y margen de cada opción dentro de él.
_CHOICE_W, _CHOICE_H, _CHOICE_INSET = 290, 40, 4


class SettingsPopup(BlurredPopup):
    """La tarjeta. No guarda ni cambia nada: avisa de lo que se elige. Quien la abre la destruye."""

    def __init__(self, window: tkinter.Misc, theme: str, accent: Accent, on_theme: Callable[[str], None], on_close: Callable[[], None]):
        """
        :param theme: Tema elegido: "system", "light" o "dark".
        :param accent: El del medio en uso.
        :param on_theme: Se llama con el tema que se elige.
        :param on_close: Se llama con la ✕, con Escape y al pulsar fuera.
        """
        self.__theme = theme
        self.__accent = accent
        self.__on_theme = on_theme
        self.__on_leave = on_close
        super().__init__(window, (_WIDTH, _HEIGHT), self.__draw, on_close)
        self.bind("<Escape>", lambda _event: on_close())
        self.bind("<Left>", lambda _event: self.__move(-1))
        self.bind("<Right>", lambda _event: self.__move(1))
        self.focus_set()

    def show_theme(self, theme: str) -> None:
        """Marca otro tema como elegido."""
        if theme != self.__theme:
            self.__theme = theme
            self.redraw()

    def __move(self, step: int) -> None:
        """Elige con el teclado el tema de al lado."""
        names = [name for name, _ in _THEMES]
        index = names.index(self.__theme) + step
        if 0 <= index < len(names):
            self.__on_theme(names[index])

    def __draw(self, pen: CardPen) -> None:
        pen.text(_PAD, 38, "Ajustes", 21, Theme.TXT, True)
        pen.icon(_WIDTH - _PAD - 10, 38, "close", 18, Theme.TXT, self.__on_leave)
        middle = _HEAD_H + _ROW_H / 2
        now = "claro" if self.tone == 0 else "oscuro"
        detail = f"Como Windows, ahora {now}" if self.__theme == "system" else f"Siempre {now}"
        pen.text(_PAD, middle - 10, "Tema", Theme.T_BODY[0], Theme.TXT, True)
        pen.text(_PAD, middle + 12, detail, 12, Theme.TXT_2)
        self.__draw_choice(pen, _WIDTH - _PAD - _CHOICE_W, middle - _CHOICE_H / 2)

    def __draw_choice(self, pen: CardPen, left: float, top: float) -> None:
        """El selector, con el tema elegido en el acento."""
        pen.box(left, top, _CHOICE_W, _CHOICE_H, Metrics.RADIUS_CONTROL + _CHOICE_INSET, Theme.BG, Theme.LINE)
        width, height = (_CHOICE_W - 2 * _CHOICE_INSET) / len(_THEMES), _CHOICE_H - 2 * _CHOICE_INSET
        for index, (theme, name) in enumerate(_THEMES):
            x, is_chosen = left + _CHOICE_INSET + index * width, theme == self.__theme
            if is_chosen:
                pen.box(x, top + _CHOICE_INSET, width, height, Metrics.RADIUS_CONTROL, self.__accent.base)
            pen.text(x + width / 2, top + _CHOICE_H / 2, name, Theme.T_UI[0], self.__accent.ink if is_chosen else Theme.TXT_2,
                     is_chosen, anchor="center")
            pen.area(x, top, width, _CHOICE_H, lambda chosen=theme: self.__on_theme(chosen))
