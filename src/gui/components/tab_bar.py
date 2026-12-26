__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "tab_bar.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Barra de pestañas con cuerpo perezoso.

Resuelve que una pantalla con varias secciones no pague al abrirse el coste de
todas: cada pestaña se construye la primera vez que se abre, y lo que pida a la
red lo pide entonces. Crear widgets de CustomTkinter es justo lo caro.

Cada pestaña tiene además una zona de herramientas a la derecha de la barra
(orden, buscador…) que solo se ve mientras está activa.
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

from gui.animation import SLIDE_MS, animator
from gui.components.painted_frame import PaintedFrame
from gui.theme import ANIME_ACCENT, Accent, Theme

#: Relleno del texto de cada pestaña y separación entre pestañas.
TAB_PAD_X = 14
TAB_PAD_TOP = 11
TAB_PAD_BOTTOM = 9
TAB_GAP = 4
#: Grosor de la raya de la pestaña activa. Las demás enseñan 1 px de la raya de la barra.
UNDERLINE_H = 2
#: Burbuja con el número de elementos de la pestaña.
COUNT_H = 18
COUNT_PAD_X = 6
COUNT_GAP = 8
#: Separación entre la barra y el cuerpo.
BODY_PAD_TOP = 10

#: Construye el contenido de una pestaña: recibe su cuerpo y su zona de herramientas.
TabBuilder = Callable[[ctk.CTkFrame, ctk.CTkFrame], None]


@dataclass
class _Tab:
    """Una pestaña: lo que enseña y, una vez abierta, su cuerpo y sus herramientas."""
    text: str
    builder: TabBuilder
    count: Optional[int]
    body: Optional[ctk.CTkFrame] = None
    tools: Optional[ctk.CTkFrame] = None


class _Bar(PaintedFrame):
    """La fila de las pestañas, con su raya. A la derecha caben las herramientas, en la columna 1 de su rejilla.

    No mide lo que se le pide sino lo que diga su rejilla: el sitio de las pestañas es el
    ``minsize`` de su primera fila y su primera columna.
    """

    def __init__(self, parent, accent: Accent, on_select: Callable[[str], None]):
        self.__accent = accent
        self.__on_select = on_select
        self.__shown: List[Tuple[str, _Tab]] = []
        #: Dónde empieza y acaba cada pestaña, en píxeles.
        self.__spans: List[Tuple[int, int]] = []
        self.__selected: Optional[str] = None
        self.__hovered: Optional[str] = None
        #: Dónde empieza y acaba la raya mientras se desliza de una pestaña a otra; None si está en su sitio.
        self.__sliding: Optional[Tuple[float, float]] = None
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        # El hueco con peso empuja las herramientas al borde derecho.
        self.grid_columnconfigure(0, weight=1)
        self.bind("<Button-1>", self.__handle_click)
        self.bind("<Motion>", lambda event: self.__set_hover(self.__key_at(event.x, event.y)))
        self.bind("<Leave>", lambda _event: self.__set_hover(None))

    def show(self, tabs: List[Tuple[str, _Tab]], selected: Optional[str]) -> None:
        """Enseña unas pestañas, en ese orden, y cuál está activa."""
        start, has_changed = self.__sliding or self.__selected_span(), selected != self.__selected
        self.__shown, self.__selected = tabs, selected
        self.__fit()
        end = self.__selected_span()
        if not has_changed or start is None or end is None:
            animator.cancel(self, "rule")
            self.__sliding = None
            self._repaint()
            return

        def _step(t: float) -> None:
            if t < 1:
                self.__sliding = start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t
                self._repaint_part("rule", self.__draw_sliding)
            else:
                self.__sliding = None
                self._repaint()

        self.__sliding = start
        self._repaint()
        animator.run(self, "rule", SLIDE_MS, _step)

    def __selected_span(self) -> Optional[Tuple[int, int]]:
        """:return: Dónde empieza y acaba la pestaña activa, en píxeles."""
        return next((span for (key, _), span in zip(self.__shown, self.__spans) if key == self.__selected), None)

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    # ------------------------------------------------------------------
    # Medidas
    # ------------------------------------------------------------------
    def __tab_height(self) -> int:
        """:return: Alto de una pestaña, en píxeles, con su raya."""
        text_height = max(self._px(COUNT_H + 2), self._line_height(self._font_of(Theme.font(*Theme.T_TAB))))
        return self._px(TAB_PAD_TOP) + text_height + self._px(TAB_PAD_BOTTOM + UNDERLINE_H)

    @staticmethod
    def __asked_bubble_width(count: int) -> int:
        """:return: Ancho de la burbuja de un número, a escala 1."""
        return max(COUNT_H + 2, Theme.font(*Theme.T_LABEL).measure(str(count)) + 2 * COUNT_PAD_X)

    def __bubble_width(self, count: int) -> int:
        """:return: Lo que ocupa esa burbuja, en píxeles: crece si el texto no cabe con las esquinas."""
        font = Theme.font(*Theme.T_LABEL)
        return max(self._px(self.__asked_bubble_width(count)),
                   self._text_width(self._font_of(font), str(count)) + 2 * self._px(COUNT_H // 2))

    def __fit(self) -> None:
        """Calcula dónde va cada pestaña y le reserva el sitio en la rejilla."""
        font, x = self._font_of(Theme.font(*Theme.T_TAB)), 0
        self.__spans = []
        for index, (_, tab) in enumerate(self.__shown):
            x += self._px(TAB_GAP) if index else 0
            start = x
            x += self._px(TAB_PAD_X) + self._text_width(font, tab.text)
            if tab.count is not None:
                x += self._px(COUNT_GAP) + self.__bubble_width(tab.count)
            x += self._px(TAB_PAD_X)
            self.__spans.append((start, x))
        self.grid_columnconfigure(0, minsize=x)
        self.grid_rowconfigure(0, minsize=self.__tab_height())

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int, height: int) -> None:
        self.__paint_rule(0, width, height, False)
        font, count_font = self._font_of(Theme.font(*Theme.T_TAB)), self._font_of(Theme.font(*Theme.T_LABEL))
        line_height, count_height = self._line_height(font), self._line_height(count_font)
        row_height, bubble_height = max(self._px(COUNT_H + 2), line_height), max(self._px(COUNT_H), count_height)
        row_top = height - self.__tab_height() + self._px(TAB_PAD_TOP)
        bubble_top = row_top + (row_height - bubble_height) // 2
        for (key, tab), (start, end) in zip(self.__shown, self.__spans):
            is_active, is_lit = key == self.__selected, key in (self.__selected, self.__hovered)
            # La pestaña tapa su tramo de la raya con el suyo.
            self._draw_rectangle(start, height - self._px(UNDERLINE_H), end - start, self._px(UNDERLINE_H), self._bg_color)
            self.__paint_rule(start, end - start, height, is_active and self.__sliding is None)
            x = start + self._px(TAB_PAD_X)
            self._draw_text(x, row_top + (row_height - line_height) // 2, tab.text, font, Theme.TXT if is_lit else Theme.TXT_3)
            if tab.count is None:
                continue
            x += self._text_width(font, tab.text) + self._px(COUNT_GAP)
            bubble_width, count = self.__bubble_width(tab.count), str(tab.count)
            self._draw_box(x, bubble_top, self._drawn_size(bubble_width, self.__asked_bubble_width(tab.count)), bubble_height, COUNT_H // 2 * self._get_widget_scaling(),
                           self.__accent.soft if is_active else Theme.LINE_SOFT)
            self._draw_text(x + (bubble_width - self._text_width(count_font, count)) // 2,
                            bubble_top + (bubble_height - count_height) // 2, count, count_font,
                            self.__accent.base if is_active else Theme.TXT_2)
        self._draw_part("rule", self.__draw_sliding)

    def __draw_sliding(self) -> None:
        """La raya de la pestaña activa mientras va de una a otra."""
        if self.__sliding is not None:
            left, right = round(self.__sliding[0]), round(self.__sliding[1])
            self.__paint_rule(left, right - left, self.winfo_height(), True)

    def __paint_rule(self, left: int, width: int, height: int, is_active: bool) -> None:
        """La raya de debajo: 2 px en el acento bajo la pestaña activa y, en lo demás, 1 px, con el otro fuera del marco."""
        top = height - self._px(UNDERLINE_H) + (0 if is_active else self._px(1))
        self._draw_box(left, top, width, self._px(UNDERLINE_H), 0, self.__accent.base if is_active else Theme.LINE)

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __key_at(self, x: int, y: int) -> Optional[str]:
        """:return: La pestaña que hay en un punto, o None."""
        if not self.winfo_height() - self.__tab_height() <= y < self.winfo_height():
            return None
        return next((key for (key, _), (start, end) in zip(self.__shown, self.__spans) if start <= x < end), None)

    def __handle_click(self, event) -> None:
        key = self.__key_at(event.x, event.y)
        if key is not None:
            self.__on_select(key)

    def __set_hover(self, key: Optional[str]) -> None:
        if key != self.__hovered:
            self.__hovered = key
            self._canvas.configure(cursor="hand2" if key is not None else "")
            self._repaint()


class TabBar(ctk.CTkFrame):
    """Pestañas con contador opcional, herramientas a la derecha y cuerpo que se construye al abrirse.

    La vista lo coloca con ``sticky="ew"``.
    """

    def __init__(self, parent, on_change: Optional[Callable[[str], None]] = None,
                 accent: Accent = ANIME_ACCENT, **kwargs):
        """
        :param on_change: Se llama con la clave de la pestaña cada vez que cambia la activa.
        :param accent: Acento del medio al que pertenece.
        """
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
        self.__on_change = on_change
        self.__accent = accent
        self.__tabs: Dict[str, _Tab] = {}
        self.__order: List[str] = []
        self.__selected: Optional[str] = None

        self.grid_columnconfigure(0, weight=1)
        self.__bar = _Bar(self, accent, self.select)
        self.__bar.grid(row=0, column=0, sticky="ew")

    # ------------------------------------------------------------------
    # API
    # ------------------------------------------------------------------
    def add_tab(self, key: str, text: str, builder: TabBuilder, count: Optional[int] = None,
                before: Optional[str] = None) -> None:
        """Añade una pestaña a la barra, sin construir su contenido.

        :param key: Identificador de la pestaña.
        :param text: Lo que se lee en la barra.
        :param builder: Construye el contenido la primera vez que se abre.
        :param count: Número que acompaña al texto, o None para no ponerlo.
        :param before: Pestaña delante de la que va, si ya está; por defecto, al final.
        """
        self.__tabs[key] = _Tab(text, builder, count)
        self.__order.insert(self.__order.index(before) if before in self.__order else len(self.__order), key)
        if self.__selected is None:
            self.select(key)
        else:
            self.__refresh_bar()

    def select(self, key: str) -> None:
        """Activa una pestaña, construyéndola si es la primera vez que se abre."""
        tab = self.__tabs.get(key)
        if tab is None or key == self.__selected:
            return
        previous = self.__tabs.get(self.__selected) if self.__selected is not None else None
        if previous is not None:
            if previous.body is not None:
                previous.body.grid_remove()
            if previous.tools is not None:
                previous.tools.grid_remove()
        self.__selected = key

        if tab.body is None:
            # Los cuerpos comparten la celda de debajo de la barra; solo se ve el de la activa.
            tab.body = ctk.CTkFrame(self, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
            tab.body.grid(row=1, column=0, sticky="ew", pady=(BODY_PAD_TOP, 0))
            tab.body.grid_columnconfigure(0, weight=1)
            tab.tools = ctk.CTkFrame(self.__bar, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
            tab.tools.grid(row=0, column=1, sticky="e", pady=(0, 6))
            tab.builder(tab.body, tab.tools)
        else:
            tab.body.grid()
            tab.tools.grid()

        self.__refresh_bar()
        if self.__on_change is not None:
            self.__on_change(key)

    @property
    def selected(self) -> Optional[str]:
        """:return: Clave de la pestaña activa."""
        return self.__selected

    def has_tab(self, key: str) -> bool:
        return key in self.__tabs

    def set_count(self, key: str, count: int) -> None:
        """Cambia el número de una pestaña que se añadió con él."""
        tab = self.__tabs[key]
        if tab.count is not None and tab.count != count:
            tab.count = count
            self.__refresh_bar()

    def __refresh_bar(self) -> None:
        self.__bar.show([(key, self.__tabs[key]) for key in self.__order], self.__selected)
