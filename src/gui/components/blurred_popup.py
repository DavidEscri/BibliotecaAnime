__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "blurred_popup.py"
__version__ = "0.4"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una tarjeta que flota sobre la ventana, con lo de detrás difuminado.

Tk no tiene transparencias entre widgets, así que se hace con una foto: se retrata la ventana,
se difumina y se pinta en un lienzo que la tapa entera. La tarjeta va dibujada en esa misma
imagen y sus textos, en el lienzo: con widgets, las esquinas saldrían de un color liso y
abrirla costaría el triple.
"""

import ctypes
import tkinter

from ctypes import wintypes
from typing import Callable, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageTk

from gui.components.media_icons import draw_glyph
from gui.theme import ColorToken, Theme
from utils.utils import round_corners

#: Un hueco que se puede pulsar: izquierda, arriba, derecha y abajo, en píxeles, y lo que hace.
_Hot = Tuple[float, float, float, float, Callable[[], None]]

#: La foto se difumina reducida: cuesta mucho menos y al ampliarla se difumina otra vez.
_SHRINK = 4
_BLUR = 1.7
#: Cuánto del color de fondo del tema se mezcla con la foto, para que la tarjeta se lea sobre cualquier página.
_VEIL = 0.3
#: Radio de las esquinas y tamaño de la sombra, a escala 1.
_RADIUS = 16
_SHADOW = 26
_SHADOW_ALPHA = 110
_SUPERSAMPLE = 2


def photograph(window: tkinter.Misc) -> Optional[Image.Image]:
    """:return: Lo que enseña ahora la ventana, sin su marco, aunque otra la tape; None si Windows no la da."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    for function in (user32.GetWindowDC, gdi32.CreateCompatibleDC, gdi32.CreateCompatibleBitmap, gdi32.SelectObject):
        function.restype = wintypes.HANDLE
    window.update_idletasks()
    width, height = window.winfo_width(), window.winfo_height()
    handle = wintypes.HWND(int(window.wm_frame(), 16))
    source = wintypes.HANDLE(user32.GetWindowDC(handle))
    memory = wintypes.HANDLE(gdi32.CreateCompatibleDC(source))
    bitmap = wintypes.HANDLE(gdi32.CreateCompatibleBitmap(source, width, height))
    previous = wintypes.HANDLE(gdi32.SelectObject(memory, bitmap))
    try:
        # 3 = PW_CLIENTONLY | PW_RENDERFULLCONTENT.
        if not user32.PrintWindow(handle, memory, 3):
            return None
        gdi32.SelectObject(memory, previous)
        # BITMAPINFOHEADER de 32 bits y de arriba abajo, que es lo que dice el alto negativo.
        header = (ctypes.c_uint32 * 10)(40, width, ctypes.c_uint32(-height).value, 1 | 32 << 16)
        pixels = ctypes.create_string_buffer(width * height * 4)
        if gdi32.GetDIBits(memory, bitmap, 0, height, pixels, header, 0) != height:
            return None
        return Image.frombuffer("RGB", (width, height), pixels, "raw", "BGRX", 0, 1)
    finally:
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory)
        user32.ReleaseDC(handle, source)


def repaint(window: tkinter.Misc) -> None:
    """Hace que Windows repinte ya una ventana entera, con lo que tenía tapado: por su cuenta no lo hace, y saldría viejo en la foto."""
    window.update_idletasks()
    # 0x181 = RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_UPDATENOW.
    ctypes.windll.user32.RedrawWindow(wintypes.HWND(int(window.wm_frame(), 16)), None, None, 0x181)


class CardPen:
    """Con lo que el contenido se dibuja en la tarjeta. Todo en medidas a escala 1, desde su esquina de arriba a la izquierda."""

    def __init__(self, canvas: tkinter.Canvas, image: Image.Image, left: int, top: int, scale: float, tone: int):
        self.__canvas = canvas
        self.__image = image
        self.__draw = ImageDraw.Draw(image)
        self.__left = left
        self.__top = top
        self.__scale = scale
        self.__tone = tone
        self.texts: List[int] = []
        self.hots: List[_Hot] = []

    def box(self, x: float, y: float, width: float, height: float, radius: float = 0, fill: Optional[ColorToken] = None,
            border: Optional[ColorToken] = None) -> None:
        """Un rectángulo de esquinas redondeadas."""
        zoom = self.__scale * _SUPERSAMPLE
        self.__draw.rounded_rectangle(
            (x * zoom, y * zoom, (x + width) * zoom - 1, (y + height) * zoom - 1), radius=radius * zoom,
            fill=fill[self.__tone] if fill else None, outline=border[self.__tone] if border else None, width=_SUPERSAMPLE)

    def text(self, x: float, y: float, text: str, size: int, color: ColorToken, bold: bool = False, wrap: float = 0,
             anchor: str = "w") -> None:
        """Un texto, centrado de alto en ``y``."""
        self.texts.append(self.__canvas.create_text(
            self.__left + x * self.__scale, self.__top + y * self.__scale, text=text, fill=color[self.__tone], anchor=anchor,
            width=round(wrap * self.__scale), justify="left",
            font=(Theme.FAMILY, -round(size * self.__scale), "bold" if bold else "normal")))

    def link(self, x: float, y: float, text: str, size: int, width: float, on_click: Callable[[], None]) -> None:
        """Un texto que se puede pulsar, con su borde derecho en ``x`` y centrado de alto en ``y``.

        :param width: Lo que ocupa el texto, a escala 1.
        """
        self.text(x, y, text, size, Theme.TXT, True, anchor="e")
        right, middle, reach = self.__left + x * self.__scale, self.__top + y * self.__scale, 8 * self.__scale
        half = (size / 2 + 8) * self.__scale
        self.hots.append((right - width * self.__scale - reach, middle - half, right + reach, middle + half, on_click))

    def area(self, x: float, y: float, width: float, height: float, on_click: Callable[[], None]) -> None:
        """Un hueco que se puede pulsar sin dibujar nada. Lo que se dibuje dentro con su propia acción manda si va antes."""
        left, top = self.__left + x * self.__scale, self.__top + y * self.__scale
        self.hots.append((left, top, left + width * self.__scale, top + height * self.__scale, on_click))

    def picture(self, x: float, y: float, width: int, height: int, picture: Image.Image, radius: int = 5) -> None:
        """Una imagen con las esquinas redondeadas, reducida a ese tamaño."""
        zoom = self.__scale * _SUPERSAMPLE
        size = (round(width * zoom), round(height * zoom))
        rounded = round_corners(picture, size, round(radius * zoom))
        self.__image.paste(rounded, (round(x * zoom), round(y * zoom)), rounded)

    def drawing(self, x: float, y: float, side: float, draw: Callable[[int], Image.Image]) -> None:
        """Un dibujo cuadrado con transparencia, centrado en un punto.

        :param draw: Lo dibuja al lado que se le pida, en píxeles.
        """
        zoom = self.__scale * _SUPERSAMPLE
        drawn = draw(round(side * zoom))
        self.__image.paste(drawn, (round((x - side / 2) * zoom), round((y - side / 2) * zoom)), drawn)

    def widget(self, x: float, y: float, widget: tkinter.Misc) -> None:
        """Coloca un widget de verdad, para lo que no se puede dibujar: un campo de texto."""
        place = self.__left + x * self.__scale, self.__top + y * self.__scale
        item = next((item for item in self.__canvas.find_all() if self.__canvas.type(item) == "window"
                     and self.__canvas.itemcget(item, "window") == str(widget)), None)
        if item is not None:
            self.__canvas.coords(item, *place)
        else:
            self.__canvas.create_window(*place, anchor="nw", window=widget)

    def icon(self, x: float, y: float, name: str, side: int, color: ColorToken, on_click: Callable[[], None]) -> None:
        """Un icono centrado en un punto, que se puede pulsar con holgura."""
        zoom = self.__scale * _SUPERSAMPLE
        glyph = draw_glyph(name, round(side * zoom), color[self.__tone])
        self.__image.paste(glyph, (round((x - side / 2) * zoom), round((y - side / 2) * zoom)), glyph)
        left, top, reach = self.__left + x * self.__scale, self.__top + y * self.__scale, side * self.__scale
        self.hots.append((left - reach, top - reach, left + reach, top + reach, on_click))


class BlurredPopup(tkinter.Canvas):
    """La tarjeta y el fondo. Se coloca sola sobre toda la ventana; quien la abre le da el teclado y la destruye."""

    def __init__(self, window: tkinter.Misc, size: Tuple[int, int], draw: Callable[[CardPen], None], on_close: Callable[[], None]):
        """
        :param window: Ventana que se tapa.
        :param size: Ancho y alto de la tarjeta, a escala 1.
        :param draw: Dibuja el contenido. Se vuelve a llamar si cambia el tamaño de la ventana.
        :param on_close: Se llama al pulsar fuera de la tarjeta.
        """
        self.__tone = 0 if ctk.get_appearance_mode() == "Light" else 1
        self.__blurred = self.__blur(window)
        super().__init__(window, highlightthickness=0, bd=0, bg=Theme.PANEL[self.__tone])
        self.__scale = ctk.ScalingTracker.get_widget_scaling(window)
        self.__size = (round(size[0] * self.__scale), round(size[1] * self.__scale))
        self.__draw_content = draw
        self.__on_close = on_close
        self.__photo: Optional[ImageTk.PhotoImage] = None
        self.__painted_size = (0, 0)
        self.__card = (0, 0, 0, 0)
        self.__hots: List[_Hot] = []
        # Pintada antes de colocarla: así no parpadea vacía.
        self.__paint(window.winfo_width(), window.winfo_height())
        self.bind("<Configure>", lambda event: self.__paint(event.width, event.height))
        self.bind("<Button-1>", self.__on_click)
        self.bind("<Motion>", lambda event: self.configure(cursor="hand2" if self.__hot_at(event) else ""))
        self.place(relx=0, rely=0, relwidth=1, relheight=1)

    @property
    def tone(self) -> int:
        """:return: 0 si se pintó con el tema claro y 1 si con el oscuro. No lo sigue: si cambia, hay que abrir otra."""
        return self.__tone

    def redraw(self, size: Optional[Tuple[int, int]] = None) -> None:
        """Vuelve a dibujar la tarjeta porque ha cambiado lo que cuenta.

        :param size: Su ancho y alto nuevos, a escala 1; None si no cambian.
        """
        if size is not None:
            self.__size = (round(size[0] * self.__scale), round(size[1] * self.__scale))
        window, self.__painted_size = self.__painted_size, (0, 0)
        self.__paint(*window)

    def __hot_at(self, event) -> Optional[Callable[[], None]]:
        """:return: Lo que hace pulsar en ese punto, si hace algo."""
        return next((command for left, top, right, bottom, command in self.__hots
                     if left <= event.x < right and top <= event.y < bottom), None)

    def __on_click(self, event) -> None:
        left, top, right, bottom = self.__card
        command = self.__hot_at(event)
        if command is not None:
            command()
        elif not (left <= event.x < right and top <= event.y < bottom):
            self.__on_close()

    def __blur(self, window: tkinter.Misc) -> Image.Image:
        """:return: La foto de la ventana, pequeña y difuminada, con un velo del color del tema."""
        try:
            photo = photograph(window)
        except Exception as exc:
            print(f"No se pudo retratar la ventana para difuminarla: {exc}")
            photo = None
        veil = Theme.BG[self.__tone]
        if photo is None:
            return Image.new("RGB", (8, 8), veil)
        small = photo.reduce(_SHRINK).filter(ImageFilter.GaussianBlur(_BLUR))
        return Image.blend(small, Image.new("RGB", small.size, veil), _VEIL)

    def __paint(self, width: int, height: int) -> None:
        """Pinta el fondo al tamaño de la ventana y, encima, la tarjeta con su sombra."""
        if (width, height) == self.__painted_size or width <= 1:
            return
        self.__painted_size = (width, height)
        # Los widgets no se quitan: el campo en el que se está escribiendo perdería el teclado.
        self.delete(*(item for item in self.find_all() if self.type(item) != "window"))
        image = self.__blurred.resize((width, height), Image.BILINEAR)
        card_w, card_h = self.__size
        left, top = (width - card_w) // 2, (height - card_h) // 2
        self.__card = (left, top, left + card_w, top + card_h)
        self.__paint_shadow(image)

        big = Image.new("RGB", (card_w * _SUPERSAMPLE, card_h * _SUPERSAMPLE), Theme.PANEL[self.__tone])
        logical_w, logical_h = card_w / self.__scale, card_h / self.__scale
        self.__photo = None
        background = self.create_image(0, 0, anchor="nw")
        pen = CardPen(self, big, left, top, self.__scale, self.__tone)
        pen.box(0, 0, logical_w, logical_h, _RADIUS, border=Theme.LINE)
        self.__draw_content(pen)
        self.__hots = pen.hots
        mask = Image.new("L", big.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, big.width - 1, big.height - 1), radius=_RADIUS * self.__scale * _SUPERSAMPLE, fill=255)
        image.paste(big.reduce(_SUPERSAMPLE), (left, top), mask.reduce(_SUPERSAMPLE))
        self.__photo = ImageTk.PhotoImage(image, master=self)
        self.itemconfigure(background, image=self.__photo)

    def __paint_shadow(self, image: Image.Image) -> None:
        """Oscurece alrededor de la tarjeta. También se difumina en pequeño."""
        left, top, right, bottom = self.__card
        reach = round(_SHADOW * self.__scale)
        size = (right - left + 4 * reach, bottom - top + 4 * reach)
        mask = Image.new("L", (size[0] // 4, size[1] // 4), 0)
        ImageDraw.Draw(mask).rounded_rectangle((reach // 2, reach // 2, mask.width - reach // 2, mask.height - reach // 2),
                                               radius=round(_RADIUS * self.__scale) // 4, fill=_SHADOW_ALPHA)
        mask = mask.filter(ImageFilter.GaussianBlur(reach / 6)).resize(size, Image.BILINEAR)
        image.paste(Image.new("RGB", size, Theme.VIDEO_BG[0]), (left - 2 * reach, top - 2 * reach + reach // 3), mask)
