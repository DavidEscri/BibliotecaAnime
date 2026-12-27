__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_source.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El manga, tal y como lo reciben las vistas: su biblioteca y su catálogo.

Es el único sitio que traduce ``MangaRecord`` y ``MangaInfo`` al modelo neutro. La
identidad de una obra es su número en la biblioteca, nunca el id de un sitio.
"""

import os

from dataclasses import replace
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, Hashable, Iterable, List, Optional, Sequence, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.manga_models import MangaGenre, MangaInfo, MangaOrder, PublicationStatus
from APIs.common.manga_provider_mgr import Answer, Outcome
from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import ChapterProgress, MangaRecord
from gui.components.media_icons import manga_nav_icon
from gui.library_item import (LibraryItem, NewsItem, Progress, ReadingPlace, ResumeItem, StartContent, news_caption,
                              sort_pending, statuses_of)
from gui.manga.manga_catalog import FeedStatus, FoundWork, SearchState
from gui.manga.manga_texts import (FORMAT_NAMES, PUBLICATION_NAMES, chapter_name, chapter_number, chapters_text,
                                   genre_name, join_names, left_text, plural, position_text, the_chapter, volume_of)
from gui.media_mode import MANGA_TITLES, DestinationKey
from gui.media_source import (CatalogItem, CatalogSource, EmptyTexts, HomeState, LibraryNotice, LibrarySource, MediaFace,
                              MediaTexts, SearchPage, SearchRequest)
from gui.theme import MANGA_ACCENT
from utils.covers import CoverRequest

_TEXTS = MediaTexts(
    titles=MANGA_TITLES,
    statuses={
        LibraryStatus.FAVOURITE: "Favorito",
        LibraryStatus.WATCHING:  "Leyendo",
        LibraryStatus.FINISHED:  "Finalizado",
        LibraryStatus.PENDING:   "Pendiente",
    },
    empty={
        DestinationKey.HOME: EmptyTexts(
            "No se ha podido cargar la portada",
            "Lo que lees sigue aquí arriba, y tu biblioteca, en la barra.",
            "Reintentar"),
        DestinationKey.FAVOURITES: EmptyTexts(
            "Todavía no has marcado ningún favorito",
            "Marca uno con el corazón desde su ficha y aparecerá aquí.",
            "Ir a Nuevos capítulos", DestinationKey.HOME),
        DestinationKey.WATCHING: EmptyTexts(
            "Todavía no lees nada",
            "Marca un manga como «Leyendo», o empieza uno: aparecerá aquí al terminar su primer capítulo.",
            "Buscar un manga", DestinationKey.SEARCH),
        DestinationKey.PENDING: EmptyTexts(
            "No tienes nada en la cola",
            "Marca un manga como «Pendiente» desde su ficha y aparecerá aquí.",
            "Buscar un manga", DestinationKey.SEARCH),
        DestinationKey.FINISHED: EmptyTexts(
            "Aún no has terminado ninguno",
            "Los que termines, o marques como finalizados desde su ficha, se archivan aquí.",
            "Ir a Leyendo", DestinationKey.WATCHING),
    },
    resume_band="SIGUE DONDE LO DEJASTE",
    side_panel="LO ÚLTIMO QUE LEÍAS",
    start="Empezar",
    no_match="Ningún manga de esta pestaña coincide con la búsqueda",
    one_work="manga",
    many_works="mangas",
    units="Capítulos",
    no_news_title="Ningún capítulo nuevo",
    no_news_text="Cuando salga uno de lo que estás leyendo o tienes pendiente, aparecerá aquí.",
    search_placeholder="Título del manga",
    search_intro="Busca por título en todos los sitios a la vez, o elige un género para explorar el catálogo",
    searching="Buscando en todos los sitios…"
)

#: Los géneros que se ven antes de «Más géneros»; detrás van los demás por orden alfabético.
_FIRST_GENRES = (MangaGenre.ACCIÓN, MangaGenre.AVENTURA, MangaGenre.COMEDIA, MangaGenre.DRAMA, MangaGenre.FANTASÍA,
                 MangaGenre.HISTÓRICO, MangaGenre.MISTERIO, MangaGenre.ROMANCE)

_NUMBERS = {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis"}

#: Marcas de la regla de un capítulo que no se cuenta por páginas, y su tope si sí.
_RULE_STEPS = 40


def _progress(record: MangaRecord) -> Progress:
    """Compone los números y las frases del progreso de una obra."""
    done, total, new = record.read_count, record.total_count, record.new_count
    upcoming = record.next_chapter() if total else None
    where = position_text(upcoming[1]) if upcoming is not None and upcoming[1] is not None else ""

    if not total:
        caption = "Sin capítulos registrados"
    elif where:
        caption = f"{done} de {total} leídos · {where} del {chapter_number(upcoming[0])}"
    else:
        caption = f"{done} de {total} leídos"

    if upcoming is None:
        finished = record.publication.status is PublicationStatus.FINISHED
        next_caption = "Sin capítulos registrados" if not total else "Leído entero" if finished else "Estás al día"
        left_caption, resume_action = next_caption, "Abrir la ficha"
    else:
        name, number = chapter_name(upcoming[0]), chapter_number(upcoming[0])
        next_caption = f"{name} · {where}" if where else f"{name} de {total}"
        left_caption = next_caption
        resume_action = f"Seguir por el {number}" if done or where else f"Empezar por el {number}"

    details = (FORMAT_NAMES.get(record.format, ""), chapters_text(total) if total else "",
               PUBLICATION_NAMES.get(record.publication.status, ""))
    return Progress(
        done=done,
        total=total,
        marked=done,
        fraction=done / total if total else 0.0,
        caption=caption,
        next_caption=next_caption,
        left_caption=left_caption,
        left_short=left_caption if upcoming is None else chapter_name(upcoming[0]),
        row_action=None if upcoming is None else f"{chapter_name(upcoming[0])} →",
        resume_action=resume_action,
        length=" · ".join(detail for detail in details if detail),
        news=plural(new, "nuevo", "nuevos") if new else ""
    )


def _chapter_fraction(position: ChapterProgress) -> float:
    """:return: Qué parte de un capítulo se ha leído: con páginas, contando la que se tiene delante."""
    if position.strips or not position.total_pages:
        return position.ratio
    return (position.page + 1) / position.total_pages


def _place(record: MangaRecord) -> Optional[ReadingPlace]:
    """:return: Por dónde retomar la obra, para la tarjeta grande; None si no queda nada por leer."""
    upcoming = record.next_chapter() if record.total_count else None
    if upcoming is None:
        return None
    key, position = upcoming
    if position is None:
        # Aún no ha empezado el capítulo: la regla cuenta la obra entera.
        done, total = record.read_count, record.total_count
        text, steps, ratio = f"{done} de {total} leídos", _RULE_STEPS, done / total
    else:
        where = position_text(position)
        by_pages = not position.strips and position.total_pages
        text = f"{where[0].upper()}{where[1:]}{'' if by_pages else ' del capítulo'}"
        steps = min(position.total_pages, _RULE_STEPS) if by_pages else _RULE_STEPS
        ratio = _chapter_fraction(position)
    volume = volume_of(record.volumes, key)
    return ReadingPlace(
        when=left_text(record.last_read_at, datetime.now()),
        unit=f"{chapter_name(key)} de {record.total_count}",
        position=text,
        volume=f"tomo {volume}" if volume else "",
        steps=steps,
        done_steps=min(steps, max(1 if position is not None else 0, round(ratio * steps)))
    )


def seal_of(record: Optional[MangaRecord]) -> Optional[LibraryStatus]:
    """:return: El estado que se enseña de una obra: el excluyente que tenga y, si no tiene, «Favorito»."""
    if record is None:
        return None
    return record.library_status or (LibraryStatus.FAVOURITE if record.is_favourite else None)


class _MangaFace(MediaFace):
    """Textos, acento e iconos del manga."""

    media = MediaType.MANGA
    texts = _TEXTS
    accent = MANGA_ACCENT

    def icon(self, destination: DestinationKey, size: Tuple[int, int]) -> ctk.CTkImage:
        return manga_nav_icon(destination, size)


class MangaLibrarySource(_MangaFace, LibrarySource):
    """La biblioteca de manga del usuario."""

    #: Obras que ofrece la portada para retomar.
    RESUME_LIMIT: int = 4

    def __init__(self, hub):
        """
        :param hub: MangaHub.
        """
        self.__hub = hub
        self.__preferences = hub.main_window.user_persistence
        self.__listeners: List[Callable[[LibraryItem], None]] = []
        hub.refresher.subscribe(self.__on_work_refreshed)

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------
    def to_items(self, records: Iterable[MangaRecord]) -> List[LibraryItem]:
        """Traduce obras guardadas al modelo neutro y pide las carátulas que les falten.

        :return: Un ítem por obra, en el mismo orden.
        """
        index = self.__hub.last_library
        items, missing = [], []
        for record in records:
            poster_path: Optional[str] = self.__hub.covers.library_path(record.cover_name)
            if not any(self.__hub.covers.adopt(record.cover_name, link.provider_id.value, link.manga_id)
                       for link in index.links_by_work.get(record.id, [])):
                missing.append(record)
                poster_path = None
            items.append(LibraryItem(
                media=MediaType.MANGA,
                key=str(record.id),
                title=record.title,
                alt_titles=tuple(index.titles_of(record)[1:]),
                genres=tuple(genre_name(genre) for genre in record.genres or ()),
                poster_path=poster_path,
                provider_name=("" if record.main_provider_id is None
                               else self.__hub.provider_mgr.get_provider_name(record.main_provider_id)),
                statuses=statuses_of(record),
                rating=record.rating,
                progress=_progress(record),
                place=_place(record),
                is_adult=self.__hub.is_marked_adult((), record)
            ))
        if missing:
            # Se verán en la siguiente visita: la ruta forma parte de la firma de la vista.
            self.__hub.covers.fetch(filter(None, map(self.__cover_request, missing)), lambda _request: None)
        return items

    def __cover_request(self, record: MangaRecord) -> Optional[CoverRequest]:
        """:return: Cómo pedir la carátula de una obra guardada, o None si no se sabe a quién."""
        if not record.cover_url or record.main_provider_id not in self.__hub.provider_mgr.list_providers():
            return None
        return self.__hub.catalog.cover_request(record.id, record.to_manga_info(), self.__hub.covers.library_path(record.cover_name))

    def items(self, status: LibraryStatus) -> List[LibraryItem]:
        return self.to_items(record for record in self.__hub.library().records if getattr(record, status.value))

    def __recently_read(self) -> List[MangaRecord]:
        """:return: Todo lo que se ha abierto y tiene por dónde seguir, lo más reciente primero."""
        records = [record for record in self.__hub.last_library.records
                   if record.last_read_at is not None and not record.resume_hidden and record.next_chapter() is not None]
        return sorted(records, key=lambda record: record.last_read_at, reverse=True)

    def recent_keys(self) -> List[str]:
        return [str(record.id) for record in self.__recently_read()[:self.RESUME_LIMIT]]

    def recently_opened(self) -> List[LibraryItem]:
        return self.to_items(self.__recently_read()[:self.RESUME_LIMIT])

    def subtitle(self, destination: DestinationKey, items: Sequence[LibraryItem]) -> str:
        text = plural(len(items), "manga", "mangas")
        if destination is DestinationKey.PENDING:
            return f"{text} por empezar"
        if destination is DestinationKey.FAVOURITES:
            rated = sum(1 for item in items if item.rating is not None)
            return f"{text} · {plural(rated, 'calificado', 'calificados')}" if rated else text
        if destination is DestinationKey.FINISHED:
            read = sum(item.progress.marked for item in items)
            return f"{text} · {chapters_text(read)} {'leído' if read == 1 else 'leídos'}" if read else text
        new = sum(record.new_count for record in map(self.__record_of, items) if record is not None)
        return f"{text} · {chapters_text(new)} {'nuevo' if new == 1 else 'nuevos'}" if new else text

    def __record_of(self, item: LibraryItem) -> Optional[MangaRecord]:
        return self.__hub.last_library.get(int(item.key))

    # ------------------------------------------------------------------
    # «Inicio»
    # ------------------------------------------------------------------
    def start_content(self) -> StartContent:
        records = self.__hub.library().records
        reading = [record for record in records if record.is_watching]
        resume = self.__recently_read()
        shown = {record.id for record in resume}
        resume += [record for record in reading if record.id not in shown and not record.resume_hidden
                   and record.next_chapter() is not None]
        shown = {record.id for record in resume}
        # Lo pendiente que ya se ha abierto sale arriba, por donde se dejó.
        pending = [record for record in records if record.is_pending]
        news = [record for record in [*reading, *pending] if record.new_count]

        wanted = {record.id: record for record in [*resume, *pending, *news]}
        items = dict(zip(wanted, self.to_items(wanted.values())))
        return StartContent(
            resume=tuple(self.__resume_item(record, items[record.id]) for record in resume),
            news=tuple(NewsItem(items[record.id], self.__news_text(record)) for record in news),
            pending=tuple(sort_pending([items[record.id] for record in pending if record.id not in shown],
                                       self.get_order(DestinationKey.PENDING))),
            ongoing=len(reading),
            has_works=bool(records)
        )

    @staticmethod
    def __resume_item(record: MangaRecord, item: LibraryItem) -> ResumeItem:
        position = record.next_chapter()[1]
        return ResumeItem(item, item.progress.next_caption,
                          item.progress.fraction if position is None else _chapter_fraction(position),
                          item.progress.news, is_unsaved=not item.statuses)

    @staticmethod
    def __news_text(record: MangaRecord) -> str:
        last, reached = record.chapters.last_number(), record.read.last_key()
        newest = str(last) if last in record.chapters.numbers else record.chapters.last_key()
        return news_caption(chapter_name(newest), f"{chapters_text(record.new_count)}, hasta el {chapter_number(newest)}",
                            record.new_count, record.is_pending, record.chapters.count_new(reached, record.read),
                            chapter_number(reached) if reached is not None else "")

    def hide_from_resume(self, key: str) -> None:
        self.__hub.persistence.set_resume_hidden(int(key), True)
        self.__hub.library()

    def check_news(self, retry: bool = False) -> None:
        self.__hub.check_news(retry)

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def open(self, key: str, at_next: bool = False, on_failed: Optional[Callable[[], None]] = None) -> None:
        """Abre la ficha de una obra guardada. Si se pide lo siguiente, con el capítulo que toca ya en el lector."""
        if not self.__hub.open_work(int(key), self.__next_key(key) if at_next else None, read=at_next) and on_failed is not None:
            on_failed()

    def __next_key(self, key: str) -> Optional[str]:
        """:return: Clave del capítulo por el que toca seguir una obra."""
        record = self.__hub.library().get(int(key))
        upcoming = record.next_chapter() if record is not None else None
        return upcoming[0] if upcoming is not None else None

    def start(self, key: str) -> None:
        if not self.__hub.persistence.set_status(int(key), LibraryStatus.WATCHING, True):
            print(f"No se pudo mover la obra {key} a «Leyendo»")
            return
        self.__hub.library()
        # La obra ya no está en «Pendientes», así que se sigue donde sí está.
        self.__hub.main_window.navigate_to(DestinationKey.WATCHING)
        # De menor a mayor, para que al volver del lector lo que toca sea lo primero de la lista.
        self.__hub.open_work(int(key), self.__next_key(key), ascending=True, read=True)

    def notices(self) -> List[LibraryNotice]:
        """Las obras que se dieron por terminadas y han vuelto, mientras no se haga nada con ellas."""
        notices: List[LibraryNotice] = []
        for work_id, key in self.__hub.returned.items():
            record = self.__hub.last_library.get(work_id)
            if record is None or not record.is_watching or key in record.read:
                self.__hub.set_returned(work_id, None)
                continue
            number = chapter_number(key)
            notices.append(LibraryNotice(
                self.to_items([record])[0], f"{record.title} ha vuelto",
                f"La dabas por terminada, pero ha salido {the_chapter(key)}. La hemos devuelto a «Leyendo».",
                f"Leer el {number}", "Dejarla en Finalizados"))
        return notices

    def answer_notice(self, key: str, accept: bool) -> None:
        """«Leer el 272» lo abre en el lector; «Dejarla en Finalizados» la devuelve allí, y ya no se vuelve a mover sola."""
        work_id = int(key)
        chapter = self.__hub.returned.get(work_id)
        if accept:
            self.__hub.open_work(work_id, chapter, read=True)
            return
        self.__hub.persistence.set_status(work_id, LibraryStatus.FINISHED, True)
        self.__hub.set_returned(work_id, None)
        self.__hub.library()
        self.__hub.main_window.navigate_to(DestinationKey.WATCHING)

    def set_rating(self, key: str, rating: Optional[int]) -> bool:
        return self.__hub.persistence.set_rating(int(key), rating)

    def get_order(self, destination: DestinationKey) -> str:
        if destination is DestinationKey.FAVOURITES:
            return self.__preferences.get_manga_favourites_order()
        return self.__preferences.get_manga_pending_order()

    def set_order(self, destination: DestinationKey, order: str) -> None:
        if destination is DestinationKey.FAVOURITES:
            self.__preferences.set_manga_favourites_order(order)
        else:
            self.__preferences.set_manga_pending_order(order)

    # ------------------------------------------------------------------
    # Refresco y búsqueda
    # ------------------------------------------------------------------
    def refresh(self, items: Sequence[LibraryItem], urgent: bool = False) -> None:
        self.__hub.refresher.refresh([int(item.key) for item in items], urgent=urgent)

    def subscribe(self, listener: Callable[[LibraryItem], None]) -> None:
        self.__listeners.append(listener)

    def __on_work_refreshed(self, work_id: int) -> None:
        """Reparte entre las vistas una obra cuyos capítulos han cambiado."""
        record = self.__hub.last_library.get(work_id)
        if record is None:
            return
        item = self.to_items([record])[0]
        for listener in list(self.__listeners):
            listener(item)

    def search_online(self, text: str, items: Sequence[LibraryItem],
                      on_found: Callable[[List[str]], None]) -> None:
        """No pregunta a nadie: los demás títulos de cada obra ya están guardados, y el buscador local los mira."""


class MangaCatalogSource(_MangaFace, CatalogSource):
    """La portada y el buscador de los sitios de manga."""

    #: Texto de cada criterio de orden, por el valor de MangaOrder.
    __ORDERS: Dict[MangaOrder, str] = {
        MangaOrder.RELEVANCE:  "Orden: por defecto",
        MangaOrder.TITLE:      "Orden: alfabético",
        MangaOrder.POPULARITY: "Orden: popularidad",
        MangaOrder.RECENT:     "Orden: más recientes",
    }

    __ORDER_PHRASES: Dict[MangaOrder, str] = {
        MangaOrder.TITLE: ", de la A a la Z", MangaOrder.POPULARITY: ", por popularidad", MangaOrder.RECENT: ", lo último primero"}

    def __init__(self, hub):
        """
        :param hub: MangaHub.
        """
        self.__hub = hub
        self.last_search: Optional[SearchPage] = None
        #: A quién hay que darle otra vez la última búsqueda si pierde algún resultado.
        self.__on_page: Optional[Callable[[SearchPage], None]] = None
        hub.adult_filter.subscribe(self.__on_hidden)

    # ------------------------------------------------------------------
    # Portada
    # ------------------------------------------------------------------
    def home(self) -> HomeState:
        feed = self.__hub.catalog.feed()
        items = [CatalogItem(key=info.id, title=info.title, payload=FoundWork((info,)))
                 for info in self.__hub.adult_filter.shown(feed.items)]
        return HomeState(items, self.__hub.provider_mgr.get_provider_name(feed.provider_id),
                         is_loading=feed.status is FeedStatus.LOADING)

    def reload_home(self) -> None:
        self.__hub.catalog.load_feed(force=True)

    # ------------------------------------------------------------------
    # Buscador
    # ------------------------------------------------------------------
    def genres(self) -> List[Enum]:
        return [*_FIRST_GENRES, *(genre for genre in MangaGenre if genre not in _FIRST_GENRES)]

    def orders(self) -> Dict[str, str]:
        # Solo lo que sabe hacer algún sitio de los registrados.
        capabilities = {capability.value for provider_id in self.__hub.provider_mgr.list_providers()
                        for capability in self.__hub.provider_mgr.get(provider_id).CAPABILITIES}
        return {order.value: label for order, label in self.__ORDERS.items()
                if order is MangaOrder.RELEVANCE or f"order-{order.value}" in capabilities}

    def search(self, request: SearchRequest, on_page: Callable[[SearchPage], None]) -> None:
        adult_filter, self.__on_page = self.__hub.adult_filter, on_page

        def _deliver(state: SearchState) -> None:
            adult_filter.check(info for work in state.works for info in work.infos)
            shown = adult_filter.shown_works(state.works, by_name=bool(request.text))
            on_page(SearchPage(
                request=request,
                items=self.found_items(shown),
                last_page=request.page + 1 if state.has_more else request.page,
                open_ended=True,
                waiting=tuple(map(self.__waiting_text, state.waiting)),
                notes=self.__failure_texts(state.failures),
                answered=state.asked - len(state.waiting) - len(state.failures),
                hidden=len(state.works) - len(shown)
            ))

        self.__hub.catalog.search(request.text, request.genres, MangaOrder(request.order), request.page, _deliver)

    def __on_hidden(self) -> None:
        """Quita de la última búsqueda lo que se acaba de saber que no hay que enseñar."""
        if self.last_search is None or self.__on_page is None:
            return
        by_name = bool(self.last_search.request.text)
        items = [item for item in self.last_search.items if not self.__hub.adult_filter.hides(item.payload.infos, by_name)]
        lost = len(self.last_search.items) - len(items)
        if lost:
            self.__on_page(replace(self.last_search, items=items, hidden=self.last_search.hidden + lost))

    def __waiting_text(self, provider_id) -> str:
        name = self.__hub.provider_mgr.get_provider_name(provider_id)
        # La primera vez de todas aparta las obras para adultos, y eso son unos segundos sin decir nada.
        catalog = self.__hub.catalog
        return f"{name}, que la primera vez tarda {catalog.first_wait_text()}" if catalog.is_unprepared(provider_id) else name

    def __failure_texts(self, failures: Sequence[Answer]) -> Tuple[str, ...]:
        """Por qué no han contestado algunos sitios. Los que no saben buscar así se dicen todos juntos."""
        name_of = self.__hub.provider_mgr.get_provider_name
        unable = [answer for answer in failures if answer.outcome is Outcome.UNSUPPORTED]
        texts = [f"{name_of(answer.provider_id)} {answer.detail.split(' (')[0]}" for answer in failures if answer not in unable]
        if len(unable) == 1:
            texts.append(unable[0].detail)
        elif unable:
            texts.append(f"{join_names([name_of(answer.provider_id) for answer in unable])} no saben buscar así")
        return tuple(texts)

    @staticmethod
    def found_items(works: Iterable[FoundWork]) -> List[CatalogItem]:
        """:return: Resultados de una búsqueda como los pintan las vistas, aún sin mirar la biblioteca."""
        works = list(works)
        titles = {work.key: work.infos[0].title for work in works}
        return [CatalogItem(key=work.key, title=titles[work.key], payload=work, doubt=titles.get(work.doubt)) for work in works]

    def answer_doubt(self, key: str, is_same: bool) -> Optional[SearchPage]:
        if self.last_search is None or all(item.key != key for item in self.last_search.items):
            return None
        works = self.__hub.catalog.answer_doubt([item.payload for item in self.last_search.items], key, is_same)
        return replace(self.last_search, items=self.found_items(works))

    def with_library(self, items: Sequence[CatalogItem]) -> List[CatalogItem]:
        index = self.__hub.library()
        completed: List[CatalogItem] = []
        #: Sitios por los que ya ha salido cada obra guardada, y las que han salido por uno de sus vínculos.
        shown_from: Dict[int, set] = {}
        shown_linked = set()
        for item in items:
            work: FoundWork = item.payload
            if self.__hub.adult_filter.hides(work.infos):
                continue
            record = index.find_any(work.infos)
            if record is not None and any(index.by_link(info.provider_id, info.id) is record for info in work.infos):
                # Un sitio puede tenerla dos veces, y estar enlazadas las dos.
                if record.id in shown_linked:
                    continue
                shown_linked.add(record.id)
            if record is not None:
                # Dos sitios la llaman de otra manera, pero la biblioteca sabe que es la misma: basta una vez.
                sites, earlier = {info.provider_id for info in work.infos}, shown_from.setdefault(record.id, set())
                if earlier and not sites & earlier:
                    continue
                earlier |= sites
            if record is not None and record.total_count:
                footer = chapters_text(record.total_count)
            else:
                footer = f"Hasta el {chapter_number(work.last_chapter)}" if work.last_chapter else None
            completed.append(CatalogItem(item.key, record.title if record is not None else item.title,
                                         self.cover_of(work.infos, record), seal_of(record), footer, work, item.doubt,
                                         self.__hub.is_marked_adult(work.infos, record)))
        return completed

    def cover_of(self, infos: Sequence[MangaInfo], record: Optional[MangaRecord]) -> Optional[str]:
        """:return: La carátula en disco de una obra, la de la biblioteca si está guardada; None si hay que bajarla."""
        paths = [self.__hub.covers.library_path(record.cover_name)] if record is not None else []
        paths += [self.__hub.catalog.cover_path(info) for info in infos]
        return next((path for path in paths if os.path.exists(path)), None)

    def load_covers(self, items: Sequence[CatalogItem], on_cover: Callable[[str, Image.Image], None]) -> None:
        def _on_ready(request: CoverRequest) -> None:
            try:
                with Image.open(request.path) as cover:
                    cover.load()
                self.__hub.post(on_cover, request.key, cover)
            except OSError as exc:
                print(f"No se pudo leer una carátula recién bajada: {exc}")

        wanted = ((item.key, next((info for info in item.payload.infos if info.cover_url), None)) for item in items)
        self.__hub.covers.fetch([self.__hub.catalog.cover_request(key, info) for key, info in wanted if info is not None],
                                _on_ready)

    def library_signature(self) -> Hashable:
        return tuple((record.id, record.title, statuses_of(record), record.total_count)
                     for record in self.__hub.library().records)

    def results_text(self, page: SearchPage, items: Sequence[CatalogItem]) -> str:
        parts: List[str] = []
        if items:
            text = plural(len(items), "obra", "obras")
            if page.request.genres:
                text += f" de {self.__genres_text(page.request)}"
            if not page.request.text:
                text += self.__ORDER_PHRASES.get(MangaOrder(page.request.order), "")
            parts.append(text)
            saved = sum(1 for item in items if item.status is not None)
            if saved:
                parts.append(f"{plural(saved, 'ya está', 'ya están')} en tu biblioteca")
        if page.waiting:
            parts.append(f"Esperando a {join_names(page.waiting)}…")
        elif not items:
            # Sin resultados quien habla es el estado vacío, notas incluidas.
            return ""
        return " · ".join([*parts, *page.notes])

    @staticmethod
    def __genres_text(request: SearchRequest) -> str:
        return join_names([genre_name(genre.value) for genre in request.genres])

    def no_results(self, page: SearchPage) -> EmptyTexts:
        request = page.request
        if request.text:
            subject, action = f"«{request.text}»", "Borrar la búsqueda"
        elif request.genres:
            subject, action = f"obras de {self.__genres_text(request)}", "Quitar los filtros"
        else:
            subject, action = "ninguna obra", None
        if not page.answered:
            # Nadie ha podido contestar: decir que no lo tienen sería mentir.
            return EmptyTexts("No se ha podido buscar", f"{'. '.join(page.notes)}.", action)
        hint = "Prueba con otra escritura o con el título original." if request.text else "Prueba con menos filtros."
        if page.notes or page.hidden:
            # Si ha aparecido algo que está oculto, no se dice; pero tampoco que nadie lo tenga.
            return EmptyTexts(f"No ha aparecido {subject}", f"{'. '.join(page.notes)}. {hint}" if page.notes else hint, action)
        number = _NUMBERS.get(page.answered, str(page.answered))
        return EmptyTexts(f"Ningún sitio tiene {subject}", f"Hemos mirado en los {number}. {hint}", action)

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def open(self, item: CatalogItem) -> None:
        """Abre la ficha de un resultado: la de la biblioteca, si ya es tuyo."""
        # La ficha la sirve el sitio preferido de los que la tienen, no el que contestó antes a la búsqueda.
        order = self.__hub.provider_mgr.list_providers()
        self.__hub.open_found(sorted(item.payload.infos, key=lambda info: order.index(info.provider_id)))

    def open_chapter(self, info: MangaInfo, chapter_key: str) -> None:
        """Abre un capítulo de una portada en el lector, con su ficha detrás."""
        self.__hub.open_found([info], chapter_key, read=True)
