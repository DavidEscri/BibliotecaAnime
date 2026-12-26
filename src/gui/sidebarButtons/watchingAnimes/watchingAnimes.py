__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "watchingAnimes.py"
__version__ = "0.12"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import customtkinter as ctk

from typing import List, Optional

from dataPersistence.library_status import LibraryStatus
from gui.components.anime_row import AnimeRow, RowAction
from gui.components.empty_state import EmptyState, ICON_SIZE as EMPTY_ICON_SIZE
from gui.components.notice_card import NoticeCard
from gui.components.row_cascade import RowCascade
from gui.components.side_panel import SidePanel
from gui.components.status_pill import StatusPill
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem
from gui.media_mode import DestinationKey
from gui.media_source import LibraryNotice, LibrarySource
from gui.theme import Metrics, Theme
from utils.buttons import utilsButtons


class WatchingAnimeButton(utilsButtons.SidebarButton):
    """«Viendo»: la vista que sirve para seguir por donde ibas.

    Cascada a la izquierda —una AnimeRow por obra, con progreso— y a la
    derecha el panel de 290 px con lo último que estabas viendo. Sin
    paginador: son pocos y caben de una vez.

    Todo lo que se pinta sale de la biblioteca guardada: la vista funciona sin
    conexión y no espera a nadie. Al entrar pide que se comprueben sus filas, y
    repinta en el sitio las que cambien.
    """

    def __init__(self, main_window, library: LibrarySource):
        super().__init__(library.texts.titles[DestinationKey.WATCHING], self.__show_items,
                         lambda size: library.icon(DestinationKey.WATCHING, size))

        self.main_window = main_window
        self.library: LibrarySource = library
        self.__list_frame: Optional[RowCascade] = None
        self.__header: Optional[ViewHeader] = None
        self.__side_panel: Optional[SidePanel] = None
        #: Las de la cascada, en su orden: de aquí sale cada fila al construirse.
        self.__shown_items: List[LibraryItem] = []
        #: Todo «Viendo», no solo lo filtrado: de aquí sale el subtítulo.
        self.__items: List[LibraryItem] = []
        library.subscribe(self.__on_item_refreshed)
        # Buscador de la pestaña: coincidencias locales al instante, completadas
        # después con lo que encuentren los proveedores.
        self.__search = utilsButtons.SavedSearch(
            search_online=library.search_online,
            get_items=lambda: library.items(LibraryStatus.WATCHING),
            display_items=self.__display_items,
            is_still_visible=lambda: (self.__list_frame is not None and self.__list_frame.winfo_exists())
        )

    def show_frame(self):
        self.__show_items()

    def __show_items(self):
        """Reutiliza la página si «Viendo» no ha cambiado; si no, la reconstruye.

        Las últimas abiertas entran en la firma porque deciden qué obra va en el
        panel lateral. El refresco se pide igual en los dos casos.
        """
        items = self.library.items(LibraryStatus.WATCHING)
        notices = self.library.notices()
        page = self.main_window.show_view(self, (tuple(items), tuple(self.library.recent_keys()), tuple(notices)))
        if page is not None:
            self.__show_browser(page, items, notices)
            return
        if self.__list_frame is not None and self.__list_frame.winfo_exists():
            self.__list_frame.show_visible()
            for row in self.__list_frame.rows.values():
                row.refresh_hover()
        if items:
            self.library.refresh(items, urgent=True)

    # ------------------------------------------------------------------
    # Construcción de la vista
    # ------------------------------------------------------------------
    def __show_browser(self, content: ctk.CTkFrame, items: List[LibraryItem], notices: List[LibraryNotice]):
        self.__items = items
        self.__side_panel = None
        self.__shown_items = []

        header = ViewHeader(content, self.library.texts.titles[DestinationKey.WATCHING],
                            self.library.subtitle(DestinationKey.WATCHING, items))
        header.grid(row=0, column=0, sticky="ew")
        self.__header = header
        self.__build_search_controls(header)

        if not items:
            texts = self.library.texts.empty[DestinationKey.WATCHING]
            empty_state = EmptyState(
                content,
                texts.message,
                icon=StatusPill.icon(LibraryStatus.WATCHING, EMPTY_ICON_SIZE, Theme.TXT_3, gap=0,
                                     media=self.library.media),
                hint=texts.hint,
                action_text=texts.action,
                on_action=lambda: self.main_window.navigate_to(texts.target),
                accent=self.library.accent
            )
            empty_state.grid(row=1, column=0, pady=(60, 0))
            return

        for row, notice in enumerate(notices, start=1):
            NoticeCard(content, notice.item, notice.title, notice.text, notice.accept_text, notice.dismiss_text,
                       lambda accept, key=notice.item.key: self.__answer_notice(key, accept), self.library.accent
                       ).grid(row=row, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(0, 14))

        body = ctk.CTkFrame(content, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        body.grid(row=1 + len(notices), column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(0, 24))
        body.grid_columnconfigure(0, weight=1)
        # El panel no lleva peso: son 290 px fijos y lo que sobra es para la lista.
        body.grid_columnconfigure(1, weight=0, minsize=Metrics.SIDE_PANEL_W)

        self.__list_frame = RowCascade(body, self.main_window.content_frame)
        self.__list_frame.grid(row=0, column=0, sticky="new")

        side_item = self.__side_panel_item(items)
        if side_item is not None:
            self.__side_panel = SidePanel(
                body,
                side_item,
                self.library.texts.side_panel,
                # El botón lleva a lo siguiente que toca; el póster y el título, a la
                # ficha a secas. Es el mismo reparto que en la fila: la acción es la
                # que promete algo concreto, y solo ella tiene que cumplirlo.
                on_action=self.__on_row_action,
                on_click=self.library.open,
                accent=self.library.accent
            )
            self.__side_panel.grid(row=0, column=1, sticky="n", padx=(32, 0))

        self.__display_items(items)
        self.library.refresh(items, urgent=True)

    def __build_search_controls(self, header: ViewHeader) -> None:
        """Buscador local de la pestaña, en la zona de controles de la cabecera."""
        search_entry = ctk.CTkEntry(
            header.controls_frame,
            placeholder_text=f"Buscar en {self.library.texts.titles[DestinationKey.WATCHING].lower()}…",
            width=260,
            height=34,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            fg_color=Theme.CARD,
            border_width=1,
            border_color=Theme.LINE,
            text_color=Theme.TXT,
            placeholder_text_color=Theme.TXT_3
        )
        search_entry.grid(row=0, column=0)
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
        search_button.grid(row=0, column=1, padx=(9, 0))

    def __side_panel_item(self, items: List[LibraryItem]) -> Optional[LibraryItem]:
        """Qué obra va en el panel de la derecha.

        Recorre las últimas abiertas y no solo la más reciente: si esa ya no
        está en «Viendo», sigue valiendo la siguiente. Si ninguna cuadra, la
        primera de la lista.

        :param items: Obras de la pestaña.
        :return: La que se enseña en el panel, o None si la lista está vacía.
        """
        if not items:
            return None
        items_by_key = {item.key: item for item in items}
        for key in self.library.recent_keys():
            if key in items_by_key:
                return items_by_key[key]
        return items[0]

    # ------------------------------------------------------------------
    # Lista
    # ------------------------------------------------------------------
    def __display_items(self, items: List[LibraryItem]):
        """Repinta la cascada. Lo llaman el arranque de la vista y el buscador.

        El panel de la derecha **no** se toca: enseña lo último que veías, que no
        depende de lo que se esté filtrando.
        """
        if self.__list_frame is None or not self.__list_frame.winfo_exists():
            return
        self.__shown_items = items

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

        self.__list_frame.show(len(items), self.__build_row)

    def __build_row(self, index: int) -> AnimeRow:
        """:return: La fila de esa posición, con la obra como esté ahora."""
        item = self.__shown_items[index]
        return AnimeRow(
            self.__list_frame,
            item,
            poster_size=Metrics.ROW_WATCHING_POSTER,
            show_progress=True,
            action=self.__row_action(item),
            on_click=self.library.open,
            show_separator=(index != len(self.__shown_items) - 1),
            accent=self.library.accent
        )

    def __on_item_refreshed(self, item: LibraryItem) -> None:
        """Repinta en el sitio la fila, el panel y el subtítulo si la obra está en «Viendo».

        :param item: La obra, ya releída de la biblioteca.
        """
        if not any(shown.key == item.key for shown in self.__items):
            return
        self.__items = [item if shown.key == item.key else shown for shown in self.__items]
        self.__shown_items = [item if shown.key == item.key else shown for shown in self.__shown_items]

        if self.__header is not None and self.__header.winfo_exists():
            self.__header.set_subtitle(self.library.subtitle(DestinationKey.WATCHING, self.__items))
        if self.__list_frame is not None and self.__list_frame.winfo_exists():
            # La que no está construida ya saldrá con la obra nueva.
            for row in self.__list_frame.rows.values():
                if row.item.key == item.key:
                    row.update_item(item, action=self.__row_action(item))
        if (self.__side_panel is not None and self.__side_panel.winfo_exists()
                and self.__side_panel.item.key == item.key):
            self.__side_panel.update_item(item)

    def __row_action(self, item: LibraryItem) -> Optional[RowAction]:
        """La píldora «Episodio N →» que sale al pasar el ratón por la fila.

        No la lleva una obra de la que ya no queda nada: ahí no hay a dónde saltar.
        """
        if item.progress.row_action is None:
            return None
        return RowAction(item.progress.row_action, self.__on_row_action)

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def __answer_notice(self, key: str, accept: bool) -> None:
        # after() porque la vista se puede rehacer, y con ella el botón cuyo clic se está atendiendo.
        self.main_window.after(0, self.library.answer_notice, key, accept)

    def __search_items(self, search_entry: ctk.CTkEntry):
        # Las dos búsquedas se suman: la local no depende del proveedor y la
        # del proveedor encuentra alias que el título guardado no conoce
        # ("Solo Leveling" -> "Ore dake Level Up na Ken"). Ver SavedSearch.
        self.__search.search(search_entry.get())

    def __on_row_action(self, key: str):
        """Abre la ficha de la obra con lo siguiente que toca ya desplegado."""
        self.library.open(key, at_next=True)
