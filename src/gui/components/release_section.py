__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "release_section.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Las novedades de un día: su nombre a la izquierda y, a la derecha, una tarjeta por obra.

Cada tarjeta lleva la carátula, el título y los últimos capítulos, y son muchas: con
widgets, doce serían unas 350 ventanas de Tk. Aquí todo el día se dibuja en un solo
lienzo, y lo que se pulsa se decide por coordenadas.

Un lienzo a secas no se escala ni cambia de tema: por eso va dentro de un ``CTkFrame``,
que avisa de las dos cosas, y se dibuja en píxeles de pantalla.
"""

import tkinter

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from gui.components.media_icons import draw_cover_placeholder
from gui.theme import ColorToken, Metrics, Theme
from utils.utils import round_corners

#: Supermuestreo de las esquinas de las tarjetas.
_SUPERSAMPLE = 4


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


@dataclass
class _Target:
    """Una zona pulsable del lienzo, en píxeles."""

    box: Tuple[int, int, int, int]
    action: Callable[[], None]
    #: Imagen que se enseña debajo al pasar el ratón, si la zona se resalta.
    highlight: Optional[int] = None


class ReleaseSection(ctk.CTkFrame):
    """Un día de novedades, en un lienzo."""

    #: Filas de tarjetas que se ven antes de pulsar «Ver las N».
    ROWS: int = 2
    #: Espera antes de redibujar tras un cambio de ancho: arrastrar el borde de la ventana manda decenas.
    RELAYOUT_DELAY_MS: int = 60

    _CARD_PAD = 13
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
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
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
        #: Tk no guarda las imágenes de un lienzo: sin esto se quedarían en blanco.
        self.__images: List[ImageTk.PhotoImage] = []
        self.__cover_items: Dict[str, int] = {}
        #: Texto de «hace…» de cada capítulo dibujado.
        self.__ago_items: List[Tuple[int, ReleaseChapter]] = []
        self.__targets: List[_Target] = []
        self.__hovered: Optional[_Target] = None
        self.__relayout_job: Optional[str] = None
        self.__drawn_width = 0

        self.__canvas = tkinter.Canvas(self, highlightthickness=0, borderwidth=0, width=1, height=1)
        self.__canvas.grid(row=0, column=0, sticky="ew")
        self.grid_columnconfigure(0, weight=1)
        self.__canvas.bind("<Configure>", self.__on_configure)
        self.__canvas.bind("<Motion>", self.__on_motion)
        self.__canvas.bind("<Leave>", lambda _event: self.__hover(None))
        self.__canvas.bind("<Button-1>", self.__on_click)
        self.__draw(self.__px(width))

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def has_card(self, key: str) -> bool:
        """:return: True si esa obra es de este día, se vea ahora o no."""
        return any(card.key == key for card in self.__cards)

    def set_cover(self, key: str, cover: Image.Image) -> None:
        """Pone la carátula de una obra, esté dibujada o no. Vale para las que llegan tarde."""
        self.__covers[key] = cover
        item = self.__cover_items.get(key)
        if item is not None:
            self.__canvas.itemconfigure(item, image=self.__keep(self.__cover_image(key)))

    def refresh_ages(self) -> None:
        """Vuelve a decir hace cuánto salió cada capítulo, sin redibujar nada más."""
        now = datetime.now()
        for item, chapter in self.__ago_items:
            self.__canvas.itemconfigure(item, text=self.__ago(chapter, now))

    def destroy(self) -> None:
        """Destruye el lienzo y suelta sus imágenes en el hilo de Tk, que es donde hay que hacerlo."""
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
            self.__relayout_job = None
        self.__images.clear()
        self.__covers.clear()
        self.__targets.clear()
        super().destroy()

    # ------------------------------------------------------------------
    # Escala, tema y ancho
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
        if getattr(self, "_ReleaseSection__canvas", None) is not None and self.__drawn_width:
            self.__draw(self.__canvas.winfo_width() if self.__canvas.winfo_width() > 1 else self.__drawn_width)

    def __on_configure(self, event) -> None:
        if abs(event.width - self.__drawn_width) <= 1:
            return
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
        self.__relayout_job = self.after(self.RELAYOUT_DELAY_MS, self.__relayout)

    def __relayout(self) -> None:
        self.__relayout_job = None
        if self.winfo_exists() and abs(self.__canvas.winfo_width() - self.__drawn_width) > 1:
            self.__draw(self.__canvas.winfo_width())

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def __tone(self, token: ColorToken) -> str:
        """:return: El color de un par para el tema en uso."""
        return self._apply_appearance_mode(token)

    def __font(self, role: tuple) -> tuple:
        """:return: Una fuente de Theme a la escala de la pantalla."""
        return Theme.font(*role).create_scaled_tuple(self._get_widget_scaling())

    def __keep(self, image: Image.Image) -> ImageTk.PhotoImage:
        photo = ImageTk.PhotoImage(image, master=self.__canvas)
        self.__images.append(photo)
        return photo

    def __draw(self, width: int) -> None:
        """Redibuja el día entero para un ancho en píxeles."""
        self.__drawn_width = width
        self.__hovered = None
        self.__canvas.delete("all")
        self.__images.clear()
        self.__targets, self.__ago_items, self.__cover_items = [], [], {}
        self.__canvas.configure(bg=self.__tone(Theme.BG), cursor="")

        gap, left = self.__px(Metrics.RELEASE_GAP), self.__px(Metrics.RELEASE_DAY_W)
        available = width - left
        columns = max(1, (available + gap) // (self.__px(Metrics.RELEASE_CARD_MIN_W) + gap))
        card_w, card_h = (available - gap * (columns - 1)) // columns, self.__px(Metrics.RELEASE_CARD_H)
        few = self.ROWS * columns
        cards = self.__cards if self.__expanded else self.__cards[:few]

        for card in cards:
            if card.key not in self.__covers:
                cover = self.__load_cover(card.key)
                if cover is not None:
                    self.__covers[card.key] = cover

        self.__draw_day(few)
        # El fondo de la tarjeta y el resalte son iguales en todas: una imagen de cada para todo el lienzo.
        background = self.__keep(self.__panel(card_w, card_h, Metrics.RADIUS_CARD, Theme.CARD, Theme.LINE))
        text_x = self.__px(self._CARD_PAD + Metrics.RELEASE_POSTER[0] + self._TEXT_GAP)
        text_w = card_w - text_x - self.__px(self._CARD_PAD)
        line_w = text_w + self.__px(18)
        highlight = self.__keep(self.__panel(line_w, self.__px(self._LINE_H), 6, Theme.CARD_HOVER, None))
        for index, card in enumerate(cards):
            x, y = left + (index % columns) * (card_w + gap), (index // columns) * (card_h + gap)
            self.__canvas.create_image(x, y, image=background, anchor="nw")
            self.__draw_card(card, x, y, card_w, card_h, text_x, text_w, highlight)
        rows = max(1, -(-len(cards) // columns))
        self.__canvas.configure(height=rows * (card_h + gap) - gap)
        # Lo último añadido se mira antes: los capítulos van encima de su tarjeta.
        self.__targets.reverse()

        missing = [card.key for card in cards if card.key not in self.__covers]
        if missing:
            self.__on_missing(missing)

    def __draw_day(self, few: int) -> None:
        """El nombre del día, su fecha y, si no cabe todo, el enlace para verlo."""
        self.__canvas.create_text(0, self.__px(-3), text=self.__title, anchor="nw", font=self.__font(Theme.T_DAY),
                                  fill=self.__tone(Theme.TXT))
        self.__canvas.create_text(0, self.__px(27), text=self.__date_text, anchor="nw", font=self.__font((12,)),
                                  fill=self.__tone(Theme.TXT_3))
        if len(self.__cards) <= few:
            return
        text = "Ver menos" if self.__expanded else f"Ver las {len(self.__cards)}"
        family, size, style = self.__font((12,))
        link = self.__canvas.create_text(0, self.__px(58), text=text, anchor="nw", font=(family, size, f"{style} underline"),
                                         fill=self.__tone(Theme.TXT_2))
        x0, y0, x1, y1 = self.__canvas.bbox(link)
        margin = self.__px(6)
        self.__targets.append(_Target((x0 - margin, y0 - margin, x1 + margin, y1 + margin), self.__toggle_expanded))

    def __draw_card(self, card: ReleaseCard, x: int, y: int, card_w: int, card_h: int,
                    text_x: int, text_w: int, highlight: ImageTk.PhotoImage) -> None:
        canvas, pad = self.__canvas, self.__px(self._CARD_PAD)
        self.__targets.append(_Target((x, y, x + card_w, y + card_h), lambda: self.__on_open(card.key)))
        self.__cover_items[card.key] = canvas.create_image(x + pad, y + pad, image=self.__keep(self.__cover_image(card.key)),
                                                           anchor="nw")
        scaling = self._get_widget_scaling()
        title = Theme.ellipsize(card.title, Theme.font(14, True), int(text_w / scaling), 2)
        canvas.create_text(x + text_x, y + pad - self.__px(3), text=title, anchor="nw", font=self.__font((14, True)),
                           fill=self.__tone(Theme.TXT))
        canvas.create_text(x + text_x, y + pad + self.__px(35), text=card.kind, anchor="nw", font=self.__font((11,)),
                           fill=self.__tone(Theme.TXT_3))

        now, line_h = datetime.now(), self.__px(self._LINE_H)
        margin = self.__px(9)
        # Las tres líneas acaban a la altura de la carátula, haya las que haya.
        first_y = y + pad + self.__px(Metrics.RELEASE_POSTER[1]) - 3 * line_h + self.__px(3)
        for index, chapter in enumerate(card.chapters[:3]):
            line_y = first_y + index * line_h
            middle = line_y + line_h // 2
            background = canvas.create_image(x + text_x - margin, line_y, image=highlight, anchor="nw", state="hidden")
            ago = canvas.create_text(x + text_x + text_w, middle, text=self.__ago(chapter, now), anchor="e",
                                     font=self.__font((12,)), fill=self.__tone(Theme.TXT_3))
            self.__ago_items.append((ago, chapter))
            ago_w = canvas.bbox(ago)[2] - canvas.bbox(ago)[0] if canvas.bbox(ago) else 0
            label = Theme.ellipsize(chapter.label, Theme.font(13, bool(chapter.is_new)),
                                    max(40, int((text_w - ago_w) / scaling) - 8), 1)
            canvas.create_text(x + text_x, middle, text=label, anchor="w", font=self.__font((13, bool(chapter.is_new))),
                               fill=self.__tone(Theme.TXT_3 if chapter.is_new is False else Theme.TXT))
            self.__targets.append(_Target(
                (x + text_x - margin, line_y, x + text_x + text_w + margin, line_y + line_h),
                lambda chapter_key=chapter.key: self.__on_chapter(card.key, chapter_key), background))

    def __cover_image(self, key: str) -> Image.Image:
        """:return: La carátula de una obra al tamaño de la pantalla, o el relleno si aún no ha llegado."""
        size = (self.__px(Metrics.RELEASE_POSTER[0]), self.__px(Metrics.RELEASE_POSTER[1]))
        cover = self.__covers.get(key)
        if cover is None:
            cover = draw_cover_placeholder(size, 1 if self._get_appearance_mode() == "dark" else 0)
        return round_corners(cover, size, self.__px(8))

    def __panel(self, width: int, height: int, radius: int, fill: ColorToken, border: Optional[ColorToken]) -> Image.Image:
        """Un rectángulo de esquinas redondeadas y suaves, que un lienzo de Tk no sabe hacer.

        :param radius: Radio a escala 1.
        :param border: Color del borde de 1 px, o None para no ponerlo.
        """
        big = (width * _SUPERSAMPLE, height * _SUPERSAMPLE)
        image = Image.new("RGBA", big, (0, 0, 0, 0))
        ImageDraw.Draw(image).rounded_rectangle(
            (0, 0, big[0] - 1, big[1] - 1), radius=self.__px(radius) * _SUPERSAMPLE, fill=self.__tone(fill),
            outline=self.__tone(border) if border is not None else None,
            width=self.__px(1) * _SUPERSAMPLE if border is not None else 0)
        return image.resize((width, height), Image.LANCZOS)

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __target_at(self, x: int, y: int) -> Optional[_Target]:
        return next((target for target in self.__targets
                     if target.box[0] <= x < target.box[2] and target.box[1] <= y < target.box[3]), None)

    def __on_motion(self, event) -> None:
        self.__hover(self.__target_at(event.x, event.y))

    def __hover(self, target: Optional[_Target]) -> None:
        """Pone la mano y resalta la línea que hay bajo el puntero, y apaga la anterior."""
        if target is self.__hovered:
            return
        if self.__hovered is not None and self.__hovered.highlight is not None:
            self.__canvas.itemconfigure(self.__hovered.highlight, state="hidden")
        self.__hovered = target
        if target is not None and target.highlight is not None:
            self.__canvas.itemconfigure(target.highlight, state="normal")
        self.__canvas.configure(cursor="hand2" if target is not None else "")

    def __on_click(self, event) -> None:
        target = self.__target_at(event.x, event.y)
        if target is not None:
            target.action()

    def __toggle_expanded(self) -> None:
        self.__expanded = not self.__expanded
        self.__draw(self.__drawn_width)
