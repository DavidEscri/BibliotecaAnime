__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "pendingAnimes.py"
__version__ = "0.14"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Pendientes»: la cola de lo que todavía no has empezado.

Es la misma cascada que «Viendo», sin progreso que enseñar: la fila es más
baja y sin barra de progreso, con «N episodios · Proveedor» en su lugar. La
cabecera lleva orden por duración, y la fila una acción «Empezar» que mueve
la obra a «Viendo» y abre su ficha por el principio.

Todo lo que se pinta sale de la biblioteca guardada: la vista funciona sin
conexión y no espera a nadie. Al entrar pide que se comprueben sus filas y
repinta en el sitio las que cambien, **sin reordenar**: una fila que salta de sitio bajo el cursor no es un refresco silencioso.
"""

import customtkinter as ctk

from typing import Dict, List, Optional

from dataPersistence.library_status import LibraryStatus
from dataPersistence.userPersistence import UserPersistence
from gui.components.anime_row import AnimeRow, RowAction
from gui.components.empty_state import EmptyState, ICON_SIZE as EMPTY_ICON_SIZE
from gui.components.order_menu import OrderMenu
from gui.components.row_cascade import RowCascade
from gui.components.status_pill import StatusPill
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem, sort_pending
from gui.media_mode import DestinationKey
from gui.media_source import LibrarySource
from gui.theme import Metrics, Theme
from utils.buttons import utilsButtons

#: Texto de cada criterio de orden en el desplegable. La clave es lo que se
#: persiste; así renombrar una opción no invalida la preferencia guardada.
ORDER_LABELS: Dict[str, str] = {
    UserPersistence.PENDING_ORDER_SHORTEST: "Más cortos primero",
    UserPersistence.PENDING_ORDER_LONGEST:  "Más largos primero",
    UserPersistence.PENDING_ORDER_TITLE:    "Título (A-Z)",
}


class PendingAnimeButton(utilsButtons.SidebarButton):
    """La cola de pendientes: qué tienes por ver y cuánto dura cada cosa."""

    #: Ancho al que se recorta el título. Esta vista no tiene panel lateral, así
    #: que le sobra sitio comparada con «Viendo» (que se queda en los 420 por
    #: defecto de ``AnimeRow``).
    TITLE_W: int = 660

    def __init__(self, main_window, library: LibrarySource):
        super().__init__(library.texts.titles[DestinationKey.PENDING], self.__show_items,
                         lambda size: library.icon(DestinationKey.PENDING, size))

        self.main_window = main_window
        self.library: LibrarySource = library
        self.__list_frame: Optional[RowCascade] = None
        #: Criterio elegido; se persiste entre sesiones.
        self.__order: str = UserPersistence.PENDING_ORDER_SHORTEST
        #: Última lista pintada, sin ordenar. Hace falta para que cambiar el
        #: orden reordene **lo que hay en pantalla** y no deshaga la búsqueda.
        self.__displayed_items: List[LibraryItem] = []
        self.__header: Optional[ViewHeader] = None
        #: Las de la cascada, en su orden: de aquí sale cada fila al construirse.
        self.__shown_items: List[LibraryItem] = []
        #: Ancho de la columna de la duración, el mismo en todas las filas.
        self.__meta_width: int = AnimeRow.META_W
        #: Todo «Pendientes», no solo lo filtrado: de aquí sale el subtítulo.
        self.__items: List[LibraryItem] = []
        library.subscribe(self.__on_item_refreshed)
        # Buscador de la pestaña: coincidencias locales al instante, completadas
        # después con lo que encuentren los proveedores.
        self.__search = utilsButtons.SavedSearch(
            search_online=library.search_online,
            get_items=lambda: library.items(LibraryStatus.PENDING),
            display_items=self.__display_items,
            is_still_visible=lambda: (self.__list_frame is not None and self.__list_frame.winfo_exists())
        )

    def show_frame(self):
        self.__show_items()

    def __show_items(self):
        """Reutiliza la página si «Pendientes» no ha cambiado; si no, la reconstruye.

        El refresco se pide igual en los dos casos.
        """
        items = self.library.items(LibraryStatus.PENDING)
        # El orden no entra en la firma: solo lo cambia esta vista, así que la
        # página conservada ya lo enseña.
        page = self.main_window.show_view(self, tuple(items))
        if page is not None:
            self.__show_browser(page, items)
            return
        if self.__list_frame is not None and self.__list_frame.winfo_exists():
            self.__list_frame.show_visible()
            for row in self.__list_frame.rows.values():
                row.refresh_hover()
        if items:
            self.library.refresh(self.__sort_items(items), urgent=True)

    # ------------------------------------------------------------------
    # Construcción de la vista
    # ------------------------------------------------------------------
    def __show_browser(self, content: ctk.CTkFrame, items: List[LibraryItem]):
        self.__order = self.library.get_order(DestinationKey.PENDING)
        self.__items = items
        self.__shown_items = []

        header = ViewHeader(content, self.library.texts.titles[DestinationKey.PENDING],
                            self.library.subtitle(DestinationKey.PENDING, items))
        header.grid(row=0, column=0, sticky="ew")
        self.__header = header
        self.__build_controls(header)

        if not items:
            texts = self.library.texts.empty[DestinationKey.PENDING]
            empty_state = EmptyState(
                content,
                texts.message,
                icon=StatusPill.icon(LibraryStatus.PENDING, EMPTY_ICON_SIZE, Theme.TXT_3, gap=0),
                hint=texts.hint,
                action_text=texts.action,
                on_action=lambda: self.main_window.navigate_to(texts.target),
                accent=self.library.accent
            )
            empty_state.grid(row=1, column=0, pady=(60, 0))
            return

        self.__list_frame = RowCascade(content, self.main_window.content_frame)
        self.__list_frame.grid(row=1, column=0, sticky="new", padx=Metrics.CONTENT_PAD_X, pady=(0, 24))

        self.__display_items(items)
        self.library.refresh(self.__sort_items(items), urgent=True)

    def __build_controls(self, header: ViewHeader) -> None:
        """Orden y buscador local, en la zona de controles de la cabecera."""
        order_optionmenu = OrderMenu(header.controls_frame, values=list(ORDER_LABELS.values()),
                                     command=self.__on_order_changed)
        order_optionmenu.set(ORDER_LABELS[self.__order])
        order_optionmenu.grid(row=0, column=0, padx=(0, 14))

        search_entry = ctk.CTkEntry(
            header.controls_frame,
            placeholder_text=f"Buscar en {self.library.texts.titles[DestinationKey.PENDING].lower()}…",
            width=240,
            height=34,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            fg_color=Theme.CARD,
            border_width=1,
            border_color=Theme.LINE,
            text_color=Theme.TXT,
            placeholder_text_color=Theme.TXT_3
        )
        search_entry.grid(row=0, column=1)
        # Enter además del botón: el buscador es local y responder a la tecla que
        # todo el mundo pulsa no cuesta nada.
        search_entry.bind("<Return>", lambda _event: self.__search_items(search_entry))

        search_button = ctk.CTkButton(
            header.controls_frame,
            text="Buscar",
            width=80,
            height=34,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            fg_color=self.library.accent.base,
            hover_color=self.library.accent.base,
            text_color=self.library.accent.ink,
            command=lambda: self.__search_items(search_entry)
        )
        search_button.grid(row=0, column=2, padx=(9, 0))

    @staticmethod
    def __meta_text(item: LibraryItem) -> str:
        """«N episodios · Proveedor», el texto de la derecha de la fila.

        Sustituye a la barra de progreso: es el dato con el que se elige qué
        empezar. Cada mitad se cae sola si no se sabe, sin dejar el separador
        colgando.
        """
        return " · ".join(part for part in (item.progress.length, item.provider_name) if part)

    # ------------------------------------------------------------------
    # Orden
    # ------------------------------------------------------------------
    def __on_order_changed(self, label: str) -> None:
        """Guarda el criterio y reordena lo que ya está en pantalla, sin deshacer la búsqueda."""
        for order, order_label in ORDER_LABELS.items():
            if order_label == label:
                self.__order = order
                break
        self.library.set_order(DestinationKey.PENDING, self.__order)
        self.__display_items(self.__displayed_items)

    def __sort_items(self, items: List[LibraryItem]) -> List[LibraryItem]:
        """:return: Las mismas obras, por el criterio elegido en la cabecera."""
        return sort_pending(items, self.__order)

    # ------------------------------------------------------------------
    # Lista
    # ------------------------------------------------------------------
    def __display_items(self, items: List[LibraryItem]):
        """Repinta la cascada. Lo llaman el arranque de la vista, el buscador y el orden."""
        if self.__list_frame is None or not self.__list_frame.winfo_exists():
            return
        self.__displayed_items = items
        self.__shown_items = self.__sort_items(items)

        if not items:
            self.__list_frame.show(0, self.__build_row)
            empty_label = ctk.CTkLabel(
                self.__list_frame,
                text=self.library.texts.no_match,
                font=Theme.font(*Theme.T_UI),
                text_color=Theme.TXT_2,
                anchor="w"
            )
            empty_label.grid(row=0, column=0, sticky="w", pady=(20, 0))
            return

        # La columna mide lo que el texto más largo, para que todas queden a plomo, y lo
        # que pase del ancho de siempre se lo cede el título.
        meta_font = Theme.font(*Theme.T_META)
        self.__meta_width = max(AnimeRow.META_W, *(meta_font.measure(self.__meta_text(item)) for item in items))
        self.__list_frame.show(len(items), self.__build_row)

    def __build_row(self, index: int) -> AnimeRow:
        """:return: La fila de esa posición, con la obra como esté ahora."""
        item = self.__shown_items[index]
        return AnimeRow(
            self.__list_frame,
            item,
            poster_size=Metrics.ROW_PENDING_POSTER,
            show_progress=False,
            action=self.__row_action(),
            on_click=self.library.open,
            meta_text=self.__meta_text(item),
            text_width=self.TITLE_W - (self.__meta_width - AnimeRow.META_W),
            meta_width=self.__meta_width,
            show_separator=(index != len(self.__shown_items) - 1),
            accent=self.library.accent
        )

    def __row_action(self) -> RowAction:
        """:return: La píldora «Empezar», la misma para todas las filas."""
        return RowAction(self.library.texts.start, self.library.start)

    def __on_item_refreshed(self, item: LibraryItem) -> None:
        """Repinta en el sitio la duración de la fila y el subtítulo, si la obra está en la cola.

        No reordena: la fila se moverá a su sitio en la siguiente visita.

        :param item: La obra, ya releída de la biblioteca.
        """
        if not any(shown.key == item.key for shown in self.__items):
            return

        def _replace(items: List[LibraryItem]) -> List[LibraryItem]:
            return [item if shown.key == item.key else shown for shown in items]

        self.__items = _replace(self.__items)
        self.__displayed_items = _replace(self.__displayed_items)
        self.__shown_items = _replace(self.__shown_items)

        if self.__header is not None and self.__header.winfo_exists():
            self.__header.set_subtitle(self.library.subtitle(DestinationKey.PENDING, self.__items))
        if self.__list_frame is not None and self.__list_frame.winfo_exists():
            # La que no está construida ya saldrá con la obra nueva.
            for row in self.__list_frame.rows.values():
                if row.item.key == item.key:
                    row.update_item(item, action=self.__row_action(), meta_text=self.__meta_text(item))

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def __search_items(self, search_entry: ctk.CTkEntry):
        # Las dos búsquedas se suman: la local no depende del proveedor y la
        # del proveedor encuentra alias que el título guardado no conoce
        # ("Solo Leveling" -> "Ore dake Level Up na Ken"). Ver SavedSearch.
        self.__search.search(search_entry.get())
