__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_hub.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La puerta del modo manga: todo lo suyo se importa, se crea y se conecta desde aquí.

``MainWindow`` importa este módulo dentro de una función, en un hilo, la primera vez
que se entra en el modo. Es también el único que nombra sitios concretos.
"""

from datetime import date
from tkinter import messagebox
from typing import Any, Callable, List, Optional

from APIs.common.manga_models import Capability, MangaProviderId
from APIs.common.manga_provider_mgr import MangaProviderManager, MangaProviderManagerSingleton
from APIs.common.manga_rules import Evidence, merge_chapters, publication_verdict
from APIs.common.models import MediaType, ProviderInfo
from APIs.manga.leercapitulo.leercapitulo import LeerCapituloSingleton
from APIs.manga.manhwaweb.manhwaweb import ManhwaWebSingleton
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import Link
from dataPersistence.mangasPersistence import MangasPersistence, MangasPersistenceSingleton
from gui.components.page_pipeline import remove_stale_caches
from gui.manga.chapter_refresher import ChapterRefresher
from gui.manga.manga_catalog import MangaCatalog
from gui.manga.manga_home import MangaHomeView
from gui.manga.manga_source import MangaCatalogSource, MangaLibrarySource
from gui.manga.work_index import WorkIndex
from gui.media_mode import DestinationKey, MediaContext
from gui.sidebarButtons.favouriteAnimes.favouriteAnimes import FavouritesButton
from gui.sidebarButtons.finishedAnimes.finishedAnimes import FinishedAnimeButton
from gui.sidebarButtons.pendingAnimes.pendingAnimes import PendingAnimeButton
from gui.sidebarButtons.searchAnimes.searchAnimes import SearchButton
from gui.sidebarButtons.watchingAnimes.watchingAnimes import WatchingAnimeButton
from gui.theme import MANGA_ACCENT
from utils.covers import CoverStore


class MangaHub:
    """La biblioteca, los sitios y los servicios del manga, y sus seis vistas.

    El constructor no toca Tk y puede tardar: se llama desde un hilo. Todo lo demás se
    usa desde el de Tk.
    """

    def __init__(self, main_window):
        """Abre la biblioteca de manga, creándola si no existe, y registra los sitios.

        :param main_window: Hub de la aplicación.
        """
        self.main_window = main_window
        self.persistence: MangasPersistence = MangasPersistenceSingleton()
        self.persistence.start()

        self.provider_mgr: MangaProviderManager = MangaProviderManagerSingleton()
        # El orden de registro es el de preferencia: decide de qué sitio se lee un capítulo que está en varios.
        self.provider_mgr.register(LeerCapituloSingleton(), default=True)
        self.provider_mgr.register(ManhwaWebSingleton())
        for provider_id in self.provider_mgr.list_providers():
            self.provider_mgr.get(provider_id).restore_state(self.persistence.get_provider_state(provider_id))
        self.__pinned_provider_id: Optional[MangaProviderId] = self.__saved_provider_id()
        if self.__pinned_provider_id is not None:
            self.provider_mgr.set_default(self.__pinned_provider_id)

        self.covers: CoverStore = CoverStore()
        self.covers.purge()
        remove_stale_caches()

        self.__index: WorkIndex = WorkIndex([], {})
        self.library()
        self.catalog: MangaCatalog = MangaCatalog(self.post, self.provider_mgr, self.persistence, self.covers)
        self.refresher: ChapterRefresher = ChapterRefresher(self)
        self.library_source: MangaLibrarySource = MangaLibrarySource(self)
        self.catalog_source: MangaCatalogSource = MangaCatalogSource(self)
        self.__home: Optional[MangaHomeView] = None

    def build_context(self) -> MediaContext:
        """:return: El modo manga visto desde la barra lateral, con sus vistas recién creadas."""
        library, catalog = self.library_source, self.catalog_source
        self.__home = MangaHomeView(self)
        return MediaContext(
            media=MediaType.MANGA,
            destinations={
                DestinationKey.HOME:       self.__home,
                DestinationKey.FAVOURITES: FavouritesButton(self.main_window, library),
                DestinationKey.WATCHING:   WatchingAnimeButton(self.main_window, library),
                DestinationKey.PENDING:    PendingAnimeButton(self.main_window, library),
                DestinationKey.FINISHED:   FinishedAnimeButton(self.main_window, library),
                DestinationKey.SEARCH:     SearchButton(self.main_window, catalog),
            },
            # Salen de la última lectura de la biblioteca, que se renueva al entrar en cualquier vista.
            counters={
                DestinationKey.HOME:       lambda: len(self.catalog.feed().items) or None,
                DestinationKey.FAVOURITES: lambda: self.__index.counts()[LibraryStatus.FAVOURITE],
                DestinationKey.WATCHING:   lambda: self.__index.counts()[LibraryStatus.WATCHING],
                DestinationKey.PENDING:    lambda: self.__index.counts()[LibraryStatus.PENDING],
                DestinationKey.FINISHED:   lambda: self.__index.counts()[LibraryStatus.FINISHED],
            },
            provider_mgr=self.provider_mgr,
            list_providers=self.__home_providers,
            provider_label="PORTADA DESDE",
            on_provider_change=self.change_provider,
            on_toggle_pin=self.toggle_pinned_provider,
            is_pinned=self.is_provider_pinned,
            accent=MANGA_ACCENT
        )

    def post(self, callback: Callable[..., None], *args: Any) -> None:
        """Ejecuta algo en el hilo de Tk. Vale desde cualquier hilo; con la ventana ya cerrada, no hace nada."""
        try:
            self.main_window.after(0, callback, *args)
        except RuntimeError:
            pass

    def close(self) -> None:
        """Cierra la biblioteca de manga. Hay que llamarla al cerrar la ventana."""
        self.persistence.close()

    # ------------------------------------------------------------------
    # Biblioteca
    # ------------------------------------------------------------------
    def library(self) -> WorkIndex:
        """Lee la biblioteca entera, sin red.

        :return: Siempre el mismo objeto mientras no cambie nada. Si ha cambiado, los
            contadores de la barra se repintan solos.
        """
        records, links_by_work = self.persistence.get_all(), self.persistence.get_links_by_work()
        if records != self.__index.records or links_by_work != self.__index.links_by_work:
            counts_before, self.__index = self.__index.counts(), WorkIndex(records, links_by_work)
            if self.__index.counts() != counts_before:
                self.post(self.__repaint_counts)
        return self.__index

    @property
    def last_library(self) -> WorkIndex:
        """:return: La biblioteca tal y como estaba la última vez que se leyó, sin volver a leerla."""
        return self.__index

    def __repaint_counts(self) -> None:
        if self.main_window.current_media is MediaType.MANGA:
            self.main_window.refresh_sidebar_counts()

    def update_union(self, work_id: int) -> bool:
        """Rehace, con todos los vínculos de una obra, qué capítulos existen y si ha acabado, y lo guarda.

        :return: False si no se ha podido guardar.
        """
        record = self.persistence.get_work(work_id)
        if record is None:
            return False
        links = self.persistence.get_links(work_id)
        entries = merge_chapters({link.provider_id: link.info.chapters or [] for link in links}, record.main_provider_id)
        verdict = publication_verdict([self.__evidence(link) for link in links], [entry.key for entry in entries],
                                      record.publication)
        return self.persistence.save_union(work_id, entries, verdict)

    def __evidence(self, link: Link) -> Evidence:
        """:return: Lo que dice un sitio de si la obra ha acabado, sin aquello en lo que no es de fiar."""
        provider = self.provider_mgr.get(link.provider_id) if link.provider_id in self.provider_mgr.list_providers() else None
        dates = [chapter.published_at for chapter in link.info.chapters or [] if chapter.published_at]
        return Evidence(
            source=link.provider_id.value,
            status=link.info.declared_status if provider is not None and provider.DECLARES_STATUS else None,
            last_date=max(dates, default=None) if provider is not None and provider.DATES_ARE_REAL else None,
            checked_at=link.checked_at or date.min.isoformat()
        )

    # ------------------------------------------------------------------
    # Proveedor de la portada
    # ------------------------------------------------------------------
    def __home_providers(self) -> List[ProviderInfo]:
        """:return: Los sitios que pueden dar la portada, en orden de registro."""
        able = set(self.provider_mgr.providers_with(Capability.LATEST))
        return [info for info in self.provider_mgr.list_providers_info() if info.id in able]

    def __saved_provider_id(self) -> Optional[MangaProviderId]:
        """:return: El sitio que el usuario tiene fijado, o None si no hay o ya no se puede usar."""
        saved_value = self.main_window.user_persistence.get_default_manga_provider_id()
        provider_id = next((provider_id for provider_id in self.provider_mgr.providers_with(Capability.LATEST)
                            if provider_id.value == saved_value), None)
        if saved_value is not None and provider_id is None:
            print(f"El proveedor de manga fijado ({saved_value}) no es válido")
        return provider_id

    def is_provider_pinned(self) -> bool:
        """:return: True si la portada sale del sitio que el usuario ha fijado."""
        return (self.__pinned_provider_id is not None
                and self.__pinned_provider_id is self.provider_mgr.get_default_provider_id())

    def change_provider(self, provider_name: str) -> None:
        """Cambia de dónde sale la portada, solo en esta sesión, y la enseña."""
        info = self.provider_mgr.get_provider_info_by_name(provider_name)
        if info is None or info.id is self.provider_mgr.get_default_provider_id():
            return
        self.provider_mgr.set_default(info.id)
        self.main_window.sidebar_frame.refresh_pin_button()
        self.main_window.navigate_to(DestinationKey.HOME)
        self.main_window.refresh_sidebar_counts()

    def toggle_pinned_provider(self) -> None:
        """Fija el sitio de la portada como predeterminado, o lo desfija."""
        current = self.provider_mgr.get_default_provider_id()
        pinned = None if self.is_provider_pinned() else current
        if not self.main_window.user_persistence.set_default_manga_provider_id(pinned.value if pinned is not None else None):
            messagebox.showwarning("Aviso!", "No se ha podido guardar la preferencia de proveedor.\n\n"
                                             "El proveedor seleccionado sigue en uso durante esta sesión.")
            return
        self.__pinned_provider_id = pinned
        self.main_window.sidebar_frame.refresh_pin_button()
