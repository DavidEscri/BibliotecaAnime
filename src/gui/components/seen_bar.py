__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "seen_bar.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Barra de lo que llevas de una obra, con su leyenda: «12 de 24 vistos»."""

import customtkinter as ctk

from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme

#: Alto del bloque. Un CTkFrame necesita alto explícito o conserva los 200 por
#: defecto como tamaño pedido y estira la fila que lo contenga.
SEEN_H = 22
#: Alto de la leyenda, salvo que se pida otro.
CAPTION_H = 28
#: Separación entre la barra y su leyenda.
SEEN_GAP = 12
#: Lo mínimo que mide la barra, por larga que sea la leyenda.
SEEN_BAR_MIN_W = 120


class SeenBar(ctk.CTkFrame):
    """La barra y la leyenda, repartidas en un ancho fijo. Vacía hasta el primer ``show()``."""

    def __init__(self, parent, block_width: int, accent: Accent = ANIME_ACCENT, caption_height: int = CAPTION_H):
        """
        :param block_width: Ancho del bloque entero, barra y leyenda.
        :param accent: Acento del medio al que pertenece.
        :param caption_height: Alto de la leyenda; menos, para que no lleve aire por arriba y por abajo.
        """
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__block_width = block_width
        self.__accent = accent
        self.__caption_height = caption_height

    def show(self, done: int, total: int, caption: str) -> None:
        """Repinta la barra. Sin nada que contar, se queda vacía.

        :param caption: La leyenda, ya compuesta.
        """
        if not self.winfo_exists():
            return
        for widget in self.winfo_children():
            widget.destroy()
        if not total:
            return

        caption_font = Theme.font(*Theme.T_SUB)
        # El ancho de la barra se calcula, no se estira: el texto se queda con lo que necesita.
        bar_width = max(SEEN_BAR_MIN_W, self.__block_width - caption_font.measure(caption) - SEEN_GAP)

        progress = ctk.CTkProgressBar(
            self,
            width=bar_width,
            height=Metrics.PROGRESS_H,
            corner_radius=Metrics.PROGRESS_RADIUS,
            fg_color=Theme.LINE,
            progress_color=self.__accent.base
        )
        progress.set(done / total)
        progress.grid(row=0, column=0, sticky="w")

        caption_label = ctk.CTkLabel(
            self,
            text=caption,
            font=caption_font,
            text_color=Theme.TXT_3,
            anchor="w",
            height=self.__caption_height
        )
        caption_label.grid(row=0, column=1, sticky="w", padx=(SEEN_GAP, 0))
        self.configure(height=SEEN_H)
