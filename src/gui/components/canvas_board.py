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

from gui.animation import HOVER_MS, ZOOM_MS, animator
from gui.components.adult_sign import cover_sign, sign_place
from gui.components.cover_motion import zoomed
from gui.theme import ColorToken, Theme

#: Supermuestreo de las esquinas redondeadas.
_SUPERSAMPLE = 4
#: En cuántos pasos se enciende el resalte de una tarjeta. Cada uno es una imagen, que se dibuja una vez.
_HOVER_LEVELS = 8


@dataclass
class Target:
    """Una zona pulsable del lienzo, en píxeles."""

    box: Tuple[int, int, int, int]
    action: Callable[[], None]
    #: Imagen que se enseña debajo al pasar el ratón, si la zona se resalta.
    highlight: Optional[int] = None
    #: Se llama al entrar el ratón en la zona, con True, y al salir, con False.
    on_hover: Callable[[bool], None] = lambda is_inside: None
    #: Cuánto se ve ese resalte, de 0 a 1.
    lit: float = 0.0
    #: Nombre de la imagen del resalte encendido del todo. Lo apunta el lienzo la primera vez.
    panel: str = ""


@dataclass
class _Zoom:
    """Una carátula del lienzo que se está viendo ampliada."""

    art: Image.Image
    #: Lo que se enseña en su lugar, y el nombre de la imagen que hay que devolverle.
    frame: ImageTk.PhotoImage
    still: str
    #: Cuánto está ampliada, de 0 a 1.
    amount: float = 0.0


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
        #: Los mismos sin pasar a Tk, por el nombre de su imagen, y sus pasos intermedios al encenderse.
        self.__panel_drawings: Dict[str, Image.Image] = {}
        self.__faded_panels: Dict[Tuple[str, int], ImageTk.PhotoImage] = {}
        #: Las carátulas ampliadas, por su elemento del lienzo.
        self.__zooms: Dict[int, _Zoom] = {}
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
        self.__clear()
        super().destroy()

    def __clear(self) -> None:
        self.__images.clear()
        self.__panels.clear()
        self.__panel_drawings.clear()
        self.__faded_panels.clear()
        self.__zooms.clear()
        self._targets.clear()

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
        self.__clear()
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
            drawing = self.__draw_panel(width, height, self._px(radius), fill, border)
            self.__panels[key] = self._keep(drawing)
            self.__panel_drawings[str(self.__panels[key])] = drawing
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

    def _draw_adult_sign(self, x: int, y: int, cover_width: int, on_right: bool = False) -> None:
        """Dibuja la señal «+18» en una esquina de arriba de una carátula. Hay que llamarla después de dibujarla.

        :param x: Esquina de arriba a la izquierda de la carátula, en píxeles, y ``cover_width``, su ancho a escala 1.
        :param on_right: Si va a la derecha, porque a la izquierda ya hay un sello.
        """
        side, inset = sign_place(cover_width)
        left = self._px(cover_width) - self._px(side) - self._px(inset) if on_right else self._px(inset)
        self._board.create_image(x + left, y + self._px(inset), anchor="nw", image=self._keep(
            cover_sign(side, self._get_widget_scaling()).cget("light_image")))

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
        previous, self.__hovered = self.__hovered, target
        for changed, is_inside in ((previous, False), (target, True)):
            if changed is not None:
                self.__light(changed, 1.0 if is_inside else 0.0)
                changed.on_hover(is_inside)
        self._board.configure(cursor="hand2" if target is not None else "")

    def __light(self, target: Target, end: float) -> None:
        """Enciende o apaga poco a poco el resalte de una zona."""
        if target.highlight is None:
            return
        target.panel = target.panel or self._board.itemcget(target.highlight, "image")
        start = target.lit

        def _step(t: float) -> None:
            if target not in self._targets:
                # Se ha dibujado todo otra vez mientras se encendía.
                return
            target.lit = start + (end - start) * t
            self._board.itemconfigure(target.highlight, image=self.__faded(target.panel, target.lit),
                                      state="normal" if target.lit else "hidden")

        animator.run(self, f"highlight{target.highlight}", HOVER_MS, _step)

    def __faded(self, panel: str, level: float) -> ImageTk.PhotoImage | str:
        """:return: Un rectángulo encendido hasta un punto, de 0 a 1."""
        step = round(level * _HOVER_LEVELS)
        if step == _HOVER_LEVELS or panel not in self.__panel_drawings:
            return panel
        if (panel, step) not in self.__faded_panels:
            faded = self.__panel_drawings[panel].copy()
            faded.putalpha(faded.getchannel("A").point(lambda alpha: alpha * step // _HOVER_LEVELS))
            self.__faded_panels[(panel, step)] = ImageTk.PhotoImage(faded, master=self._board)
        return self.__faded_panels[(panel, step)]

    def _zoom(self, cover: int, is_inside: bool, size: Tuple[int, int], radius: int, background: ColorToken,
              load_art: Callable[[], Optional[Image.Image]]) -> None:
        """Amplía una carátula del lienzo sin que crezca su marco, o la devuelve a su tamaño.

        :param cover: Su elemento del lienzo.
        :param size: Su tamaño, a escala 1, y ``radius``, el de sus esquinas.
        :param background: Color que tiene detrás.
        :param load_art: Da la carátula sin reducir, o None si no la hay: una de relleno no se mueve.
        """
        zoom, pixels, corner = self.__zooms.get(cover), (self._px(size[0]), self._px(size[1])), self._px(radius)
        if zoom is None:
            art = load_art() if is_inside else None
            if art is None:
                return
            frame = ImageTk.PhotoImage("RGB", pixels, master=self._board)
            zoom = self.__zooms[cover] = _Zoom(art.convert("RGB"), frame, self._board.itemcget(cover, "image"))
        start, end = zoom.amount, 1.0 if is_inside else 0.0

        def _step(t: float) -> None:
            if self.__zooms.get(cover) is not zoom:
                # Se ha dibujado todo otra vez, o ha llegado otra carátula.
                return
            zoom.amount = start + (end - start) * t
            if zoom.amount:
                zoom.frame.paste(zoomed(zoom.art, pixels, corner, zoom.amount, self._tone(background)))
                self._board.itemconfigure(cover, image=zoom.frame)
            else:
                self._board.itemconfigure(cover, image=zoom.still)
                del self.__zooms[cover]

        animator.run(self, f"zoom{cover}", ZOOM_MS, _step)

    def _forget_zoom(self, cover: int) -> None:
        """Deja de ampliar una carátula, porque se le va a poner otra."""
        self.__zooms.pop(cover, None)

    def refresh_hover(self) -> None:
        """Pone el resalte donde esté el puntero ahora. Hay que llamarla al volver a enseñarlo: Tk no avisa de que se escondió."""
        x, y = self.winfo_pointerxy()
        self.__hover(self.__target_at(x - self._board.winfo_rootx(), y - self._board.winfo_rooty())
                     if self.winfo_containing(x, y) is self._board else None)

    def __on_click(self, event) -> None:
        target = self.__target_at(event.x, event.y)
        if target is not None:
            target.action()
