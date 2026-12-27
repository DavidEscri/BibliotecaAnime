__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sidebar_foot.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El pie de la barra lateral: «Ajustes», el botón que cambia de tema y, si se ve contenido para adultos, su señal.

El sol y la luna son un mismo dibujo en dos puntos de un recorrido: el disco crece, los
rayos se recogen y otro círculo le da el bocado.
"""

import math

from typing import Callable, Optional

import customtkinter as ctk
from PIL import Image, ImageDraw

from gui.animation import CROSS_MS, THEME_MS, animator
from gui.components.adult_sign import draw_adult_sign
from gui.components.media_icons import media_icon
from gui.components.painted_frame import PaintedFrame
from gui.theme import ColorToken, Metrics, Theme

#: Factor de supermuestreo del dibujo, y lado de la cuadrícula en la que está descrito.
_SUPERSAMPLE = 6
_GRID = 24.0
#: Radio del disco, y centro del círculo que le da el bocado, siendo sol y siendo luna.
_DISC = (4.4, 8.2)
_BITE = ((29.0, -2.0), (17.0, 8.0))
_BITE_RADIUS = 7.2
#: Dónde empieza y acaba cada rayo, desde el centro, y lo que giran todos al recogerse, en grados.
_RAY = (7.6, 10.0)
_RAY_TURN = 70
#: Lo que se queda la señal «+18» ya tachada antes de irse, en milisegundos.
_CROSSED_MS = 450


def draw_sun_moon(side: int, color: str, moon: float) -> Image.Image:
    """Dibuja el sol, la luna o un punto intermedio, sobre fondo transparente.

    :param side: Lado, en píxeles.
    :param moon: 0 es el sol y 1, la luna.
    """
    scale = side * _SUPERSAMPLE / _GRID
    mask = Image.new("L", (side * _SUPERSAMPLE,) * 2, 0)
    draw = ImageDraw.Draw(mask)

    def _disc(x: float, y: float, radius: float, fill: int) -> None:
        draw.ellipse([value * scale for value in (x - radius, y - radius, x + radius, y + radius)], fill=fill)

    def _between(start: float, end: float) -> float:
        return start + (end - start) * moon

    _disc(12, 12, _between(*_DISC), 255)
    _disc(_between(_BITE[0][0], _BITE[1][0]), _between(_BITE[0][1], _BITE[1][1]), _BITE_RADIUS, 0)
    if moon < 1:
        for index in range(8):
            angle = math.radians(index * 45 + _RAY_TURN * moon)
            start, end = ((12 + math.cos(angle) * reach * (1 - moon), 12 + math.sin(angle) * reach * (1 - moon)) for reach in _RAY)
            draw.line([value * scale for value in (*start, *end)], fill=255, width=round(2 * scale * (1 - moon)) or 1)
            for point in (start, end):
                _disc(*point, 1 - moon, 255)
    image = Image.new("RGBA", (side, side), color)
    image.putalpha(mask.resize((side, side), Image.LANCZOS))
    return image


class _FootButton(PaintedFrame):
    """Un icono que se pulsa, con su nombre al lado si la barra está desplegada."""

    _ICON = 19
    #: Margen del icono cuando lleva el nombre, y separación entre los dos.
    __PAD = Metrics.NAV_ITEM_PAD_X - 10
    __GAP = 10

    def __init__(self, parent: ctk.CTkFrame, on_click: Callable[[], None], text: str = ""):
        self.__text = text
        self.__shows_text = False
        super().__init__(parent, width=Metrics.FOOT_BUTTON, height=Metrics.FOOT_BUTTON, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self._canvas.configure(cursor="hand2")
        self.bind("<Button-1>", lambda _event: on_click())
        self.bind("<Enter>", lambda _event: self._fade_to(Theme.CARD_HOVER, Metrics.RADIUS_CONTROL))
        self.bind("<Leave>", lambda _event: self._fade_to(Theme.TRANSPARENT, 0))

    def show_text(self, shown: bool) -> None:
        """Enseña o quita el nombre. El ancho se lo da quien lo coloca."""
        if shown != self.__shows_text:
            self.__shows_text = shown
            self._repaint()

    def _icon(self) -> ctk.CTkImage:
        """:return: El icono tal y como toca ahora."""
        raise NotImplementedError

    def _paint(self, width: int, height: int) -> None:
        side = round(self._ICON * self._get_widget_scaling())
        if not self.__shows_text:
            self._draw_image((width - side) // 2, (height - side) // 2, self._icon())
            return
        font, left = self._font_of(Theme.font(*Theme.T_UI)), self._px(self.__PAD)
        self._draw_image(left, (height - side) // 2, self._icon())
        self._draw_text(left + side + self._px(self.__GAP), (height - self._line_height(font)) // 2, self.__text, font, Theme.TXT_2)


class _SettingsButton(_FootButton):
    """Abre los ajustes."""

    def __init__(self, parent: ctk.CTkFrame, on_click: Callable[[], None]):
        self.__image: Optional[ctk.CTkImage] = None
        super().__init__(parent, on_click, "Ajustes")

    def _icon(self) -> ctk.CTkImage:
        if self.__image is None:
            self.__image = media_icon("sliders", self._ICON, Theme.TXT_2)
        return self.__image


class ThemeButton(_FootButton):
    """Un sol con el tema claro y una luna con el oscuro. Sigue al tema, lo cambie quien lo cambie."""

    _ICON = 21
    _COLOR: ColorToken = Theme.TXT_2

    def __init__(self, parent: ctk.CTkFrame, on_click: Callable[[], None]):
        super().__init__(parent, on_click)
        #: Por dónde va del sol, 0, a la luna, 1.
        self.__moon = self.__target()

    def __target(self) -> float:
        return 1.0 if self._get_appearance_mode() == "dark" else 0.0

    def _set_appearance_mode(self, mode_string: str) -> None:
        super()._set_appearance_mode(mode_string)
        start, end = self.__moon, self.__target()
        if start == end:
            return

        def _step(t: float) -> None:
            self.__moon = start + (end - start) * t
            self._repaint()

        animator.run(self, "theme", THEME_MS, _step)

    def _icon(self) -> ctk.CTkImage:
        side = round(self._ICON * self._get_widget_scaling())
        light, dark = (draw_sun_moon(side, tone, self.__moon) for tone in self._COLOR)
        return ctk.CTkImage(light_image=light, dark_image=dark, size=(self._ICON, self._ICON))


class _AdultButton(_FootButton):
    """La señal «+18», que se tacha antes de irse."""

    _ICON = 30

    def __init__(self, parent: ctk.CTkFrame, on_click: Callable[[], None]):
        super().__init__(parent, on_click)
        self.__crossed = 0.0

    def uncross(self) -> None:
        """La deja en color."""
        animator.cancel(self, "cross")
        self.__set_crossed(0.0)

    def cross_out(self) -> None:
        """La tacha."""
        animator.run(self, "cross", CROSS_MS, self.__set_crossed)

    def __set_crossed(self, crossed: float) -> None:
        self.__crossed = crossed
        self._repaint()

    def _icon(self) -> ctk.CTkImage:
        side = round(self._ICON * self._get_widget_scaling())
        light, dark = (draw_adult_sign(side, tone, self.__crossed) for tone in (0, 1))
        return ctk.CTkImage(light_image=light, dark_image=dark, size=(self._ICON, self._ICON))


class SidebarFoot(ctk.CTkFrame):
    """Los botones: en fila con la barra desplegada y en columna con ella plegada."""

    def __init__(self, parent: ctk.CTkFrame, on_settings: Callable[[], None], on_theme: Callable[[], None], on_adults: Callable[[], None]):
        """
        :param on_settings: Abre los ajustes.
        :param on_theme: Pasa del tema claro al oscuro, o al revés.
        :param on_adults: Oculta el contenido para adultos.
        """
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.settings_button = _SettingsButton(self, on_settings)
        self.theme_button = ThemeButton(self, on_theme)
        self.adult_button = _AdultButton(self, lambda: on_adults() if self.__shows_adults else None)
        self.__shows_adults = False
        self.__is_collapsed = False
        self.__leaving_job: Optional[str] = None

    def set_adults(self, shown: bool) -> None:
        """Pone la señal «+18» porque se ve ese contenido, o la tacha y la quita porque ya no."""
        if shown == self.__shows_adults:
            return
        self.__shows_adults = shown
        if self.__leaving_job is not None:
            self.after_cancel(self.__leaving_job)
            self.__leaving_job = None
        if shown:
            self.adult_button.uncross()
            self.__place_adult_button()
        else:
            self.adult_button.cross_out()
            self.__leaving_job = self.after(CROSS_MS + _CROSSED_MS, self.__remove_adult_button)

    def __place_adult_button(self) -> None:
        self.adult_button.grid(row=1 if self.__is_collapsed else 0, column=0 if self.__is_collapsed else 1,
                               padx=0 if self.__is_collapsed else (4, 0), pady=(4, 0) if self.__is_collapsed else 0)

    def __remove_adult_button(self) -> None:
        self.__leaving_job = None
        self.adult_button.grid_remove()

    def show(self, collapsed: bool) -> None:
        """Coloca los botones según esté la barra."""
        self.__is_collapsed = collapsed
        self.grid_columnconfigure(0, weight=0 if collapsed else 1)
        self.settings_button.show_text(not collapsed)
        self.settings_button.grid(row=0, column=0, sticky="" if collapsed else "ew")
        if self.adult_button.winfo_manager():
            self.__place_adult_button()
        self.theme_button.grid(row=2 if collapsed else 0, column=0 if collapsed else 2,
                               padx=0 if collapsed else (4, 0), pady=(4, 0) if collapsed else 0)
