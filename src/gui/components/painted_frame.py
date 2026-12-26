__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "painted_frame.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Un marco que dibuja su contenido en su propio lienzo, en vez de llenarse de widgets.

Cada widget de CustomTkinter son de dos a cuatro ventanas de Tk, y lo que tarda una
pantalla en salir es proporcional a cuántas tiene. Un ``CTkFrame`` ya lleva dentro un
lienzo con su fondo: aquí los textos, las imágenes, los interruptores y las barras se
dibujan encima, con las mismas piezas que usa CustomTkinter, para que se vean igual.

Las medidas de los métodos de dibujo van en píxeles de pantalla: ``_px()`` pasa a
ellos una de ``Metrics``.
"""

import math
import tkinter

from typing import Dict, List, Optional, Tuple

import customtkinter as ctk
from customtkinter.windows.widgets.core_rendering import DrawEngine

from gui.theme import ColorToken

#: Fuente con la que CustomTkinter dibuja sus esquinas redondeadas.
_SHAPES_FONT = "CustomTkinter_shapes_font"
#: Lo que se dibuja aquí, para distinguirlo de las piezas del marco.
_TAG = "painted"

#: Medidas de texto ya pedidas a Tk. La fuente va con su tamaño en píxeles, así que cada escala tiene las suyas.
_LINE_HEIGHTS: Dict[tuple, int] = {}
_TEXT_WIDTHS: Dict[Tuple[tuple, str], int] = {}
#: Tope de anchos guardados: entre ellos hay títulos, que no se repiten.
_MAX_TEXT_WIDTHS = 4000


class PaintedFrame(ctk.CTkFrame):
    """El marco y con qué se dibuja en él. Quien herede dibuja en ``_paint()``.

    Se dibuja cuando Tk ya le ha dado su tamaño, y otra vez si cambian el tamaño, el
    tema, la escala o el color de fondo. Si cambia otra cosa, hay que llamar a ``_repaint()``.
    """

    def __init__(self, parent, **kwargs):
        #: Tamaño en píxeles con el que se ha dibujado; None mientras no se haya hecho.
        self.__painted_size: Optional[Tuple[int, int]] = None
        #: Tk no guarda las imágenes de un lienzo: sin esto se quedarían en blanco.
        self.__images: List[tkinter.PhotoImage] = []
        super().__init__(parent, **kwargs)

    def _paint(self, width: int, height: int) -> None:
        """Dibuja el contenido, que está vacío.

        :param width: Ancho y alto del marco, en píxeles.
        """
        raise NotImplementedError

    def _repaint(self) -> None:
        """Vuelve a dibujar el contenido, si ya se había dibujado."""
        if self.__painted_size is None or not self._canvas.winfo_exists():
            return
        self._canvas.delete(_TAG)
        self.__images.clear()
        self._paint(*self.__painted_size)

    def destroy(self) -> None:
        """Destruye el marco y suelta sus imágenes en el hilo de Tk, que es donde hay que hacerlo."""
        self.__painted_size = None
        super().destroy()
        self.__images.clear()

    # ------------------------------------------------------------------
    # Cuándo se dibuja
    # ------------------------------------------------------------------
    def _draw(self, no_color_updates=False):
        super()._draw(no_color_updates)
        # Los avisos de CustomTkinter llegan también mientras se construye la clase base.
        if getattr(self, "_PaintedFrame__painted_size", None) is not None:
            self._repaint()

    def _update_dimensions_event(self, event):
        size = (event.width, event.height)
        is_new = size != self.__painted_size
        # Sin tamaño apuntado, el _draw() que hace la clase base al cambiar el suyo no dibuja dos veces.
        self.__painted_size = None
        super()._update_dimensions_event(event)
        self.__painted_size = size
        if is_new:
            self._repaint()

    # ------------------------------------------------------------------
    # Medidas
    # ------------------------------------------------------------------
    def _px(self, logical: float) -> int:
        """:return: Una medida a escala 1, en píxeles, redondeada como lo hace Tk con las de un widget."""
        return math.floor(logical * self._get_widget_scaling() + 0.5)

    def _font_of(self, font: ctk.CTkFont) -> tuple:
        """:return: Una fuente de ``Theme`` a la escala de la pantalla."""
        return self._apply_font_scaling(font)

    def _line_height(self, font: tuple) -> int:
        """:return: Alto de un renglón, en píxeles."""
        if font not in _LINE_HEIGHTS:
            _LINE_HEIGHTS[font] = int(self.tk.call("font", "metrics", font, "-linespace"))
        return _LINE_HEIGHTS[font]

    def _text_width(self, font: tuple, text: str) -> int:
        """:return: Ancho de un texto de un renglón, en píxeles."""
        key = (font, text)
        if key not in _TEXT_WIDTHS:
            if len(_TEXT_WIDTHS) >= _MAX_TEXT_WIDTHS:
                _TEXT_WIDTHS.clear()
            _TEXT_WIDTHS[key] = int(self.tk.call("font", "measure", font, "-displayof", self._w, text))
        return _TEXT_WIDTHS[key]

    # ------------------------------------------------------------------
    # Con qué se dibuja
    # ------------------------------------------------------------------
    def _tone(self, color: ColorToken) -> str:
        """:return: El color de un par para el tema en uso."""
        return self._apply_appearance_mode(color)

    def _draw_text(self, x: int, y: int, text: str, font: tuple, color: ColorToken, anchor: str = "nw",
                   wrap: int = 0, justify: str = "left") -> int:
        """Escribe un texto.

        :param wrap: Ancho al que se parte en renglones; 0 para no partirlo.
        :return: Su identificador en el lienzo.
        """
        return self._canvas.create_text(x, y, text=text, font=font, fill=self._tone(color), anchor=anchor,
                                        width=wrap, justify=justify, tags=_TAG)

    def _draw_image(self, x: int, y: int, image: ctk.CTkImage, anchor: str = "nw") -> int:
        """Pinta una imagen a la escala y en el tema en uso.

        :return: Su identificador en el lienzo.
        """
        photo = image.create_scaled_photo_image(self._get_widget_scaling(), self._get_appearance_mode())
        self.__images.append(photo)
        return self._canvas.create_image(x, y, image=photo, anchor=anchor, tags=_TAG)

    def _draw_box(self, x: int, y: int, width: float, height: float, radius: float, fill: ColorToken,
                  border: int = 0, border_color: Optional[ColorToken] = None) -> None:
        """Un rectángulo de esquinas redondeadas, como el de un ``CTkFrame`` o un ``CTkButton``.

        :param width: Ancho y alto, en píxeles. Se redondean a pares hacia abajo, como hace CustomTkinter.
        :param radius: Radio, en píxeles.
        :param border: Grosor del borde, por dentro.
        """
        width, height, radius, inner_radius = self.__shape(width, height, radius, border)
        if border:
            self.__rounded(x, y, x + width, y + height, radius, self._tone(border_color))
        self.__rounded(x + border, y + border, x + width - border, y + height - border, inner_radius, self._tone(fill))

    def _draw_bar(self, x: int, y: int, width: float, height: float, radius: float, value: float,
                  track: ColorToken, fill: ColorToken, border: int = 0) -> None:
        """Una barra de progreso, como la de un ``CTkProgressBar``.

        :param value: Fracción llena, de 0 a 1.
        :param border: Margen transparente entre el borde de la pieza y la pista.
        """
        width, height, _, radius = self.__shape(width, height, radius, border)
        self.__rounded(x + border, y + border, x + width - border, y + height - border, radius, self._tone(track))
        span = (width - 2 * border - 2 * radius) * value
        left, right = x + border + radius, x + border + radius + span
        top, bottom, color = y + border, y + height - border, self._tone(fill)
        if radius > 0:
            centers = [(left, top + radius), (right, top + radius)]
            if round(radius) * 2 < height - 2 * border:
                centers += [(right, bottom - radius), (left, bottom - radius)]
            for center in centers:
                self.__circle(*center, radius, color)
        self.__rectangle(left, top, right, bottom, color)
        if radius * 2 < height - 2 * border:
            # CustomTkinter la dibuja así, corrida un radio.
            self.__rectangle(left + radius, top + radius, right + radius, bottom - radius, color)

    def _draw_switch(self, x: int, y: int, width: float, height: float, radius: float, border: int, is_on: bool,
                     track: ColorToken, fill: ColorToken, knob: ColorToken) -> None:
        """Un interruptor, como el de un ``CTkSwitch`` de botón redondo.

        :param border: Margen transparente entre el botón y la pista.
        """
        self._draw_bar(x, y, width, height, radius, 1 if is_on else 0, track, fill, border)
        width, height, radius, _ = self.__shape(width, height, radius, border)
        self.__circle(x + (width - radius if is_on else radius), y + radius, radius, self._tone(knob))

    # ------------------------------------------------------------------
    # Las piezas de CustomTkinter
    # ------------------------------------------------------------------
    @staticmethod
    def __shape(width: float, height: float, radius: float, border: int) -> Tuple[int, int, int, int]:
        """:return: Ancho, alto, radio y radio interior, ajustados como lo hace su motor de dibujo."""
        width, height = math.floor(width / 2) * 2, math.floor(height / 2) * 2
        radius = round(min(radius, width / 2, height / 2))
        return width, height, radius, max(0, radius - border)

    def __rounded(self, left: int, top: int, right: int, bottom: int, radius: int, color: str) -> None:
        width, height = right - left, bottom - top
        if radius > 0:
            self.__circle(left + radius, top + radius, radius, color)
            if width > 2 * radius:
                self.__circle(right - radius, top + radius, radius, color)
            if width > 2 * radius and height > 2 * radius:
                self.__circle(right - radius, bottom - radius, radius, color)
            if height > 2 * radius:
                self.__circle(left + radius, bottom - radius, radius, color)
        self.__rectangle(left + radius, top, right - radius, bottom, color)
        if 2 * radius < height:
            self.__rectangle(left, top + radius, right, bottom - radius, color)

    def __rectangle(self, left: float, top: float, right: float, bottom: float, color: str) -> None:
        self._canvas.create_rectangle(left, top, right, bottom, width=0, fill=color, tags=_TAG)

    def __circle(self, x: float, y: float, radius: int, color: str) -> None:
        """Un círculo suave: dos letras de su fuente, una de ellas girada."""
        if DrawEngine.preferred_drawing_method != "font_shapes":
            # Windows no ha podido cargar la fuente, y CustomTkinter tampoco la usa.
            self._canvas.create_oval(x - radius, y - radius, x + radius - 1, y + radius - 1, width=0, fill=color, tags=_TAG)
            return
        letter = self._canvas._get_char_from_radius(radius)
        for angle in (0, 180):
            self._canvas.create_text(x, y, text=letter, anchor="center", fill=color, angle=angle,
                                     font=(_SHAPES_FONT, -radius * 2), tags=_TAG)

    def _draw_rectangle(self, x: int, y: int, width: int, height: int, fill: ColorToken) -> None:
        """Un rectángulo de esquinas rectas, sin redondear sus medidas."""
        self.__rectangle(x, y, x + width, y + height, self._tone(fill))

    def _text_size(self, font: tuple, text: str, wrap: int) -> Tuple[int, int]:
        """:return: Ancho y alto, en píxeles, de un texto partido en renglones de ``wrap`` como mucho."""
        lines = text.split("\n")
        width = max(self._text_width(font, line) for line in lines)
        if width <= wrap:
            return width, len(lines) * self._line_height(font)
        # Lo que no cabe lo parte Tk, y solo él sabe por dónde.
        item = self._canvas.create_text(0, 0, text=text, font=font, anchor="nw", width=wrap)
        left, top, right, bottom = self._canvas.bbox(item)
        self._canvas.delete(item)
        # El recuadro lleva alrededor el sitio del cursor de escritura, igual por los dos lados.
        return right + left, bottom + top

    # ------------------------------------------------------------------
    # Tamaño
    # ------------------------------------------------------------------
    def _set_pixel_size(self, width: int, height: int) -> None:
        """Pide un tamaño en píxeles, para quien mide lo que dibuja. Si es el que ya pedía, no hace nada."""
        scaling = self._get_widget_scaling()
        if (width / scaling, height / scaling) != (self._desired_width, self._desired_height):
            self.configure(width=width / scaling, height=height / scaling)

    def _drawn_size(self, pixels: int, logical: float) -> float:
        """:return: Lo que mide el dibujo de un widget que ocupa unos píxeles habiendo pedido una medida a escala 1.

        CustomTkinter no lo ajusta a los píxeles que le ha dado Tk si a escala 1 se redondean a lo mismo.
        """
        scaling = self._get_widget_scaling()
        return logical * scaling if round(pixels / scaling) == round(logical) else pixels
