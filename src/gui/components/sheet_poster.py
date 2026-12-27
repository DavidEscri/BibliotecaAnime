__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sheet_poster.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Carátula grande de una ficha, que puede llegar después de pintarla."""

from typing import Callable, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from gui.components.adult_sign import marked_cover
from gui.components.cover_motion import fade_label, image_for
from gui.theme import Metrics, Theme
from utils.threads import start_thread
from utils.utils import round_image


class SheetPoster(ctk.CTkLabel):
    """La carátula a 248 × 372, con las esquinas redondeadas.

    :ivar on_image: Se llama cuando llega la carátula, para lo que se dibuje sobre ella.
    """

    def __init__(self, parent, image: ctk.CTkImage, load: Optional[Callable[[], Optional[Image.Image]]] = None,
                 is_adult: bool = False):
        """
        :param image: Lo que se ve al abrir la ficha: la carátula, o lo que ocupe su sitio mientras llega.
        :param load: Trae la carátula cuando no estaba en disco, o None si no puede. Se
            llama una vez, en un hilo: puede salir a la red y no puede tocar Tk.
        :param is_adult: Si lleva la señal «+18», en la esquina que no ocupa el corazón.
        """
        self.__is_adult = is_adult
        super().__init__(parent, text="", font=Theme.font(*Theme.T_UI),
                         image=marked_cover(image, is_adult, ctk.ScalingTracker.get_widget_scaling(parent)))
        self.on_image: Callable[[], None] = lambda: None
        if load is None:
            return
        window = self.winfo_toplevel()

        def _load():
            poster = load()
            if poster is not None and window.winfo_exists():
                window.after(0, self.__show, poster)

        start_thread(_load)

    def __show(self, poster: Image.Image) -> None:
        # La ficha puede haberse cerrado mientras llegaba.
        if self.winfo_exists():
            before = image_for(self.cget("image"), 0 if ctk.get_appearance_mode() == "Light" else 1, Metrics.SHEET_POSTER)
            image = marked_cover(round_image(poster, Metrics.SHEET_POSTER, Metrics.RADIUS_SHEET_POSTER), self.__is_adult,
                                 ctk.ScalingTracker.get_widget_scaling(self))
            fade_label(self, before, image, on_end=self.on_image)

    def corner(self, side: int) -> Tuple[Image.Image, Image.Image]:
        """:return: El cuadrado de su esquina superior derecha tal como se ve en el tema claro y en el oscuro.

        :param side: Lado del cuadrado, en píxeles.
        """
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        width, height = (round(length * scale) for length in Metrics.SHEET_POSTER)
        image = self.cget("image")
        return tuple(image.cget(name).convert("RGBA").resize((width, height)).crop((width - side, 0, width, side))
                     for name in ("light_image", "dark_image"))
