__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sheet_text.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Título, sinopsis y géneros de una ficha, que se reparten el ancho que haya en cada momento.

La del manga lleva además, entre el título y la sinopsis, otro título y una línea con sus datos.
"""

import re
from typing import List, Optional, Sequence, Tuple

import customtkinter as ctk

from gui.theme import Metrics, Theme

#: Separación por encima del título, la sinopsis y los géneros.
TITLE_GAP = 12
SYNOPSIS_GAP = 14
GENRES_GAP = 16
#: Separación por encima del otro título y de la línea de datos, y filas que ocupan los textos con ellos.
SUBTITLE_GAP = 4
DETAILS_ROWS = 5
#: Fichas de género.
GENRE_CHIP_H = 26
GENRE_CHIP_GAP = 7
GENRE_CHIP_PAD_X = 11
#: Umbral por debajo del cual un `<Configure>` no obliga a recolocar. Sin él,
#: cada redimensionado de la ventana repintaría las fichas decenas de veces.
RELAYOUT_THRESHOLD = 8

#: Fin de línea al estilo Windows o Mac clásico, normalizado a ``\n`` antes que
#: nada: ninguno de los dos patrones de abajo lo reconocería.
_CARRIAGE_RETURN = re.compile(r"\r\n?")
#: Un salto de línea con espacios o tabuladores alrededor, sin otro salto pegado:
#: es un corte de renglón del sitio de origen, no una separación de párrafos.
_SOFT_BREAK = re.compile(r"(?<!\n)[ \t]*\n[ \t]*(?!\n)")
#: Dos o más saltos seguidos, con lo que haya entre medias: eso sí es un párrafo.
_PARAGRAPH_BREAK = re.compile(r"[ \t]*\n[ \t\n]*\n[ \t]*")


def wrap_synopsis(synopsis: Optional[str]) -> Optional[str]:
    """Normaliza los saltos de línea de la sinopsis para que envuelva bien al pintarla.

    ``wraplength`` no puede deshacer un ``\\n`` explícito, así que un salto
    suelto del proveedor se convierte en espacio y dos seguidos (un párrafo) se
    conservan. Se hace al pintar, no al raspar, para que también beneficie a las
    filas ya guardadas en BD sin migrar nada.

    :param synopsis: Sinopsis tal como la da el proveedor; admite None.
    :return: Sinopsis normalizada, o None si no había ninguna.
    """
    if not synopsis:
        return synopsis
    # Primero los párrafos, a un marcador que el texto no puede contener: si se
    # colapsaran antes los saltos sueltos, el patrón de párrafo no encontraría nada.
    marker = "\x00"
    text = _PARAGRAPH_BREAK.sub(marker, _CARRIAGE_RETURN.sub("\n", synopsis).strip())
    text = _SOFT_BREAK.sub(" ", text)
    return text.replace(marker, "\n\n")


#: La línea de datos: lo de antes, lo que va en negrita y lo de después.
Details = Tuple[str, str, str]


class SheetText:
    """Los textos de la columna de información, en filas seguidas de su rejilla: tres, o cinco con los datos.

    No es un widget: los coloca directamente en la columna, porque un marco más
    se paga cada vez que se abre una ficha. Se vuelven a envolver solos cuando la
    columna cambia de ancho, p. ej. al plegar la barra lateral.
    """

    def __init__(self, column: ctk.CTkFrame, row: int, title: str, synopsis: Optional[str], no_synopsis: str,
                 genres: Sequence[str], expected_width: int, subtitle: str = "", details: Optional[Details] = None):
        """
        :param column: Columna de información de la ficha. Tiene que estar estirada hasta su hueco.
        :param row: Fila del título; las demás van en las siguientes.
        :param synopsis: Sinopsis tal como la da el proveedor.
        :param no_synopsis: Lo que se dice si no la hay.
        :param genres: Nombres de los géneros, ya legibles.
        :param expected_width: Ancho de la columna a escala 1 mientras Tk no la haya colocado.
        :param subtitle: Otros títulos de la obra; vacío para no ponerlos. Solo con ``details``.
        :param details: Datos de la obra en una línea, o None si la ficha no los lleva.
        """
        self.__column = column
        self.__expected_width = expected_width
        self.__genres = list(genres)
        self.__tags: List[ctk.CTkFrame] = []
        #: Ancho con el que se midió todo por última vez. Sin él, cada
        #: `<Configure>` lo recolocaría otra vez.
        self.__laid_out_width: int = 0

        self.__title_label = ctk.CTkLabel(
            column,
            text=title,
            font=Theme.font(*Theme.T_SHEET),
            text_color=Theme.TXT,
            justify="left",
            anchor="w"
        )
        self.__title_label.grid(row=row, column=0, sticky="w", pady=(TITLE_GAP, 0))

        self.__details: Details = details or ("", "", "")
        self.__detail_labels: List[ctk.CTkLabel] = []
        self.__subtitle, self.__subtitle_label = subtitle, None
        if details is not None:
            if subtitle:
                self.__subtitle_label = ctk.CTkLabel(column, text="", font=Theme.font(14), text_color=Theme.TXT_2,
                                                     anchor="w", height=20)
                self.__subtitle_label.grid(row=row + 1, column=0, sticky="w", pady=(SUBTITLE_GAP, 0))
            line = ctk.CTkFrame(column, height=1, fg_color=Theme.TRANSPARENT)
            line.grid(row=row + 2, column=0, sticky="w", pady=(SUBTITLE_GAP, 0))
            for position in range(3):
                strong = position == 1
                label = ctk.CTkLabel(line, text="", font=Theme.font(Theme.T_SUB[0], strong), height=20, width=0,
                                     text_color=Theme.TXT if strong else Theme.TXT_3)
                label.grid(row=0, column=position)
                self.__detail_labels.append(label)
            row += DETAILS_ROWS - 3

        self.__synopsis_label = ctk.CTkLabel(
            column,
            text=wrap_synopsis(synopsis) or no_synopsis,
            font=Theme.font(*Theme.T_BODY),
            text_color=Theme.TXT_2,
            justify="left",
            anchor="w"
        )
        self.__synopsis_label.grid(row=row + 1, column=0, sticky="ew", pady=(SYNOPSIS_GAP, 0))

        # height=1 por lo de siempre: un CTkFrame sin hijos conserva sus 200 px
        # por defecto como tamaño pedido y estiraría la fila que lo contiene.
        self.__tags_frame = ctk.CTkFrame(column, height=1, fg_color=Theme.TRANSPARENT)
        self.__tags_frame.grid(row=row + 2, column=0, sticky="ew", pady=(GENRES_GAP, 0))

        self.__relayout(self.__available_width())
        column.bind("<Configure>", self.__on_column_configure, add="+")

    def __available_width(self) -> int:
        """Ancho útil de la columna, a escala 1.

        Mientras no está colocada ``winfo_width()`` devuelve 1, y vale el esperado:
        en cuanto llegue el primer `<Configure>` se recalcula con el real.
        """
        width = self.__column.winfo_width()
        return Metrics.to_logical(self.__column, width) if width > 1 else self.__expected_width

    def __on_column_configure(self, event) -> None:
        """Re-envuelve el texto cuando la columna cambia de ancho de verdad."""
        width = Metrics.to_logical(self.__column, event.width)
        if abs(width - self.__laid_out_width) <= RELAYOUT_THRESHOLD:
            return
        self.__relayout(width)

    def __relayout(self, available: int) -> None:
        """Reparte el ancho disponible entre título, sinopsis y fichas de género.

        Los tres usan todo el ancho de la columna. Envolver es cosa de
        wraplength, y para que sirva de algo el texto no puede traer saltos
        propios: de eso se encarga wrap_synopsis() al construir la etiqueta.
        """
        self.__laid_out_width = available
        self.__title_label.configure(wraplength=available)
        self.__synopsis_label.configure(wraplength=available)
        if self.__subtitle_label is not None:
            self.__subtitle_label.configure(text=Theme.ellipsize(self.__subtitle, self.__subtitle_label.cget("font"), available, 1))
        if self.__detail_labels:
            self.__show_details(available)
        self.__place_genre_tags(available)

    def set_details(self, details: Details) -> None:
        """Cambia la línea de datos: el estado y los capítulos se saben mejor cuando contestan más sitios."""
        if details != self.__details and self.__detail_labels and self.__detail_labels[0].winfo_exists():
            self.__details = details
            self.__show_details(self.__laid_out_width)

    def __show_details(self, available: int) -> None:
        """Escribe los datos. Si no caben, se recorta lo de antes, que son los autores."""
        before, strong, after = self.__details
        taken = Theme.font(Theme.T_SUB[0], True).measure(strong) + Theme.font(*Theme.T_SUB).measure(after)
        before = Theme.ellipsize(before.rstrip(), Theme.font(*Theme.T_SUB), max(60, available - taken - 12), 1)
        for label, text in zip(self.__detail_labels, (f"{before} " if before else "", strong, after)):
            label.configure(text=text)

    def __place_genre_tags(self, available: int) -> None:
        """Pinta los géneros como fichas, envolviendo por ancho.

        Con ``place()`` y no con ``grid()``: las columnas de una rejilla son
        comunes a todas las filas, así que la tercera ficha de cada fila acabaría
        compartiendo ancho —el de la más larga— y la fila se abriría en huecos.
        Es la misma razón por la que ``GenreChips`` lo hace así.
        """
        for tag in self.__tags:
            tag.destroy()
        self.__tags.clear()

        tag_font = Theme.font(*Theme.T_META)
        row, used = 0, 0
        for text in self.__genres:
            width = tag_font.measure(text) + 2 * GENRE_CHIP_PAD_X
            if used and used + width > available:
                row, used = row + 1, 0
            y = row * (GENRE_CHIP_H + GENRE_CHIP_GAP)
            # El borde lo pinta un CTkFrame y el texto va encima: CTkLabel no tiene
            # border_width. El relleno es BG y no transparent porque un CTkFrame
            # transparente no dibuja su rectángulo y se pierde también el borde.
            chip = ctk.CTkFrame(
                self.__tags_frame,
                width=width,
                height=GENRE_CHIP_H,
                corner_radius=Metrics.pill_radius(GENRE_CHIP_H),
                fg_color=Theme.BG,
                border_width=1,
                border_color=Theme.LINE
            )
            chip.place(x=used, y=y)
            # La etiqueta va DENTRO de la ficha, no al lado. Como hermana suya y
            # del mismo tamaño la tapaba entera —incluido el borde—, porque un
            # CTkLabel transparente sigue pintando su fondo encima.
            label = ctk.CTkLabel(
                chip,
                text=text,
                # Más baja que la ficha a propósito: un CTkLabel transparente pinta
                # el fondo del padre, y a su alto por defecto borraría los tramos
                # rectos del borde.
                width=tag_font.measure(text) + 2,
                height=GENRE_CHIP_H - 8,
                font=tag_font,
                fg_color=Theme.TRANSPARENT,
                text_color=Theme.TXT_2
            )
            # Con place() el hijo no arrastra el tamaño del marco, así que la
            # ficha conserva sus 26 px de alto sin tocar grid_propagate.
            label.place(relx=0.5, rely=0.5, anchor="center")
            self.__tags.append(chip)
            used += width + GENRE_CHIP_GAP

        # Con los hijos colocados por place() el marco no pide alto: hay que
        # dárselo o las fichas se solapan con lo que venga debajo.
        height = 0 if not self.__genres else (row + 1) * (GENRE_CHIP_H + GENRE_CHIP_GAP) - GENRE_CHIP_GAP
        self.__tags_frame.configure(width=available, height=max(1, height))
