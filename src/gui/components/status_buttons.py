__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "status_buttons.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El estado de una obra, sobre la carátula de su ficha: un corazón en la esquina y, al pie, la sección en la que está.

Al pulsar el pie se abre hacia arriba la lista de secciones. Solo pintan y avisan: qué pasa al
elegir una, y cuáles se apagan entre sí, lo decide la ficha, que es quien sabe con qué fila de la
biblioteca trabaja.
"""

import tkinter

from functools import lru_cache
from typing import AbstractSet, Callable, Dict, List, Mapping, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from gui.components.media_icons import media_icon
from gui.components.painted_frame import PaintedFrame
from gui.components.sheet_poster import SheetPoster
from gui.components.status_pill import StatusPill
from gui.theme import ANIME_ACCENT, Accent, ColorToken, Metrics, Theme

#: Secciones de la lista, de arriba abajo. Se excluyen entre sí.
MENU_ORDER: Tuple[LibraryStatus, ...] = (LibraryStatus.WATCHING, LibraryStatus.PENDING, LibraryStatus.FINISHED)
#: Lado de los glifos: el del corazón, el de la sección y el del galón que dice hacia dónde se abre.
_HEART_ICON = 18
_STATUS_ICON = 15
_CHEVRON = 12
#: Hueco entre el glifo del pie y su nombre.
_FOOT_ICON_GAP = 13
#: Separación del galón con el borde derecho del pie.
_CHEVRON_X = 14
#: Cuánto asoma el fondo del pie por encima de él: lo recorta su marco, y así solo se ven redondas las esquinas de abajo.
_FOOT_OVERHANG = 12
#: Dónde empiezan el glifo y el texto de cada opción.
_OPTION_ICON_X = 12
_OPTION_TEXT_X = 40
#: Grosor del aro de lo que tiene el teclado.
_RING = 2
_SUPERSAMPLE = 8

_PRESS_KEYS = ("<space>", "<Return>")
_ARROWS = {"<Up>": -1, "<Left>": -1, "<Down>": 1, "<Right>": 1}


def _take_keys(widget: tkinter.Misc, on_press: Callable[[], None], on_arrow: Callable[[], None],
               on_focus: Callable[[bool], None]) -> None:
    """Hace que a un marco se llegue con el tabulador y se pulse con el teclado.

    Con el ``bind()`` de Tk: el de CustomTkinter ata al lienzo de dentro, al que las teclas no llegan.
    """
    tkinter.Frame.configure(widget, takefocus=1)
    for sequence in _PRESS_KEYS:
        tkinter.Misc.bind(widget, sequence, lambda _event: on_press(), add="+")
    for sequence in _ARROWS:
        tkinter.Misc.bind(widget, sequence, lambda _event: on_arrow(), add="+")
    tkinter.Misc.bind(widget, "<Escape>", lambda _event: widget.winfo_toplevel().focus_set(), add="+")
    tkinter.Misc.bind(widget, "<FocusIn>", lambda _event: on_focus(True), add="+")
    tkinter.Misc.bind(widget, "<FocusOut>", lambda _event: on_focus(False), add="+")


@lru_cache(maxsize=16)
def _rounded_mask(side: int, inset: int, radius: float) -> Image.Image:
    """:return: Máscara de un cuadrado de esquinas redondeadas. Se dibuja una vez: es siempre la misma, y no se toca."""
    big, start = side * _SUPERSAMPLE, inset * _SUPERSAMPLE
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((start, start, big - 1 - start, big - 1 - start), radius=radius * _SUPERSAMPLE, fill=255)
    return mask.resize((side, side), Image.LANCZOS)


class _Heart(ctk.CTkLabel):
    """El botón de favorito.

    Se compone sobre el trozo de carátula que tapa, porque un widget de Tk no puede
    dejar ver la foto por sus esquinas redondeadas.
    """

    def __init__(self, poster: SheetPoster, on_press: Callable[[], None], accent: Accent):
        super().__init__(poster.master, text="", width=Metrics.STATUS_HEART, height=Metrics.STATUS_HEART,
                         font=Theme.font(*Theme.T_UI), cursor="hand2")
        self.__poster = poster
        self.__accent = accent
        self.__is_on = self.__is_hovered = self.__has_focus = False
        self.__side = 0
        #: Trozo de carátula que hay debajo, en claro y en oscuro.
        self.__corner: Tuple[Image.Image, ...] = ()
        self.bind("<Button-1>", lambda _event: on_press(), add="+")
        self.bind("<Enter>", lambda _event: self.__set_hover(True), add="+")
        self.bind("<Leave>", lambda _event: self.__set_hover(False), add="+")
        poster.on_image = self.__on_poster

    def show(self, is_on: bool) -> None:
        self.__is_on = is_on
        self.__paint()

    def set_focus(self, has_focus: bool) -> None:
        self.__has_focus = has_focus
        self.__paint()

    def __set_hover(self, is_hovered: bool) -> None:
        self.__is_hovered = is_hovered
        if not self.__is_on:
            self.__paint()

    def __on_poster(self) -> None:
        """Ha llegado la carátula: lo que asoma por las esquinas ya no es lo de antes."""
        self.__side = 0
        if self.winfo_exists():
            self.__paint()

    def __paint(self) -> None:
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        side = round(Metrics.STATUS_HEART * scale)
        if side != self.__side:
            self.__side, self.__corner = side, self.__poster.corner(side)
        images = [self.__compose(tone, scale) for tone in range(2)]
        self.configure(image=ctk.CTkImage(images[0], images[1], size=(Metrics.STATUS_HEART, Metrics.STATUS_HEART)))

    def __compose(self, tone: int, scale: float) -> Image.Image:
        """:return: El corazón en su cuadrado, sobre la carátula, a tamaño de pantalla."""
        side, radius = self.__side, Metrics.RADIUS_SHEET_POSTER * scale
        ink, background = StatusPill.colors(LibraryStatus.FAVOURITE)
        if not self.__is_on:
            ink, background = Theme.TXT_2, Theme.CARD_HOVER if self.__is_hovered else Theme.CARD
        border = (self.__accent.base, _RING) if self.__has_focus else (Theme.LINE, 0 if self.__is_on else 1)

        image = Image.new("RGBA", (side, side), Theme.BG[tone])
        photo = self.__corner[tone].copy()
        # Esa esquina es también la de la carátula: por fuera de ella no puede asomar la foto.
        photo.paste((0, 0, 0, 0), (side - round(radius), 0, side, round(radius)))
        image.alpha_composite(photo)
        inset = round(border[1] * scale)
        image.paste(border[0][tone], (0, 0), _rounded_mask(side, 0, radius))
        image.paste(background[tone], (0, 0), _rounded_mask(side, inset, radius - inset))

        icon_side = round(_HEART_ICON * scale)
        icon = StatusPill.draw_icon(LibraryStatus.FAVOURITE, icon_side, ink[tone])
        left = (side - icon_side) // 2
        # La punta pesa menos que los lóbulos: centrado de verdad, se ve alto.
        image.alpha_composite(icon, (left, left + round(scale)))
        return image


class _Foot(PaintedFrame):
    """El pie de la carátula: la sección en la que está la obra, o «Marcar como…»."""

    def __init__(self, parent, on_press: Callable[[], None], texts: Mapping[LibraryStatus, str], media: MediaType, accent: Accent):
        self.__texts = texts
        self.__media = media
        self.__accent = accent
        self.__status: Optional[LibraryStatus] = None
        self.__is_hovered = self.__has_focus = self.__is_open = False
        super().__init__(parent, width=Metrics.SHEET_POSTER[0], height=Metrics.STATUS_FOOT_H, corner_radius=0,
                         fg_color=Theme.TRANSPARENT)
        self._canvas.configure(cursor="hand2")
        self.bind("<Button-1>", lambda _event: on_press())
        self.bind("<Enter>", lambda _event: self.__set_hover(True))
        self.bind("<Leave>", lambda _event: self.__set_hover(False))

    def __text(self) -> str:
        """:return: El nombre de la sección, o lo que se ofrece si no está en ninguna."""
        return self.__texts[self.__status] if self.__status is not None else "Marcar como…"

    def show(self, status: Optional[LibraryStatus]) -> None:
        self.__status = status
        self._repaint()

    def set_open(self, is_open: bool) -> None:
        self.__is_open = is_open
        self._repaint()

    def set_focus(self, has_focus: bool) -> None:
        self.__has_focus = has_focus
        self._repaint()

    def __set_hover(self, is_hovered: bool) -> None:
        self.__is_hovered = is_hovered
        if self.__status is None:
            self._repaint()

    def _paint(self, width: int, height: int) -> None:
        status, scaling = self.__status, self._get_widget_scaling()
        if status is not None:
            ink, background = StatusPill.colors(status)
        else:
            ink, background = Theme.TXT, Theme.CARD_HOVER if self.__is_hovered else Theme.CARD
        if self.__has_focus:
            # Arriba no hay esquinas que ver: por fuera del aro, el mismo fondo.
            self._draw_box(0, 0, width, height // 2, 0, background)
        # El aro del teclado tiene que verse entero, así que entonces el fondo no asoma por arriba.
        overhang = 0 if self.__has_focus else self._px(_FOOT_OVERHANG)
        border = round(_RING * scaling) if self.__has_focus else 0 if status is not None else round(scaling)
        self._draw_box(0, -overhang, width, height + overhang, Metrics.RADIUS_SHEET_POSTER * scaling, background, border,
                       self.__accent.base if self.__has_focus else Theme.LINE)
        self.__paint_name(width, height, ink)
        chevron = media_icon("chevron_down" if self.__is_open else "chevron_up", _CHEVRON, ink, 2.6)
        side = round(_CHEVRON * scaling)
        self._draw_image(width - self._px(_CHEVRON_X) - side, (height + 1) // 2 - side // 2, chevron)

    def __paint_name(self, width: int, height: int, ink: ColorToken) -> None:
        """El glifo de la sección y su nombre, centrados."""
        scaling, font = self._get_widget_scaling(), self._font_of(Theme.font(Theme.T_UI[0], True))
        # Sin sección no hay glifo, pero su sitio mide uno.
        icon_width, icon_height = round((_STATUS_ICON + _FOOT_ICON_GAP) * scaling), round(_STATUS_ICON * scaling)
        if self.__status is None:
            icon_width = icon_height = round(scaling)
        line_height = self._line_height(font)
        left = (width + 1) // 2 - (icon_width + self._text_width(font, self.__text())) // 2
        content = max(line_height, icon_height)
        room = max(self._px(Metrics.STATUS_FOOT_H - 8), content)
        top = (height + 1) // 2 - room // 2 + (room - content) // 2
        if self.__status is not None:
            self._draw_image(left, top + (content - icon_height) // 2,
                             StatusPill.icon(self.__status, _STATUS_ICON, ink, _FOOT_ICON_GAP, self.__media))
        self._draw_text(left + icon_width, top + (content - line_height) // 2, self.__text(), font, ink)


class _Menu(tkinter.Canvas):
    """Las secciones, abiertas hacia arriba desde el pie de la carátula.

    Mientras está abierta se queda con el ratón y el teclado de la ventana: pulsar fuera
    solo la cierra. Todo eso se deshace solo al destruirla.
    """

    def __init__(self, foot: _Foot, active: Optional[LibraryStatus], texts: Mapping[LibraryStatus, str], remove_text: str,
                 media: MediaType, on_choose: Callable[[LibraryStatus], None], on_close: Callable[[], None], by_key: bool):
        """
        :param active: Sección en la que está ahora la obra. Si hay una, la última opción es quitarla de ella.
        :param on_choose: Recibe el estado que hay que cambiar. Con el que ya está puesto no se llama.
        :param on_close: Se llama siempre que se cierra, antes que ``on_choose``.
        :param by_key: Si se ha abierto con el teclado: nace con una opción señalada.
        """
        self.__scale = ctk.ScalingTracker.get_widget_scaling(foot)
        self.__tone = 0 if ctk.get_appearance_mode() == "Light" else 1
        self.__row_height = round(Metrics.STATUS_OPTION_H * self.__scale)
        self.__on_choose = on_choose
        self.__on_close = on_close
        #: Texto de cada opción y el estado que cambia; None si es dejarlo como está.
        self.__options: List[Tuple[str, Optional[LibraryStatus]]] = [
            (texts[status], None if status is active else status) for status in MENU_ORDER]
        if active is not None:
            self.__options.append((remove_text, active))
        self.__pointed: Optional[int] = None
        self.__images: List[ImageTk.PhotoImage] = []
        width, height = foot.winfo_width(), self.__row_height * len(self.__options)
        super().__init__(foot.master, width=width, height=height, highlightthickness=0, borderwidth=0,
                         background=Theme.CARD[self.__tone], cursor="hand2")
        self.__draw(width, active, media)

        for sequence, handler in (("<Motion>", self.__on_motion), ("<Leave>", lambda _event: self.__point(None)),
                                  ("<Button-1>", self.__on_click), ("<Escape>", lambda _event: on_close()),
                                  ("<Tab>", self.__on_tab)):
            self.bind(sequence, handler)
        for sequence in _PRESS_KEYS:
            self.bind(sequence, lambda _event: self.__choose(self.__pointed))
        for sequence, step in _ARROWS.items():
            self.bind(sequence, lambda _event, by=step: self.__move(by))

        self.place(x=foot.winfo_x(), y=foot.winfo_y() - height)
        if by_key:
            self.__point(MENU_ORDER.index(active) if active is not None else 0)
        # Tk no deja quedarse con el ratón a una ventana que aún no se ve.
        self.update_idletasks()
        self.grab_set()
        self.focus_set()

    def __draw(self, width: int, active: Optional[LibraryStatus], media: MediaType) -> None:
        side, size = round(_STATUS_ICON * self.__scale), -round(Theme.T_UI[0] * self.__scale)
        for index, (text, _) in enumerate(self.__options):
            top, middle = index * self.__row_height, (index + 0.5) * self.__row_height
            self.create_rectangle(0, top, width, top + self.__row_height, width=0, fill=Theme.CARD[self.__tone], tags=f"row{index}")
            is_removal = index == len(MENU_ORDER)
            if not is_removal:
                status = MENU_ORDER[index]
                icon = StatusPill.draw_icon(status, side, StatusPill.colors(status)[0][self.__tone], media)
                self.__images.append(ImageTk.PhotoImage(icon, master=self))
                self.create_image(round(_OPTION_ICON_X * self.__scale), middle, anchor="w", image=self.__images[-1])
            is_active = not is_removal and MENU_ORDER[index] is active
            self.create_text(round(_OPTION_TEXT_X * self.__scale), middle, anchor="w", text=text,
                             fill=(Theme.TXT_2 if is_removal else Theme.TXT)[self.__tone],
                             font=(Theme.FAMILY, size, "bold" if is_active else "normal"))

    def __index_at(self, event) -> Optional[int]:
        """:return: La opción que hay bajo el ratón, o None si está fuera de la lista."""
        is_inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        return event.y // self.__row_height if is_inside else None

    def __point(self, index: Optional[int]) -> None:
        """Señala una opción, con el ratón o con el teclado."""
        if index == self.__pointed:
            return
        for row, color in ((self.__pointed, Theme.CARD), (index, Theme.CARD_HOVER)):
            if row is not None:
                self.itemconfigure(f"row{row}", fill=color[self.__tone])
        self.__pointed = index

    def __move(self, step: int) -> None:
        if self.__pointed is None:
            self.__point(0 if step > 0 else len(self.__options) - 1)
        else:
            self.__point((self.__pointed + step) % len(self.__options))

    def __on_motion(self, event) -> None:
        self.__point(self.__index_at(event))

    def __on_click(self, event) -> None:
        index = self.__index_at(event)
        if index is None:
            self.__on_close()
        else:
            self.__choose(index)

    def __on_tab(self, _event) -> str:
        self.__on_close()
        return "break"

    def __choose(self, index: Optional[int]) -> None:
        if index is None:
            return
        status = self.__options[index][1]
        self.__on_close()
        if status is not None:
            self.__on_choose(status)


class StatusButtons:
    """El corazón y el pie, colocados sobre la carátula. No es un widget: son hermanos suyos y mueren con ella."""

    def __init__(self, poster: SheetPoster, on_toggle: Callable[[LibraryStatus], None], sections: Mapping[LibraryStatus, str],
                 active: AbstractSet[LibraryStatus] = frozenset(), texts: Optional[Mapping[LibraryStatus, str]] = None,
                 media: MediaType = MediaType.ANIME, accent: Accent = ANIME_ACCENT):
        """
        :param poster: La carátula, ya colocada en la celda 0, 0 de la cabecera de la ficha.
        :param on_toggle: Recibe el estado que hay que cambiar, esté encendido o apagado.
        :param sections: Nombre de la sección de cada estado, para «Quitar de …».
        :param active: Estados encendidos al abrir la ficha.
        :param texts: Nombre de cada estado; por defecto, los del anime.
        :param media: Medio de la obra, del que depende el glifo.
        :param accent: Acento del medio, para el aro del teclado.
        """
        self.__on_toggle = on_toggle
        self.__sections = sections
        self.__texts: Dict[LibraryStatus, str] = dict(texts or {status: StatusPill.text(status) for status in LibraryStatus})
        self.__media = media
        self.__active: Optional[AbstractSet[LibraryStatus]] = None
        self.__menu: Optional[_Menu] = None
        #: Quién tenía el teclado al abrir la lista.
        self.__focus_before: Optional[tkinter.Misc] = None

        press_heart = lambda: on_toggle(LibraryStatus.FAVOURITE)
        self.__heart = _Heart(poster, press_heart, accent)
        self.__heart.grid(row=0, column=0, sticky="ne")
        self.__foot = _Foot(poster.master, self.__open, self.__texts, media, accent)
        self.__foot.grid(row=0, column=0, sticky="nw", pady=(Metrics.SHEET_ART_H - Metrics.STATUS_FOOT_H, 0))
        _take_keys(self.__heart, press_heart, lambda: tkinter.Misc.focus_set(self.__foot), self.__heart.set_focus)
        _take_keys(self.__foot, lambda: self.__open(by_key=True), lambda: tkinter.Misc.focus_set(self.__heart), self.__foot.set_focus)
        self.show(active)

    def show(self, active: AbstractSet[LibraryStatus]) -> None:
        """Enciende los estados dados y apaga los demás. Si la lista está abierta y dice otra cosa, la cierra."""
        if not self.__foot.winfo_exists() or active == self.__active:
            return
        self.__close()
        self.__active = frozenset(active)
        self.__heart.show(LibraryStatus.FAVOURITE in active)
        self.__foot.show(self.__section())

    def __section(self) -> Optional[LibraryStatus]:
        """:return: La sección en la que está la obra, aparte de favoritos."""
        return next((status for status in MENU_ORDER if status in self.__active), None)

    def __open(self, by_key: bool = False) -> None:
        if self.__menu is not None:
            return
        active = self.__section()
        self.__focus_before = self.__foot if by_key else self.__foot.focus_lastfor()
        self.__foot.set_open(True)
        remove_text = f"Quitar de {self.__sections[active]}" if active is not None else ""
        self.__menu = _Menu(self.__foot, active, self.__texts, remove_text, self.__media, self.__on_toggle, self.__close, by_key)

    def __close(self) -> None:
        """Cierra la lista y le devuelve el teclado a quien lo tenía."""
        if self.__menu is None:
            return
        self.__menu.destroy()
        self.__menu = None
        self.__foot.set_open(False)
        before = self.__focus_before
        (before if before is not None and before.winfo_exists() else self.__foot.winfo_toplevel()).focus_set()
