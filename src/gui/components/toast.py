__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "toast.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Un aviso al pie de la ventana, que se va solo y puede ofrecer algo."""

import tkinter

from typing import Callable, Optional, Tuple

import customtkinter as ctk

from gui.theme import Theme

#: Lo que se queda, en milisegundos.
TOAST_MS = 6000


class Toast(ctk.CTkFrame):
    """El aviso. Se coloca solo; quien lo abre quita antes el que hubiera."""

    def __init__(self, window: tkinter.Misc, text: str, action: Optional[Tuple[str, Callable[[], None]]] = None):
        """
        :param action: Texto de su botón y lo que hace. Al pulsarlo se cierra.
        """
        super().__init__(window, width=1, height=1, corner_radius=8, fg_color=Theme.BADGE_BG, bg_color=Theme.BG, border_width=1,
                         border_color=Theme.TXT_3)
        ctk.CTkLabel(self, text=text, font=Theme.font(*Theme.T_UI), text_color=Theme.BADGE_INK
                     ).grid(row=0, column=0, padx=16, pady=8)
        if action is not None:
            ctk.CTkButton(self, text=action[0], command=lambda: self.__do(action[1]), width=1, height=28, corner_radius=6,
                          font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.BADGE_INK, hover_color=Theme.BADGE_INK,
                          text_color=Theme.BADGE_BG).grid(row=0, column=1, padx=(0, 8), pady=8)
        self.place(relx=0.5, rely=1.0, y=-22, anchor="s")
        self.lift()
        window.after(TOAST_MS, self.__leave)

    def __do(self, command: Callable[[], None]) -> None:
        # after() en la ventana: el aviso destruye el botón cuyo clic se está atendiendo.
        window = self.winfo_toplevel()
        window.after(0, self.__leave)
        window.after(0, command)

    def __leave(self) -> None:
        if self.winfo_exists():
            self.destroy()
