__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "recentAnimes.py"
__version__ = "0.10"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import customtkinter as ctk

from typing import List

from gui.components.empty_state import EmptyState, glyph as empty_glyph
from gui.components.pager import Pager
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.components.resume_card import ResumeBand
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem
from gui.media_mode import DestinationKey
from gui.media_source import CatalogSource, HomeState, LibrarySource
from gui.theme import Metrics
from utils.buttons import utilsButtons


class RecentAnimeButton(utilsButtons.SidebarButton):
    """Portada de la aplicación: lo que acaba de salir, y lo que dejaste a medias.

    La vista se compone de arriba abajo: cabecera, banda «Retomar donde lo
    dejaste» (solo si hay algo que retomar), rejilla de seis columnas y
    paginador. Cada pieza es un componente de ``gui/components/``; aquí solo se
    decide qué datos van en cada una.
    """

    #: Filas por página. El tamaño de página sale de multiplicar esto por las
    #: columnas que quepan, así que una página es siempre dos filas llenas.
    ROWS_PER_PAGE = 2

    def __init__(self, main_window, library: LibrarySource, catalog: CatalogSource):
        super().__init__(catalog.texts.titles[DestinationKey.HOME], self.__show_home,
                         lambda size: catalog.icon(DestinationKey.HOME, size))

        self.main_window = main_window
        self.library: LibrarySource = library
        self.catalog: CatalogSource = catalog
        self.__poster_grid: PosterGrid | None = None
        self.__pager: Pager | None = None
        self.__resume_band: ResumeBand | None = None
        library.subscribe(self.__on_item_refreshed)

    def show_frame(self):
        """Revela la barra lateral (oculta durante la carga) y pinta esta vista."""
        self.main_window.sidebar_frame.grid(row=0, column=0, rowspan=8, sticky="nsew")
        self.__show_home()

    # ------------------------------------------------------------------
    # Construcción de la vista
    # ------------------------------------------------------------------
    def __show_home(self):
        """Reutiliza la página si estrenos, proveedor y «Retomar» no han cambiado.

        La banda «Retomar» pide su refresco en los dos casos.
        """
        home = self.catalog.home()
        resume_items = self.library.recently_opened() if home.items else []
        signature = (tuple((item.key, item.title) for item in home.items), home.subtitle, home.is_loading,
                     tuple(resume_items))
        page = self.main_window.show_view(self, signature)
        if page is not None:
            self.__show_page(page, home, resume_items)
        elif self.__resume_band is not None:
            self.library.refresh(resume_items, urgent=True)

    def __show_page(self, content: ctk.CTkFrame, home: HomeState, resume_items: List[LibraryItem]):
        self.__resume_band = None

        header = ViewHeader(content, self.catalog.texts.titles[DestinationKey.HOME],
                            None if home.is_loading else home.subtitle)
        header.grid(row=0, column=0, sticky="ew")

        if home.is_loading:
            EmptyState(content, home.subtitle).grid(row=1, column=0, pady=(60, 0))
            return
        if not home.items:
            texts = self.catalog.texts.empty[DestinationKey.HOME]
            empty_state = EmptyState(
                content,
                texts.message,
                icon=empty_glyph("offline"),
                hint=texts.hint,
                action_text=texts.action,
                on_action=self.catalog.reload_home,
                accent=self.catalog.accent
            )
            empty_state.grid(row=1, column=0, pady=(60, 0))
            return

        resume_band = ResumeBand(content, resume_items, self.library.texts.resume_band, on_click=self.library.open,
                                 accent=self.library.accent)
        if resume_band.has_content():
            resume_band.grid(row=1, column=0, sticky="ew",
                             padx=Metrics.CONTENT_PAD_X, pady=(0, 28))
            self.__resume_band = resume_band
            self.library.refresh(resume_items, urgent=True)

        self.__poster_grid = PosterGrid(content, columns=6, poster_size=Metrics.GRID6_POSTER,
                                        on_click=self.__on_poster_click,
                                        on_columns_changed=self.__on_columns_changed)
        # sticky="ew" y no "w": es lo que da a la rejilla el ancho de la ventana
        # para que decida cuántas columnas caben.
        self.__poster_grid.grid(row=2, column=0, sticky="ew", padx=(PosterGrid.OUTER_PAD_X, 0))

        self.__pager = Pager(content, page_size=self.__poster_grid.columns * self.ROWS_PER_PAGE,
                             on_page=self.__render_page, accent=self.catalog.accent)
        self.__pager.grid(row=3, column=0, sticky="ew",
                          padx=Metrics.CONTENT_PAD_X, pady=(4, 24))
        self.__pager.set_total(len(home.items), page=1)

        self.__render_page(1)

    # ------------------------------------------------------------------
    # Repintado
    # ------------------------------------------------------------------
    def __on_item_refreshed(self, item: LibraryItem) -> None:
        """Repinta la tarjeta de la banda si la obra que ha cambiado está en ella."""
        if self.__resume_band is not None and self.__resume_band.winfo_exists():
            self.__resume_band.update_item(item)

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
        self.__poster_grid.show([
            PosterItem(key=item.key, title=item.title, poster_path=item.poster_path)
            for item in self.catalog.home().items[start:end]
        ])

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def __on_poster_click(self, key: str):
        """Abre la ficha de una obra de la portada."""
        self.catalog.open(next(item for item in self.catalog.home().items if item.key == key))
