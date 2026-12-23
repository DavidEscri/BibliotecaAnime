__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sheet_poster.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Carátula grande de una ficha, que puede llegar después de pintarla."""

import threading
from typing import Callable, Optional

import customtkinter as ctk
from PIL import Image

from gui.theme import Metrics, Theme
from utils.utils import round_image


class SheetPoster(ctk.CTkLabel):
    """La carátula a 248 × 372, con las esquinas redondeadas."""

    def __init__(self, parent, image: ctk.CTkImage, load: Optional[Callable[[], Optional[Image.Image]]] = None):
        """
        :param image: Lo que se ve al abrir la ficha: la carátula, o lo que ocupe su sitio mientras llega.
        :param load: Trae la carátula cuando no estaba en disco, o None si no puede. Se
            llama una vez, en un hilo: puede salir a la red y no puede tocar Tk.
        """
        super().__init__(parent, text="", font=Theme.font(*Theme.T_UI), image=image)
        if load is None:
            return
        window = self.winfo_toplevel()

        def _load():
            poster = load()
            if poster is not None and window.winfo_exists():
                window.after(0, self.__show, poster)

        threading.Thread(target=_load, daemon=True).start()

    def __show(self, poster: Image.Image) -> None:
        # La ficha puede haberse cerrado mientras llegaba.
        if self.winfo_exists():
            self.configure(image=round_image(poster, Metrics.SHEET_POSTER, Metrics.RADIUS_SHEET_POSTER))
