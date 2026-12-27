__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "cover_motion.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Cómo se mueve una carátula: aparece con un fundido al llegar y crece un poco bajo el ratón.

El fundido es solo para las que llegan con la pantalla ya pintada. En las que estaban en
disco haría esperar por algo que ya se tiene.
"""

from typing import Callable, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from gui.animation import FADE_MS, ZOOM_MS, animator
from gui.components.adult_sign import stamp_cover
from gui.theme import ColorToken
from utils.utils import corner_mask

#: Cuánto crece bajo el ratón. El marco no cambia de tamaño: lo que sobra se queda fuera.
ZOOM = 0.06


def zoomed(art: Image.Image, size: Tuple[int, int], radius: int, amount: float, background: str) -> Image.Image:
    """Amplía una carátula desde el centro, sin que crezca su marco.

    :param art: La carátula sin reducir, en RGB.
    :param size: Tamaño del marco, en píxeles, y ``radius``, el de sus esquinas.
    :param amount: De 0, sin ampliar, a 1, ampliada del todo.
    :param background: Color que tiene detrás.
    :return: Imagen opaca. Con transparencia, a Tk le cuesta el doble pintarla.
    """
    margin = (1 - 1 / (1 + ZOOM * amount)) / 2
    box = (art.width * margin, art.height * margin, art.width * (1 - margin), art.height * (1 - margin))
    # Mientras se mueve no se aprecia el detalle, y así cuesta la mitad.
    drawing = art.resize(size, Image.LANCZOS if amount == 1 else Image.BILINEAR, box)
    frame = Image.new("RGB", size, background)
    frame.paste(drawing, mask=corner_mask(size, radius))
    return frame


def flattened(image: Image.Image, background: str) -> Image.Image:
    """:return: Una imagen en RGBA, ya opaca sobre ese color."""
    frame = Image.new("RGB", image.size, background)
    frame.paste(image, mask=image.getchannel("A"))
    return frame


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


def zoom_label(label: ctk.CTkLabel, load_art: Callable[[], Optional[Image.Image]], radius: int, background: ColorToken,
               is_adult: bool = False) -> None:
    """Hace que la carátula de una etiqueta crezca bajo el ratón.

    :param label: Etiqueta cuya imagen ya es la carátula.
    :param load_art: Da la carátula sin reducir, o None si no la hay. Se llama al entrar el ratón.
    :param radius: Radio de sus esquinas.
    :param background: Color que tiene detrás.
    :param is_adult: Si lleva la señal «+18», que no crece con ella.
    """
    still = label.cget("image")
    size = still.cget("size")
    amount, art = 0.0, None

    def _to(end: float) -> None:
        nonlocal art
        if art is None and end:
            art = load_art()
        if art is None:
            return
        start = amount

        def _step(t: float) -> None:
            nonlocal amount, art
            amount = start + (end - start) * t
            if amount:
                tone = background[0 if ctk.get_appearance_mode() == "Light" else 1]
                scaling = ctk.ScalingTracker.get_widget_scaling(label)
                pixels = round(size[0] * scaling), round(size[1] * scaling)
                frame = zoomed(art, pixels, round(radius * scaling), amount, tone)
                if is_adult:
                    stamp_cover(frame, scaling)
                label.configure(image=ctk.CTkImage(frame, frame, size=size))
            else:
                art = None
                label.configure(image=still)

        animator.run(label, "zoom", ZOOM_MS, _step)

    label.bind("<Enter>", lambda _event: _to(1.0), add="+")
    # Al pulsar se esconde la vista, y entonces no llega ningún <Leave>.
    for sequence in ("<Leave>", "<Button-1>"):
        label.bind(sequence, lambda _event: _to(0.0), add="+")
