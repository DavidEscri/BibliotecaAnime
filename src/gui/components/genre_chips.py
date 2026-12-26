__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "genre_chips.py"
__version__ = "0.6"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Fichas de género: la fila de filtros con lo elegido siempre a la vista.

Tres reglas de comportamiento:

- las seleccionadas van delante, con ``ACCENT_SOFT`` y borde ``ACCENT``, y
  llevan una ✕ para quitarlas de un clic;
- de las no seleccionadas se ven las primeras (``VISIBLE_GENRES``) y las demás
  aparecen tras la ficha «Más géneros»;
- el ancho no se reparte en columnas fijas: las fichas se envuelven midiendo
  el texto, porque «Recuentos de la vida» y «Magia» no miden lo mismo.

Con ``can_combine`` la fila cambia de reglas: las fichas no se mueven de su sitio ni cambian de
ancho, siempre queda una encendida, y si el sitio no sabe buscar por dos géneros a la vez, pulsar
uno sustituye al otro. La ✕ y el + solo salen cuando pulsar de verdad quita o añade.

Los tres glifos —la ✕, el + y el chevrón— se dibujan con PIL en tiempo de ejecución,
como el resto de iconos propios de la interfaz.
"""

import math

from enum import Enum
from itertools import combinations
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw

from gui.theme import ANIME_ACCENT, Accent, ColorToken, Metrics, Theme
from utils.utils import refactor_genre_text

#: Factor de supermuestreo del dibujo de los glifos. Mismo motivo que en las
#: estrellas y en los sellos: un trazo diagonal de 9 px sin antialias sale
#: dentado.
_SUPERSAMPLE = 8

#: Hueco transparente que el dibujo reserva a su **izquierda**. Tk pega la imagen
#: al texto cuando una etiqueta o un botón llevan las dos cosas y ``CTkButton`` no
#: expone el padding interno, así que la separación tiene que venir dentro del
#: propio icono.
_ICON_GAP = 5

#: Lado del glifo de una ficha, en píxeles.
_ICON_SIZE = 9

#: Dibujos ya hechos (claro, oscuro), indexados por (clase, color): en esta fila
#: hay cuarenta fichas. Se cachea el dibujo y no el ``CTkImage``, porque un
#: ``CTkImage`` compartido retiene a todo widget que lo haya usado aunque ya esté destruido.
_ICON_CACHE: Dict[Tuple[str, ColorToken], Tuple[Image.Image, Image.Image]] = {}

#: ``borderwidth`` de la etiqueta del texto, a cada lado. La crea CustomTkinter
#: con ``padx=0, pady=0, borderwidth=1``.
_LABEL_BORDER = 1

#: ``borderwidth`` de la etiqueta del icono, a cada lado. Esa la crea sin
#: argumentos, así que se queda con el 2 por defecto de Tk. Su ``padx`` no
#: cuenta: Tk solo se lo suma al texto, y esta etiqueta no lleva.
_IMAGE_LABEL_BORDER = 2

#: ``CTkButton._image_label_spacing``: el hueco que la rejilla interna deja
#: entre el texto y la imagen cuando el botón lleva las dos cosas.
_IMAGE_LABEL_SPACING = 6


def _cross_glyph(draw: ImageDraw.ImageDraw, size: float, color: str, offset: float) -> None:
    """Una ✕: dos diagonales cruzadas."""
    width = max(1, int(size * 0.16))
    draw.line([(offset + size * 0.1, size * 0.1), (offset + size * 0.9, size * 0.9)],
              fill=color, width=width)
    draw.line([(offset + size * 0.9, size * 0.1), (offset + size * 0.1, size * 0.9)],
              fill=color, width=width)


def _chevron_glyph(draw: ImageDraw.ImageDraw, size: float, color: str, offset: float) -> None:
    """Un chevrón hacia abajo: dos trazos en «v», sin cerrar."""
    width = max(1, int(size * 0.16))
    draw.line([(offset + size * 0.1, size * 0.3), (offset + size * 0.5, size * 0.72),
               (offset + size * 0.9, size * 0.3)], fill=color, width=width, joint="curve")


def _plus_glyph(draw: ImageDraw.ImageDraw, size: float, color: str, offset: float) -> None:
    """Un +: dos trazos en cruz."""
    width = max(1, int(size * 0.14))
    draw.line([(offset + size * 0.5, size * 0.1), (offset + size * 0.5, size * 0.9)], fill=color, width=width)
    draw.line([(offset + size * 0.1, size * 0.5), (offset + size * 0.9, size * 0.5)], fill=color, width=width)


#: Cómo se dibuja cada glifo. La clave es la que se pasa a ``_glyph_image()``.
_GLYPHS: Dict[str, Callable[[ImageDraw.ImageDraw, float, str, float], None]] = {
    "cross": _cross_glyph,
    "chevron": _chevron_glyph,
    "plus": _plus_glyph,
}
#: Los que van delante del texto, con el hueco a su derecha.
_LEADING_GLYPHS = frozenset({"plus"})


def _glyph_image(name: str, color: ColorToken, size: int = _ICON_SIZE) -> ctk.CTkImage:
    """Devuelve el glifo pedido, teñido con un par de colores (claro, oscuro).

    A diferencia de los sellos, estos glifos van sobre el fondo de la aplicación
    y no sobre una carátula, así que **sí** cambian con el tema: el ``CTkImage``
    lleva las dos variantes y CustomTkinter elige.
    """
    key = (name, color)
    variants = _ICON_CACHE.get(key)
    if variants is None:
        draw_glyph = _GLYPHS[name]
        big = size * _SUPERSAMPLE
        gap = _ICON_GAP * _SUPERSAMPLE
        drawn: List[Image.Image] = []
        for variant_color in color:
            glyph = Image.new("RGBA", (big + gap, big), (0, 0, 0, 0))
            # El hueco va del lado del texto.
            draw_glyph(ImageDraw.Draw(glyph), big, variant_color, 0 if name in _LEADING_GLYPHS else gap)
            drawn.append(glyph.resize((size + _ICON_GAP, size), Image.LANCZOS))
        variants = (drawn[0], drawn[1])
        _ICON_CACHE[key] = variants

    return ctk.CTkImage(light_image=variants[0], dark_image=variants[1],
                        size=(size + _ICON_GAP, size))


class GenreChips(ctk.CTkFrame):
    """Fila de fichas de género seleccionables."""

    #: Alto de una ficha. El radio es la mitad (píldora = alto / 2).
    CHIP_H: int = 29
    #: Relleno horizontal dentro de la ficha, a cada lado.
    CHIP_PAD_X: int = 12
    #: Separación entre fichas, en los dos ejes.
    CHIP_GAP: int = 8
    #: Cuántas fichas de género se ven en total antes de «Más géneros». Las
    #: seleccionadas **cuentan**: el diseño enseña siete fichas, dos activas y
    #: cinco por elegir, no siete además de las activas.
    VISIBLE_GENRES: int = 7
    #: Ancho de reserva mientras el contenedor todavía no está mapeado y
    #: ``winfo_width()`` devuelve 1: la ventana entera menos la barra lateral
    #: desplegada y los márgenes del contenido.
    FALLBACK_WIDTH: int = Metrics.WINDOW_W - Metrics.SIDEBAR_W - 2 * Metrics.CONTENT_PAD_X

    def __init__(self, parent, genres: Sequence[Enum],
                 on_change: Optional[Callable[[List[Enum]], None]] = None,
                 max_width: Optional[int] = None,
                 accent: Accent = ANIME_ACCENT,
                 can_combine: Optional[Callable[[List[Enum]], bool]] = None,
                 visible: int = VISIBLE_GENRES, reserved_width: int = 0, **kwargs):
        """Construye la fila de fichas.

        :param parent: Normalmente main_window.content_frame.
        :param genres: Catálogo de géneros del medio, en el orden en que se ofrecen.
            De cada uno se lee su ``name``.
        :param on_change: Recibe la lista de géneros seleccionados cada vez que cambia.
        :param max_width: Ancho en el que envolver; si se omite, se mide el
            contenedor al pintar y se re-envuelve cuando cambie de tamaño.
        :param accent: Acento del medio al que pertenece.
        :param can_combine: Si se puede buscar por todos esos géneros a la vez. Con él, las fichas se
            quedan en su sitio y nunca se apagan todas.
        :param visible: Cuántas se ven antes de «Más géneros».
        :param reserved_width: Lo que se le deja libre al lado dentro del contenedor. Con él, la fila nace ya
            envuelta a su ancho, en vez de rehacerse entera cuando Tk se lo da.
        """
        # height=1 por lo de siempre: un CTkFrame sin hijos conserva su alto por
        # defecto (200) como tamaño pedido y estiraría la fila que lo contiene.
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        self.__genres: List[Enum] = list(genres)
        self.__accent = accent
        self.__on_change = on_change
        self.__max_width = max_width
        self.__reserved_width = reserved_width
        self.__can_combine = can_combine
        self.__visible_count = visible
        self.__selected: List[Enum] = []
        self.__expanded = False
        #: Con las fichas fijas, cada una con lo que enseña: si está encendida y su glifo.
        self.__fixed_chips: Dict[Enum, Tuple[ctk.CTkButton, bool, Optional[str]]] = {}
        #: Y dónde está, a escala 1.
        self.__places: Dict[Enum, Tuple[int, int]] = {}
        #: Las que se han encendido alguna vez: apagarlas no las esconde aunque estén detrás de «Más».
        self.__touched: Set[Enum] = set()
        #: Si alguna ficha llegará a llevar glifo, que obliga a guardarle el sitio en todas.
        self.__has_glyphs = can_combine is not None and any(can_combine(list(pair)) for pair in combinations(self.__genres, 2))
        self.__chips: List[ctk.CTkButton] = []
        #: Ancho con el que se hizo el último envuelto. Sirve para no repintar
        #: cuarenta fichas en cada `<Configure>`, que llegan a decenas por
        #: redimensionado.
        self.__laid_out_width = 0

        if max_width is None:
            self.bind("<Configure>", self.__on_configure)

        # Se pinta ya: una fila de fichas recién creada y vacía no es un estado
        # que le sirva a nadie, y la vista no tiene por qué acordarse de pedirlo.
        self.show()

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    def selected(self) -> List[Enum]:
        """Géneros seleccionados. Copia: modificarla no afecta.

        :return: En el orden del catálogo o, con las fichas fijas, en el que se han ido encendiendo.
        """
        return list(self.__selected)

    def set_selected(self, genres: Optional[List[Enum]]) -> None:
        """Fija la selección y repinta. **No** llama a ``on_change``.

        Lo usa la vista al volver a entrar en la pestaña para recuperar el filtro
        de la última búsqueda sin relanzarla.
        """
        if self.__can_combine is not None:
            self.__select_fixed(genres or [])
            return
        chosen = set(genres or [])
        self.__selected = [genre for genre in self.__genres if genre in chosen]
        self.show()

    def choose(self, genres: Sequence[Enum]) -> None:
        """Como set_selected(), pero avisando: es lo mismo que si lo hubiera pulsado el usuario."""
        self.set_selected(list(genres))
        self.__notify()

    # ------------------------------------------------------------------
    # Pintado
    # ------------------------------------------------------------------
    def show(self) -> None:
        """Repinta la fila entera: seleccionadas delante, el resto detrás."""
        for chip in self.__chips:
            chip.destroy()
        self.__chips.clear()

        available = self.__available_width()
        self.__laid_out_width = available
        if self.__can_combine is not None:
            self.__show_fixed(available)
            return

        hidden = self.__hidden_genres()
        row, used = 0, 0
        for genre in self.__visible_genres():
            is_selected = genre in self.__selected
            chip = self.__build_chip(
                text=refactor_genre_text(genre.name),
                selected=is_selected,
                icon=_glyph_image("cross", self.__accent.base) if is_selected else None,
                command=lambda chosen=genre: self.__toggle(chosen)
            )
            row, used = self.__place_chip(chip, row, used, available)

        if hidden or self.__expanded:
            chip = self.__build_chip(
                text="Menos géneros" if self.__expanded else f"Más géneros ({len(hidden)})",
                selected=False,
                icon=_glyph_image("chevron", Theme.TXT_2),
                command=self.__toggle_expanded
            )
            row, _ = self.__place_chip(chip, row, used, available)

        self.__fit_height(row, available)

    def __fit_height(self, last_row: int, available: int) -> None:
        """Pide el alto de las filas: con los hijos colocados por place() el marco mediría cero y la vista se solaparía."""
        self.configure(width=available, height=(last_row + 1) * (self.CHIP_H + self.CHIP_GAP) - self.CHIP_GAP)

    def __visible_genres(self) -> List[Enum]:
        """Las seleccionadas primero; después, las que toque enseñar.

        Las seleccionadas se quedan **siempre** a la vista aunque estén plegadas
        las demás: son el motivo por el que la lista de resultados es la que es.
        """
        rest = [genre for genre in self.__genres if genre not in self.__selected]
        if not self.__expanded:
            rest = rest[:max(0, self.__visible_count - len(self.__selected))]
        return self.__selected + rest

    def __hidden_genres(self) -> List[Enum]:
        """Las que no se están viendo ahora mismo."""
        if self.__expanded:
            return []
        rest = [genre for genre in self.__genres if genre not in self.__selected]
        return rest[max(0, self.__visible_count - len(self.__selected)):]

    # ------------------------------------------------------------------
    # Fichas fijas
    # ------------------------------------------------------------------
    def __show_fixed(self, available: int) -> None:
        """Coloca las fichas en el orden recibido. Plegadas, las que quepan en una fila y las que ya se han tocado."""
        self.__fixed_chips.clear()
        widths = {genre: self.__fixed_width(genre) for genre in self.__genres}
        shown = list(self.__genres)
        if not self.__expanded and len(shown) > self.__visible_count:
            count, more_w = self.__visible_count, self.__chip_width(self.__more_text(len(shown)), Theme.font(Theme.T_META[0]), None)
            while count > 1 and sum(widths[genre] + self.CHIP_GAP for genre in shown[:count]) + more_w > available:
                count -= 1
            shown = [genre for index, genre in enumerate(shown) if index < count or genre in self.__touched]

        row, used = 0, 0
        for genre in shown:
            chip = self.__build_fixed(genre, widths[genre])
            row, used = self.__place_chip(chip, row, used, available)
            self.__places[genre] = (used - self.CHIP_GAP - widths[genre], row * (self.CHIP_H + self.CHIP_GAP))
        hidden = len(self.__genres) - len(shown)
        if hidden or (self.__expanded and len(self.__genres) > self.__visible_count):
            chip = self.__build_chip("Menos" if self.__expanded else self.__more_text(hidden), False, None, self.__toggle_expanded)
            row, _ = self.__place_chip(chip, row, used, available)
        self.__fit_height(row, available)

    @staticmethod
    def __more_text(hidden: int) -> str:
        return f"Más ({hidden})"

    def __fixed_width(self, genre: Enum) -> int:
        """:return: El ancho que le vale a una ficha encendida y apagada: así las de al lado no se mueven al pulsarla."""
        text, icon = refactor_genre_text(genre.name), _glyph_image("cross", Theme.TXT_2) if self.__has_glyphs else None
        return max(self.__painted_width(text, Theme.font(Theme.T_META[0], bold), icon) for bold in (False, True))

    def __painted_width(self, text: str, font: ctk.CTkFont, icon: Optional[ctk.CTkImage]) -> int:
        """Como __chip_width(), pero con Windows escalado no se queda corto: la fuente que se pinta sale algo más ancha."""
        width, scaling = self.__chip_width(text, font, icon), ctk.ScalingTracker.get_widget_scaling(self)
        if scaling == 1:
            return width
        # Los dos píxeles son del redondeo del icono y de los bordes, que se escalan por separado.
        return width + max(0, math.ceil(Theme.painted_font(font).measure(text) / scaling) - font.measure(text)) + 2

    def __fixed_state(self, genre: Enum) -> Tuple[bool, Optional[str]]:
        """:return: Si una ficha está encendida y el glifo que dice qué pasará al pulsarla, si quita o añade."""
        if genre in self.__selected:
            return True, "cross" if len(self.__selected) > 1 else None
        return False, "plus" if self.__selected and self.__can_combine([*self.__selected, genre]) else None

    def __build_fixed(self, genre: Enum, width: int) -> ctk.CTkButton:
        is_selected, glyph = self.__fixed_state(genre)
        color = self.__accent.base if is_selected else Theme.TXT_2
        chip = self.__build_chip(refactor_genre_text(genre.name), is_selected, _glyph_image(glyph, color) if glyph else None,
                                 lambda: self.__toggle_fixed(genre), width, "left" if glyph in _LEADING_GLYPHS else "right")
        self.__fixed_chips[genre] = (chip, is_selected, glyph)
        return chip

    def __select_fixed(self, genres: Sequence[Enum]) -> None:
        """Enciende justo esos géneros, en ese orden, rehaciendo solo las fichas que cambian y sin moverlas."""
        self.__selected = [genre for genre in genres if genre in self.__genres]
        self.__touched.update(self.__selected)
        if any(genre not in self.__fixed_chips for genre in self.__selected):
            self.show()
            return
        for genre, (chip, *state) in list(self.__fixed_chips.items()):
            if tuple(state) == self.__fixed_state(genre):
                continue
            new_chip = self.__build_fixed(genre, chip.cget("width"))
            x, y = self.__places[genre]
            new_chip.place(x=x, y=y)
            self.__chips[self.__chips.index(chip)] = new_chip
            chip.destroy()

    def __toggle_fixed(self, genre: Enum) -> None:
        """Quita o añade un género. El último no se quita, y lo que no se puede buscar junto con el nuevo se va."""
        if self.__selected == [genre]:
            return
        if genre in self.__selected:
            chosen = [other for other in self.__selected if other is not genre]
        else:
            chosen = [genre]
            for other in reversed(self.__selected):
                if self.__can_combine([other, *chosen]):
                    chosen.insert(0, other)
        self.choose(chosen)

    def __build_chip(self, text: str, selected: bool, icon: Optional[ctk.CTkImage],
                     command: Callable[[], None], width: Optional[int] = None, compound: str = "right") -> ctk.CTkButton:
        """:param width: Si se omite, el que pide su contenido.
        :param compound: A qué lado del texto va el glifo.
        """
        # La seleccionada va en negrita, y la negrita mide más: la ficha se mide
        # con la fuente con la que se va a pintar, no con la normal, o el texto
        # se sale por la derecha justo en las que están activas.
        chip_font = Theme.font(Theme.T_META[0], selected)
        return ctk.CTkButton(
            self,
            text=text,
            image=icon,
            # Sin decirlo, un CTkButton con imagen y texto los superpone.
            compound=compound,
            width=width if width is not None else self.__chip_width(text, chip_font, icon),
            height=self.CHIP_H,
            corner_radius=Metrics.pill_radius(self.CHIP_H),
            font=chip_font,
            fg_color=self.__accent.soft if selected else Theme.CARD,
            hover_color=self.__accent.soft if selected else Theme.CARD_HOVER,
            text_color=self.__accent.base if selected else Theme.TXT_2,
            border_width=1,
            border_color=self.__accent.base if selected else Theme.LINE,
            command=command
        )

    def __chip_width(self, text: str, font: ctk.CTkFont, icon: Optional[ctk.CTkImage]) -> int:
        """Ancho real de una ficha, tal y como la mide CTkButton al pintarse.

        Sin ``width``, CTkButton se queda con 140 px por defecto: hay que sumar
        a mano el margen que reserva su rejilla interna, el borde de la etiqueta
        de texto y, con icono, el hueco y el borde de la etiqueta de imagen.

        :param text: Texto de la ficha.
        :param font: Fuente con la que se va a pintar (la seleccionada, en negrita).
        :param icon: Icono de la ficha, si lleva.
        :return: Ancho en píxeles que hay que pedir explícitamente.
        """
        # El relleno efectivo es el mayor de los dos: el del diseño y el que el
        # botón impone por su radio de esquina (columnas de extremo = minsize del radio).
        side = max(self.CHIP_PAD_X, Metrics.pill_radius(self.CHIP_H))
        width = 2 * side + font.measure(text) + 2 * _LABEL_BORDER
        if icon is not None:
            # El CTkImage ya incluye el _ICON_GAP transparente en su size(), no se vuelve a sumar.
            width += _IMAGE_LABEL_SPACING + icon.cget("size")[0] + 2 * _IMAGE_LABEL_BORDER
        return width

    def __place_chip(self, chip: ctk.CTkButton, row: int, used: int,
                     available: int) -> Tuple[int, int]:
        """Coloca una ficha envolviendo por ancho.

        Usa ``place()`` y no ``grid()``: las columnas de una rejilla son comunes
        a todas las filas, así que fichas de distinta fila y misma columna
        compartirían el ancho de la más larga.

        :return: Tupla (fila, ancho usado) tras colocar esta ficha.
        """
        width = chip.cget("width")
        if used and used + width > available:
            row, used = row + 1, 0
        chip.place(x=used, y=row * (self.CHIP_H + self.CHIP_GAP))
        self.__chips.append(chip)
        return row, used + width + self.CHIP_GAP

    def __available_width(self) -> int:
        """:return: Ancho en el que envolver, a escala 1 como el de las fichas."""
        if self.__max_width is not None:
            return self.__max_width
        width = self.winfo_width()
        if width <= 1:
            width = self.master.winfo_width()
            if width > 1:
                width -= math.ceil(self.__reserved_width * self._get_widget_scaling())
        # Un margen de seguridad: si el envuelto pide exactamente el ancho
        # disponible, la fila estira el marco contenedor y aparece la barra de
        # desplazamiento horizontal.
        return max(240, Metrics.to_logical(self, width) - self.CHIP_GAP) if width > 1 else self.FALLBACK_WIDTH

    def __on_configure(self, event) -> None:
        """Re-envuelve cuando el contenedor cambia de ancho de verdad.

        Sin el umbral, cada redimensionado de la ventana repintaría cuarenta
        fichas decenas de veces; y sin re-envolver, plegar la barra lateral
        dejaría media fila desaprovechada.
        """
        if abs(Metrics.to_logical(self, event.width) - self.__laid_out_width) <= self.CHIP_GAP:
            return
        self.show()

    # ------------------------------------------------------------------
    # Interacción
    # ------------------------------------------------------------------
    def __toggle(self, genre: Enum) -> None:
        """Añade o quita un género de la selección, repinta y avisa a on_change."""
        if genre in self.__selected:
            self.__selected.remove(genre)
        else:
            # Se mantiene el orden del catálogo y no el de pulsación: así la fila no
            # baila cuando quitas una ficha de en medio y vuelves a ponerla.
            self.__selected = [candidate for candidate in self.__genres
                               if candidate in self.__selected or candidate == genre]
        self.show()
        self.__notify()

    def __notify(self) -> None:
        if self.__on_change is not None:
            self.__on_change(self.selected())

    def __toggle_expanded(self) -> None:
        """Alterna entre mostrar todos los géneros o solo los visibles."""
        self.__expanded = not self.__expanded
        self.show()
