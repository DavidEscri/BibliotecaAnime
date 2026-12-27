__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "media_icons.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Iconos de trazo del selector de medio y de las vistas de manga, dibujados con PIL.

Cada uno se describe sobre una cuadrícula de 24 × 24 y se dibuja al tamaño que haga
falta, en el tono de cada tema. También está aquí la carátula de relleno: lo que se
ve mientras llega la de verdad.
"""

import os

from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw

from APIs.common.models import MediaType
from gui.library_item import LibraryItem
from gui.media_mode import DestinationKey
from gui.theme import ColorToken, Theme
from utils.utils import load_rounded_image, round_corners

#: Factor de supermuestreo: sin él, una diagonal o una curva de un píxel sale dentada.
_SUPERSAMPLE = 8

#: Lado de la cuadrícula en la que están descritos los trazos.
_GRID = 24.0

_Point = Tuple[float, float]


def _curve(start: _Point, control: _Point, end: _Point, steps: int = 12) -> List[_Point]:
    """:return: Puntos de una curva cuadrática de Bézier."""
    points = []
    for step in range(steps + 1):
        t = step / steps
        points.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t ** 2 * c
                            for a, b, c in zip(start, control, end)))
    return points


class _Pen:
    """Dibuja en la cuadrícula de 24 × 24 con extremos y esquinas redondeados."""

    def __init__(self, draw: ImageDraw.ImageDraw, scale: float, color: str, width: float):
        self.__draw = draw
        self.__scale = scale
        self.__color = color
        self.__width = width * scale

    def line(self, *points: _Point) -> None:
        """Una polilínea. PIL corta los cabos en recto, así que se rematan con un círculo."""
        scaled = [(x * self.__scale, y * self.__scale) for x, y in points]
        self.__draw.line(scaled, fill=self.__color, width=round(self.__width), joint="curve")
        radius = self.__width / 2
        for x, y in (scaled[0], scaled[-1]):
            self.__draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=self.__color)

    def circle(self, x: float, y: float, radius: float) -> None:
        """Un círculo en contorno, con el trazo centrado en su radio."""
        outer = (radius * self.__scale) + self.__width / 2
        x, y = x * self.__scale, y * self.__scale
        self.__draw.ellipse([x - outer, y - outer, x + outer, y + outer], outline=self.__color, width=round(self.__width))

    def dot(self, x: float, y: float) -> None:
        self.line((x, y), (x + 0.01, y))


def _home(pen: _Pen) -> None:
    pen.line((4, 11), (12, 4.5), (20, 11))
    pen.line((6, 10), (6, 19.5), (18, 19.5), (18, 10))
    pen.line((10, 19.5), (10, 14), (14, 14), (14, 19.5))


def _clock(pen: _Pen) -> None:
    pen.circle(12, 12, 8.5)
    pen.line((12, 7), (12, 12), (15.5, 14))


def _heart(pen: _Pen) -> None:
    right = _curve((12, 7), (14, 4), (17, 4)) + _curve((17, 4), (21, 4.5), (21, 8.5)) + _curve((21, 8.5), (21, 13.5), (12, 20))
    pen.line(*right, *[(24 - x, y) for x, y in reversed(right)])


def _book(pen: _Pen) -> None:
    right = _curve((12, 6), (15, 4), (21, 5)) + [(21, 19)] + _curve((21, 19), (15, 18), (12, 20))
    pen.line(*right, *[(24 - x, y) for x, y in reversed(right)])
    pen.line((12, 6), (12, 20))


def _list(pen: _Pen) -> None:
    for y in (6, 12, 18):
        pen.line((9, y), (21, y))
        pen.dot(4, y)


def _check(pen: _Pen) -> None:
    pen.line((4, 12.5), (9, 17.5), (20, 6.5))


def _magnifier(pen: _Pen) -> None:
    pen.circle(11, 11, 6.5)
    pen.line((16, 16), (21, 21))


def _play(pen: _Pen) -> None:
    pen.line((7, 5), (19, 12), (7, 19), (7, 5), (19, 12))


def _swap(pen: _Pen) -> None:
    pen.line((4, 8), (19, 8))
    pen.line((15, 4), (19, 8), (15, 12))
    pen.line((20, 16), (5, 16))
    pen.line((9, 12), (5, 16), (9, 20))


def _chevron(pen: _Pen) -> None:
    pen.line((9, 5), (16, 12), (9, 19))


def _chevron_left(pen: _Pen) -> None:
    pen.line((15, 5), (8, 12), (15, 19))


def _chevron_up(pen: _Pen) -> None:
    pen.line((5, 15), (12, 8), (19, 15))


def _chevron_down(pen: _Pen) -> None:
    pen.line((5, 9), (12, 16), (19, 9))


def _arrow_left(pen: _Pen) -> None:
    pen.line((20, 12), (4, 12))
    pen.line((10, 6), (4, 12), (10, 18))


def _close(pen: _Pen) -> None:
    pen.line((6, 6), (18, 18))
    pen.line((18, 6), (6, 18))


def _box(pen: _Pen, left: float, top: float, right: float, bottom: float) -> None:
    pen.line((left, top), (right, top), (right, bottom), (left, bottom), (left, top), (right, top))


def _strip(pen: _Pen) -> None:
    pen.line((8, 3), (8, 21))
    pen.line((16, 3), (16, 21))
    pen.line((8, 9), (16, 9))
    pen.line((8, 15), (16, 15))


def _page(pen: _Pen) -> None:
    _box(pen, 6.5, 4, 17.5, 20)


def _spread(pen: _Pen) -> None:
    _box(pen, 3, 5, 12, 19)
    _box(pen, 12, 5, 21, 19)


def _keyboard(pen: _Pen) -> None:
    _box(pen, 2.5, 6, 21.5, 18)
    for x in (6.5, 10.2, 13.8, 17.5):
        pen.dot(x, 10)
    pen.line((8, 14.2), (16, 14.2))


def _expand(pen: _Pen) -> None:
    for x, y in ((4, 4), (20, 4), (20, 20), (4, 20)):
        inward_x, inward_y = (5 if x < 12 else -5), (5 if y < 12 else -5)
        pen.line((x + inward_x, y), (x, y), (x, y + inward_y))


def _shrink(pen: _Pen) -> None:
    for x, y in ((9, 9), (15, 9), (15, 15), (9, 15)):
        outward_x, outward_y = (-5 if x < 12 else 5), (-5 if y < 12 else 5)
        pen.line((x + outward_x, y), (x, y), (x, y + outward_y))


def _sliders(pen: _Pen) -> None:
    pen.line((4, 7), (13, 7))
    pen.line((19, 7), (20, 7))
    pen.circle(16, 7, 3)
    pen.line((4, 17), (5, 17))
    pen.line((11, 17), (20, 17))
    pen.circle(8, 17, 3)


_GLYPHS: Dict[str, Callable[[_Pen], None]] = {
    "chevron_left": _chevron_left, "chevron_up": _chevron_up, "chevron_down": _chevron_down,
    "arrow_left": _arrow_left, "close": _close, "strip": _strip, "page": _page,
    "spread": _spread, "keyboard": _keyboard, "expand": _expand, "shrink": _shrink,
    "home": _home, "clock": _clock, "heart": _heart, "book": _book, "list": _list, "check": _check,
    "magnifier": _magnifier, "play": _play, "swap": _swap, "chevron": _chevron, "sliders": _sliders,
}

#: Icono que distingue cada medio sin depender del color.
MEDIA_GLYPHS: Dict[MediaType, str] = {MediaType.ANIME: "play", MediaType.MANGA: "book"}

#: Icono y color de «Inicio» y de cada vista de manga en la barra lateral.
_NAV: Dict[DestinationKey, Tuple[str, ColorToken]] = {
    DestinationKey.START:      ("home", Theme.TXT_2),
    DestinationKey.HOME:       ("clock", Theme.TXT_2),
    DestinationKey.FAVOURITES: ("heart", Theme.NAV_RED),
    DestinationKey.WATCHING:   ("book", Theme.NAV_TEAL),
    DestinationKey.PENDING:    ("list", Theme.NAV_AMBER),
    DestinationKey.FINISHED:   ("check", Theme.NAV_GREEN),
    DestinationKey.SEARCH:     ("magnifier", Theme.TXT_2),
}

#: Dibujos ya hechos (claro, oscuro). Se guarda el dibujo y no el ``CTkImage``, que
#: compartido retendría a todo widget que lo haya usado aunque ya esté destruido.
_ICON_CACHE: Dict[tuple, Tuple[Image.Image, Image.Image]] = {}


def draw_glyph(name: str, size: int, color: str, stroke: float = 1.9) -> Image.Image:
    """Dibuja un icono de un solo color sobre fondo transparente.

    :param name: Uno de los de este módulo.
    :param size: Lado, en píxeles.
    :param color: Color del trazo.
    :param stroke: Grosor del trazo, en unidades de la cuadrícula.
    """
    big = size * _SUPERSAMPLE
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    _GLYPHS[name](_Pen(ImageDraw.Draw(image), big / _GRID, color, stroke))
    return image.resize((size, size), Image.LANCZOS)


def media_icon(name: str, size: int, color: ColorToken, stroke: float = 1.9) -> ctk.CTkImage:
    """:return: Icono nuevo con sus variantes clara y oscura."""
    key = (name, size, color, stroke)
    if key not in _ICON_CACHE:
        # Al doble de su tamaño: con Windows al 125 % se ampliaría, y saldría borroso.
        _ICON_CACHE[key] = tuple(draw_glyph(name, size * 2, tone, stroke) for tone in color)
    light, dark = _ICON_CACHE[key]
    return ctk.CTkImage(light_image=light, dark_image=dark, size=(size, size))


def manga_nav_icon(destination: DestinationKey, size: Tuple[int, int]) -> ctk.CTkImage:
    """:return: Icono nuevo de «Inicio» o de una vista del modo manga, al tamaño pedido."""
    name, color = _NAV[destination]
    return media_icon(name, size[0], color)


def draw_cover_placeholder(size: Tuple[int, int], tone: int, name: str = "book") -> Image.Image:
    """Dibuja una carátula de relleno: un icono sobre un fondo discreto.

    :param size: Tamaño en píxeles.
    :param tone: 0 para el tema claro y 1 para el oscuro.
    :param name: El icono; por defecto, un libro.
    """
    image = Image.new("RGBA", size, Theme.LINE[tone])
    side = max(14, min(size) // 5)
    glyph = draw_glyph(name, side, Theme.TXT_3[tone], 1.5)
    image.alpha_composite(glyph, ((size[0] - side) // 2, (size[1] - side) // 2))
    return image


def cover_placeholder(size: Tuple[int, int], radius: int = 0, name: str = "book") -> ctk.CTkImage:
    """:return: Carátula de relleno nueva, al tamaño pedido y con las esquinas redondeadas."""
    key = ("cover", size, radius, name)
    if key not in _ICON_CACHE:
        _ICON_CACHE[key] = tuple(round_corners(draw_cover_placeholder(size, tone, name), size, radius) for tone in (0, 1))
    light, dark = _ICON_CACHE[key]
    return ctk.CTkImage(light_image=light, dark_image=dark, size=size)


def cover_or_placeholder(path: Optional[str], size: Tuple[int, int], radius: int, media: MediaType) -> ctk.CTkImage:
    """:return: La carátula que hay en esa ruta o, si no está en disco, la de relleno de su medio."""
    if path is None or not os.path.exists(path):
        return cover_placeholder(size, radius, MEDIA_GLYPHS[media])
    return load_rounded_image(path, size, radius)


def load_cover(path: Optional[str]) -> Optional[Image.Image]:
    """:return: La carátula que hay en esa ruta sin reducir, o None si no se puede leer."""
    if path is None:
        return None
    try:
        with Image.open(path) as cover:
            return cover.convert("RGB")
    except OSError:
        return None


def item_poster(item: LibraryItem, size: Tuple[int, int], radius: int = 0) -> ctk.CTkImage:
    """:return: La carátula de una obra guardada o, si aún no está en disco, la de relleno."""
    return cover_or_placeholder(item.poster_path, size, radius, item.media)
