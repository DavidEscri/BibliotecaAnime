__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sheet_text.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Título, sinopsis y géneros de una ficha, que se reparten el ancho que haya en cada momento.

La del manga lleva además, entre el título y la sinopsis, otro título y una línea con sus datos.
Dónde va cada uno, junto a la carátula o debajo, lo decide ``SheetFlow``.
"""

import re
from typing import List, Optional, Sequence, Tuple

import customtkinter as ctk

from gui.components.painted_frame import PaintedFrame
from gui.components.sheet_flow import SheetFlow
from gui.components.text_line import TextLine, TextPart
from gui.theme import Metrics, Theme

#: Separación por encima del título, la sinopsis y los géneros.
TITLE_GAP = 12
SYNOPSIS_GAP = 14
GENRES_GAP = 16
#: Separación por encima del otro título y de la línea de datos, y filas que ocupan los textos con ellos.
SUBTITLE_GAP = 4
DETAILS_ROWS = 2
#: Filas que ocupa, sin los datos. Una es para la sinopsis que no quepa junto a la carátula.
TEXT_ROWS = 4
#: Líneas mínimas para partir la sinopsis: por menos, queda mejor entera debajo.
SPLIT_MIN_LINES = 2
#: Lo que mide como poco una etiqueta de CustomTkinter, a escala 1.
_LABEL_MIN_H = 28
#: Fichas de género.
GENRE_CHIP_H = 26
GENRE_CHIP_GAP = 7
GENRE_CHIP_PAD_X = 11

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


class _GenreTags(PaintedFrame):
    """Los géneros como fichas, una detrás de otra y en las filas que hagan falta."""

    def __init__(self, parent, genres: Sequence[str]):
        """
        :param genres: Nombres ya legibles.
        """
        self.__genres = list(genres)
        #: Ancho, a escala 1, en el que se reparten.
        self.__available: int = 0
        # height=1: sin él pediría los 200 px por defecto, y sin géneros se quedaría con ellos.
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)

    def __places(self, available: int) -> List[Tuple[int, int, int]]:
        """:return: Dónde empieza cada ficha, por la izquierda y por arriba, y cuánto mide; todo a escala 1."""
        font, places = Theme.font(*Theme.T_META), []
        row, used = 0, 0
        for text in self.__genres:
            width = font.measure(text) + 2 * GENRE_CHIP_PAD_X
            if used and used + width > available:
                row, used = row + 1, 0
            places.append((used, row * (GENRE_CHIP_H + GENRE_CHIP_GAP), width))
            used += width + GENRE_CHIP_GAP
        return places

    def __height(self, available: int) -> int:
        """:return: Lo que miden las filas con un ancho, los dos a escala 1."""
        return self.__places(available)[-1][1] + GENRE_CHIP_H if self.__genres else 1

    def height_at(self, width: int) -> int:
        """:return: Alto con un ancho, los dos en píxeles."""
        return round(self.__height(Metrics.to_logical(self, width)) * self._get_widget_scaling())

    def fit(self, width: int) -> None:
        """Reparte las fichas en un ancho en píxeles."""
        available = Metrics.to_logical(self, width)
        if available != self.__available:
            is_moved = self.__places(available) != self.__places(self.__available)
            self.__available = available
            self.configure(width=available, height=self.__height(available))
            if is_moved:
                self._repaint()

    def _paint(self, width: int, height: int) -> None:
        font, scaling = self._font_of(Theme.font(*Theme.T_META)), self._get_widget_scaling()
        line_height, border = self._line_height(font), round(scaling)
        chip_height, radius = self._px(GENRE_CHIP_H), Metrics.pill_radius(GENRE_CHIP_H) * scaling
        # El texto se centra en un hueco más bajo que la ficha y algo más ancho que él.
        text_height = max(self._px(GENRE_CHIP_H - 8), line_height)
        for text, (left, top, logical_width) in zip(self.__genres, self.__places(self.__available)):
            x, y, chip_width = self._px(left), self._px(top), self._px(logical_width)
            self._draw_box(x, y, self._drawn_size(chip_width, logical_width), chip_height, radius, Theme.BG, border, Theme.LINE)
            text_width = self._text_width(font, text)
            room = max(self._px(Theme.font(*Theme.T_META).measure(text) + 2), text_width)
            self._draw_text(x + (chip_width + 1) // 2 - room // 2 + (room - text_width) // 2,
                            y + (chip_height + 1) // 2 - text_height // 2 + (text_height - line_height) // 2, text, font, Theme.TXT_2)


class SheetText:
    """Los textos de la columna de información, en filas seguidas de su rejilla: ``TEXT_ROWS``, y ``DETAILS_ROWS`` más con los datos.

    No es un widget: los coloca directamente en la columna, porque un marco más
    se paga cada vez que se abre una ficha. Se vuelven a envolver solos cuando la
    columna cambia de ancho, p. ej. al plegar la barra lateral.
    """

    def __init__(self, flow: SheetFlow, column: ctk.CTkFrame, row: int, title: str, synopsis: Optional[str], no_synopsis: str,
                 genres: Sequence[str], subtitle: str = "", details: Optional[Details] = None):
        """
        :param flow: Quien reparte la columna.
        :param column: Columna de información de la ficha.
        :param row: Fila del título; las demás van en las siguientes.
        :param synopsis: Sinopsis tal como la da el proveedor.
        :param no_synopsis: Lo que se dice si no la hay.
        :param genres: Nombres de los géneros, ya legibles.
        :param subtitle: Otros títulos de la obra; vacío para no ponerlos. Solo con ``details``.
        :param details: Datos de la obra en una línea, o None si la ficha no los lleva.
        """
        self.__column = column
        #: Ancho, a escala 1, de la línea de datos.
        self.__details_width: int = 0

        self.__title_label = ctk.CTkLabel(
            column,
            text=title,
            font=Theme.font(*Theme.T_SHEET),
            text_color=Theme.TXT,
            justify="left",
            anchor="w"
        )
        self.__title_label.grid(row=row, column=0, sticky="w", pady=(TITLE_GAP, 0))
        flow.shape(self.__title_label, lambda width: self.__text_height(title, Theme.T_SHEET, width),
                   lambda width: self.__title_label.configure(wraplength=self.__logical(width)))

        self.__details: Details = details or ("", "", "")
        self.__details_line: Optional[TextLine] = None
        self.__subtitle, self.__subtitle_label = subtitle, None
        if details is not None:
            if subtitle:
                self.__subtitle_label = ctk.CTkLabel(column, text="", font=Theme.font(14), text_color=Theme.TXT_2,
                                                     anchor="w", height=20)
                self.__subtitle_label.grid(row=row + 1, column=0, sticky="w", pady=(SUBTITLE_GAP, 0))
                flow.shape(self.__subtitle_label, lambda _width: self.__subtitle_label.winfo_reqheight(), self.__fit_subtitle)
            font = Theme.font(*Theme.T_SUB)
            self.__details_line = TextLine(column, [TextPart("", font, Theme.TXT_3),
                                                    TextPart("", Theme.font(Theme.T_SUB[0], True), Theme.TXT),
                                                    TextPart("", font, Theme.TXT_3)], height=20)
            self.__details_line.grid(row=row + 2, column=0, sticky="w", pady=(SUBTITLE_GAP, 0))
            flow.shape(self.__details_line, lambda _width: self.__details_line.winfo_reqheight(), self.__fit_details)
            row += DETAILS_ROWS

        self.__synopsis = wrap_synopsis(synopsis) or no_synopsis
        self.__synopsis_label, self.__synopsis_rest = (
            ctk.CTkLabel(column, text="", font=Theme.font(*Theme.T_BODY), text_color=Theme.TXT_2, justify="left", anchor="w")
            for _ in range(2))
        self.__synopsis_label.grid(row=row + 1, column=0, sticky="ew", pady=(SYNOPSIS_GAP, 0))
        self.__synopsis_rest.grid(row=row + 2, column=0, sticky="ew")
        flow.shape(self.__synopsis_label, lambda width: self.__text_height(self.__synopsis, Theme.T_BODY, width), self.__fit_synopsis,
                   self.__split_synopsis, self.__synopsis_rest)

        self.__tags = _GenreTags(column, genres)
        self.__tags.grid(row=row + 3, column=0, sticky="ew", pady=(GENRES_GAP, 0))
        flow.shape(self.__tags, self.__tags.height_at, self.__tags.fit)
        flow.sink(self.__tags)

    def __logical(self, width: int) -> int:
        """:return: Un ancho en píxeles, a escala 1."""
        return Metrics.to_logical(self.__column, width)

    def __text_height(self, text: str, role: Tuple[int, bool, bool], width: int) -> int:
        """:return: Alto en píxeles de una etiqueta con ese texto y ese ancho, sin pintarla."""
        font = Theme.font(*role)
        height = len(Theme.wrap_lines(text, font, width)) * Theme.painted_font(font).metrics("linespace")
        # Una etiqueta de una sola línea no baja de su alto por defecto.
        return max(height, round(_LABEL_MIN_H * ctk.ScalingTracker.get_widget_scaling(self.__column)))

    def __fit_subtitle(self, width: int) -> None:
        self.__subtitle_label.configure(text=Theme.ellipsize(self.__subtitle, self.__subtitle_label.cget("font"), self.__logical(width), 1))

    def __fit_details(self, width: int) -> None:
        self.__details_width = self.__logical(width)
        self.__show_details(self.__details_width)

    def __fit_synopsis(self, width: int) -> None:
        """La sinopsis entera, envuelta a un ancho.

        Envolver es cosa de wraplength, y para que sirva de algo el texto no puede traer
        saltos propios: de eso se encarga wrap_synopsis().
        """
        self.__synopsis_label.configure(text=self.__synopsis, wraplength=self.__logical(width))

    def __split_synopsis(self, room: int, beside: int, width: int) -> int:
        """Deja junto a la carátula las líneas que quepan y pasa las demás debajo, a todo el ancho.

        :return: Alto en píxeles de las primeras, o 0 si son tan pocas que es mejor no partirla.
        """
        font = Theme.font(*Theme.T_BODY)
        line_height = Theme.painted_font(font).metrics("linespace")
        lines = Theme.wrap_lines(self.__synopsis, font, beside)
        fitting = min(len(lines) - 1, room // line_height)
        if fitting < SPLIT_MIN_LINES:
            return 0
        first = "\n".join(lines[:fitting]).rstrip("\n")
        # El resto sale del texto original: así se vuelve a envolver, y conserva sus párrafos.
        taken = len(first.split())
        rest = self.__synopsis
        for _ in range(taken):
            rest = rest.lstrip().split(None, 1)
            rest = rest[1] if len(rest) > 1 else ""
        self.__synopsis_label.configure(text=first, wraplength=0)
        self.__synopsis_rest.configure(text=rest.lstrip("\n"), wraplength=self.__logical(width))
        return (first.count("\n") + 1) * line_height

    def set_details(self, details: Details) -> None:
        """Cambia la línea de datos: el estado y los capítulos se saben mejor cuando contestan más sitios."""
        if details != self.__details and self.__details_line is not None and self.__details_line.winfo_exists():
            self.__details = details
            if self.__details_width:
                self.__show_details(self.__details_width)

    def __show_details(self, available: int) -> None:
        """Escribe los datos. Si no caben, se recorta lo de antes, que son los autores."""
        before, strong, after = self.__details
        taken = Theme.font(Theme.T_SUB[0], True).measure(strong) + Theme.font(*Theme.T_SUB).measure(after)
        before = Theme.ellipsize(before.rstrip(), Theme.font(*Theme.T_SUB), max(60, available - taken - 12), 1)
        self.__details_line.set_texts(f"{before} " if before else "", strong, after)
