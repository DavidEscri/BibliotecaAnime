__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sidebar.py"
__version__ = "0.8"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Barra lateral del rediseño: navegación, proveedor y apariencia.

Los destinos, los contadores y los proveedores se los da un ``MediaContext``:
esta clase solo decide cómo se ven y cuál está activo, nunca qué hacen. Cambiar
de contexto reapunta lo que ya está pintado, sin recrear ningún widget.

El título es el selector de medio: la palabra grande dice dónde estás y la de debajo
lleva al otro. Si la aplicación solo tiene uno, es un título corriente.

El ancho fijo necesita ``grid_propagate(False)`` *y* un ``minsize`` en la
columna 0 del padre: sin el segundo, la rejilla de ``MainWindow`` le roba
píxeles cuando el área de contenido pide más ancho del que cabe. Todos los
colores salen de ``Theme`` en tuplas (claro, oscuro), así que el cambio de
apariencia lo resuelve CustomTkinter sin recorrer los hijos a mano. Y todo
``CTkFrame`` decorativo o todavía vacío necesita ``height=`` explícito: sin
hijos conserva su alto por defecto (200) como tamaño pedido.
"""

from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.models import MediaType
from dataPersistence.userPersistence import UserPersistence
from gui.animation import SLIDE_MS, animator
from gui.components.media_icons import MEDIA_GLYPHS, media_icon
from gui.components.painted_frame import PaintedFrame
from gui.media_mode import MEDIA_NAMES, DestinationKey, MediaContext
from gui.theme import Accent, ColorToken, Metrics, Theme
from utils.buttons.utilsButtons import SidebarButton
from utils.utils import get_resource_path, load_dual_image


class _NavItem(PaintedFrame):
    """Un destino de la barra, en la forma que toque: desplegado, con su nombre y su contador, o plegado, solo el icono."""

    #: Separación del contador con el nombre y con el borde derecho.
    __COUNT_PAD = (4, Metrics.NAV_ITEM_PAD_X - 4)
    #: Ancho de la barra de acento. Siempre tiene su sitio, para que nada se mueva al activarse.
    __ACCENT_W = 2
    #: Separación del globo del contador con la esquina de arriba a la derecha.
    __BADGE_INSET = 2
    #: Alto en el que CustomTkinter centra un texto o un icono.
    __LABEL_H = 28

    def __init__(self, parent: ctk.CTkFrame, key: DestinationKey, context: MediaContext,
                 on_click: Callable[["_NavItem"], None]):
        self.key = key
        self.destination: SidebarButton = context.destinations[key]
        self.show_counter: bool = key in context.counters
        self.__media: MediaType = context.media
        self.__accent: Accent = context.accent
        self.__on_click = on_click
        #: «Inicio» va algo separado: es de los dos medios, y lo demás, del que esté puesto.
        self.__gap_below: int = Metrics.NAV_START_GAP if key is DestinationKey.START else 0
        self.__active = False
        #: Cuánto se ve de la barra de acento, que crece desde el centro al activarse: de 0 a 1.
        self.__accent_at = 1.0
        self.__collapsed = False
        self.__count: Optional[int] = None
        #: El icono en cada medio y forma. Leerlo cuesta más que todo lo demás, así que se hace
        #: cuando se ve, y se conserva: la barra vive lo que la aplicación.
        self.__icons: Dict[Tuple[MediaType, bool], ctk.CTkImage] = {}
        super().__init__(parent, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self._canvas.configure(cursor="hand2")
        self.bind("<Button-1>", self.__handle_click)
        self.bind("<Enter>", self.__handle_enter)
        self.bind("<Leave>", self.__handle_leave)

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def __handle_click(self, _event=None) -> None:
        """Delega en on_click con este ítem."""
        self.__on_click(self)

    def __handle_enter(self, _event=None) -> None:
        """Aplica el hover, salvo que el ítem esté activo."""
        if not self.__active:
            self.__set_background(Theme.CARD_HOVER)

    def __handle_leave(self, _event=None) -> None:
        """Restaura el fondo normal, salvo que el ítem esté activo."""
        if not self.__active:
            self.__set_background(Theme.TRANSPARENT)

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    def set_context(self, context: MediaContext) -> None:
        """Reapunta el ítem a la vista del mismo sitio en otro medio."""
        self.destination = context.destinations[self.key]
        self.show_counter = self.key in context.counters
        self.__media = context.media
        self.__accent = context.accent
        self._repaint()

    def set_active(self, active: bool) -> None:
        """Marca el ítem como activo o no, y repinta solo si cambia.

        Cambiar de vista solo cambia dos ítems: repintarlos todos cuesta más que
        volver a enseñar una vista conservada.
        """
        if active == self.__active:
            return
        self.__active = active
        self.__accent_at = 0.0
        self.__set_background(Theme.CARD if active else Theme.TRANSPARENT)

        def _step(t: float) -> None:
            self.__accent_at = t
            self._repaint_part("accent", self.__draw_accent)

        if active:
            animator.run(self, "accent", SLIDE_MS, _step)
        else:
            animator.cancel(self, "accent")

    def set_count(self, count: Optional[int]) -> None:
        """Fija el contador. ``None`` lo deja en blanco (es el caso de Buscar)."""
        if count != self.__count:
            self.__count = count
            self._repaint()

    def __set_background(self, color: ColorToken | str) -> None:
        """Pone el fondo y repinta. Solo se redondea cuando se ve: dibujar las esquinas es lo que más tarda."""
        radius = Metrics.NAV_COLLAPSED_RADIUS if self.__collapsed else Metrics.RADIUS_CONTROL
        self._fade_to(color, 0 if color == Theme.TRANSPARENT else radius)

    # ------------------------------------------------------------------
    # Disposición
    # ------------------------------------------------------------------
    def show_at(self, row: int, collapsed: bool) -> None:
        """Coloca el ítem en esa fila, desplegado o plegado."""
        self.__collapsed = collapsed
        self.__fit()
        self.__set_background(self._fg_color)
        if collapsed:
            self.grid(row=row, column=0, sticky="", padx=0, pady=(3, 3 + self.__gap_below))
        else:
            self.grid(row=row, column=0, sticky="ew", padx=10, pady=(1, 1 + self.__gap_below))

    def __fit(self) -> None:
        # El cuadrado plegado mide lo mismo a cualquier escala mientras quepa el icono; el ítem desplegado, no.
        if self.__collapsed:
            self._set_pixel_size(Metrics.NAV_COLLAPSED_SIZE, max(Metrics.NAV_COLLAPSED_SIZE, self._px(self.__LABEL_H)))
        else:
            self._set_pixel_size(1, max(Metrics.NAV_ITEM_H, self._px(Metrics.NAV_ITEM_H)))

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self.__fit()

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _paint(self, width: int, height: int) -> None:
        if self.__collapsed:
            self.__paint_collapsed(width, height)
        else:
            self.__paint_expanded(width, height)

    def __icon(self) -> ctk.CTkImage:
        """:return: El del destino, en el medio y la forma en que está."""
        key = (self.__media, self.__collapsed)
        if key not in self.__icons:
            side = Metrics.NAV_COLLAPSED_ICON if self.__collapsed else Metrics.NAV_ICON
            self.__icons[key] = self.destination.sidebar_icon((side, side))
        return self.__icons[key]

    def __centered(self, height: int, piece: int) -> int:
        """:return: Dónde empieza algo de ese alto, centrado en el ítem."""
        room = max(self._px(self.__LABEL_H), piece)
        return (height - room) // 2 + (room - piece) // 2

    def __paint_expanded(self, width: int, height: int) -> None:
        font, count_font = self._font_of(Theme.font(*Theme.T_UI)), self._font_of(Theme.font(*Theme.T_META))
        accent_width, icon_side = self._px(self.__ACCENT_W), round(Metrics.NAV_ICON * self._get_widget_scaling())
        if self._fg_color != Theme.TRANSPARENT:
            # La barra de acento tapa las esquinas de su lado, se vea o no.
            self._draw_rectangle(0, 0, accent_width, height, self._fg_color)
        if self.__active:
            self._draw_part("accent", self.__draw_accent)
        x = accent_width + self._px(Metrics.NAV_ITEM_PAD_X - self.__ACCENT_W)
        self._draw_image(x, self.__centered(height, icon_side), self.__icon())
        x += icon_side + self._px(Metrics.NAV_ITEM_GAP)
        self._draw_text(x, self.__centered(height, self._line_height(font)), self.destination.sidebar_text, font,
                        Theme.TXT if self.__active else Theme.TXT_2)
        if self.show_counter and self.__count is not None:
            count = str(self.__count)
            self._draw_text(width - self._px(self.__COUNT_PAD[1]) - self._text_width(count_font, count),
                            self.__centered(height, self._line_height(count_font)), count, count_font, Theme.TXT_3)

    def __draw_accent(self) -> None:
        """La barra de acento, que plegado no se enseña."""
        if self.__active and not self.__collapsed:
            full = Metrics.NAV_ITEM_H * self._get_widget_scaling()
            shown = full * self.__accent_at
            self._draw_box(0, round((full - shown) / 2), self._px(self.__ACCENT_W), shown, 0, self.__accent.base)

    def __paint_collapsed(self, width: int, height: int) -> None:
        icon_side = round(Metrics.NAV_COLLAPSED_ICON * self._get_widget_scaling())
        self._draw_image((width - icon_side) // 2, self.__centered(height, icon_side), self.__icon())
        if not self.show_counter or not self.__count:
            return
        font, text, scaling = self._font_of(Theme.font(*Theme.T_META)), str(self.__count), self._get_widget_scaling()
        radius, text_width = Metrics.pill_radius(Metrics.NAV_BADGE), self._text_width(font, text)
        inset, pad = self._px(self.__BADGE_INSET), self._px(radius)
        badge_width = max(self._px(Metrics.NAV_BADGE), text_width + 2 * pad)
        badge_height = max(self._px(Metrics.NAV_BADGE), self._line_height(font))
        left = width - inset - badge_width
        # El globo no deja ver el icono ni por fuera de sus esquinas.
        self._draw_rectangle(left, inset, badge_width, badge_height,
                             self._bg_color if self._fg_color == Theme.TRANSPARENT else self._fg_color)
        self._draw_box(left, inset, badge_width, badge_height, radius * scaling, self.__accent.soft)
        text_x, text_y = left + pad + (badge_width - 2 * pad - text_width) // 2, inset + (badge_height - self._line_height(font)) // 2
        # El renglón puede ser un píxel más alto que el globo: su fondo también.
        self._draw_rectangle(text_x, text_y, text_width, self._line_height(font), self.__accent.soft)
        self._draw_text(text_x, text_y, text, font, self.__accent.base)


class Sidebar(ctk.CTkFrame):
    """Barra lateral completa: selector de medio, destinos, proveedor y apariencia.

    Es el ``sidebar_frame`` de ``MainWindow``, que la coloca cuando hay algo que enseñar.
    """

    #: Fila del espaciador que empuja el pie al fondo. Los destinos van por
    #: encima y el pie por debajo; si se añade un destino, esta constante sube.
    __SPACER_ROW = 20

    def __init__(self, main_window, context: MediaContext,
                 on_media: Optional[Callable[[MediaType], None]] = None):
        """Construye la barra lateral.

        :param main_window: El hub, del que salen la preferencia de plegado y la apariencia.
        :param context: Medio que se enseña de entrada.
        :param on_media: Se llama con el medio pulsado en el selector, también si es el
            que está en uso. Sin él no hay selector.
        """
        super().__init__(main_window, width=Metrics.SIDEBAR_W, corner_radius=0, fg_color=Theme.PANEL)

        self.__main_window = main_window
        self.__user_persistence: UserPersistence = main_window.user_persistence
        self.__context: MediaContext = context
        self.__on_media = on_media

        self.__collapsed: bool = self.__user_persistence.get_sidebar_collapsed()

        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(self.__SPACER_ROW, weight=1)

        self.__build_header()
        self.__items: List[_NavItem] = [
            _NavItem(self, key, context, on_click=self.__on_item_click) for key in context.destinations
        ]
        self.__build_provider_block()
        self.__build_appearance_block()

        self.__apply_collapsed_layout()
        self.refresh_counts()

    def set_context(self, context: MediaContext) -> None:
        """Pasa a enseñar otro medio: vistas, contadores, proveedores y acento.

        No marca ningún destino como activo: lo hace quien enseñe la vista.

        :param context: Medio nuevo, con las mismas claves de destino que el actual.
        """
        self.__context = context
        for item in self.__items:
            item.set_context(context)
        self.__provider_label.configure(text=context.provider_label)
        self.__load_providers()
        self.refresh_pin_button()
        self.refresh_counts()
        if self.__on_media is not None:
            self.__paint_switch()

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build_header(self) -> None:
        """Construye el título, o el selector de medio en su lugar, y el botón de plegado."""
        self.__header_frame = ctk.CTkFrame(self, corner_radius=0, fg_color=Theme.TRANSPARENT, height=64)
        self.__header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(16, 12))
        self.__header_frame.grid_columnconfigure(0, weight=1)

        has_switch = self.__on_media is not None
        self.__title_label = ctk.CTkLabel(
            self.__header_frame,
            text="" if has_switch else "Mi Biblioteca",
            font=Theme.font(*(Theme.T_MEDIA if has_switch else Theme.T_VIEW)),
            text_color=Theme.TXT,
            anchor="w"
        )
        self.__title_label.grid(row=0, column=0, sticky="w", padx=(8, 0))

        self.__collapse_button = ctk.CTkButton(
            self.__header_frame,
            text="«",
            width=28,
            height=28,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            fg_color=Theme.TRANSPARENT,
            hover_color=Theme.CARD_HOVER,
            text_color=Theme.TXT_3,
            command=self.toggle_collapsed
        )
        self.__collapse_button.grid(row=0, column=1, sticky="e")
        if has_switch:
            self.__build_switch()

    def __build_switch(self) -> None:
        """Completa el selector: la raya y el otro medio."""
        self.__title_label.configure(cursor="hand2")
        self.__title_label.bind("<Button-1>", lambda _event: self.__on_media(self.__context.media), add="+")
        self.__media_rule = ctk.CTkFrame(self.__header_frame, width=Metrics.MEDIA_RULE[0], height=Metrics.MEDIA_RULE[1],
                                         corner_radius=0, fg_color=self.__context.accent.base)
        self.__other_media_button = ctk.CTkButton(
            self.__header_frame,
            text="",
            compound="left",
            # El ancho lo pide el contenido: por defecto serían 140 px.
            width=1,
            height=32,
            corner_radius=Metrics.RADIUS_CONTROL,
            border_spacing=0,
            font=Theme.font(*Theme.T_MEDIA_OTHER),
            fg_color=Theme.TRANSPARENT,
            hover_color=Theme.CARD_HOVER,
            text_color=Theme.TXT_3,
            command=lambda: self.__on_media(self.__other_media())
        )
        #: Los dos botones de la barra plegada. Se crean la primera vez que se pliega.
        self.__media_squares: List[ctk.CTkButton] = []
        self.__paint_switch()

    def __build_media_squares(self) -> None:
        """Crea los dos botones de la barra plegada."""
        self.__media_squares = [
            ctk.CTkButton(
                self.__header_frame,
                text="",
                compound="top",
                width=Metrics.MEDIA_BUTTON_W,
                height=height,
                corner_radius=Metrics.RADIUS_CARD,
                border_spacing=0,
                font=Theme.font(11, True, False),
                command=command
            )
            for height, command in zip(Metrics.MEDIA_BUTTON_H, (lambda: self.__on_media(self.__context.media),
                                                                lambda: self.__on_media(self.__other_media())))
        ]
        self.__paint_switch()

    def __other_media(self) -> MediaType:
        """:return: El medio que no se está enseñando."""
        return MediaType.ANIME if self.__context.media is MediaType.MANGA else MediaType.MANGA

    def __paint_switch(self) -> None:
        """Pone en el selector los nombres, los iconos y el acento del medio en uso."""
        current, other, accent = self.__context.media, self.__other_media(), self.__context.accent
        self.__title_label.configure(text=MEDIA_NAMES[current])
        self.__media_rule.configure(fg_color=accent.base)
        self.__other_media_button.configure(text=f" {MEDIA_NAMES[other]}", image=media_icon("swap", 15, Theme.TXT_3))
        if not self.__media_squares:
            return
        current_square, other_square = self.__media_squares
        current_square.configure(text=MEDIA_NAMES[current], image=media_icon(MEDIA_GLYPHS[current], 19, accent.ink),
                                 fg_color=accent.base, hover_color=accent.base, text_color=accent.ink)
        other_square.configure(text=MEDIA_NAMES[other], image=media_icon(MEDIA_GLYPHS[other], 17, Theme.TXT_3),
                               fg_color=Theme.TRANSPARENT, hover_color=Theme.CARD_HOVER, text_color=Theme.TXT_3)

    def __place_switch(self) -> None:
        """Coloca las piezas del selector que tocan según esté plegada la barra."""
        if self.__collapsed and not self.__media_squares:
            self.__build_media_squares()
        expanded = (self.__media_rule, self.__other_media_button)
        for widget in (self.__media_squares if not self.__collapsed else expanded):
            widget.grid_remove()
        # Plegada, todo va en una sola columna centrada; desplegada, el botón de plegar tiene la suya.
        self.__header_frame.grid_columnconfigure(0, weight=1)
        self.__collapse_button.grid_configure(column=0 if self.__collapsed else 1, columnspan=2 if self.__collapsed else 1)
        if self.__collapsed:
            for row, square in enumerate(self.__media_squares, start=1):
                square.grid(row=row, column=0, columnspan=2, pady=(10 if row == 1 else 3, 0))
        else:
            self.__media_rule.grid(row=1, column=0, sticky="w", padx=(8, 0), pady=(2, 0))
            self.__other_media_button.grid(row=2, column=0, columnspan=2, sticky="w", padx=(2, 0), pady=(8, 0))

    def __build_provider_block(self) -> None:
        """Construye el desplegable de proveedor y su botón de pin."""
        self.__provider_label = ctk.CTkLabel(
            self,
            text=self.__context.provider_label,
            font=Theme.font(*Theme.T_LABEL),
            text_color=Theme.TXT_3,
            anchor="w"
        )

        self.__provider_frame = ctk.CTkFrame(self, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__provider_frame.grid_columnconfigure(0, weight=1)

        self.provider_optionmenu = ctk.CTkOptionMenu(
            self.__provider_frame,
            width=130,
            height=30,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            dropdown_font=Theme.font(*Theme.T_UI),
            fg_color=Theme.CARD,
            button_color=Theme.CARD,
            button_hover_color=Theme.CARD_HOVER,
            text_color=Theme.TXT,
            dropdown_fg_color=Theme.CARD,
            dropdown_hover_color=Theme.CARD_HOVER,
            dropdown_text_color=Theme.TXT,
            command=lambda provider_name: self.__context.on_provider_change(provider_name)
        )
        self.provider_optionmenu.grid(row=0, column=0, sticky="ew")
        self.__load_providers()

        # Los dos estados del pin se distinguen por color (azul fijado / gris sin
        # fijar) y no por relleno frente a contorno: contorneada, la silueta se
        # vuelve ilegible al bajar a los 20x20 a los que se pinta.
        icons_path = get_resource_path("resources/images/utils")
        self.__pin_icon_pinned = load_dual_image(
            f"{icons_path}/fijado_light.png", f"{icons_path}/fijado_dark.png", (20, 20)
        )
        #: El mismo pin en el acento de otro medio; se dibuja la primera vez que hace falta.
        self.__tinted_pins: Dict[Accent, ctk.CTkImage] = {}
        self.__pin_icon_unpinned = load_dual_image(
            f"{icons_path}/no_fijado_light.png", f"{icons_path}/no_fijado_dark.png", (20, 20)
        )
        self.pin_provider_button = ctk.CTkButton(
            self.__provider_frame,
            text="",
            font=Theme.font(*Theme.T_UI),
            image=self.__pin_icon_unpinned,
            width=30,
            height=30,
            corner_radius=Metrics.RADIUS_CONTROL,
            fg_color=Theme.TRANSPARENT,
            hover_color=Theme.CARD_HOVER,
            command=lambda: self.__context.on_toggle_pin()
        )
        self.pin_provider_button.grid(row=0, column=1, padx=(6, 0))

    def __load_providers(self) -> None:
        """Llena el desplegable con los proveedores del medio y lo deja en el que está en uso.

        El contenido sale SIEMPRE del registro: la GUI no mantiene su propia lista.
        """
        provider_mgr = self.__context.provider_mgr
        self.provider_optionmenu.configure(values=[info.name for info in self.__context.list_providers()])
        current_provider_id = provider_mgr.get_default_provider_id()
        if current_provider_id is not None:
            self.provider_optionmenu.set(provider_mgr.get_provider_name(current_provider_id))
        else:
            self.provider_optionmenu.set("")

    def __build_appearance_block(self) -> None:
        """Construye el desplegable de apariencia (claro/oscuro/sistema)."""
        self.__appearance_label = ctk.CTkLabel(
            self,
            text="APARIENCIA",
            font=Theme.font(*Theme.T_LABEL),
            text_color=Theme.TXT_3,
            anchor="w"
        )
        self.appearance_optionmenu = ctk.CTkOptionMenu(
            self,
            values=["Light", "Dark", "System"],
            height=30,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            dropdown_font=Theme.font(*Theme.T_UI),
            fg_color=Theme.CARD,
            button_color=Theme.CARD,
            button_hover_color=Theme.CARD_HOVER,
            text_color=Theme.TXT,
            dropdown_fg_color=Theme.CARD,
            dropdown_hover_color=Theme.CARD_HOVER,
            dropdown_text_color=Theme.TXT,
            command=self.__main_window.change_appearance_mode_event
        )
        self.appearance_optionmenu.set("System")

    # ------------------------------------------------------------------
    # Plegado
    # ------------------------------------------------------------------
    def is_collapsed(self) -> bool:
        """:return: True si la barra está plegada."""
        return self.__collapsed

    def toggle_collapsed(self) -> None:
        """Pliega o despliega la barra y **guarda** el estado en DB_user.db."""
        self.__collapsed = not self.__collapsed
        self.__apply_collapsed_layout()
        if not self.__user_persistence.set_sidebar_collapsed(self.__collapsed):
            # Perder la preferencia no puede impedir usar la aplicación: la barra
            # se queda como la ha dejado el usuario y solo se pierde el recuerdo.
            print(f"No se pudo guardar el estado de la barra lateral ({self.__collapsed})")

    def __apply_collapsed_layout(self) -> None:
        """Rehace la disposición según el estado plegado. Es idempotente."""
        width = Metrics.SIDEBAR_COLLAPSED_W if self.__collapsed else Metrics.SIDEBAR_W
        self.configure(width=width)
        # grid_propagate(False) evita que la barra encoja por su contenido, pero no
        # evita que la rejilla del padre le robe píxeles cuando el contenido pide
        # más ancho del que cabe; el minsize de la columna es lo que lo impide, y
        # hay que rehacerlo en cada plegado porque el ancho cambia.
        self.__main_window.grid_columnconfigure(0, weight=0, minsize=width)
        self.__collapse_button.configure(text="»" if self.__collapsed else "«")

        if self.__collapsed:
            self.__title_label.grid_remove()
            self.__header_frame.grid_columnconfigure(0, weight=0)
            self.__collapse_button.grid_configure(sticky="")
        else:
            self.__title_label.grid()
            self.__header_frame.grid_columnconfigure(0, weight=1)
            self.__collapse_button.grid_configure(sticky="e")
        if self.__on_media is not None:
            self.__place_switch()

        for index, item in enumerate(self.__items):
            item.show_at(index + 1, self.__collapsed)

        # Pie: las etiquetas de sección solo tienen sentido desplegada, y el
        # desplegable de apariencia no cabe a 84 px.
        footer_row = self.__SPACER_ROW + 1
        if self.__collapsed:
            self.__provider_label.grid_remove()
            self.__appearance_label.grid_remove()
            self.appearance_optionmenu.grid_remove()
            self.provider_optionmenu.grid_remove()
            self.__provider_frame.grid(row=footer_row + 1, column=0, pady=(0, 16))
            self.pin_provider_button.grid_configure(padx=0)
        else:
            self.__provider_label.grid(row=footer_row, column=0, sticky="ew", padx=18, pady=(0, 6))
            self.__provider_frame.grid(row=footer_row + 1, column=0, sticky="ew", padx=18)
            self.provider_optionmenu.grid()
            self.pin_provider_button.grid_configure(padx=(6, 0))
            self.__appearance_label.grid(row=footer_row + 2, column=0, sticky="ew", padx=18, pady=(16, 6))
            self.appearance_optionmenu.grid(row=footer_row + 3, column=0, sticky="ew", padx=18, pady=(0, 20))

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def __on_item_click(self, item: _NavItem) -> None:
        """Activa el ítem pulsado y ejecuta el comando de su destino."""
        self.__main_window.note_navigation()
        self.set_active(item.destination)
        item.destination.sidebar_command()

    def set_active(self, destination: Optional[SidebarButton]) -> None:
        """Marca un destino como activo; None, ninguno: es una ficha a la que no se ha llegado por ninguna vista.

        Acepta la vista, no el ítem pintado.

        Es público porque hay navegación que no pasa por un clic: el arranque y
        la recarga de proveedor llaman a ``show_frame()`` directamente.
        """
        for item in self.__items:
            is_active = item.destination is destination
            item.set_active(is_active)

    def navigate_to(self, key: DestinationKey) -> None:
        """Cambia de vista como si se hubiera pulsado su ítem: activo y pintado.

        :param key: Vista a la que ir, dentro del medio que se está enseñando.
        """
        self.__on_item_click(next(item for item in self.__items if item.key is key))

    # ------------------------------------------------------------------
    # Contadores
    # ------------------------------------------------------------------
    def refresh_counts(self) -> None:
        """Relee los contadores de la barra desde las listas cacheadas del hub.

        Lo llaman las fases siguientes cada vez que se guarda o se quita un anime.
        Es barato: son ``len()`` sobre listas que ya están en memoria.
        """
        if not self.winfo_exists():
            return
        for item in self.__items:
            counter = self.__context.counters.get(item.key)
            item.set_count(counter() if counter is not None else None)

    # ------------------------------------------------------------------
    # Proveedor
    # ------------------------------------------------------------------
    def refresh_pin_button(self) -> None:
        """Sincroniza el icono del pin con la selección actual.

        Marcado (en el acento) significa "lo que estás usando es tu predeterminado"; en
        gris, que te has desviado solo para esta sesión.
        """
        if not self.pin_provider_button.winfo_exists():
            return
        if not self.__context.is_pinned():
            icon = self.__pin_icon_unpinned
        elif self.__context.media is MediaType.ANIME:
            icon = self.__pin_icon_pinned
        else:
            icon = self.__tinted_pin(self.__context.accent)
        self.pin_provider_button.configure(image=icon)

    def __tinted_pin(self, accent: Accent) -> ctk.CTkImage:
        """:return: El pin fijado, teñido con un acento. Vive lo que la barra, como los otros dos."""
        if accent not in self.__tinted_pins:
            def _tint(theme: str, tone: str) -> Image.Image:
                path = get_resource_path(f"resources/images/utils/fijado_{theme}.png")
                silhouette = Image.open(path).convert("RGBA").getchannel("A")
                pin = Image.new("RGBA", silhouette.size, tone)
                pin.putalpha(silhouette)
                return pin
            variants: Tuple[Image.Image, Image.Image] = (_tint("light", accent.base[0]), _tint("dark", accent.base[1]))
            self.__tinted_pins[accent] = ctk.CTkImage(*variants, size=(20, 20))
        return self.__tinted_pins[accent]

    def set_provider_name(self, provider_name: str) -> None:
        """Pone el desplegable en un proveedor concreto, sin disparar su comando."""
        if self.provider_optionmenu.winfo_exists():
            self.provider_optionmenu.set(provider_name)
