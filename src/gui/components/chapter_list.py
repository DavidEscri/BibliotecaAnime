__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "chapter_list.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La lista de capítulos de una ficha, entera: da igual que sean diez o mil.

Con widgets, una de mil tardaría unos 25 segundos. Aquí es un solo lienzo que dibuja las
filas que se ven y las reaprovecha al moverse. Se parecen a las de episodios: nombre, una
línea de estado y el interruptor.

Una lista de mil filas mide más de 50 000 píxeles, y una ventana de Windows no pasa de
32 767. Por eso el lienzo no mide lo que la lista, sino lo que cabe, y ``_PageScroll`` une
su desplazamiento con el de la página: para quien la usa es una sola página muy larga.
"""

import tkinter

from bisect import bisect_right
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple, Union

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from gui.animation import HOVER_MS, SWITCH_MS, animator, cascade_delay, mix
from gui.theme import ANIME_ACCENT, Accent, ColorToken, Metrics, Theme

#: Medidas de una fila, a escala 1.
ROW_H = Metrics.EPISODE_ROW_H
GAP_H = 44
ROW_PAD_X = 14
ROW_GAP = 16
LABEL_W = 108
SWITCH_SIZE = (36, 20)
SWITCH_GAP = 9
ROW_RADIUS = 8
#: Alto mínimo del lienzo, por baja que sea la ventana.
MIN_H = 4 * ROW_H
#: Lo que avanza la lista con cada muesca de la rueda, y lo que avanza la página, que es lo de siempre.
LIST_STEP = 2 * ROW_H
PAGE_STEP = 20
#: Aire entre el final de la lista y el de la ventana, y entre el borde de arriba y lo que se queda a la vista.
BOTTOM_GAP = 24
TOP_GAP = 12

_SUPERSAMPLE = 4
#: En cuántos pasos se enciende el fondo de una fila y se desliza un interruptor. Cada uno es una imagen, que se dibuja una vez.
_HOVER_LEVELS = 8
_SWITCH_LEVELS = 10


@dataclass(frozen=True)
class ChapterRow:
    """Un capítulo, tal y como se lee en la lista."""

    key: str
    label: str
    note: str = ""
    #: Si la línea de estado va en el acento: lo nuevo y por donde toca seguir.
    is_note_strong: bool = False
    is_read: bool = False


@dataclass(frozen=True)
class GapRow:
    """Un aviso entre dos capítulos: los que faltan."""

    text: str


Row = Union[ChapterRow, GapRow]


@dataclass
class _Slot:
    """Los dibujos de una fila, que se reaprovechan para otra al desplazarse."""

    index: int
    back: int
    label: int
    note: int
    switch: int
    caption: int
    line: int


class ChapterList(ctk.CTkFrame):
    """La lista. No sabe de bibliotecas ni de sitios: recibe filas y avisa de lo que se pulsa.

    La vista la coloca con ``sticky="ew"`` y llama a ``activate()`` cuando se ve y a
    ``deactivate()`` cuando otra pestaña la tapa.
    """

    #: Espera antes de redibujar tras un cambio de ancho.
    RELAYOUT_DELAY_MS: int = 60

    def __init__(self, parent, page: ctk.CTkScrollableFrame, pinned: tkinter.Misc,
                 on_open: Callable[[str], None], on_toggle: Callable[[str, bool], None],
                 width: int, accent: Accent = ANIME_ACCENT, **kwargs):
        """
        :param page: Página desplazable en la que está la lista, que tiene que acabar en ella.
        :param pinned: Widget que se queda arriba, a la vista, mientras se recorre la lista.
        :param on_open: Recibe la clave del capítulo al pulsar su fila.
        :param on_toggle: Recibe la clave y si pasa a estar leído, al mover su interruptor.
        :param width: Ancho disponible, a escala 1, para no dibujar dos veces al nacer.
        :param accent: Acento del medio al que pertenece.
        """
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
        self.__pinned = pinned
        self.__page = page
        self.__on_open = on_open
        self.__on_toggle = on_toggle
        self.__accent = accent
        self.__rows: List[Row] = []
        #: Dónde empieza cada fila, en píxeles, y al final dónde acaba la última.
        self.__tops: List[int] = [0]
        self.__offset = 0
        self.__slots: List[_Slot] = []
        self.__images: Dict[str, ImageTk.PhotoImage] = {}
        #: El fondo de una fila bajo el ratón, sin pasar a Tk, para sacar de él los pasos intermedios.
        self.__hover_plate: Optional[Image.Image] = None
        #: Lo que está a medio cambiar, de 0 a 1: el fondo de una fila, por su índice, y el interruptor de un capítulo, por su clave.
        self.__lit: Dict[int, float] = {}
        self.__switching: Dict[str, float] = {}
        #: El capítulo cuyo interruptor se ha pulsado: los demás se mueven detrás de él.
        self.__toggled: Optional[str] = None
        self.__hovered: Optional[int] = None
        #: Fila elegida con el teclado, y clave de la que se quiere destacar.
        self.__cursor: Optional[int] = None
        self.__current: Optional[str] = None
        self.__relayout_job: Optional[str] = None
        self.__drawn_width = 0
        self.__switch_x = 0

        self.grid_columnconfigure(0, weight=1)
        self.__notice: Optional[ctk.CTkFrame] = None
        self.__canvas = tkinter.Canvas(self, highlightthickness=0, borderwidth=0, width=1, height=1,
                                       yscrollincrement=1, takefocus=1)
        self.__canvas.grid(row=1, column=0, sticky="ew")
        for sequence, handler in (
                ("<Configure>", self.__on_configure), ("<Enter>", self.__on_motion), ("<Motion>", self.__on_motion),
                ("<Leave>", lambda _event: self.__set_hover(None)), ("<Button-1>", self.__on_click),
                ("<Up>", lambda _event: self.__move_cursor(-1)), ("<Down>", lambda _event: self.__move_cursor(1)),
                ("<Prior>", lambda _event: self.__scroll.move(-self.viewport)),
                ("<Next>", lambda _event: self.__scroll.move(self.viewport)),
                ("<Home>", lambda _event: self.__scroll.go_to(0)),
                ("<End>", lambda _event: self.__scroll.go_to(self.__scroll.length)),
                ("<Return>", lambda _event: self.__on_key(self.__open_row)),
                ("<space>", lambda _event: self.__on_key(self.__toggle_row))):
            self.__canvas.bind(sequence, handler)
        self.__scroll = _PageScroll(page, self)
        self.__prepare(self.__px(width))

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def set_rows(self, rows: Sequence[Row], to_top: bool = False) -> None:
        """Cambia las filas. Lo que se está mirando no se mueve, aunque lleguen capítulos por encima.

        :param to_top: Vuelve al principio de la lista: para cuando cambia el orden entero.
        """
        rows = list(rows)
        if rows == self.__rows:
            return
        anchor = None if to_top or not self.__offset else self.__anchor()
        moved = self.__switches_to_move(rows)
        self.__rows = rows
        self.__lit.clear()
        self.__hovered = self.__cursor = None
        self.__measure()
        offset = 0
        if anchor is not None:
            index = self.__index_of(anchor[0])
            offset = self.__tops[index] + anchor[1] if index is not None else self.__offset
        self.__fit_height()
        self.__offset = min(max(0, offset), self.max_offset)
        self.__paint(everything=True)
        self.__scroll.refresh()
        self.__move_switches(moved)

    def has_key(self, key: str) -> bool:
        return self.__index_of(key) is not None

    def show_key(self, key: str) -> bool:
        """Destaca un capítulo y desplaza la página hasta él, solo si no estaba ya a la vista.

        :return: False si no está en la lista.
        """
        index = self.__index_of(key)
        if index is None:
            return False
        self.__current = key
        self.__paint(everything=True)
        self.__page.update_idletasks()
        self.__fit_height()
        self.__scroll.reveal(self.__tops[index], self.__tops[index + 1], centered=True)
        return True

    def show_notice(self, text: str, action_text: str = "", on_action: Optional[Callable[[], None]] = None) -> None:
        """Pone un aviso encima de la lista, con un enlace si hace falta. Sustituye al que hubiera."""
        self.hide_notice()
        colors = (Theme.FIN_TXT, Theme.FIN_BG) if on_action is not None else (Theme.TXT_2, Theme.CARD)
        self.__notice = ctk.CTkFrame(self, height=1, corner_radius=ROW_RADIUS, fg_color=colors[1])
        self.__notice.grid(row=0, column=0, sticky="ew", pady=(4, 6))
        ctk.CTkLabel(self.__notice, text=text, font=Theme.font(Theme.T_UI[0], True), text_color=colors[0], height=20
                     ).grid(row=0, column=0, padx=(ROW_PAD_X, 0), pady=9)
        if on_action is not None:
            ctk.CTkButton(self.__notice, text=action_text, width=1, height=24, corner_radius=Metrics.RADIUS_CONTROL,
                          font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.TRANSPARENT, hover_color=Theme.CARD_HOVER,
                          text_color=colors[0], border_width=1, border_color=colors[0], command=on_action
                          ).grid(row=0, column=1, padx=(12, 0), pady=7)
        self.after_idle(self.refit)

    def hide_notice(self) -> None:
        if self.__notice is not None:
            self.__notice.destroy()
            self.__notice = None
            # Un marco de Tk que se queda sin una fila no encoge solo si no hay nada más que lo pida.
            self.after_idle(self.refit)

    def activate(self) -> None:
        """La lista se ve: une su desplazamiento al de la página."""
        self.__scroll.attach()
        self.refit()

    def deactivate(self) -> None:
        """La lista se tapa: la página vuelve a desplazarse como siempre."""
        self.__scroll.detach()

    def focus_rows(self) -> None:
        """Le da el teclado a la lista: flechas, Entrar para leer y Espacio para marcar."""
        self.__canvas.focus_set()

    def destroy(self) -> None:
        self.__scroll.detach()
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
            self.__relayout_job = None
        self.__images.clear()
        super().destroy()

    # ------------------------------------------------------------------
    # Lo que necesita el desplazamiento
    # ------------------------------------------------------------------
    @property
    def offset(self) -> int:
        """:return: Píxeles de lista que quedan por encima del lienzo."""
        return self.__offset

    @property
    def viewport(self) -> int:
        """:return: Alto del lienzo, en píxeles."""
        return int(self.__canvas.cget("height"))

    @property
    def max_offset(self) -> int:
        return max(0, self.__tops[-1] - self.viewport)

    @property
    def top_in_window(self) -> int:
        """:return: Dónde empieza el lienzo, en píxeles de la pantalla."""
        return self.__canvas.winfo_rooty()

    def set_offset(self, offset: int) -> None:
        offset = min(max(0, offset), self.max_offset)
        if offset != self.__offset:
            self.__offset = offset
            self.__paint()

    def follow_pointer(self) -> None:
        """Resalta la fila que ha quedado debajo del ratón tras desplazarse."""
        x = self.__canvas.winfo_pointerx() - self.__canvas.winfo_rootx()
        y = self.__canvas.winfo_pointery() - self.__canvas.winfo_rooty()
        inside = 0 <= x < self.__canvas.winfo_width() and 0 <= y < self.viewport
        self.__set_hover(self.__chapter_at(y) if inside else None)

    # ------------------------------------------------------------------
    # Escala, tema y tamaño
    # ------------------------------------------------------------------
    def __px(self, logical: float) -> int:
        """:return: Una medida a escala 1, en píxeles de pantalla."""
        return round(logical * self._get_widget_scaling())

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__redraw()

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self.__redraw()

    def __redraw(self) -> None:
        # Los avisos de CustomTkinter pueden llegar mientras se construye la clase base.
        if getattr(self, "_ChapterList__scroll", None) is not None and self.__drawn_width:
            self.__prepare(self.__drawn_width)

    def __on_configure(self, event) -> None:
        if abs(event.width - self.__drawn_width) <= 1:
            return
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
        self.__relayout_job = self.after(self.RELAYOUT_DELAY_MS, self.__relayout)

    def __relayout(self) -> None:
        self.__relayout_job = None
        if self.winfo_exists():
            self.__prepare(self.__canvas.winfo_width())
            self.refit()

    def refit(self) -> None:
        """Vuelve a ajustar el alto del lienzo al de la ventana."""
        if self.winfo_exists():
            self.__page.update_idletasks()
            self.__fit_height()
            self.set_offset(self.__offset)
            self.__paint()
            self.__scroll.refresh()

    def __measure(self) -> None:
        """Calcula dónde empieza cada fila."""
        row_h, gap_h = self.__px(ROW_H), self.__px(GAP_H)
        tops, y = [0], 0
        for row in self.__rows:
            y += row_h if isinstance(row, ChapterRow) else gap_h
            tops.append(y)
        self.__tops = tops

    def __fit_height(self) -> None:
        """Da al lienzo el alto de la lista o, si no cabe, el que deja la ventana con lo de arriba a la vista."""
        above = self.top_in_window - self.__pinned.winfo_rooty() if self.__canvas.winfo_ismapped() else self.__px(52)
        available = self.__page._parent_canvas.winfo_height() - max(0, above) - self.__px(TOP_GAP + BOTTOM_GAP)
        height = max(1, min(self.__tops[-1], max(self.__px(MIN_H), available)))
        if height != self.viewport:
            self.__canvas.configure(height=height)

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def __tone(self, token: ColorToken) -> str:
        """:return: El color de un par para el tema en uso."""
        return self._apply_appearance_mode(token)

    def __font(self, *role) -> tuple:
        """:return: Una fuente de Theme a la escala de la pantalla."""
        return Theme.font(*role).create_scaled_tuple(self._get_widget_scaling())

    def __prepare(self, width: int) -> None:
        """Rehace lo que depende del ancho, la escala o el tema: imágenes, medidas y filas."""
        anchor = self.__anchor() if self.__offset else None
        self.__drawn_width = width
        self.__canvas.delete("all")
        self.__slots.clear()
        self.__canvas.configure(bg=self.__tone(Theme.BG))
        caption_w = Theme.font(*Theme.T_UI).measure("Leído")
        self.__switch_x = width - self.__px(ROW_PAD_X + caption_w + SWITCH_GAP + SWITCH_SIZE[0])
        size = (width, self.__px(ROW_H) - 1)
        self.__hover_plate = self.__plate(size, Theme.CARD_HOVER)
        self.__images = {
            f"hover{_HOVER_LEVELS}": self.__photo(self.__hover_plate),
            "current":               self.__photo(self.__plate(size, Theme.CARD)),
        }
        self.__measure()
        if anchor is not None:
            self.__offset = min(self.__tops[self.__index_of(anchor[0]) or 0] + anchor[1], self.max_offset)
        self.__paint(everything=True)

    def __photo(self, image: Image.Image) -> ImageTk.PhotoImage:
        return ImageTk.PhotoImage(image, master=self.__canvas)

    def __plate(self, size: Tuple[int, int], fill: ColorToken) -> Image.Image:
        """El fondo de una fila resaltada, con las esquinas redondeadas y suaves."""
        big = (size[0] * _SUPERSAMPLE, size[1] * _SUPERSAMPLE)
        image = Image.new("RGBA", big, (0, 0, 0, 0))
        ImageDraw.Draw(image).rounded_rectangle((0, 0, big[0] - 1, big[1] - 1),
                                                radius=self.__px(ROW_RADIUS) * _SUPERSAMPLE, fill=self.__tone(fill))
        return image.resize(size, Image.LANCZOS)

    def __hover_image(self, level: float) -> ImageTk.PhotoImage:
        """:return: El fondo de una fila encendido hasta un punto, de 0 a 1."""
        step = round(level * _HOVER_LEVELS)
        key = f"hover{step}"
        if key not in self.__images:
            faded = self.__hover_plate.copy()
            faded.putalpha(faded.getchannel("A").point(lambda alpha: alpha * step // _HOVER_LEVELS))
            self.__images[key] = self.__photo(faded)
        return self.__images[key]

    def __switch_image(self, position: float) -> ImageTk.PhotoImage:
        """:return: El interruptor con el botón en un punto, de 0, apagado, a 1."""
        step = round(position * _SWITCH_LEVELS)
        key = f"switch{step}"
        if key not in self.__images:
            self.__images[key] = self.__photo(self.__switch(step / _SWITCH_LEVELS))
        return self.__images[key]

    def __switch(self, position: float) -> Image.Image:
        """El interruptor, como el de las filas de episodios, con el botón entre 0, apagado, y 1."""
        width, height = (self.__px(side) * _SUPERSAMPLE for side in SWITCH_SIZE)
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2,
                               fill=mix(self.__tone(Theme.LINE), self.__tone(self.__accent.base), position))
        margin = self.__px(3) * _SUPERSAMPLE
        side = height - 2 * margin
        left = margin + (width - 2 * margin - side) * position
        draw.ellipse((left, margin, left + side, margin + side),
                     fill=mix(self.__tone(Theme.TXT_3), self.__tone(self.__accent.ink), position))
        return image.resize((width // _SUPERSAMPLE, height // _SUPERSAMPLE), Image.LANCZOS)

    def __new_slot(self) -> _Slot:
        canvas = self.__canvas
        ui, strong = self.__font(*Theme.T_UI), self.__font(Theme.T_UI[0], True)
        return _Slot(
            index=-1,
            back=canvas.create_image(0, 0, anchor="nw", state="hidden"),
            label=canvas.create_text(0, 0, anchor="w", font=strong),
            note=canvas.create_text(0, 0, anchor="w", font=ui),
            switch=canvas.create_image(0, 0, anchor="w"),
            caption=canvas.create_text(0, 0, anchor="w", text="Leído", font=ui, fill=self.__tone(Theme.TXT_3)),
            line=canvas.create_line(0, 0, 0, 0, fill=self.__tone(Theme.LINE_SOFT))
        )

    def __paint(self, everything: bool = False) -> None:
        """Coloca el lienzo en su sitio y dibuja las filas que acaban de entrar.

        :param everything: Redibuja también las que ya estaban.
        """
        canvas = self.__canvas
        canvas.configure(scrollregion=(0, 0, self.__drawn_width, max(1, self.__tops[-1])))
        canvas.yview_scroll(self.__offset - round(canvas.canvasy(0)), "units")

        first = max(0, bisect_right(self.__tops, self.__offset) - 1)
        last = min(len(self.__rows), bisect_right(self.__tops, self.__offset + self.viewport) + 1)
        needed = last - first
        while len(self.__slots) < needed:
            self.__slots.append(self.__new_slot())
            everything = True
        # Cada fila tiene siempre el mismo hueco, así que al moverse solo se redibujan las nuevas.
        shown = {index % len(self.__slots): index for index in range(first, last)} if self.__slots else {}
        for number, slot in enumerate(self.__slots):
            index = shown.get(number, -1)
            if index != slot.index or everything:
                slot.index = index
                self.__draw_slot(slot)

    def __draw_slot(self, slot: _Slot) -> None:
        canvas, items = self.__canvas, (slot.label, slot.note, slot.switch, slot.caption, slot.line)
        if slot.index < 0:
            for item in (*items, slot.back):
                canvas.itemconfigure(item, state="hidden")
            return
        row = self.__rows[slot.index]
        top, bottom = self.__tops[slot.index], self.__tops[slot.index + 1]
        middle, pad = (top + bottom) // 2, self.__px(ROW_PAD_X)
        canvas.coords(slot.line, 0, bottom - 1, self.__drawn_width, bottom - 1)
        canvas.itemconfigure(slot.line, state="normal" if slot.index < len(self.__rows) - 1 else "hidden")
        if isinstance(row, GapRow):
            for item in (slot.label, slot.switch, slot.caption, slot.back):
                canvas.itemconfigure(item, state="hidden")
            canvas.coords(slot.note, pad, middle)
            canvas.itemconfigure(slot.note, text=row.text, font=self.__font(*Theme.T_UI), fill=self.__tone(Theme.WARN),
                                 state="normal")
            return

        is_current = row.key == self.__current
        label_font = Theme.font(Theme.T_UI[0], True)
        room = Metrics.to_logical(self, self.__switch_x) - ROW_PAD_X - ROW_GAP
        label = Theme.ellipsize(row.label, label_font, max(LABEL_W, room // 2), 1)
        note_x = ROW_PAD_X + max(LABEL_W, label_font.measure(label)) + ROW_GAP
        note_font = Theme.font(Theme.T_UI[0], row.is_note_strong)
        note = Theme.ellipsize(row.note, note_font, max(40, room - note_x), 1)
        canvas.coords(slot.label, pad, middle)
        canvas.itemconfigure(slot.label, text=label, state="normal",
                             fill=self.__tone(self.__accent.base if is_current else Theme.TXT))
        canvas.coords(slot.note, self.__px(note_x), middle)
        canvas.itemconfigure(slot.note, text=note, state="normal", font=self.__font(Theme.T_UI[0], row.is_note_strong),
                             fill=self.__tone(self.__accent.base if row.is_note_strong else Theme.TXT_3))
        canvas.coords(slot.switch, self.__switch_x, middle)
        canvas.itemconfigure(slot.switch, image=self.__switch_image(self.__switching.get(row.key, float(row.is_read))), state="normal")
        canvas.coords(slot.caption, self.__switch_x + self.__px(SWITCH_SIZE[0] + SWITCH_GAP), middle)
        canvas.itemconfigure(slot.caption, state="normal")
        canvas.coords(slot.back, 0, top)
        self.__paint_back(slot)

    def __paint_back(self, slot: _Slot) -> None:
        """El fondo de una fila: destacada, bajo el ratón o elegida con el teclado, o ninguno."""
        row = self.__rows[slot.index]
        name = ("" if isinstance(row, GapRow) else "hover" if slot.index in (self.__hovered, self.__cursor)
                else "current" if row.key == self.__current else "")
        # La destacada ya tiene fondo: pasa de uno a otro sin apagarse entre medias.
        level = self.__lit.get(slot.index) if isinstance(row, ChapterRow) and row.key != self.__current else None
        if name == "current":
            self.__canvas.itemconfigure(slot.back, image=self.__images[name], state="normal")
        elif name or level:
            self.__canvas.itemconfigure(slot.back, image=self.__hover_image(1.0 if level is None else level), state="normal")
        else:
            self.__canvas.itemconfigure(slot.back, state="hidden")

    # ------------------------------------------------------------------
    # Qué fila es cuál
    # ------------------------------------------------------------------
    def __index_of(self, key: str) -> Optional[int]:
        return next((index for index, row in enumerate(self.__rows)
                     if isinstance(row, ChapterRow) and row.key == key), None)

    def __anchor(self) -> Optional[Tuple[str, int]]:
        """:return: El primer capítulo a la vista y lo que le falta por arriba, para volver a él aunque cambie la lista."""
        first = max(0, bisect_right(self.__tops, self.__offset) - 1)
        for index in range(first, len(self.__rows)):
            row = self.__rows[index]
            if isinstance(row, ChapterRow):
                return row.key, self.__offset - self.__tops[index]
        return None

    def __chapter_at(self, y: int) -> Optional[int]:
        """:return: Índice del capítulo que hay a esa altura del lienzo, o None si no hay o es un aviso."""
        index = bisect_right(self.__tops, y + self.__offset) - 1
        return index if 0 <= index < len(self.__rows) and isinstance(self.__rows[index], ChapterRow) else None

    # ------------------------------------------------------------------
    # Ratón y teclado
    # ------------------------------------------------------------------
    def __on_motion(self, event) -> None:
        self.__set_hover(self.__chapter_at(event.y))

    def __set_hover(self, index: Optional[int]) -> None:
        if index == self.__hovered:
            return
        previous, self.__hovered = self.__hovered, index
        self.__canvas.configure(cursor="hand2" if index is not None else "")
        self.__fade_back(previous, 0.0)
        self.__fade_back(index, 1.0)

    def __fade_back(self, index: Optional[int], end: float) -> None:
        """Enciende o apaga poco a poco el fondo de una fila."""
        if index is None:
            return
        start = self.__lit.get(index, 1.0 - end)

        def _step(t: float) -> None:
            if t < 1:
                self.__lit[index] = start + (end - start) * t
            else:
                self.__lit.pop(index, None)
            self.__repaint_backs(index)

        self.__lit[index] = start
        animator.run(self, f"back{index}", HOVER_MS, _step)

    def __repaint_backs(self, *indexes: Optional[int]) -> None:
        for slot in self.__slots:
            if slot.index >= 0 and slot.index in indexes:
                self.__paint_back(slot)

    def __on_click(self, event) -> None:
        self.focus_rows()
        index = self.__chapter_at(event.y)
        if index is None:
            return
        previous, self.__cursor = self.__cursor, None
        self.__repaint_backs(previous)
        # La zona del interruptor llega hasta el borde: apuntar cerca y abrir el capítulo sería lo peor.
        if event.x >= self.__switch_x - self.__px(SWITCH_GAP):
            self.__toggle_row(index)
        else:
            self.__open_row(index)

    def __open_row(self, index: int) -> None:
        self.__on_open(self.__rows[index].key)

    def __toggle_row(self, index: int) -> None:
        row = self.__rows[index]
        self.__toggled = row.key
        self.__on_toggle(row.key, not row.is_read)
        self.__toggled = None

    def __switches_to_move(self, rows: Sequence[Row]) -> List[str]:
        """Prepara los interruptores a la vista que cambian con unas filas nuevas, para que sigan donde estaban.

        :return: Sus claves, desde el más cercano al que se ha pulsado.
        """
        shown = {self.__rows[slot.index].key: slot.index for slot in self.__slots
                 if slot.index >= 0 and isinstance(self.__rows[slot.index], ChapterRow)}
        read = {row.key: row.is_read for row in rows if isinstance(row, ChapterRow) and row.key in shown}
        moved = [key for key, index in shown.items() if key in read and read[key] != self.__rows[index].is_read]
        for key in moved:
            self.__switching.setdefault(key, float(not read[key]))
        origin = shown.get(self.__toggled, min(shown.values(), default=0))
        return sorted(moved, key=lambda key: abs(shown[key] - origin))

    def __move_switches(self, keys: Sequence[str]) -> None:
        """Lleva esos interruptores a su sitio, uno detrás de otro."""
        read = {row.key: row.is_read for row in self.__rows if isinstance(row, ChapterRow) and row.key in keys}
        for position, key in enumerate(keys):
            self.__move_switch(key, float(read[key]), cascade_delay(position, len(keys)))

    def __move_switch(self, key: str, end: float, delay_ms: float) -> None:
        start = self.__switching[key]

        def _step(t: float) -> None:
            if t < 1:
                self.__switching[key] = start + (end - start) * t
            else:
                self.__switching.pop(key, None)
            for slot in self.__slots:
                if slot.index >= 0 and isinstance(self.__rows[slot.index], ChapterRow) and self.__rows[slot.index].key == key:
                    self.__canvas.itemconfigure(slot.switch, image=self.__switch_image(self.__switching.get(key, end)))

        animator.run(self, f"switch{key}", SWITCH_MS, _step, delay_ms)

    def __on_key(self, action: Callable[[int], None]) -> str:
        if self.__cursor is not None:
            cursor = self.__cursor
            action(cursor)
            # Marcar cambia las filas y olvida la elegida, pero no su sitio.
            if self.winfo_exists() and cursor < len(self.__rows):
                self.__cursor = cursor
                self.__repaint_backs(cursor)
        return "break"

    def __move_cursor(self, step: int) -> str:
        """Elige la fila siguiente o la anterior, saltándose los avisos; la primera vez, la destacada o la primera a la vista."""
        previous = self.__cursor
        if previous is None:
            current = self.__index_of(self.__current) if self.__current is not None else None
            index = current if current is not None else max(0, bisect_right(self.__tops, self.__offset) - 1)
        else:
            index = previous + step
        while 0 <= index < len(self.__rows) and not isinstance(self.__rows[index], ChapterRow):
            index += step
        if 0 <= index < len(self.__rows):
            self.__cursor = index
            self.__repaint_backs(previous, index)
            self.__scroll.reveal(self.__tops[index], self.__tops[index + 1])
        return "break"


class _PageScroll:
    """Une el desplazamiento de la página con el de la lista del final.

    Hacia abajo se mueve primero la página y, cuando no da más, la lista; hacia arriba, al
    revés. La barra de la página mide las dos cosas juntas. Mientras la lista está
    empezada, la página se queda abajo del todo.
    """

    def __init__(self, page: ctk.CTkScrollableFrame, chapters: ChapterList):
        self.__page = page
        self.__view: tkinter.Canvas = page._parent_canvas
        self.__bar: ctk.CTkScrollbar = page._scrollbar
        self.__list = chapters
        self.__window = page.winfo_toplevel()
        self.__is_attached = False
        self.__is_pinning = False
        #: Lo que había antes, para devolverlo, y los comandos de Tcl propios, para borrarlos: la página vive toda la sesión.
        self.__previous: Tuple[str, Optional[Callable]] = ("", None)
        self.__commands: Dict[str, str] = {}
        self.__tag = f"ChapterList{id(self)}"

    # ------------------------------------------------------------------
    # Conexión
    # ------------------------------------------------------------------
    def attach(self) -> None:
        if self.__is_attached:
            return
        self.__is_attached = True
        view, window = self.__view, self.__window
        self.__previous = (view.cget("yscrollcommand"), self.__bar.cget("command"))
        self.__commands = {"moved": view.register(self.__on_page_moved), "size": view.register(self.__on_page_resized),
                           "wheel": window.register(self.__on_wheel)}
        view.configure(yscrollcommand=self.__commands["moved"])
        self.__bar.configure(command=self.__on_bar)
        # Una etiqueta propia: quitar un bind() de un widget que no es nuestro se llevaría también los suyos.
        view.bindtags((*view.bindtags(), self.__tag))
        view.tk.call("bind", self.__tag, "<Configure>", self.__commands["size"])
        # En la ventana, y no en la lista, para que valga con el ratón en cualquier punto de la página.
        view.tk.call("bind", str(window), "<MouseWheel>",
                     f'if {{[{self.__commands["wheel"]} %W %D] eq "break"}} break')
        self.refresh()

    def detach(self) -> None:
        if not self.__is_attached:
            return
        self.__is_attached = False
        view, window = self.__view, self.__window
        try:
            view.configure(yscrollcommand=self.__previous[0])
            self.__bar.configure(command=self.__previous[1])
            view.bindtags(tuple(tag for tag in view.bindtags() if tag != self.__tag))
            view.tk.call("bind", self.__tag, "<Configure>", "")
            view.tk.call("bind", str(window), "<MouseWheel>", "")
            view.deletecommand(self.__commands["moved"])
            view.deletecommand(self.__commands["size"])
            window.deletecommand(self.__commands["wheel"])
            self.__bar.set(*view.yview())
        except tkinter.TclError:
            # La ventana se está cerrando y ya no queda nada que devolver.
            pass
        self.__previous, self.__commands = ("", None), {}

    # ------------------------------------------------------------------
    # Medidas, en píxeles
    # ------------------------------------------------------------------
    @property
    def __page_max(self) -> int:
        return max(0, self.__page.winfo_height() - self.__view.winfo_height())

    @property
    def __page_top(self) -> int:
        return round(self.__view.canvasy(0))

    @property
    def length(self) -> int:
        """:return: Todo lo que se puede desplazar, página y lista."""
        return self.__page_max + self.__list.max_offset

    # ------------------------------------------------------------------
    # Movimiento
    # ------------------------------------------------------------------
    def go_to(self, position: int) -> None:
        """Se coloca en un punto, contando la página y la lista como una sola cosa."""
        if not self.__is_attached:
            return
        position = min(max(0, position), self.length)
        page_top = min(position, self.__page_max)
        # La lista primero: así, al moverse la página, ya se sabe si tiene que quedarse abajo.
        self.__list.set_offset(position - page_top)
        self.__view.yview_moveto(page_top / max(1, self.__page.winfo_height()))
        self.__list.follow_pointer()
        self.refresh()

    def move(self, pixels: int) -> str:
        self.go_to(self.__page_top + self.__list.offset + pixels)
        return "break"

    def reveal(self, top: int, bottom: int, centered: bool = False) -> None:
        """Desplaza lo justo para que se vea un trozo de la lista, o nada si ya se ve.

        :param top: Dónde empieza, en píxeles desde el principio de la lista.
        :param centered: Si hay que moverse, lo deja en medio.
        """
        if not self.__is_attached:
            return
        # Dónde quedaría en la ventana si la lista midiera todo lo que ocupa.
        first = self.__list.top_in_window - self.__view.winfo_rooty() + top - self.__list.offset
        last, height = first + bottom - top, self.__view.winfo_height()
        covered = self.__list.top_in_window - self.__view.winfo_rooty() if self.__list.offset else 0
        if first >= covered and last <= height:
            return
        if centered:
            self.move((first + last - height) // 2)
        else:
            self.move(first - covered if first < covered else last - height)

    def refresh(self) -> None:
        """Repinta la barra y deja la página abajo si la lista está empezada."""
        if not self.__is_attached or self.__is_pinning:
            return
        if self.__list.offset and self.__page_top < self.__page_max - 1:
            # Ha cambiado el alto de la página: sin esto se perdería el sitio de la lista.
            self.__is_pinning = True
            self.__view.yview_moveto(1.0)
            self.__is_pinning = False
        height = self.__view.winfo_height()
        total = max(1, self.length + height)
        position = self.__page_top + self.__list.offset
        shown = (position / total, min(1.0, (position + height) / total))
        # Pintar la barra obliga a Tk a colocar todo lo pendiente: solo si cambia.
        if shown != self.__bar.get():
            self.__bar.set(*shown)

    # ------------------------------------------------------------------
    # Avisos de Tk
    # ------------------------------------------------------------------
    def __on_page_moved(self, _first: str, _last: str) -> None:
        self.refresh()

    def __on_page_resized(self) -> None:
        self.__list.after_idle(self.__list.refit)

    def __on_bar(self, action: str, value, _unit: str = "") -> None:
        """La barra de la página: arrastrarla o girar la rueda encima."""
        if action == "moveto":
            self.go_to(round(float(value) * (self.length + self.__view.winfo_height())))
        else:
            self.move(int(value) * PAGE_STEP)

    def __on_wheel(self, widget: str, delta: str) -> str:
        if not widget.startswith(str(self.__view)):
            return ""
        notches = -int(delta) / 120
        in_list = self.__list.offset > 0 or (notches > 0 and self.__page_top >= self.__page_max - 1)
        self.move(round(notches * (ctk.ScalingTracker.get_widget_scaling(self.__list) * LIST_STEP if in_list else PAGE_STEP)))
        return "break"
