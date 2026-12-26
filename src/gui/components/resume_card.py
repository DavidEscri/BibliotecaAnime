__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "resume_card.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Banda «Retomar donde lo dejaste» de la portada: hasta tres tarjetas en fila.

Cada tarjeta responde a una sola pregunta —«¿por dónde iba?»— y por eso no
repite ni géneros ni sinopsis ni proveedor: eso está a un clic, en la ficha.

La banda no se pinta si no hay nada que retomar: ni etiqueta ni hueco.
"""

from typing import Callable, List, Optional, Tuple

import customtkinter as ctk

from gui.components.painted_frame import PaintedFrame
from gui.library_item import LibraryItem
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme
from utils.utils import load_rounded_image


#: Márgenes de la tarjeta, y de la carátula a la columna de texto.
_PAD, _POSTER_GAP = 14, 12
#: Alto mínimo del renglón del pie, que se escribe centrado en él.
_LABEL_H = 28
#: Lo que se separa la barra del pie y del borde de abajo.
_BAR_PAD = (10, 16)
#: Ancho que pide la columna de texto aunque lo escrito sea más corto.
_MIN_COLUMN_W = 200


class ResumeCard(PaintedFrame):
    """Una tarjeta: póster, título a dos líneas, lo siguiente que toca y el progreso."""

    #: Alto reservado al título. Dos líneas de `T_CARD`, para que las tres
    #: tarjetas de la fila queden alineadas aunque un título ocupe una sola.
    TITLE_H: int = 52
    #: Ancho de la columna de texto de la tarjeta. Es lo que se mide para recortar
    #: el título; partirlo también al dibujarlo queda de red de seguridad.
    TEXT_W: int = 200

    def __init__(self, parent, item: LibraryItem,
                 on_click: Optional[Callable[[str], None]] = None,
                 accent: Accent = ANIME_ACCENT, **kwargs):
        """Construye la tarjeta.

        :param item: Obra que se enseña.
        :param on_click: Se llama con el key de la obra al pulsar la tarjeta.
        :param accent: Acento del medio al que pertenece.
        """
        self.item = item
        self.__accent = accent
        self.__on_click = on_click
        self.__title = Theme.ellipsize(item.title, Theme.font(*Theme.T_CARD), self.TEXT_W, 2)
        self.__image: Optional[ctk.CTkImage] = load_rounded_image(
            item.poster_path, Metrics.RESUME_CARD_POSTER, Metrics.RADIUS_CONTROL
        )
        super().__init__(
            parent,
            corner_radius=Metrics.RADIUS_CARD,
            fg_color=Theme.CARD,
            border_width=1,
            border_color=Theme.LINE,
            **kwargs
        )
        self.__fit()
        if self.__on_click is None:
            return
        self.bind("<Button-1>", self.__handle_click)
        self.bind("<Enter>", self.__handle_enter)
        self.bind("<Leave>", self.__handle_leave)
        self.configure(cursor="hand2")

    def update_item(self, item: LibraryItem) -> None:
        """Repinta el progreso con la obra recién leída de la biblioteca.

        La obra es la misma, así que recrear la tarjeta únicamente serviría para
        releer el póster del disco y hacer parpadear la banda entera.
        """
        self.item = item
        self.__fit()

    def destroy(self) -> None:
        """Destruye la tarjeta y suelta su imagen en el hilo de Tk."""
        super().destroy()
        self.__image = None

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def __poster_px(self) -> Tuple[int, int]:
        scaling = self._get_widget_scaling()
        return round(Metrics.RESUME_CARD_POSTER[0] * scaling), round(Metrics.RESUME_CARD_POSTER[1] * scaling)

    def __column_x(self) -> int:
        """:return: Dónde empieza la columna de texto."""
        return self._px(_PAD) + self.__poster_px()[0] + self._px(_POSTER_GAP)

    def __rows(self) -> List[int]:
        """:return: Alto del título, del pie y de la barra, con sus márgenes y sin repartir lo que sobra."""
        title_height = self._text_size(self._font_of(Theme.font(*Theme.T_CARD)), self.__title, self._px(self.TEXT_W))[1]
        caption_height = self._line_height(self._font_of(Theme.font(*Theme.T_UI)))
        return [self._px(_PAD) + max(self._px(self.TITLE_H), title_height),
                max(self._px(_LABEL_H), caption_height),
                self._px(_BAR_PAD[0]) + self._px(Metrics.PROGRESS_H) + self._px(_BAR_PAD[1])]

    def __fit(self) -> None:
        """Pide el sitio del contenido y lo vuelve a dibujar si ya lo estaba."""
        caption_width = self._text_width(self._font_of(Theme.font(*Theme.T_UI)), self.item.progress.next_caption)
        width = self.__column_x() + max(self._px(_MIN_COLUMN_W), caption_width) + self._px(_PAD)
        height = max(sum(self.__rows()), self.__poster_px()[1] + 2 * self._px(_PAD))
        scaling = self._get_widget_scaling()
        self._set_dimensions(width / scaling, height / scaling)

    def _paint(self, width: int, height: int) -> None:
        self._draw_image(self._px(_PAD), self._px(_PAD), self.__image)
        left, right = self.__column_x(), width - self._px(_PAD)
        if right <= left:
            # No queda sitio para la columna de texto.
            return

        # Lo que la carátula es más alta que el texto se reparte entre los tres renglones.
        rows = self.__rows()
        spare = height - sum(rows)
        title_spare = spare // 3
        caption_spare = (spare - title_spare) // 2
        bar_spare = spare - title_spare - caption_spare

        title_font, title_top, wrap = self._font_of(Theme.font(*Theme.T_CARD)), self._px(_PAD) + title_spare // 2, self._px(self.TEXT_W)
        self._draw_text(left, title_top, self.__title, title_font, Theme.TXT, wrap=wrap)
        title_width, title_height = self._text_size(title_font, self.__title, wrap)
        if title_width > right - left:
            self.__cover_right(right, title_top, width, title_height)
        caption_font, top = self._font_of(Theme.font(*Theme.T_UI)), rows[0] + title_spare
        caption_top = top + caption_spare // 2 + (rows[1] - self._line_height(caption_font)) // 2
        caption = self.item.progress.next_caption
        self._draw_text(left, caption_top, caption, caption_font, Theme.TXT_2)
        if self._text_width(caption_font, caption) > right - left:
            self.__cover_right(right, caption_top, width, self._line_height(caption_font))
        top += rows[1] + caption_spare
        scaling = self._get_widget_scaling()
        self._draw_bar(left, top + self._px(_BAR_PAD[0]) + bar_spare // 2, right - left, Metrics.PROGRESS_H * scaling,
                       Metrics.PROGRESS_RADIUS * scaling, self.item.progress.fraction, Theme.LINE_SOFT, self.__accent.base)

    def __cover_right(self, x: int, y: int, width: int, height: int) -> None:
        """Tapa lo que un renglón se ha salido por la derecha, y repone el margen y el borde.

        :param x: Desde dónde se tapa.
        :param width: Ancho de la tarjeta. CustomTkinter la dibuja con uno par, y lo que sobra es fondo.
        """
        border, edge = self._px(1), width // 2 * 2
        self._draw_rectangle(x, y, edge - border - x, height, self.cget("fg_color"))
        self._draw_rectangle(edge - border, y, border, height, self.cget("border_color"))
        self._draw_rectangle(edge, y, width - edge, height, self._bg_color)

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __handle_click(self, _event=None) -> None:
        """Delega en on_click con el key de la obra."""
        self.__on_click(self.item.key)

    def __handle_enter(self, _event=None) -> None:
        """Aplica el estilo de hover."""
        self.configure(fg_color=Theme.CARD_HOVER, border_color=self.__accent.base)

    def __handle_leave(self, _event=None) -> None:
        """Restaura el estilo normal."""
        self.configure(fg_color=Theme.CARD, border_color=Theme.LINE)


class ResumeBand(ctk.CTkFrame):
    """Etiqueta de sección más las tarjetas, en una fila de columnas iguales.

    Quien la coloca debe comprobar ``has_content()`` antes de meterla en la
    rejilla: sin tarjetas no se pinta ni etiqueta ni hueco.
    """

    def __init__(self, parent, items: List[LibraryItem], title: str,
                 on_click: Optional[Callable[[str], None]] = None,
                 accent: Accent = ANIME_ACCENT, **kwargs):
        """Construye la banda.

        :param items: Obras a mostrar, hasta tres.
        :param title: Etiqueta de sección, en mayúsculas.
        :param on_click: Se llama con el key de la obra al pulsar una tarjeta.
        :param accent: Acento del medio al que pertenece.
        """
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        self.__items = list(items)
        #: Las tarjetas en el mismo orden que ``__items``, para poder refrescar
        #: una sola sin recorrer los hijos de Tk ni recrear la banda.
        self.__cards: List[ResumeCard] = []
        if not self.__items:
            # Sin tarjetas la banda se queda vacía a propósito: quien la coloca
            # consulta has_content() y ni siquiera la mete en la rejilla.
            return

        label = ctk.CTkLabel(
            self,
            text=title,
            font=Theme.font(*Theme.T_LABEL),
            text_color=Theme.TXT_3,
            anchor="w"
        )
        label.grid(row=0, column=0, columnspan=len(self.__items), sticky="w", pady=(0, 10))

        for index, item in enumerate(self.__items):
            self.grid_columnconfigure(index, weight=1, uniform="resume")
            card = ResumeCard(self, item, on_click=on_click, accent=accent)
            self.__cards.append(card)
            card.grid(
                row=1, column=index, sticky="ew",
                padx=(0 if index == 0 else Metrics.GRID_GAP_X // 2,
                      0 if index == len(self.__items) - 1 else Metrics.GRID_GAP_X // 2)
            )

    def has_content(self) -> bool:
        """``True`` si hay al menos una tarjeta que pintar."""
        return bool(self.__items)

    def update_item(self, item: LibraryItem) -> bool:
        """Refresca la tarjeta de esa obra, si está en la banda.

        Se busca por ``key`` y no por posición: entre que se pidieron los
        datos y llegan, la banda pudo repintarse con otro reparto.

        :return: ``True`` si había una tarjeta que refrescar.
        """
        for card in self.__cards:
            if card.item.key == item.key:
                card.update_item(item)
                return True
        return False
