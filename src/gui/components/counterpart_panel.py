__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "counterpart_panel.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El panel de la ficha con la misma historia en el otro medio: el manga de un anime, o el anime de un manga.

Solo pinta lo que le dicen y avisa de los clics. Quién es la obra y cómo se encuentra lo sabe
quien lo llena; el anime no carga nada del manga por tener este panel.
"""

from dataclasses import dataclass, replace
from enum import Enum
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

from APIs.common.models import MediaType
from gui.components.adult_sign import marked_cover
from gui.components.cover_motion import fade_label, image_for
from gui.components.media_icons import cover_placeholder, media_icon
from gui.components.sheet_header import SheetHeader
from gui.theme import ANIME_ACCENT, MANGA_ACCENT, Accent, Metrics, Theme
from utils.utils import load_rounded_image

#: Separación con la raya, y ancho que queda para el contenido.
PAD_LEFT = 26
CONTENT_W = Metrics.SHEET_SIDE_W - PAD_LEFT
#: Separación entre lo que va uno debajo de otro, y entre lo que va uno al lado de otro.
STACK_GAP = 12
ROW_GAP = 18
COVER = (128, 192)
COVER_RADIUS = 8
#: Carátula de las opciones cuando hay varias, y la de la obra cuando el panel va tumbado.
SMALL_COVER = (44, 66)
SMALL_RADIUS = 5
BUTTON_H = 40
LINK_H = 26
#: Opciones que se enseñan, al lado de la ficha y debajo. Las demás, en la búsqueda a mano.
OPTIONS_SHOWN, OPTIONS_SHOWN_FLAT = 3, 2


class PanelStatus(Enum):
    """En qué punto está la búsqueda. «No tiene» y «no se ha podido saber» no son lo mismo."""
    UNASKED = "unasked"
    SEARCHING = "searching"
    FOUND = "found"
    SEVERAL = "several"
    NONE = "none"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Counterpart:
    """Una obra del otro medio, lista para pintarse."""

    key: str
    title: str
    #: Una línea: por dónde vas, o de quién es.
    detail: str = ""
    cover_path: Optional[str] = None
    #: Lo que dice el botón: «Seguir leyendo», «Leer el manga».
    action: str = ""
    #: Si su carátula lleva la señal «+18».
    is_adult: bool = False


@dataclass(frozen=True)
class PanelState:
    """Todo lo que enseña el panel."""

    status: PanelStatus
    items: Tuple[Counterpart, ...] = ()
    #: Título y explicación cuando no hay obra que enseñar; mientras se busca, el texto es opcional.
    title: str = ""
    text: str = ""
    #: Si hay más obras de las que se ven.
    has_more: bool = False


@dataclass(frozen=True)
class PanelActions:
    """Lo que hace cada cosa que se puede pulsar. Las que llevan texto reciben la ``key`` de la obra."""

    search: Callable[[], None]
    open: Callable[[str], None]
    resume: Callable[[str], None]
    choose: Callable[[str], None]
    #: «Hay otro manga», «Otra temporada»: las demás, para elegir.
    show_others: Callable[[], None]
    #: «No es éste».
    correct: Callable[[], None]
    #: «Buscarlo a mano».
    search_by_hand: Callable[[], None]

    @classmethod
    def only_search(cls, search: Callable[[], None]) -> "PanelActions":
        """:return: Las de un panel que todavía no ha buscado nada: no hay otra cosa que pulsar."""
        def _nothing(*_args) -> None:
            pass

        return cls(search, _nothing, _nothing, _nothing, _nothing, _nothing, _nothing)


@dataclass(frozen=True)
class _Words:
    """Cómo se dice cada cosa según qué se busque."""

    heading: str
    icon: str
    search: str
    searching: str
    unasked: str
    others: str


_WORDS: Dict[MediaType, _Words] = {
    MediaType.MANGA: _Words("El manga", "book", "Buscar el manga", "Buscando el manga…",
                            "Todavía no hemos mirado si tiene manga. Se busca una vez y se recuerda.", "Hay otro manga"),
    MediaType.ANIME: _Words("El anime", "play", "Buscar el anime", "Buscando el anime…",
                            "Todavía no hemos mirado si tiene anime. Se busca una vez y se recuerda.", "Otra temporada"),
}


class CounterpartPanel(ctk.CTkFrame):
    """El panel, dentro del hueco que deja ``SheetHeader(with_side=True)``.

    Va a la derecha de la ficha y, si la ventana es estrecha, debajo y tumbado: la misma
    información en una sola franja.
    """

    def __init__(self, header: SheetHeader, media: MediaType, actions: Optional[PanelActions] = None):
        """
        :param header: Cabecera de la ficha, con su hueco.
        :param media: Medio de lo que se enseña, que es el contrario del de la ficha.
        :param actions: Qué hace cada botón. Se pueden cambiar después con ``set_actions()``.
        """
        super().__init__(header.side, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__header = header
        self.__media = media
        self.__words = _WORDS[media]
        self.__accent: Accent = MANGA_ACCENT if media is MediaType.MANGA else ANIME_ACCENT
        self.__actions = actions
        self.__state = PanelState(PanelStatus.UNASKED)
        #: Etiqueta de cada carátula a la vista, su tamaño y si lleva la señal, por si llega después.
        self.__covers: Dict[str, Tuple[ctk.CTkLabel, Tuple[int, int], int, bool]] = {}
        # De 2 px y medio fuera: un CTkFrame de 1 px no pinta nada.
        self.__rule = ctk.CTkFrame(header.side, width=2, height=2, corner_radius=0, fg_color=Theme.LINE)
        header.on_side_moved = self.__paint
        self.__paint()

    @property
    def state(self) -> PanelState:
        return self.__state

    def set_actions(self, actions: PanelActions) -> None:
        self.__actions = actions

    def show(self, state: PanelState) -> None:
        """Enseña otro estado. Si es el que ya había, no toca nada."""
        if state != self.__state and self.winfo_exists():
            self.__state = state
            self.__paint()

    def set_cover(self, key: str, path: str) -> None:
        """Pone una carátula que ha llegado después que su obra."""
        if self.winfo_exists():
            if key in self.__covers:
                label, size, radius, is_adult = self.__covers[key]
                tone = 0 if ctk.get_appearance_mode() == "Light" else 1
                fade_label(label, image_for(label.cget("image"), tone, size),
                           self.__marked(load_rounded_image(path, size, radius), is_adult))
            # También en el estado, se vea ahora o no: el panel se pinta entero otra vez al cambiar de sitio.
            self.__state = replace(self.__state, items=tuple(replace(item, cover_path=path) if item.key == key else item
                                                             for item in self.__state.items))

    # ------------------------------------------------------------------
    # Pintado
    # ------------------------------------------------------------------
    def __paint(self) -> None:
        if not self.winfo_exists():
            return
        for widget in self.winfo_children():
            widget.destroy()
        self.__covers.clear()
        is_flat = self.__header.is_side_below
        # Fuera antes de volver a colocarla: place() conserva las medidas relativas de la vez anterior.
        self.__rule.place_forget()
        if is_flat:
            self.__rule.place(x=0, y=-1, relwidth=1)
            self.grid(row=1, column=0, sticky="w", padx=0, pady=(16, 0))
        else:
            self.__rule.place(x=-1, y=0, relheight=1)
            self.grid(row=1, column=0, sticky="new", padx=(PAD_LEFT, 0), pady=0)
        self.grid_columnconfigure(0, weight=0 if is_flat else 1)
        head = ctk.CTkLabel(self, text=f"  {self.__words.heading}", image=media_icon(self.__words.icon, 15, self.__accent.base, 2.2),
                            compound="left", font=Theme.font(14, True), text_color=self.__accent.base, height=20)
        parts: List[ctk.CTkBaseClass] = [head]
        parts += {
            PanelStatus.UNASKED: self.__unasked, PanelStatus.SEARCHING: self.__searching, PanelStatus.FOUND: self.__found,
            PanelStatus.SEVERAL: self.__several, PanelStatus.NONE: self.__none, PanelStatus.UNKNOWN: self.__unknown,
        }[self.__state.status](is_flat)
        for index, part in enumerate(parts):
            if is_flat and part is parts[-1] and self.__state.status is PanelStatus.SEVERAL:
                # Bajo el título: detrás de las opciones no cabrían.
                part.grid(row=1, column=0, sticky="nw", pady=(4, 0))
                head.grid(rowspan=1, sticky="sw")
            elif is_flat:
                part.grid(row=0, column=index, rowspan=2, sticky="w", padx=(ROW_GAP if index else 0, 0))
            else:
                is_wide = isinstance(part, ctk.CTkButton) and part.cget("height") >= BUTTON_H
                part.grid(row=index, column=0, sticky="ew" if is_wide else "w", pady=(STACK_GAP if index else 0, 0))

    def __unasked(self, _is_flat: bool) -> List[ctk.CTkBaseClass]:
        return [self.__text(self, self.__words.unasked), self.__plain_button(self.__words.search, "magnifier")]

    def __searching(self, is_flat: bool) -> List[ctk.CTkBaseClass]:
        size, radius = (SMALL_COVER, SMALL_RADIUS) if is_flat else (COVER, COVER_RADIUS)
        cover = ctk.CTkLabel(self, text="", font=Theme.font(*Theme.T_UI), image=cover_placeholder(size, radius, "magnifier"))
        return [cover, self.__title(self, self.__words.searching, 14), self.__text(self, self.__state.text or "Puedes seguir usando la ficha.")]

    def __found(self, is_flat: bool) -> List[ctk.CTkBaseClass]:
        item = self.__state.items[0]
        cover = self.__cover(self, item, *((SMALL_COVER, SMALL_RADIUS) if is_flat else (COVER, COVER_RADIUS)))
        texts = ctk.CTkFrame(self, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        title = self.__title(texts, item.title, Theme.T_BODY[0], lines=1 if is_flat else 2)
        title.grid(row=0, column=0, sticky="w")
        if item.detail:
            self.__label(texts, item.detail, 12, Theme.TXT_2).grid(row=1, column=0, sticky="w", pady=(6, 0))
        for widget in (cover, title):
            self.__make_clickable(widget, lambda: self.__actions.open(item.key))
        parts: List[ctk.CTkBaseClass] = [cover, texts]
        if item.action:
            parts.append(ctk.CTkButton(
                self, text=f"  {item.action}", image=media_icon(self.__words.icon, 15, self.__accent.ink), compound="left", width=1,
                height=BUTTON_H, corner_radius=Metrics.STATUS_BUTTON_RADIUS, font=Theme.font(Theme.T_UI[0], True),
                fg_color=self.__accent.base, hover_color=self.__accent.base, text_color=self.__accent.ink,
                command=lambda: self.__actions.resume(item.key)))
        links = [("No es éste", lambda: self.__actions.correct())]
        if self.__state.has_more:
            links.insert(0, (self.__words.others, lambda: self.__actions.show_others()))
        return [*parts, self.__links(*links)]

    def __several(self, is_flat: bool) -> List[ctk.CTkBaseClass]:
        shown = self.__state.items[:OPTIONS_SHOWN_FLAT if is_flat else OPTIONS_SHOWN]
        parts: List[ctk.CTkBaseClass] = [] if is_flat else [self.__text(self, self.__state.text)]
        parts += [self.__option(item) for item in shown]
        links = [("No es ninguno", lambda: self.__actions.correct())]
        if self.__state.has_more or len(self.__state.items) > len(shown):
            links.insert(0, ("Ver todos", lambda: self.__actions.show_others()))
        return [*parts, self.__links(*links)]

    def __none(self, _is_flat: bool) -> List[ctk.CTkBaseClass]:
        again = ((self.__words.others, lambda: self.__actions.show_others()) if self.__state.has_more
                 else ("Volver a mirar", lambda: self.__actions.search()))
        return [self.__title(self, self.__state.title, Theme.T_BODY[0]), self.__text(self, self.__state.text),
                self.__links(("Buscarlo a mano", lambda: self.__actions.search_by_hand()), again)]

    def __unknown(self, _is_flat: bool) -> List[ctk.CTkBaseClass]:
        return [self.__title(self, self.__state.title, Theme.T_BODY[0]), self.__text(self, self.__state.text),
                self.__plain_button("Volver a probar", "swap"),
                self.__links(("Buscarlo a mano", lambda: self.__actions.search_by_hand()))]

    # ------------------------------------------------------------------
    # Piezas
    # ------------------------------------------------------------------
    @staticmethod
    def __label(parent, text: str, size: int, color, bold: bool = False, lines: int = 1) -> ctk.CTkLabel:
        font = Theme.font(size, bold)
        return ctk.CTkLabel(parent, text=Theme.ellipsize(text, font, CONTENT_W, lines), font=font, text_color=color, justify="left",
                            anchor="w", height=1)

    def __title(self, parent, text: str, size: int, lines: int = 2) -> ctk.CTkLabel:
        return self.__label(parent, text, size, Theme.TXT, True, lines)

    def __text(self, parent, text: str) -> ctk.CTkLabel:
        """Un texto corrido, que envuelve lo que haga falta."""
        return ctk.CTkLabel(parent, text=text, font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_2, justify="left", anchor="w",
                            wraplength=CONTENT_W, height=1)

    def __plain_button(self, text: str, icon: str) -> ctk.CTkButton:
        """El botón de buscar: discreto, porque nadie ha dicho aún que haya algo."""
        return ctk.CTkButton(self, text=f"  {text}", image=media_icon(icon, 16, Theme.TXT), compound="left", width=1, height=BUTTON_H,
                             corner_radius=Metrics.STATUS_BUTTON_RADIUS, font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.CARD,
                             hover_color=Theme.CARD_HOVER, text_color=Theme.TXT, border_width=1, border_color=Theme.LINE,
                             command=lambda: self.__actions.search())

    def __links(self, *links: Tuple[str, Callable[[], None]]) -> ctk.CTkFrame:
        row = ctk.CTkFrame(self, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        font = Theme.font(12, underline=True)
        for column, (text, command) in enumerate(links):
            # Sin esquinas: CTkButton reserva su radio a cada lado del texto, y no quedaría alineado con lo de encima.
            ctk.CTkButton(row, text=text, width=1, height=LINK_H, corner_radius=0, font=font, fg_color=Theme.TRANSPARENT,
                          hover_color=self.__accent.soft, text_color=Theme.TXT_2, border_spacing=0,
                          command=command).grid(row=0, column=column, padx=(14 if column else 0, 0))
        return row

    def __cover(self, parent, item: Counterpart, size: Tuple[int, int], radius: int) -> ctk.CTkLabel:
        image = (load_rounded_image(item.cover_path, size, radius) if item.cover_path is not None
                 else cover_placeholder(size, radius, self.__words.icon))
        label = ctk.CTkLabel(parent, text="", font=Theme.font(*Theme.T_UI), image=self.__marked(image, item.is_adult))
        self.__covers[item.key] = label, size, radius, item.is_adult
        return label

    def __marked(self, image: ctk.CTkImage, is_adult: bool) -> ctk.CTkImage:
        """:return: Una carátula con la señal «+18», si le toca."""
        return marked_cover(image, is_adult, ctk.ScalingTracker.get_widget_scaling(self))

    def __option(self, item: Counterpart) -> ctk.CTkFrame:
        """Una de las obras entre las que hay que elegir."""
        card = ctk.CTkFrame(self, width=CONTENT_W, height=SMALL_COVER[1] + 16, corner_radius=Metrics.STATUS_BUTTON_RADIUS,
                            fg_color=Theme.CARD, border_width=1, border_color=Theme.LINE)
        card.grid_propagate(False)
        card.grid_rowconfigure((0, 1), weight=1)
        cover = self.__cover(card, item, SMALL_COVER, SMALL_RADIUS)
        cover.grid(row=0, column=0, rowspan=2, padx=(8, 11), pady=8)
        room, font = CONTENT_W - SMALL_COVER[0] - 30, Theme.font(Theme.T_UI[0], True)
        title = ctk.CTkLabel(card, text=Theme.ellipsize(item.title, font, room, 2), font=font, text_color=Theme.TXT, justify="left",
                             anchor="w", height=1)
        title.grid(row=0, column=1, sticky="sw")
        detail = ctk.CTkLabel(card, text=Theme.ellipsize(item.detail, Theme.font(12), room, 1), font=Theme.font(12),
                              text_color=Theme.TXT_2, anchor="w", height=1)
        detail.grid(row=1, column=1, sticky="nw", pady=(3, 0))
        for widget in (card, cover, title, detail):
            self.__make_clickable(widget, lambda: self.__actions.choose(item.key))
            # El hover va atado a la tarjeta y a todos sus hijos: los eventos de Tk no burbujean.
            widget.bind("<Enter>", lambda _event: card.configure(fg_color=Theme.CARD_HOVER), add="+")
            widget.bind("<Leave>", lambda _event: card.configure(fg_color=Theme.CARD), add="+")
        return card

    @staticmethod
    def __make_clickable(widget: ctk.CTkBaseClass, command: Callable[[], None]) -> None:
        widget.bind("<Button-1>", lambda _event: command(), add="+")
        widget.configure(cursor="hand2")
