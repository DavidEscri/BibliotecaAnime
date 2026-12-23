__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "reader_help.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La ayuda de las teclas del lector de manga: una tarjeta que flota sobre las páginas."""

import tkinter

from typing import Callable

from gui.components.blurred_popup import BlurredPopup, CardPen
from gui.theme import Metrics, Theme

#: Teclas y lo que hacen en tira y por páginas.
_KEYS = (
    (("→",), "Baja casi una pantalla", "Página siguiente"),
    (("←",), "Sube casi una pantalla", "Página anterior"),
    (("↓", "↑"), "Desplaza un poco; mantenida, sin parar", "Desplaza, si la página no cabe"),
    (("Inicio", "Fin"), "Principio y final del capítulo", "Primera y última página"),
    (("+", "−", "0"), "Más ancha, más estrecha, como venía", "Ampliar, reducir, entera"),
    (("N", "P"), "Capítulo siguiente y anterior", "Igual"),
    (("F",), "Pantalla completa", "Igual"),
    (("H",), "Esta ayuda", "Igual"),
    (("Esc",), "Cierra la ayuda, sale de pantalla completa o vuelve a la ficha", "Igual"),
)
_MOUSE = (
    ("Rueda", "Desplaza; si la página cabe, la pasa"),
    ("Ctrl + rueda", "Más grande o más pequeña"),
    ("Clic en un lado", "Por páginas, avanza o retrocede"),
    ("Clic en el centro", "A pantalla completa, quita los márgenes"),
)

_WIDTH = Metrics.READER_HELP_W
_PAD = 26
#: Dónde empieza cada columna, y el alto de cada parte.
_COLUMNS = (0, 142, 456)
_HEAD_H, _TITLES_H, _ROW_H, _MOUSE_H = 66, 34, 39, 78
_KEY_H = 27
_GAP = 10
_HEIGHT = _HEAD_H + _TITLES_H + _ROW_H * len(_KEYS) + 16 + _MOUSE_H + _PAD


def open_reader_help(window: tkinter.Misc, on_close: Callable[[], None]) -> BlurredPopup:
    """Abre la ayuda sobre la ventana. Quien la abre le da el teclado y la destruye.

    :param on_close: Se llama con la ✕ y al pulsar fuera.
    """
    return BlurredPopup(window, (_WIDTH, _HEIGHT), lambda pen: _draw(pen, on_close), on_close)


def _draw(pen: CardPen, on_close: Callable[[], None]) -> None:
    inner_w = _WIDTH - 2 * _PAD
    pen.text(_PAD, 36, "Teclas del lector", 21, Theme.TXT, True)
    pen.icon(_WIDTH - _PAD - 10, 36, "close", 18, Theme.TXT, on_close)

    y = _HEAD_H + _TITLES_H / 2 - 4
    for x, title in zip(_COLUMNS, ("Tecla", "En tira", "En página y doble")):
        pen.text(_PAD + x, y, title, 12, Theme.TXT_3, True)
    key_font = Theme.font(12, True)
    for index, (keys, strip, paged) in enumerate(_KEYS):
        top = _HEAD_H + _TITLES_H + index * _ROW_H
        pen.box(_PAD, top, inner_w, 1, fill=Theme.LINE)
        x, middle = _PAD, top + _ROW_H / 2 + 0.5
        for key in keys:
            width = max(28, key_font.measure(key) + 17)
            pen.box(x, middle - _KEY_H / 2, width, _KEY_H, 6, Theme.CARD, Theme.LINE)
            pen.text(x + width / 2, middle, key, 12, Theme.TXT, True, anchor="center")
            x += width + 6
        for column, text in ((1, strip), (2, paged)):
            right = _COLUMNS[column + 1] if column < 2 else inner_w
            pen.text(_PAD + _COLUMNS[column], middle, text, Theme.T_UI[0], Theme.TXT, wrap=right - _COLUMNS[column] - 14)

    top = _HEIGHT - _PAD - _MOUSE_H
    width = (inner_w - _GAP * (len(_MOUSE) - 1)) / len(_MOUSE)
    for index, (title, text) in enumerate(_MOUSE):
        x = _PAD + index * (width + _GAP)
        pen.box(x, top, width, _MOUSE_H, 10, border=Theme.LINE)
        pen.text(x + 12, top + 20, title, Theme.T_UI[0], Theme.TXT, True)
        pen.text(x + 12, top + 34, text, 12, Theme.TXT_2, wrap=width - 22, anchor="nw")
