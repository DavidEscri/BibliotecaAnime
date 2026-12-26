__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "rating_stars.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Calificación personal: cinco estrellas con medios puntos y su valor en cifra.

La escala que se guarda es un **entero de 0 a 10** —dos puntos por estrella—,
así que el medio punto se representa sin decimales y ni SQLite ni la
comparación del orden tienen que lidiar con flotantes.

Tres decisiones de construcción que conviene no deshacer:

- **Las estrellas se dibujan con PIL**, no con una fuente ni con iconos en disco.
  Una estrella es un polígono de diez vértices y el medio punto es un rectángulo
  de relleno recortado con la máscara de ese polígono: pintarlo es exacto a
  cualquier tamaño y no depende de que el sistema tenga un glifo concreto ni de
  añadir PNG al repositorio. Se dibuja a 8x y se reduce con LANCZOS.
- **El medio punto sale de dónde se pulsa**, no de un control aparte: mitad
  izquierda de una estrella = medio punto, mitad derecha = punto entero. Por eso
  cada estrella ocupa un hueco más ancho que su dibujo (``STAR_SLOT``): el aire
  entre estrellas también es zona pulsable, o las mitades quedarían en 7 px.
- **Todo se dibuja en un solo lienzo**, y la mitad sale de la posición del clic en
  píxeles de pantalla. La cifra y el aire de encima de las estrellas no se pulsan.
"""

import math
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw

from gui.components.painted_frame import PaintedFrame
from gui.theme import Theme

#: Dibujos ya hechos (claro, oscuro), indexados por (relleno, tamaño): con 5
#: estrellas por celda y 10 celdas por página, ahorra 50 dibujos por repintado.
#: Se cachea el dibujo y no el CTkImage, porque un CTkImage compartido retiene
#: a todo widget que lo haya usado aunque ya esté destruido.
_IMAGE_CACHE: Dict[Tuple[float, int], Tuple[Image.Image, Image.Image]] = {}

#: Factor de supermuestreo. La estrella se dibuja a 8x y se reduce con LANCZOS
#: porque un polígono a 14 px sin antialias sale con los picos dentados.
_SUPERSAMPLE = 8

#: Relación entre el radio interior y el exterior de la estrella. La estrella
#: "matemática" de cinco puntas usa 0.382 y sale muy afilada; los iconos de
#: interfaz rondan 0.48, que es lo que se lee bien a 14 px.
_INNER_RATIO = 0.48


def _star_points(size: int) -> List[Tuple[float, float]]:
    """Los diez vértices de una estrella de cinco puntas inscrita en ``size``."""
    center = size / 2
    outer = size / 2
    inner = outer * _INNER_RATIO
    points: List[Tuple[float, float]] = []
    for index in range(10):
        radius = outer if index % 2 == 0 else inner
        angle = math.radians(-90 + index * 36)
        points.append((center + radius * math.cos(angle), center + radius * math.sin(angle)))
    return points


def _star_layer(fill: float, size: int, on_color: str, off_color: str) -> Image.Image:
    """Una estrella rellena de ``on_color`` hasta la fracción ``fill``, y de ``off_color`` el resto."""
    big = size * _SUPERSAMPLE
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).polygon(_star_points(big), fill=255)

    layer = Image.new("RGBA", (big, big), off_color)
    if fill > 0:
        ImageDraw.Draw(layer).rectangle([0, 0, int(big * fill), big], fill=on_color)
    # La máscara del polígono se aplica como alfa: lo de fuera de la estrella
    # queda transparente y deja ver el fondo de la celda, sea cual sea.
    layer.putalpha(mask)
    return layer.resize((size, size), Image.LANCZOS)


def star_image(fill: float, size: int) -> ctk.CTkImage:
    """Estrella rellena a la fracción ``fill`` (0.0, 0.5 o 1.0), en un CTkImage nuevo.

    Lleva las dos variantes —clara y oscura— a partir de los tokens del tema,
    así que cambia de una a otra al cambiar la apariencia **sin que nadie tenga
    que reconfigurar el widget**. El dibujo sale de la caché.
    """
    key = (fill, size)
    layers = _IMAGE_CACHE.get(key)
    if layers is None:
        layers = (_star_layer(fill, size, Theme.ACCENT[0], Theme.LINE[0]),
                  _star_layer(fill, size, Theme.ACCENT[1], Theme.LINE[1]))
        _IMAGE_CACHE[key] = layers
    return ctk.CTkImage(light_image=layers[0], dark_image=layers[1], size=(size, size))


def format_rating(rating: Optional[int]) -> str:
    """Pasa la escala entera a lo que se lee: 9 → ``"4,5"``; ``None`` → ``"Sin calificar"``."""
    if rating is None:
        return "Sin calificar"
    return f"{rating / 2:.1f}".replace(".", ",")


class RatingStars(PaintedFrame):
    """Fila de cinco estrellas pulsables con la calificación en cifra al lado.

    ``on_change`` recibe la calificación nueva: un entero de 0 a 10, o ``None``
    si el usuario ha borrado la suya. Sin ``on_change`` la fila es solo de
    lectura y no responde al ratón.
    """

    #: Lado del dibujo de la estrella. El diseño pide 13 px (`.ic.xs`); se usa 14
    #: porque es par y el medio punto cae en un píxel exacto.
    STAR_PX: int = 14
    #: Ancho del hueco de cada estrella, dibujo incluido. Los 3 px de más son la
    #: separación del diseño, y son pulsables: si no, cada mitad mediría 7 px.
    STAR_SLOT: int = 17
    #: Cuántas estrellas, y cuántos puntos vale cada una.
    STARS: int = 5
    POINTS_PER_STAR: int = 2
    #: Alto de la fila y separación de la cifra.
    ROW_H: int = 28
    VALUE_GAP: int = 5

    def __init__(self, parent, value: Optional[int] = None,
                 on_change: Optional[Callable[[Optional[int]], None]] = None, **kwargs):
        """Construye la fila de estrellas.

        :param parent: Normalmente la celda de PosterGrid.
        :param value: Calificación actual, de 0 a 10, o None si no la hay.
        :param on_change: Se llama con la calificación nueva tras repintar; el
            widget no persiste nada por sí mismo.
        """
        self.__value = value
        self.__on_change = on_change
        #: Imágenes por relleno, compartidas por las cinco estrellas de esta fila y
        #: no entre filas: se destruyen con ella.
        self.__star_images: Dict[float, ctk.CTkImage] = {}
        super().__init__(parent, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
        self.__fit()
        if on_change is not None:
            self.bind("<Button-1>", self.__handle_click)
            self.bind("<Motion>", self.__handle_motion)

    def destroy(self) -> None:
        """Destruye la fila y suelta sus imágenes en el hilo de Tk."""
        super().destroy()
        self.__star_images.clear()

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    def value(self) -> Optional[int]:
        """Calificación actual, de 0 a 10, o ``None`` si no la hay."""
        return self.__value

    def set_value(self, value: Optional[int]) -> None:
        """Cambia la calificación mostrada. **No** llama a ``on_change``."""
        self.__value = value
        self.__fit()

    # ------------------------------------------------------------------
    # Pintado
    # ------------------------------------------------------------------
    def __fit(self) -> None:
        """Pide el sitio de las estrellas y su cifra, y las vuelve a dibujar si ya lo estaban."""
        font = self._font_of(Theme.font(*Theme.T_META))
        width = self.__value_x() + self._text_width(font, format_rating(self.__value))
        height = max(self._px(self.ROW_H), self._line_height(font))
        scaling = self._get_widget_scaling()
        self._set_dimensions(width / scaling, height / scaling)

    def __value_x(self) -> int:
        return self.STARS * self._px(self.STAR_SLOT) + self._px(self.VALUE_GAP)

    def _paint(self, width: int, height: int) -> None:
        points = self.__value or 0
        slot, (_, star_x, star_y) = self._px(self.STAR_SLOT), self.__star_box(height)
        for index in range(self.STARS):
            # Cuántos de los dos puntos de esta estrella están cubiertos.
            covered = min(max(points - index * self.POINTS_PER_STAR, 0), self.POINTS_PER_STAR)
            fill = covered / self.POINTS_PER_STAR
            if fill not in self.__star_images:
                self.__star_images[fill] = star_image(fill, self.STAR_PX)
            self._draw_image(index * slot + star_x, star_y, self.__star_images[fill])
        font = self._font_of(Theme.font(*Theme.T_META))
        self._draw_text(self.__value_x(), (height - self._line_height(font)) // 2, format_rating(self.__value),
                        font, Theme.TXT_3)

    def __star_box(self, height: int) -> Tuple[int, int, int]:
        """:return: Lado de una estrella y dónde cae: dentro de su hueco, y desde arriba de la fila."""
        side = round(self.STAR_PX * self._get_widget_scaling())
        return side, (self._px(self.STAR_SLOT) - side) // 2, (height - side) // 2

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __points_at(self, x: int, y: int) -> Optional[int]:
        """:return: La calificación que se pone al pulsar ahí: mitad izquierda, medio punto; None fuera de las estrellas."""
        slot, (side, star_x, star_y) = self._px(self.STAR_SLOT), self.__star_box(self.winfo_height())
        index = x // slot
        if not (0 <= index < self.STARS and star_y <= y < star_y + side):
            return None
        is_half = x - index * slot - star_x < side / 2
        return index * self.POINTS_PER_STAR + (1 if is_half else self.POINTS_PER_STAR)

    def __handle_motion(self, event) -> None:
        """Pone la mano sobre las estrellas; en el resto queda el cursor de lo que haya debajo."""
        self._canvas.configure(cursor="" if self.__points_at(event.x, event.y) is None else "hand2")

    def __handle_click(self, event) -> None:
        """Traduce el clic a una calificación y avisa a quien la persiste.

        Volver a pulsar la calificación que ya estaba la **borra**: es la única
        forma de dejar un anime sin calificar una vez calificado, y repetir el
        gesto es lo que uno prueba antes de buscar un botón de deshacer.
        """
        new_value = self.__points_at(event.x, event.y)
        if new_value is None:
            return
        if new_value == self.__value:
            new_value = None
        self.set_value(new_value)
        if self.__on_change is not None:
            self.__on_change(new_value)
