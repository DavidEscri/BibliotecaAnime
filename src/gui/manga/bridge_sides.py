__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "bridge_sides.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Lo que hay detrás del panel del otro medio en cada ficha: ``MangaSide`` en la de un anime y ``AnimeSide`` en la de un manga.

Traducen lo que sabe ``MediaBridge`` a lo que pinta ``CounterpartPanel``, y los clics a lo que hay
que hacer. Ninguno retiene su ficha: solo el panel, que muere con ella.
"""

import os

from abc import ABC, abstractmethod
from datetime import date
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PIL import Image

from APIs.common.manga_models import ExternalIds, MangaInfo, MangaOrder
from APIs.common.models import AnimeInfo, MediaType
from APIs.metadata.anilist import UNDATED
from dataPersistence.animesPersistence import AnimeRecord
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import USER, MangaRecord, MediaLink
from gui.anime_source import resume_progress
from gui.anime_window import library_status, open_found_anime, open_saved_anime
from gui.components.counterpart_panel import Counterpart, CounterpartPanel, PanelActions, PanelState, PanelStatus
from gui.components.pick_popup import PickPopup, PickRow, PickTexts
from gui.components.status_pill import StatusPill
from gui.manga.manga_catalog import FoundWork, SearchState
from gui.manga.manga_source import seal_of
from gui.manga.manga_texts import chapter_number, chapters_text, join_names, people_text, plural
from gui.manga.media_bridge import AnimeRef, MangaRef
from gui.sheet_history import SheetVisit
from utils.covers import CoverRequest
from utils.threads import start_thread
from utils.utils import find_cached_poster_path

_NUMBERS = {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis"}

#: Las fichas de las que se viene, con la de ahora al final. Se calcula al pulsar.
History = Callable[[], List[SheetVisit]]


class _Side(ABC):
    """Lo común a los dos lados: pedir, enseñar, elegir y corregir."""

    #: «manga» o «anime», y cómo se dice lo demás.
    noun: str
    pick_texts: PickTexts

    def __init__(self, hub, panel: CounterpartPanel, history: History):
        """
        :param hub: MangaHub.
        :param history: Devuelve las fichas a las que se podrá volver desde la que se abra.
        """
        self._hub = hub
        self._bridge = hub.bridge
        self._panel = panel
        self._history = history
        self.__popup: Optional[PickPopup] = None
        #: Si lo que se elija en la tarjeta sustituye a lo que hay, porque no era.
        self.__is_correcting = False
        panel.set_actions(PanelActions(
            search=self.search, open=lambda key: self._open(self._link(key), False), resume=lambda key: self._open(self._link(key), True),
            choose=self.__choose, show_others=self.__show_others, correct=lambda: self.__open_popup(True),
            search_by_hand=lambda: self.__open_popup(False)))

    def start(self) -> None:
        """Enseña lo que ya se sepa. No sale a la red salvo para las carátulas que falten."""
        if self._bridge.wait(self._key, self._on_done):
            self._panel.show(PanelState(PanelStatus.SEARCHING))
        else:
            self.refresh()

    def search(self) -> None:
        self._panel.show(PanelState(PanelStatus.SEARCHING, text=self._waiting_text()))
        self._find(self._on_done)

    def refresh(self) -> None:
        """Pinta lo que haya guardado."""
        if not self._panel.winfo_exists():
            return
        links = self._links()
        self._panel.show(self.__state(links))
        self.__load_covers(links, lambda key, path: self._panel.set_cover(key, path))

    def _on_done(self, why: Optional[str]) -> None:
        """Ha acabado una búsqueda, o no se ha podido hacer."""
        if not self._panel.winfo_exists():
            return
        if why is None and self._links():
            self.refresh()
            return
        why = why or "No se ha podido guardar en tu biblioteca de manga."
        self._panel.show(PanelState(PanelStatus.UNKNOWN, title="No se ha podido saber",
                                    text=f"{why} No significa que no haya {self.noun}."))

    # ------------------------------------------------------------------
    # De los cruces a lo que se pinta
    # ------------------------------------------------------------------
    def __state(self, links: List[MediaLink]) -> PanelState:
        if not links:
            return PanelState(PanelStatus.UNASKED)
        if links[0].is_none:
            by_user = "Lo dijiste tú. Si cambias de idea, búscalo a mano."
            return PanelState(PanelStatus.NONE, title=f"No tiene {self.noun}", text=by_user if links[0].origin == USER else
                              "No hemos encontrado ninguno, y no abrimos otra cosa parecida.")
        main = links[0] if len(links) == 1 or self._is_main(links[0]) else None
        if main is None:
            options = self._options(links)
            return PanelState(PanelStatus.SEVERAL, tuple(map(self._item, options)), text=self._several_text(len(options)),
                              has_more=len(options) < len(links))
        has_more = len(links) > 1 or not self._was_searched(links)
        missing = self._missing(main)
        if missing is not None:
            return PanelState(PanelStatus.NONE, title=missing[0], text=missing[1], has_more=has_more)
        return PanelState(PanelStatus.FOUND, (self._item(main),), has_more=has_more)

    def _link(self, key: str) -> MediaLink:
        return next(link for link in self._links() if self._key_of(link) == key)

    def __load_covers(self, links: Sequence[MediaLink], on_cover: Callable[[str, str], None]) -> None:
        """Baja las carátulas que falten de lo que se va a ver y avisa con su ruta en el hilo de Tk."""
        wanted = [CoverRequest(self._key_of(link), *self._cover_source(link)) for link in links
                  if not link.is_none and self._cover_path(link) is None]
        self._hub.covers.fetch([request for request in wanted if request.url],
                               lambda request: self._hub.post(on_cover, request.key, request.path))

    # ------------------------------------------------------------------
    # Elegir otra
    # ------------------------------------------------------------------
    def __choose(self, key: str) -> None:
        link = self._link(key)
        # after() porque la tarjeta pulsada se destruye al cambiar el panel.
        self._panel.after(0, lambda: (self._panel.show(PanelState(PanelStatus.SEARCHING)), self._choose(link, self._on_done)))

    def __show_others(self) -> None:
        if self._was_searched(self._links()):
            self.__open_popup(False)
            return

        def _on_done(why: Optional[str]) -> None:
            self._on_done(why)
            if why is None and self._panel.winfo_exists() and len(self._links()) > 1:
                self.__open_popup(False)

        # Se llegó aquí desde el otro lado, que solo conocía ésta.
        self._panel.show(PanelState(PanelStatus.SEARCHING))
        self._find(_on_done)

    def __open_popup(self, is_correcting: bool) -> None:
        # after() para que el enlace se vea soltado en la foto que se difumina.
        self._panel.after(0, self.__show_popup, is_correcting)

    def __show_popup(self, is_correcting: bool) -> None:
        if self.__popup is not None or not self._panel.winfo_exists():
            return
        self.__is_correcting = is_correcting
        links = [link for link in self._links() if not link.is_none]
        popup = self.__popup = PickPopup(self._panel.winfo_toplevel(), self.pick_texts, self._title, self.__search_by_hand,
                                         self.__pick, self.__say_none, self.__close_popup)
        others = [link for link in links if not (is_correcting and self._is_main(link))]
        if len(others) > (0 if is_correcting else 1):
            main_key = self._key_of(links[0]) if self._is_main(links[0]) and not is_correcting else None
            rows = [PickRow(self._key_of(link), item.title, item.detail, item.cover_path, self._key_of(link) == main_key, item.is_adult)
                    for link in others for item in (self._item(link),)]
            popup.show_rows(rows, "Los que cuentan la misma historia. También puedes buscar otro por su título.")
            self.__load_covers(others, self.__on_popup_cover)
        else:
            self.__search_by_hand(self._title)

    def __on_popup_cover(self, key: str, path: str) -> None:
        if self.__popup is not None:
            try:
                with Image.open(path) as cover:
                    self.__popup.set_cover(key, cover.convert("RGB"))
            except OSError as exc:
                print(f"No se pudo leer una carátula recién bajada: {exc}")

    def __search_by_hand(self, text: str) -> None:
        self.__popup.show_rows((), f"Buscando «{text}»…")
        popup = self.__popup

        def _show(rows: Sequence[PickRow], status: str) -> None:
            if popup is self.__popup:
                popup.show_rows(rows, status)

        self._search_by_hand(text, _show, lambda key, cover: popup is self.__popup and popup.set_cover(key, cover))

    def __pick(self, key: str) -> None:
        links = self._links()
        known = next((link for link in links if self._key_of(link) == key), None)
        wrong = links[0] if self.__is_correcting and links and not links[0].is_none and (len(links) == 1 or self._is_main(links[0])) else None
        self.__close_popup()
        if wrong is not None and self._key_of(wrong) != key:
            self._bridge.reject(wrong)
        if known is not None:
            self._panel.show(PanelState(PanelStatus.SEARCHING))
            self._choose(known, self._on_done)
        else:
            self._pick(key)
            self.refresh()

    def __say_none(self) -> None:
        self.__close_popup()
        self._say_none()
        self.refresh()

    def __close_popup(self) -> None:
        popup, self.__popup = self.__popup, None
        if popup is not None:
            # after() porque se llama desde un clic suyo.
            popup.after(0, popup.destroy)

    # ------------------------------------------------------------------
    # Lo propio de cada lado
    # ------------------------------------------------------------------
    def _waiting_text(self) -> str:
        """:return: Lo que se dice mientras se busca, o vacío para lo de siempre."""
        return ""

    @property
    @abstractmethod
    def _key(self):
        """:return: Lo que distingue esta búsqueda de otras en marcha."""

    @property
    @abstractmethod
    def _title(self) -> str:
        """:return: El título por el que empezar a buscar a mano."""

    @abstractmethod
    def _links(self) -> List[MediaLink]: ...

    @abstractmethod
    def _find(self, on_done: Callable[[Optional[str]], None]) -> None: ...

    @abstractmethod
    def _choose(self, link: MediaLink, on_done: Callable[[Optional[str]], None]) -> None: ...

    @abstractmethod
    def _pick(self, key: str) -> None:
        """Guarda una de las que ha dado la búsqueda a mano."""

    @abstractmethod
    def _say_none(self) -> None: ...

    @abstractmethod
    def _search_by_hand(self, text: str, show: Callable[[Sequence[PickRow], str], None],
                        on_cover: Callable[[str, Image.Image], None]) -> None: ...

    @staticmethod
    @abstractmethod
    def _key_of(link: MediaLink) -> str: ...

    @staticmethod
    @abstractmethod
    def _is_main(link: MediaLink) -> bool: ...

    @staticmethod
    @abstractmethod
    def _was_searched(links: Sequence[MediaLink]) -> bool:
        """:return: Si se ha preguntado desde este lado, y por tanto se conocen todas."""

    def _options(self, links: List[MediaLink]) -> List[MediaLink]:
        """:return: Entre cuáles se da a elegir en el panel."""
        return links

    @abstractmethod
    def _several_text(self, number: int) -> str: ...

    @abstractmethod
    def _missing(self, link: MediaLink) -> Optional[Tuple[str, str]]:
        """:return: Título y texto si se sabe cuál es pero no se puede abrir; None si se puede."""

    @abstractmethod
    def _item(self, link: MediaLink) -> Counterpart: ...

    @abstractmethod
    def _cover_path(self, link: MediaLink) -> Optional[str]: ...

    @abstractmethod
    def _cover_source(self, link: MediaLink) -> Tuple[str, str, Dict[str, str], str]:
        """:return: Dónde guardar su carátula, de dónde sale, con qué cabeceras y a qué sitio se pide."""

    @abstractmethod
    def _open(self, link: MediaLink, resume: bool) -> None: ...


class MangaSide(_Side):
    """El manga de un anime, en la ficha del anime."""

    noun = "manga"
    pick_texts = PickTexts("¿Cuál es su manga?", "El que elijas será el de siempre, y no volveremos a cambiarlo.",
                           "Título del manga", "No tiene manga", "book")

    def __init__(self, hub, panel: CounterpartPanel, anime: AnimeRef, history: History):
        self.__anime = anime
        #: Lo último que ha dado la búsqueda a mano, por su clave.
        self.__found: Dict[str, FoundWork] = {}
        super().__init__(hub, panel, history)

    @property
    def _key(self):
        return self.__anime.key

    @property
    def _title(self) -> str:
        return self.__anime.title

    def _waiting_text(self) -> str:
        catalog, manager = self._hub.catalog, self._hub.provider_mgr
        is_first = any(map(catalog.is_unprepared, manager.list_providers()))
        return f"La primera vez tarda {catalog.first_wait_text()}. Puedes seguir usando la ficha." if is_first else ""

    def _links(self) -> List[MediaLink]:
        return self._bridge.mangas_of(self.__anime)

    def _find(self, on_done) -> None:
        self._bridge.find_manga(self.__anime, on_done)

    def _choose(self, link: MediaLink, on_done) -> None:
        self._bridge.choose_manga(self.__anime, link, on_done)

    def _pick(self, key: str) -> None:
        self._bridge.pick_manga(self.__anime, self.__found[key])

    def _say_none(self) -> None:
        self._bridge.say_no_manga(self.__anime)

    def _search_by_hand(self, text: str, show, on_cover) -> None:
        def _on_state(state: SearchState) -> None:
            works = self._hub.adult_filter.shown_works(state.works)
            self.__found = {work.key: work for work in works}
            index, source = self._hub.last_library, self._hub.catalog_source
            rows = [PickRow(work.key, work.infos[0].title, self.__detail_of(work),
                            source.cover_of(work.infos, index.find(work.infos[0])[0]),
                            is_adult=self._hub.is_marked_adult(work.infos)) for work in works]
            names = [self._hub.provider_mgr.get_provider_name(provider_id) for provider_id in state.waiting]
            status = plural(len(rows), "obra", "obras") if rows else "" if names else f"Ningún sitio tiene «{text}»."
            if names:
                status += f"{' · ' if status else ''}Esperando a {join_names(names)}…"
            show(rows, status)
            if not state.waiting:
                items = source.with_library(source.found_items(works))
                source.load_covers([item for item in items if item.poster_path is None], on_cover)

        self._hub.catalog.search(text, (), MangaOrder.RELEVANCE, 1, _on_state)

    def __detail_of(self, work: FoundWork) -> str:
        info = work.infos[0]
        sites = join_names([self._hub.provider_mgr.get_provider_name(one.provider_id) for one in work.infos])
        last = f"hasta el {chapter_number(work.last_chapter)}" if work.last_chapter else ""
        return " · ".join(filter(None, (people_text(info.authors, info.artists), last, sites)))

    @staticmethod
    def _key_of(link: MediaLink) -> str:
        return link.target

    @staticmethod
    def _is_main(link: MediaLink) -> bool:
        return link.is_primary

    @staticmethod
    def _was_searched(links: Sequence[MediaLink]) -> bool:
        # Los mangas de un anime se conocen todos a la vez; los que llegan desde el otro lado, de uno en uno, bastan.
        return True

    def _several_text(self, number: int) -> str:
        return f"Hay {_NUMBERS.get(number, number)}. El que elijas será el de siempre."

    def _missing(self, link: MediaLink) -> Optional[Tuple[str, str]]:
        if link.manga_id or self._bridge.record_of(link) is not None:
            return None
        return "No está en español", f"Su manga es «{link.title}», pero no lo tiene ninguno de los sitios."

    def _item(self, link: MediaLink) -> Counterpart:
        record = self._bridge.record_of(link)
        infos = [] if link.manga_provider_id is None else [MangaInfo(link.manga_id or "", link.title or "", "", provider_id=link.manga_provider_id)]
        is_adult = self._hub.is_marked_adult(infos, record)
        if record is None:
            return Counterpart(self._key_of(link), link.title or "", link.detail or "", self._cover_path(link), "Leer el manga", is_adult)
        detail, is_started = self.__progress(record)
        return Counterpart(self._key_of(link), record.title, detail, self._cover_path(link), "Seguir leyendo" if is_started else "Leer el manga",
                           is_adult)

    def __progress(self, record: MangaRecord) -> Tuple[str, bool]:
        """:return: «Leyendo · capítulo 49 de 89», y si hay por dónde seguir."""
        seal, upcoming = seal_of(record), record.next_chapter() if record.total_count else None
        status = self._hub.library_source.texts.statuses.get(seal, "Sin guardar")
        is_started = upcoming is not None and (record.read_count > 0 or upcoming[1] is not None)
        if is_started:
            where = f"capítulo {chapter_number(upcoming[0])} de {record.total_count}"
        elif record.read_count:
            where = f"{record.read_count} de {record.total_count} leídos"
        else:
            where = chapters_text(record.total_count) if record.total_count else ""
        return " · ".join(filter(None, (status, where))), is_started

    def __info_of(self, link: MediaLink) -> MangaInfo:
        return MangaInfo(link.manga_id or "", link.title or "", "", link.cover_url, external_ids=ExternalIds(anilist=link.anilist_manga_id),
                         provider_id=link.manga_provider_id)

    def _cover_path(self, link: MediaLink) -> Optional[str]:
        record = self._bridge.record_of(link)
        infos = [self.__info_of(link)] if link.manga_id else []
        path = self._hub.catalog_source.cover_of(infos, record)
        if path is None:
            path = self._cover_source(link)[0]
        return path if os.path.exists(path) else None

    def _cover_source(self, link: MediaLink) -> Tuple[str, str, Dict[str, str], str]:
        if link.manga_id and link.manga_provider_id in self._hub.provider_mgr.list_providers():
            request = self._hub.catalog.cover_request(None, self.__info_of(link))
            return request.path, request.url, request.headers, request.site
        return self._hub.covers.catalog_path("anilist", link.target), link.cover_url or "", {}, "anilist"

    def _open(self, link: MediaLink, resume: bool) -> None:
        record, history = self._bridge.record_of(link), self._history()
        self._hub.main_window.enter_media(MediaType.MANGA)
        if record is None:
            self._hub.open_found([self.__info_of(link)], history=history)
            return
        upcoming = record.next_chapter() if resume and self.__progress(record)[1] else None
        self._hub.open_work(record.id, upcoming[0] if upcoming is not None else None, history=history, read=upcoming is not None)


class AnimeSide(_Side):
    """El anime de un manga, en la ficha del manga."""

    noun = "anime"
    pick_texts = PickTexts("¿Cuál es su anime?", "El que elijas será el de siempre, y no volveremos a cambiarlo.",
                           "Título del anime", "No tiene anime", "play")

    def __init__(self, hub, panel: CounterpartPanel, manga: Callable[[], MangaRef], history: History):
        """
        :param manga: Devuelve el manga de la ficha: mientras se mira puede pasar a estar guardado.
        """
        self.__manga = manga
        self.__found: Dict[str, AnimeInfo] = {}
        self.__window = hub.main_window
        self.__is_painting = False
        #: La biblioteca, mientras se pinta el panel: se consulta varias veces por anime.
        self.__library: Optional[List[AnimeRecord]] = None
        super().__init__(hub, panel, history)

    def refresh(self) -> None:
        self.__is_painting = True
        try:
            super().refresh()
        finally:
            self.__is_painting, self.__library = False, None

    @property
    def _key(self):
        return self.__manga().key

    @property
    def _title(self) -> str:
        return self.__manga().title

    def _links(self) -> List[MediaLink]:
        return self._bridge.animes_of(self.__manga())

    def _find(self, on_done) -> None:
        self._bridge.find_anime(self.__manga(), on_done)

    def _choose(self, link: MediaLink, on_done) -> None:
        self._bridge.choose_anime(self.__manga(), link, on_done)

    def _pick(self, key: str) -> None:
        self._bridge.pick_anime(self.__manga(), self.__found[key])

    def _say_none(self) -> None:
        self._bridge.say_no_anime(self.__manga())

    def _search_by_hand(self, text: str, show, on_cover) -> None:
        manager, covers = self.__window.anime_provider_mgr, self._hub.covers

        def _on_found(animes: List[AnimeInfo]) -> None:
            self.__found = {f"{info.provider_id.value}:{info.id}": info for info in animes}
            paths = {key: self.__poster_path(info) for key, info in self.__found.items()}
            show([PickRow(key, info.title, manager.get_provider_name(info.provider_id), path if os.path.exists(path) else None)
                  for (key, info), path in zip(self.__found.items(), paths.values())],
                 plural(len(animes), "anime", "animes") if animes else f"No ha aparecido ningún anime que se llame «{text}».")

            def _on_ready(request: CoverRequest) -> None:
                with Image.open(request.path) as cover:
                    self._hub.post(on_cover, request.key, cover.convert("RGB"))

            covers.fetch([CoverRequest(key, paths[key], info.poster or "", {}, info.provider_id.value)
                          for key, info in self.__found.items()], _on_ready)

        def _search() -> None:
            self._hub.post(_on_found, manager.search_animes_by_query(text)[0])

        start_thread(_search)

    def __poster_path(self, info: AnimeInfo) -> str:
        return (find_cached_poster_path(str(info.id))
                or self._hub.covers.catalog_path(f"anime-{info.provider_id.value}", str(info.id)))

    @staticmethod
    def _key_of(link: MediaLink) -> str:
        return f"{link.key[0]}:{link.anime_id}"

    @staticmethod
    def _is_main(link: MediaLink) -> bool:
        return link.is_main_anime

    @staticmethod
    def _was_searched(links: Sequence[MediaLink]) -> bool:
        return any(link.is_main_anime or link.anime_provider_id is None for link in links)

    def _options(self, links: List[MediaLink]) -> List[MediaLink]:
        # Sin una principal hay dos series distintas, y van delante; el resto son sus temporadas y especiales.
        return links[:2]

    def _several_text(self, _number: int) -> str:
        return "Hay más de una serie. La que elijas será la de siempre."

    def _missing(self, link: MediaLink) -> Optional[Tuple[str, str]]:
        if link.anime_provider_id is not None:
            return None
        if link.starts_at and link.starts_at > date.today().isoformat()[:len(link.starts_at)]:
            when = f"Se estrena en {link.starts_at[:4]}." if link.starts_at != UNDATED else "Todavía no tiene fecha."
            return "Aún no se ha estrenado", f"«{link.anime_title}» está anunciado. {when}"
        return "No está en los proveedores", f"Su anime es «{link.anime_title}», pero no lo tiene ninguno."

    def __record_of(self, link: MediaLink) -> Optional[AnimeRecord]:
        """:return: La fila del anime en la biblioteca, venga del proveedor que venga."""
        if link.anime_provider_id is not None:
            record = self.__window.animes_persistence.get_anime_by_anime_id(link.anime_id)
            if record is not None:
                return record
        if self.__is_painting and self.__library is None:
            self.__library = self.__window.animes_persistence.get_all_animes()
        return self._bridge.saved_anime([link.anime_title or ""], self.__library)

    def _item(self, link: MediaLink) -> Counterpart:
        record = self.__record_of(link)
        if record is None:
            return Counterpart(self._key_of(link), link.anime_title or "", link.anime_detail or "", self._cover_path(link), "Ver el anime")
        upcoming, total, _ = resume_progress(record)
        status: Optional[LibraryStatus] = library_status(record)
        is_started = bool(record.watched_episodes) and upcoming is not None
        where = (f"episodio {upcoming} de {total}" if is_started and total else
                 plural(total, "episodio", "episodios") if total else "")
        detail = " · ".join(filter(None, (StatusPill.text(status) if status is not None else "Sin guardar", where)))
        return Counterpart(self._key_of(link), record.title, detail, self._cover_path(link), "Seguir viendo" if is_started else "Ver el anime")

    def _cover_path(self, link: MediaLink) -> Optional[str]:
        record = self.__record_of(link)
        path = find_cached_poster_path(str(record.anime_id if record is not None else link.anime_id)) or self._cover_source(link)[0]
        return path if os.path.exists(path) else None

    def _cover_source(self, link: MediaLink) -> Tuple[str, str, Dict[str, str], str]:
        site = link.anime_provider_id.value if link.anime_provider_id is not None else "anilist"
        return self._hub.covers.catalog_path(f"anime-{site}", link.anime_id), link.anime_cover_url or "", {}, site

    def _open(self, link: MediaLink, resume: bool) -> None:
        record, history, window = self.__record_of(link), self._history(), self.__window
        window.enter_media(MediaType.ANIME, waiting_for=record.title if record is not None else link.anime_title or "", history=history)
        # Si no se puede abrir, se vuelve a la ficha de la que se venía en vez de dejar la página a medias.
        go_back = lambda: history[-1].reopen(history[:-1])  # noqa: E731
        if record is not None:
            episode = resume_progress(record)[0] if resume and record.watched_episodes else None
            open_saved_anime(window, record.anime_id, focus_episode=episode, history=history, on_failed=go_back)
        else:
            open_found_anime(window, link.anime_id, link.anime_provider_id, history, self._bridge.sheet_of(link), go_back)
