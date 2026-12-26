__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "start_boards.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Las tres partes de «Inicio»: lo que está a medias, lo que ha salido nuevo y lo pendiente.

Mezclan anime y manga, así que cada obra lleva el sello de su medio con palabra, dibujo
y color: tiene que distinguirse sin leer y sin color. Una obra se nombra siempre por su
medio y su clave, porque «one-piece» está en los dos.

Son lienzos (``CanvasBoard``): es la primera pantalla que se ve, y con widgets costaría
el triple.
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageTk

from APIs.common.models import MediaType
from gui.animation import ZOOM_MS, animator
from gui.components.canvas_board import CanvasBoard, Target
from gui.components.cover_motion import zoomed
from gui.components.media_icons import MEDIA_GLYPHS, draw_cover_placeholder, draw_glyph
from gui.library_item import LibraryItem, NewsItem, ResumeItem
from gui.media_mode import MEDIA_ACCENTS, MEDIA_NAMES
from gui.theme import Accent, ColorToken, Metrics, Theme
from utils.utils import round_corners

#: Se llama con el medio y la clave de una obra.
OnItem = Callable[[MediaType, str], None]

_BADGE_H = 20
_BADGE_PAD = 7
_BADGE_ICON = 11
_BADGE_FONT = (10, True)


class _MediaBoard(CanvasBoard):
    """Lo que comparten los tres: el sello del medio y las carátulas."""

    def __init__(self, parent, **kwargs):
        #: Carátulas ya cortadas al tamaño de la pantalla, por ruta: redibujar no vuelve a leer el disco.
        self.__covers: Dict[tuple, Image.Image] = {}
        super().__init__(parent, **kwargs)

    def destroy(self) -> None:
        self.__covers.clear()
        super().destroy()

    def _draw_cover(self, item: LibraryItem, x: int, y: int, size: Tuple[int, int], radius: int) -> int:
        """Dibuja la carátula de una obra o, si no la hay, una de relleno.

        :param size: Tamaño a escala 1.
        :param radius: Radio de las esquinas, a escala 1.
        :return: El elemento del lienzo.
        """
        pixels = (self._px(size[0]), self._px(size[1]))
        key = (item.media, item.key, item.poster_path, pixels, None if item.poster_path else self._theme_index)
        if key not in self.__covers:
            self.__covers[key] = round_corners(self._open_cover(item, pixels), pixels, self._px(radius))
        return self._board.create_image(x, y, image=self._keep(self.__covers[key]), anchor="nw")

    def _open_cover(self, item: LibraryItem, pixels: Tuple[int, int]) -> Image.Image:
        """:return: La carátula sin cortar, o la de relleno."""
        if item.poster_path is not None:
            try:
                with Image.open(item.poster_path) as cover:
                    # Si es bastante más grande de lo que hace falta, el JPEG se lee ya reducido.
                    cover.draft("RGB", (pixels[0] * 2, pixels[1] * 2))
                    return cover.convert("RGB")
            except OSError as exc:
                print(f"No se pudo leer la carátula de {item.title!r}: {exc}")
        return draw_cover_placeholder(pixels, self._theme_index, MEDIA_GLYPHS[item.media])

    def _draw_badge(self, media: MediaType, x: int, y: int) -> int:
        """Dibuja el sello «ANIME» o «MANGA».

        :return: Su ancho, en píxeles.
        """
        accent, text = MEDIA_ACCENTS[media], MEDIA_NAMES[media].upper()
        height, pad, icon = self._px(_BADGE_H), self._px(_BADGE_PAD), self._px(_BADGE_ICON)
        text_x = pad + icon + self._px(5)
        width = text_x + Theme.painted_font(Theme.font(*_BADGE_FONT)).measure(text) + pad
        self._board.create_image(x, y, image=self._panel(width, height, 4, accent.base), anchor="nw")
        glyph = draw_glyph(MEDIA_GLYPHS[media], icon, self._tone(accent.ink), 2.4)
        self._board.create_image(x + pad, y + (height - icon) // 2, image=self._keep(glyph), anchor="nw")
        self._draw_text(x + text_x, y + height // 2, text, _BADGE_FONT, accent.ink, anchor="w")
        return width

    def _draw_text(self, x: int, y: int, text: str, role: tuple, color: ColorToken, anchor: str = "nw", width: int = 0) -> int:
        """:param width: Ancho al que se parte en líneas, en píxeles; 0 para no partirlo.
        :return: El elemento del lienzo.
        """
        return self._board.create_text(x, y, text=text, anchor=anchor, font=self._text_font(role), fill=self._tone(color),
                                       width=width)

    def _fitted(self, text: str, role: tuple, width: int, lines: int) -> str:
        """:return: El texto recortado para que quepa en esas líneas.
        :param width: Ancho de cada una, en píxeles.
        """
        return Theme.ellipsize(text, Theme.font(*role), max(20, int(width / self._get_widget_scaling())), lines)


# ----------------------------------------------------------------------
# Sigue donde lo dejaste
# ----------------------------------------------------------------------
class ResumeBoard(_MediaBoard):
    """Las obras a medias: por dónde iba cada una, a un clic."""

    #: Columnas que hay como mucho, por ancha que sea la ventana.
    COLUMNS: int = 3

    _PAD = 13
    _TITLE = (16, True)

    def __init__(self, parent, cards: Sequence[ResumeItem], on_continue: OnItem, on_hide: OnItem, width: int, **kwargs):
        """
        :param on_continue: Se llama al pulsar una tarjeta.
        :param on_hide: Se llama al quitar de aquí una que se empezó sin guardar.
        :param width: Ancho disponible, a escala 1.
        """
        super().__init__(parent, **kwargs)
        self.__cards = tuple(cards)
        self.__on_continue = on_continue
        self.__on_hide = on_hide
        self._start(width)

    def show(self, cards: Sequence[ResumeItem]) -> None:
        """Vuelve a dibujar las tarjetas si alguna ha cambiado."""
        if tuple(cards) != self.__cards:
            self.__cards = tuple(cards)
            self._redraw()

    def _paint(self, width: int) -> int:
        gap, height = self._px(Metrics.START_CARD_GAP), self._px(Metrics.START_CARD_H)
        columns = max(1, min(self.COLUMNS, (width + gap) // (self._px(Metrics.START_CARD_MIN_W) + gap)))
        card_w = (width - gap * (columns - 1)) // columns
        for index, card in enumerate(self.__cards):
            self.__draw_card(card, (index % columns) * (card_w + gap), (index // columns) * (height + gap), card_w, height)
        rows = -(-len(self.__cards) // columns)
        return rows * (height + gap) - gap

    def __draw_card(self, card: ResumeItem, x: int, y: int, width: int, height: int) -> None:
        item, accent, pad = card.item, MEDIA_ACCENTS[card.item.media], self._px(self._PAD)
        poster_w, poster_h = (self._px(side) for side in Metrics.RESUME_CARD_POSTER)
        self._board.create_image(x, y, image=self._panel(width, height, Metrics.RADIUS_CARD, Theme.CARD, Theme.LINE), anchor="nw")
        lit = self._board.create_image(x, y, image=self._panel(width, height, Metrics.RADIUS_CARD, Theme.CARD_HOVER, accent.base),
                                       anchor="nw", state="hidden")
        self._targets.append(Target((x, y, x + width, y + height), lambda: self.__on_continue(item.media, item.key), lit))

        self._draw_cover(item, x + pad, y + pad, Metrics.RESUME_CARD_POSTER, 8)
        left, right = x + pad + poster_w + self._px(14), x + width - pad
        badge_w = self._draw_badge(item.media, left, y + pad + self._px(1))
        if card.news:
            self.__draw_news(card.news, left + badge_w + self._px(7), y + pad, accent)
        if card.is_unsaved:
            self.__draw_close(item, x + width - self._px(34), y + self._px(8))

        self._draw_text(left, y + pad + self._px(28), self._fitted(item.title, self._TITLE, right - left, 2), self._TITLE, Theme.TXT)
        bottom = y + pad + poster_h
        self._draw_text(left, bottom - self._px(11), self._fitted(card.caption, Theme.T_UI, right - left, 1), Theme.T_UI,
                        Theme.TXT_2, anchor="sw")
        self.__draw_progress(card.fraction, left, bottom - self._px(Metrics.PROGRESS_H), right - left, accent)

    def __draw_news(self, text: str, x: int, y: int, accent: Accent) -> None:
        role, height = (11, True), self._px(22)
        width = Theme.painted_font(Theme.font(*role)).measure(text) + self._px(18)
        self._board.create_image(x, y, image=self._panel(width, height, 11, accent.soft), anchor="nw")
        self._draw_text(x + width // 2, y + height // 2, text, role, accent.base, anchor="center")

    def __draw_close(self, item: LibraryItem, x: int, y: int) -> None:
        """La ✕. Va después que la tarjeta para que el clic sea suyo."""
        side, icon = self._px(26), self._px(13)
        lit = self._board.create_image(x, y, image=self._panel(side, side, Metrics.RADIUS_CONTROL, Theme.LINE), anchor="nw", state="hidden")
        self._board.create_image(x + side // 2, y + side // 2, image=self._keep(draw_glyph("close", icon, self._tone(Theme.TXT_3))))
        self._targets.append(Target((x, y, x + side, y + side), lambda: self.__on_hide(item.media, item.key), lit))

    def __draw_progress(self, fraction: float, x: int, y: int, width: int, accent: Accent) -> None:
        height = self._px(Metrics.PROGRESS_H)
        self._board.create_image(x, y, image=self._panel(width, height, Metrics.PROGRESS_RADIUS, Theme.LINE), anchor="nw")
        done = round(width * min(1.0, max(0.0, fraction)))
        if done > 0:
            self._board.create_image(x, y, image=self._panel(max(done, height), height, Metrics.PROGRESS_RADIUS, accent.base), anchor="nw")


# ----------------------------------------------------------------------
# Ha salido algo nuevo
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class NewsColumn:
    """Las novedades de un medio. Sin ninguna, en su sitio se dice por qué."""

    media: MediaType
    #: «Episodios», «Capítulos».
    heading: str
    rows: Tuple[NewsItem, ...]
    empty_title: str
    empty_text: str
    #: Botón de ese hueco, o None para no ponerlo.
    empty_action: Optional[str] = None


class NewsBoard(_MediaBoard):
    """Una columna por medio, con lo último de lo que sigues.

    El alto se decide al crearlo y no cambia: las novedades llegan cuando la pantalla ya
    se está mirando, y no pueden mover lo que hay debajo. Las que no quepan se cuentan.
    """

    _HEAD_H = 26
    _GAP = 26
    _TITLE = (14, True)

    def __init__(self, parent, columns: Sequence[NewsColumn], rows: int, on_open: OnItem,
                 on_action: Callable[[MediaType], None], width: int, **kwargs):
        """
        :param rows: Cuántas caben en cada columna, que es lo que da el alto.
        :param on_open: Se llama al pulsar una novedad.
        :param on_action: Se llama con el medio al pulsar el botón de una columna vacía.
        :param width: Ancho disponible, a escala 1.
        """
        super().__init__(parent, **kwargs)
        self.__columns = tuple(columns)
        self.__rows = rows
        self.__on_open = on_open
        self.__on_action = on_action
        self._start(width)

    def show(self, columns: Sequence[NewsColumn]) -> None:
        """Vuelve a dibujar las columnas si alguna ha cambiado."""
        if tuple(columns) != self.__columns:
            self.__columns = tuple(columns)
            self._redraw()

    def _paint(self, width: int) -> int:
        gap = self._px(self._GAP)
        height = self._px(self._HEAD_H + self.__rows * Metrics.START_NEWS_ROW_H)
        side_by_side = len(self.__columns) > 1 and width >= self._px(Metrics.START_NEWS_SIDE_W)
        column_w = (width - gap) // 2 if side_by_side else width
        y = 0
        for index, column in enumerate(self.__columns):
            x = index * (column_w + gap) if side_by_side else 0
            y = 0 if side_by_side else index * (height + gap)
            if column.rows:
                self.__draw_rows(column, x, y, column_w)
            else:
                self.__draw_empty(column, x, y, column_w, height)
        return y + height

    def __draw_rows(self, column: NewsColumn, x: int, y: int, width: int) -> None:
        pad, badge_y = self._px(10), y + self._px(_BADGE_H) // 2
        badge_w = self._draw_badge(column.media, x + pad, y)
        self._draw_text(x + pad + badge_w + self._px(10), badge_y, column.heading, (13, True), Theme.TXT, anchor="w")
        more = len(column.rows) - self.__rows
        if more > 0:
            self._draw_text(x + width - pad, badge_y, f"y {more} más", (12,), Theme.TXT_3, anchor="e")
        row_h = self._px(Metrics.START_NEWS_ROW_H)
        for index, row in enumerate(column.rows[:self.__rows]):
            self.__draw_row(row, x, y + self._px(self._HEAD_H) + index * row_h, width, row_h)

    def __draw_row(self, row: NewsItem, x: int, y: int, width: int, height: int) -> None:
        pad, icon, item = self._px(10), self._px(16), row.item
        lit = self._board.create_image(x, y, image=self._panel(width, height, 10, Theme.CARD_HOVER), anchor="nw", state="hidden")
        self._targets.append(Target((x, y, x + width, y + height), lambda: self.__on_open(item.media, item.key), lit))
        self._draw_cover(item, x + pad, y + self._px(9), Metrics.START_NEWS_POSTER, 6)
        left, middle = x + pad + self._px(Metrics.START_NEWS_POSTER[0] + 14), y + height // 2
        text_w = x + width - pad - icon - self._px(14) - left
        self._draw_text(left, middle - self._px(1), self._fitted(item.title, self._TITLE, text_w, 1), self._TITLE, Theme.TXT, anchor="sw")
        self._draw_text(left, middle + self._px(2), self._fitted(row.caption, Theme.T_UI, text_w, 1), Theme.T_UI, Theme.TXT_2)
        self._board.create_image(x + width - pad - icon // 2, middle, image=self._keep(draw_glyph("chevron", icon, self._tone(Theme.TXT_3))))

    def __draw_empty(self, column: NewsColumn, x: int, y: int, width: int, height: int) -> None:
        """El hueco de un medio sin novedades: qué pasa y, si hace falta, un botón."""
        pad, wrap = self._px(22), width - 2 * self._px(22)
        self._board.create_image(x, y, image=self._panel(width, height, Metrics.RADIUS_CARD, Theme.BG, Theme.LINE), anchor="nw")
        title_role, button_h = (16, True), self._px(38)
        # Se escribe arriba y se baja entero después: hasta entonces no se sabe cuántas líneas ocupa.
        self._draw_badge(column.media, x + pad, 0)
        title = self._draw_text(x + pad, self._px(_BADGE_H + 11), column.empty_title, title_role, Theme.TXT, width=wrap)
        text = self._draw_text(x + pad, self._board.bbox(title)[3] + self._px(6), column.empty_text, Theme.T_UI, Theme.TXT_2, width=wrap)
        used = self._board.bbox(text)[3]
        if column.empty_action is not None:
            used += self._px(14)
        total = used + (button_h if column.empty_action is not None else 0)
        top = y + (height - total) // 2
        # Son los últimos: el sello (tres piezas) y los dos textos.
        for piece in self._board.find_all()[-5:]:
            self._board.move(piece, 0, top)
        if column.empty_action is not None:
            self.__draw_button(column, x + pad, top + used, button_h)

    def __draw_button(self, column: NewsColumn, x: int, y: int, height: int) -> None:
        role = (13, True)
        width = Theme.painted_font(Theme.font(*role)).measure(column.empty_action) + 2 * self._px(16)
        self._board.create_image(x, y, image=self._panel(width, height, 9, Theme.CARD, Theme.LINE), anchor="nw")
        lit = self._board.create_image(x, y, image=self._panel(width, height, 9, Theme.CARD_HOVER, Theme.LINE), anchor="nw", state="hidden")
        self._draw_text(x + width // 2, y + height // 2, column.empty_action, role, Theme.TXT, anchor="center")
        self._targets.append(Target((x, y, x + width, y + height), lambda: self.__on_action(column.media), lit))


# ----------------------------------------------------------------------
# Pendientes de empezar
# ----------------------------------------------------------------------
@dataclass
class _Zoom:
    """Una carátula que se está viendo ampliada."""

    art: Image.Image
    #: Lo que se enseña en su lugar, y el nombre de la imagen que hay que devolverle.
    frame: ImageTk.PhotoImage
    still: str
    #: Cuánto está ampliada, de 0 a 1.
    amount: float = 0.0


class PendingBoard(_MediaBoard):
    """Una fila de carátulas con lo pendiente: las que quepan."""

    _RADIUS = 8

    def __init__(self, parent, items: Sequence[LibraryItem], on_open: OnItem, width: int, **kwargs):
        """
        :param on_open: Se llama al pulsar una carátula.
        :param width: Ancho disponible, a escala 1.
        """
        super().__init__(parent, **kwargs)
        self.__items: List[LibraryItem] = list(items)
        self.__on_open = on_open
        #: Las ampliadas, por su elemento del lienzo.
        self.__zooms: Dict[int, _Zoom] = {}
        self._start(width)

    def show(self, items: Sequence[LibraryItem]) -> None:
        """Vuelve a dibujar la fila si ha cambiado."""
        if list(items) != self.__items:
            self.__items = list(items)
            self._redraw()

    def _paint(self, width: int) -> int:
        poster_w, poster_h = (self._px(side) for side in Metrics.START_PENDING_POSTER)
        gap = self._px(Metrics.START_PENDING_GAP)
        bottom = poster_h
        self.__zooms.clear()
        for index, item in enumerate(self.__items[:max(1, (width + gap) // (poster_w + gap))]):
            x = index * (poster_w + gap)
            cover = self._draw_cover(item, x, 0, Metrics.START_PENDING_POSTER, self._RADIUS)
            self._draw_badge(item.media, x + self._px(7), self._px(7))
            title = self._draw_text(x, poster_h + self._px(7), self._fitted(item.title, (12,), poster_w, 2), (12,), Theme.TXT_2)
            bottom = max(bottom, self._board.bbox(title)[3])
            self._targets.append(Target((x, 0, x + poster_w, bottom), lambda item=item: self.__on_open(item.media, item.key),
                                        on_hover=lambda is_inside, item=item, cover=cover: self.__zoom(item, cover, is_inside)))
        return bottom

    def destroy(self) -> None:
        self.__zooms.clear()
        super().destroy()

    def __zoom(self, item: LibraryItem, cover: int, is_inside: bool) -> None:
        """Amplía una carátula, o la devuelve a su tamaño. Una de relleno no se mueve."""
        if item.poster_path is None:
            return
        pixels = (self._px(Metrics.START_PENDING_POSTER[0]), self._px(Metrics.START_PENDING_POSTER[1]))
        zoom = self.__zooms.get(cover)
        if zoom is None:
            if not is_inside:
                return
            frame = ImageTk.PhotoImage("RGBA", pixels, master=self._board)
            zoom = self.__zooms[cover] = _Zoom(self._open_cover(item, pixels), frame, self._board.itemcget(cover, "image"))
        start, end = zoom.amount, 1.0 if is_inside else 0.0

        def _step(t: float) -> None:
            if self.__zooms.get(cover) is not zoom:
                # Se ha dibujado todo otra vez mientras se movía.
                return
            zoom.amount = start + (end - start) * t
            if zoom.amount:
                zoom.frame.paste(zoomed(zoom.art, pixels, self._px(self._RADIUS), zoom.amount))
                self._board.itemconfigure(cover, image=zoom.frame)
            else:
                self._board.itemconfigure(cover, image=zoom.still)
                del self.__zooms[cover]

        animator.run(self, f"zoom{cover}", ZOOM_MS, _step)
