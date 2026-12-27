__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "window_cover.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Una foto de la ventana puesta encima de ella, que después se desvanece.

Tapa un cambio que toca a todos los widgets a la vez y no se puede animar pieza a pieza,
como el de tema. Va en una ventana aparte porque Tk solo sabe dar transparencia a una entera.
"""

import tkinter

from typing import Optional

from PIL import Image, ImageTk

from gui.animation import THEME_MS, animator
from gui.components.blurred_popup import photograph


class WindowCover(tkinter.Toplevel):
    """La foto. Se crea con ``over()`` y se destruye sola al acabar de desvanecerse."""

    @classmethod
    def over(cls, window: tkinter.Misc) -> Optional["WindowCover"]:
        """Tapa una ventana con lo que enseña ahora mismo.

        :return: La tapa, o None si no se ve o no se ha podido retratar: el cambio se hará sin fundido.
        """
        if not window.winfo_viewable():
            return None
        try:
            photo = photograph(window)
            return cls(window, photo) if photo is not None else None
        except Exception as exc:
            print(f"No se pudo tapar la ventana para el fundido: {exc}")
            return None

    def __init__(self, window: tkinter.Misc, photo: Image.Image):
        super().__init__(window, bd=0, highlightthickness=0)
        self.withdraw()
        self.overrideredirect(True)
        self.transient(window)
        self.__photo = ImageTk.PhotoImage(photo, master=self)
        tkinter.Label(self, image=self.__photo, bd=0, highlightthickness=0).pack()
        # Con el «+» delante también vale una posición negativa, la de un monitor a la izquierda.
        self.geometry(f"{photo.width}x{photo.height}+{window.winfo_rootx()}+{window.winfo_rooty()}")
        self.deiconify()
        self.update_idletasks()

    def fade_out(self) -> None:
        """Se desvanece y se destruye. Vuelve en el acto."""
        def _step(t: float) -> None:
            if t < 1:
                self.attributes("-alpha", 1 - t)
            else:
                self.destroy()

        animator.run(self, "fade", THEME_MS, _step)
