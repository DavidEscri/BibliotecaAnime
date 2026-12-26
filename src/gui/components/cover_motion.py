__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "cover_motion.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Cómo se mueve una carátula: aparece con un fundido al llegar y crece un poco bajo el ratón.

El fundido es solo para las que llegan con la pantalla ya pintada. En las que estaban en
disco haría esperar por algo que ya se tiene.
"""

from typing import Callable, Tuple

import customtkinter as ctk
from PIL import Image

from gui.animation import FADE_MS, animator
from utils.utils import round_corners

#: Cuánto crece bajo el ratón. El marco no cambia de tamaño: lo que sobra se queda fuera.
ZOOM = 0.06


def zoomed(art: Image.Image, size: Tuple[int, int], radius: int, amount: float) -> Image.Image:
    """Amplía una carátula desde el centro, sin que crezca su marco.

    :param art: La carátula sin reducir.
    :param size: Tamaño del marco.
    :param radius: Radio de sus esquinas.
    :param amount: De 0, sin ampliar, a 1, ampliada del todo.
    """
    margin = (1 - 1 / (1 + ZOOM * amount)) / 2
    box = (art.width * margin, art.height * margin, art.width * (1 - margin), art.height * (1 - margin))
    return round_corners(art, size, radius, box)


def image_for(image: ctk.CTkImage, tone: int, pixels: Tuple[int, int]) -> Image.Image:
    """:return: El dibujo de una imagen en un tema (0, claro; 1, oscuro), al tamaño dado y en RGBA."""
    drawing = image.cget(("light_image", "dark_image")[tone]).convert("RGBA")
    return drawing if drawing.size == pixels else drawing.resize(pixels)


def fade_label(label: ctk.CTkLabel, before: Image.Image, image: ctk.CTkImage,
               on_end: Callable[[], None] = lambda: None) -> None:
    """Cambia la imagen de una etiqueta con un fundido.

    :param before: Lo que se ve ahora.
    :param on_end: Se llama cuando ya está puesta la definitiva.
    """
    size = image.cget("size")
    tone = 0 if ctk.get_appearance_mode() == "Light" else 1
    before, after = before.convert("RGBA").resize(size), image_for(image, tone, size)

    def _step(t: float) -> None:
        if t < 1:
            # Una imagen nueva cada vez: las que se comparten se quedan apuntando a la etiqueta.
            frame = Image.blend(before, after, t)
            label.configure(image=ctk.CTkImage(frame, frame, size=size))
            return
        label.configure(image=image)
        on_end()

    animator.run(label, "cover", FADE_MS, _step)
