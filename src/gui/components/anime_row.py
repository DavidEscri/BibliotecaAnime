__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "anime_row.py"
__version__ = "0.8"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Fila en cascada de una vista de biblioteca: la unidad de «Viendo» y «Pendientes».

Una fila responde a «¿qué es esto y por dónde voy?» sin abrir la ficha: póster,
título, géneros, progreso y de qué proveedor es la fila. Al pasar el ratón
aparece una acción a la derecha —«Episodio N →» en Viendo, «Empezar» en
Pendientes— para saltar sin dar el rodeo por la ficha.

Estas dos vistas son las que sirven para elegir qué ver ahora, y por eso
enseñan progreso en vez de una miniatura más grande.

Todo se dibuja en el lienzo del cuerpo, menos la píldora de acción, que es un botón
de verdad y no existe hasta que se pasa el ratón por la fila.

Dos cosas que conviene no deshacer:

- ⚠️ **El progreso sale de la biblioteca, nunca de la red.** Pedirlo al proveedor
  dejaría la vista en blanco sin conexión, que es justo cuando más se usa.
- ⚠️ **El hover no puede fiarse de un solo ``<Leave>``.** Tk manda ``Leave`` al
  marco cuando el puntero entra en uno de sus hijos, así que el resaltado
  parpadearía y la acción aparecería y desaparecería sola. Se comprueba la
  posición real del puntero antes de apagar nada (``__pointer_inside()``).
"""
import math

from dataclasses import dataclass
from typing import Callable, Optional, Tuple

import customtkinter as ctk

from gui.components.adult_sign import cover_sign, sign_place
from gui.components.media_icons import item_poster
from gui.components.painted_frame import PaintedFrame
from gui.library_item import LibraryItem, Progress
from gui.theme import ANIME_ACCENT, Accent, ColorToken, Metrics, Theme
from utils.utils import refactor_genre_text

#: Aire de la fila: por los lados, entre la carátula y los textos y la columna derecha, y por arriba y por abajo.
_PAD_X = 12
_GAP_X = 18
_PAD_Y = 16
#: Alto de cada texto, y del aviso de novedades, que va más pegado.
_LABEL_H = 28
_NEWS_H = 18
#: Separación entre el título, los géneros y el progreso.
_GENRES_GAP = 7
_PROGRESS_GAP = 11
#: Entre la barra de progreso y su leyenda, y entre el proveedor y la acción.
_CAPTION_GAP = 11
_ACTION_GAP = 14
#: Grosor de la línea que separa dos filas.
_SEPARATOR_H = 1


def _pixels(logical: float, scaling: float) -> int:
    """:return: Una medida a escala 1, en píxeles, como ``PaintedFrame._px()`` pero sin tener aún el widget."""
    return math.floor(logical * scaling + 0.5)


def _body_height(scaling: float, poster_size: Tuple[int, int], show_progress: bool) -> int:
    """:return: Alto en píxeles de lo que se resalta de una fila. No depende de la obra."""
    texts = 2 * _pixels(_LABEL_H, scaling) + _pixels(_GENRES_GAP, scaling)
    if show_progress:
        texts += _pixels(_PROGRESS_GAP, scaling) + _pixels(_LABEL_H, scaling)
    return max(round(poster_size[1] * scaling) + 2 * _pixels(_PAD_Y, scaling), texts)


@dataclass
class RowAction:
    """Acción que aparece a la derecha de la fila al pasar el ratón.

    :param text: lo que se lee en la píldora («Episodio 13 →»).
    :param command: recibe el ``key`` de la obra.
    """
    text: str
    command: Callable[[str], None]


class _RowBody(PaintedFrame):
    """Lo que se resalta de la fila, con todo lo que lleva dibujado. No sabe de clics."""

    def __init__(self, parent, item: LibraryItem, poster_size: Tuple[int, int], text_width: int, meta_width: int,
                 progress_width: int, action_height: int, accent: Accent, on_paint: Callable[[], None], height: float):
        """
        :param text_width: Ancho al que se recortan el título y los géneros.
        :param meta_width: Ancho de la columna del proveedor.
        :param on_paint: Se llama cada vez que se dibuja, con ``action_place`` ya puesto al día.
        """
        self.__poster: Optional[ctk.CTkImage] = item_poster(item, poster_size, Metrics.RADIUS_CONTROL)
        self.__poster_size = poster_size
        self.__is_adult = item.is_adult
        # Una sola línea: en una cascada el título compite con el progreso y dos
        # líneas descuadran la fila entera.
        self.__title = Theme.ellipsize(item.title, Theme.font(*Theme.T_ROW), text_width, 1)
        genres = " · ".join(refactor_genre_text(genre).upper() for genre in item.genres)
        self.__genres = Theme.ellipsize(genres, Theme.font(*Theme.T_META), text_width, 1)
        self.__meta_width = meta_width
        self.__progress_width = progress_width
        self.__action_height = action_height
        self.__accent = accent
        self.__on_paint = on_paint
        self.__progress: Optional[Progress] = None
        #: Hasta dónde llega la barra; None mientras no se haya sabido nunca el total.
        self.__fraction: Optional[float] = None
        self.__meta = ""
        self.__action_width: Optional[int] = None
        #: Si la columna derecha tiene la línea del aviso. Una vez puesta, su hueco no se quita.
        self.__has_news = False
        #: Dónde va la píldora de acción, en píxeles; None si no lleva o si aún no se ha dibujado.
        self.action_place: Optional[Tuple[int, int]] = None
        #: Se llama con el color del fondo mientras cambia, para la píldora que va encima.
        self.on_background: Callable[[ColorToken | str], None] = lambda color: None
        super().__init__(parent, width=1, height=height, corner_radius=Metrics.RADIUS_POSTER, fg_color=Theme.TRANSPARENT)

    def set_lit(self, is_lit: bool) -> None:
        """Enciende o apaga el fondo."""
        self._fade_to(Theme.CARD_HOVER if is_lit else Theme.TRANSPARENT, Metrics.RADIUS_POSTER)

    def _on_background(self, color: ColorToken | str) -> None:
        self.on_background(color)

    def destroy(self) -> None:
        # Aquí, y no cuando pase el recolector: soltar una imagen de Tk hay que hacerlo en su hilo.
        self.__poster = None
        super().destroy()

    def set_contents(self, progress: Optional[Progress], meta: str, action_width: Optional[int]) -> None:
        """Cambia lo que depende de por dónde se va, y lo repinta.

        :param progress: None si la fila no enseña progreso.
        :param meta: Texto de la columna derecha.
        :param action_width: Ancho que se reserva a la acción, o None si no lleva.
        """
        self.__progress, self.__meta, self.__action_width = progress, meta, action_width
        if progress is not None and progress.total:
            self.__fraction = min(max(progress.fraction, 0), 1)
        self.__has_news = self.__has_news or bool(progress is not None and progress.news)
        self._repaint()

    # ------------------------------------------------------------------
    # Medidas, en píxeles
    # ------------------------------------------------------------------
    def __label_height(self, font: tuple, height: int = _LABEL_H) -> int:
        return max(self._px(height), self._line_height(font))

    def __poster_pixels(self) -> Tuple[int, int]:
        scaling = self._get_widget_scaling()
        return round(self.__poster_size[0] * scaling), round(self.__poster_size[1] * scaling)

    def __texts_height(self) -> int:
        meta_height = self.__label_height(self._font_of(Theme.font(*Theme.T_META)))
        height = self.__label_height(self._font_of(Theme.font(*Theme.T_ROW))) + self._px(_GENRES_GAP) + meta_height
        return height if self.__progress is None else height + self._px(_PROGRESS_GAP) + meta_height

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int, height: int) -> None:
        poster_width, poster_height = self.__poster_pixels()
        poster_y = (height - poster_height) // 2
        self._draw_image(self._px(_PAD_X), poster_y, self.__poster)
        if self.__is_adult:
            side, inset = sign_place(self.__poster_size[0])
            self._draw_image(self._px(_PAD_X + inset), poster_y + self._px(inset), cover_sign(side, self._get_widget_scaling()))

        meta_font = self._font_of(Theme.font(*Theme.T_META))
        news_font = self._font_of(Theme.font(Theme.T_META[0], True))
        news = self.__progress.news if self.__progress is not None else ""
        meta_width = max(self._px(self.__meta_width), self._text_width(meta_font, self.__meta),
                         self._text_width(news_font, news) if news else 0)
        action_width = self._px(self.__action_width) if self.__action_width is not None else 0
        texts_x = self._px(_PAD_X) + poster_width + self._px(_GAP_X)
        right_width = meta_width + (self._px(_ACTION_GAP) + action_width if action_width else 0)
        # Si la ventana es muy estrecha, los textos ceden hasta quedarse en nada y la columna se sale.
        right_x = max(width - self._px(_PAD_X) - right_width, texts_x + self._px(_GAP_X))

        self.__paint_texts(texts_x, right_x - self._px(_GAP_X), width, height)
        self.__paint_right(right_x, meta_width, height, meta_font, news, news_font)
        self.__on_paint()

    def __paint_texts(self, x: int, limit: int, width: int, height: int) -> None:
        """Título, géneros y progreso.

        :param limit: Hasta dónde llegan. Lo que se pase, se corta ahí.
        """
        title_font, meta_font = self._font_of(Theme.font(*Theme.T_ROW)), self._font_of(Theme.font(*Theme.T_META))
        texts_height = self.__texts_height()
        top = y = (height - texts_height) // 2
        self.__text_in_label(x, y, self.__title, title_font, Theme.TXT)
        y += self.__label_height(title_font) + self._px(_GENRES_GAP)
        self.__text_in_label(x, y, self.__genres, meta_font, Theme.TXT_3)
        right = x + max(self._text_width(title_font, self.__title), self._text_width(meta_font, self.__genres))
        if self.__progress is not None:
            y += self.__label_height(meta_font) + self._px(_PROGRESS_GAP)
            right = max(right, self.__paint_progress(x, y, meta_font))
        if right > limit:
            # Un lienzo no recorta: se tapa con el fondo. Las piezas se redondean a pares hacia abajo.
            fill = self._bg_color if self._fg_color == Theme.TRANSPARENT else self._fg_color
            self._draw_box(limit, top, width - limit + 1, texts_height + 1, 0, fill)

    def __paint_progress(self, x: int, y: int, font: tuple) -> int:
        """La barra, si se ha sabido el total, y su leyenda.

        :return: Hasta dónde llegan, en píxeles.
        """
        scaling, label_height = self._get_widget_scaling(), self.__label_height(font)
        if self.__fraction is not None:
            bar_height = self._px(Metrics.PROGRESS_H)
            self._draw_bar(x, y + (label_height - bar_height) // 2, self.__progress_width * scaling,
                           Metrics.PROGRESS_H * scaling, Metrics.PROGRESS_RADIUS * scaling,
                           self.__fraction, Theme.LINE, self.__accent.base)
            x += self._px(self.__progress_width)
        x += self._px(_CAPTION_GAP)
        self.__text_in_label(x, y, self.__progress.caption, font, Theme.TXT_3)
        return x + self._text_width(font, self.__progress.caption)

    def __paint_right(self, x: int, column_width: int, height: int, font: tuple, news: str, news_font: tuple) -> None:
        """El proveedor o lo que lo sustituya, el aviso de novedades debajo y el hueco de la acción."""
        label_height = self.__label_height(font)
        action_height = self._px(self.__action_height) if self.__action_width is not None else 0
        if self.__has_news:
            first_row, block = label_height, label_height + self.__label_height(news_font, _NEWS_H)
        else:
            first_row = block = max(label_height, action_height)
        top = (height - block) // 2
        self.__text_in_label(x + column_width, top + (first_row - label_height) // 2, self.__meta, font, Theme.TXT_3, "ne")
        if news:
            self.__text_in_label(x + column_width, top + label_height, news, news_font, self.__accent.base, "ne", _NEWS_H)
        # El hueco se reserva siempre, para que la fila no se mueva cuando aparece la píldora.
        self.action_place = ((x + column_width + self._px(_ACTION_GAP), top + (block - action_height) // 2)
                             if self.__action_width is not None else None)

    def __text_in_label(self, x: int, y: int, text: str, font: tuple, color, anchor: str = "nw",
                        height: int = _LABEL_H) -> None:
        """Un renglón centrado en el alto de su etiqueta."""
        offset = (self.__label_height(font, height) - self._line_height(font)) // 2
        self._draw_text(x, y + offset, text, font, color, anchor)


class AnimeRow(PaintedFrame):
    """Una fila de la cascada.

    «Pendientes» la reutiliza con ``poster_size=Metrics.ROW_PENDING_POSTER``,
    ``show_progress=False`` —lo pendiente no tiene progreso que enseñar— y
    ``meta_text`` para poner «N episodios · Proveedor» donde iría el proveedor.
    """

    #: Ancho de la barra de progreso. El diseño deja el conjunto en 340 px
    #: contando la leyenda de al lado.
    PROGRESS_W: int = 210
    #: Ancho reservado al nombre del proveedor y al hueco de la acción. Son anchos
    #: fijos para que las dos columnas queden alineadas de una fila a otra: si no,
    #: «Episodio 9 →» y «Episodio 1164 →» corren el proveedor de sitio.
    PROVIDER_W: int = 90
    #: Ancho de la columna derecha cuando lleva ``meta_text`` en vez del
    #: proveedor a secas: «1163 episodios · AnimeAV1» no cabe en 90 px, y el
    #: ancho tiene que ser el mismo en todas las filas o los textos dejan de
    #: alinearse por la derecha.
    META_W: int = 170
    ACTION_W: int = 130
    #: Ancho con el que se mide el título para recortarlo. Sale del reparto de la
    #: vista Viendo (1216 menos márgenes, panel lateral, póster y columna derecha);
    #: se puede afinar por parámetro si otra vista reparte distinto.
    TEXT_W: int = 420

    #: Alto de la píldora de acción. Su radio es la mitad (píldora).
    ACTION_H: int = 30

    def __init__(self, parent, item: LibraryItem,
                 poster_size: Tuple[int, int] = Metrics.ROW_WATCHING_POSTER,
                 show_progress: bool = True,
                 action: Optional[RowAction] = None,
                 on_click: Optional[Callable[[str], None]] = None,
                 meta_text: Optional[str] = None,
                 text_width: Optional[int] = None,
                 meta_width: Optional[int] = None,
                 show_separator: bool = True,
                 accent: Accent = ANIME_ACCENT,
                 **kwargs):
        """Construye la fila.

        :param item: obra de la biblioteca. Todo lo que se pinta sale de aquí; la
            fila no consulta la BD ni la red.
        :param poster_size: 70 x 100 en Viendo, 56 x 80 en Pendientes.
        :param show_progress: barra + «N de M». Pendientes la apaga.
        :param action: píldora que aparece en hover. ``None`` deja la fila sin
            acción y no reserva su hueco.
        :param on_click: recibe el ``key`` de la obra al pulsar en cualquier parte
            de la fila que no sea la acción.
        :param meta_text: texto que **sustituye** al proveedor en la columna
            derecha cuando la fila tiene algo más que contar. Pendientes lo usa
            para «N episodios · Proveedor»: sin barra de progreso, el dato que
            hace útil una cola es la duración, y el proveedor cabe en la misma
            línea.
        :param text_width: ancho al que se recorta el título. Por defecto ``TEXT_W``.
        :param meta_width: ancho de la columna de ``meta_text``, el mismo en todas las
            filas de la lista. Por defecto ``META_W``.
        :param show_separator: línea ``LINE_SOFT`` bajo la fila. La última de la
            lista puede quitarla.
        :param accent: acento del medio al que pertenece la obra.
        """
        self.item = item
        self.__on_click = on_click
        self.__action = action
        self.__show_progress = show_progress
        self.__show_separator = show_separator
        self.__poster_size = poster_size
        self.__accent = accent
        # `meta_text` manda si viene: ya incluye el proveedor, así que no se
        # pintan los dos. El ancho es fijo en los dos casos para que la columna
        # quede a plomo de una fila a otra, y se recorta antes que desbordarlo.
        self.__meta_width = (meta_width or self.META_W) if meta_text else self.PROVIDER_W
        self.__meta = self.__fitted_meta(meta_text or item.provider_name)
        self.__is_lit = False
        #: La píldora y el marco que le da su tamaño. No existen hasta que se enciende la fila.
        self.__action_holder: Optional[ctk.CTkFrame] = None
        self.__action_button: Optional[ctk.CTkButton] = None
        # Los altos se dan ya al crear cada pieza: cambiarlos después la dibuja otra vez.
        height, body_height = self.__heights(ctk.ScalingTracker.get_widget_scaling(parent))
        super().__init__(parent, width=1, height=height, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        # El cuerpo es lo que se resalta; el separador queda fuera para que la
        # línea no cambie de color con el hover.
        self.__body = _RowBody(self, item, poster_size, text_width or self.TEXT_W, self.__meta_width, self.PROGRESS_W,
                               self.ACTION_H, accent, on_paint=self.__place_action, height=body_height)
        self.__show_contents()
        self.__body.place(x=0, y=0, relwidth=1)

        self.__body.on_background = self.__tint_action
        self.__body.bind("<Enter>", self.__handle_enter)
        self.__body.bind("<Leave>", self.__handle_leave)
        if on_click is not None:
            self.__body.bind("<Button-1>", self.__handle_click)
            self.__body.configure(cursor="hand2")

    # ------------------------------------------------------------------
    # Medidas y dibujo
    # ------------------------------------------------------------------
    @property
    def separator_height(self) -> int:
        """:return: Alto en píxeles de la línea que separa dos filas."""
        return self._px(_SEPARATOR_H)

    @property
    def slot_height(self) -> int:
        """:return: Alto en píxeles de una fila con su separador, igual para todas las de la lista."""
        return _body_height(self._get_widget_scaling(), self.__poster_size, self.__show_progress) + self.separator_height

    def __heights(self, scaling: float) -> Tuple[float, float]:
        """:return: Alto de la fila y de su cuerpo, entre la escala: lo que se suma son píxeles."""
        body_height = _body_height(scaling, self.__poster_size, self.__show_progress)
        separator_height = _pixels(_SEPARATOR_H, scaling) if self.__show_separator else 0
        return (body_height + separator_height) / scaling, body_height / scaling

    def refit(self) -> None:
        """Vuelve a pedir su alto. Hace falta después de cambiar de escala."""
        height, body_height = self.__heights(self._get_widget_scaling())
        self.configure(height=height)
        self.__body.configure(height=body_height)

    def _paint(self, width: int, height: int) -> None:
        # Con un solo píxel la línea se queda en nada: las piezas se redondean a pares hacia abajo.
        if self.__show_separator and self.separator_height >= 2:
            self._draw_box(0, height - self.separator_height, width, self.separator_height, 0, Theme.LINE_SOFT)

    def __fitted_meta(self, text: str) -> str:
        return Theme.ellipsize(text, Theme.font(*Theme.T_META), self.__meta_width, 1)

    def __show_contents(self) -> None:
        """Lleva al cuerpo el progreso, el texto de la derecha y el hueco de la acción."""
        self.__body.set_contents(self.item.progress if self.__show_progress else None, self.__meta,
                                 self.__action_width() if self.__action is not None else None)

    # ------------------------------------------------------------------
    # La píldora de acción
    # ------------------------------------------------------------------
    def __action_width(self) -> int:
        """:return: Ancho del hueco de la acción: el mínimo del diseño o lo que pida su texto."""
        return max(self.ACTION_W, Theme.font(12, True, False).measure(self.__action.text) + 30)

    def __show_action(self) -> None:
        """Enseña la píldora en su hueco, y la crea si es la primera vez."""
        if self.__action is None:
            return
        if self.__action_holder is None:
            self.__build_action()
        self.__place_action()

    def __place_action(self) -> None:
        """Coloca la píldora donde haya quedado su hueco, si la fila está encendida."""
        if not self.__is_lit or self.__action_holder is None or self.__body.action_place is None:
            return
        scaling = self._get_widget_scaling()
        left, top = self.__body.action_place
        self.__action_holder.place(x=left / scaling, y=top / scaling)

    def __tint_action(self, color: ColorToken | str) -> None:
        """Pone detrás de la píldora el color que lleva la fila: por sus esquinas se ve."""
        if self.__is_lit and self.__action_holder is not None:
            self.__action_holder.configure(bg_color=color)
            self.__action_button.configure(bg_color=color)

    def __build_action(self) -> None:
        """Crea la píldora de acción, sin colocarla."""
        # El marco lleva el tamaño y no encoge: un botón pide el suyo según su texto.
        self.__action_holder = ctk.CTkFrame(
            self.__body,
            width=self.__action_width(),
            height=self.ACTION_H,
            corner_radius=0,
            fg_color=Theme.TRANSPARENT
        )
        self.__action_holder.grid_propagate(False)
        self.__action_holder.grid_columnconfigure(0, weight=1)
        self.__action_holder.grid_rowconfigure(0, weight=1)

        self.__action_button = ctk.CTkButton(
            self.__action_holder,
            text=self.__action.text,
            height=self.ACTION_H,
            corner_radius=Metrics.pill_radius(self.ACTION_H),
            font=Theme.font(12, True, False),
            fg_color=Theme.TRANSPARENT,
            hover_color=self.__accent.soft,
            text_color=self.__accent.base,
            border_width=1,
            border_color=self.__accent.base,
            command=self.__handle_action
        )
        self.__action_button.grid(row=0, column=0, sticky="nsew")
        # Tapa al cuerpo, así que pasar por ella tampoco puede apagar la fila.
        for widget in (self.__action_holder, self.__action_button):
            widget.bind("<Enter>", self.__handle_enter, add="+")
            widget.bind("<Leave>", self.__handle_leave, add="+")

    # ------------------------------------------------------------------
    # Actualización
    # ------------------------------------------------------------------
    def update_item(self, item: LibraryItem, action: Optional[RowAction],
                    meta_text: Optional[str] = None) -> None:
        """Repinta en el sitio lo que depende del progreso, con la obra recién leída.

        Título, géneros y póster no cambian, así que la fila no se recrea: eso
        releería el póster del disco y la haría parpadear.

        :param item: La misma obra, releída de la biblioteca.
        :param action: Acción que corresponde ahora; ``None`` la quita.
        :param meta_text: Texto nuevo de la columna derecha; ``None`` lo deja como está.
        """
        self.item = item
        if meta_text is not None:
            self.__meta = self.__fitted_meta(meta_text)
        had_action, self.__action = self.__action is not None, action
        if self.__action_holder is not None:
            if action is None:
                self.__action_holder.destroy()
                self.__action_holder = self.__action_button = None
            else:
                self.__action_button.configure(text=action.text)
                self.__action_holder.configure(width=self.__action_width())
        self.__show_contents()
        if action is not None and not had_action and self.__pointer_inside():
            self.__is_lit = True
            self.__show_action()

    def refresh_hover(self) -> None:
        """Enciende o apaga el resaltado según dónde está de verdad el puntero.

        Para cuando la vista vuelve a enseñar una página conservada: esconderla
        no manda ``<Leave>``, así que la fila que se pulsó seguiría encendida.
        """
        if self.__pointer_inside():
            self.__handle_enter()
        elif self.__is_lit:
            self.__clear_hover()

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __handle_click(self, _event=None) -> None:
        """Delega en on_click con el key de la obra."""
        self.__on_click(self.item.key)

    def __handle_action(self) -> None:
        """Ejecuta el command de la acción con el key de la obra."""
        self.__action.command(self.item.key)

    def __handle_enter(self, _event=None) -> None:
        """Resalta la fila y muestra la píldora de acción."""
        if self.__is_lit:
            return
        self.__is_lit = True
        self.__show_action()
        self.__body.set_lit(True)

    def __handle_leave(self, _event=None) -> None:
        # Tk manda Leave también al pasar del cuerpo a la píldora. Se comprueba
        # dónde está el puntero de verdad antes de apagar el resaltado; si no, la
        # píldora parpadearía justo al intentar pulsarla.
        if self.__pointer_inside():
            return
        self.__clear_hover()

    def __clear_hover(self) -> None:
        """Apaga el resaltado y esconde la píldora."""
        self.__is_lit = False
        self.__body.set_lit(False)
        if self.__action_holder is not None:
            self.__action_holder.place_forget()

    def __pointer_inside(self) -> bool:
        """``True`` si el puntero sigue dentro del cuerpo de la fila."""
        if not self.__body.winfo_exists():
            return False
        pointer_x, pointer_y = self.__body.winfo_pointerxy()
        left, top = self.__body.winfo_rootx(), self.__body.winfo_rooty()
        return (left <= pointer_x < left + self.__body.winfo_width()
                and top <= pointer_y < top + self.__body.winfo_height())
