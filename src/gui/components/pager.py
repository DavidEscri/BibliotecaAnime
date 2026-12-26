__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "pager.py"
__version__ = "0.6"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Paginador: «Mostrando A-B de N» a la izquierda y los botones de página a la derecha.

Se muestra solo si hace falta: con ``total <= page_size`` se esconde él solo
con ``grid_remove()`` (no ``destroy()``, para conservar las opciones de grid).

Hay dos formas de decirle cuántas páginas hay, y no son intercambiables:

- ``set_total(n)`` — la vista tiene la lista entera en memoria y el paginador
  la trocea él mismo con ``slice_bounds()``. Su ``page_size`` no es constante:
  las rejillas lo derivan del número de columnas que quepan (``set_page_size()``).
- ``set_pages(u, p)`` — quien trocea es el proveedor: la búsqueda pide una
  página y el sitio devuelve esos resultados y cuál es la última página. El
  total no se conoce, así que el texto pasa a ser «Página P de U». Si tampoco se
  sabe cuántas páginas hay, solo «Página P».
"""

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from customtkinter import ThemeManager

from gui.components.painted_frame import PaintedFrame
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme

#: Ancho y alto de un botón, ancho de los puntos suspensivos y lo que se separan las piezas por cada lado.
_BUTTON, _ELLIPSIS_W, _GAP = (30, 28), 14, 2
#: Lo que un botón deja alrededor de su texto, en píxeles de pantalla.
_TEXT_BORDER = 1


@dataclass
class _Piece:
    """Un botón o unos puntos suspensivos.

    :param page: Página a la que lleva; None si no es un botón.
    :param left: Dónde empieza, desde la primera pieza, y su ancho, en píxeles.
    """
    text: str
    page: Optional[int] = None
    is_enabled: bool = True
    is_arrow: bool = False
    left: int = 0
    width: int = 0


class Pager(PaintedFrame):
    """Paginador de una vista. El rango y los botones se dibujan en un solo lienzo."""

    #: Cuántos botones numerados caben antes de empezar a resumir con puntos
    #: suspensivos. Impar a propósito: así la página actual queda centrada.
    __MAX_PAGE_BUTTONS = 7

    def __init__(self, parent, page_size: int, on_page: Callable[[int], None],
                 accent: Accent = ANIME_ACCENT, **kwargs):
        """Construye el paginador.

        :param page_size: Elementos por página.
        :param on_page: Recibe el número de página pedido, empezando en 1; la
            vista es quien repinta, el paginador no sabe qué hay debajo.
        :param accent: Acento del medio al que pertenece.
        """
        self.page_size = page_size
        self.__on_page = on_page
        self.__accent = accent
        self.__total = 0
        self.__page = 1
        #: Número de páginas cuando las cuenta el proveedor. ``None`` es el modo
        #: normal, en el que se deducen de ``__total`` y ``page_size``.
        self.__provider_pages: Optional[int] = None
        #: Si ``__provider_pages`` es solo hasta donde se sabe que se puede ir.
        self.__open_ended = False

        #: Texto de la izquierda y lo que hay a la derecha, tal y como se ven.
        self.__range_text = ""
        self.__pieces: List[_Piece] = []
        #: Dónde está el ratón, para resaltar el botón que tenga debajo aunque cambien; None si está fuera.
        self.__pointer: Optional[Tuple[int, int]] = None
        self.__hovered: Optional[int] = None

        super().__init__(parent, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
        self.__fit()
        self.bind("<Button-1>", self.__handle_click)
        self.bind("<Motion>", self.__handle_motion)
        self.bind("<Leave>", self.__handle_leave)

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    def page(self) -> int:
        """Página actual, empezando en 1."""
        return self.__page

    def total_pages(self) -> int:
        """:return: Número total de páginas en el modo actual."""
        if self.__provider_pages is not None:
            return self.__provider_pages
        if self.__total <= 0:
            return 1
        return (self.__total + self.page_size - 1) // self.page_size

    def slice_bounds(self, page: Optional[int] = None) -> Tuple[int, int]:
        """Devuelve ``(inicio, fin)`` para cortar la lista de la página pedida.

        Lo expone el paginador y no cada vista para que el corte y el texto
        «Mostrando A-B de N» no puedan discrepar.
        """
        current = self.__page if page is None else page
        start = (current - 1) * self.page_size
        return start, min(start + self.page_size, self.__total)

    def set_total(self, total: int, page: int = 1) -> None:
        """Fija cuántos elementos hay y en qué página estamos; no llama a on_page.

        Modo normal: la vista tiene la lista entera y el corte lo hace slice_bounds().

        :param total: Número total de elementos.
        :param page: Página a mostrar.
        """
        self.__provider_pages = None
        self.__total = max(0, total)
        self.__page = min(max(1, page), self.total_pages())
        self.__repaint()

    def set_pages(self, total_pages: int, page: int = 1, open_ended: bool = False) -> None:
        """Fija las páginas cuando las cuenta el proveedor; no llama a on_page.

        Lo usa «Buscar»: cada página es una petición al sitio, así que aquí no
        hay lista que trocear y el total de resultados no se conoce.

        :param total_pages: Última página que dice el proveedor.
        :param page: Página que se está viendo.
        :param open_ended: Puede haber más páginas que las que dice: no se promete un total.
        """
        self.__provider_pages = max(1, total_pages)
        self.__open_ended = open_ended
        self.__total = 0
        self.__page = min(max(1, page), self.__provider_pages)
        self.__repaint()

    def set_page_size(self, page_size: int) -> None:
        """Cambia cuántos elementos entran en una página; no llama a on_page.

        Se conserva el primer elemento que se estaba viendo, no el número de
        página, para no saltar a un anime que no estaba en pantalla. Solo
        tiene efecto en el modo set_total(); en set_pages() solo guarda el valor.

        :param page_size: Nuevos elementos por página.
        """
        page_size = max(1, page_size)
        if page_size == self.page_size:
            return
        if self.__provider_pages is not None:
            self.page_size = page_size
            return
        first_index = (self.__page - 1) * self.page_size
        self.page_size = page_size
        self.__page = min(max(1, first_index // page_size + 1), self.total_pages())
        self.__repaint()

    # ------------------------------------------------------------------
    # Pintado
    # ------------------------------------------------------------------
    def __repaint(self) -> None:
        # Con una sola página no hay nada que paginar. Sirve para los dos modos:
        # una lista más corta que la página da total_pages() == 1 igual que un
        # proveedor que responde que su última página es la primera.
        if self.total_pages() <= 1:
            self.grid_remove()
            return
        self.grid()

        if self.__provider_pages is not None:
            total = "" if self.__open_ended else f" de {self.__provider_pages}"
            self.__range_text = f"Página {self.__page}{total}"
        else:
            start, end = self.slice_bounds()
            self.__range_text = f"Mostrando {start + 1}-{end} de {self.__total}"

        self.__pieces = [_Piece("‹", self.__page - 1, self.__page > 1, True)]
        for page_number in self.__page_numbers():
            self.__pieces.append(_Piece("…") if page_number is None else _Piece(str(page_number), page_number))
        self.__pieces.append(_Piece("›", self.__page + 1, self.__page < self.total_pages(), True))
        self.__fit()

    def __page_numbers(self) -> List[Optional[int]]:
        """Números a pintar. ``None`` es un hueco de puntos suspensivos."""
        total_pages = self.total_pages()
        if total_pages <= self.__MAX_PAGE_BUTTONS:
            return list(range(1, total_pages + 1))

        # Ventana centrada en la página actual, sin salirse por ningún extremo.
        window = self.__MAX_PAGE_BUTTONS - 4  # descuenta primera, última y dos huecos
        first = max(2, self.__page - window // 2)
        last = min(total_pages - 1, first + window - 1)
        first = max(2, last - window + 1)

        numbers: List[Optional[int]] = [1]
        if first > 2:
            numbers.append(None)
        numbers.extend(range(first, last + 1))
        if last < total_pages - 1:
            numbers.append(None)
        numbers.append(total_pages)
        return numbers

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def __font_of_piece(self, piece: _Piece) -> tuple:
        return self._font_of(Theme.font(*(Theme.T_UI if piece.is_arrow or piece.page is None else Theme.T_NUM)))

    def __fit(self) -> None:
        """Coloca las piezas en fila, pide su sitio y las vuelve a dibujar si ya lo estaban."""
        gap, side, left = self._px(_GAP), self._px(Metrics.RADIUS_CONTROL), 0
        for piece in self.__pieces:
            text_width = self._text_width(self.__font_of_piece(piece), piece.text)
            piece.left = left + gap
            piece.width = (max(self._px(_ELLIPSIS_W), text_width) if piece.page is None
                           else max(self._px(_BUTTON[0]), text_width + 2 * (side + _TEXT_BORDER)))
            left = piece.left + piece.width + gap
        width = left + self._text_width(self._font_of(Theme.font(*Theme.T_NUM)), self.__range_text)
        scaling = self._get_widget_scaling()
        self._set_dimensions(max(1, width) / scaling, self._px(_BUTTON[1]) / scaling)

    def __pieces_width(self) -> int:
        return self.__pieces[-1].left + self.__pieces[-1].width + self._px(_GAP) if self.__pieces else 0

    def __pieces_left(self, width: int) -> int:
        """:return: Dónde empiezan las piezas, que van pegadas a la derecha."""
        return max(0, width - self.__pieces_width())

    def _paint(self, width: int, height: int) -> None:
        font, origin = self._font_of(Theme.font(*Theme.T_NUM)), self.__pieces_left(width)
        self._draw_text(0, (height - self._line_height(font)) // 2, self.__range_text, font, Theme.TXT_3)
        if self._text_width(font, self.__range_text) > origin:
            # Con la ventana muy estrecha, los botones tapan el rango.
            self._draw_rectangle(origin, 0, width - origin, height, self._bg_color)
        self.__hovered = self.__piece_at(self.__pointer)
        for index, piece in enumerate(self.__pieces):
            if piece.page is None:
                self.__paint_text(origin, height, piece, Theme.TXT_3)
            else:
                self.__paint_button(origin, height, piece, index == self.__hovered)

    def __paint_button(self, origin: int, height: int, piece: _Piece, is_hovered: bool) -> None:
        """Dibuja una flecha o una página numerada."""
        scaling = self._get_widget_scaling()
        is_current = piece.page == self.__page
        fill, border = Theme.CARD_HOVER if is_hovered and piece.is_enabled else Theme.CARD, round(scaling)
        if is_current:
            fill, border = self.__accent.base, 0
        # CustomTkinter solo hace caso del ancho que da Tk si es otro una vez redondeado a escala 1.
        width = _BUTTON[0] * scaling if round(piece.width / scaling) == _BUTTON[0] else piece.width
        self._draw_box(origin + piece.left, 0, width, height, Metrics.RADIUS_CONTROL * scaling, fill, border, Theme.LINE)
        color = self.__accent.ink if is_current else Theme.TXT_2
        # Una flecha apagada lleva el gris de los botones apagados de CustomTkinter.
        self.__paint_text(origin, height, piece, color if piece.is_enabled else ThemeManager.theme["CTkButton"]["text_color_disabled"])

    def __paint_text(self, origin: int, height: int, piece: _Piece, color) -> None:
        font = self.__font_of_piece(piece)
        # La rejilla interna de un botón deja su texto en el píxel de arriba si no puede centrarlo del todo.
        spare = height - self._line_height(font) - (0 if piece.page is None else 1)
        self._draw_text(origin + piece.left + (piece.width - self._text_width(font, piece.text)) // 2,
                        spare // 2, piece.text, font, color)

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __piece_at(self, point: Optional[Tuple[int, int]]) -> Optional[int]:
        """:return: Posición del botón que hay en ese punto, o None."""
        if point is None or not 0 <= point[1] < self.winfo_height():
            return None
        x = point[0] - self.__pieces_left(self.winfo_width())
        for index, piece in enumerate(self.__pieces):
            if piece.page is not None and piece.left <= x < piece.left + piece.width:
                return index
        return None

    def __handle_motion(self, event) -> None:
        """Resalta el botón de debajo y pone la mano si se puede pulsar."""
        self.__pointer = (event.x, event.y)
        index = self.__piece_at(self.__pointer)
        self._canvas.configure(cursor="" if index is None else "hand2" if self.__pieces[index].is_enabled else "arrow")
        if index != self.__hovered:
            self._repaint()

    def __handle_leave(self, _event=None) -> None:
        self.__pointer = None
        if self.__hovered is not None:
            self._repaint()

    def __handle_click(self, event) -> None:
        index = self.__piece_at((event.x, event.y))
        if index is not None and self.__pieces[index].is_enabled:
            self.__go(self.__pieces[index].page)

    def __go(self, page_number: int) -> None:
        """Cambia de página, repinta y avisa a on_page."""
        page_number = min(max(1, page_number), self.total_pages())
        if page_number == self.__page:
            return
        self.__page = page_number
        self.__repaint()
        self.__on_page(page_number)
