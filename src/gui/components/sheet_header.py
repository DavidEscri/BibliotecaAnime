__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sheet_header.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Reparto de la cabecera de una ficha: carátula, columna de información y panel del otro medio.

Solo pone los huecos, los mismos en el anime y en el manga; lo que va dentro es de
cada ficha.
"""

from typing import Callable, Optional, Sequence

import customtkinter as ctk

from gui.components.sheet_flow import SheetFlow
from gui.sheet_history import BackLink, SheetVisit
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme

#: Separación entre la carátula, la columna de información y el panel de la derecha.
SHEET_GAP = 30
#: Aire por encima de la ficha.
SHEET_PAD_TOP = 26
#: «← Volver a …» encima de la ficha y su separación con ella.
BACK_PAD_TOP = 16
BACK_GAP = 10


class SheetHeader:
    """La cabecera de una ficha, en la primera fila del contenido.

    No es un widget: coloca los marcos justos, porque cada uno se paga al abrir la ficha.

    :ivar frame: Donde va la carátula, en la celda 0, 0 y con ``sticky="nw"``.
    :ivar info: Columna de información. Sus filas las reparte la ficha, y ocupa también el sitio de
        la carátula: ``flow`` decide qué va a su lado y qué debajo.
    :ivar flow: Hay que llamar a ``finish()`` con todo puesto, y a ``flow.layout()`` si algo se esconde o aparece.
    :ivar side: Panel de la derecha, o None si no se ha pedido. Su contenido va de la fila 1 en
        adelante y no puede ser más ancho que ``Metrics.SHEET_SIDE_W``: la fila 0 es la que le da el ancho.
    :ivar is_side_below: Si no cabe al lado y está debajo, a lo ancho de la ficha. Cambia con el
        tamaño de la ventana: ``on_side_moved`` avisa a quien lo haya llenado.
    """

    def __init__(self, content: ctk.CTkFrame, spacer_row: int, history: Sequence[SheetVisit] = (), with_side: bool = False,
                 accent: Accent = ANIME_ACCENT):
        """
        :param content: ``main_window.content_frame``, ya vacío.
        :param spacer_row: Fila vacía de ``info`` que lleva lo de detrás al pie de la carátula, si cabe todo a su lado.
        :param history: Fichas de las que se viene, para «← Volver a …».
        :param with_side: Si la ficha lleva el panel del otro medio.
        :param accent: Acento del medio de la ficha.
        """
        content.grid_columnconfigure(0, weight=1)
        # content_frame lo comparten todas las vistas y su configuración de rejilla
        # sobrevive a clear_frame(): una columna o fila con peso y sin widgets
        # también recibe el espacio sobrante, así que hay que devolverlas a cero.
        for column in range(1, 4):
            content.grid_columnconfigure(column, weight=0)
        for row in range(1, 6):
            content.grid_rowconfigure(row, weight=0)

        if history:
            # Un marco más solo cuando hace falta: cada widget cuenta al abrir la ficha.
            head = ctk.CTkFrame(content, height=1, fg_color=Theme.TRANSPARENT)
            head.grid(row=0, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X)
            head.grid_columnconfigure(0, weight=1)
            BackLink(head, history, accent).grid(row=0, column=0, sticky="w", pady=(BACK_PAD_TOP, 0))
            self.frame = ctk.CTkFrame(head, fg_color=Theme.TRANSPARENT)
            self.frame.grid(row=1, column=0, sticky="ew", pady=(BACK_GAP, 0))
        else:
            self.frame = ctk.CTkFrame(content, fg_color=Theme.TRANSPARENT)
            self.frame.grid(row=0, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(SHEET_PAD_TOP, 0))
        self.frame.grid_columnconfigure(1, weight=1)
        # La carátula fija el alto del bloque, para que los botones de estado queden
        # alineados con su borde inferior.
        self.frame.grid_rowconfigure(0, minsize=Metrics.SHEET_POSTER[1])

        self.info = ctk.CTkFrame(self.frame, fg_color=Theme.TRANSPARENT)
        # Debajo de la carátula, que se crea después y queda por encima.
        self.info.grid(row=0, column=0, columnspan=2, sticky="nsew")
        self.info.grid_columnconfigure(0, weight=1)
        self.flow = SheetFlow(self.info, Metrics.SHEET_POSTER, SHEET_GAP, spacer_row)

        self.__content = content
        self.side: Optional[ctk.CTkFrame] = None
        self.is_side_below: bool = False
        self.on_side_moved: Callable[[], None] = lambda: None
        if with_side:
            self.side = ctk.CTkFrame(self.frame, height=1, fg_color=Theme.TRANSPARENT)
            # Un marco vacío le da el ancho: así el panel puede crecer a lo alto con lo
            # que lleve, y el escalado de Windows lo resuelve CustomTkinter.
            ctk.CTkFrame(self.side, width=Metrics.SHEET_SIDE_W, height=1,
                         fg_color=Theme.TRANSPARENT).grid(row=0, column=0)
            self.is_side_below = self.__is_narrow(self.__available_width())
            self.__place_side()
            self.frame.bind("<Configure>", self.__on_configure, add="+")

    def __available_width(self) -> int:
        """:return: Ancho de la ficha a escala 1, que se sabe antes de colocarla. Con la ventana recién abierta, el de partida."""
        width = self.__content.winfo_width()
        logical = Metrics.to_logical(self.__content, width) if width > 1 else Metrics.WINDOW_W - Metrics.SIDEBAR_W
        return logical - 2 * Metrics.CONTENT_PAD_X

    def finish(self) -> None:
        """Reparte la información alrededor de la carátula, ya con todo puesto y antes de que se vea."""
        width = self.__available_width()
        if self.side is not None and not self.is_side_below:
            width -= Metrics.SHEET_SIDE_W + SHEET_GAP
        # Fuera de la ventana mientras Tk mide las piezas: si no, se verían colocarse.
        self.frame.grid_remove()
        self.flow.layout(round(width * ctk.ScalingTracker.get_widget_scaling(self.info)), measure=True)
        self.frame.grid()

    @staticmethod
    def __is_narrow(width: int) -> bool:
        return width < Metrics.SHEET_SIDE_MIN_W

    def __place_side(self) -> None:
        if self.is_side_below:
            self.side.grid(row=1, column=0, columnspan=3, sticky="ew", padx=0, pady=(SHEET_GAP, 0))
        else:
            self.side.grid(row=0, column=2, columnspan=1, sticky="nsew", padx=(SHEET_GAP, 0), pady=0)

    def __on_configure(self, event) -> None:
        """Lleva el panel debajo cuando la ventana se estrecha, y al lado cuando vuelve a caber."""
        is_below = self.__is_narrow(Metrics.to_logical(self.frame, event.width))
        if is_below is not self.is_side_below:
            self.is_side_below = is_below
            self.__place_side()
            self.on_side_moved()
