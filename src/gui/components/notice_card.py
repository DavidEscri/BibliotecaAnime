__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "notice_card.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Un aviso sobre una obra encima de una lista: su carátula, qué ha pasado y dos salidas."""

from typing import Callable

import customtkinter as ctk

from gui.components.adult_sign import marked_cover
from gui.components.media_icons import item_poster
from gui.library_item import LibraryItem
from gui.theme import Accent, Metrics, Theme

_POSTER = (40, 60)
_BUTTON_H = 36


class NoticeCard(ctk.CTkFrame):
    """La tarjeta. Ocupa el ancho que le den y ajusta el texto a él."""

    def __init__(self, parent, item: LibraryItem, title: str, text: str, accept_text: str, dismiss_text: str,
                 on_answer: Callable[[bool], None], accent: Accent):
        """
        :param on_answer: Recibe True con el botón principal y False con el otro.
        """
        super().__init__(parent, width=1, height=1, corner_radius=Metrics.RADIUS_CARD, fg_color=Theme.CARD, border_width=1,
                         border_color=Theme.LINE)
        self.grid_columnconfigure(1, weight=1)
        cover = marked_cover(item_poster(item, _POSTER, 5), item.is_adult, ctk.ScalingTracker.get_widget_scaling(self))
        ctk.CTkLabel(self, text="", font=Theme.font(*Theme.T_UI), image=cover
                     ).grid(row=0, column=0, rowspan=2, padx=(16, 15), pady=12)
        self.__texts = ctk.CTkFrame(self, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__texts.grid(row=0, column=1, rowspan=2, sticky="ew")
        ctk.CTkLabel(self.__texts, text=title, font=Theme.font(15, True), text_color=Theme.TXT, anchor="w", height=20
                     ).grid(row=0, column=0, sticky="w")
        self.__body = ctk.CTkLabel(self.__texts, text=text, font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_2, anchor="w",
                                   justify="left", height=18)
        self.__body.grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.__texts.bind("<Configure>", self.__on_configure, add="+")
        for column, (label, answer) in enumerate(((accept_text, True), (dismiss_text, False)), start=2):
            ctk.CTkButton(
                self, text=f" {label} ", width=1, height=_BUTTON_H, corner_radius=Metrics.RADIUS_CONTROL,
                font=Theme.font(Theme.T_UI[0], True), command=lambda answer=answer: on_answer(answer),
                fg_color=accent.base if answer else Theme.CARD, hover_color=accent.base if answer else Theme.CARD_HOVER,
                text_color=accent.ink if answer else Theme.TXT, border_width=0 if answer else 1, border_color=Theme.LINE
            ).grid(row=0, column=column, rowspan=2, padx=(15 if answer else 9, 0 if answer else 16))

    def __on_configure(self, event) -> None:
        wrap = max(120, Metrics.to_logical(self, event.width))
        if self.__body.cget("wraplength") != wrap:
            self.__body.configure(wraplength=wrap)
