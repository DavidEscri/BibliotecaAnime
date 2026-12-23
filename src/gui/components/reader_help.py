__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "reader_help.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La ayuda de las teclas del lector de manga. Se construye al abrirla y se destruye al cerrarla."""

from typing import Callable

import customtkinter as ctk

from gui.components.media_icons import media_icon
from gui.theme import Metrics, Theme

#: Teclas y lo que hacen en tira, por páginas y en el reproductor de vídeo.
_KEYS = (
    (("→",), "Baja casi una pantalla", "Página siguiente", "Avanza 10 s"),
    (("←",), "Sube casi una pantalla", "Página anterior", "Retrocede 10 s"),
    (("↓", "↑"), "Desplaza un poco; mantenida, sin parar", "Desplaza, si la página no cabe", "No hace nada"),
    (("Inicio", "Fin"), "Principio y final del capítulo", "Primera y última página", "No hace nada"),
    (("N", "P"), "Capítulo siguiente y anterior", "Igual", "No hace nada"),
    (("+", "−", "0"), "Más ancha, más estrecha, como venía", "Ampliar, reducir, entera", "No hace nada"),
    (("F",), "Pantalla completa", "Igual", "No hace nada"),
    (("H",), "Esta ayuda", "Igual", "No hace nada"),
    (("Esc",), "Cierra la ayuda, sale de pantalla completa o vuelve a la ficha", "Igual", "Sale de pantalla completa"),
)
_MOUSE = (
    ("Rueda", "Desplaza; si la página cabe, la pasa"),
    ("Ctrl + rueda", "Más grande o más pequeña"),
    ("Clic en un lado", "Por páginas: derecha, siguiente; izquierda, anterior"),
    ("Clic en el centro", "Enseña u oculta los márgenes a pantalla completa"),
)
_PAD = 28
#: Ancho a partir del cual cabe también la columna del reproductor.
_WIDE = 900


class ReaderHelp(ctk.CTkFrame):
    """Tapa las páginas y sus controles con la tabla de teclas. La coloca quien la compone."""

    def __init__(self, parent, width: int, on_close: Callable[[], None]):
        """
        :param width: Ancho disponible, a escala 1.
        """
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.VIDEO_BG)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        card_w = min(Metrics.READER_HELP_W, width - 40)
        card = ctk.CTkFrame(self, width=card_w, height=1, corner_radius=14, fg_color=Theme.PANEL)
        card.grid(row=0, column=0)
        inner_w = card_w - 2 * _PAD
        card.grid_columnconfigure(0, weight=1)
        Metrics.strut(card, card_w).grid(row=3, column=0)

        head = ctk.CTkFrame(card, width=1, height=1, fg_color=Theme.TRANSPARENT)
        head.grid(row=0, column=0, sticky="ew", padx=_PAD, pady=(24, 10))
        head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(head, text="Teclas del lector", font=Theme.font(22, True), text_color=Theme.TXT, anchor="w"
                     ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(head, text="", image=media_icon("close", 18, Theme.TXT), width=38, height=38, corner_radius=8,
                      font=Theme.font(*Theme.T_UI), fg_color=Theme.TRANSPARENT, hover_color=Theme.CARD_HOVER, command=on_close
                      ).grid(row=0, column=1)

        columns = 4 if inner_w >= _WIDE else 3
        shares = (0.17, 0.35, 0.27, 0.21) if columns == 4 else (0.22, 0.43, 0.35)
        widths = [int(inner_w * share) for share in shares]
        table = ctk.CTkFrame(card, width=1, height=1, fg_color=Theme.TRANSPARENT)
        table.grid(row=1, column=0, sticky="ew", padx=_PAD)
        for column, column_w in enumerate(widths):
            Metrics.strut(table, column_w).grid(row=99, column=column)
        titles = ("Tecla", "En tira", "En página y doble", "En el reproductor de vídeo")
        for column in range(columns):
            self.__cell(table, titles[column], widths[column], Theme.font(12, True), Theme.TXT_3 if column == 3 else Theme.TXT
                        ).grid(row=0, column=column, sticky="w", padx=(12, 0), pady=(8, 10))
        for index, (keys, *texts) in enumerate(_KEYS):
            row = 2 * index + 1
            ctk.CTkFrame(table, height=2, corner_radius=0, fg_color=Theme.LINE_SOFT
                         ).grid(row=row, column=0, columnspan=columns, sticky="ew")
            box = ctk.CTkFrame(table, width=1, height=1, fg_color=Theme.TRANSPARENT)
            box.grid(row=row + 1, column=0, sticky="w", padx=(12, 0), pady=6)
            for position, key in enumerate(keys):
                # Etiqueta en un marco: un CTkLabel no sabe dibujar el borde de la tecla.
                cap = ctk.CTkFrame(box, width=1, height=1, corner_radius=6, border_width=1, border_color=Theme.LINE, fg_color=Theme.CARD)
                cap.grid(row=0, column=position, padx=(6 if position else 0, 0))
                ctk.CTkLabel(cap, text=key, font=Theme.font(12, True), text_color=Theme.TXT, width=14, height=20
                             ).grid(row=0, column=0, padx=9, pady=4)
            for column, text in enumerate(texts[:columns - 1], start=1):
                self.__cell(table, text, widths[column], Theme.font(*Theme.T_UI), Theme.TXT_3 if column == 3 else Theme.TXT
                            ).grid(row=row + 1, column=column, sticky="w", padx=(12, 0))

        mouse = ctk.CTkFrame(card, width=1, height=1, fg_color=Theme.TRANSPARENT)
        mouse.grid(row=2, column=0, sticky="ew", padx=_PAD, pady=(16, 26))
        box_w = (inner_w - 12 * (len(_MOUSE) - 1)) // len(_MOUSE)
        for column, (title, text) in enumerate(_MOUSE):
            mouse.grid_columnconfigure(column, weight=1, uniform="mouse")
            box = ctk.CTkFrame(mouse, width=box_w, height=1, corner_radius=10, border_width=1, border_color=Theme.LINE,
                               fg_color=Theme.TRANSPARENT)
            box.grid(row=0, column=column, sticky="nsew", padx=(12 if column else 0, 0))
            self.__cell(box, title, box_w, Theme.font(Theme.T_UI[0], True), Theme.TXT).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2))
            self.__cell(box, text, box_w - 14, Theme.font(12), Theme.TXT_2).grid(row=1, column=0, sticky="w", padx=14, pady=(0, 12))

    @staticmethod
    def __cell(parent, text: str, width: int, font, color) -> ctk.CTkLabel:
        return ctk.CTkLabel(parent, text=text, font=font, text_color=color, anchor="w", justify="left", height=18,
                            wraplength=max(60, width - 16))
