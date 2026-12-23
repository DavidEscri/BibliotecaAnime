__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "side_panel.py"
__version__ = "0.4"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Panel lateral de «Viendo»: la tarjeta grande de lo último que estabas viendo.

Se alimenta de la misma lista de últimas obras que la banda «Retomar» de la
portada y del mismo progreso (``LibraryItem.progress``).

El ancho de 290 px no es un número suelto: son los 248 px a los que se guarda
el póster en disco (``Metrics.SHEET_POSTER``) más 21 px de aire a cada lado,
para pintarlo a tamaño natural sin ampliar el JPG.
"""

from typing import Callable, Optional

import customtkinter as ctk

from gui.library_item import LibraryItem
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme
from utils.utils import load_rounded_image


class SidePanel(ctk.CTkFrame):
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
        super().__init__(parent, width=Metrics.SIDE_PANEL_W, height=1,
                         corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        self.item = item
        self.__on_action = on_action
        self.__on_click = on_click or on_action

        label = ctk.CTkLabel(
            self,
            text=title,
            font=Theme.font(*Theme.T_LABEL),
            text_color=Theme.TXT_3,
            anchor="w"
        )
        label.grid(row=0, column=0, sticky="w", pady=(0, 10))

        card = ctk.CTkFrame(
            self,
            corner_radius=Metrics.RADIUS_CARD,
            fg_color=Theme.CARD,
            border_width=1,
            border_color=Theme.LINE
        )
        card.grid(row=1, column=0, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        #: Referencia viva a la imagen: Tk no la mantiene y el panel saldría en blanco.
        self.__image = load_rounded_image(item.poster_path, Metrics.SHEET_POSTER, Metrics.RADIUS_POSTER)
        poster_label = ctk.CTkLabel(card, text="", font=Theme.font(*Theme.T_UI), image=self.__image)
        poster_label.grid(row=0, column=0, padx=self.CARD_PAD, pady=(self.CARD_PAD, 0))

        text_width = Metrics.SHEET_POSTER[0]
        title_font = Theme.font(*Theme.T_CARD)
        title_label = ctk.CTkLabel(
            card,
            text=Theme.ellipsize(item.title, title_font, text_width, 2),
            font=title_font,
            text_color=Theme.TXT,
            wraplength=text_width,
            justify="left",
            anchor="w"
        )
        title_label.grid(row=1, column=0, sticky="ew", padx=self.CARD_PAD, pady=(15, 0))

        self.__caption_label = ctk.CTkLabel(
            card,
            text="",
            width=text_width,
            font=Theme.font(*Theme.T_SUB),
            text_color=Theme.TXT_3,
            anchor="w"
        )
        self.__caption_label.grid(row=2, column=0, sticky="ew", padx=self.CARD_PAD, pady=(9, 0))

        progress_frame = ctk.CTkFrame(card, height=1, fg_color=Theme.TRANSPARENT)
        progress_frame.grid(row=3, column=0, sticky="ew", padx=self.CARD_PAD, pady=(12, 0))
        progress_frame.grid_columnconfigure(0, weight=1)

        self.__progress_bar = ctk.CTkProgressBar(
            progress_frame,
            # El ancho lo pone el `sticky="ew"` de la columna, no este número. Va
            # pequeño a propósito: una CTkProgressBar pide 200 px por defecto y,
            # sumada al contador, hacía que la tarjeta reclamara 330 px de ancho en
            # vez de los 290 del diseño.
            width=100,
            height=Metrics.PROGRESS_H,
            corner_radius=Metrics.PROGRESS_RADIUS,
            fg_color=Theme.LINE,
            progress_color=accent.base
        )
        self.__progress_bar.grid(row=0, column=0, sticky="ew")

        self.__counter_label = ctk.CTkLabel(
            progress_frame,
            # Monoespaciada: es el único número de la vista que se lee como cifra
            # («12 / 24»), y con Segoe UI los dígitos bailan de ancho.
            text="",
            font=Theme.font(*Theme.T_NUM),
            text_color=Theme.TXT_3,
            anchor="e"
        )
        self.__counter_label.grid(row=0, column=1, padx=(11, 0))

        self.__action_button = ctk.CTkButton(
            card,
            text="",
            height=self.ACTION_H,
            corner_radius=Metrics.RADIUS_POSTER,
            font=Theme.font(13, True, False),
            fg_color=accent.base,
            hover_color=accent.base,
            text_color=accent.ink,
            command=self.__handle_action
        )
        self.__action_button.grid(row=4, column=0, sticky="ew",
                                  padx=self.CARD_PAD, pady=(16, self.CARD_PAD))
        self.__apply_progress()

        if self.__on_click is None:
            return
        # Los eventos de Tk no burbujean: el clic va atado pieza a pieza. El botón
        # se queda fuera, que ya tiene su propio comando.
        for widget in (poster_label, title_label, self.__caption_label):
            widget.bind("<Button-1>", self.__handle_click)
            widget.configure(cursor="hand2")

    # ------------------------------------------------------------------
    # Actualización
    # ------------------------------------------------------------------
    def update_item(self, item: LibraryItem) -> None:
        """Repinta pie, barra, contador y botón con la obra recién leída, sin recrear la tarjeta."""
        self.item = item
        self.__apply_progress()

    def __apply_progress(self) -> None:
        """Vuelca en la tarjeta el progreso de la obra actual."""
        progress = self.item.progress
        self.__caption_label.configure(
            text=self.__fitted_caption(Theme.font(*Theme.T_SUB), Metrics.SHEET_POSTER[0]))
        self.__progress_bar.set(progress.fraction)
        self.__counter_label.configure(text=f"{progress.done} / {progress.total}" if progress.total else "—")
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

    def __handle_click(self, _event=None) -> None:
        """Delega en on_click con el key de la obra."""
        self.__on_click(self.item.key)
