__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "continue_panel.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Lo que abre la portada de manga: la última obra que leías, en grande, y al lado las anteriores.

Un clic en cualquiera sigue por donde iba. Quien lo coloca comprueba antes que haya
algo que retomar.
"""

from typing import Callable, List, Optional, Sequence, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw

from gui.components.adult_sign import marked_cover
from gui.components.cover_motion import zoom_label
from gui.components.media_icons import item_poster, load_cover, media_icon
from gui.library_item import LibraryItem, ReadingPlace
from gui.theme import Accent, ColorToken, Metrics, Theme

#: Supermuestreo de la regla.
_SUPERSAMPLE = 4


def _rule_image(width: int, height: int, place: ReadingPlace, accent: ColorToken) -> ctk.CTkImage:
    """La regla del progreso: una marca por paso, y más alta la del sitio en el que vas."""
    def _draw(tone: int) -> Image.Image:
        image = Image.new("RGBA", (width * _SUPERSAMPLE, height * _SUPERSAMPLE), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        gap = min(3.0, width / place.steps / 3)
        step = (width + gap) / place.steps
        for index in range(place.steps):
            is_current = index + 1 == place.done_steps
            top = 0 if is_current else height * 0.4
            color = (accent if index < place.done_steps else Theme.LINE)[tone]
            draw.rounded_rectangle([index * step * _SUPERSAMPLE, top * _SUPERSAMPLE,
                                    (index * step + step - gap) * _SUPERSAMPLE - 1, height * _SUPERSAMPLE - 1],
                                   radius=_SUPERSAMPLE, fill=color)
        return image

    return ctk.CTkImage(light_image=_draw(0), dark_image=_draw(1), size=(width, height))


class ContinuePanel(ctk.CTkFrame):
    """La obra grande, hasta tres pequeñas y el enlace a todas las que lees."""

    #: Obras pequeñas que caben al lado.
    SIDE_LIMIT: int = 3

    __HERO_PAD = 22
    __HERO_GAP = 26
    __RULE_H = 22
    #: Reparto del ancho entre la grande y las pequeñas.
    __WEIGHTS = (7, 4)
    #: Ancho por debajo del cual las pequeñas no caben al lado y pasan debajo.
    __STACK_BELOW = 900

    def __init__(self, parent, items: Sequence[LibraryItem], accent: Accent, width: int,
                 on_continue: Callable[[str], None], on_open: Callable[[str], None],
                 see_all_text: Optional[str] = None, on_see_all: Optional[Callable[[], None]] = None, **kwargs):
        """Construye el panel.

        :param items: Obras con ``place``, la más reciente primero. No puede estar vacía.
        :param accent: Acento del medio.
        :param width: Ancho disponible, a escala 1, para no ajustar los textos dos veces al nacer.
        :param on_continue: Recibe el ``key`` de la obra que se quiere seguir.
        :param on_open: Recibe el de la obra cuya ficha se quiere ver.
        :param see_all_text: Texto del enlace a todas; None lo omite.
        """
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
        self.__accent = accent
        self.__on_continue = on_continue
        self.__on_open = on_open
        self.__hero = items[0]
        self.__side = list(items[1:1 + self.SIDE_LIMIT])
        self.__fitted_width = 0
        self.__side_frame: Optional[ctk.CTkFrame] = None
        self.__side_titles: List[ctk.CTkLabel] = []

        self.grid_columnconfigure(0, weight=self.__WEIGHTS[0], uniform="continue")
        self.grid_rowconfigure(0, weight=1)
        self.__build_hero()
        if self.__side:
            self.__build_side(see_all_text, on_see_all)
        self.__fit(width)
        self.bind("<Configure>", self.__on_configure, add="+")

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build_hero(self) -> None:
        place: ReadingPlace = self.__hero.place
        card = ctk.CTkFrame(self, width=1, height=1, corner_radius=14, fg_color=Theme.CARD)
        card.grid(row=0, column=0, sticky="nsew")
        card.grid_columnconfigure(1, weight=1)
        # La fila que se estira separa lo de arriba de la regla y los botones.
        card.grid_rowconfigure(3, weight=1)

        poster = ctk.CTkLabel(card, text="", font=Theme.font(*Theme.T_UI), cursor="hand2",
                              image=self.__cover_of(self.__hero, Metrics.HERO_POSTER, Metrics.RADIUS_POSTER))
        poster.grid(row=0, column=0, rowspan=7, padx=(self.__HERO_PAD, self.__HERO_GAP), pady=self.__HERO_PAD, sticky="n")
        zoom_label(poster, lambda: load_cover(self.__hero.poster_path), Metrics.RADIUS_POSTER, Theme.CARD,
                   self.__hero.is_adult)
        poster.bind("<Button-1>", lambda _event: self.__on_open(self.__hero.key), add="+")

        when = ctk.CTkLabel(card, text=place.when, font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_2, anchor="w", height=18)
        when.grid(row=0, column=1, columnspan=2, sticky="w", pady=(self.__HERO_PAD, 0))
        self.__hero_title = ctk.CTkLabel(card, text="", font=Theme.font(*Theme.T_MEDIA), text_color=Theme.TXT,
                                         anchor="w", justify="left", cursor="hand2")
        self.__hero_title.grid(row=1, column=1, columnspan=2, sticky="w", pady=(2, 0))
        self.__hero_title.bind("<Button-1>", lambda _event: self.__on_open(self.__hero.key), add="+")

        unit = ctk.CTkFrame(card, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        unit.grid(row=2, column=1, columnspan=2, sticky="w", pady=(8, 0))
        ctk.CTkLabel(unit, text=place.unit, font=Theme.font(16, True), text_color=Theme.TXT).grid(row=0, column=0)
        if self.__hero.progress.news:
            ctk.CTkLabel(unit, text=self.__hero.progress.news, font=Theme.font(Theme.T_META[0], True), height=22,
                         corner_radius=11, fg_color=self.__accent.soft, text_color=self.__accent.base
                         ).grid(row=0, column=1, padx=(10, 0))

        ctk.CTkLabel(card, text=place.position, font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_2, anchor="w"
                     ).grid(row=4, column=1, sticky="w")
        if place.volume:
            ctk.CTkLabel(card, text=place.volume, font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_3, anchor="e"
                         ).grid(row=4, column=2, sticky="e", padx=(0, self.__HERO_PAD))
        self.__rule_label = ctk.CTkLabel(card, text="", font=Theme.font(*Theme.T_UI), height=self.__RULE_H, anchor="w")
        self.__rule_label.grid(row=5, column=1, columnspan=2, sticky="w", pady=(6, 0))

        buttons = ctk.CTkFrame(card, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        buttons.grid(row=6, column=1, columnspan=2, sticky="w", pady=(18, self.__HERO_PAD))
        ctk.CTkButton(buttons, text="  Seguir leyendo", image=media_icon("book", 18, self.__accent.ink), width=176,
                      height=Metrics.HERO_BUTTON_H, corner_radius=Metrics.RADIUS_POSTER, font=Theme.font(15, True),
                      fg_color=self.__accent.base, hover_color=self.__accent.base, text_color=self.__accent.ink,
                      command=lambda: self.__on_continue(self.__hero.key)).grid(row=0, column=0)
        ctk.CTkButton(buttons, text="Ver la ficha", width=104, height=Metrics.HERO_BUTTON_H,
                      corner_radius=Metrics.RADIUS_POSTER, font=Theme.font(13, True), fg_color=Theme.TRANSPARENT,
                      hover_color=Theme.CARD_HOVER, text_color=Theme.TXT, border_width=1, border_color=Theme.LINE,
                      command=lambda: self.__on_open(self.__hero.key)).grid(row=0, column=1, padx=(10, 0))

    def __cover_of(self, item: LibraryItem, size: Tuple[int, int], radius: int) -> ctk.CTkImage:
        """:return: La carátula de una obra, con la señal «+18» si le toca."""
        return marked_cover(item_poster(item, size, radius), item.is_adult, ctk.ScalingTracker.get_widget_scaling(self))

    def __build_side(self, see_all_text: Optional[str], on_see_all: Optional[Callable[[], None]]) -> None:
        side = self.__side_frame = ctk.CTkFrame(self, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        side.grid_columnconfigure(0, weight=1)
        for row, item in enumerate(self.__side):
            self.__build_side_card(side, item).grid(row=row, column=0, sticky="ew", pady=(0, 10))
        if see_all_text and on_see_all is not None:
            ctk.CTkButton(side, text=see_all_text, height=34, corner_radius=Metrics.RADIUS_POSTER,
                          font=Theme.font(*Theme.T_UI), fg_color=Theme.TRANSPARENT, hover_color=Theme.CARD_HOVER,
                          text_color=Theme.TXT_2, command=on_see_all).grid(row=len(self.__side), column=0, sticky="ew")

    def __build_side_card(self, parent, item: LibraryItem) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, width=1, height=1, corner_radius=Metrics.RADIUS_CARD, fg_color=Theme.CARD)
        card.grid_columnconfigure(1, weight=1)
        card.grid_rowconfigure((0, 1), weight=1)
        poster = ctk.CTkLabel(card, text="", font=Theme.font(*Theme.T_UI),
                              image=self.__cover_of(item, Metrics.HERO_SIDE_POSTER, 6))
        poster.grid(row=0, column=0, rowspan=2, padx=14, pady=9)
        title = ctk.CTkLabel(card, text="", font=Theme.font(15, True), text_color=Theme.TXT, anchor="w", height=20)
        title.grid(row=0, column=1, sticky="sw")
        self.__side_titles.append(title)
        caption = ctk.CTkLabel(card, text=item.progress.next_caption, font=Theme.font(12), text_color=Theme.TXT_2,
                               anchor="w", height=18)
        caption.grid(row=1, column=1, sticky="nw", pady=(3, 0))
        arrow = ctk.CTkLabel(card, text="", font=Theme.font(*Theme.T_UI), image=media_icon("chevron", 16, Theme.TXT_3))
        arrow.grid(row=0, column=2, rowspan=2, padx=(8, 14))

        def _paint(color: ColorToken) -> None:
            card.configure(fg_color=color)

        # Los eventos de Tk no burbujean: el clic y el resalte van atados a cada pieza.
        for widget in (card, poster, title, caption, arrow):
            widget.bind("<Button-1>", lambda _event: self.__on_continue(item.key), add="+")
            widget.bind("<Enter>", lambda _event: _paint(Theme.CARD_HOVER), add="+")
            widget.bind("<Leave>", lambda _event: _paint(Theme.CARD), add="+")
            widget.configure(cursor="hand2")
        return card

    # ------------------------------------------------------------------
    # Ajuste al ancho
    # ------------------------------------------------------------------
    def __on_configure(self, event) -> None:
        self.__fit(Metrics.to_logical(self, event.width))

    def __fit(self, width: int) -> None:
        """Coloca las pequeñas, recorta los títulos y redibuja la regla para un ancho a escala 1."""
        if width <= 1 or abs(width - self.__fitted_width) <= 2:
            return
        self.__fitted_width = width
        beside = bool(self.__side) and width >= self.__STACK_BELOW
        if self.__side_frame is not None:
            # Una columna sin widgets pero con peso seguiría reclamando su parte del ancho.
            self.grid_columnconfigure(1, weight=self.__WEIGHTS[1] if beside else 0, uniform="continue" if beside else "")
            self.__side_frame.grid(row=0 if beside else 1, column=1 if beside else 0, sticky="nsew",
                                   padx=(16 if beside else 0, 0), pady=(0 if beside else 10, 0))
        hero_w = width * self.__WEIGHTS[0] // sum(self.__WEIGHTS) if beside else width
        text_w = max(180, hero_w - 2 * self.__HERO_PAD - self.__HERO_GAP - Metrics.HERO_POSTER[0])
        self.__hero_title.configure(text=Theme.ellipsize(self.__hero.title, Theme.font(*Theme.T_MEDIA), text_w, 2))
        self.__rule_label.configure(image=_rule_image(text_w, self.__RULE_H, self.__hero.place, self.__accent.base))
        side_w = max(80, (width - hero_w - 16 if beside else width) - Metrics.HERO_SIDE_POSTER[0] - 28 - 38)
        for label, item in zip(self.__side_titles, self.__side):
            label.configure(text=Theme.ellipsize(item.title, Theme.font(15, True), side_w, 1))
