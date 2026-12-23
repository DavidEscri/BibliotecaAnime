__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "chapter_end.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La tarjeta que sale detrás de la última página: qué se ha terminado, qué ha quedado guardado y cómo seguir."""

import tkinter

from dataclasses import dataclass
from typing import Callable, Optional, Tuple

import customtkinter as ctk

from gui.components.media_icons import media_icon
from gui.components.rating_stars import RatingStars
from gui.theme import Accent, Metrics, Theme

_PAD_X = 30
_PAD_Y = 26
_BUTTON_H = 42

#: Un texto y lo que hace al pulsarlo.
Action = Tuple[str, Callable[[], None]]


@dataclass(frozen=True)
class EndContent:
    """Lo que dice la tarjeta. Lo que vale None no sale."""
    title: str
    body: str = ""
    #: Lo que ha quedado hecho, en verde, y cómo deshacerlo.
    done: str = ""
    undo: Optional[Action] = None
    #: Algo que conviene saber antes de seguir, en ámbar.
    warning: str = ""
    #: Una pregunta y su botón: marcar los anteriores.
    offer: str = ""
    accept: Optional[Action] = None
    #: Calificación de la obra y a quién avisar si cambia.
    rating: Optional[Tuple[Optional[int], Callable[[Optional[int]], None]]] = None
    #: El botón principal y los demás.
    primary: Optional[Action] = None
    others: Tuple[Action, ...] = ()
    #: Para la de al lado de la última página: el capítulo en grande y la frase de qué viene.
    number: str = ""
    next_text: str = ""


class ChapterEndCard(ctk.CTkFrame):
    """La tarjeta, a continuación de una tira, sola en el centro o como si fuera la página que sigue."""

    def __init__(self, parent: tkinter.Misc, content: EndContent, accent: Accent, width: int, is_page: bool = False,
                 is_floating: bool = False):
        """
        :param width: Ancho total, a escala 1.
        :param is_page: Ocupa el sitio de una página: el contenido va centrado de alto y los botones, en columna.
        :param is_floating: Va suelta en el centro, con las esquinas redondeadas.
        """
        super().__init__(parent, width=width, height=1, corner_radius=Metrics.RADIUS_CARD if is_floating else 0,
                         fg_color=Theme.CARD)
        self.__accent = accent
        self.__inner_w = width - 2 * _PAD_X
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.__box = ctk.CTkFrame(self, width=self.__inner_w, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__box.grid(row=0, column=0, padx=_PAD_X, pady=_PAD_Y, sticky="ew" if is_page else "")
        self.__box.grid_columnconfigure(0, weight=1)
        Metrics.strut(self.__box, self.__inner_w).grid(row=99, column=0)
        self.__row = 0
        if is_page and content.number:
            self.__text("Fin del capítulo", Theme.font(15), Theme.TXT_2)
            self.__text(content.number, Theme.font(76 if len(content.number) <= 5 else 40, True), Theme.TXT, 0)
        else:
            self.__text(content.title, Theme.font(22, True), Theme.TXT)
            self.__text(content.body, Theme.font(14), Theme.TXT_2, 8)
        self.__build_done(content)
        if content.warning:
            box = self.__add(self.__frame(border_width=1, border_color=Theme.WARN, corner_radius=8), 14)
            self.__label(box, content.warning, Theme.font(*Theme.T_UI), Theme.TXT, self.__inner_w - 30).grid(padx=14, pady=10, sticky="w")
        self.__build_offer(content)
        if content.rating is not None:
            value, on_change = content.rating
            row = self.__add(self.__frame(), 16)
            self.__label(row, "Tu nota", Theme.font(*Theme.T_UI), Theme.TXT_2).grid(row=0, column=0, padx=(0, 12))
            RatingStars(row, value, on_change).grid(row=0, column=1)
        if is_page:
            self.__text(content.next_text, Theme.font(20, True), Theme.TXT, 22)
        self.__build_buttons(content, is_page)

    # ------------------------------------------------------------------
    # Piezas
    # ------------------------------------------------------------------
    def __frame(self, **kwargs) -> ctk.CTkFrame:
        options = {"width": 1, "height": 1, "corner_radius": 0, "fg_color": Theme.TRANSPARENT, **kwargs}
        return ctk.CTkFrame(self.__box, **options)

    def __add(self, widget, gap: int):
        widget.grid(row=self.__row, column=0, sticky="ew", pady=(gap if self.__row else 0, 0))
        self.__row += 1
        return widget

    @staticmethod
    def __label(parent, text: str, font, color, wrap: int = 0) -> ctk.CTkLabel:
        return ctk.CTkLabel(parent, text=text, font=font, text_color=color, anchor="w", justify="left", wraplength=wrap, height=18)

    def __text(self, text: str, font, color, gap: int = 0) -> None:
        if text:
            self.__add(self.__label(self.__box, text, font, color, self.__inner_w), gap)

    def __build_done(self, content: EndContent) -> None:
        if not content.done:
            return
        box = self.__add(self.__frame(fg_color=Theme.FIN_BG, corner_radius=8), 16)
        box.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(box, text="", font=Theme.font(*Theme.T_UI), height=18, image=media_icon("check", 16, Theme.FIN_TXT)
                     ).grid(row=0, column=0, padx=(14, 9), pady=9)
        self.__label(box, content.done, Theme.font(Theme.T_UI[0], True), Theme.FIN_TXT).grid(row=0, column=1, sticky="w")
        if content.undo is not None:
            ctk.CTkButton(box, text=content.undo[0], command=content.undo[1], width=1, height=24, corner_radius=6,
                          font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.TRANSPARENT, hover_color=Theme.CARD,
                          text_color=Theme.FIN_TXT).grid(row=0, column=2, padx=8)

    def __build_offer(self, content: EndContent) -> None:
        if not content.offer:
            return
        row = self.__add(self.__frame(), 10)
        row.grid_columnconfigure(0, weight=1)
        button = self.__button(row, content.accept, False, 34)
        wrap = self.__inner_w - button.winfo_reqwidth() - 20
        self.__label(row, content.offer, Theme.font(*Theme.T_UI), Theme.TXT_2, max(120, wrap)).grid(row=0, column=0, sticky="w")
        button.grid(row=0, column=1, padx=(12, 0))

    def __build_buttons(self, content: EndContent, is_column: bool) -> None:
        row = self.__add(self.__frame(), 22)
        actions = [(content.primary, True)] if content.primary is not None else []
        actions += [(action, content.primary is None and not index) for index, action in enumerate(content.others)]
        if is_column:
            row.grid_columnconfigure(0, weight=1)
        for index, (action, is_primary) in enumerate(actions):
            button = self.__button(row, action, is_primary, _BUTTON_H)
            button.grid(row=index if is_column else 0, column=0 if is_column else index, sticky="ew",
                        padx=(0 if is_column or not index else 10, 0), pady=(9 if is_column and index else 0, 0))

    def __button(self, parent, action: Action, is_primary: bool, height: int) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent, text=f" {action[0]} ", command=action[1], width=1, height=height, corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(Theme.T_UI[0], True), fg_color=self.__accent.base if is_primary else Theme.CARD,
            hover_color=self.__accent.base if is_primary else Theme.CARD_HOVER,
            text_color=self.__accent.ink if is_primary else Theme.TXT, border_width=0 if is_primary else 1, border_color=Theme.LINE)
