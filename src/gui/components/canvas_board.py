__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "canvas_board.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Un tablero de tarjetas dibujado en un solo lienzo.

Con widgets, una docena de tarjetas son cientos de ventanas de Tk. Aquí se dibujan
todas en una, y lo que se pulsa se decide por coordenadas. Quien herede dibuja en
``_paint()`` y apunta en ``_targets`` lo que se puede pulsar.

Un lienzo a secas no se escala ni cambia de tema: por eso va dentro de un ``CTkFrame``,
que avisa de las dos cosas, y se dibuja en píxeles de pantalla.
"""

import tkinter

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from gui.theme import ColorToken, Theme

#: Supermuestreo de las esquinas redondeadas.
_SUPERSAMPLE = 4


@dataclass
class Target:
    """Una zona pulsable del lienzo, en píxeles."""

    box: Tuple[int, int, int, int]
    action: Callable[[], None]
    #: Imagen que se enseña debajo al pasar el ratón, si la zona se resalta.
    highlight: Optional[int] = None


class CanvasBoard(ctk.CTkFrame):
    """El lienzo, su escala y su tema, y qué hay bajo el puntero."""

    #: Espera antes de redibujar tras un cambio de ancho: arrastrar el borde de la ventana manda decenas.
    RELAYOUT_DELAY_MS: int = 60

    def __init__(self, parent, **kwargs):
        """Crea el lienzo vacío. Quien hereda llama a ``_start()`` cuando tiene lo que hay que dibujar."""
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)
        #: Tk no guarda las imágenes de un lienzo: sin esto se quedarían en blanco.
        self.__images: List[ImageTk.PhotoImage] = []
        #: Rectángulos de lo que se está dibujando: casi todas las tarjetas usan los mismos.
        self.__panels: Dict[tuple, ImageTk.PhotoImage] = {}
        #: Lo que se puede pulsar. Lo último añadido queda por encima.
        self._targets: List[Target] = []
        self.__hovered: Optional[Target] = None
        self.__relayout_job: Optional[str] = None
        self.__drawn_width = 0

        self._board = tkinter.Canvas(self, highlightthickness=0, borderwidth=0, width=1, height=1)
        self._board.grid(row=0, column=0, sticky="ew")
        self.grid_columnconfigure(0, weight=1)
        self._board.bind("<Configure>", self.__on_configure)
        self._board.bind("<Motion>", lambda event: self.__hover(self.__target_at(event.x, event.y)))
        self._board.bind("<Leave>", lambda _event: self.__hover(None))
        self._board.bind("<Button-1>", self.__on_click)

    def _start(self, width: int) -> None:
        """Dibuja por primera vez.

        :param width: Ancho disponible, a escala 1, para no dibujar dos veces al nacer.
        """
        self.__draw(self._px(width))

    def _paint(self, width: int) -> int:
        """Dibuja todo en el lienzo, que está vacío.

        :param width: Ancho, en píxeles.
        :return: Alto que ocupa, en píxeles.
        """
        raise NotImplementedError

    def destroy(self) -> None:
        """Destruye el lienzo y suelta sus imágenes en el hilo de Tk, que es donde hay que hacerlo."""
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
            self.__relayout_job = None
        self.__images.clear()
        self.__panels.clear()
        self._targets.clear()
        super().destroy()

    # ------------------------------------------------------------------
    # Escala, tema y ancho
    # ------------------------------------------------------------------
    def _px(self, logical: float) -> int:
        """:return: Una medida a escala 1, en píxeles de pantalla."""
        return round(logical * self._get_widget_scaling())

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self._redraw()

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self._redraw()

    def _redraw(self) -> None:
        """Vuelve a dibujarlo todo, si ya se había dibujado."""
        # Los avisos de CustomTkinter pueden llegar mientras se construye la clase base.
        if getattr(self, "_board", None) is not None and self.__drawn_width:
            self.__draw(self._board.winfo_width() if self._board.winfo_width() > 1 else self.__drawn_width)

    def __on_configure(self, event) -> None:
        if abs(event.width - self.__drawn_width) <= 1:
            return
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
        self.__relayout_job = self.after(self.RELAYOUT_DELAY_MS, self.__relayout)

    def __relayout(self) -> None:
        self.__relayout_job = None
        if self.winfo_exists() and abs(self._board.winfo_width() - self.__drawn_width) > 1:
            self.__draw(self._board.winfo_width())

    def __draw(self, width: int) -> None:
        self.__drawn_width = width
        self.__hovered = None
        self._board.delete("all")
        self.__images.clear()
        self.__panels.clear()
        self._targets.clear()
        self._board.configure(bg=self._tone(Theme.BG), cursor="")
        self._board.configure(height=self._paint(width))

    # ------------------------------------------------------------------
    # Con qué se dibuja
    # ------------------------------------------------------------------
    @property
    def _theme_index(self) -> int:
        """:return: 0 con el tema claro y 1 con el oscuro."""
        return 1 if self._get_appearance_mode() == "dark" else 0

    def _tone(self, token: ColorToken) -> str:
        """:return: El color de un par para el tema en uso."""
        return self._apply_appearance_mode(token)

    def _text_font(self, role: tuple) -> tuple:
        """:return: Una fuente de Theme a la escala de la pantalla."""
        return Theme.font(*role).create_scaled_tuple(self._get_widget_scaling())

    def _keep(self, image: Image.Image) -> ImageTk.PhotoImage:
        """:return: La imagen lista para el lienzo, guardada mientras dure lo dibujado."""
        photo = ImageTk.PhotoImage(image, master=self._board)
        self.__images.append(photo)
        return photo

    def _panel(self, width: int, height: int, radius: int, fill: ColorToken, border: Optional[ColorToken] = None) -> ImageTk.PhotoImage:
        """Un rectángulo de esquinas redondeadas y suaves, que un lienzo de Tk no sabe hacer.

        :param width: Ancho y alto, en píxeles.
        :param radius: Radio a escala 1.
        :param border: Color del borde de 1 px, o None para no ponerlo.
        """
        key = (width, height, radius, fill, border)
        if key not in self.__panels:
            self.__panels[key] = self._keep(self.__draw_panel(width, height, self._px(radius), fill, border))
        return self.__panels[key]

    def __draw_panel(self, width: int, height: int, radius: int, fill: ColorToken, border: Optional[ColorToken]) -> Image.Image:
        """Dibuja en pequeño solo las esquinas y estira lo que hay entre ellas: supermuestrear una tarjeta entera cuesta 25 ms."""
        corner = radius + 2
        small = (min(width, 2 * corner + 1), min(height, 2 * corner + 1))
        big = (small[0] * _SUPERSAMPLE, small[1] * _SUPERSAMPLE)
        image = Image.new("RGBA", big, (0, 0, 0, 0))
        ImageDraw.Draw(image).rounded_rectangle(
            (0, 0, big[0] - 1, big[1] - 1), radius=radius * _SUPERSAMPLE, fill=self._tone(fill),
            outline=self._tone(border) if border is not None else None,
            width=self._px(1) * _SUPERSAMPLE if border is not None else 0)
        image = image.resize(small, Image.LANCZOS)
        if width > small[0]:
            wide = Image.new("RGBA", (width, small[1]))
            wide.paste(image.crop((corner, 0, corner + 1, small[1])).resize((width, small[1])), (0, 0))
            wide.paste(image.crop((0, 0, corner, small[1])), (0, 0))
            wide.paste(image.crop((small[0] - corner, 0, small[0], small[1])), (width - corner, 0))
            image = wide
        if height > small[1]:
            tall = Image.new("RGBA", (width, height))
            tall.paste(image.crop((0, corner, width, corner + 1)).resize((width, height)), (0, 0))
            tall.paste(image.crop((0, 0, width, corner)), (0, 0))
            tall.paste(image.crop((0, small[1] - corner, width, small[1])), (0, height - corner))
            image = tall
        return image

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __target_at(self, x: int, y: int) -> Optional[Target]:
        return next((target for target in reversed(self._targets)
                     if target.box[0] <= x < target.box[2] and target.box[1] <= y < target.box[3]), None)

    def __hover(self, target: Optional[Target]) -> None:
        """Pone la mano y resalta lo que hay bajo el puntero, y apaga lo anterior."""
        if target is self.__hovered:
            return
        if self.__hovered is not None and self.__hovered.highlight is not None:
            self._board.itemconfigure(self.__hovered.highlight, state="hidden")
        self.__hovered = target
        if target is not None and target.highlight is not None:
            self._board.itemconfigure(target.highlight, state="normal")
        self._board.configure(cursor="hand2" if target is not None else "")

    def refresh_hover(self) -> None:
        """Pone el resalte donde esté el puntero ahora. Hay que llamarla al volver a enseñarlo: Tk no avisa de que se escondió."""
        x, y = self.winfo_pointerxy()
        self.__hover(self.__target_at(x - self._board.winfo_rootx(), y - self._board.winfo_rooty())
                     if self.winfo_containing(x, y) is self._board else None)

    def __on_click(self, event) -> None:
        target = self.__target_at(event.x, event.y)
        if target is not None:
            target.action()
