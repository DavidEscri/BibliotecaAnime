__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "side_panel.py"
__version__ = "0.6"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Panel lateral de «Viendo»: la tarjeta grande de lo último que estabas viendo.

Se alimenta de la misma lista de últimas obras que la banda «Retomar» de la
portada y del mismo progreso (``LibraryItem.progress``).

El ancho de 290 px no es un número suelto: son los 248 px a los que se guarda
el póster en disco (``Metrics.SHEET_POSTER``) más 21 px de aire a cada lado,
para pintarlo a tamaño natural sin ampliar el JPG.
"""

from typing import Callable, Dict, Optional, Tuple

import customtkinter as ctk

from gui.components.adult_sign import cover_sign, sign_place
from gui.components.media_icons import item_poster
from gui.components.painted_frame import PaintedFrame
from gui.library_item import LibraryItem
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme

#: Alto de cada texto.
_LABEL_H = 28
#: Entre la etiqueta de sección y la tarjeta.
_TITLE_GAP = 10
#: Aire por encima del título, del pie, de la barra y del botón.
_NAME_GAP = 15
_CAPTION_GAP = 9
_PROGRESS_GAP = 12
_ACTION_GAP = 16
#: Entre la barra y su contador.
_COUNTER_GAP = 11


class _Card(PaintedFrame):
    """La tarjeta, con todo dibujado menos el botón, al que le deja su sitio."""

    def __init__(self, parent, item: LibraryItem, pad: int, action_height: int, accent: Accent):
        """
        :param pad: Aire entre el borde y el contenido.
        """
        self.__poster: Optional[ctk.CTkImage] = item_poster(item, Metrics.SHEET_POSTER, Metrics.RADIUS_POSTER)
        self.__name = Theme.ellipsize(item.title, Theme.font(*Theme.T_CARD), Metrics.SHEET_POSTER[0], 2)
        self.__is_adult = item.is_adult
        self.__pad = pad
        self.__action_height = action_height
        self.__accent = accent
        self.__caption = ""
        self.__counter = ""
        self.__fraction = 0.0
        #: Alto del título ya medido, por fuente: cada escala tiene la suya.
        self.__name_heights: Dict[tuple, int] = {}
        super().__init__(parent, corner_radius=Metrics.RADIUS_CARD, fg_color=Theme.CARD, border_width=1,
                         border_color=Theme.LINE)

    def destroy(self) -> None:
        # Aquí, y no cuando pase el recolector: soltar una imagen de Tk hay que hacerlo en su hilo.
        self.__poster = None
        super().destroy()

    def set_progress(self, caption: str, fraction: float, counter: str) -> None:
        self.__caption, self.__fraction, self.__counter = caption, min(max(fraction, 0), 1), counter
        self._repaint()

    # ------------------------------------------------------------------
    # Medidas, en píxeles
    # ------------------------------------------------------------------
    def __label_height(self, font: tuple) -> int:
        return max(self._px(_LABEL_H), self._line_height(font))

    def __poster_pixels(self) -> Tuple[int, int]:
        scaling = self._get_widget_scaling()
        return round(Metrics.SHEET_POSTER[0] * scaling), round(Metrics.SHEET_POSTER[1] * scaling)

    def __name_height(self) -> int:
        """:return: Alto del título, que puede ir en dos líneas, sin el aire de su etiqueta."""
        font = self._font_of(Theme.font(*Theme.T_CARD))
        if font not in self.__name_heights:
            probe = self._draw_text(0, 0, self.__name, font, Theme.TXT, wrap=self._px(Metrics.SHEET_POSTER[0]))
            _, top, _, bottom = self._canvas.bbox(probe)
            self._canvas.delete(probe)
            self.__name_heights[font] = bottom - top
        return self.__name_heights[font]

    def __tops(self) -> Tuple[int, int, int, int]:
        """:return: Dónde empiezan el título, el pie, la barra y el botón."""
        caption_height = self.__label_height(self._font_of(Theme.font(*Theme.T_SUB)))
        progress_height = self.__label_height(self._font_of(Theme.font(*Theme.T_NUM)))
        name = self._px(self.__pad) + self.__poster_pixels()[1] + self._px(_NAME_GAP)
        caption = name + max(self._px(_LABEL_H), self.__name_height()) + self._px(_CAPTION_GAP)
        progress = caption + caption_height + self._px(_PROGRESS_GAP)
        return name, caption, progress, progress + progress_height + self._px(_ACTION_GAP)

    def natural_size(self) -> Tuple[int, int]:
        """:return: Ancho y alto que le hacen falta."""
        caption_width = self._text_width(self._font_of(Theme.font(*Theme.T_SUB)), self.__caption)
        content = max(self.__poster_pixels()[0], self._px(Metrics.SHEET_POSTER[0]), caption_width)
        return content + 2 * self._px(self.__pad), self.__tops()[3] + self._px(self.__action_height) + self._px(self.__pad)

    def action_place(self) -> Tuple[int, int]:
        """:return: Esquina de arriba a la izquierda del botón."""
        return self._px(self.__pad), self.__tops()[3]

    def is_on_item(self, x: int, y: int) -> bool:
        """:return: True si ese punto cae en la carátula, el título o el pie, que es lo que se pulsa."""
        pad, (_, poster_height) = self._px(self.__pad), self.__poster_pixels()
        if not pad <= x < self.winfo_width() - pad:
            return False
        name, caption, progress, _ = self.__tops()
        return (pad <= y < pad + poster_height or name <= y < caption - self._px(_CAPTION_GAP)
                or caption <= y < progress - self._px(_PROGRESS_GAP))

    def set_cursor(self, cursor: str) -> None:
        self._canvas.configure(cursor=cursor)

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int, height: int) -> None:
        left, right = self._px(self.__pad), width - self._px(self.__pad)
        name_y, caption_y, progress_y, _ = self.__tops()
        poster_x = left + (right - left - self.__poster_pixels()[0]) // 2
        self._draw_image(poster_x, left, self.__poster)
        if self.__is_adult:
            side, inset = sign_place(Metrics.SHEET_POSTER[0])
            self._draw_image(poster_x + self._px(inset), left + self._px(inset), cover_sign(side, self._get_widget_scaling()))

        name_height = self.__name_height()
        self._draw_text(left, name_y + (max(self._px(_LABEL_H), name_height) - name_height) // 2, self.__name,
                        self._font_of(Theme.font(*Theme.T_CARD)), Theme.TXT, wrap=self._px(Metrics.SHEET_POSTER[0]))
        self.__text_in_label(left, caption_y, self.__caption, self._font_of(Theme.font(*Theme.T_SUB)))

        # Monoespaciada: es el único número de la vista que se lee como cifra
        # («12 / 24»), y con Segoe UI los dígitos bailan de ancho.
        counter_font = self._font_of(Theme.font(*Theme.T_NUM))
        self.__text_in_label(right, progress_y, self.__counter, counter_font, "ne")
        scaling, bar_height = self._get_widget_scaling(), self._px(Metrics.PROGRESS_H)
        bar_width = right - left - self._px(_COUNTER_GAP) - self._text_width(counter_font, self.__counter)
        self._draw_bar(left, progress_y + (self.__label_height(counter_font) - bar_height) // 2, bar_width, bar_height,
                       Metrics.PROGRESS_RADIUS * scaling, self.__fraction, Theme.LINE, self.__accent.base)

    def __text_in_label(self, x: int, y: int, text: str, font: tuple, anchor: str = "nw") -> None:
        """Un renglón centrado en el alto de su etiqueta."""
        self._draw_text(x, y + (self.__label_height(font) - self._line_height(font)) // 2, text, font, Theme.TXT_3, anchor)


class SidePanel(PaintedFrame):
    """Tarjeta grande de retomar, de ancho fijo.

    Quien lo coloca decide si hay algo que enseñar: sin obra el panel no se
    construye.
    """

    #: Aire entre el borde de la tarjeta y su contenido. Ver la nota del módulo:
    #: 248 + 21 * 2 = 290, el ancho del panel.
    CARD_PAD: int = 21
    #: Alto del botón de acción, del diseño.
    ACTION_H: int = 38

    def __init__(self, parent, item: LibraryItem, title: str,
                 on_action: Optional[Callable[[str], None]] = None,
                 on_click: Optional[Callable[[str], None]] = None,
                 accent: Accent = ANIME_ACCENT, **kwargs):
        """Construye la tarjeta.

        :param item: Obra que se enseña. No puede ser None.
        :param title: Etiqueta de sección, en mayúsculas.
        :param on_action: Qué hace el botón de acción. Recibe el key de la obra.
        :param on_click: Qué hace pulsar el póster o el título; por defecto, lo mismo que el botón.
        :param accent: Acento del medio al que pertenece.
        """
        self.item = item
        self.__refit_job: Optional[str] = None
        self.__title = title
        self.__on_action = on_action
        self.__on_click = on_click or on_action
        super().__init__(parent, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        self.__card = _Card(self, item, self.CARD_PAD, self.ACTION_H, accent)
        self.__action_button = ctk.CTkButton(
            self.__card,
            text="",
            height=self.ACTION_H,
            corner_radius=Metrics.RADIUS_POSTER,
            font=Theme.font(13, True, False),
            fg_color=accent.base,
            hover_color=accent.base,
            text_color=accent.ink,
            command=self.__handle_action
        )
        self.__apply_progress()
        self.__fit()

        if self.__on_click is not None:
            self.__card.bind("<Button-1>", self.__handle_press)
            self.__card.bind("<Motion>", self.__handle_motion)

    # ------------------------------------------------------------------
    # Medidas y dibujo
    # ------------------------------------------------------------------
    def __label_height(self) -> int:
        return max(self._px(_LABEL_H), self._line_height(self._font_of(Theme.font(*Theme.T_LABEL))))

    def __fit(self) -> None:
        """Pide el tamaño que hace falta y coloca la tarjeta y su botón. Va entre su escala porque son píxeles."""
        scaling, top = self._get_widget_scaling(), self.__label_height() + self._px(_TITLE_GAP)
        width, height = self.__card.natural_size()
        self.configure(width=width / scaling, height=(top + height) / scaling)
        self.__card.configure(width=width / scaling, height=height / scaling)
        self.__card.place(x=0, y=top / scaling)
        left, action_top = self.__card.action_place()
        # El ancho, en proporción: así el botón recibe su tamaño de Tk y redondea igual que en una rejilla.
        self.__action_button.place(x=left / scaling, y=action_top / scaling, relwidth=(width - 2 * left) / width)

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        # Después de que se enteren sus piezas, que es cuando ya miden lo nuevo. No vale
        # after_idle(): CustomTkinter atiende lo pendiente mientras las va avisando.
        if self.__refit_job is None:
            self.__refit_job = self.after(0, self.__refit)

    def __refit(self) -> None:
        self.__refit_job = None
        self.__fit()

    def destroy(self) -> None:
        if self.__refit_job is not None:
            self.after_cancel(self.__refit_job)
        super().destroy()

    def _paint(self, width: int, height: int) -> None:
        font = self._font_of(Theme.font(*Theme.T_LABEL))
        self._draw_text(0, (self.__label_height() - self._line_height(font)) // 2, self.__title, font, Theme.TXT_3)

    # ------------------------------------------------------------------
    # Actualización
    # ------------------------------------------------------------------
    def update_item(self, item: LibraryItem) -> None:
        """Repinta pie, barra, contador y botón con la obra recién leída, sin recrear la tarjeta."""
        self.item = item
        self.__apply_progress()
        self.__fit()

    def __apply_progress(self) -> None:
        """Vuelca en la tarjeta el progreso de la obra actual."""
        progress = self.item.progress
        self.__card.set_progress(self.__fitted_caption(Theme.font(*Theme.T_SUB), Metrics.SHEET_POSTER[0]),
                                 progress.fraction, f"{progress.done} / {progress.total}" if progress.total else "—")
        self.__action_button.configure(text=progress.resume_action)

    # ------------------------------------------------------------------
    # Textos
    # ------------------------------------------------------------------
    def __fitted_caption(self, font: ctk.CTkFont, width: int) -> str:
        """El pie de la tarjeta, «Lo dejaste en… · Proveedor», en la forma más larga que quepa en una línea.

        Si pasa del ancho del póster es él quien decide el ancho de la tarjeta, y deja
        de medir los 290 px del diseño. Recortar con puntos suspensivos se comería el
        nombre del proveedor, así que antes se dice lo mismo con menos palabras.
        """
        progress, provider_name = self.item.progress, self.item.provider_name
        if not provider_name:
            return Theme.ellipsize(progress.left_caption, font, width, 1)
        full = f"{progress.left_caption} · {provider_name}"
        if font.measure(full) <= width:
            return full
        return Theme.ellipsize(f"{progress.left_short} · {provider_name}", font, width, 1)

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __handle_action(self) -> None:
        """Delega en on_action con el key de la obra."""
        if self.__on_action is not None:
            self.__on_action(self.item.key)

    def __handle_press(self, event) -> None:
        """Atiende el clic en la tarjeta: solo vale en la carátula, el título y el pie."""
        if self.__card.is_on_item(event.x, event.y):
            self.__handle_click()

    def __handle_motion(self, event) -> None:
        self.__card.set_cursor("hand2" if self.__card.is_on_item(event.x, event.y) else "")

    def __handle_click(self, _event=None) -> None:
        """Delega en on_click con el key de la obra."""
        self.__on_click(self.item.key)
