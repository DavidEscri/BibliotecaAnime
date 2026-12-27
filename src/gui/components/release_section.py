__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "release_section.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Las novedades de un día: su nombre a la izquierda y, a la derecha, una tarjeta por obra.

Cada tarjeta lleva la carátula, el título y los últimos capítulos, y son muchas: con
widgets, doce serían unas 350 ventanas de Tk. Todo el día se dibuja en un ``CanvasBoard``.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageTk

from gui.animation import FADE_MS, animator
from gui.components.canvas_board import CanvasBoard, Target
from gui.components.cover_motion import flattened
from gui.components.media_icons import draw_cover_placeholder
from gui.theme import Metrics, Theme
from utils.utils import round_corners


@dataclass(frozen=True)
class ReleaseChapter:
    """Un capítulo de una tarjeta. La fecha se guarda tal cual: cuánto hace se dice al pintar."""

    key: str
    label: str
    published_at: Optional[str]
    released_at: Optional[str]
    #: True si lo sigues y no lo has leído, False si ya lo has leído y None si no es de tu biblioteca.
    is_new: Optional[bool]


@dataclass(frozen=True)
class ReleaseCard:
    """Una obra con capítulos recientes."""

    key: str
    title: str
    #: Formato y estado en la biblioteca: «Manga · leyendo».
    kind: str
    chapters: Tuple[ReleaseChapter, ...]
    #: Si su carátula lleva la señal «+18».
    is_adult: bool = False


class ReleaseSection(CanvasBoard):
    """Un día de novedades."""

    #: Filas de tarjetas que se ven antes de pulsar «Ver las N».
    ROWS: int = 2

    _CARD_PAD = 13
    _COVER_RADIUS = 8
    _TEXT_GAP = 16
    _LINE_H = 28

    def __init__(self, parent, title: str, date_text: str, cards: Sequence[ReleaseCard],
                 ago: Callable[[ReleaseChapter, datetime], str],
                 on_open: Callable[[str], None],
                 on_chapter: Callable[[str, str], None],
                 load_cover: Callable[[str], Optional[Image.Image]],
                 on_missing: Callable[[List[str]], None],
                 width: int, **kwargs):
        """Dibuja el día.

        :param title: «Hoy» o «Ayer».
        :param date_text: Su fecha, debajo.
        :param cards: Todas las obras del día. De entrada se ven ROWS filas.
        :param ago: Dice hace cuánto salió un capítulo.
        :param on_open: Recibe el ``key`` de la obra al pulsar su tarjeta.
        :param on_chapter: Recibe el de la obra y el del capítulo al pulsar uno.
        :param load_cover: Da la carátula de una obra si ya está en disco, o None.
        :param on_missing: Recibe los ``key`` de las que se acaban de dibujar sin ella, para bajarlas.
        :param width: Ancho disponible, a escala 1, para no dibujar dos veces al nacer.
        """
        super().__init__(parent, **kwargs)
        self.__title = title
        self.__date_text = date_text
        self.__cards = list(cards)
        self.__ago = ago
        self.__on_open = on_open
        self.__on_chapter = on_chapter
        self.__load_cover = load_cover
        self.__on_missing = on_missing
        self.__expanded = False
        #: Carátula de cada obra, ya cargada pero sin reducir.
        self.__covers: Dict[str, Image.Image] = {}
        self.__cover_items: Dict[str, int] = {}
        #: Texto de «hace…» de cada capítulo dibujado.
        self.__ago_items: List[Tuple[int, ReleaseChapter]] = []
        self._start(width)

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def has_card(self, key: str) -> bool:
        """:return: True si esa obra es de este día, se vea ahora o no."""
        return any(card.key == key for card in self.__cards)

    def set_cover(self, key: str, cover: Image.Image) -> None:
        """Pone la carátula de una obra, esté dibujada o no. Vale para las que llegan tarde, que aparecen con un fundido."""
        item = self.__cover_items.get(key)
        before = flattened(self.__cover_image(key), self._tone(Theme.CARD)) if item is not None else None
        self.__covers[key] = cover
        if item is None:
            return
        self._forget_zoom(item)
        after, photo = flattened(self.__cover_image(key), self._tone(Theme.CARD)), self._keep(before)
        self._board.itemconfigure(item, image=photo)

        def _step(t: float) -> None:
            # Si se ha dibujado todo otra vez, la definitiva ya está puesta.
            if self.__cover_items.get(key) == item:
                photo.paste(Image.blend(before, after, t))

        animator.run(self, f"cover{key}", FADE_MS, _step)

    def refresh_ages(self) -> None:
        """Vuelve a decir hace cuánto salió cada capítulo, sin redibujar nada más."""
        now = datetime.now()
        for item, chapter in self.__ago_items:
            self._board.itemconfigure(item, text=self.__ago(chapter, now))

    def destroy(self) -> None:
        self.__covers.clear()
        super().destroy()

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int) -> int:
        self.__ago_items, self.__cover_items = [], {}
        gap, left = self._px(Metrics.RELEASE_GAP), self._px(Metrics.RELEASE_DAY_W)
        available = width - left
        columns = max(1, (available + gap) // (self._px(Metrics.RELEASE_CARD_MIN_W) + gap))
        card_w, card_h = (available - gap * (columns - 1)) // columns, self._px(Metrics.RELEASE_CARD_H)
        few = self.ROWS * columns
        cards = self.__cards if self.__expanded else self.__cards[:few]

        for card in cards:
            if card.key not in self.__covers:
                cover = self.__load_cover(card.key)
                if cover is not None:
                    self.__covers[card.key] = cover

        self.__draw_day(few)
        background = self._panel(card_w, card_h, Metrics.RADIUS_CARD, Theme.CARD, Theme.LINE)
        text_x = self._px(self._CARD_PAD + Metrics.RELEASE_POSTER[0] + self._TEXT_GAP)
        text_w = card_w - text_x - self._px(self._CARD_PAD)
        line_w = text_w + self._px(18)
        highlight = self._panel(line_w, self._px(self._LINE_H), 6, Theme.CARD_HOVER)
        for index, card in enumerate(cards):
            x, y = left + (index % columns) * (card_w + gap), (index // columns) * (card_h + gap)
            self._board.create_image(x, y, image=background, anchor="nw")
            self.__draw_card(card, x, y, card_w, card_h, text_x, text_w, highlight)
        rows = max(1, -(-len(cards) // columns))
        missing = [card.key for card in cards if card.key not in self.__covers]
        if missing:
            self.__on_missing(missing)
        return rows * (card_h + gap) - gap

    def __draw_day(self, few: int) -> None:
        """El nombre del día, su fecha y, si no cabe todo, el enlace para verlo."""
        self._board.create_text(0, self._px(-3), text=self.__title, anchor="nw", font=self._text_font(Theme.T_DAY),
                                fill=self._tone(Theme.TXT))
        self._board.create_text(0, self._px(27), text=self.__date_text, anchor="nw", font=self._text_font((12,)),
                                fill=self._tone(Theme.TXT_3))
        if len(self.__cards) <= few:
            return
        text = "Ver menos" if self.__expanded else f"Ver las {len(self.__cards)}"
        family, size, style = self._text_font((12,))
        link = self._board.create_text(0, self._px(58), text=text, anchor="nw", font=(family, size, f"{style} underline"),
                                       fill=self._tone(Theme.TXT_2))
        x0, y0, x1, y1 = self._board.bbox(link)
        margin = self._px(6)
        self._targets.append(Target((x0 - margin, y0 - margin, x1 + margin, y1 + margin), self.__toggle_expanded))

    def __draw_card(self, card: ReleaseCard, x: int, y: int, card_w: int, card_h: int,
                    text_x: int, text_w: int, highlight: ImageTk.PhotoImage) -> None:
        canvas, pad = self._board, self._px(self._CARD_PAD)
        cover = self.__cover_items[card.key] = canvas.create_image(
            x + pad, y + pad, image=self._keep(self.__cover_image(card.key)), anchor="nw")
        if card.is_adult:
            self._draw_adult_sign(x + pad, y + pad, Metrics.RELEASE_POSTER[0])

        def _on_hover(is_inside: bool) -> None:
            self._zoom(cover, is_inside, Metrics.RELEASE_POSTER, self._COVER_RADIUS, Theme.CARD,
                       lambda: self.__covers.get(card.key))

        self._targets.append(Target((x, y, x + card_w, y + card_h), lambda: self.__on_open(card.key), on_hover=_on_hover))
        scaling = self._get_widget_scaling()
        title = Theme.ellipsize(card.title, Theme.font(14, True), int(text_w / scaling), 2)
        canvas.create_text(x + text_x, y + pad - self._px(3), text=title, anchor="nw", font=self._text_font((14, True)),
                           fill=self._tone(Theme.TXT))
        canvas.create_text(x + text_x, y + pad + self._px(35), text=card.kind, anchor="nw", font=self._text_font((11,)),
                           fill=self._tone(Theme.TXT_3))

        now, line_h = datetime.now(), self._px(self._LINE_H)
        margin = self._px(9)
        # Las tres líneas acaban a la altura de la carátula, haya las que haya.
        first_y = y + pad + self._px(Metrics.RELEASE_POSTER[1]) - 3 * line_h + self._px(3)
        for index, chapter in enumerate(card.chapters[:3]):
            line_y = first_y + index * line_h
            middle = line_y + line_h // 2
            background = canvas.create_image(x + text_x - margin, line_y, image=highlight, anchor="nw", state="hidden")
            ago = canvas.create_text(x + text_x + text_w, middle, text=self.__ago(chapter, now), anchor="e",
                                     font=self._text_font((12,)), fill=self._tone(Theme.TXT_3))
            self.__ago_items.append((ago, chapter))
            ago_w = canvas.bbox(ago)[2] - canvas.bbox(ago)[0] if canvas.bbox(ago) else 0
            label = Theme.ellipsize(chapter.label, Theme.font(13, bool(chapter.is_new)),
                                    max(40, int((text_w - ago_w) / scaling) - 8), 1)
            canvas.create_text(x + text_x, middle, text=label, anchor="w", font=self._text_font((13, bool(chapter.is_new))),
                               fill=self._tone(Theme.TXT_3 if chapter.is_new is False else Theme.TXT))
            self._targets.append(Target(
                (x + text_x - margin, line_y, x + text_x + text_w + margin, line_y + line_h),
                lambda chapter_key=chapter.key: self.__on_chapter(card.key, chapter_key), background, _on_hover))

    def __cover_image(self, key: str) -> Image.Image:
        """:return: La carátula de una obra al tamaño de la pantalla, o el relleno si aún no ha llegado."""
        size = (self._px(Metrics.RELEASE_POSTER[0]), self._px(Metrics.RELEASE_POSTER[1]))
        cover = self.__covers.get(key)
        if cover is None:
            cover = draw_cover_placeholder(size, self._theme_index)
        return round_corners(cover, size, self._px(self._COVER_RADIUS))

    def __toggle_expanded(self) -> None:
        self.__expanded = not self.__expanded
        self._redraw()
