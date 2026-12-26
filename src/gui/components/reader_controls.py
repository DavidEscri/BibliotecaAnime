__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "reader_controls.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Los controles que rodean las páginas de un manga, en sus dos formas.

Dentro de la ventana, una columna a la izquierda y una barra debajo; a pantalla completa, dos
márgenes y un pie. Las dos pintan el mismo ``ReaderView`` y llaman a las mismas ``ReaderActions``:
no saben de obras, de sitios ni del lector.
"""

import tkinter

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

from gui.components.manga_reader import ReaderMode
from gui.components.media_icons import media_icon
from gui.components.seen_bar import SeenBar
from gui.theme import Accent, Metrics, Theme

MODES: Tuple[Tuple[ReaderMode, str, str], ...] = (
    (ReaderMode.STRIP, "Tira", "strip"), (ReaderMode.PAGED, "Página", "page"), (ReaderMode.DOUBLE, "Doble", "spread"))

#: Marcas de la regla de un capítulo que no se cuenta por páginas, y tope si sí.
RULE_STEPS = 40
_CHIP_H = 32
_BLOCK_GAP = 22
_TRACK_H = 22
#: Hueco entre las marcas de la regla, y alto de las que no son la del sitio en que se está.
_RULE_GAP = 4
_RULE_SHARE = 0.58


@dataclass(frozen=True)
class ReaderView:
    """Lo que enseñan los controles en un momento dado. Las frases vienen hechas."""
    title: str
    #: «Capítulo 49», y lo mismo donde solo cabe el número.
    chapter: str
    number: str
    total: int
    volume: str
    #: De dónde sale y quién lo ha traducido.
    source: str
    in_library: bool
    read: int
    mode: ReaderMode
    #: Si viene en tiras pegadas, donde el sitio se dice en %. None mientras no se sabe.
    strips: Optional[bool]
    #: Si además ningún sitio lo tiene en páginas sueltas: entonces no hay otro modo.
    only_strip: bool
    shifted: bool
    size: str
    #: «42 %» o «4 y 5 de 13», y lo que falta: «el 58 %», «8 páginas», «Nada».
    place: str
    left: str
    progress: float
    steps: int
    #: Marca en la que se está, desde 1; 0 si aún no se ve nada.
    step: int
    #: El capítulo de antes y el que viene, o None si no lo hay.
    previous_number: Optional[str]
    next_number: Optional[str]


@dataclass(frozen=True)
class ReaderActions:
    """Lo que se puede pedir desde los controles."""
    back: Callable[[], None]
    step: Callable[[int], None]
    seek: Callable[[float], None]
    set_mode: Callable[[ReaderMode], None]
    change_size: Callable[[int], None]
    toggle_shifted: Callable[[], None]
    previous_chapter: Callable[[], None]
    next_chapter: Callable[[], None]
    help: Callable[[], None]
    toggle_fullscreen: Callable[[], None]


def _icon_button(parent, icon: str, command: Callable[[], None], side: int = Metrics.PLAYER_BUTTON,
                 framed: bool = False) -> ctk.CTkButton:
    return ctk.CTkButton(
        parent, text="", image=media_icon(icon, 24 if framed else 18, Theme.TXT), width=side, height=side, command=command,
        corner_radius=Metrics.RADIUS_CARD if framed else 8, font=Theme.font(*Theme.T_UI), hover_color=Theme.CARD_HOVER,
        fg_color=Theme.CARD if framed else Theme.TRANSPARENT, border_width=1 if framed else 0, border_color=Theme.LINE)


def _outline_button(parent, text: str, command: Callable[[], None], icon: Optional[str] = None, height: int = _CHIP_H,
                    width: int = 1) -> ctk.CTkButton:
    return ctk.CTkButton(
        parent, text=text, image=media_icon(icon, 15, Theme.TXT_2) if icon else None, width=width, height=height, command=command,
        corner_radius=Metrics.RADIUS_CONTROL, font=Theme.font(*Theme.T_UI), fg_color=Theme.CARD, hover_color=Theme.CARD_HOVER,
        text_color=Theme.TXT_2, border_width=1, border_color=Theme.LINE)


def _label(parent, text: str = "", font=None, color=Theme.TXT_2, height: int = 16, **kwargs) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text=text, font=font or Theme.font(12), text_color=color, height=height, **kwargs)


class ProgressTrack(ctk.CTkFrame):
    """Por dónde se va, en una línea o en una regla con una marca por página. Se pulsa y se arrastra."""

    def __init__(self, parent, on_seek: Callable[[float], None], accent: Accent, is_rule: bool = False):
        """
        :param on_seek: Recibe la parte del capítulo a la que ir, de 0 a 1.
        :param is_rule: Con marcas, y más alta la del sitio en el que se está.
        """
        super().__init__(parent, width=1, height=_TRACK_H, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__on_seek = on_seek
        self.__accent = accent
        self.__is_rule = is_rule
        self.__state = (0.0, 1, 0)
        self.grid_columnconfigure(0, weight=1)
        self.__view = tkinter.Canvas(self, height=self._apply_widget_scaling(_TRACK_H), width=1, highlightthickness=0, bd=0,
                                     cursor="hand2", bg=self._apply_appearance_mode(self._detect_color_of_master()))
        self.__view.grid(row=0, column=0, sticky="ew")
        self.__view.bind("<Configure>", lambda _event: self.__draw())
        for sequence in ("<ButtonPress-1>", "<B1-Motion>"):
            self.__view.bind(sequence, self.__on_drag)

    def show(self, progress: float, steps: int, step: int) -> None:
        """
        :param progress: Parte recorrida, de 0 a 1.
        :param steps: Marcas de la regla.
        :param step: En cuál se está, desde 1; 0 si en ninguna.
        """
        state = (progress, max(1, steps), step)
        if state != self.__state:
            self.__state = state
            self.__draw()

    def __on_drag(self, event) -> None:
        self.__on_seek(min(1.0, max(0.0, event.x / max(1, self.__view.winfo_width()))))

    def __draw(self) -> None:
        view, (progress, steps, step) = self.__view, self.__state
        width, height = view.winfo_width(), view.winfo_height()
        if width <= 1:
            return
        view.delete("all")
        done, rest = self._apply_appearance_mode(self.__accent.base), self._apply_appearance_mode(Theme.LINE)
        if not self.__is_rule:
            half = max(1, round(self._apply_widget_scaling(Metrics.PROGRESS_H) / 2))
            top, bottom, x = height // 2 - half, height // 2 + half, round(width * progress)
            view.create_rectangle(0, top, width, bottom, fill=rest, width=0)
            view.create_rectangle(0, top, x, bottom, fill=done, width=0)
            return
        gap = min(self._apply_widget_scaling(_RULE_GAP), width / steps / 3)
        size = (width + gap) / steps
        for index in range(steps):
            top = 0 if index + 1 == step else height * (1 - _RULE_SHARE)
            view.create_rectangle(round(index * size), top, round(index * size + size - gap), height, width=0,
                                  fill=done if index < step else rest)

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self.__view.configure(bg=self._apply_appearance_mode(self._detect_color_of_master()))
        self.__draw()

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__view.configure(height=self._apply_widget_scaling(_TRACK_H))


class ModeChips(ctk.CTkFrame):
    """Tira, página o doble. Si un capítulo solo está en tiras, las otras dos no se pueden pulsar."""

    def __init__(self, parent, on_mode: Callable[[ReaderMode], None], accent: Accent, is_column: bool = False):
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__accent = accent
        self.__state: Optional[tuple] = None
        self.__chips: Dict[ReaderMode, ctk.CTkButton] = {}
        for index, (mode, text, icon) in enumerate(MODES):
            chip = _outline_button(self, text, lambda mode=mode: on_mode(mode), icon)
            chip.configure(text_color_disabled=Theme.TXT_3)
            chip.grid(row=index if is_column else 0, column=0 if is_column else index, sticky="e",
                      padx=(0 if is_column or not index else 7, 0), pady=(8 if is_column and index else 0, 0))
            self.__chips[mode] = chip

    def show(self, mode: ReaderMode, only_strip: bool) -> None:
        if (mode, only_strip) == self.__state:
            return
        self.__state = (mode, only_strip)
        for (each, _text, icon) in MODES:
            is_on, is_off = each is mode, only_strip and each is not ReaderMode.STRIP
            self.__chips[each].configure(
                state="disabled" if is_off else "normal", border_width=0 if is_off else 1, fg_color=self.__accent.soft if is_on else Theme.TRANSPARENT if is_off else Theme.CARD,
                border_color=self.__accent.base if is_on else Theme.LINE, text_color=Theme.TXT if is_on else Theme.TXT_2,
                image=media_icon(icon, 15, Theme.TXT_3 if is_off else Theme.TXT if is_on else Theme.TXT_2))


class ReaderInfo(ctk.CTkFrame):
    """La columna de la izquierda dentro de la ventana, como la del reproductor."""

    def __init__(self, parent, actions: ReaderActions, accent: Accent):
        width = Metrics.PLAYER_INFO_W
        super().__init__(parent, width=width, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__shown: Optional[ReaderView] = None
        self.grid_columnconfigure(0, weight=1)
        Metrics.strut(self, width).grid(row=14, column=0)
        # Lo que sobra de alto empuja «Siguiente capítulo» abajo.
        self.grid_rowconfigure(12, weight=1)

        def _section(row: int, text: str) -> None:
            _label(self, text, Theme.font(*Theme.T_LABEL), Theme.TXT_3, anchor="w").grid(row=row, column=0, sticky="w",
                                                                                        pady=(_BLOCK_GAP, 8))

        _outline_button(self, "Volver a la ficha", actions.back, "arrow_left").grid(row=0, column=0, sticky="w")
        _section(1, "LEYENDO")
        self.__title = _label(self, font=Theme.font(22, True), color=Theme.TXT, anchor="w", justify="left")
        self.__title.grid(row=2, column=0, sticky="w")
        where = ctk.CTkFrame(self, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        where.grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.__chapter = _label(where, font=Theme.font(Theme.T_SUB[0], True), color=Theme.TXT, height=18)
        self.__chapter.grid(row=0, column=0)
        self.__total = _label(where, font=Theme.font(*Theme.T_SUB), height=18)
        self.__total.grid(row=0, column=1)
        self.__source = _label(self, color=Theme.TXT_3, anchor="w")
        self.__source.grid(row=4, column=0, sticky="w", pady=(3, 0))

        _section(5, "MODO")
        self.__modes = ModeChips(self, actions.set_mode, accent)
        self.__modes.grid(row=6, column=0, sticky="w")
        self.__mode_note = _label(self, color=Theme.TXT_3, anchor="w", justify="left", wraplength=width)
        self.__mode_note.grid(row=7, column=0, sticky="w", pady=(8, 0))
        _section(8, "TAMAÑO")
        sizes = ctk.CTkFrame(self, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        sizes.grid(row=9, column=0, sticky="w")
        _outline_button(sizes, "−", lambda: actions.change_size(-1), width=36).grid(row=0, column=0)
        self.__size = _outline_button(sizes, "", lambda: actions.change_size(0), width=112)
        self.__size.grid(row=0, column=1, padx=7)
        _outline_button(sizes, "+", lambda: actions.change_size(1), width=36).grid(row=0, column=2)
        _section(10, "TU PROGRESO")
        self.__seen = SeenBar(self, width, accent)
        self.__seen.grid(row=11, column=0, sticky="w")

        # Los dos en la misma línea: el de seguir manda, y volver atrás está a mano sin competir con él.
        chapters = ctk.CTkFrame(self, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        chapters.grid(row=13, column=0, sticky="ew", pady=(_BLOCK_GAP, 0))
        chapters.grid_columnconfigure(1, weight=1)
        self.__previous = _outline_button(chapters, "", actions.previous_chapter, "chevron_left", 44)
        self.__previous.configure(corner_radius=Metrics.STATUS_BUTTON_RADIUS, font=Theme.font(Theme.T_UI[0], True))
        self.__next = ctk.CTkFrame(chapters, width=1, height=44, corner_radius=Metrics.STATUS_BUTTON_RADIUS, fg_color=accent.base,
                                   cursor="hand2")
        self.__next.grid_columnconfigure(0, weight=1)
        self.__next.grid_rowconfigure(0, weight=1)
        font = Theme.font(Theme.T_UI[0], True)
        _label(self.__next, "Siguiente capítulo", font, accent.ink, 20, anchor="w").grid(row=0, column=0, sticky="w", padx=(16, 0), pady=12)
        self.__next_number = _label(self.__next, font=font, color=accent.ink, height=20)
        self.__next_number.grid(row=0, column=1, padx=(10, 6))
        _label(self.__next, image=media_icon("chevron", 16, accent.ink)).grid(row=0, column=2, padx=(0, 12))
        # Los eventos de Tk no burbujean: el clic va atado a cada pieza.
        for widget in (self.__next, *self.__next.winfo_children()):
            widget.bind("<Button-1>", lambda _event: actions.next_chapter(), add="+")

    def show(self, view: ReaderView) -> None:
        """Pone al día solo lo que ha cambiado."""
        old, self.__shown, width = self.__shown, view, Metrics.PLAYER_INFO_W

        def _changed(*names: str) -> bool:
            return old is None or any(getattr(old, name) != getattr(view, name) for name in names)

        if _changed("title"):
            self.__title.configure(text=Theme.ellipsize(view.title, Theme.font(22, True), width))
        if _changed("chapter", "total", "volume"):
            name_font = Theme.font(Theme.T_SUB[0], True)
            self.__chapter.configure(text=Theme.ellipsize(view.chapter, name_font, width - 130, 1))
            self.__total.configure(text=f" de {view.total}{f' · tomo {view.volume}' if view.volume else ''}")
        if _changed("source", "in_library"):
            source = f"{view.source}{' · en tu biblioteca' if view.in_library else ''}"
            self.__source.configure(text=Theme.ellipsize(source, Theme.font(12), width, 1))
        if _changed("mode", "only_strip"):
            self.__modes.show(view.mode, view.only_strip)
            self.__mode_note.configure(text="Este capítulo viene en tiras largas: solo se puede leer así." if view.only_strip
                                       else "El que elijas vale para todo lo que leas.")
        if _changed("size"):
            self.__size.configure(text=view.size)
        if _changed("read", "total"):
            self.__seen.show(view.read, view.total, f"{view.read} de {view.total}")
        if _changed("previous_number", "next_number"):
            self.__show_chapters(view.previous_number, view.next_number)

    def __show_chapters(self, previous: Optional[str], following: Optional[str]) -> None:
        """Enseña los dos botones o el que haya. Sin siguiente, el anterior ocupa toda la línea y se explica entero."""
        font, width = Theme.font(Theme.T_UI[0], True), Metrics.PLAYER_INFO_W
        if previous is None:
            self.__previous.grid_remove()
        else:
            text = (f"Capítulo anterior · {Theme.ellipsize(previous, font, width - 180, 1)}" if following is None
                    else Theme.ellipsize(previous, font, 80, 1))
            self.__previous.configure(text=f"{text} ")
            self.__previous.grid(row=0, column=0, columnspan=2 if following is None else 1, sticky="ew",
                                 padx=(0, 0 if following is None else 8))
        if following is None:
            self.__next.grid_remove()
        else:
            self.__next_number.configure(text=Theme.ellipsize(following, font, 90, 1))
            self.__next.grid(row=0, column=1, sticky="ew")


class ReaderBar(ctk.CTkFrame):
    """La barra de debajo de las páginas, dentro de la ventana."""

    def __init__(self, parent, actions: ReaderActions, accent: Accent):
        super().__init__(parent, width=1, height=Metrics.PLAYER_BAR_H, corner_radius=0, fg_color=Theme.BG, border_width=1,
                         border_color=Theme.LINE)
        self.grid_columnconfigure(1, weight=1)
        _icon_button(self, "chevron_left", lambda: actions.step(-1)).grid(row=0, column=0, padx=(12, 10), pady=9)
        self.__track = ProgressTrack(self, actions.seek, accent)
        self.__track.grid(row=0, column=1, sticky="ew")
        _icon_button(self, "chevron", lambda: actions.step(1)).grid(row=0, column=2, padx=10)
        self.__place = _label(self, font=Theme.font(Theme.T_UI[0], True), color=Theme.TXT, height=20, width=90)
        self.__place.grid(row=0, column=3)
        _icon_button(self, "keyboard", actions.help).grid(row=0, column=4, padx=(10, 2))
        _icon_button(self, "expand", actions.toggle_fullscreen).grid(row=0, column=5, padx=(0, 12))

    def show(self, view: ReaderView) -> None:
        self.__track.show(view.progress, view.steps, view.step)
        if self.__place.cget("text") != view.place:
            self.__place.configure(text=view.place)


class ReaderMargins:
    """Los controles a pantalla completa: dos márgenes que nunca tapan la página, y el pie.

    No es un widget, sino tres, que coloca quien lo compone.
    """

    def __init__(self, parent, actions: ReaderActions, accent: Accent):
        self.left = self.__margin(parent)
        self.right = self.__margin(parent)
        self.footer = ctk.CTkFrame(parent, width=1, height=Metrics.READER_FOOTER_H, corner_radius=0, fg_color=Theme.PANEL)
        self.__shown: Optional[ReaderView] = None
        self.__data: Dict[str, Tuple[ctk.CTkLabel, ctk.CTkLabel]] = {}
        self.__build_left(actions)
        self.__build_right(actions, accent)
        self.__build_footer(actions, accent)

    @staticmethod
    def __margin(parent) -> ctk.CTkFrame:
        margin = ctk.CTkFrame(parent, width=Metrics.READER_MARGIN_W, height=1, corner_radius=0, fg_color=Theme.CARD_HOVER)
        margin.grid_propagate(False)
        margin.grid_columnconfigure(0, weight=1)
        return margin

    def __build_left(self, actions: ReaderActions) -> None:
        left, pad = self.left, 20
        _outline_button(left, "Ficha", actions.back, "arrow_left", 36).grid(row=0, column=0, sticky="w", padx=pad, pady=(20, 20))
        self.__title = _label(left, font=Theme.font(17, True), color=Theme.TXT, anchor="w", justify="left")
        self.__title.grid(row=1, column=0, sticky="w", padx=pad)
        rows = (("chapter", "Capítulo", Theme.font(40, True), 48), ("volume", "Tomo", Theme.font(15, True), 20),
                ("left", "Te queda", Theme.font(15, True), 20), ("read", "Leídos", Theme.font(15, True), 20))
        for index, (key, text, font, height) in enumerate(rows):
            name = _label(left, text, color=Theme.TXT_3, anchor="w")
            value = _label(left, font=font, color=Theme.TXT, height=height, anchor="w")
            name.grid(row=2 + 2 * index, column=0, sticky="w", padx=pad, pady=(14, 0))
            value.grid(row=3 + 2 * index, column=0, sticky="w", padx=pad)
            self.__data[key] = (name, value)
        left.grid_rowconfigure(10, weight=1)
        _icon_button(left, "chevron_left", lambda: actions.step(-1), Metrics.READER_BIG_BUTTON, True
                     ).grid(row=11, column=0, sticky="w", padx=pad)
        self.__back_text = _label(left, anchor="w")
        self.__back_text.grid(row=12, column=0, sticky="w", padx=pad, pady=(10, 20))

    def __build_right(self, actions: ReaderActions, accent: Accent) -> None:
        right, pad = self.right, 20
        tools = ctk.CTkFrame(right, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        tools.grid(row=0, column=0, sticky="e", padx=pad, pady=(20, 18))
        _icon_button(tools, "keyboard", actions.help).grid(row=0, column=0)
        _icon_button(tools, "shrink", actions.toggle_fullscreen).grid(row=0, column=1, padx=(6, 0))
        self.__modes = ModeChips(right, actions.set_mode, accent, is_column=True)
        self.__modes.grid(row=1, column=0, sticky="e", padx=pad)
        self.__shift = _outline_button(right, "Desplazar una", actions.toggle_shifted)
        self.__source = _label(right, color=Theme.TXT_3, anchor="e", justify="right")
        self.__source.grid(row=3, column=0, sticky="e", padx=pad, pady=(14, 0))
        right.grid_rowconfigure(4, weight=1)
        _icon_button(right, "chevron", lambda: actions.step(1), Metrics.READER_BIG_BUTTON, True
                     ).grid(row=5, column=0, sticky="e", padx=pad)
        self.__next_text = _label(right, anchor="e")
        self.__next_text.grid(row=6, column=0, sticky="e", padx=pad, pady=(10, 20))

    def __build_footer(self, actions: ReaderActions, accent: Accent) -> None:
        footer = self.footer
        footer.grid_columnconfigure(1, weight=1)

        def _chapter_button(command: Callable[[], None], icon: str, side: str) -> ctk.CTkButton:
            return ctk.CTkButton(footer, text="", image=media_icon(icon, 15, Theme.TXT), compound=side, width=1, height=36,
                                 corner_radius=8, font=Theme.font(Theme.T_UI[0], True), command=command,
                                 fg_color=Theme.TRANSPARENT, hover_color=Theme.CARD_HOVER, text_color=Theme.TXT)

        self.__previous_button = _chapter_button(actions.previous_chapter, "chevron_left", "left")
        self.__track = ProgressTrack(footer, actions.seek, accent, is_rule=True)
        self.__track.grid(row=0, column=1, sticky="ew", padx=(20, 20), pady=15)
        self.__place = _label(footer, font=Theme.font(Theme.T_UI[0], True), color=Theme.TXT, height=20, width=100)
        self.__place.grid(row=0, column=2)
        self.__next_button = _chapter_button(actions.next_chapter, "chevron", "right")

    def __set_datum(self, key: str, text: str) -> None:
        """Escribe un dato, o lo quita entero si está vacío."""
        for label in self.__data[key]:
            label.grid() if text else label.grid_remove()
        self.__data[key][1].configure(text=text)

    def show(self, view: ReaderView) -> None:
        """Pone al día solo lo que ha cambiado."""
        old, self.__shown, width = self.__shown, view, Metrics.READER_MARGIN_W - 40

        def _changed(*names: str) -> bool:
            return old is None or any(getattr(old, name) != getattr(view, name) for name in names)

        if _changed("title"):
            self.__title.configure(text=Theme.ellipsize(view.title, Theme.font(17, True), width, 3))
        if _changed("number"):
            # Un «T2 · 5» o un extra con nombre no caben al tamaño de un número.
            font = Theme.font(40, True) if len(view.number) <= 6 else Theme.font(17, True)
            self.__data["chapter"][1].configure(font=font)
            self.__set_datum("chapter", Theme.ellipsize(view.number, font, width, 2))
        if _changed("volume"):
            self.__set_datum("volume", view.volume)
        if _changed("left"):
            self.__set_datum("left", view.left)
        if _changed("read", "total"):
            self.__set_datum("read", f"{view.read} de {view.total}")
        if _changed("mode", "only_strip"):
            self.__modes.show(view.mode, view.only_strip)
            is_strip = view.mode is ReaderMode.STRIP
            self.__back_text.configure(text="Subir" if is_strip else "Retroceder")
            self.__next_text.configure(text="Bajar" if is_strip else "Avanzar")
        if _changed("mode", "shifted"):
            if view.mode is ReaderMode.DOUBLE:
                self.__shift.grid(row=2, column=0, sticky="e", padx=20, pady=(8, 0))
                self.__shift.configure(border_color=Theme.TXT_3 if view.shifted else Theme.LINE,
                                       text_color=Theme.TXT if view.shifted else Theme.TXT_2)
            else:
                self.__shift.grid_remove()
        if _changed("source"):
            self.__source.configure(text=Theme.ellipsize(view.source, Theme.font(12), width, 3))
        self.__track.show(view.progress, view.steps, view.step)
        if _changed("place"):
            self.__place.configure(text=view.place)
        for button, column, name, padx in ((self.__previous_button, 0, "previous_number", (12, 0)),
                                           (self.__next_button, 3, "next_number", (12, 12))):
            if _changed(name):
                number = getattr(view, name)
                if number is None:
                    button.grid_remove()
                else:
                    button.configure(text=f"Capítulo {number}")
                    button.grid(row=0, column=column, padx=padx)

    @property
    def widgets(self) -> List[ctk.CTkFrame]:
        return [self.left, self.right, self.footer]
