__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "theme.py"
__version__ = "0.7"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Tokens visuales del rediseño: **la única fuente de verdad** de colores, tipografía y medidas.

Regla del plan: **ningún color literal fuera de este módulo**. Si un widget necesita
un color que no está aquí, se añade el token primero y luego se usa.

Los colores van en tuplas ``(claro, oscuro)``, que es lo que aceptan todos los
parámetros de color de CustomTkinter: pasándolas, el cambio de apariencia lo
resuelve la propia librería y **no hace falta reconfigurar los widgets a mano**.

Las fuentes se crean con ``Theme.font()`` y no como constantes de módulo porque un
``CTkFont`` necesita que ya exista una raíz de Tk; a nivel de módulo el import
reventaría.
"""

import tkinter

from dataclasses import dataclass
from typing import Dict, List, Tuple

import customtkinter as ctk

#: Tipo de un token de color: (claro, oscuro).
ColorToken = Tuple[str, str]


class Theme:
    """Paleta de colores y tipografía de la aplicación."""

    # ------------------------------------------------------------------
    # Colores base
    # ------------------------------------------------------------------
    #: Fondo del área de contenido.
    BG: ColorToken = ("#F4F5F7", "#14161A")
    #: Fondo de la barra lateral.
    PANEL: ColorToken = ("#E9EBEF", "#0F1115")
    #: Tarjetas, fila activa y controles.
    CARD: ColorToken = ("#FFFFFF", "#1B1E24")
    #: Hover de fila y de tarjeta.
    CARD_HOVER: ColorToken = ("#EFF1F5", "#232730")
    #: Bordes de control y de tarjeta.
    LINE: ColorToken = ("#DCDFE5", "#262A33")
    #: Separador entre filas de lista.
    LINE_SOFT: ColorToken = ("#E7EAEF", "#1D212A")

    #: Títulos y texto principal.
    TXT: ColorToken = ("#171A1F", "#ECEEF2")
    #: Texto secundario (sinopsis, ítems inactivos).
    TXT_2: ColorToken = ("#525A66", "#A6AEBA")
    #: Texto terciario (géneros, contadores, subtítulos).
    TXT_3: ColorToken = ("#5F6875", "#8A93A1")

    #: Selección, progreso y acción principal.
    ACCENT: ColorToken = ("#3A55C9", "#6D8AF0")
    #: Fondo de acento (globo del contador, ficha de género activa).
    ACCENT_SOFT: ColorToken = ("#E4E9FA", "#222A44")
    #: Texto **sobre** ACCENT.
    ACCENT_INK: ColorToken = ("#FFFFFF", "#0C1020")

    #: Lo mismo que los tres anteriores, en el modo manga: tinta en vez de azul.
    MANGA_ACCENT: ColorToken = ("#171A1F", "#ECEEF2")
    MANGA_ACCENT_SOFT: ColorToken = ("#DFE2E8", "#2B2F38")
    MANGA_ACCENT_INK: ColorToken = ("#FFFFFF", "#14161A")

    #: Identidad partida (el aviso de la ficha).
    WARN: ColorToken = ("#B45309", "#FBBF24")

    #: La señal «+18»: el aro cuando se ve ese contenido, que es también la barra que la tacha, y cuando está oculto.
    ADULT_ON: ColorToken = ("#C8201A", "#E5534B")
    ADULT_OFF: ColorToken = ("#8A8F98", "#5A616D")

    #: Fondo transparente, para no repetir la cadena suelta por ahí.
    TRANSPARENT: str = "transparent"

    # ------------------------------------------------------------------
    # Píldoras y sellos de estado
    # ------------------------------------------------------------------
    #: Favorito: (texto, fondo).
    FAV_TXT: ColorToken = ("#8E3F86", "#D18ACB")
    FAV_BG: ColorToken = ("#F6E9F5", "#2C1A2E")
    #: Viendo.
    SEE_TXT: ColorToken = ("#1F6F85", "#5FC6DE")
    SEE_BG: ColorToken = ("#E2F1F6", "#12303A")
    #: Pendiente.
    PEN_TXT: ColorToken = ("#8A6420", "#D6A852")
    PEN_BG: ColorToken = ("#F7EEDC", "#332714")
    #: Finalizado.
    FIN_TXT: ColorToken = ("#2E7D5B", "#68C888")
    FIN_BG: ColorToken = ("#E3F3EA", "#14321F")

    #: Sello superpuesto a un póster (el «12 / 12» de finalizados, el «Viendo» de
    #: buscar). El diseño lo pide con fondo translúcido oscuro; Tk no sabe pintar
    #: un fondo con alfa, así que se usa el color opaco equivalente. Va **sobre
    #: la carátula**, no sobre el fondo de la aplicación, de modo que es el mismo
    #: en claro y en oscuro: un póster claro puede aparecer con cualquier tema y
    #: solo un sello oscuro se lee siempre sobre los dos.
    BADGE_BG: ColorToken = ("#0F1218", "#0F1218")
    #: Texto **sobre** BADGE_BG.
    BADGE_INK: ColorToken = ("#FFFFFF", "#FFFFFF")

    #: Fondo de la superficie de vídeo y de sus tarjetas de estado. Es el mismo
    #: en los dos temas: las bandas negras las pinta el reproductor y no cambian
    #: con la apariencia.
    VIDEO_BG: ColorToken = ("#000000", "#000000")

    #: Iconos dibujados de la barra lateral. Van sobre el panel, claro u oscuro, y
    #: tienen el mismo tono en los dos, como los que son ficheros.
    NAV_RED: ColorToken = ("#E5534B", "#E5534B")
    NAV_TEAL: ColorToken = ("#3FA7BF", "#3FA7BF")
    NAV_AMBER: ColorToken = ("#C9963E", "#C9963E")
    NAV_GREEN: ColorToken = ("#3FA56B", "#3FA56B")

    # ------------------------------------------------------------------
    # Tipografía
    # ------------------------------------------------------------------
    #: Las tres vienen con Windows: no se empaqueta ninguna fuente.
    FAMILY: str = "Segoe UI"
    FAMILY_MONO: str = "Cascadia Mono"
    FAMILY_HEAVY: str = "Segoe UI Black"

    # Roles tipográficos como (tamaño, negrita, monoespaciada, extranegra). Se usan
    # desempaquetados: Theme.font(*Theme.T_VIEW). CustomTkinter no admite
    # tamaños fraccionarios, así que todos son enteros.
    #: Título de vista ("Viendo").
    T_VIEW: Tuple[int, bool, bool] = (24, True, False)
    #: Título en la ficha del anime.
    T_SHEET: Tuple[int, bool, bool] = (30, True, False)
    #: Título de anime en una fila de lista.
    T_ROW: Tuple[int, bool, bool] = (17, True, False)
    #: Pestaña de la ficha («Episodios»).
    T_TAB: Tuple[int, bool, bool] = (14, True, False)
    #: Título en la tarjeta de retomar.
    T_CARD: Tuple[int, bool, bool] = (19, True, False)
    #: Sinopsis.
    T_BODY: Tuple[int, bool, bool] = (15, False, False)
    #: Controles, ítems de navegación, texto de tarjeta.
    T_UI: Tuple[int, bool, bool] = (13, False, False)
    #: Subtítulo de vista y proveedor. Va con TXT_3.
    T_SUB: Tuple[int, bool, bool] = (13, False, False)
    #: Etiqueta de sección en MAYÚSCULAS. Va con TXT_3.
    T_LABEL: Tuple[int, bool, bool] = (11, True, False)
    #: Géneros, contadores, sellos.
    T_META: Tuple[int, bool, bool] = (11, False, False)
    #: Números en columna ("12 / 24", paginación).
    T_NUM: Tuple[int, bool, bool] = (12, False, True)
    #: El medio en uso, en el título de la barra, y la obra grande de la portada de manga.
    T_MEDIA: Tuple[int, bool, bool, bool] = (34, False, False, True)
    #: El otro medio, debajo.
    T_MEDIA_OTHER: Tuple[int, bool, bool] = (17, True, False)
    #: Título de cada parte de «Inicio».
    T_SECTION: Tuple[int, bool, bool] = (18, True, False)
    #: «Hoy» y «Ayer» en la portada de manga.
    T_DAY: Tuple[int, bool, bool, bool] = (20, False, False, True)

    #: Fuentes ya construidas, indexadas por (tamaño, negrita, mono, extranegra). Un
    #: CTkFont se puede compartir entre widgets y así no se crea uno por etiqueta.
    _font_cache: Dict[Tuple[int, bool, bool, bool], ctk.CTkFont] = {}

    @staticmethod
    def font(size: int, bold: bool = False, mono: bool = False, heavy: bool = False, underline: bool = False) -> ctk.CTkFont:
        """Devuelve la fuente de un rol tipográfico.

        Solo se puede llamar **después** de crear la ventana raíz: ``CTkFont``
        necesita que Tk exista.

        :param size: tamaño en puntos.
        :param bold: negrita.
        :param mono: usar la monoespaciada (números en columna).
        :param heavy: usar la extranegra, que ya trae su grosor.
        :param underline: subrayada, para los enlaces que acompañan a un botón.
        """
        key = (size, bold, mono, heavy, underline)
        cached = Theme._font_cache.get(key)
        if cached is not None:
            return cached
        new_font = ctk.CTkFont(
            family=Theme.FAMILY_MONO if mono else Theme.FAMILY_HEAVY if heavy else Theme.FAMILY,
            size=size,
            weight="bold" if bold else "normal",
            underline=underline
        )
        Theme._font_cache[key] = new_font
        return new_font

    @staticmethod
    def clear_font_cache() -> None:
        """Vacía la caché de fuentes. Solo hace falta si se destruye la raíz de Tk."""
        Theme._font_cache.clear()

    @staticmethod
    def painted_font(font: ctk.CTkFont) -> ctk.CTkFont:
        """La fuente con la que se pinta de verdad una etiqueta, para medir en píxeles.

        La fuente escalada se redondea a píxeles enteros y puede salir más ancha que en
        proporción: medir con la de escala 1 se queda corto.

        :param font: Fuente de la etiqueta, a escala 1.
        """
        scaling = ctk.ScalingTracker.get_widget_scaling(tkinter._get_default_root())
        if scaling == 1:
            return font
        return Theme.font(round(font.cget("size") * scaling), font.cget("weight") == "bold",
                          font.cget("family") == Theme.FAMILY_MONO, font.cget("family") == Theme.FAMILY_HEAVY)

    @staticmethod
    def wrap_lines(text: str, font: ctk.CTkFont, width: int) -> List[str]:
        """Reparte un texto en líneas como lo hace Tk con ``wraplength``, sin pintarlo.

        :param text: Texto, con sus saltos de línea.
        :param font: Fuente de la etiqueta, a escala 1.
        :param width: Ancho de cada línea, en píxeles.
        :return: Las líneas; una vacía por cada renglón en blanco.
        """
        font, lines = Theme.painted_font(font), []
        for paragraph in text.split("\n"):
            current = ""
            for word in paragraph.split():
                candidate = f"{current} {word}" if current else word
                if current and font.measure(candidate) > width:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            lines.append(current)
        return lines

    @staticmethod
    def ellipsize(text: str, font: ctk.CTkFont, max_width: int, max_lines: int = 2) -> str:
        """Recorta un texto para que quepa en ``max_lines`` líneas de ``max_width`` píxeles.

        El diseño pide títulos «a dos líneas», y ``wraplength`` por sí solo no lo
        cumple: envuelve todas las que hagan falta y estira la celda. Reservar
        alto tampoco vale, porque un ``CTkLabel`` crece por encima de su
        ``height`` en vez de recortarse.

        Reproduce el mismo reparto por palabras que hace Tk y, si el texto no
        cabe, corta la última línea y le pone puntos suspensivos.

        Solo se puede llamar con Tk ya creado: mide con ``font.measure()``.

        :param text: Texto que recortar.
        :param font: Fuente de la etiqueta, a escala 1.
        :param max_width: Ancho de cada línea, a escala 1.
        :param max_lines: Líneas admitidas.
        :return: Texto con los saltos ya puestos.
        """
        if not text:
            return text

        scaling = ctk.ScalingTracker.get_widget_scaling(tkinter._get_default_root())
        font = Theme.painted_font(font)
        max_width = int(max_width * scaling)

        lines: List[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            if not current or font.measure(candidate) <= max_width:
                current = candidate
                continue
            lines.append(current)
            current = word
            if len(lines) == max_lines:
                break
        else:
            if current:
                lines.append(current)
            return "\n".join(lines)

        # Se ha salido por el break: sobra texto. La última línea admitida se
        # recorta letra a letra hasta que quepa junto a los puntos suspensivos.
        overflow = lines.pop()
        while overflow and font.measure(overflow + "…") > max_width:
            overflow = overflow[:-1]
        lines.append(overflow.rstrip() + "…")
        return "\n".join(lines)


@dataclass(frozen=True)
class Accent:
    """Los tres tonos del acento de un medio, que siempre van juntos."""

    base: ColorToken
    #: Fondo suave de lo que está activo.
    soft: ColorToken
    #: Texto sobre ``base``.
    ink: ColorToken


ANIME_ACCENT = Accent(Theme.ACCENT, Theme.ACCENT_SOFT, Theme.ACCENT_INK)
MANGA_ACCENT = Accent(Theme.MANGA_ACCENT, Theme.MANGA_ACCENT_SOFT, Theme.MANGA_ACCENT_INK)


class Metrics:
    """Medidas de la interfaz, en píxeles a escala 1.

    Centralizadas para que un número no se copie a mano en varias vistas y
    luego solo se corrija en algunas.
    """

    #: Ventana. Sin cambios respecto a lo que ya había.
    WINDOW_W: int = 1440
    WINDOW_H: int = 910

    #: Barra lateral, desplegada y plegada.
    SIDEBAR_W: int = 224
    SIDEBAR_COLLAPSED_W: int = 84

    #: Ítem de navegación desplegado.
    NAV_ITEM_H: int = 38
    NAV_ITEM_PAD_X: int = 18
    NAV_ITEM_GAP: int = 11
    NAV_ICON: int = 16
    #: Lo que se separa «Inicio» de las demás vistas.
    NAV_START_GAP: int = 8

    #: Ítem de navegación plegado.
    NAV_COLLAPSED_SIZE: int = 48
    NAV_COLLAPSED_RADIUS: int = 11
    NAV_COLLAPSED_ICON: int = 20
    NAV_BADGE: int = 15

    #: Lado de los botones del pie de la barra.
    FOOT_BUTTON: int = 36

    #: Cabecera de vista y márgenes del contenido.
    VIEW_HEADER_H: int = 80
    CONTENT_PAD_X: int = 28

    #: Rejilla de 6 columnas (nuevos, finalizados, buscar).
    GRID6_POSTER: Tuple[int, int] = (176, 264)
    #: Rejilla de 5 columnas (favoritos).
    GRID5_POSTER: Tuple[int, int] = (216, 324)
    GRID_GAP_X: int = 20
    GRID_GAP_Y: int = 24

    #: Filas en cascada.
    ROW_WATCHING_POSTER: Tuple[int, int] = (70, 100)
    ROW_WATCHING_H: int = 132
    ROW_PENDING_POSTER: Tuple[int, int] = (56, 80)
    ROW_PENDING_H: int = 113

    #: Tarjeta "Retomar" y panel lateral de "Viendo".
    RESUME_CARD_POSTER: Tuple[int, int] = (84, 118)
    SIDE_PANEL_W: int = 290

    #: Ficha del anime.
    SHEET_POSTER: Tuple[int, int] = (248, 372)
    #: Panel del otro medio, a la derecha de la ficha.
    SHEET_SIDE_W: int = 250
    #: Ancho por debajo del cual ese panel no cabe al lado y pasa debajo, tumbado: con
    #: menos, la columna de información no podría ni con la barra de vistos.
    SHEET_SIDE_MIN_W: int = 990
    #: Lo que lleva la carátula de la ficha: el corazón, en su esquina de arriba a la
    #: derecha, y el estado, que la cubre por abajo a medias. Al abrirse, el alto de cada opción.
    STATUS_HEART: int = 40
    STATUS_FOOT_H: int = 40
    STATUS_OPTION_H: int = 38
    #: Alto de la carátula contando lo que el estado sobresale por debajo.
    SHEET_ART_H: int = SHEET_POSTER[1] + STATUS_FOOT_H // 2
    #: Radio de los botones grandes de la ficha.
    STATUS_BUTTON_RADIUS: int = 9
    #: Alto de «12 de 24 vistos» en la ficha: justo el del texto, para que acabe donde la carátula.
    SHEET_CAPTION_H: int = 18
    EPISODE_ROW_H: int = 52

    #: Reproductor acoplado encima de la ficha: columna de información, hueco
    #: hasta el vídeo, alto de la superficie a 1440 (806 × 453, 16:9) y barra.
    PLAYER_INFO_W: int = 330
    PLAYER_GAP: int = 24
    PLAYER_PAD_TOP: int = 20
    PLAYER_PAD_BOTTOM: int = 12
    PLAYER_VIDEO_H: int = 453
    PLAYER_BAR_H: int = 56
    #: La barra flotante de pantalla completa.
    PLAYER_FLOAT_BAR_H: int = 64
    #: Lado de cada control de la barra, play/pausa incluido.
    PLAYER_BUTTON: int = 38
    #: Ancho de las tarjetas de estado del recuadro del vídeo.
    PLAYER_CARD_W: int = 450

    #: Selector de medio de la barra: raya bajo el medio en uso y botones de la barra plegada.
    MEDIA_RULE: Tuple[int, int] = (44, 4)
    MEDIA_BUTTON_W: int = 52
    MEDIA_BUTTON_H: Tuple[int, int] = (52, 46)

    #: Portada de manga: la obra grande, las tres de al lado y las tarjetas de novedades.
    HERO_POSTER: Tuple[int, int] = (204, 306)
    HERO_SIDE_POSTER: Tuple[int, int] = (54, 80)
    HERO_BUTTON_H: int = 46
    RELEASE_POSTER: Tuple[int, int] = (92, 138)
    RELEASE_CARD_H: int = 164
    RELEASE_CARD_MIN_W: int = 320
    RELEASE_GAP: int = 14
    #: Columna del día, a la izquierda de sus tarjetas.
    RELEASE_DAY_W: int = 104

    #: «Inicio»: tarjetas de lo que está a medias, tres por fila como mucho.
    START_CARD_H: int = 146
    START_CARD_MIN_W: int = 300
    START_CARD_GAP: int = 16
    #: Sus novedades: carátula, alto de cada una, cuántas por medio como mucho y desde qué ancho caben los dos al lado.
    START_NEWS_POSTER: Tuple[int, int] = (48, 72)
    START_NEWS_ROW_H: int = 90
    START_NEWS_ROWS: int = 3
    START_NEWS_SIDE_W: int = 620
    #: Y lo pendiente.
    START_PENDING_POSTER: Tuple[int, int] = (128, 192)
    START_PENDING_GAP: int = 19

    #: Lector de manga: ancho de la tira, sus topes y lo que cambia cada paso.
    READER_STRIP_W: int = 660
    READER_STRIP_MIN_W: int = 420
    READER_STRIP_MAX_W: int = 1080
    READER_STRIP_STEP: int = 60
    #: Márgenes del lector a pantalla completa: los lados, el pie y los botones de avanzar.
    READER_MARGIN_W: int = 178
    READER_FOOTER_H: int = 52
    READER_BIG_BUTTON: int = 64
    #: Tarjeta del final de un capítulo: topes de su ancho, que por lo demás es el de la tira.
    READER_END_W: Tuple[int, int] = (480, 660)
    #: Ancho de la ayuda de las teclas.
    READER_HELP_W: int = 760
    #: Y el de los ajustes.
    SETTINGS_W: int = 560
    #: Alto del aviso de una página que no ha llegado, y su botón.
    READER_NOTICE_H: int = 330
    READER_NOTICE_BUTTON: Tuple[int, int] = (150, 38)

    #: Barra de progreso.
    PROGRESS_H: int = 4
    PROGRESS_RADIUS: int = 2

    #: Radios generales.
    RADIUS_CONTROL: int = 7
    RADIUS_POSTER: int = 9
    RADIUS_CARD: int = 12
    RADIUS_SHEET_POSTER: int = 11

    #: Tamaño al que se **guardan** los pósters en disco: el mayor que pide
    #: cualquier vista. Cada vista reduce con su propio size= al construir el
    #: CTkImage, que escala con calidad; ampliar un JPG pequeño, no.
    POSTER_CACHE_SIZE: Tuple[int, int] = SHEET_POSTER

    @staticmethod
    def to_logical(widget, pixels: int) -> int:
        """Convierte una medida de Tk en píxeles a escala 1, los de esta clase.

        ``winfo_width()`` y ``event.width`` dan píxeles físicos, mientras que
        ``width``, ``wraplength`` y todo lo de aquí son lógicos: CustomTkinter los
        multiplica por el escalado de Windows. Al 100 % coinciden.

        :param widget: Widget medido; de él sale el escalado de su ventana.
        :param pixels: Medida en píxeles físicos.
        :return: La misma medida a escala 1, redondeada hacia abajo para no pedir de más.
        """
        return int(pixels / ctk.ScalingTracker.get_widget_scaling(widget))

    @staticmethod
    def strut(parent, width: int) -> ctk.CTkFrame:
        """Un marco invisible que da a la columna donde se coloque un ancho mínimo.

        Es lo que hay que usar en vez de ``minsize``: ese va en píxeles físicos, no lo escala
        CustomTkinter y al 125 % se queda corto.

        :param width: Ancho, a escala 1.
        """
        return ctk.CTkFrame(parent, width=width, height=0, corner_radius=0, fg_color=Theme.TRANSPARENT)

    @staticmethod
    def pill_radius(height: int) -> int:
        """Radio de una píldora: la mitad de su alto."""
        return height // 2
