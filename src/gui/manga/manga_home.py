__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_home.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La portada del modo manga: por dónde ibas, y lo que han publicado hoy y ayer.

Lo de arriba sale de la biblioteca y está siempre, con red o sin ella. Lo de abajo es
la portada del sitio elegido: mientras llega se dice, y si falla, también, sin tocar lo
de arriba.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.manga_models import ChapterInfo, MangaInfo
from APIs.common.manga_rules import Match, chapter_order
from dataPersistence.manga_records import MangaRecord
from gui.components.continue_panel import ContinuePanel
from gui.components.empty_state import EmptyState, glyph as empty_glyph
from gui.components.release_section import ReleaseCard, ReleaseChapter, ReleaseSection
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem
from gui.manga.manga_catalog import Feed, FeedStatus, FoundWork
from gui.manga.manga_source import seal_of
from gui.manga.manga_texts import FORMAT_NAMES, ago_text, chapter_name, day_text
from gui.media_mode import DestinationKey
from gui.media_source import CatalogItem
from gui.theme import Metrics, Theme
from utils.buttons.utilsButtons import SidebarButton


@dataclass(frozen=True)
class _Day:
    """Las novedades de un día."""

    title: str
    date_text: str
    cards: Tuple[ReleaseCard, ...]


@dataclass(frozen=True)
class _HomeState:
    """Todo lo que pinta la portada, que es también su firma."""

    resume: Tuple[LibraryItem, ...]
    #: Cuántas obras hay en «Leyendo».
    reading: int
    provider_name: str
    status: FeedStatus
    detail: str
    first_time: bool
    days: Tuple[_Day, ...]


class MangaHomeView(SidebarButton):
    """«Nuevos capítulos»: la primera vista del modo manga."""

    #: Carátulas de cada día que se bajan antes de haber entrado: las filas que se ven, a tres por fila.
    FIRST_COVERS: int = 3 * ReleaseSection.ROWS

    def __init__(self, hub):
        """
        :param hub: MangaHub.
        """
        self.__hub = hub
        self.__library = hub.library_source
        self.__catalog = hub.catalog_source
        super().__init__(self.__catalog.texts.titles[DestinationKey.HOME], self.show_frame,
                         lambda size: self.__catalog.icon(DestinationKey.HOME, size))
        self.__page: Optional[ctk.CTkFrame] = None
        self.__painted: Optional[_HomeState] = None
        self.__panel: Optional[ContinuePanel] = None
        self.__feed_frame: Optional[ctk.CTkFrame] = None
        self.__sections: List[ReleaseSection] = []
        #: Las obras de las tarjetas, por ``key``: lo que hace falta para abrirlas y para su carátula.
        self.__infos: Dict[str, MangaInfo] = {}
        self.__records: Dict[str, Optional[MangaRecord]] = {}
        hub.catalog.subscribe(self.__on_feed)
        hub.adult_filter.subscribe(self.__on_hidden)
        self.__library.subscribe(self.__on_item_refreshed)

    def show_frame(self) -> None:
        """Enseña la portada con lo que haya y pide lo que falte."""
        state = self.__read_state()
        page = self.__hub.main_window.show_view(self, state)
        if page is not None:
            self.__build(page, state)
        else:
            for section in self.__sections:
                section.refresh_ages()
                section.refresh_hover()
        self.__hub.catalog.load_feed()
        self.__check_adults()
        if self.__hub.catalog.feed().status is not FeedStatus.LOADING:
            # Con la portada delante se sabe ya qué no ha cambiado; si está de camino, se espera a que llegue.
            self.__refresh_library()

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def __read_state(self) -> _HomeState:
        """Lee la biblioteca y la portada que haya. No sale a la red."""
        index = self.__hub.library()
        feed: Feed = self.__hub.catalog.feed()
        return _HomeState(
            resume=tuple(self.__library.recently_opened()),
            reading=sum(1 for record in index.records if record.is_watching),
            provider_name=self.__hub.provider_mgr.get_provider_name(feed.provider_id),
            status=feed.status,
            detail=feed.detail,
            first_time=feed.first_time,
            days=self.__read_days(feed)
        )

    def __read_days(self, feed: Feed) -> Tuple[_Day, ...]:
        """Reparte la portada en días: hoy, ayer y, si el sitio enseña más atrás, lo anterior.

        «Ayer» suma lo que pasó por la portada estos días y ya no sale en ella.
        """
        today = date.today()
        yesterday = today - timedelta(days=1)
        self.__infos, self.__records = {}, {}
        groups: Dict[str, List[ReleaseCard]] = {"Hoy": [], "Ayer": [], "Antes": []}
        shown = self.__hub.adult_filter.shown
        for info, is_listed in [(info, True) for info in shown(feed.items)] + [(info, False) for info in shown(feed.earlier)]:
            if not info.latest_chapters:
                continue
            published = info.latest_chapters[0].published_at
            title = ("Hoy" if published is not None and published >= today.isoformat()
                     else "Ayer" if published == yesterday.isoformat() else "Antes")
            if is_listed or title == "Ayer":
                groups[title].append(self.__card(info))
        dates = {"Hoy": day_text(today), "Ayer": day_text(yesterday), "Antes": ""}
        return tuple(_Day(title, dates[title], tuple(cards)) for title, cards in groups.items() if cards)

    def __card(self, info: MangaInfo) -> ReleaseCard:
        """Compone la tarjeta de una obra, con su estado si está en la biblioteca."""
        record, match = self.__hub.last_library.find(info)
        record = record if match is Match.SAME else None
        self.__infos[info.id], self.__records[info.id] = info, record
        seal = seal_of(record)
        kind = " · ".join(part for part in (
            "+18" if self.__hub.adult_filter.is_adult([info]) else "",
            FORMAT_NAMES.get(info.format or (record.format if record is not None else None), ""),
            self.__catalog.texts.statuses[seal].lower() if seal is not None else "") if part)
        return ReleaseCard(
            key=info.id, title=info.title, kind=kind,
            chapters=tuple(ReleaseChapter(chapter.key, chapter_name(chapter.key), chapter.published_at, chapter.released_at,
                                          self.__is_new(chapter, record)) for chapter in info.latest_chapters))

    @staticmethod
    def __is_new(chapter: ChapterInfo, record: Optional[MangaRecord]) -> Optional[bool]:
        """:return: False si está leído, True si viene después de lo que llevas leído y None si no se puede decir."""
        if record is None:
            return None
        if chapter.key in record.read:
            return False
        last_read = record.read.last_key()
        return True if last_read is not None and chapter_order(chapter.key) > chapter_order(last_read) else None

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build(self, page: ctk.CTkFrame, state: _HomeState) -> None:
        self.__page = page
        self.__painted = state
        self.__panel = None
        if state.resume:
            self.__build_panel(state)
        else:
            ViewHeader(page, self.__catalog.texts.titles[DestinationKey.HOME],
                       f"Lo que han publicado hoy y ayer · {state.provider_name}").grid(row=0, column=0, sticky="ew")
        self.__build_feed(state)

    def __content_width(self) -> int:
        """:return: Ancho útil de la página, a escala 1."""
        width = self.__page.winfo_width()
        available = Metrics.to_logical(self.__page, width) if width > 1 else Metrics.WINDOW_W - Metrics.SIDEBAR_W
        return available - 2 * Metrics.CONTENT_PAD_X

    def __build_panel(self, state: _HomeState) -> None:
        self.__panel = ContinuePanel(
            self.__page, state.resume, self.__library.accent, self.__content_width(),
            on_continue=lambda key: self.__library.open(key, at_next=True),
            on_open=self.__library.open,
            see_all_text=f"Ver los {state.reading} que lees" if state.reading > 1 else None,
            on_see_all=lambda: self.__hub.main_window.navigate_to(DestinationKey.WATCHING)
        )
        self.__panel.grid(row=0, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(24, 0))

    def __build_feed(self, state: _HomeState) -> None:
        """Pinta lo de abajo: los días, que se están pidiendo o por qué no están."""
        if self.__feed_frame is not None and self.__feed_frame.winfo_exists():
            self.__feed_frame.destroy()
        self.__sections = []
        self.__feed_frame = ctk.CTkFrame(self.__page, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__feed_frame.grid(row=1, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X,
                               pady=(26 if state.resume else 6, 28))
        self.__feed_frame.grid_columnconfigure(0, weight=1)

        if state.status is FeedStatus.LOADING:
            hint = None
            if state.first_time:
                wait = f"La primera vez tarda {self.__hub.catalog.first_wait_text()}"
                hint = (f"{wait}." if self.__hub.provider_mgr.includes_adults else
                        f"{wait}: {state.provider_name} no dice en su portada qué es para adultos, y hay que apartarlo antes.")
            EmptyState(self.__feed_frame, f"Pidiendo los últimos capítulos a {state.provider_name}…", hint=hint
                       ).grid(row=0, column=0, pady=(60, 60))
            return
        if state.status is FeedStatus.FAILED:
            self.__build_failure(state)
            return
        width = self.__content_width()
        for row, day in enumerate(state.days):
            section = ReleaseSection(
                self.__feed_frame, day.title, day.date_text, day.cards,
                ago=lambda chapter, now: ago_text(chapter.published_at, chapter.released_at, now),
                on_open=self.__open_work, on_chapter=self.__open_chapter,
                load_cover=self.__load_cover, on_missing=self.__download_covers, width=width)
            section.grid(row=row, column=0, sticky="ew", pady=(0 if row == 0 else 26, 0))
            self.__sections.append(section)

    def __build_failure(self, state: _HomeState) -> None:
        texts = self.__catalog.texts.empty[DestinationKey.HOME]
        no_answer = state.detail.startswith("no contesta")
        box = ctk.CTkFrame(self.__feed_frame, width=1, height=1, corner_radius=Metrics.RADIUS_CARD, border_width=1,
                           border_color=Theme.LINE, fg_color=Theme.TRANSPARENT)
        box.grid(row=0, column=0, sticky="ew")
        box.grid_columnconfigure(0, weight=1)
        reason = "" if no_answer else f"{state.provider_name} {state.detail.split(' (')[0]}. "
        mine = texts.hint if state.resume else "Tu biblioteca sigue en la barra."
        EmptyState(
            box,
            f"No hay conexión con {state.provider_name}" if no_answer else texts.message,
            icon=empty_glyph("offline"),
            hint=f"{reason}{mine}",
            action_text=texts.action,
            on_action=self.__retry,
            accent=self.__catalog.accent
        ).grid(row=0, column=0, padx=20, pady=100)

    # ------------------------------------------------------------------
    # Lo que llega después
    # ------------------------------------------------------------------
    def __is_on_screen(self) -> bool:
        return self.__painted is not None and self.__hub.main_window.is_view_shown(self)

    def __repaint(self) -> None:
        """Vuelve a leer y repinta solo la mitad que haya cambiado, sin mover la vista."""
        state, previous = self.__read_state(), self.__painted
        if state == previous:
            return
        self.__painted = state
        self.__hub.main_window.keep_view_signature(self, state)
        if bool(state.resume) != bool(previous.resume):
            for widget in self.__page.winfo_children():
                widget.destroy()
            self.__build(self.__page, state)
            return
        if (state.resume, state.reading) != (previous.resume, previous.reading) and self.__panel is not None:
            self.__panel.destroy()
            self.__build_panel(state)
        if (state.status, state.days, state.provider_name) != (previous.status, previous.days, previous.provider_name):
            self.__build_feed(state)

    def __on_feed(self, feed: Feed) -> None:
        self.__hub.main_window.refresh_sidebar_counts()
        if feed.provider_id is not self.__hub.provider_mgr.get_default_provider_id():
            return
        if self.__is_on_screen():
            self.__repaint()
            self.__refresh_library()
        elif self.__painted is None:
            # Se ha adelantado: que al entrar por primera vez estén también las carátulas que se ven sin bajar.
            self.__download_covers([card.key for day in self.__read_state().days for card in day.cards[:self.FIRST_COVERS]])

    def __check_adults(self) -> None:
        """Pide que se averigüe qué obras de la portada no hay que enseñar."""
        feed = self.__hub.catalog.feed()
        if feed.status is FeedStatus.READY:
            self.__hub.adult_filter.check([*feed.items, *feed.earlier])

    def __on_hidden(self) -> None:
        if self.__is_on_screen():
            self.__repaint()

    def __on_item_refreshed(self, _item: LibraryItem) -> None:
        if self.__is_on_screen():
            self.__repaint()

    def __retry(self) -> None:
        self.__catalog.reload_home()
        self.__repaint()

    def __refresh_library(self) -> None:
        """Pide que se compruebe lo que sigues y lo pendiente, empezando por lo que se ve."""
        records = self.__hub.last_library.records
        shown = [int(item.key) for item in self.__painted.resume]
        reading = [record.id for record in records if record.is_watching and record.id not in shown]
        pending = [record.id for record in records if record.is_pending and record.id not in shown]
        self.__hub.refresher.refresh([*shown, *reading, *pending])

    # ------------------------------------------------------------------
    # Tarjetas
    # ------------------------------------------------------------------
    def __load_cover(self, key: str) -> Optional[Image.Image]:
        """:return: La carátula de una obra si ya está en disco, o None."""
        path = self.__catalog.cover_of([self.__infos[key]], self.__records[key])
        if path is None:
            return None
        try:
            with Image.open(path) as cover:
                cover.load()
        except OSError:
            return None
        self.__hub.covers.touch([path])
        return cover

    def __download_covers(self, keys: List[str]) -> None:
        self.__catalog.load_covers([CatalogItem(key, "", payload=FoundWork((self.__infos[key],))) for key in keys],
                                   self.__on_cover)

    def __on_cover(self, key: str, cover: Image.Image) -> None:
        for section in self.__sections:
            if section.winfo_exists() and section.has_card(key):
                section.set_cover(key, cover)

    def __open_work(self, key: str) -> None:
        record = self.__records[key]
        if record is not None:
            self.__library.open(str(record.id))
        else:
            self.__catalog.open(CatalogItem(key, "", payload=FoundWork((self.__infos[key],))))

    def __open_chapter(self, key: str, chapter_key: str) -> None:
        self.__catalog.open_chapter(self.__infos[key], chapter_key)
