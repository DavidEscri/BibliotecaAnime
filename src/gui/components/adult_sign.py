__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "adult_sign.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La señal «+18». En el pie de la barra, en color, el contenido para adultos se ve; tachada y en gris, está oculto.

Sobre una carátula marca que esa obra lo es. Ahí es la misma en los dos temas, como los sellos de
estado: lo que tiene detrás es la carátula, no la aplicación.
"""

from functools import lru_cache
from typing import Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from gui.animation import mix
from gui.theme import Theme

#: Factor de supermuestreo.
_SUPERSAMPLE = 6
#: Medidas sobre un lado de 100: grosor del aro, ancho del número y de la barra, y la barra con su separación.
_RING, _TEXT_W, _BAR, _BAR_GAP = 9, 68, 9, 17
#: Dónde empieza y acaba la barra.
_BAR_ENDS = ((16.5, 83.5), (83.5, 16.5))
#: La extranegra de Windows y, si faltara, la negrita.
_FONTS = ("seguibl.ttf", "segoeuib.ttf")
#: Sobre una carátula de menos de ese ancho, el lado de la señal y lo que se separa de la esquina, a escala 1.
_ON_COVERS = ((40, 22, 2), (80, 24, 4), (240, 32, 8), (float("inf"), 44, 10))


def _font(width: float) -> ImageFont.ImageFont:
    """:return: La fuente al tamaño en el que «+18» ocupa ese ancho."""
    for name in _FONTS:
        try:
            size = 100
            return ImageFont.truetype(name, max(1, round(size * width / ImageFont.truetype(name, size).getlength("+18"))))
        except OSError:
            continue
    return ImageFont.load_default()


def draw_adult_sign(side: int, tone: int, crossed: float = 0.0) -> Image.Image:
    """Dibuja la señal sobre fondo transparente.

    :param side: Lado, en píxeles.
    :param tone: 0 para el tema claro y 1 para el oscuro.
    :param crossed: Cuánto está tachada, de 0 a 1.
    """
    big = side * _SUPERSAMPLE
    scale = big / 100
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, big - 1, big - 1), fill=mix(Theme.ADULT_ON[tone], Theme.ADULT_OFF[tone], crossed))
    draw.ellipse((_RING * scale, _RING * scale, big - 1 - _RING * scale, big - 1 - _RING * scale), fill=Theme.CARD[tone])
    draw.text((big / 2, big / 2), "+18", font=_font(_TEXT_W * scale), anchor="mm",
              fill=mix(Theme.TXT[tone], Theme.TXT_3[tone], crossed))
    if crossed > 0:
        (x, y), (end_x, end_y) = _BAR_ENDS
        end = (x + (end_x - x) * crossed, y + (end_y - y) * crossed)
        for color, width in ((Theme.CARD[tone], _BAR_GAP), (Theme.ADULT_ON[tone], _BAR)):
            draw.line([value * scale for value in (x, y, *end)], fill=color, width=round(width * scale))
    # La separación de la barra se sale del círculo.
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    image.putalpha(mask)
    return image.resize((side, side), Image.LANCZOS)


@lru_cache(maxsize=16)
def _drawing_on_cover(side: int) -> Image.Image:
    """:return: La señal como va sobre una carátula. Hay pocos tamaños, y no se modifica."""
    return draw_adult_sign(side, 0)


def sign_place(cover_width: float) -> Tuple[int, int]:
    """:return: Lado de la señal y lo que se separa de la esquina en una carátula de ese ancho, todo a escala 1."""
    return next((side, inset) for limit, side, inset in _ON_COVERS if cover_width < limit)


def cover_sign(side: int, scaling: float) -> ctk.CTkImage:
    """:return: La señal, lista para dibujarla sobre una carátula sin que se reescale.

    :param side: Lado a escala 1.
    """
    drawing = _drawing_on_cover(round(side * scaling))
    return ctk.CTkImage(drawing, drawing, size=(side, side))


def stamp_cover(cover: Image.Image, scaling: float) -> None:
    """Pone la señal en la esquina de arriba a la izquierda de una carátula, que se modifica.

    :param cover: La carátula al tamaño de la pantalla, en RGB o en RGBA.
    """
    side, inset = (round(length * scaling) for length in sign_place(cover.width / scaling))
    sign = _drawing_on_cover(side)
    if cover.mode == "RGBA":
        cover.alpha_composite(sign, (inset, inset))
    else:
        cover.paste(sign, (inset, inset), sign)


def marked_cover(image: ctk.CTkImage, is_adult: bool, scaling: float) -> ctk.CTkImage:
    """La carátula de una etiqueta, con la señal si le toca: Tk no puede poner encima otra con transparencia.

    :return: Una imagen nueva, o la misma si la obra no es para adultos.
    """
    if not is_adult:
        return image
    size = image.cget("size")
    pixels = round(size[0] * scaling), round(size[1] * scaling)
    drawings = [image.cget(name).convert("RGBA").resize(pixels, Image.LANCZOS) for name in ("light_image", "dark_image")]
    for drawing in drawings:
        stamp_cover(drawing, scaling)
    return ctk.CTkImage(*drawings, size=size)
