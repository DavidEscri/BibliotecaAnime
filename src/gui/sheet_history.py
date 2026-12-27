__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "sheet_history.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""De qué fichas se viene al abrir una desde otra, y el enlace para volver.

El historial es una lista que pasa de ficha en ficha, con la última al final:
cambiar de vista la olvida. Una visita sabe reabrirse sola, así que puede haber
fichas de los dos medios en la misma cadena.
"""

from dataclasses import dataclass
from typing import Callable, List, Sequence

import customtkinter as ctk

from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme

#: Ancho máximo del título en el enlace.
BACK_TITLE_W = 520
BACK_H = 26


@dataclass(frozen=True)
class SheetVisit:
    """Una ficha de la que se ha salido abriendo otra, para poder volver a ella sin red.

    :ivar title: Título de su obra.
    :ivar reopen: La pinta tal como estaba; recibe las visitas anteriores a ella. No puede
        guardar la ficha: sus widgets, ya destruidos, seguirían en memoria.
    """
    title: str
    reopen: Callable[[List["SheetVisit"]], None]
    #: Si es de una obra para adultos: al ocultarlas, no puede quedar ni el enlace.
    is_adult: bool = False


class BackLink(ctk.CTkButton):
    """«← Volver a <título>», que lleva a la última ficha del historial."""

    def __init__(self, parent, history: Sequence[SheetVisit], accent: Accent = ANIME_ACCENT):
        """
        :param history: Fichas de las que se viene; al menos una.
        :param accent: Acento del medio de la ficha en la que está el enlace.
        """
        font = Theme.font(Theme.T_UI[0], True)
        self.__visit, self.__previous = history[-1], list(history[:-1])
        super().__init__(
            parent,
            text=f"← Volver a {Theme.ellipsize(self.__visit.title, font, BACK_TITLE_W, 1)}",
            width=1,
            height=BACK_H,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=font,
            fg_color=Theme.TRANSPARENT,
            hover_color=accent.soft,
            text_color=accent.base,
            command=self.__go_back
        )

    @property
    def leads_to_adults(self) -> bool:
        """:return: True si alguna de las fichas a las que se puede volver es de una obra para adultos."""
        return any(visit.is_adult for visit in (*self.__previous, self.__visit))

    def __go_back(self) -> None:
        visit, previous = self.__visit, self.__previous
        # after() y no una llamada directa: la ficha nueva destruye el botón cuyo clic se está atendiendo.
        self.winfo_toplevel().after(0, lambda: visit.reopen(previous))
