__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "finishedAnimes.py"
__version__ = "0.8"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Finalizados»: el archivo, en rejilla de seis con el sello de completado sobre la carátula.

Rejilla y no cascada porque aquí no hay progreso que consultar ni cola que
ordenar: la pantalla se dedica entera a enseñar carátulas.

El sello «vistos / totales» dice si la obra está completa de verdad o solo
marcada a mano, y enseña siempre los números reales sin corregirlos: un
«0 / 12» no es un error de la vista, es que se marcó como terminada sin ir
episodio a episodio.

Todo lo que se ve sale de la biblioteca guardada, así que la pestaña funciona
sin conexión. Solo salen a la red la búsqueda del proveedor (que se suma a la
local) y abrir una ficha.
"""

import customtkinter as ctk

from typing import List, Optional

from dataPersistence.library_status import LibraryStatus
from gui.components.empty_state import EmptyState, ICON_SIZE as EMPTY_ICON_SIZE
from gui.components.pager import Pager
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.components.status_pill import StatusPill
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem
from gui.media_mode import DestinationKey
from gui.media_source import LibrarySource
from gui.theme import Metrics, Theme
from utils.buttons import utilsButtons


class FinishedAnimeButton(utilsButtons.SidebarButton):
    """El estante de lo terminado, con el recuento de episodios sobre cada carátula."""

    #: Filas por página. El tamaño de página sale de multiplicar esto por las
    #: columnas que quepan, así que una página es siempre dos filas llenas.
    ROWS_PER_PAGE: int = 2

    def __init__(self, main_window, library: LibrarySource):
        super().__init__(library.texts.titles[DestinationKey.FINISHED], self.__show_items,
                         lambda size: library.icon(DestinationKey.FINISHED, size))

        self.main_window = main_window
        self.library: LibrarySource = library
        self.__poster_grid: Optional[PosterGrid] = None
        self.__pager: Optional[Pager] = None
        self.__message_label: Optional[ctk.CTkLabel] = None
        #: Lo que hay ahora en la rejilla. Es de donde corta el paginador, así que
        #: página y contenido no pueden discrepar.
        self.__displayed_items: List[LibraryItem] = []
        # Buscador de la pestaña: coincidencias locales al instante, completadas
        # después con lo que encuentren los proveedores.
        self.__search = utilsButtons.SavedSearch(
            search_online=library.search_online,
            get_items=lambda: library.items(LibraryStatus.FINISHED),
            display_items=self.__display_items,
            is_still_visible=lambda: (self.__poster_grid is not None and self.__poster_grid.winfo_exists())
        )

    def show_frame(self):
        self.__show_items()

    def __show_items(self):
        """Reutiliza la página si los finalizados no han cambiado; si no, la reconstruye."""
        items = self.library.items(LibraryStatus.FINISHED)
        page = self.main_window.show_view(self, tuple(items))
        if page is not None:
            self.__show_browser(page, items)

    # ------------------------------------------------------------------
    # Construcción de la vista
    # ------------------------------------------------------------------
    def __show_browser(self, content: ctk.CTkFrame, items: List[LibraryItem]):
        header = ViewHeader(content, self.library.texts.titles[DestinationKey.FINISHED],
                            self.library.subtitle(DestinationKey.FINISHED, items))
        header.grid(row=0, column=0, sticky="ew")
        self.__build_controls(header)

        if not items:
            texts = self.library.texts.empty[DestinationKey.FINISHED]
            empty_state = EmptyState(
                content,
                texts.message,
                icon=StatusPill.icon(LibraryStatus.FINISHED, EMPTY_ICON_SIZE, Theme.TXT_3, gap=0),
                hint=texts.hint,
                action_text=texts.action,
                on_action=lambda: self.main_window.navigate_to(texts.target),
                accent=self.library.accent
            )
            empty_state.grid(row=1, column=0, pady=(60, 0))
            return

        self.__poster_grid = PosterGrid(content, columns=6, poster_size=Metrics.GRID6_POSTER,
                                        on_click=self.library.open,
                                        on_columns_changed=self.__on_columns_changed,
                                        media=self.library.media)
        # sticky="ew" y no "w": es lo que da a la rejilla el ancho de la ventana
        # para que decida cuántas columnas caben.
        self.__poster_grid.grid(row=1, column=0, sticky="ew", padx=(PosterGrid.OUTER_PAD_X, 0))

        # Mensaje de «la búsqueda no encontró nada». Nace escondido: aparece y
        # desaparece con grid()/grid_remove(), que conserva dónde iba colocado.
        self.__message_label = ctk.CTkLabel(
            content,
            text=self.library.texts.no_match,
            font=Theme.font(*Theme.T_UI),
            text_color=Theme.TXT_2,
            anchor="w"
        )
        self.__message_label.grid(row=2, column=0, sticky="w",
                                  padx=Metrics.CONTENT_PAD_X, pady=(20, 0))
        self.__message_label.grid_remove()

        self.__pager = Pager(content, page_size=self.__poster_grid.columns * self.ROWS_PER_PAGE,
                             on_page=self.__render_page, accent=self.library.accent)
        self.__pager.grid(row=3, column=0, sticky="ew",
                          padx=Metrics.CONTENT_PAD_X, pady=(4, 24))

        self.__display_items(items)

    def __build_controls(self, header: ViewHeader) -> None:
        """Solo el buscador local: aquí no hay nada que ordenar ni que filtrar."""
        search_entry = ctk.CTkEntry(
            header.controls_frame,
            placeholder_text=f"Buscar en {self.library.texts.titles[DestinationKey.FINISHED].lower()}…",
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

    # ------------------------------------------------------------------
    # Rejilla
    # ------------------------------------------------------------------
    def __display_items(self, items: List[LibraryItem]):
        """Repagina y repinta. Lo llaman el arranque y el buscador."""
        if self.__poster_grid is None or not self.__poster_grid.winfo_exists():
            return

        self.__displayed_items = items
        self.__pager.set_total(len(items), page=1)

        if self.__message_label is not None:
            if items:
                self.__message_label.grid_remove()
            else:
                self.__message_label.grid()

        self.__render_page(1)

    def __on_columns_changed(self, columns: int) -> None:
        """La ventana ha cambiado de ancho y ahora cabe otro número de columnas.

        Repintar es cosa de la vista y no de la rejilla porque el ancho no cambia
        solo cómo se coloca la página: cambia **qué obras entran en ella**. El
        paginador conserva el primero que se estaba viendo.
        """
        if self.__pager is None or not self.__pager.winfo_exists():
            return
        self.__pager.set_page_size(columns * self.ROWS_PER_PAGE)
        self.__render_page(self.__pager.page())

    def __render_page(self, page: int) -> None:
        """Repinta la rejilla con la página pedida. Lo llama el paginador."""
        if self.__poster_grid is None or not self.__poster_grid.winfo_exists():
            return
        start, end = self.__pager.slice_bounds(page)
        self.__poster_grid.show([self.__poster_item(item) for item in self.__displayed_items[start:end]])

    def __poster_item(self, item: LibraryItem) -> PosterItem:
        """Traduce una obra de la biblioteca a una celda de la rejilla."""
        return PosterItem(
            key=item.key,
            title=item.title,
            poster_path=item.poster_path,
            badge=self.__badge_text(item),
            badge_status=LibraryStatus.FINISHED,
            footer=item.provider_name,
            is_adult=item.is_adult
        )

    def __badge_text(self, item: LibraryItem) -> str:
        """«vistos / totales», **sin corregir el dato**.

        Una obra marcada como finalizada a la que le falten episodios por marcar
        enseña sus números reales: es información sobre tu biblioteca, no un
        error que tapar.

        Cuando no se sabe el total —se guardó sin llegar a abrir su ficha— no
        hay «totales» que enseñar, y un «0 / 0» parecería un fallo de la vista.
        Ahí el sello dice el estado y ya está.
        """
        if not item.progress.total:
            return self.library.texts.statuses[LibraryStatus.FINISHED]
        return f"{item.progress.marked} / {item.progress.total}"

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def __search_items(self, search_entry: ctk.CTkEntry):
        # Las dos búsquedas se suman: la local no depende del proveedor y la
        # del proveedor encuentra alias que el título guardado no conoce
        # ("Solo Leveling" -> "Ore dake Level Up na Ken"). Ver SavedSearch.
        self.__search.search(search_entry.get())
