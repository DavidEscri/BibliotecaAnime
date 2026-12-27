__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "pick_popup.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una tarjeta para elegir una obra: entre las que ya se conocen, o buscándola por su título."""

import tkinter

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Sequence, Tuple

import customtkinter as ctk
from PIL import Image

from gui.components.adult_sign import draw_adult_sign, sign_place
from gui.components.blurred_popup import BlurredPopup, CardPen
from gui.components.media_icons import draw_cover_placeholder
from gui.theme import Metrics, Theme

_WIDTH = 720
_PAD = 26
_HEAD_H, _ROW_H, _FOOT_H = 156, 68, 58
_ROWS = 6
_ENTRY_H = 36
_COVER = (36, 54)
#: Espera para volver a dibujar cuando llegan carátulas: suelen venir varias seguidas.
_REDRAW_MS = 120


@dataclass(frozen=True)
class PickRow:
    """Una obra que se puede elegir."""

    key: str
    title: str
    detail: str = ""
    cover_path: Optional[str] = None
    #: Si es la que está puesta ahora: se enseña, pero no hay nada que elegir.
    is_current: bool = False
    #: Si su carátula lleva la señal «+18».
    is_adult: bool = False


@dataclass(frozen=True)
class PickTexts:
    """Lo que dice la tarjeta."""

    heading: str
    hint: str
    placeholder: str
    #: Enlace del pie para decir que no hay ninguna.
    none: str
    #: Icono de las que no tienen carátula.
    icon: str


class PickPopup(BlurredPopup):
    """La tarjeta, con su campo de búsqueda. Quien la abre le da las filas y la destruye."""

    def __init__(self, window: tkinter.Misc, texts: PickTexts, query: str, on_search: Callable[[str], None],
                 on_pick: Callable[[str], None], on_none: Callable[[], None], on_close: Callable[[], None]):
        """
        :param query: Lo que lleva escrito el campo al abrirse.
        :param on_search: Busca un título; los resultados se enseñan con ``show_rows()``.
        :param on_pick: Se llama con la ``key`` de la que se elige.
        :param on_none: Se llama al decir que no hay ninguna.
        :param on_close: Se llama con la ✕, con Escape y al pulsar fuera.
        """
        self.__texts = texts
        self.__rows: Tuple[PickRow, ...] = ()
        self.__status = ""
        self.__first = 0
        self.__on_search, self.__on_pick, self.__on_none, self.__on_leave = on_search, on_pick, on_none, on_close
        self.__covers: Dict[str, Image.Image] = {}
        self.__redraw_job: Optional[str] = None
        self.__entry: Optional[ctk.CTkEntry] = None
        self.__query = query
        super().__init__(window, (_WIDTH, _HEAD_H + _ROWS * _ROW_H + _FOOT_H), self.__draw, on_close)
        self.__entry = ctk.CTkEntry(
            self, width=_WIDTH - 2 * _PAD, height=_ENTRY_H, corner_radius=Metrics.RADIUS_CONTROL, font=Theme.font(*Theme.T_UI),
            placeholder_text=texts.placeholder, fg_color=Theme.CARD, bg_color=Theme.PANEL, border_width=1, border_color=Theme.LINE,
            text_color=Theme.TXT, placeholder_text_color=Theme.TXT_3)
        if query:
            self.__entry.insert(0, query)
        self.__entry.bind("<Return>", lambda _event: self.__search(), add="+")
        self.__entry.bind("<Escape>", lambda _event: on_close(), add="+")
        self.bind("<Escape>", lambda _event: on_close())
        self.redraw()
        self.__entry.focus_set()

    def show_rows(self, rows: Sequence[PickRow], status: str) -> None:
        """Enseña otras obras, desde la primera.

        :param status: Línea de encima: cuántas hay, a quién se espera o por qué no hay ninguna.
        """
        if self.winfo_exists():
            # Mientras contestan los demás sitios solo se añaden detrás: no se pierde por dónde se iba mirando.
            if [row.key for row in rows[:len(self.__rows)]] != [row.key for row in self.__rows]:
                self.__first = 0
            self.__rows, self.__status = tuple(rows), status
            self.redraw()

    def set_cover(self, key: str, cover: Image.Image) -> None:
        """Pone una carátula que ha llegado después que su obra."""
        self.__covers[key] = cover
        if self.winfo_exists() and self.__redraw_job is None:
            self.__redraw_job = self.after(_REDRAW_MS, self.__redraw_covers)

    def __redraw_covers(self) -> None:
        self.__redraw_job = None
        self.redraw()

    def __search(self) -> None:
        text = self.__entry.get().strip()
        if text:
            self.__on_search(text)

    def __turn(self, step: int) -> None:
        self.__first += step
        self.redraw()

    def __draw(self, pen: CardPen) -> None:
        inner_w, texts = _WIDTH - 2 * _PAD, self.__texts
        pen.text(_PAD, 36, Theme.ellipsize(texts.heading, Theme.font(21, True), inner_w - 40, 1), 21, Theme.TXT, True)
        pen.text(_PAD, 64, texts.hint, Theme.T_UI[0], Theme.TXT_2)
        pen.icon(_WIDTH - _PAD - 10, 36, "close", 18, Theme.TXT, self.__on_leave)
        if self.__entry is not None:
            pen.widget(_PAD, 84, self.__entry)
        pen.text(_PAD, 138, self.__status, 12, Theme.TXT_3)

        shown = self.__rows[self.__first:self.__first + _ROWS]
        for index, row in enumerate(shown):
            self.__draw_row(pen, row, _HEAD_H + index * _ROW_H, inner_w)

        foot = _HEAD_H + _ROWS * _ROW_H
        pen.box(_PAD, foot, inner_w, 1, fill=Theme.LINE)
        font = Theme.font(Theme.T_UI[0], True)
        none_w = font.measure(texts.none)
        pen.link(_PAD + none_w, foot + _FOOT_H / 2, texts.none, Theme.T_UI[0], none_w, self.__on_none)
        right = _WIDTH - _PAD
        if self.__first + _ROWS < len(self.__rows):
            width = font.measure("Ver más →")
            pen.link(right, foot + _FOOT_H / 2, "Ver más →", Theme.T_UI[0], width, lambda: self.__turn(_ROWS))
            right -= width + 24
        if self.__first:
            pen.link(right, foot + _FOOT_H / 2, "← Anteriores", Theme.T_UI[0], font.measure("← Anteriores"), lambda: self.__turn(-_ROWS))

    def __draw_row(self, pen: CardPen, row: PickRow, top: float, inner_w: int) -> None:
        middle, action = top + _ROW_H / 2, "El de ahora" if row.is_current else "Elegir"
        pen.box(_PAD, top, inner_w, 1, fill=Theme.LINE)
        pen.picture(_PAD, middle - _COVER[1] / 2, *_COVER, self.__cover_of(row))
        if row.is_adult:
            side, inset = sign_place(_COVER[0])
            pen.drawing(_PAD + inset + side / 2, middle - _COVER[1] / 2 + inset + side / 2, side, lambda pixels: draw_adult_sign(pixels, 0))
        action_w = Theme.font(Theme.T_UI[0], True).measure(action)
        left, room = _PAD + _COVER[0] + 14, inner_w - _COVER[0] - 14 - action_w - 28
        title = Theme.ellipsize(row.title, Theme.font(Theme.T_UI[0], True), room, 1)
        pen.text(left, middle - (10 if row.detail else 0), title, Theme.T_UI[0], Theme.TXT, True)
        if row.detail:
            pen.text(left, middle + 11, Theme.ellipsize(row.detail, Theme.font(12), room, 1), 12, Theme.TXT_2)
        if row.is_current:
            pen.text(_WIDTH - _PAD, middle, action, 12, Theme.TXT_3, anchor="e")
            return
        pen.link(_WIDTH - _PAD, middle, action, Theme.T_UI[0], action_w, lambda: self.__on_pick(row.key))
        # La fila entera se puede pulsar, no solo la palabra.
        pen.area(_PAD, top, inner_w, _ROW_H, lambda: self.__on_pick(row.key))

    def __cover_of(self, row: PickRow) -> Image.Image:
        if row.key not in self.__covers and row.cover_path is not None:
            try:
                with Image.open(row.cover_path) as cover:
                    # Al triple: basta para el 125 % y el supermuestreo, y no guarda la carátula entera.
                    self.__covers[row.key] = cover.convert("RGB").resize((_COVER[0] * 3, _COVER[1] * 3), Image.LANCZOS)
            except OSError as exc:
                print(f"No se pudo leer la carátula {row.cover_path}: {exc}")
        cover = self.__covers.get(row.key)
        tone = 0 if ctk.get_appearance_mode() == "Light" else 1
        return cover if cover is not None else draw_cover_placeholder((_COVER[0] * 3, _COVER[1] * 3), tone, self.__texts.icon)
