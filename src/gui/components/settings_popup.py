__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "settings_popup.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Los ajustes de la aplicación: una tarjeta que flota sobre la ventana."""

import tkinter

from typing import Callable, Optional, Tuple

from gui.components.adult_sign import draw_adult_sign
from gui.components.blurred_popup import BlurredPopup, CardPen
from gui.theme import Accent, ColorToken, Metrics, Theme

#: Los temas que se pueden elegir y cómo se llaman, en el orden en que salen.
_THEMES: Tuple[Tuple[str, str], ...] = (("system", "Sistema"), ("light", "Claro"), ("dark", "Oscuro"))

_WIDTH = Metrics.SETTINGS_W
_PAD = 26
#: Alto del título, de la fila del tema, de la del contenido para adultos, de la pregunta por la edad y del pie.
_HEAD_H, _THEME_H, _ADULTS_H, _AGE_H, _FOOT_H = 72, 60, 84, 66, 24
#: Selector de tema: ancho, alto y margen de cada opción dentro de él.
_CHOICE_W, _CHOICE_H, _CHOICE_INSET = 290, 40, 4
#: Interruptor: ancho, alto y margen del botón. Y lado de la señal.
_SWITCH_W, _SWITCH_H, _SWITCH_INSET = 46, 26, 4
_SIGN = 42
_BUTTON_H = 36


class SettingsPopup(BlurredPopup):
    """La tarjeta. No guarda ni cambia nada: avisa de lo que se elige. Quien la abre la destruye."""

    def __init__(self, window: tkinter.Misc, theme: str, accent: Accent, on_theme: Callable[[str], None], on_close: Callable[[], None],
                 shows_adults: Optional[bool], is_of_age: bool, on_adults: Callable[[bool], None]):
        """
        :param theme: Tema elegido: "system", "light" o "dark".
        :param accent: El del medio en uso.
        :param on_theme: Se llama con el tema que se elige.
        :param on_close: Se llama con la ✕, con Escape y al pulsar fuera.
        :param shows_adults: Si se ve el contenido para adultos; None si no hay nada que elegir.
        :param is_of_age: Si el usuario ya ha dicho que es mayor de edad. Si no, se le pregunta antes de enseñarlo.
        :param on_adults: Se llama con si hay que enseñarlo, ya preguntada la edad.
        """
        self.__theme = theme
        self.__accent = accent
        self.__on_theme = on_theme
        self.__on_leave = on_close
        self.__shows_adults = shows_adults
        self.__is_of_age = is_of_age
        self.__on_adults = on_adults
        self.__is_asking_age = False
        super().__init__(window, self.__card_size(), self.__draw, on_close)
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

    def __turn_adults(self) -> None:
        """Pulsa el interruptor: la primera vez que se enciende, pregunta antes la edad."""
        if self.__shows_adults or self.__is_of_age:
            self.__on_adults(not self.__shows_adults)
        else:
            self.__ask_age(not self.__is_asking_age)

    def __ask_age(self, asking: bool) -> None:
        self.__is_asking_age = asking
        self.redraw(self.__card_size())

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def __card_size(self) -> Tuple[int, int]:
        height = _HEAD_H + _THEME_H + _FOOT_H
        if self.__shows_adults is not None:
            height += _ADULTS_H + (_AGE_H if self.__is_asking_age else 0)
        return _WIDTH, height

    def __draw(self, pen: CardPen) -> None:
        pen.text(_PAD, 38, "Ajustes", 21, Theme.TXT, True)
        pen.icon(_WIDTH - _PAD - 10, 38, "close", 18, Theme.TXT, self.__on_leave)
        middle = _HEAD_H + _THEME_H / 2
        now = "claro" if self.tone == 0 else "oscuro"
        detail = f"Como Windows, ahora {now}" if self.__theme == "system" else f"Siempre {now}"
        pen.text(_PAD, middle - 10, "Tema", Theme.T_BODY[0], Theme.TXT, True)
        pen.text(_PAD, middle + 12, detail, 12, Theme.TXT_2)
        self.__draw_choice(pen, _WIDTH - _PAD - _CHOICE_W, middle - _CHOICE_H / 2)
        if self.__shows_adults is not None:
            self.__draw_adults(pen, _HEAD_H + _THEME_H)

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

    def __draw_adults(self, pen: CardPen, top: float) -> None:
        """La fila del contenido para adultos y, debajo, la pregunta por la edad si toca."""
        middle, right = top + 14 + (_ADULTS_H - 14) / 2, _WIDTH - _PAD
        pen.box(_PAD, top + 10, right - _PAD, 1, fill=Theme.LINE)
        pen.drawing(_PAD + _SIGN / 2, middle, _SIGN, lambda side: draw_adult_sign(side, self.tone, 0.0 if self.__shows_adults else 1.0))
        left = _PAD + _SIGN + 14
        detail = ("De LeerCapitulo y MangaDex. La señal de la barra lo oculta." if self.__shows_adults
                  else "Oculto en portadas, búsquedas y tu biblioteca. No se borra nada.")
        pen.text(left, middle - 10, "Mostrar contenido para adultos", Theme.T_BODY[0], Theme.TXT, True)
        pen.text(left, middle + 12, detail, 12, Theme.TXT_2)
        self.__draw_switch(pen, right - _SWITCH_W, middle - _SWITCH_H / 2)
        pen.area(right - _SWITCH_W - 8, middle - _SWITCH_H / 2 - 8, _SWITCH_W + 16, _SWITCH_H + 16, self.__turn_adults)
        if not self.__is_asking_age:
            return
        box_top = top + _ADULTS_H + 6
        pen.box(_PAD, box_top, right - _PAD, _AGE_H - 8, Metrics.RADIUS_CARD, Theme.BG)
        middle = box_top + (_AGE_H - 8) / 2
        pen.text(_PAD + 16, middle, "¿Tienes 18 años o más? Solo se pregunta una vez.", Theme.T_UI[0], Theme.TXT)
        x = self.__draw_button(pen, right - 12, middle, "Sí, mostrar", self.__accent.base, self.__accent.ink, lambda: self.__on_adults(True))
        self.__draw_button(pen, x - 8, middle, "No", Theme.CARD, Theme.TXT, lambda: self.__ask_age(False))

    def __draw_switch(self, pen: CardPen, left: float, top: float) -> None:
        track, knob = (self.__accent.base, self.__accent.ink) if self.__shows_adults else (Theme.LINE, Theme.TXT_3)
        size = _SWITCH_H - 2 * _SWITCH_INSET
        pen.box(left, top, _SWITCH_W, _SWITCH_H, _SWITCH_H / 2, track)
        x = left + (_SWITCH_W - _SWITCH_INSET - size if self.__shows_adults else _SWITCH_INSET)
        pen.box(x, top + _SWITCH_INSET, size, size, size / 2, knob)

    @staticmethod
    def __draw_button(pen: CardPen, right: float, middle: float, text: str, fill: ColorToken, ink: ColorToken,
                      on_click: Callable[[], None]) -> float:
        """:param right: Su borde derecho.
        :return: Dónde empieza.
        """
        width = Theme.font(Theme.T_UI[0], True).measure(text) + 28
        pen.box(right - width, middle - _BUTTON_H / 2, width, _BUTTON_H, Metrics.RADIUS_CONTROL, fill, Theme.LINE)
        pen.text(right - width / 2, middle, text, Theme.T_UI[0], ink, True, anchor="center")
        pen.area(right - width, middle - _BUTTON_H / 2, width, _BUTTON_H, on_click)
        return right - width
