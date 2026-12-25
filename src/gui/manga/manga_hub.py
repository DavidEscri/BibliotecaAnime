__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_hub.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La puerta del modo manga: todo lo suyo se importa, se crea y se conecta desde aquí.

``MainWindow`` importa este módulo dentro de una función, en un hilo, la primera vez
que se entra en el modo. Es también el único que nombra sitios concretos.
"""

import threading
import weakref

from datetime import date
from tkinter import messagebox
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from APIs.common.manga_models import Capability, MangaFormat, MangaInfo, MangaProviderId
from APIs.common.manga_provider_mgr import MangaProviderManager, MangaProviderManagerSingleton
from APIs.common.manga_rules import ChapterEntry, Evidence, Match, Verdict, merge_chapters, publication_verdict
from APIs.common.models import AnimeInfo, AnimeProviderId, MediaType, ProviderInfo
from APIs.manga.animebbg.animebbg import AnimeBBGSingleton
from APIs.manga.heavenmanga.heavenmanga import HeavenMangaSingleton
from APIs.manga.inmanga.inmanga import InMangaSingleton
from APIs.manga.leercapitulo.leercapitulo import LeerCapituloSingleton
from APIs.manga.mangadex.mangadex import MangaDexSingleton
from APIs.manga.manhwaweb.manhwaweb import ManhwaWebSingleton
from APIs.metadata.anilist import AniListClient
from dataPersistence.chapter_set import ChapterSet
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import APP, Link, MangaRecord
from dataPersistence.mangasPersistence import MangasPersistence, MangasPersistenceSingleton
from gui.components.page_pipeline import remove_stale_caches
from gui.components.counterpart_panel import CounterpartPanel
from gui.manga.adult_filter import AdultFilter
from gui.manga.bridge_sides import MangaSide
from gui.manga.chapter_refresher import ChapterRefresher
from gui.manga.manga_catalog import Feed, FeedStatus, MangaCatalog
from gui.manga.manga_home import MangaHomeView
from gui.manga.manga_source import MangaCatalogSource, MangaLibrarySource
from gui.manga.manga_window import MangaSheet
from gui.manga.media_bridge import AnimeRef, MediaBridge
from gui.manga.work import Work
from gui.manga.work_index import WorkIndex
from gui.media_mode import DestinationKey, MediaContext
from gui.sidebarButtons.favouriteAnimes.favouriteAnimes import FavouritesButton
from gui.sidebarButtons.finishedAnimes.finishedAnimes import FinishedAnimeButton
from gui.sidebarButtons.pendingAnimes.pendingAnimes import PendingAnimeButton
from gui.sidebarButtons.searchAnimes.searchAnimes import SearchButton
from gui.sidebarButtons.watchingAnimes.watchingAnimes import WatchingAnimeButton
from gui.sheet_history import SheetVisit
from gui.theme import MANGA_ACCENT
from utils.covers import CoverStore
from utils.threads import start_thread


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
        self.__remember_lock = threading.Lock()
        self.persistence: MangasPersistence = MangasPersistenceSingleton()
        self.persistence.start()

        self.provider_mgr: MangaProviderManager = MangaProviderManagerSingleton()
        # El orden de registro es el de preferencia: decide de qué sitio se lee un capítulo que está en varios.
        self.provider_mgr.register(LeerCapituloSingleton(), default=True)
        self.provider_mgr.register(ManhwaWebSingleton())
        self.provider_mgr.register(HeavenMangaSingleton())
        self.provider_mgr.register(MangaDexSingleton())
        self.provider_mgr.register(InMangaSingleton())
        self.provider_mgr.register(AnimeBBGSingleton())
        for provider_id in self.provider_mgr.list_providers():
            self.provider_mgr.get(provider_id).restore_state(self.persistence.get_provider_state(provider_id))
        self.__pinned_provider_id: Optional[MangaProviderId] = self.__saved_provider_id()
        if self.__pinned_provider_id is not None:
            self.provider_mgr.set_default(self.__pinned_provider_id)

        self.covers: CoverStore = CoverStore()
        self.covers.purge()
        remove_stale_caches()

        self.__index: WorkIndex = WorkIndex([], {})
        self.covers.rename_numbered((record.id, record.cover_name, record.created_at) for record in self.library().records)
        #: Tipo de obra elegido en «Te puede interesar», o None para todos. Vale para las demás fichas de la sesión.
        self.recommended_format: Optional[MangaFormat] = None
        self.catalog: MangaCatalog = MangaCatalog(self.post, self.provider_mgr, self.persistence, self.covers)
        #: Uno para todos: el límite de peticiones de AniList es de toda la aplicación.
        self.anilist: AniListClient = AniListClient()
        self.adult_filter: AdultFilter = AdultFilter(self.post, self.provider_mgr, self.catalog, self.anilist)
        self.adult_filter.subscribe(self.__repaint_counts)
        self.refresher: ChapterRefresher = ChapterRefresher(self)
        self.__sheet: Optional["weakref.ref[MangaSheet]"] = None
        self.refresher.subscribe(self.__on_work_refreshed)
        #: Obras que se dieron por terminadas y han vuelto, con el capítulo que ha salido.
        self.returned: Dict[int, str] = main_window.user_persistence.get_returned_manga()
        self.catalog.subscribe(self.__look_for_returned)
        #: True si se espera a una portada para saber a quién merece la pena preguntar.
        self.__is_waiting_to_check: bool = False
        self.catalog.subscribe(self.__on_feed)
        self.library_source: MangaLibrarySource = MangaLibrarySource(self)
        self.catalog_source: MangaCatalogSource = MangaCatalogSource(self)
        self.bridge: MediaBridge = MediaBridge(self)
        self.__home: Optional[MangaHomeView] = None

    def build_context(self) -> MediaContext:
        """:return: El modo manga visto desde la barra lateral, con sus vistas recién creadas."""
        library, catalog = self.library_source, self.catalog_source
        self.__home = MangaHomeView(self)
        return MediaContext(
            media=MediaType.MANGA,
            destinations={
                DestinationKey.START:      self.main_window.start_view,
                DestinationKey.HOME:       self.__home,
                DestinationKey.FAVOURITES: FavouritesButton(self.main_window, library),
                DestinationKey.WATCHING:   WatchingAnimeButton(self.main_window, library),
                DestinationKey.PENDING:    PendingAnimeButton(self.main_window, library),
                DestinationKey.FINISHED:   FinishedAnimeButton(self.main_window, library),
                DestinationKey.SEARCH:     SearchButton(self.main_window, catalog),
            },
            # Salen de la última lectura de la biblioteca, que se renueva al entrar en cualquier vista.
            counters={
                DestinationKey.HOME:       lambda: len(self.adult_filter.shown(self.catalog.feed().items)) or None,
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
        self.adult_filter.close()
        self.persistence.close()

    def remember(self, save: Callable[[], Any]) -> None:
        """Guarda una preferencia en un hilo: en un disco mecánico son más de 100 ms.

        :param save: Tiene que leer el valor al ejecutarse: tras dos seguidas, las dos guardan el último.
        """
        def _save() -> None:
            with self.__remember_lock:
                save()

        # Sin daemon: cerrar justo después de cambiarla no puede dejarla a medias.
        start_thread(_save, daemon=False)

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

    def check_news(self, retry: bool = False) -> None:
        """Comprueba si ha salido algo de lo que se lee y lo pendiente, mirando antes una portada.

        La portada cuesta una petición y dice qué no ha cambiado, que suele ser casi todo.

        :param retry: Pregunta también a los sitios que se habían dado por caídos.
        """
        if retry:
            self.refresher.forget_failures()
        followed = self.__followed()
        if not self.refresher.needs_check(followed):
            return
        provider_id = self.provider_mgr.get_default_provider_id()
        if self.catalog.feed().status is FeedStatus.LOADING and not self.catalog.is_unprepared(provider_id):
            self.__is_waiting_to_check = True
            self.catalog.load_feed()
        else:
            # Prepararse para dar la portada cuesta más que lo que ahorra.
            self.refresher.refresh(followed)

    def home_problem(self) -> Optional[str]:
        """:return: Que el sitio de la portada no contesta, en una frase. None si ha contestado, aunque sea con un error:
        entonces hay conexión, y a los demás se les puede preguntar.
        """
        feed = self.catalog.feed()
        if feed.status is not FeedStatus.FAILED or not feed.detail.startswith("no contesta"):
            return None
        return f"{self.provider_mgr.get_provider_name(feed.provider_id)} no contesta."

    def __on_feed(self, _feed: Feed) -> None:
        if self.__is_waiting_to_check:
            self.__is_waiting_to_check = False
            self.refresher.refresh(self.__followed())

    def __followed(self) -> List[int]:
        """:return: Las obras que se leen y las pendientes, en ese orden."""
        records = self.__index.records
        return [record.id for record in records if record.is_watching] + [record.id for record in records if record.is_pending]

    def update_union(self, work_id: int) -> bool:
        """Rehace, con todos los vínculos de una obra, qué capítulos existen y si ha acabado, y lo guarda.

        :return: False si no se ha podido guardar.
        """
        record = self.persistence.get_work(work_id)
        if record is None:
            return False
        entries, verdict = self.judge(self.persistence.get_links(work_id), record.main_provider_id, record.publication,
                                      self.anilist_vote(record))
        return self.persistence.save_union(work_id, entries, verdict)

    @staticmethod
    def anilist_vote(record: Optional[MangaRecord]) -> Optional[Evidence]:
        """:return: Lo que dice AniList de si una obra guardada ha acabado, o None si no se sabe."""
        if record is None or record.anilist_status is None:
            return None
        return Evidence("anilist", record.anilist_status, None, record.anilist_checked_at or date.min.isoformat())

    def judge(self, links: List[Link], main: MangaProviderId, previous: Optional[Verdict],
              vote: Optional[Evidence] = None) -> Tuple[List[ChapterEntry], Verdict]:
        """Junta lo que dan todos los sitios de una obra, esté guardada o no.

        :param main: El sitio que sirve su ficha.
        :param previous: Lo que se sabía de si había acabado.
        :param vote: Lo que dice AniList, que cuenta como un sitio más.
        :return: Una entrada por capítulo, y si ha acabado.
        """
        entries = merge_chapters({link.provider_id: link.info.chapters or [] for link in links}, main)
        keys = [entry.key for entry in entries]
        evidence = [self.__evidence(link, ChapterSet(keys).last_number()) for link in links]
        return entries, publication_verdict(evidence + ([vote] if vote is not None else []), keys, previous)

    def __evidence(self, link: Link, last_number: Optional[int]) -> Evidence:
        """Lo que dice un sitio de si la obra ha acabado, sin aquello en lo que no es de fiar.

        :param last_number: El último capítulo que tiene alguno. Que lleve meses sin publicar un sitio que se
            quedó por detrás solo dice que ese sitio la dejó.
        """
        provider = self.provider_mgr.get(link.provider_id) if link.provider_id in self.provider_mgr.list_providers() else None
        chapters = link.info.chapters or []
        dates = [chapter.published_at for chapter in chapters if chapter.published_at]
        is_up_to_date = ChapterSet(chapter.key for chapter in chapters).last_number() == last_number
        return Evidence(
            source=link.provider_id.value,
            status=link.info.declared_status if provider is not None and provider.DECLARES_STATUS else None,
            last_date=max(dates, default=None) if provider is not None and provider.DATES_ARE_REAL and is_up_to_date else None,
            checked_at=link.checked_at or date.min.isoformat()
        )

    # ------------------------------------------------------------------
    # Ficha
    # ------------------------------------------------------------------
    def open_work(self, work_id: int, chapter: Optional[str] = None, ascending: bool = False,
                  history: Sequence[SheetVisit] = (), read: bool = False, tab: Optional[str] = None) -> bool:
        """Abre la ficha de una obra de la biblioteca, con lo guardado: sin red también.

        :param chapter: Clave del capítulo que tiene que quedar a la vista.
        :param ascending: Empieza la lista por el primer capítulo.
        :param history: Fichas de las que se viene, para «← Volver a …».
        :param read: Abre además ese capítulo en el lector, por donde se dejó.
        :param tab: Pestaña que se abre, si no es la de capítulos.
        :return: False si ya no está en la biblioteca.
        """
        record = self.library().get(work_id)
        if record is None:
            print(f"La obra {work_id} ya no está en la biblioteca")
            return False
        self.__show_sheet(Work(self, record=record), chapter, read, ascending, history, tab)
        return True

    def open_found(self, infos: Sequence[MangaInfo], chapter: Optional[str] = None, read: bool = False,
                   history: Sequence[SheetVisit] = (), tab: Optional[str] = None) -> None:
        """Abre la ficha de una obra que ha dado un sitio. Si ya está en la biblioteca, abre su fila.

        :param infos: La obra en uno o varios sitios, la preferida delante.
        :param read: Abre además ese capítulo en el lector en cuanto se sepa quién lo tiene.
        """
        index = self.library()
        record = next((record for record, match in map(index.find, infos) if match is Match.SAME), None)
        self.__show_sheet(Work(self, infos, record), chapter, read, False, history, tab)

    def connect_manga_panel(self, panel: CounterpartPanel, anime_info: AnimeInfo, provider_id: AnimeProviderId,
                            history: Callable[[], List[SheetVisit]]) -> MangaSide:
        """Llena el panel «El manga» de la ficha de un anime con lo que se sepa.

        :param history: Devuelve las fichas a las que se podrá volver desde la del manga.
        :return: Lo que hay detrás del panel, por si hay que ponerse a buscar.
        """
        self.library()
        side = MangaSide(self, panel, AnimeRef.from_info(anime_info, provider_id), history)
        side.start()
        return side

    # ------------------------------------------------------------------
    # Obras que vuelven
    # ------------------------------------------------------------------
    def set_returned(self, work_id: int, key: Optional[str]) -> None:
        """Anota que una obra terminada ha vuelto con un capítulo, o con None, que ya no hay nada que contar."""
        if self.returned.get(work_id) == key:
            return
        self.returned = {**{each: chapter for each, chapter in self.returned.items() if each != work_id},
                         **({work_id: key} if key is not None else {})}
        self.remember(lambda: self.main_window.user_persistence.set_returned_manga(self.returned))

    def __look_for_returned(self, feed: Feed) -> None:
        """Mira en una portada, que ya está pagada, si ha seguido algo que la aplicación dio por terminado."""
        index = self.library()
        for info in feed.items:
            record, match = index.find(info)
            if match is not Match.SAME or not record.is_finished or record.finished_by != APP:
                continue
            newest = ChapterSet(chapter.key for chapter in info.latest_chapters or []).last_number()
            if newest is not None and newest > (record.chapters.last_number() or 0):
                self.refresher.check(record.id, info.provider_id)

    def set_sheet(self, sheet: MangaSheet) -> None:
        """Anota qué ficha hay abierta, para avisarla si el refresco cambia su obra. No la retiene: sus widgets se destruyen."""
        self.__sheet = weakref.ref(sheet)

    def __on_work_refreshed(self, work_id: int) -> None:
        sheet = self.__sheet() if self.__sheet is not None else None
        if sheet is not None and sheet.shows(work_id):
            sheet.reload()

    def __show_sheet(self, work: Work, chapter: Optional[str], read: bool, ascending: bool,
                     history: Sequence[SheetVisit], tab: Optional[str]) -> None:
        sheet = MangaSheet(self, work, chapter, read, ascending, history, tab)
        # after() y no una llamada directa: la ficha destruye o esconde el widget cuyo clic se está atendiendo.
        self.main_window.after(0, sheet.show)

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
