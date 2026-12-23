__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "sidebar.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Barra lateral del rediseño: navegación, proveedor y apariencia.

Los destinos, los contadores y los proveedores se los da un ``MediaContext``:
esta clase solo decide cómo se ven y cuál está activo, nunca qué hacen. Cambiar
de contexto reapunta lo que ya está pintado, sin recrear ningún widget.

El ancho fijo necesita ``grid_propagate(False)`` *y* un ``minsize`` en la
columna 0 del padre: sin el segundo, la rejilla de ``MainWindow`` le roba
píxeles cuando el área de contenido pide más ancho del que cabe. Todos los
colores salen de ``Theme`` en tuplas (claro, oscuro), así que el cambio de
apariencia lo resuelve CustomTkinter sin recorrer los hijos a mano. Y todo
``CTkFrame`` decorativo o todavía vacío necesita ``height=`` explícito: sin
hijos conserva su alto por defecto (200) como tamaño pedido.
"""

from typing import Callable, List, Optional

import customtkinter as ctk

from dataPersistence.userPersistence import UserPersistence
from gui.media_mode import DestinationKey, MediaContext
from gui.theme import Accent, Metrics, Theme
from utils.buttons.utilsButtons import SidebarButton
from utils.utils import get_resource_path, load_dual_image


class _NavItem:
    """Un destino pintado en la barra: el marco, sus hijos y su estado activo.

    No hereda de ningún widget a propósito. Un ítem son cuatro piezas (barra de
    acento, icono, etiqueta y contador) que tienen que reaccionar juntas al hover
    y al clic, y en Tk los eventos de ``<Enter>`` / ``<Button-1>`` **no burbujean**
    desde los hijos: hay que atarlos uno a uno. Tenerlos agrupados aquí evita
    olvidarse de alguno.
    """

    def __init__(self, parent: ctk.CTkFrame, key: DestinationKey, context: MediaContext,
                 on_click: Callable[["_NavItem"], None]):
        self.key = key
        self.destination: SidebarButton = context.destinations[key]
        self.show_counter: bool = key in context.counters
        self.__accent: Accent = context.accent
        self.__on_click = on_click
        self.__active = False
        self.__count: Optional[int] = None

        # --- desplegado -------------------------------------------------
        # El alto se fija con minsize en la fila y no con height= +
        # grid_propagate(False): esa combinación deja la rejilla interna
        # centrando los hijos como si aún midiera el alto por defecto de CTkFrame.
        self.expanded_frame = ctk.CTkFrame(
            parent,
            corner_radius=Metrics.RADIUS_CONTROL,
            fg_color=Theme.TRANSPARENT
        )
        self.expanded_frame.grid_columnconfigure(2, weight=1)
        self.expanded_frame.grid_rowconfigure(0, minsize=Metrics.NAV_ITEM_H)

        # Barra de acento de 2 px. Siempre está; lo que cambia es su color, para
        # que el texto no se desplace al activarse el ítem. El height= es
        # obligatorio: un CTkFrame sin hijos conserva su alto por defecto (200).
        self.accent_bar = ctk.CTkFrame(
            self.expanded_frame, width=2, height=Metrics.NAV_ITEM_H,
            corner_radius=0, fg_color=Theme.TRANSPARENT
        )
        self.accent_bar.grid(row=0, column=0, sticky="ns")

        self.expanded_icon = self.destination.sidebar_icon((Metrics.NAV_ICON, Metrics.NAV_ICON))
        self.icon_label = ctk.CTkLabel(self.expanded_frame, text="", font=Theme.font(*Theme.T_UI), image=self.expanded_icon)
        self.icon_label.grid(row=0, column=1, padx=(Metrics.NAV_ITEM_PAD_X - 2, Metrics.NAV_ITEM_GAP))

        self.text_label = ctk.CTkLabel(
            self.expanded_frame,
            text=self.destination.sidebar_text,
            font=Theme.font(*Theme.T_UI),
            text_color=Theme.TXT_2,
            anchor="w"
        )
        self.text_label.grid(row=0, column=2, sticky="ew")

        self.count_label = ctk.CTkLabel(
            self.expanded_frame,
            text="",
            font=Theme.font(*Theme.T_META),
            text_color=Theme.TXT_3,
            anchor="e"
        )
        self.count_label.grid(row=0, column=3, padx=(4, Metrics.NAV_ITEM_PAD_X - 4))

        # --- plegado ----------------------------------------------------
        # Mismo motivo que arriba para el cuadrado de 48: minsize, no height=.
        self.collapsed_frame = ctk.CTkFrame(
            parent,
            corner_radius=Metrics.NAV_COLLAPSED_RADIUS,
            fg_color=Theme.TRANSPARENT
        )
        self.collapsed_frame.grid_rowconfigure(0, minsize=Metrics.NAV_COLLAPSED_SIZE)
        self.collapsed_frame.grid_columnconfigure(0, minsize=Metrics.NAV_COLLAPSED_SIZE)

        self.collapsed_icon = self.destination.sidebar_icon(
            (Metrics.NAV_COLLAPSED_ICON, Metrics.NAV_COLLAPSED_ICON)
        )
        self.collapsed_icon_label = ctk.CTkLabel(
            self.collapsed_frame, text="", font=Theme.font(*Theme.T_UI), image=self.collapsed_icon
        )
        self.collapsed_icon_label.grid(row=0, column=0)

        # El globo del contador va con place() y no con grid: se superpone al
        # icono en la esquina, no ocupa sitio en la rejilla.
        self.badge_label = ctk.CTkLabel(
            self.collapsed_frame,
            text="",
            width=Metrics.NAV_BADGE,
            height=Metrics.NAV_BADGE,
            corner_radius=Metrics.pill_radius(Metrics.NAV_BADGE),
            font=Theme.font(*Theme.T_META),
            fg_color=self.__accent.soft,
            text_color=self.__accent.base
        )

        for widget in self.__all_widgets():
            widget.bind("<Button-1>", self.__handle_click)
            widget.bind("<Enter>", self.__handle_enter)
            widget.bind("<Leave>", self.__handle_leave)
            widget.configure(cursor="hand2")

        self.__paint()

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def __all_widgets(self) -> List[ctk.CTkBaseClass]:
        """:return: Las piezas del ítem, en las dos variantes (desplegada y plegada)."""
        return [
            self.expanded_frame, self.accent_bar, self.icon_label,
            self.text_label, self.count_label,
            self.collapsed_frame, self.collapsed_icon_label, self.badge_label
        ]

    def __handle_click(self, _event=None) -> None:
        """Delega en on_click con este ítem."""
        self.__on_click(self)

    def __handle_enter(self, _event=None) -> None:
        """Aplica el hover, salvo que el ítem esté activo."""
        if self.__active:
            return
        self.expanded_frame.configure(fg_color=Theme.CARD_HOVER)
        self.collapsed_frame.configure(fg_color=Theme.CARD_HOVER)

    def __handle_leave(self, _event=None) -> None:
        """Restaura el fondo normal, salvo que el ítem esté activo."""
        if self.__active:
            return
        self.expanded_frame.configure(fg_color=Theme.TRANSPARENT)
        self.collapsed_frame.configure(fg_color=Theme.TRANSPARENT)

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    def set_context(self, context: MediaContext) -> None:
        """Reapunta el ítem a la vista del mismo sitio en otro medio."""
        self.destination = context.destinations[self.key]
        self.show_counter = self.key in context.counters
        self.__accent = context.accent
        self.expanded_icon = self.destination.sidebar_icon((Metrics.NAV_ICON, Metrics.NAV_ICON))
        self.icon_label.configure(image=self.expanded_icon)
        self.collapsed_icon = self.destination.sidebar_icon((Metrics.NAV_COLLAPSED_ICON, Metrics.NAV_COLLAPSED_ICON))
        self.collapsed_icon_label.configure(image=self.collapsed_icon)
        self.text_label.configure(text=self.destination.sidebar_text)
        self.badge_label.configure(fg_color=self.__accent.soft, text_color=self.__accent.base)
        self.__paint()

    def set_active(self, active: bool) -> None:
        """Marca el ítem como activo o no, y repinta solo si cambia.

        Cambiar de vista solo cambia dos ítems: repintar los seis cuesta más que
        volver a enseñar una vista conservada.
        """
        if active == self.__active:
            return
        self.__active = active
        self.__paint()

    def set_count(self, count: Optional[int]) -> None:
        """Fija el contador. ``None`` lo deja en blanco (es el caso de Buscar)."""
        self.__count = count
        self.__paint_count()

    def __paint(self) -> None:
        """Repinta fondo, barra de acento y color de texto según el estado activo."""
        background = Theme.CARD if self.__active else Theme.TRANSPARENT
        self.expanded_frame.configure(fg_color=background)
        self.collapsed_frame.configure(fg_color=background)
        self.accent_bar.configure(fg_color=self.__accent.base if self.__active else Theme.TRANSPARENT)
        self.text_label.configure(text_color=Theme.TXT if self.__active else Theme.TXT_2)
        self.__paint_count()

    def __paint_count(self) -> None:
        """Repinta el contador de texto y el globo plegado, según haya cuenta o no."""
        if not self.show_counter or self.__count is None:
            self.count_label.configure(text="")
            self.badge_label.place_forget()
            return
        self.count_label.configure(text=str(self.__count))
        if self.__count > 0:
            # place() en coordenadas relativas para que el globo quede pegado a
            # la esquina superior derecha del cuadrado del icono.
            self.badge_label.place(relx=1.0, rely=0.0, x=-2, y=2, anchor="ne")
        else:
            self.badge_label.place_forget()
        self.badge_label.configure(text=str(self.__count))

    # ------------------------------------------------------------------
    # Disposición
    # ------------------------------------------------------------------
    def grid_expanded(self, row: int) -> None:
        """Coloca la variante desplegada del ítem en esa fila, y esconde la plegada."""
        self.collapsed_frame.grid_forget()
        self.expanded_frame.grid(row=row, column=0, sticky="ew", padx=10, pady=1)

    def grid_collapsed(self, row: int) -> None:
        """Coloca la variante plegada del ítem en esa fila, y esconde la desplegada."""
        self.expanded_frame.grid_forget()
        self.collapsed_frame.grid(row=row, column=0, pady=3)


class Sidebar(ctk.CTkFrame):
    """Barra lateral completa: cabecera, seis destinos, proveedor y apariencia.

    Es el ``sidebar_frame`` de ``MainWindow``: se sigue pudiendo ocultar con
    ``grid_forget()`` durante la pantalla de carga y volver a mostrar con
    ``grid()``, que es lo que hace ``RecentAnimeButton.show_frame()``.
    """

    #: Fila del espaciador que empuja el pie al fondo. Los destinos van por
    #: encima y el pie por debajo; si se añade un destino, esta constante sube.
    __SPACER_ROW = 20

    def __init__(self, main_window, context: MediaContext):
        """Construye la barra lateral.

        :param main_window: El hub, del que salen la preferencia de plegado y la apariencia.
        :param context: Medio que se enseña de entrada.
        """
        super().__init__(main_window, width=Metrics.SIDEBAR_W, corner_radius=0, fg_color=Theme.PANEL)

        self.__main_window = main_window
        self.__user_persistence: UserPersistence = main_window.user_persistence
        self.__context: MediaContext = context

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
        self.__load_providers()
        self.refresh_pin_button()
        self.refresh_counts()

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build_header(self) -> None:
        """Construye el título y el botón de plegado."""
        self.__header_frame = ctk.CTkFrame(self, fg_color=Theme.TRANSPARENT, height=64)
        self.__header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(16, 12))
        self.__header_frame.grid_columnconfigure(0, weight=1)

        self.__title_label = ctk.CTkLabel(
            self.__header_frame,
            text="Mi Biblioteca",
            font=Theme.font(*Theme.T_VIEW),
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

    def __build_provider_block(self) -> None:
        """Construye el desplegable de proveedor y su botón de pin."""
        self.__provider_label = ctk.CTkLabel(
            self,
            text="PROVEEDOR",
            font=Theme.font(*Theme.T_LABEL),
            text_color=Theme.TXT_3,
            anchor="w"
        )

        self.__provider_frame = ctk.CTkFrame(self, fg_color=Theme.TRANSPARENT)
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
        self.provider_optionmenu.configure(values=[info.name for info in provider_mgr.list_providers_info()])
        current_provider_id = provider_mgr.get_default_provider_id()
        if current_provider_id is not None:
            self.provider_optionmenu.set(provider_mgr.get_provider_name(current_provider_id))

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

        for index, item in enumerate(self.__items):
            if self.__collapsed:
                item.grid_collapsed(index + 1)
            else:
                item.grid_expanded(index + 1)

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
        self.set_active(item.destination)
        item.destination.sidebar_command()

    def set_active(self, destination: SidebarButton) -> None:
        """Marca un destino como activo. Acepta la vista, no el ítem pintado.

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

        Marcado (azul) significa "lo que estás usando es tu predeterminado"; en
        gris, que te has desviado solo para esta sesión.
        """
        if not self.pin_provider_button.winfo_exists():
            return
        self.pin_provider_button.configure(
            image=self.__pin_icon_pinned if self.__context.is_pinned() else self.__pin_icon_unpinned
        )

    def set_provider_name(self, provider_name: str) -> None:
        """Pone el desplegable en un proveedor concreto, sin disparar su comando."""
        if self.provider_optionmenu.winfo_exists():
            self.provider_optionmenu.set(provider_name)
