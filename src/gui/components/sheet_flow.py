__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sheet_flow.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Reparte la información de una ficha alrededor de su carátula, como el texto de una revista alrededor de una foto.

Lo que cabe va a su derecha y, desde donde la carátula acaba, lo demás ocupa todo el ancho. Si a su
lado sobra sitio, queda en medio: lo de arriba empieza con ella y lo de abajo acaba con ella.
"""

import tkinter

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

import customtkinter as ctk

#: Aire entre el pie de la carátula y lo primero que va debajo, a escala 1.
_FOOT_GAP = 14
#: Píxeles que se perdonan al decidir si algo cabe: los altos se redondean por separado.
_SLACK = 3


@dataclass(frozen=True)
class _Shape:
    """Lo que se sabe de una pieza cuyo alto depende de su ancho. Las medidas, en píxeles."""

    height: Callable[[int], int]
    fit: Callable[[int], None]
    split: Optional[Callable[[int, int, int], int]]
    rest: Optional[ctk.CTkBaseClass]


class SheetFlow:
    """Coloca las piezas de una columna que ocupa también el sitio de la carátula.

    No es un widget. Cada pieza se pone en su fila con ``grid()``, como siempre; esto solo le
    da la sangría que la saca de debajo de la carátula, o se la quita. Vale para las que se
    esconden y vuelven: solo cuentan las que se ven.
    """

    def __init__(self, column: ctk.CTkFrame, art_size: Tuple[int, int], gap: int):
        """
        :param column: Marco con las piezas, que empieza donde la carátula.
        :param art_size: Tamaño de la carátula con lo que sobresalga de ella, a escala 1.
        :param gap: Separación entre ella y lo que va a su lado.
        """
        self.__column = column
        self.__art_size = art_size
        self.__gap = gap
        self.__shapes: Dict[tkinter.Misc, _Shape] = {}
        #: La pieza que baja, con las que la siguen, si sobra sitio.
        self.__sinking: Optional[tkinter.Misc] = None
        #: Separación con la que cada pieza se colocó, para devolvérsela cuando deja de ser la primera de debajo.
        self.__pads: Dict[tkinter.Misc, Tuple[int, int]] = {}
        #: Con qué se repartió la última vez: el ancho, la escala y qué piezas se veían.
        self.__laid_out: Optional[tuple] = None
        column.bind("<Configure>", lambda event: self.layout(event.width), add="+")

    def shape(self, widget: ctk.CTkBaseClass, height: Callable[[int], int], fit: Callable[[int], None],
              split: Optional[Callable[[int, int, int], int]] = None, rest: Optional[ctk.CTkBaseClass] = None) -> None:
        """Declara una pieza cuyo alto depende del ancho que se le dé. Las demás se miden solas.

        :param height: Alto que tendría con un ancho.
        :param fit: La adapta a un ancho.
        :param split: Parte la pieza en dos. Recibe el alto que queda junto a la carátula, el ancho
            que hay allí y el ancho entero; devuelve el alto que ocupa la primera parte, o 0 si no merece la pena.
        :param rest: Dónde va la segunda parte, ya colocada en la fila siguiente. Solo se ve si se parte.
        """
        self.__shapes[widget] = _Shape(height, fit, split, rest)
        if rest is not None:
            self.__pad_of(rest)
            rest.grid_remove()

    def sink(self, widget: ctk.CTkBaseClass) -> None:
        """Declara desde qué pieza se baja hasta el pie de la carátula cuando a su lado sobra sitio."""
        self.__sinking = widget

    def layout(self, width: Optional[int] = None, measure: bool = False) -> None:
        """Reparte las piezas. No hace nada si ni el ancho ni lo que se ve han cambiado.

        :param width: Ancho de la columna en píxeles; por defecto, el que tenga.
        :param measure: Si hay piezas recién creadas que Tk aún no ha medido.
        """
        asked_width, laid_out = width, self.__laid_out
        width = asked_width or self.__column.winfo_width()
        scale = ctk.ScalingTracker.get_widget_scaling(self.__column)
        rests = {shape.rest for shape in self.__shapes.values() if shape.rest is not None}
        pieces = sorted((widget for widget in self.__column.grid_slaves() if widget not in rests),
                        key=lambda widget: int(widget.grid_info()["row"]))
        names = tuple(map(str, pieces))
        if width <= 1 or (width, scale, names) == laid_out:
            return
        if measure:
            self.__column.update_idletasks()
            # Al medir, Tk también coloca: una columna recién creada pasa ahí de su ancho provisional
            # al suyo, y se reparte sola. Seguir con el de antes desharía ese reparto.
            width = asked_width or self.__column.winfo_width()
            if (width, scale, names) == laid_out:
                return
        self.__laid_out = width, scale, names
        art_height, indent = round(self.__art_size[1] * scale), round((self.__art_size[0] + self.__gap) * scale)
        foot_gap, beside = round(_FOOT_GAP * scale), max(1, width - indent)

        used, is_below = 0, False
        #: Con qué separación se ha puesto junto a la carátula la pieza que baja.
        sinking_pad: Optional[Tuple[int, int]] = None

        def _sink() -> int:
            """:return: Lo que han bajado las piezas de abajo, ya puestas todas las que caben al lado."""
            spare = art_height - used
            if sinking_pad is None or spare <= 0:
                return 0
            tkinter.Grid.grid_configure(self.__sinking, pady=(sinking_pad[0] + spare, sinking_pad[1]))
            return spare

        for piece in pieces:
            shape, (above, under) = self.__shapes.get(piece), self.__pad_of(piece)
            if shape is not None and shape.rest is not None:
                shape.rest.grid_remove()
            if is_below:
                self.__place(piece, shape, width, 0, above, under)
                continue
            height, room = shape.height(beside) if shape is not None else piece.winfo_reqheight(), art_height - used - above
            if height <= room + _SLACK:
                self.__place(piece, shape, beside, indent, above, under)
                used += above + height + under
                if piece is self.__sinking:
                    sinking_pad = above, under
                continue
            is_below = True
            used += _sink()
            first_part = shape.split(room, beside, width) if shape is not None and shape.split is not None else 0
            if first_part:
                self.__place(piece, None, beside, indent, above, 0)
                self.__place(shape.rest, None, width, 0, art_height - used - above - first_part + foot_gap, under)
            else:
                self.__place(piece, shape, width, 0, max(above, art_height - used + foot_gap), under)
        if not is_below:
            _sink()

    def __pad_of(self, piece: ctk.CTkBaseClass) -> Tuple[int, int]:
        """:return: La separación por arriba y por abajo con la que se colocó una pieza, en píxeles."""
        if piece not in self.__pads:
            pad = piece.grid_info()["pady"]
            self.__pads[piece] = pad if isinstance(pad, tuple) else (pad, pad)
        return self.__pads[piece]

    @staticmethod
    def __place(piece: ctk.CTkBaseClass, shape: Optional[_Shape], width: int, indent: int, above: int, under: int) -> None:
        if shape is not None:
            shape.fit(width)
        # El de Tk y no el de CustomTkinter, que escalaría unas medidas que ya van en píxeles.
        tkinter.Grid.grid_configure(piece, padx=(indent, 0), pady=(above, under))
