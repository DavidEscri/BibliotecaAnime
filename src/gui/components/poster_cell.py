__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "poster_cell.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una celda de ``PosterGrid``: póster, sello, título y pie, dibujados en un solo lienzo.

Lo único que es un widget aparte es la fila libre que construye la vista (las estrellas de
«Favoritos»), porque se pulsa por su cuenta. La celda le deja el hueco entre el título y el pie.
"""

from typing import Callable, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageTk

from gui.animation import FADE_MS, ZOOM_MS, animator
from gui.components.adult_sign import cover_sign, sign_place
from gui.components.cover_motion import flattened, image_for, zoomed
from gui.components.painted_frame import PaintedFrame
from gui.theme import Metrics, Theme

#: Alto mínimo de un renglón de apoyo, que se escribe arriba.
_LABEL_H = 28
#: Lo que se separa el título del póster, la fila libre del título y el pie de lo que tenga encima.
_TITLE_GAP, _EXTRA_GAP, _FOOTER_GAP = 8, 7, 4
#: La señal «+18» cuando va delante de un sello: su lado, cuánto asoma por la izquierda y lo que se separa del glifo.
_SEAL_SIGN, _SEAL_SIGN_OUT, _SEAL_SIGN_GAP = 28, 4, 6


class PosterCell(PaintedFrame):
    """Una obra de la rejilla. Mide lo que su contenido, y se pulsa entera menos el sello."""

    #: Alto del sello superpuesto. El radio es la mitad (píldora = alto / 2).
    BADGE_H: int = 20

    #: Separación del sello a las dos esquinas del póster. Arriba a la
    #: **izquierda**, que es donde lo pone el diseño: es la esquina por la que se
    #: empieza a leer y la que menos tapa de una carátula.
    BADGE_INSET: int = 8

    #: Alto reservado para el título. Dos líneas de `T_UI` más el interlineado:
    #: fijarlo es lo que mantiene alineadas las celdas de una misma fila cuando
    #: unos títulos ocupan una línea y otros dos.
    TITLE_H: int = 38

    def __init__(self, parent, poster: ctk.CTkImage, title: str, footer: Optional[str] = None,
                 badge: Optional[str] = None, badge_icon: Optional[ctk.CTkImage] = None,
                 on_click: Optional[Callable[[], None]] = None,
                 load_art: Callable[[], Optional[Image.Image]] = lambda: None, is_adult: bool = False):
        """
        :param poster: Póster ya reducido; su tamaño es el ancho de la celda.
        :param title: Título, con los saltos ya puestos para que quepa.
        :param footer: Línea de apoyo bajo todo lo demás.
        :param badge: Texto del sello superpuesto al póster, y el glifo que va delante.
        :param on_click: Se llama al pulsar la celda. Sin él no responde al ratón.
        :param load_art: Da la carátula sin reducir, o None si no la hay. Se llama al
            pasar el ratón, para ampliarla, y no se conserva después.
        :param is_adult: Si lleva la señal «+18», que se junta con el sello si lo hay.
        """
        self.__poster: Optional[ctk.CTkImage] = poster
        self.__poster_size: Tuple[int, int] = poster.cget("size")
        self.__title = title
        self.__footer = footer
        self.__badge = badge
        self.__badge_icon = badge_icon
        self.__on_click = on_click
        self.__load_art = load_art
        self.__is_adult = is_adult
        #: Cuánto está ampliado el póster, de 0 a 1, y de dónde sale mientras lo está.
        self.__zoom = 0.0
        self.__art: Optional[Image.Image] = None
        #: El póster en el lienzo y lo que se enseña en su lugar mientras se mueve.
        self.__poster_item: Optional[int] = None
        self.__frame: Optional[ImageTk.PhotoImage] = None
        #: Dónde ha quedado el sello, en píxeles: es lo único que no se pulsa.
        self.__badge_box: Tuple[int, int, int, int] = (0, 0, 0, 0)
        #: Ancho que pide el contenido, en píxeles: el del póster, o el del pie si es más largo.
        self.__content_width: int = 0
        super().__init__(parent, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__fit()
        if on_click is not None:
            self.bind("<Button-1>", self.__handle_click)
            self.bind("<Enter>", lambda _event: self.__zoom_to(1.0))
            self.bind("<Leave>", lambda _event: self.__zoom_to(0.0))
            self.configure(cursor="hand2")

    def add_extra(self, widget: ctk.CTkBaseClass) -> None:
        """Coloca la fila libre entre el título y el pie, y la celda crece lo que mida."""
        widget.grid(row=1, column=0, pady=(_EXTRA_GAP, 0))

    def set_poster(self, poster: ctk.CTkImage) -> None:
        """Cambia el póster por otro del mismo tamaño, que acaba de llegar: aparece con un fundido."""
        before, self.__poster = self.__poster, poster
        animator.cancel(self, "zoom")
        self.__zoom, self.__art = 0.0, None
        if self.__poster_item is None:
            return
        tone, pixels = 0 if self._get_appearance_mode() == "light" else 1, self.__scaled(self.__poster_size)
        start, end = (flattened(image_for(image, tone, pixels), self._tone(self._bg_color)) for image in (before, poster))
        animator.run(self, "poster", FADE_MS, lambda t: self.__show_frame(Image.blend(start, end, t) if t < 1 else None))

    def destroy(self) -> None:
        """Destruye la celda y suelta sus imágenes en el hilo de Tk."""
        super().destroy()
        self.__poster = self.__badge_icon = self.__frame = self.__art = None

    # ------------------------------------------------------------------
    # Movimiento
    # ------------------------------------------------------------------
    def __show_frame(self, frame: Optional[Image.Image]) -> None:
        """Enseña un dibujo donde va el póster; con None, vuelve a él."""
        if frame is None:
            self.__frame = None
            self._repaint()
            return
        if self.__frame is None or (self.__frame.width(), self.__frame.height()) != frame.size:
            self.__frame = ImageTk.PhotoImage(frame, master=self)
        else:
            self.__frame.paste(frame)
        self._canvas.itemconfigure(self.__poster_item, image=self.__frame)

    def __zoom_to(self, end: float) -> None:
        """Amplía el póster, o lo devuelve a su tamaño."""
        if self.__poster_item is None:
            return
        if self.__art is None and end:
            self.__art = self.__load_art()
        if self.__art is None:
            return
        # Si estaba apareciendo, ya está: se amplía el definitivo.
        animator.cancel(self, "poster")
        start = self.__zoom

        def _step(t: float) -> None:
            self.__zoom = start + (end - start) * t
            if self.__zoom:
                self.__show_frame(zoomed(self.__art, self.__scaled(self.__poster_size), self._px(Metrics.RADIUS_POSTER),
                                         self.__zoom, self._tone(self._bg_color)))
            else:
                self.__art = None
                self.__show_frame(None)

        animator.run(self, "zoom", ZOOM_MS, _step)

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    # ------------------------------------------------------------------
    # Medidas
    # ------------------------------------------------------------------
    def __scaled(self, size: Tuple[int, int]) -> Tuple[int, int]:
        """:return: Lo que mide en pantalla una imagen, redondeado como lo hace CustomTkinter."""
        scaling = self._get_widget_scaling()
        return round(size[0] * scaling), round(size[1] * scaling)

    def __fit(self) -> None:
        """Pide el sitio que ocupa el contenido, dejando libre la fila de en medio, y lo redibuja si ya lo estaba."""
        width, poster_height = self.__scaled(self.__poster_size)
        title_height = max(self._px(self.TITLE_H), self.__measure_title()[1])
        head, foot = poster_height + self._px(_TITLE_GAP) + title_height, 0
        if self.__footer:
            font = self._font_of(Theme.font(*Theme.T_META))
            width = max(width, self._text_width(font, self.__footer))
            foot = self._px(_FOOTER_GAP) + self.__footer_height(font)
        self.__content_width = width
        scaling = self._get_widget_scaling()
        # Con una fila libre manda la rejilla, y sin ella, el tamaño pedido.
        self._set_dimensions(width / scaling, (head + foot) / scaling)
        self.grid_columnconfigure(0, minsize=width)
        self.grid_rowconfigure(0, minsize=head)
        self.grid_rowconfigure(2, minsize=foot)

    def __footer_height(self, font: tuple) -> int:
        return max(self._px(_LABEL_H), self._line_height(font))

    def __measure_title(self) -> Tuple[int, int]:
        """:return: Ancho y alto del título, en píxeles."""
        return self._text_size(self._font_of(Theme.font(*Theme.T_UI)), self.__title, self._px(self.__poster_size[0]))

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int, height: int) -> None:
        # Si la columna es más estrecha que un pie muy largo, se corta por la derecha.
        width = self.__content_width
        poster_width, poster_height = self.__scaled(self.__poster_size)
        left = (width - poster_width) // 2
        self.__poster_item = self._draw_image(left, 0, self.__poster)
        if self.__frame is not None:
            self._canvas.itemconfigure(self.__poster_item, image=self.__frame)
        if self.__badge:
            self.__paint_badge(left + self._px(self.BADGE_INSET), self._px(self.BADGE_INSET))
        elif self.__is_adult:
            side, inset = sign_place(self.__poster_size[0])
            self._draw_image(left + self._px(inset), self._px(inset), cover_sign(side, self._get_widget_scaling()))
        self._draw_text((width - self.__measure_title()[0]) // 2, poster_height + self._px(_TITLE_GAP), self.__title,
                        self._font_of(Theme.font(*Theme.T_UI)), Theme.TXT_2, wrap=self._px(self.__poster_size[0]), justify="center")
        if self.__footer:
            font = self._font_of(Theme.font(*Theme.T_META))
            self._draw_text((width - self._text_width(font, self.__footer)) // 2, height - self.__footer_height(font),
                            self.__footer, font, Theme.TXT_3)

    def __paint_badge(self, x: int, y: int) -> None:
        """El sello: el glifo del estado y su texto, sobre una píldora siempre oscura."""
        font, scaling = self._font_of(Theme.font(*Theme.T_META)), self._get_widget_scaling()
        icon_width, icon_height = self.__scaled(self.__badge_icon.cget("size")) if self.__badge_icon is not None else (0, 0)
        line_height, pad = self._line_height(font), self._px(Metrics.pill_radius(self.BADGE_H))
        content_height = max(icon_height, line_height)
        # Con la señal, el sello empieza por debajo de ella y su contenido, detrás.
        out = self._px(_SEAL_SIGN_OUT) if self.__is_adult else 0
        lead = self._px(_SEAL_SIGN + _SEAL_SIGN_GAP) - out if self.__is_adult else pad
        x += out
        width = lead + icon_width + self._text_width(font, self.__badge) + pad
        height = max(self._px(self.BADGE_H), content_height)
        top = y + (height - content_height) // 2
        self.__badge_box = (x, y, x + width, y + height)
        if not self.__is_adult:
            self._draw_rectangle(x, y, width, height, self._bg_color)
        self._draw_box(x, y, width, height, Metrics.pill_radius(self.BADGE_H) * scaling, Theme.BADGE_BG)
        if self.__badge_icon is not None:
            self._draw_image(x + lead, top + (content_height - icon_height) // 2, self.__badge_icon)
        self._draw_text(x + lead + icon_width, top + (content_height - line_height) // 2, self.__badge, font, Theme.BADGE_INK)
        if self.__is_adult:
            scaled_side = round(_SEAL_SIGN * scaling)
            self._draw_image(x - out, y + (height - scaled_side) // 2, cover_sign(_SEAL_SIGN, scaling))

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __handle_click(self, event) -> None:
        left, top, right, bottom = self.__badge_box
        if not (left <= event.x < right and top <= event.y < bottom):
            # Al esconderse la vista no llega ningún <Leave>: sin esto seguiría ampliado al volver.
            self.__zoom_to(0.0)
            self.__on_click()
