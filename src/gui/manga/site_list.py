__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "site_list.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Dónde está una obra: qué tiene cada sitio y, si alguno se ha confundido con otra, separarlo.

Es una tarjeta que flota sobre la ficha. No sirve para elegir de dónde se lee: de eso se
encarga la aplicación.
"""

import tkinter

from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from gui.components.blurred_popup import BlurredPopup, CardPen
from gui.theme import Theme

_WIDTH = 720
_PAD = 26
_HEAD_H, _ROW_H, _FOOT_H = 92, 56, 58
#: Ancho de la columna con el nombre del sitio.
_NAME_W = 132


@dataclass(frozen=True)
class SiteRow:
    """Lo que hay de la obra en un sitio."""

    name: str
    #: Cómo se llama allí, para reconocer si se ha juntado con otra; vacío si no está.
    title: str
    detail: str
    #: Si es algo que hay, y no una ausencia.
    is_there: bool = True
    #: Lo que se puede hacer con ella y su texto, o None.
    action_text: str = ""
    action: Optional[Callable[[], None]] = None


def open_site_list(window: tkinter.Misc, rows: Sequence[SiteRow], on_close: Callable[[], None]) -> BlurredPopup:
    """Abre la lista sobre la ventana. Quien la abre le da el teclado y la destruye.

    :param on_close: Se llama con la ✕ y al pulsar fuera.
    """
    height = _HEAD_H + _ROW_H * len(rows) + _FOOT_H
    return BlurredPopup(window, (_WIDTH, height), lambda pen: _draw(pen, rows, height, on_close), on_close)


def _draw(pen: CardPen, rows: Sequence[SiteRow], height: int, on_close: Callable[[], None]) -> None:
    inner_w = _WIDTH - 2 * _PAD
    pen.text(_PAD, 36, "Dónde está", 21, Theme.TXT, True)
    pen.text(_PAD, 64, "Se lee del sitio que sirve la ficha y, si no lo tiene, de los demás.", Theme.T_UI[0], Theme.TXT_2)
    pen.icon(_WIDTH - _PAD - 10, 36, "close", 18, Theme.TXT, on_close)

    title_font = Theme.font(*Theme.T_UI)
    link_font = Theme.font(Theme.T_UI[0], True)
    for index, row in enumerate(rows):
        top = _HEAD_H + index * _ROW_H
        pen.box(_PAD, top, inner_w, 1, fill=Theme.LINE)
        pen.text(_PAD, top + _ROW_H / 2, row.name, Theme.T_UI[0], Theme.TXT if row.is_there else Theme.TXT_3, True)
        link_w = link_font.measure(row.action_text) if row.action_text else 0
        if row.title:
            room = inner_w - _NAME_W - link_w - 28
            pen.text(_PAD + _NAME_W, top + _ROW_H / 2 - 10, Theme.ellipsize(row.title, title_font, room, 1), Theme.T_UI[0], Theme.TXT)
        pen.text(_PAD + _NAME_W, top + _ROW_H / 2 + (10 if row.title else 0), row.detail, 12, Theme.TXT_2 if row.is_there else Theme.TXT_3)
        if row.action is not None:
            pen.link(_WIDTH - _PAD, top + _ROW_H / 2, row.action_text, Theme.T_UI[0], link_w, row.action)
    pen.box(_PAD, height - _FOOT_H, inner_w, 1, fill=Theme.LINE)
    pen.text(_PAD, height - _FOOT_H / 2, "Si un sitio la ha confundido con otra, sepárala. Lo que llevas leído no se toca.", 12, Theme.TXT_3)
