__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "anime_source.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El anime, tal y como lo reciben las vistas: su biblioteca y su catálogo.

Es el único sitio que traduce ``AnimeRecord`` y ``AnimeInfo`` al modelo neutro, y el
que sabe qué ficha abre cada clic. Quien abra algo que puede estar guardado tiene
que pasar su fila a la ficha: el slug de otro proveedor crearía una duplicada.
"""

import os

from dataclasses import dataclass, replace
from enum import Enum
from typing import Callable, Dict, Hashable, Iterable, List, Optional, Sequence, Tuple

import customtkinter as ctk

from APIs.common.animeProviderMgr import AnimeProviderManager
from APIs.common.models import AnimeGenreFilter, AnimeInfo, AnimeOrderFilter, MediaType
from dataPersistence.animesPersistence import AnimeRecord
from dataPersistence.library_status import LibraryStatus
from gui.anime_window import (AnimeWindowViewer, find_saved_duplicate, library_status, open_saved_anime,
                              show_anime_info_error, sync_saved_posters_async)
from gui.components.status_pill import StatusPill
from gui.library_item import (LibraryItem, NewsItem, Progress, ResumeItem, StartContent, news_caption, sort_pending,
                              statuses_of)
from gui.media_mode import DestinationKey
from gui.media_source import (CatalogItem, CatalogSource, EmptyTexts, HomeState, LibrarySource, MediaFace,
                              MediaTexts, SearchPage, SearchRequest)
from gui.theme import ANIME_ACCENT
from utils.threads import start_thread
from utils.utils import (download_animes_poster, find_cached_poster_path, find_cached_poster_paths,
                         get_resource_path, load_dual_image, refactor_genre_text)

_TITLES = {
    DestinationKey.HOME:       "Nuevos lanzamientos",
    DestinationKey.FAVOURITES: "Favoritos",
    DestinationKey.WATCHING:   "Viendo",
    DestinationKey.PENDING:    "Pendientes",
    DestinationKey.FINISHED:   "Finalizados",
    DestinationKey.SEARCH:     "Buscar",
}

#: Fichero del icono de cada vista. Son bicolores y valen para los dos temas:
#: viendo_light/dark.png y pendientes_light/dark.png son todos de tinta negra.
_ICONS = {
    DestinationKey.HOME:       "recientes.png",
    DestinationKey.FAVOURITES: "favoritos.png",
    DestinationKey.WATCHING:   "viendo.png",
    DestinationKey.PENDING:    "pendientes.png",
    DestinationKey.FINISHED:   "finalizados.png",
    DestinationKey.SEARCH:     "buscar.png",
}

_TEXTS = MediaTexts(
    titles=_TITLES,
    statuses={status: StatusPill.text(status) for status in LibraryStatus},
    empty={
        # El hueco de la portada no significa «no tienes nada»: el catálogo no es del
        # usuario, así que una lista vacía es que ningún proveedor respondió.
        DestinationKey.HOME: EmptyTexts(
            "No se han podido cargar los estrenos",
            "Ningún proveedor ha respondido. Comprueba la conexión, o prueba con otro desde la barra lateral.",
            "Reintentar"),
        DestinationKey.FAVOURITES: EmptyTexts(
            "Todavía no has marcado ningún favorito",
            "Marca uno con el corazón desde su ficha y aparecerá aquí.",
            "Ir a Nuevos lanzamientos", DestinationKey.HOME),
        DestinationKey.WATCHING: EmptyTexts(
            "No tienes nada a medias",
            "Marca un anime como «Viendo» desde su ficha y aparecerá aquí.",
            "Ir a Pendientes", DestinationKey.PENDING),
        DestinationKey.PENDING: EmptyTexts(
            "No tienes nada en la cola",
            "Marca un anime como «Pendiente» desde su ficha y aparecerá aquí.",
            "Buscar un anime", DestinationKey.SEARCH),
        DestinationKey.FINISHED: EmptyTexts(
            "Aún no has terminado ninguno",
            "Los que marques como finalizados desde su ficha se archivan aquí.",
            "Ir a Viendo", DestinationKey.WATCHING),
    },
    resume_band="RETOMAR DONDE LO DEJASTE",
    side_panel="LO ÚLTIMO QUE VEÍAS",
    start="Empezar",
    no_match="Ningún anime de esta pestaña coincide con la búsqueda",
    one_work="anime",
    many_works="animes",
    units="Episodios",
    no_news_title="Ningún episodio nuevo",
    no_news_text="Cuando salga uno de lo que estás viendo o tienes pendiente, aparecerá aquí.",
    search_placeholder="Buscar un anime…",
    search_intro="Busca por título, o elige un género para explorar el catálogo",
    searching="Buscando animes…"
)


def resume_progress(anime_record: AnimeRecord) -> Tuple[Optional[int], int, float]:
    """Calcula por dónde iba el usuario en un anime guardado.

    Los episodios de una fila vienen en orden descendente, así que el siguiente no
    es el primero de la lista.

    :return: Tupla (siguiente episodio, total, fracción vista). El siguiente es None
        cuando ya están todos vistos, y el total vale 0 si la fila no tiene episodios.
    """
    episodes = sorted(set(anime_record.episodes))
    watched = set(anime_record.watched_episodes)

    if not episodes:
        # Sin lista de episodios lo único fiable es el último visto. Se ofrece el
        # siguiente sin prometer un total que no se conoce.
        next_episode = (anime_record.last_watched_episode or 0) + 1
        return next_episode, 0, 0.0

    watched_known = watched & set(episodes)
    next_episode = next((episode for episode in episodes if episode not in watched_known), None)
    return next_episode, len(episodes), len(watched_known) / len(episodes)


def _plural(number: int, one: str, many: str) -> str:
    """:return: «1 anime» o «N animes»."""
    return f"{number} {one if number == 1 else many}"


def _count(number: int) -> str:
    """:return: «1 episodio» o «N episodios»."""
    return _plural(number, "episodio", "episodios")


def _progress(anime_record: AnimeRecord) -> Progress:
    """Compone los números y las frases del progreso de una fila."""
    next_episode, total, fraction = resume_progress(anime_record)
    done = len(set(anime_record.watched_episodes) & set(anime_record.episodes))
    last_watched = anime_record.last_watched_episode or 0

    if total:
        caption = f"{done} de {total} episodios"
    else:
        caption = f"Último visto: episodio {last_watched}" if last_watched else "Sin episodios registrados"

    if next_episode is None:
        next_caption = f"Lo has visto entero · {_count(total)}"
    elif total:
        next_caption = f"Siguiente: episodio {next_episode} de {total}"
    else:
        next_caption = f"Siguiente: episodio {next_episode}"

    return Progress(
        done=done,
        total=total,
        marked=len(anime_record.watched_episodes),
        fraction=fraction,
        caption=caption,
        next_caption=next_caption,
        left_caption=(f"Lo dejaste en el episodio {last_watched}" if last_watched
                      else "Todavía no has visto ningún episodio"),
        # Sin nada visto no se abrevia con «Episodio 0»: ese episodio no existe y se
        # leería como un dato, no como un «aún no has empezado».
        left_short=f"Episodio {last_watched}" if last_watched else "Sin empezar",
        row_action=None if next_episode is None else f"Episodio {next_episode} →",
        resume_action="Abrir la ficha" if next_episode is None else f"Seguir por el {next_episode}",
        length=_count(total) if total else ""
    )


def library_items(anime_records: Iterable[AnimeRecord], provider_mgr: AnimeProviderManager) -> List[LibraryItem]:
    """Traduce filas de la biblioteca de anime al modelo neutro.

    :param anime_records: Filas en el orden en que se quieren.
    :param provider_mgr: Gestor de donde sale el nombre del proveedor de cada fila.
    :return: Un ítem por fila, en el mismo orden.
    """
    records = list(anime_records)
    poster_paths = find_cached_poster_paths([record.anime_id for record in records])
    return [
        LibraryItem(
            media=MediaType.ANIME,
            key=str(record.anime_id),
            title=record.title,
            alt_titles=(),
            genres=tuple(record.genres or ()),
            poster_path=poster_path,
            provider_name="" if record.provider_id is None else provider_mgr.get_provider_name(record.provider_id),
            statuses=statuses_of(record),
            rating=record.rating,
            progress=_progress(record)
        )
        for record, poster_path in zip(records, poster_paths)
    ]


def match_animes_from_search(anime_records: Sequence[AnimeRecord],
                             search_results: Sequence[AnimeInfo]) -> List[AnimeRecord]:
    """Traduce resultados de una búsqueda web a los animes guardados que corresponden.

    Empareja primero por slug y, si no, por título normalizado (mismo criterio
    y umbral que resolve_anime_in_provider), porque el slug solo coincide si
    la fila la guardó el mismo proveedor que acaba de responder.

    :param anime_records: Filas guardadas entre las que buscar.
    :param search_results: Resultados devueltos por el proveedor.
    :return: Filas guardadas que corresponden, sin repetidos, en el orden del proveedor.
    """
    if not search_results:
        return []

    records_by_slug = {str(record.anime_id): record for record in anime_records}
    matches: List[AnimeRecord] = []
    already_matched = set()
    for result in search_results:
        record: Optional[AnimeRecord] = records_by_slug.get(str(result.id))
        if record is None:
            for candidate in anime_records:
                if AnimeProviderManager.title_similarity(result.title, candidate.title) >= AnimeProviderManager.TITLE_MATCH_THRESHOLD:
                    record = candidate
                    break
        if record is not None and record.anime_id not in already_matched:
            already_matched.add(record.anime_id)
            matches.append(record)
    return matches


class _AnimeFace(MediaFace):
    """Textos, acento e iconos del anime."""

    media = MediaType.ANIME
    texts = _TEXTS
    accent = ANIME_ACCENT

    def icon(self, destination: DestinationKey, size: Tuple[int, int]) -> ctk.CTkImage:
        path = os.path.join(get_resource_path("resources/images/utils"), _ICONS[destination])
        return load_dual_image(path, path, size)


class AnimeLibrarySource(_AnimeFace, LibrarySource):
    """La biblioteca de anime del usuario."""

    def __init__(self, main_window):
        """
        :param main_window: Hub, del que salen la persistencia, los proveedores y el refresco.
        """
        self.__main_window = main_window
        self.__provider_mgr: AnimeProviderManager = main_window.anime_provider_mgr
        self.__persistence = main_window.animes_persistence
        self.__preferences = main_window.user_persistence
        self.__news = main_window.episode_news
        #: Última lectura de cada fila, por ``anime_id``.
        self.__records: Dict[str, AnimeRecord] = {}
        self.__listeners: List[Callable[[LibraryItem], None]] = []
        main_window.episode_refresher.subscribe(self.__on_episodes_refreshed)

    def __to_items(self, anime_records: Sequence[AnimeRecord]) -> List[LibraryItem]:
        self.__records.update((str(record.anime_id), record) for record in anime_records)
        return library_items(anime_records, self.__provider_mgr)

    def __records_of(self, items: Sequence[LibraryItem]) -> List[AnimeRecord]:
        return [self.__records[item.key] for item in items]

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------
    def items(self, status: LibraryStatus) -> List[LibraryItem]:
        read = {
            LibraryStatus.FAVOURITE: self.__persistence.get_favourite_animes,
            LibraryStatus.WATCHING:  self.__persistence.get_watching_animes,
            LibraryStatus.FINISHED:  self.__persistence.get_finished_animes,
            LibraryStatus.PENDING:   self.__persistence.get_pending_animes,
        }[status]
        return self.__to_items(read())

    def recent_keys(self) -> List[str]:
        return self.__preferences.get_last_watched_ids()

    def recently_opened(self) -> List[LibraryItem]:
        records = (self.__persistence.get_anime_by_anime_id(anime_id) for anime_id in self.recent_keys())
        return self.__to_items([record for record in records if record is not None])

    def subtitle(self, destination: DestinationKey, items: Sequence[LibraryItem]) -> str:
        total = len(items)
        if destination is DestinationKey.WATCHING:
            text = f"{_plural(total, 'anime', 'animes')} a medias"
            pending = sum(item.progress.total - item.progress.done for item in items if item.progress.total)
            return f"{text} · {_count(pending)} pendiente{'' if pending == 1 else 's'}" if pending else text

        if destination is DestinationKey.PENDING:
            text = f"{_plural(total, 'anime', 'animes')} en cola"
            # Solo suman las filas de las que se sabe: prometer un total inventado sería peor.
            episodes = sum(item.progress.total for item in items)
            return f"{text} · {_count(episodes)}" if episodes else text

        text = _plural(total, "anime", "animes")
        if destination is DestinationKey.FAVOURITES:
            rated = sum(1 for item in items if item.rating is not None)
            return f"{text} · {_plural(rated, 'calificado', 'calificados')}" if rated else text

        # «Finalizados» suma lo marcado, que es el número que enseña cada sello.
        watched = sum(item.progress.marked for item in items)
        return f"{text} · {_count(watched)} visto{'' if watched == 1 else 's'}" if watched else text

    # ------------------------------------------------------------------
    # «Inicio»
    # ------------------------------------------------------------------
    def start_content(self) -> StartContent:
        watching, pending = self.__persistence.get_watching_animes(), self.__persistence.get_pending_animes()
        self.__news.follow([*watching, *pending])
        known = {str(record.anime_id): record for record in [*watching, *pending]}
        recent = [known.get(anime_id) or self.__persistence.get_anime_by_anime_id(anime_id) for anime_id in self.recent_keys()]
        # Lo que se dejó en la cola o se dio por terminado no está a medias, aunque se abriera hace poco.
        recent = [record for record in recent if record is not None and not (record.is_pending or record.is_finished)]
        recent_ids = {record.anime_id for record in recent}
        rest = [record for record in watching if record.anime_id not in recent_ids]
        ongoing = [record for record in [*recent, *sorted(rest, key=lambda record: not record.watched_episodes)]
                   if resume_progress(record)[0] is not None]

        records = {record.anime_id: record for record in [*recent, *watching, *pending]}
        items = dict(zip(records, self.__to_items(list(records.values()))))
        news = {anime_id: self.__news.new_episodes(record) for anime_id, record in records.items()}
        return StartContent(
            resume=tuple(self.__resume_item(record, items[record.anime_id], len(news[record.anime_id])) for record in ongoing),
            news=tuple(NewsItem(items[record.anime_id], self.__news_text(record, news[record.anime_id]))
                       for record in [*watching, *pending] if news[record.anime_id]),
            pending=tuple(sort_pending([items[record.anime_id] for record in pending], self.get_order(DestinationKey.PENDING))),
            ongoing=len(watching)
        )

    @staticmethod
    def __resume_item(anime_record: AnimeRecord, item: LibraryItem, new: int) -> ResumeItem:
        next_episode, total, fraction = resume_progress(anime_record)
        return ResumeItem(item, f"Episodio {next_episode} de {total}" if total else f"Episodio {next_episode}", fraction,
                          _plural(new, "nuevo", "nuevos") if new else "")

    @staticmethod
    def __news_text(anime_record: AnimeRecord, new: List[int]) -> str:
        last = anime_record.last_watched_episode or 0
        ahead = sum(1 for episode in set(anime_record.episodes) - set(anime_record.watched_episodes) if episode > last)
        return news_caption(f"Episodio {new[-1]}", f"{_count(len(new))}, hasta el {new[-1]}", len(new), anime_record.is_pending,
                            ahead, str(last) if last else "")

    def check_news(self, retry: bool = False) -> None:
        refresher = self.__main_window.episode_refresher
        if retry:
            refresher.forget_failures()
        refresher.refresh([*self.__persistence.get_watching_animes(), *self.__persistence.get_pending_animes()])

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def open(self, key: str, at_next: bool = False, on_failed: Optional[Callable[[], None]] = None) -> None:
        # Sin forzar el orden ascendente, al revés que start(): con un anime largo
        # servido de mayor a menor, forzarlo dejaría fuera de los primeros de la lista
        # el episodio por el que va el usuario.
        focus_episode = resume_progress(self.__records[key])[0] if at_next else None
        open_saved_anime(self.__main_window, key, focus_episode=focus_episode, on_failed=on_failed)

    def start(self, key: str) -> None:
        # El AnimeInfo se construye desde la fila guardada, no desde datos del
        # proveedor: su anime_id es el slug del sitio que la guardó, y usar otro
        # insertaría una fila nueva en vez de mover ésta.
        anime_record = self.__records[key]
        anime_info = AnimeInfo(
            id=anime_record.anime_id,
            title=anime_record.title,
            poster=anime_record.poster_url,
            synopsis=anime_record.synopsis,
            genres=anime_record.genres,
            provider_id=anime_record.provider_id
        )
        if not self.__persistence.update_anime_to_watching(anime_info):
            print(f"No se pudo mover {anime_record.title!r} a «Viendo»")
            return
        print(f"{anime_record.title} movido de pendientes a viendo.")

        sync_saved_posters_async(self.__persistence, anime_info)
        # Los contadores de la barra salen de estas listas, que solo se llenan al arrancar.
        self.__main_window.pending_animes = self.__persistence.get_pending_animes()
        self.__main_window.watching_animes = self.__persistence.get_watching_animes()
        self.__main_window.refresh_sidebar_counts()
        # El episodio sale de resume_progress() y no de un 1 fijo: si el anime
        # volvió a la cola a medias, «Empezar» sigue por donde se dejó.
        # force_ascending garantiza que detrás vayan el 2 y el 3 aunque el
        # proveedor sirva la lista al revés.
        open_saved_anime(self.__main_window, key, focus_episode=resume_progress(anime_record)[0],
                         force_ascending=True)

    def set_rating(self, key: str, rating: Optional[int]) -> bool:
        return self.__persistence.update_anime_rating(key, rating)

    def get_order(self, destination: DestinationKey) -> str:
        if destination is DestinationKey.FAVOURITES:
            return self.__preferences.get_favourites_order()
        return self.__preferences.get_pending_order()

    def set_order(self, destination: DestinationKey, order: str) -> None:
        if destination is DestinationKey.FAVOURITES:
            self.__preferences.set_favourites_order(order)
        else:
            self.__preferences.set_pending_order(order)

    # ------------------------------------------------------------------
    # Refresco y búsqueda
    # ------------------------------------------------------------------
    def refresh(self, items: Sequence[LibraryItem], urgent: bool = False) -> None:
        self.__main_window.episode_refresher.refresh(self.__records_of(items), urgent=urgent)

    def subscribe(self, listener: Callable[[LibraryItem], None]) -> None:
        self.__listeners.append(listener)

    def __on_episodes_refreshed(self, anime_record: AnimeRecord) -> None:
        """Reparte entre las vistas una fila cuyos episodios han cambiado."""
        item = self.__to_items([anime_record])[0]
        for listener in list(self.__listeners):
            listener(item)

    def search_online(self, text: str, items: Sequence[LibraryItem],
                      on_found: Callable[[List[str]], None]) -> None:
        anime_records = self.__records_of(items)

        def _search():
            # strict: la pregunta es a su proveedor, no a cualquiera que tenga algo parecido.
            search_results, _ = self.__provider_mgr.search_animes_by_query(text, strict=True)
            matches = match_animes_from_search(anime_records, search_results)
            self.__main_window.after(0, on_found, [str(record.anime_id) for record in matches])

        start_thread(_search)


@dataclass(frozen=True)
class _FoundAnime:
    """Un resultado de búsqueda y la fila con la que está guardado, si lo está."""

    info: AnimeInfo
    record: Optional[AnimeRecord] = None


class AnimeCatalogSource(_AnimeFace, CatalogSource):
    """Los estrenos y el buscador de los proveedores de anime.

    En «Buscar», el sello «ya lo tienes» se resuelve en local y sin petición extra:
    la biblioteca entera cabe en memoria.
    """

    #: Texto de cada criterio de orden. Vive aquí y no en el enum porque es texto de
    #: interfaz: renombrar una opción no puede cambiar lo que se le pide al proveedor.
    __ORDERS: Dict[str, str] = {
        AnimeOrderFilter.POR_DEFECTO.value:     "Orden: por defecto",
        AnimeOrderFilter.ALFABÉTICAMENTE.value: "Orden: alfabético",
        AnimeOrderFilter.CALIFICACIÓN.value:    "Orden: calificación",
    }

    def __init__(self, main_window):
        """
        :param main_window: Hub, que guarda los estrenos y la última búsqueda.
        """
        self.__main_window = main_window
        self.__provider_mgr: AnimeProviderManager = main_window.anime_provider_mgr
        self.__persistence = main_window.animes_persistence

    # ------------------------------------------------------------------
    # Portada
    # ------------------------------------------------------------------
    def home(self) -> HomeState:
        recent_animes = self.__main_window.recent_animes
        items = [CatalogItem(key=str(anime.id), title=anime.title,
                             poster_path=os.path.join(self.__main_window.images_path, f"{anime.id}.jpg"))
                 for anime in recent_animes]
        # El proveedor se enseña porque el catálogo es suyo.
        subtitle = _plural(len(recent_animes), "estreno", "estrenos")
        provider_id = self.__provider_mgr.get_default_provider_id()
        if provider_id is not None:
            subtitle = f"{subtitle} · {self.__provider_mgr.get_provider_name(provider_id)}"
        if self.__main_window.is_waiting_for_recent_animes:
            return HomeState(items, "Pidiendo los estrenos…", is_loading=True)
        return HomeState(items, subtitle)

    def reload_home(self) -> None:
        self.__main_window.retry_recent_animes()

    # ------------------------------------------------------------------
    # Buscador
    # ------------------------------------------------------------------
    @property
    def last_search(self) -> Optional[SearchPage]:
        return self.__main_window.last_search_instance

    @last_search.setter
    def last_search(self, page: Optional[SearchPage]) -> None:
        self.__main_window.last_search_instance = page

    def genres(self) -> List[Enum]:
        return list(AnimeGenreFilter)

    def orders(self) -> Dict[str, str]:
        return self.__ORDERS

    def search(self, request: SearchRequest, on_page: Callable[[SearchPage], None]) -> None:
        def _search():
            if request.text:
                animes, last_page = self.__provider_mgr.search_animes_by_query(request.text, request.page)
            else:
                animes, last_page = self.__provider_mgr.search_animes_by_genres_and_order(
                    list(request.genres), request.order, request.page)
            download_animes_poster(get_resource_path("resources/images/search"), animes)
            items = [CatalogItem(key=str(anime.id), title=anime.title, payload=_FoundAnime(anime)) for anime in animes]
            self.__main_window.after(0, on_page, SearchPage(request, items, last_page))

        start_thread(_search)

    def with_library(self, items: Sequence[CatalogItem]) -> List[CatalogItem]:
        saved_records = self.__persistence.get_all_animes()
        saved_by_slug = {str(record.anime_id): record for record in saved_records}
        completed: List[CatalogItem] = []
        for item in items:
            anime = item.payload.info
            # Primero por slug, que es exacto pero solo acierta si la fila la guardó
            # quien ha respondido; después por título, con la función del aviso de
            # duplicado de la ficha, para que los dos no puedan decir cosas distintas.
            record = saved_by_slug.get(str(anime.id)) or find_saved_duplicate(saved_records, anime.title)
            completed.append(replace(item, poster_path=self.__poster_path(anime), status=library_status(record),
                                     payload=_FoundAnime(anime, record)))
        return completed

    @staticmethod
    def __poster_path(anime: AnimeInfo) -> Optional[str]:
        """:return: La carátula recién bajada a `search/`, o la que ya hubiera cacheada."""
        search_path = os.path.join(get_resource_path("resources/images/search"), f"{anime.id}.jpg")
        if os.path.exists(search_path):
            return search_path
        return find_cached_poster_path(anime.id)

    def library_signature(self) -> Hashable:
        return tuple(
            (str(record.anime_id), record.title, record.provider_id, record.is_favourite, record.is_watching,
             record.is_finished, record.is_pending)
            for record in self.__persistence.get_all_animes()
        )

    def results_text(self, page: SearchPage, items: Sequence[CatalogItem]) -> str:
        if not items:
            # Sin resultados quien habla es el estado vacío; repetirlo aquí sería dato duplicado.
            return ""
        # El proveedor sale de los propios resultados y no del desplegable: cuando
        # entra el fallback, la línea dice el sitio de verdad y no el que se pidió.
        provider_id = next((item.payload.info.provider_id for item in items
                            if item.payload.info.provider_id is not None), None)
        if provider_id is None:
            provider_id = self.__provider_mgr.get_default_provider_id()
        text = (f"{_plural(len(items), 'resultado', 'resultados')} en "
                f"{self.__provider_mgr.get_provider_name(provider_id)}")
        saved = sum(1 for item in items if item.status is not None)
        if saved:
            text += f" · {_plural(saved, 'ya está', 'ya están')} en tu biblioteca"
        if page.request.genres:
            text += f" · {self.__genres_text(page.request)}"
        return text

    @staticmethod
    def __genres_text(request: SearchRequest) -> str:
        return ", ".join(refactor_genre_text(genre.name) for genre in request.genres)

    def no_results(self, page: SearchPage) -> EmptyTexts:
        request = page.request
        # No se ofrece «probar con otro proveedor»: el fallback ya recorrió el registro
        # entero. Lo único que puede cambiar el resultado es soltar lo que estrecha la consulta.
        if request.text:
            message, action = f"Sin resultados para «{request.text}»", "Borrar la búsqueda"
        elif request.genres:
            message, action = f"Sin resultados para {self.__genres_text(request)}", "Quitar los filtros"
        else:
            message, action = "Sin resultados", None
        providers = len(self.__provider_mgr.list_providers_info())
        hint = (f"Han respondido los {providers} proveedores y ninguno lo tiene."
                if providers > 1 else "El proveedor no tiene nada que encaje.")
        return EmptyTexts(message, hint, action)

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def open(self, item: CatalogItem) -> None:
        if item.payload is None:
            self.__open_recent(item.key)
        else:
            self.__open_found(item.payload)

    def __open_recent(self, anime_id: str) -> None:
        """Abre la ficha de un estreno, completando sus datos si la precarga aún no ha llegado a él."""
        recent_animes = self.__main_window.recent_animes
        index = next(idx for idx, anime in enumerate(recent_animes) if str(anime.id) == anime_id)
        anime = recent_animes[index]
        if anime.synopsis is not None and anime.genres is not None and anime.episodes is not None:
            AnimeWindowViewer(self.__main_window, anime).display_anime_info()
            return

        def _show(anime_info, provider_id):
            self.__main_window.recent_animes[index] = anime_info
            AnimeWindowViewer(self.__main_window, anime_info, provider_id).display_anime_info()

        # Si falla no se abre con lo que había: su falta de datos es justo lo que trajo hasta aquí.
        self.__load_and_show(anime, _show)

    def __open_found(self, found: _FoundAnime) -> None:
        """Abre la ficha de un resultado de búsqueda, por el proveedor que lo sirvió.

        Si ya está guardado se pasa también su fila, para que la ficha use su
        identidad y no cree una duplicada si el slug del resultado es de otro sitio.
        """
        def _show(anime_info, provider_id):
            AnimeWindowViewer(self.__main_window, anime_info, provider_id,
                              anime_record=found.record).display_anime_info()

        self.__load_and_show(found.info, _show)

    def __load_and_show(self, anime: AnimeInfo, show: Callable[[AnimeInfo, Optional[Enum]], None]) -> None:
        """Pide en un hilo la ficha de un anime y la enseña al llegar.

        :param anime: Anime del catálogo, del que se usan el identificador y el proveedor.
        :param show: Recibe en el hilo de Tk la ficha y quién la ha servido.
        """
        self.__main_window.configure(cursor="watch")
        self.__main_window.update_idletasks()

        def _show(anime_info, provider_id):
            if not self.__main_window.winfo_exists():
                return
            # Restaurar el cursor antes de cualquier salida, incluida la de error.
            self.__main_window.configure(cursor="")
            if self.__main_window.current_media is not MediaType.ANIME:
                # Se ha pasado al manga mientras llegaba: la ficha taparía otro modo.
                return
            if anime_info is None:
                show_anime_info_error(anime.id)
                return
            show(anime_info, provider_id)

        def _load():
            anime_info, provider_id = self.__provider_mgr.get_anime_info_with_provider(
                anime.id, provider_id=anime.provider_id)
            self.__main_window.after(0, _show, anime_info, provider_id)

        start_thread(_load)
