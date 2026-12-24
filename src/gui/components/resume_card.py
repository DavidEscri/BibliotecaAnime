__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "resume_card.py"
__version__ = "0.4"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Banda «Retomar donde lo dejaste» de la portada: hasta tres tarjetas en fila.

Cada tarjeta responde a una sola pregunta —«¿por dónde iba?»— y por eso no
repite ni géneros ni sinopsis ni proveedor: eso está a un clic, en la ficha.

La banda no se pinta si no hay nada que retomar: ni etiqueta ni hueco.
"""

from typing import Callable, List, Optional

import customtkinter as ctk

from gui.library_item import LibraryItem
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme
from utils.utils import load_rounded_image


class ResumeCard(ctk.CTkFrame):
    """Una tarjeta: póster, título a dos líneas, lo siguiente que toca y el progreso."""

    #: Alto reservado al título. Dos líneas de `T_CARD`, para que las tres
    #: tarjetas de la fila queden alineadas aunque un título ocupe una sola.
    TITLE_H: int = 52
    #: Ancho de la columna de texto de la tarjeta. Es lo que se mide para recortar
    #: el título; el `wraplength` del propio label queda de red de seguridad.
    TEXT_W: int = 200

    def __init__(self, parent, item: LibraryItem,
                 on_click: Optional[Callable[[str], None]] = None,
                 accent: Accent = ANIME_ACCENT, **kwargs):
        """Construye la tarjeta.

        :param item: Obra que se enseña.
        :param on_click: Se llama con el key de la obra al pulsar la tarjeta.
        :param accent: Acento del medio al que pertenece.
        """
        super().__init__(
            parent,
            corner_radius=Metrics.RADIUS_CARD,
            fg_color=Theme.CARD,
            border_width=1,
            border_color=Theme.LINE,
            **kwargs
        )
        self.item = item
        self.__accent = accent
        self.__on_click = on_click

        self.grid_columnconfigure(1, weight=1)

        #: Referencia viva a la imagen: Tk no la mantiene y el recolector dejaría
        #: la tarjeta en blanco.
        self.__image = load_rounded_image(
            item.poster_path, Metrics.RESUME_CARD_POSTER, Metrics.RADIUS_CONTROL
        )
        poster_label = ctk.CTkLabel(self, text="", font=Theme.font(*Theme.T_UI), image=self.__image)
        poster_label.grid(row=0, column=0, rowspan=3, padx=(14, 12), pady=14, sticky="n")

        title_font = Theme.font(*Theme.T_CARD)
        title_label = ctk.CTkLabel(
            self,
            text=Theme.ellipsize(item.title, title_font, self.TEXT_W, 2),
            font=title_font,
            text_color=Theme.TXT,
            wraplength=self.TEXT_W,
            height=self.TITLE_H,
            justify="left",
            anchor="nw"
        )
        title_label.grid(row=0, column=1, sticky="ew", padx=(0, 14), pady=(14, 0))

        self.__caption_label = ctk.CTkLabel(
            self,
            text="",
            font=Theme.font(*Theme.T_UI),
            text_color=Theme.TXT_2,
            anchor="w"
        )
        self.__caption_label.grid(row=1, column=1, sticky="ew", padx=(0, 14))

        self.__progress_bar = ctk.CTkProgressBar(
            self,
            height=Metrics.PROGRESS_H,
            corner_radius=Metrics.PROGRESS_RADIUS,
            fg_color=Theme.LINE_SOFT,
            progress_color=accent.base
        )
        self.__progress_bar.grid(row=2, column=1, sticky="ew", padx=(0, 14), pady=(10, 16))
        self.__apply_progress()

        if self.__on_click is None:
            return
        # Los eventos de Tk no burbujean: hay que atar el clic a cada pieza.
        for widget in (self, poster_label, title_label, self.__caption_label, self.__progress_bar):
            widget.bind("<Button-1>", self.__handle_click)
            widget.bind("<Enter>", self.__handle_enter)
            widget.bind("<Leave>", self.__handle_leave)
            widget.configure(cursor="hand2")

    def update_item(self, item: LibraryItem) -> None:
        """Repinta el progreso con la obra recién leída de la biblioteca.

        Solo se tocan el pie y la barra: la obra es la misma, así que recrear la
        tarjeta únicamente serviría para releer el póster del disco y hacer
        parpadear la banda entera.
        """
        self.item = item
        self.__apply_progress()

    def __apply_progress(self) -> None:
        """Vuelca en el pie y en la barra el progreso de la obra."""
        self.__caption_label.configure(text=self.item.progress.next_caption)
        self.__progress_bar.set(self.item.progress.fraction)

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
