__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "adult_sign.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La señal «+18». En color, el contenido para adultos se ve; tachada y en gris, está oculto."""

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
