__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "status_buttons.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Los cuatro botones de estado de una ficha: se encienden y se apagan, sin cambiar de texto.

Solo pintan y avisan. Qué pasa al pulsar uno, y cuáles se apagan entre sí, lo
decide la ficha, que es quien sabe con qué fila de la biblioteca trabaja.
"""

from typing import AbstractSet, Callable, Dict, Optional, Tuple

import customtkinter as ctk

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from gui.components.status_pill import StatusPill
from gui.theme import Metrics, Theme

#: Orden de los botones, de izquierda a derecha.
STATUS_ORDER: Tuple[LibraryStatus, ...] = (
    LibraryStatus.FAVOURITE,
    LibraryStatus.WATCHING,
    LibraryStatus.PENDING,
    LibraryStatus.FINISHED,
)
#: Lado del glifo.
STATUS_ICON_SIZE = 14


class StatusButtons(ctk.CTkFrame):
    """Los cuatro botones en una fila, a partes iguales. La ficha la coloca con ``sticky="ew"``."""

    def __init__(self, parent, on_toggle: Callable[[LibraryStatus], None],
                 active: AbstractSet[LibraryStatus] = frozenset(),
                 texts: Optional[Dict[LibraryStatus, str]] = None, media: MediaType = MediaType.ANIME):
        """
        :param on_toggle: Recibe el estado del botón pulsado, esté encendido o apagado.
        :param active: Estados encendidos al abrir la ficha.
        :param texts: Nombre de cada estado; por defecto, los del anime.
        :param media: Medio de la obra, del que depende el glifo.
        """
        super().__init__(parent, height=1, fg_color=Theme.TRANSPARENT)
        self.__media = media
        self.__buttons: Dict[LibraryStatus, ctk.CTkButton] = {}
        self.grid_columnconfigure(tuple(range(len(STATUS_ORDER))), weight=1, uniform="status")

        for column, status in enumerate(STATUS_ORDER):
            # width=1 y sticky="ew": sin decirle un ancho, un CTkButton se queda
            # con los 140 px de la librería y los cuatro dejan de repartirse la
            # fila a partes iguales.
            button = ctk.CTkButton(
                self,
                text=texts[status] if texts is not None else StatusPill.text(status),
                font=Theme.font(*Theme.T_UI),
                width=1,
                height=Metrics.STATUS_BUTTON_H,
                corner_radius=Metrics.STATUS_BUTTON_RADIUS,
                compound="left",
                command=lambda chosen=status: on_toggle(chosen)
            )
            padx = (0 if column == 0 else Metrics.STATUS_BUTTON_GAP, 0)
            button.grid(row=0, column=column, sticky="ew", padx=padx)
            self.__buttons[status] = button

        self.show(active)

    def show(self, active: AbstractSet[LibraryStatus]) -> None:
        """Enciende los estados dados y apaga los demás.

        Encendido: fondo pastel del estado y texto de su color, sin borde.
        Apagado: fondo de tarjeta, borde y texto secundario.
        """
        if not self.winfo_exists():
            return
        for status, button in self.__buttons.items():
            is_on = status in active
            text_color, background = StatusPill.colors(status)
            ink = text_color if is_on else Theme.TXT_2
            button.configure(
                font=Theme.font(Theme.T_UI[0], is_on),
                image=StatusPill.icon(status, STATUS_ICON_SIZE, color=ink, media=self.__media),
                fg_color=background if is_on else Theme.CARD,
                hover_color=background if is_on else Theme.CARD_HOVER,
                text_color=ink,
                border_width=0 if is_on else 1,
                border_color=Theme.LINE
            )
