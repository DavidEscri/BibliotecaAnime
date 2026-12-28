__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_window.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La ficha de un manga, hermana de la del anime: las mismas piezas y en el mismo sitio.

Solo pinta y traduce clics. Quién es la obra, si está en la biblioteca y qué capítulos tiene
lo sabe ``Work``; leer es cosa de ``ReaderHost``.
"""

import webbrowser

from dataclasses import replace
from datetime import date, datetime, timedelta
from tkinter import messagebox
from typing import Dict, List, Optional, Sequence, Set, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.manga_models import (Capability, MangaFormat, MangaGenre, MangaInfo, MangaOrder, MangaProviderId,
                                      PublicationStatus, RelatedManga)
from APIs.common.manga_provider_mgr import Outcome
from APIs.common.manga_rules import ChapterEntry, Match, chapter_key, chapter_order, counted_numbers, same_work
from APIs.common.models import MediaType
from APIs.common.provider_base import ProviderRegistry
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import MangaRecord
from gui.components.blurred_popup import BlurredPopup
from gui.components.chapter_list import ChapterList, ChapterRow, GapRow, Row
from gui.components.counterpart_panel import CounterpartPanel
from gui.components.empty_state import EmptyState
from gui.components.franchise_cards import RelatedCard, RelatedGrid
from gui.components.media_icons import cover_placeholder, media_icon
from gui.components.order_menu import OrderMenu
from gui.components.recommendations_tab import RECOMMENDATION_MENU_H, Exclusion, GenreOffer, RecommendationsTab, Search
from gui.components.seen_bar import SeenBar
from gui.components.sheet_flow import SheetFlow
from gui.components.sheet_header import SheetHeader
from gui.components.sheet_poster import SheetPoster
from gui.components.sheet_text import Details, SheetText
from gui.components.status_buttons import StatusButtons
from gui.components.tab_bar import TabBar
from gui.components.text_line import TextLine, TextPart
from gui.genre_offers import offer_from_site, offer_from_work
from gui.library_item import statuses_of
from gui.manga.bridge_sides import AnimeSide
from gui.manga.manga_catalog import FoundWork
from gui.manga.manga_source import seal_of
from gui.manga.manga_texts import (FORMAT_CHOICES, FORMAT_NAMES, PUBLICATION_NAMES, ago_text, chapter_name, chapter_number,
                                   chapters_text, gap_text, genre_name, group_name, other_titles, people_text, plural, position_text)
from gui.manga.media_bridge import MangaRef
from gui.manga.reader_host import ReaderHost
from gui.manga.site_list import SiteRow, open_site_list
from gui.manga.work import Work, WorkState
from gui.media_mode import MANGA_TITLES, DestinationKey
from gui.media_source import CatalogItem
from gui.sheet_history import SheetVisit
from gui.theme import MANGA_ACCENT, Metrics, Theme
from utils.utils import load_rounded_image

#: Ancho del bloque de la barra de leídos con su leyenda.
SEEN_W = 420
READ_BUTTON_H = 44
CONTROL_H = 32
SEARCH_W = 160
FORMAT_MENU_W = 120
TABS_PAD_TOP = 24
TABS_PAD_BOTTOM = 24
#: Espera antes de ir al capítulo por el que se abre la ficha: medir exige que Tk la haya colocado.
FOCUS_DELAY_MS = 50

TAB_CHAPTERS = "chapters"
TAB_RELATED = "related"
TAB_RECOMMENDATIONS = "recommendations"

#: Qué sección es cada estado, para decir dónde está una obra.
_SECTIONS = {LibraryStatus.FAVOURITE: DestinationKey.FAVOURITES, LibraryStatus.WATCHING: DestinationKey.WATCHING,
             LibraryStatus.PENDING: DestinationKey.PENDING, LibraryStatus.FINISHED: DestinationKey.FINISHED}

#: Un capítulo se llama nuevo si salió hace menos de estos días y es de los últimos…
_NEW_DAYS = 14
_NEW_ROWS = 3
#: …salvo que el sitio subiera ese día unos cuantos de golpe: entonces la fecha es la de la carga, no la suya.
_BULK_UPLOAD = 5


class MangaSheet:
    """Ficha de una obra. No es una ventana: reemplaza el contenido de ``main_window.content_frame``."""

    def __init__(self, hub, work: Work, chapter: Optional[str] = None, read: bool = False, ascending: bool = False,
                 history: Sequence[SheetVisit] = (), tab: Optional[str] = None):
        """
        :param hub: MangaHub.
        :param work: La obra, con su fila si está en la biblioteca.
        :param chapter: Clave del capítulo que tiene que quedar a la vista.
        :param read: Abre además ese capítulo en el lector.
        :param ascending: Empieza la lista por el primer capítulo.
        :param history: Fichas de las que se viene, la última al final.
        :param tab: Pestaña con la que se abre, si no es la de capítulos.
        """
        self.__hub = hub
        self.__window = hub.main_window
        self.__work = work
        self.__texts = hub.library_source.texts
        self.__history = list(history)
        #: Capítulo por el que se abre, hasta que se llega a él, y si además se lee.
        self.__focus_key, self.__read_focus = chapter, read
        self.__force_ascending = ascending
        self.__first_tab = tab
        self.__is_descending = True

        self.__is_painted_ready = False
        self.__is_painted_empty = False
        #: Lo que decía __header_state() al pintar la cabecera.
        self.__painted_state: tuple = ()
        self.__is_seen_noted = False
        self.__reader: Optional[ReaderHost] = None
        #: Si hay que rehacerla al salir del lector.
        self.__is_outdated = False
        #: Capítulo por el que se entró en el lector.
        self.__opened_key: Optional[str] = None
        self.__who_line: Optional[TextLine] = None
        self.__sites_button: Optional[ctk.CTkButton] = None
        self.__site_list: Optional[BlurredPopup] = None
        #: Lo que hay detrás del panel «El anime». Cambia con la cabecera.
        self.__anime_side: Optional[AnimeSide] = None
        #: Tarjeta de cada obra relacionada, por la clave con la que se pide su carátula.
        self.__related_cards: Dict[str, RelatedCard] = {}
        self.__text: Optional[SheetText] = None
        self.__flow: Optional[SheetFlow] = None
        self.__seen_bar: Optional[SeenBar] = None
        self.__read_button: Optional[ctk.CTkButton] = None
        self.__note: Optional[ctk.CTkFrame] = None
        #: Lo que dice la nota que hay debajo del botón, para no rehacerla si sigue igual.
        self.__note_state: Optional[tuple] = None
        self.__status_buttons: Optional[StatusButtons] = None
        self.__tabs: Optional[TabBar] = None
        self.__is_building_tabs = False
        self.__chapters: Optional[ChapterList] = None
        self.__sort_button: Optional[ctk.CTkButton] = None
        self.__search_entry: Optional[ctk.CTkEntry] = None

    # ------------------------------------------------------------------
    # Entrada
    # ------------------------------------------------------------------
    def show(self) -> None:
        """Pinta la ficha con lo que se sepa y pide lo que falte."""
        if self.__window.current_media is not MediaType.MANGA:
            return
        self.__choose_order()
        self.__build()
        self.__hub.set_sheet(self)
        self.__work.load(self.__on_work_changed)
        # Tras empezar a preguntar, para que los huecos digan que se están buscando.
        self.__refresh()
        if self.__work.state is WorkState.READY:
            self.__window.after(FOCUS_DELAY_MS, self.__go_to_focus)

    def is_on_screen(self) -> bool:
        """:return: True si sigue siendo la ficha abierta, aunque el lector la tape."""
        return self.__tabs is not None and bool(self.__tabs.winfo_exists())

    def shows(self, work_id: int) -> bool:
        """:return: True si es la de esa obra de la biblioteca."""
        return self.__work.record is not None and self.__work.record.id == work_id

    def reload(self) -> None:
        """La biblioteca ha cambiado por detrás: vuelve a leer la obra y repinta lo que haga falta."""
        if self.is_on_screen():
            self.__work.reload()
            if self.__is_painted_ready and self.__header_state() != self.__painted_state:
                self.__rebuild_header()
            self.__refresh()

    @property
    def is_adult(self) -> bool:
        """:return: True si es la de una obra para adultos."""
        return self.__work.is_adult

    def on_adults_changed(self) -> None:
        """Ha cambiado si se enseña el contenido para adultos: rehace la ficha, que puede llevarlo en sus pestañas.

        Con el lector delante se espera a que se cierre.
        """
        if self.__reader is not None:
            self.__is_outdated = True
        elif self.is_on_screen():
            self.__visit(keep_tab=True).reopen(self.__history)

    def __choose_order(self) -> None:
        """De mayor a menor, salvo que se esté leyendo y toque seguir por la primera mitad."""
        work, is_early = self.__work, False
        upcoming = work.next_chapter()
        if upcoming is not None and (work.read_count or work.position(upcoming) is not None):
            # Se cuentan números y no filas: hay obras con el doble de partes que de capítulos.
            before = counted_numbers(entry.key for entry in work.entries if chapter_order(entry.key) < chapter_order(upcoming))
            is_early = len(before) < work.total_count / 2
        self.__is_descending = not (self.__force_ascending or is_early)

    def __on_work_changed(self) -> None:
        """Ha contestado un sitio, o ha dejado de hacerlo."""
        if not self.is_on_screen():
            return
        is_ready = self.__work.state is WorkState.READY
        is_empty = is_ready and not self.__work.entries
        if is_ready is not self.__is_painted_ready or is_empty is not self.__is_painted_empty or not is_ready:
            # Lo que había era la espera, o un fallo: ahora se sabe quién es la obra.
            self.__choose_order()
            self.__rebuild()
            if is_ready:
                self.__window.after(FOCUS_DELAY_MS, self.__go_to_focus)
        elif self.__header_state() != self.__painted_state:
            self.__rebuild_header()
        self.__refresh()

    def __header_state(self) -> tuple:
        """:return: Lo que otro sitio puede traer después, y obliga a rehacer la cabecera: sinopsis, géneros, si hay carátula y si lleva
        la señal «+18»."""
        info, infos = self.__work.info, self.__work.full_infos()
        has_cover = (self.__hub.catalog_source.cover_of(infos, self.__work.record) is not None
                     or any(one.cover_url for one in (info, *infos)))
        return info.synopsis, tuple(info.genres or ()), has_cover, self.__hub.is_marked_adult(infos, self.__work.record)

    def __rebuild_header(self) -> None:
        """Rehace solo la cabecera: la lista de capítulos se queda como está."""
        for widget in self.__sheet_widgets():
            if widget is not self.__tabs:
                widget.destroy()
        self.__build_header(self.__window.content_frame)
        self.__add_recommendations_tab()

    def __rebuild(self) -> None:
        """Vuelve a pintar la ficha entera, sin cerrar el lector si está abierto."""
        for widget in self.__sheet_widgets():
            widget.destroy()
        self.__build(clear=False)

    def __sheet_widgets(self) -> list:
        return [widget for widget in self.__window.content_frame.winfo_children() if widget.winfo_manager()]

    # ------------------------------------------------------------------
    # Cabecera
    # ------------------------------------------------------------------
    def __build(self, clear: bool = True) -> None:
        content = self.__window.content_frame
        if clear:
            self.__window.clear_frame()
            # Se hereda el desplazamiento de lo que había: si la ficha es más corta, saldría en blanco.
            content._parent_canvas.yview_moveto(0)
        self.__is_painted_ready = self.__work.state is WorkState.READY
        self.__is_painted_empty = self.__is_painted_ready and not self.__work.entries
        self.__build_header(content)
        self.__build_tabs(content)

    def __build_header(self, content: ctk.CTkFrame) -> None:
        work, info = self.__work, self.__work.info
        self.__painted_state = self.__header_state()
        header = SheetHeader(content, self.__history, with_side=True, accent=MANGA_ACCENT)
        self.__flow = header.flow
        poster = self.__build_cover(header.frame)
        column = header.info

        who = ctk.CTkFrame(column, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        who.grid(row=0, column=0, sticky="w")
        font = Theme.font(*Theme.T_SUB)
        self.__who_line = TextLine(who, [TextPart("Proveedor:", font, Theme.TXT_3),
                                         TextPart(self.__site_name(), Theme.font(Theme.T_SUB[0], True), Theme.TXT, 5),
                                         TextPart("", font, Theme.TXT_3, 4)])
        self.__who_line.grid(row=0, column=0)
        self.__sites_button = ctk.CTkButton(
            who, text="", width=1, height=24, corner_radius=Metrics.RADIUS_CONTROL, font=Theme.font(Theme.T_SUB[0], True),
            fg_color=Theme.TRANSPARENT, hover_color=MANGA_ACCENT.soft, text_color=MANGA_ACCENT.base, command=self.__open_sites)

        in_spanish = [link.info.title for link in work.links.values()]
        self.__text = SheetText(
            header.flow, column, 1, info.title, info.synopsis, self.__no_synopsis_text(), [genre_name(genre) for genre in info.genres or []],
            subtitle=other_titles(info, in_spanish), details=self.__details())
        if not self.__is_painted_ready:
            header.finish()
            return
        self.__anime_side = AnimeSide(self.__hub, CounterpartPanel(header, MediaType.ANIME), self.__manga_ref,
                                      lambda: [*self.__history, self.__visit(keep_tab=True)])
        self.__anime_side.start()

        self.__seen_bar = SeenBar(column, SEEN_W, MANGA_ACCENT, Metrics.SHEET_CAPTION_H)
        self.__seen_bar.grid(row=7, column=0, sticky="w", pady=(21, 0))
        self.__read_button = ctk.CTkButton(
            column, text="", width=1, height=READ_BUTTON_H, corner_radius=Metrics.STATUS_BUTTON_RADIUS,
            font=Theme.font(14, True), image=media_icon("book", 17, MANGA_ACCENT.ink), compound="left",
            fg_color=MANGA_ACCENT.base, hover_color=MANGA_ACCENT.base, text_color=MANGA_ACCENT.ink, command=self.__read_next)
        self.__note, self.__note_state = None, None
        sections = {status: self.__texts.titles[section] for status, section in _SECTIONS.items()}
        self.__status_buttons = StatusButtons(poster, self.__toggle_status, sections, work.statuses, self.__texts.statuses,
                                              MediaType.MANGA, MANGA_ACCENT)
        self.__refresh_header()
        header.finish()

    def __manga_ref(self) -> MangaRef:
        """:return: Quién es esta obra, para buscar su anime."""
        work = self.__work
        infos = work.full_infos()
        # Delante, la del sitio que sirve la ficha: es la que le da el nombre si no hay otro identificador.
        infos.sort(key=lambda info: info.provider_id is not work.main_provider_id)
        return MangaRef(work.info.title, tuple(infos), work.record.id if work.record is not None else None,
                        work.info.external_ids.anilist or next((info.external_ids.anilist for info in infos if info.external_ids.anilist), None))

    def __build_cover(self, parent: ctk.CTkFrame) -> SheetPoster:
        """La carátula: la de la biblioteca, la del catálogo o, si no se ha bajado nunca, la que llegue."""
        work, covers, catalog = self.__work, self.__hub.covers, self.__hub.catalog
        infos = work.full_infos()
        is_adult = self.__hub.is_marked_adult(infos, work.record)
        path = self.__hub.catalog_source.cover_of(infos, work.record)
        if path is not None:
            covers.touch([path])
            poster = SheetPoster(parent, load_rounded_image(path, Metrics.SHEET_POSTER, Metrics.RADIUS_SHEET_POSTER), is_adult=is_adult)
            poster.grid(row=0, column=0, sticky="nw")
            return poster
        source = next((info for info in [work.info, *infos] if info.cover_url and info.provider_id is not None), None)
        target = covers.library_path(work.record.cover_name) if work.record is not None else None

        def _load() -> Optional[Image.Image]:
            request = catalog.cover_request(None, source, target)
            if not covers.get(request):
                return None
            with Image.open(request.path) as cover:
                cover.load()
            return cover

        poster = SheetPoster(parent, cover_placeholder(Metrics.SHEET_POSTER, Metrics.RADIUS_SHEET_POSTER),
                             _load if source is not None and self.__is_painted_ready else None, is_adult)
        poster.grid(row=0, column=0, sticky="nw")
        return poster

    def __site_name(self) -> str:
        provider_id = self.__work.main_provider_id
        return self.__hub.provider_mgr.get_provider_name(provider_id) if provider_id is not None else "—"

    def __no_synopsis_text(self) -> str:
        if self.__work.state is WorkState.LOADING:
            return f"Pidiendo la ficha a {self.__site_name()}…"
        return f"{self.__site_name()} no trae sinopsis de esta obra." if self.__work.state is WorkState.READY else ""

    def __details(self) -> Details:
        """:return: «Manga · Natsu Hyuuga y Nekokurage · **En curso** · 89 capítulos»."""
        work, info = self.__work, self.__work.info
        before = " · ".join(part for part in (FORMAT_NAMES.get(info.format, ""), people_text(info.authors, info.artists)) if part)
        if work.state is not WorkState.READY:
            return before, "", ""
        status = PUBLICATION_NAMES.get(work.publication.status, "")
        after = chapters_text(work.total_count)
        if not status:
            # Que un solo sitio la dé por acabada no basta para afirmarlo.
            after = f"estado sin confirmar · {after}"
        return (f"{before} ·" if before else "", f"{status[:1].upper()}{status[1:]}", f" · {after}" if status else after)

    # ------------------------------------------------------------------
    # Lo que cambia sin rehacer la ficha
    # ------------------------------------------------------------------
    def __refresh(self) -> None:
        """Pone al día todo lo que depende de los capítulos y de la biblioteca."""
        if not self.is_on_screen() or not self.__is_painted_ready or self.__work.state is not WorkState.READY:
            return
        self.__refresh_header()
        self.__tabs.set_count(TAB_CHAPTERS, self.__work.total_count)
        self.__add_related_tab()
        if self.__chapters is not None:
            self.__chapters.set_rows(self.__rows())
        if not self.__work.waiting and not self.__is_seen_noted:
            # Con la ficha ya pintada: guardar espera al disco.
            self.__is_seen_noted = True
            self.__window.after(FOCUS_DELAY_MS * 4, self.__work.mark_seen)

    def __refresh_header(self) -> None:
        work = self.__work
        self.__who_line.set_texts("Proveedor:", self.__site_name(), f"· {'En tu biblioteca' if work.statuses else 'Sin guardar'} ·")
        self.__sites_button.configure(text=f"En {plural(len(work.links), 'sitio', 'sitios')} ›")
        self.__sites_button.grid(row=0, column=1, padx=(2, 0))
        self.__text.set_details(self.__details())
        done, total = work.read_count, work.total_count
        upcoming = work.next_chapter() if total else None
        caption = f"{done} de {total} leídos"
        if total and upcoming is None:
            caption += " · leído entero" if work.publication.status is PublicationStatus.FINISHED else " · estás al día"
        self.__seen_bar.show(done, total, caption)
        if upcoming is None or not (done or work.position(upcoming) is not None):
            # Sin empezar no hace falta: para eso está la lista, justo debajo.
            self.__read_button.grid_remove()
        else:
            self.__read_button.configure(text=f"  {self.__read_text(upcoming)}  ")
            if not self.__read_button.winfo_manager():
                # Solo al aparecer: volver a colocarlo le quitaría el sitio que le ha dado el reparto.
                self.__read_button.grid(row=8, column=0, sticky="w", pady=(21, 0))
        self.__status_buttons.show(work.statuses)
        self.__refresh_note()
        # El botón y la nota aparecen y desaparecen: lo de detrás puede cambiar de sitio.
        self.__flow.layout(measure=True)

    def __read_text(self, key: str) -> str:
        """:return: Lo que hace el botón grande: «Continuar por el 49 · 42 %»."""
        position = self.__work.position(key)
        if position is not None:
            where = (f"{round(position.ratio * 100)} %" if position.strips or not position.total_pages
                     else f"página {min(position.page + 1, position.total_pages)}")
            return f"Continuar por el {chapter_number(key)} · {where}"
        return f"Continuar por el {chapter_number(key)}"

    def __refresh_note(self) -> None:
        """La línea de debajo del botón: si puede ser una que ya tienes, o por qué sale en la portada sin haberla guardado."""
        work = self.__work
        record = work.record
        is_started = (record is not None and not work.statuses and record.last_read_at is not None and not record.resume_hidden
                      and work.next_chapter() is not None)
        state = (("doubt", work.doubt.id) if work.doubt is not None
                 else ("twin", work.twin.id) if work.twin is not None
                 else ("started", work.next_chapter()) if is_started else None)
        if state == self.__note_state:
            return
        self.__note_state = state
        if self.__note is not None:
            self.__note.destroy()
            self.__note = None
        if state is None:
            return
        self.__note = ctk.CTkFrame(self.__read_button.master, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__note.grid(row=9, column=0, sticky="w", pady=(12, 0))
        if state[0] == "doubt":
            self.__note_text(f"¿Es la misma que «{Theme.ellipsize(work.doubt.title, Theme.font(*Theme.T_UI), 300, 1)}»"
                             f"{self.__section_text(work.doubt)}?", Theme.WARN)
            self.__note_link("Sí, es la misma", lambda: self.__answer_doubt(True), 1)
            self.__note_link("No, es otra", lambda: self.__answer_doubt(False), 2)
        elif state[0] == "twin":
            self.__note_text(f"Es la misma obra que «{Theme.ellipsize(work.twin.title, Theme.font(*Theme.T_UI), 260, 1)}»"
                             f"{self.__section_text(work.twin)}.", Theme.WARN)
            self.__note_link("Juntarlas", lambda: self.__answer_twin(True), 1)
            self.__note_link("Dejarlas aparte", lambda: self.__answer_twin(False), 2)
        else:
            self.__note_text(f"Sale en la portada porque la has empezado. Al acabar el {chapter_number(state[1])} "
                             f"pasará a «Leyendo».", Theme.TXT_2)
            self.__note_link("Quitarla", self.__hide_from_resume, 1)

    def __note_text(self, text: str, color) -> None:
        ctk.CTkLabel(self.__note, text=text, font=Theme.font(*Theme.T_UI), text_color=color, height=24).grid(row=0, column=0)

    def __note_link(self, text: str, command, column: int) -> None:
        ctk.CTkButton(self.__note, text=text, width=1, height=24, corner_radius=Metrics.RADIUS_CONTROL,
                      font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.TRANSPARENT, hover_color=MANGA_ACCENT.soft,
                      text_color=MANGA_ACCENT.base, command=command).grid(row=0, column=column, padx=(8, 0))

    def __section_text(self, record: MangaRecord) -> str:
        """:return: «, que tienes en Favoritos y Leyendo», o que la has empezado si no está en ninguna sección."""
        statuses = statuses_of(record)
        names = [MANGA_TITLES[section] for status, section in _SECTIONS.items() if status in statuses]
        return f", que tienes en {' y '.join(names)}" if names else ", que has empezado"

    # ------------------------------------------------------------------
    # Biblioteca
    # ------------------------------------------------------------------
    def __ask_same(self, record: MangaRecord) -> Optional[bool]:
        """Pregunta antes de guardar una obra que se parece a otra que ya está."""
        return messagebox.askyesnocancel(
            "Puede que ya la tengas",
            f"«{self.__work.info.title}» se parece mucho a «{record.title}»{self.__section_text(record)}.\n\n"
            f"¿Es la misma?\n\n"
            f"Sí: se sigue con la que tienes, con lo que llevas leído.\n"
            f"No: se guarda aparte, y no se vuelve a preguntar.")

    def __toggle_status(self, status: LibraryStatus) -> None:
        self.__work.toggle_status(status, self.__ask_same)
        self.__refresh()

    def __answer_doubt(self, is_same: bool) -> None:
        # after() porque la nota que tiene el botón pulsado se destruye al contestar.
        self.__window.after(0, lambda: (self.__work.answer_doubt(is_same), self.__after_answer()))

    def __answer_twin(self, merge: bool) -> None:
        self.__window.after(0, lambda: (self.__work.answer_twin(merge), self.__after_answer()))

    def __after_answer(self) -> None:
        if self.is_on_screen():
            # Puede haber pasado a ser la fila guardada, con su título, su sinopsis y su carátula.
            self.__rebuild()
            self.__refresh()

    def __hide_from_resume(self) -> None:
        self.__window.after(0, lambda: (self.__work.hide_from_resume(), self.__refresh()))

    # ------------------------------------------------------------------
    # Pestañas
    # ------------------------------------------------------------------
    def __build_tabs(self, content: ctk.CTkFrame) -> None:
        """Capítulos siempre delante. «Te puede interesar» no pide nada hasta que se abre."""
        work = self.__work
        self.__chapters = None
        self.__related_cards = {}
        self.__is_building_tabs = True
        self.__tabs = TabBar(content, on_change=self.__on_tab, accent=MANGA_ACCENT)
        self.__tabs.grid(row=1, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(TABS_PAD_TOP, TABS_PAD_BOTTOM))
        self.__tabs.add_tab(TAB_CHAPTERS, "Capítulos", self.__build_chapters_tab,
                            count=work.total_count if self.__is_painted_ready else None)
        self.__add_recommendations_tab()
        self.__add_related_tab()
        if self.__first_tab is not None and self.__tabs.has_tab(self.__first_tab):
            self.__tabs.select(self.__first_tab)
            self.__first_tab = None
        self.__is_building_tabs = False
        self.__on_tab(self.__tabs.selected)

    def __add_recommendations_tab(self) -> None:
        """Añade la pestaña si se sabe de qué género es la obra y algún sitio filtra por él."""
        if self.__is_painted_ready and not self.__tabs.has_tab(TAB_RECOMMENDATIONS) and self.__recommendation_source() is not None:
            self.__tabs.add_tab(TAB_RECOMMENDATIONS, "Te puede interesar", self.__build_recommendations_tab)

    def __on_tab(self, key: str) -> None:
        # Unir los desplazamientos obliga a Tk a colocar la página entera: una vez, ya con todas las pestañas.
        if self.__chapters is None or self.__is_building_tabs:
            return
        if key == TAB_CHAPTERS:
            self.__chapters.activate()
        else:
            self.__chapters.deactivate()

    def __build_chapters_tab(self, body: ctk.CTkFrame, tools: ctk.CTkFrame) -> None:
        if not self.__is_painted_ready or self.__is_painted_empty:
            self.__build_no_chapters(body)
            return
        self.__sort_button = ctk.CTkButton(
            tools, text=self.__sort_text(), width=1, height=CONTROL_H, corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI), fg_color=Theme.CARD, hover_color=Theme.CARD_HOVER, text_color=Theme.TXT_2,
            border_width=1, border_color=Theme.LINE, command=self.__toggle_order)
        self.__sort_button.grid(row=0, column=0, sticky="e")
        self.__search_entry = ctk.CTkEntry(
            tools, placeholder_text="Ir al capítulo…", width=SEARCH_W, height=CONTROL_H, corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI), fg_color=Theme.CARD, border_width=1, border_color=Theme.LINE, text_color=Theme.TXT,
            placeholder_text_color=Theme.TXT_3)
        self.__search_entry.grid(row=0, column=1, sticky="e", padx=(9, 0))
        self.__search_entry.bind("<Return>", self.__search, add="+")

        width = self.__window.content_frame.winfo_width()
        available = Metrics.to_logical(body, width) if width > 1 else Metrics.WINDOW_W - Metrics.SIDEBAR_W
        self.__chapters = ChapterList(body, self.__window.content_frame, self.__tabs or body.master, self.__open_chapter,
                                      self.__toggle_read, available - 2 * Metrics.CONTENT_PAD_X, MANGA_ACCENT)
        self.__chapters.grid(row=0, column=0, sticky="ew")
        self.__chapters.set_rows(self.__rows())
        self.__chapters.focus_rows()

    def __build_no_chapters(self, body: ctk.CTkFrame) -> None:
        """Lo que ocupa el sitio de la lista: se está pidiendo, el sitio no contesta o no hay ninguno."""
        work, name = self.__work, self.__site_name()
        if work.state is WorkState.LOADING:
            EmptyState(body, f"Pidiendo los capítulos a {name}…").grid(row=0, column=0, pady=(50, 60))
            return
        if work.state is WorkState.FAILED:
            reasons = [f"{self.__hub.provider_mgr.get_provider_name(provider_id)} {answer.detail.split(' (')[0] or 'no la tiene'}."
                       for provider_id, answer in work.failures.items()]
            EmptyState(body, "No se ha podido abrir la ficha", hint=" ".join(reasons), action_text="Reintentar",
                       on_action=self.__retry, accent=MANGA_ACCENT).grid(row=0, column=0, pady=(40, 0))
        else:
            hint = "Lo estamos mirando en los demás sitios." if work.waiting else "Los demás sitios tampoco los tienen."
            EmptyState(body, f"{name} tiene la ficha, pero ningún capítulo", hint=hint).grid(row=0, column=0, pady=(40, 0))
        url = work.info.web_url
        if url:
            ctk.CTkButton(body, text=f"Ver la página en {name} ↗", width=1, height=CONTROL_H,
                          corner_radius=Metrics.RADIUS_CONTROL, font=Theme.font(*Theme.T_UI), fg_color=Theme.CARD,
                          hover_color=Theme.CARD_HOVER, text_color=Theme.TXT_2, border_width=1, border_color=Theme.LINE,
                          command=lambda: webbrowser.open(url)).grid(row=1, column=0, pady=(12, 40))

    def __retry(self) -> None:
        def _again() -> None:
            self.__work.load(self.__on_work_changed)
            self.__rebuild()

        self.__window.after(0, _again)

    # ------------------------------------------------------------------
    # Lista de capítulos
    # ------------------------------------------------------------------
    def __rows(self) -> List[Row]:
        """Traduce los capítulos a filas, con un aviso donde falte alguno."""
        work, moment = self.__work, datetime.now()
        upcoming, fresh = work.next_chapter(), self.__fresh_keys(moment.date())
        seen = chapter_order(work.seen_until) if work.seen_until else None
        rows: List[Row] = []
        season, expected = "", 1
        for entry in work.entries:
            # Los que no llevan número no dejan hueco; una temporada nueva vuelve a empezar por el 1.
            for this_season, number in counted_numbers([entry.key]):
                if this_season != season:
                    season, expected = this_season, 1
                if number > expected:
                    rows.append(GapRow(gap_text(expected, number - 1, work.missing_reason())))
                expected = max(expected, number + 1)
            is_read = entry.key in work.read
            is_new = not is_read and (entry.key in fresh or (seen is not None and seen < chapter_order(entry.key)
                                                             and not entry.key.startswith("x:")))
            note, is_strong = self.__row_note(entry, is_read, entry.key == upcoming, is_new, moment)
            rows.append(ChapterRow(entry.key, chapter_name(entry.key), note, is_strong, is_read))
        return rows[::-1] if self.__is_descending else rows

    def __row_note(self, entry: ChapterEntry, is_read: bool, is_next: bool, is_new: bool,
                   moment: datetime) -> Tuple[str, bool]:
        """:return: La línea de estado de un capítulo y si va destacada. Uno leído ya lo dice con el interruptor."""
        chapter, position = entry.versions[0], self.__work.position(entry.key)
        where = position_text(position) if position is not None else ""
        if is_next and (self.__work.read_count or where):
            state = " · ".join(part for part in ("Siguiente para ti", where) if part)
        elif where:
            state = f"{where[0].upper()}{where[1:]}"
        elif is_new:
            state = " · ".join(part for part in ("Nuevo", ago_text(chapter.published_at, chapter.released_at, moment)) if part)
        else:
            state = "" if is_read else "Sin leer"
        is_strong = bool(where) or is_new or state.startswith("Siguiente")

        elsewhere = chapter.provider_id is not self.__work.main_provider_id
        site = f"en {self.__hub.provider_mgr.get_provider_name(chapter.provider_id)}" if elsewhere else ""
        if site and not state:
            site = f"E{site[1:]}"
        official = "solo en la web oficial ↗" if chapter.external_url is not None else ""
        return " · ".join(part for part in (state, site, group_name(chapter.group), official) if part), is_strong

    def __fresh_keys(self, today: date) -> Set[str]:
        """:return: Los últimos capítulos, si acaban de salir."""
        oldest = (today - timedelta(days=_NEW_DAYS)).isoformat()
        uploaded: Dict[str, int] = {}
        for entry in self.__work.entries:
            day = entry.versions[0].published_at
            if day:
                uploaded[day] = uploaded.get(day, 0) + 1
        return {entry.key for entry in self.__work.entries[-_NEW_ROWS:]
                if (entry.versions[0].published_at or "") >= oldest and uploaded[entry.versions[0].published_at] < _BULK_UPLOAD}

    def __sort_text(self) -> str:
        return "Mayor a menor  ↓" if self.__is_descending else "Menor a mayor  ↑"

    def __toggle_order(self) -> None:
        self.__is_descending = not self.__is_descending
        self.__sort_button.configure(text=self.__sort_text())
        self.__chapters.set_rows(self.__rows(), to_top=True)

    def __search(self, _event=None) -> str:
        """«Ir al capítulo…»: lleva hasta él, o dice que no está."""
        text = self.__search_entry.get().strip()
        if not text:
            return "break"
        self.__chapters.hide_notice()
        if self.__chapters.show_key(chapter_key(text)):
            self.__chapters.focus_rows()
        else:
            self.__chapters.show_notice(f"No hay ningún capítulo {text}.")
        return "break"

    def __go_to_focus(self) -> None:
        """Deja a la vista el capítulo por el que se ha abierto la ficha y, si es lo que se quería, lo abre."""
        key, read = self.__focus_key, self.__read_focus
        if key is None or self.__chapters is None or not self.is_on_screen():
            return
        if self.__work.entry(key) is None:
            if not self.__work.waiting:
                self.__focus_key = None
                print(f"«{self.__work.info.title}» no tiene el capítulo {key}")
            else:
                # Puede que lo tenga uno de los sitios que faltan por contestar.
                self.__window.after(FOCUS_DELAY_MS * 4, self.__go_to_focus)
            return
        self.__focus_key = None
        self.__chapters.show_key(key)
        if read:
            self.__open_chapter(key)

    def __toggle_read(self, key: str, read: bool) -> None:
        """El interruptor de una fila: marcar llega hasta ahí, y se puede deshacer; desmarcar es solo ése."""
        changed = self.__work.set_read(key, read, self.__ask_same)
        self.__refresh()
        if changed is None or not self.is_on_screen():
            return
        self.__chapters.hide_notice()
        if read and len(changed) > 1:
            self.__chapters.show_notice(f"Marcados hasta el {chapter_number(key)}", "Deshacer", lambda: self.__undo_read(changed))

    def __undo_read(self, keys: List[str]) -> None:
        def _undo() -> None:
            self.__work.undo_read(keys)
            self.__chapters.hide_notice()
            self.__refresh()

        self.__window.after(0, _undo)

    # ------------------------------------------------------------------
    # Leer
    # ------------------------------------------------------------------
    def __read_next(self) -> None:
        key = self.__work.next_chapter()
        if key is not None:
            self.__open_chapter(key)

    def __open_chapter(self, key: str) -> None:
        entry = self.__work.entry(key)
        if entry is None or self.__reader is not None:
            return
        if self.__work.doubt is not None:
            # Antes de leer y no después: de la respuesta depende dónde se guarda por dónde vas.
            is_same = self.__ask_same(self.__work.doubt)
            if is_same is None:
                return
            self.__work.answer_doubt(is_same)
            self.__rebuild()
            self.__refresh()
        self.__chapters.show_key(key)
        self.__opened_key = key
        self.__reader = ReaderHost(self.__hub, self.__work, entry, self.__on_reader_closed)
        # after() porque el panel esconde la lista cuyo clic se está atendiendo.
        self.__window.after(0, self.__open_reader)

    def __open_reader(self) -> None:
        if self.is_on_screen():
            self.__reader.open()
        else:
            self.__reader = None

    def __on_reader_closed(self) -> None:
        reader, self.__reader = self.__reader, None
        if self.is_on_screen() and reader is not None:
            self.__window.after(0, self.__after_reading, reader.chapter_key, reader.told_finished)

    def __after_reading(self, key: str, told_finished: bool) -> None:
        """Vuelve del lector: la lista, por el último capítulo que se ha tenido abierto."""
        if not self.is_on_screen() or self.__chapters is None:
            return
        if self.__is_outdated:
            self.on_adults_changed()
            return
        self.reload()
        if key != self.__opened_key:
            self.__chapters.show_key(key)
        self.__chapters.focus_rows()
        if self.__work.auto_finished_from is not None and not told_finished:
            # Ha salido del lector sin llegar a ver la tarjeta que lo cuenta.
            self.__chapters.show_notice("La obra está acabada y la hemos pasado a «Finalizados».", "Deshacer", self.__undo_finish)

    def __undo_finish(self) -> None:
        self.__window.after(0, lambda: (self.__work.undo_auto_finish(), self.__chapters.hide_notice(), self.__refresh()))

    # ------------------------------------------------------------------
    # Dónde está
    # ------------------------------------------------------------------
    def __open_sites(self) -> None:
        # after() para que el botón se vea soltado en la foto que se difumina.
        self.__window.after(0, self.__show_sites)

    def __show_sites(self) -> None:
        if self.__site_list is not None or not self.is_on_screen():
            return
        popup = self.__site_list = open_site_list(self.__window, self.__site_rows(), self.__close_sites)
        popup.bind("<Escape>", lambda _event: self.__close_sites())
        popup.focus_set()

    def __close_sites(self, then=None) -> None:
        """Cierra la lista y, ya cerrada, hace lo que se haya pulsado en ella."""
        def _close() -> None:
            popup, self.__site_list = self.__site_list, None
            if popup is not None:
                popup.destroy()
            if self.__chapters is not None and self.is_on_screen():
                self.__chapters.focus_rows()
            if then is not None:
                then()
                self.__refresh()

        self.__window.after(0, _close)

    def __site_rows(self) -> List[SiteRow]:
        """:return: Qué tiene cada sitio, en el orden en que se prefieren."""
        work, manager, rows = self.__work, self.__hub.provider_mgr, []
        for provider_id in manager.list_providers():
            name, link = manager.get_provider_name(provider_id), work.links.get(provider_id)
            if link is not None:
                chapters = link.info.chapters or []
                total = len(counted_numbers(chapter.key for chapter in chapters))
                last = max((chapter.key for chapter in chapters if not chapter.key.startswith("x:")), key=chapter_order, default=None)
                detail = f"{chapters_text(total)}{f', hasta el {chapter_number(last)}' if last else ''}" if chapters else "Tiene la ficha, pero ningún capítulo"
                if chapters and all(chapter.external_url is not None for chapter in chapters):
                    detail += ", solo en la web oficial"
                is_main = provider_id is work.main_provider_id
                rows.append(SiteRow(
                    name, link.info.title, f"{detail}{' · sirve la ficha' if is_main else ''}",
                    action_text="" if is_main else "No es la misma",
                    action=None if is_main else lambda one=provider_id: self.__close_sites(lambda: work.separate(one))))
            elif provider_id in work.waiting:
                rows.append(SiteRow(name, "", "Preguntando…", False))
            elif work.rejected.get(provider_id):
                rows.append(SiteRow(name, "", "La separaste: no era la misma", False, "Volver a juntarla",
                                    lambda one=provider_id: self.__close_sites(lambda: work.rejoin(one))))
            elif provider_id in work.failures or manager.is_paused(provider_id):
                answer = work.failures.get(provider_id)
                detail = answer.detail.split(" (")[0] if answer is not None and answer.detail else "no contesta"
                rows.append(SiteRow(name, "", f"{detail[:1].upper()}{detail[1:]}", False))
            else:
                rows.append(SiteRow(name, "", "No la tiene", False))
        return rows

    # ------------------------------------------------------------------
    # Relacionados
    # ------------------------------------------------------------------
    def __add_related_tab(self) -> None:
        """Añade la pestaña en cuanto algún sitio dice qué obras tienen que ver con ésta. Si no hay ninguna, no sale."""
        if self.__is_painted_ready and self.__work.related and not self.__tabs.has_tab(TAB_RELATED):
            self.__tabs.add_tab(TAB_RELATED, "Relacionados", self.__build_related_tab, count=len(self.__work.related),
                                before=TAB_RECOMMENDATIONS)

    def __build_related_tab(self, body: ctk.CTkFrame, _tools: ctk.CTkFrame) -> None:
        """Una tarjeta por obra. Las carátulas son una petición, y se hace aquí: abrir la ficha no la paga."""
        related, index = self.__work.related, self.__hub.library()
        provider_id = related[0][0]
        grid = RelatedGrid(body)
        grid.grid(row=0, column=0, sticky="ew", pady=(4, 0))
        cards: List[RelatedCard] = []
        for provider_id, one in related:
            info = MangaInfo(one.id, one.title, "", year=one.year, provider_id=provider_id)
            record, match = index.find(info)
            status = seal_of(record) if match is Match.SAME else None
            card = RelatedCard(grid, one.title, one.relation, lambda found=info: self.__open_related(found), year=one.year,
                               status=status, status_text=self.__texts.statuses.get(status), accent=MANGA_ACCENT,
                               is_adult=self.__hub.is_marked_adult([replace(info, is_adult=one.is_adult)], record if status is not None else None))
            self.__related_cards[one.id] = card
            cards.append(card)
        width = self.__tabs.winfo_width()
        grid.set_cards(cards, Metrics.to_logical(self.__tabs, width) if width > 1
                       else Metrics.WINDOW_W - Metrics.SIDEBAR_W - 2 * Metrics.CONTENT_PAD_X)
        ctk.CTkLabel(body, text=f"Según {self.__hub.provider_mgr.get_provider_name(provider_id)}.", font=Theme.font(*Theme.T_META),
                     text_color=Theme.TXT_3, height=18).grid(row=1, column=0, sticky="w", pady=(12, 0))
        self.__hub.catalog.related_covers(provider_id, [one for _, one in related],
                                          lambda completed: self.__load_related_covers(provider_id, completed))

    def __load_related_covers(self, provider_id: MangaProviderId, related: List[RelatedManga]) -> None:
        if not self.is_on_screen():
            return
        items = [CatalogItem(one.id, one.title, payload=FoundWork((MangaInfo(one.id, one.title, "", one.cover_url, provider_id=provider_id),)))
                 for one in related]
        missing = []
        for item in items:
            path = self.__hub.catalog_source.cover_of(item.payload.infos, self.__record_of(item))
            if path is None:
                missing.append(item)
                continue
            with Image.open(path) as cover:
                cover.load()
            self.__on_related_cover(item.key, cover)
        self.__hub.catalog_source.load_covers(missing, self.__on_related_cover)

    def __on_related_cover(self, key: str, cover: Image.Image) -> None:
        card = self.__related_cards.get(key)
        if card is not None and card.winfo_exists():
            card.set_poster(cover)

    def __open_related(self, info: MangaInfo) -> None:
        self.__hub.open_found([info], history=[*self.__history, self.__visit()])

    # ------------------------------------------------------------------
    # Te puede interesar
    # ------------------------------------------------------------------
    def __recommendation_source(self) -> Optional[Tuple[MangaProviderId, GenreOffer]]:
        """De qué sitio salen las recomendaciones: del elegido, si da para ello, o del primero que sí.

        Da para ello el que filtra por género, sabe cuáles gustan más y tiene muchas obras. Si no hay
        ninguno, vale el que al menos filtre.

        :return: El sitio y los géneros de esta obra por los que filtra, o None si no filtra ninguno.
        """
        manager, values = self.__hub.provider_mgr, self.__work.info.genres or []
        chosen = manager.get_default_provider_id()
        sources = []
        # sorted() respeta el orden de registro: solo pasa delante el elegido.
        for provider_id in sorted(manager.list_providers(), key=lambda one: one is not chosen):
            can_combine = manager.get(provider_id).can_combine
            genres = sorted((genre for genre in MangaGenre if genre.value in values and can_combine([genre])),
                            key=lambda genre: values.index(genre.value))
            if genres:
                sources.append((provider_id, offer_from_site(genres, can_combine)))
        return next(((provider_id, offer) for provider_id, offer in sources
                     if manager.get(provider_id).LARGE_CATALOGUE
                     and Capability.ORDER_POPULARITY in manager.get(provider_id).CAPABILITIES), sources[0] if sources else None)

    def __build_recommendations_tab(self, body: ctk.CTkFrame, _tools: ctk.CTkFrame) -> None:
        (provider_id, offer), manager = self.__recommendation_source(), self.__hub.provider_mgr
        capabilities, can_combine = manager.get(provider_id).CAPABILITIES, manager.get(provider_id).can_combine
        order = MangaOrder.POPULARITY if Capability.ORDER_POPULARITY in capabilities else MangaOrder.RELEVANCE
        manga, bridge = self.__manga_ref(), self.__hub.bridge
        # Los que le pone cualquiera de sus sitios, y no solo el principal: hay quien da la mitad.
        site_genres = [genre for info in (self.__work.info, *self.__work.full_infos()) for genre in info.genres or []]

        def _search_for(work_format: Optional[MangaFormat]) -> Search:
            def _search(genres: Sequence[MangaGenre], page: int) -> Tuple[Optional[List[MangaInfo]], int]:
                answer = self.__hub.catalog.by_genres(provider_id, genres, order, page, work_format)
                if answer.ok:
                    return answer.value.items, page + 1 if answer.value.has_more else page
                return [] if answer.outcome is Outcome.EMPTY else None, page
            return _search

        def _noun(work_format: Optional[MangaFormat]) -> str:
            return f"{FORMAT_NAMES[work_format or MangaFormat.MANGA].lower()}s"

        def _on_format(text: str) -> None:
            chosen = next(one for one, name in FORMAT_CHOICES.items() if name == text)
            if chosen is not self.__hub.recommended_format:
                self.__hub.recommended_format = chosen
                tab.restart(_noun(chosen), _search_for(chosen))

        def _build_menu(parent: ctk.CTkFrame) -> OrderMenu:
            menu = OrderMenu(parent, list(FORMAT_CHOICES.values()), _on_format, width=FORMAT_MENU_W, height=RECOMMENDATION_MENU_H)
            menu.set(FORMAT_CHOICES[initial])
            return menu

        has_formats = Capability.FORMATS in capabilities
        initial = self.__hub.recommended_format if has_formats else None
        source = self.__hub.catalog_source
        tab = RecommendationsTab(
            body, _noun(initial), manager.get_provider_name(provider_id), offer,
            find_offer=lambda: offer_from_work(bridge.look_up(manga), site_genres, MangaGenre, can_combine),
            can_combine=can_combine, search=_search_for(initial), judge=self.__judge_recommendations,
            find_cover=lambda item: source.cover_of(item.payload.infos, self.__record_of(item)),
            load_covers=source.load_covers,
            on_open=lambda item: self.__hub.open_found(item.payload.infos, history=[*self.__history, self.__visit()]),
            build_menu=_build_menu if has_formats else None,
            media=MediaType.MANGA, status_texts=self.__texts.statuses, accent=MANGA_ACCENT)

    def __record_of(self, item: CatalogItem) -> Optional[MangaRecord]:
        record, match = self.__hub.last_library.find(item.payload.infos[0])
        return record if match is Match.SAME else None

    def __judge_recommendations(self, infos: List[MangaInfo]) -> List[Tuple[CatalogItem, Optional[Exclusion]]]:
        """Quita la propia obra, las relacionadas, que tienen su pestaña, y las explícitas, y aparta lo que ya has terminado."""
        self.__hub.adult_filter.check(infos)
        work, index = self.__work, self.__hub.library()
        related = {ProviderRegistry.normalize_title(one.title) for _, one in work.related}
        own_ids = {(link.provider_id, link.manga_id) for link in work.links.values()}
        judged: List[Tuple[CatalogItem, Optional[Exclusion]]] = []
        for info in self.__hub.adult_filter.shown(infos):
            record, match = index.find(info)
            record = record if match is Match.SAME else None
            if ((info.provider_id, info.id) in own_ids or (record is not None and self.shows(record.id))
                    or same_work(work.info, info)[0] is Match.SAME or ProviderRegistry.normalize_title(info.title) in related):
                continue
            item = CatalogItem(f"{info.provider_id.value}:{info.id}", info.title, status=seal_of(record),
                               payload=FoundWork((info,)), is_adult=self.__hub.is_marked_adult([info], record))
            judged.append((item, Exclusion.FINISHED if record is not None and record.is_finished else None))
        return judged

    def __visit(self, keep_tab: bool = False) -> SheetVisit:
        """:param keep_tab: Si al volver se abre por la pestaña de ahora, en vez de por la de capítulos.
        :return: Esta ficha, para volver a ella sin red. No la guarda: retendría sus widgets.
        """
        hub, record = self.__hub, self.__work.record
        infos, tab = self.__work.full_infos(), self.__tabs.selected if keep_tab else None

        def _reopen(history: List[SheetVisit]) -> None:
            # Se puede haber salido de ella hacia su anime.
            hub.main_window.enter_media(MediaType.MANGA)
            if record is not None:
                hub.open_work(record.id, history=history, tab=tab)
            else:
                hub.open_found(infos, history=history, tab=tab)

        return SheetVisit(self.__work.info.title, _reopen, self.__work.is_adult)
