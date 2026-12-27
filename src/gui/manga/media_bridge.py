__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "media_bridge.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""El puente entre los dos medios: qué manga es el de un anime y qué anime, el de un manga.

Servicio sin interfaz. AniList dice qué obras son la misma historia; dónde se leen o se ven lo
dicen los sitios. Lo encontrado se guarda y no se vuelve a preguntar.

Una búsqueda acaba de cuatro maneras: hay, hay varios, no hay y no se ha podido saber. Solo las
tres primeras se guardan: que algo no conteste no dice nada de la obra.

Los métodos se llaman desde el hilo de Tk, que es también donde se avisa y donde se escribe.
"""

import threading

from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any, Callable, Dict, Hashable, List, Optional, Sequence, Tuple

from APIs.common.manga_models import ExternalIds, MangaInfo, MangaProviderId
from APIs.common.manga_provider_mgr import Outcome
from APIs.common.manga_rules import Match, counted_numbers
from APIs.common.models import AnimeInfo, AnimeProviderId, MediaType
from APIs.common.provider_base import ProviderRegistry
from APIs.metadata.anilist import MediaNode
from APIs.metadata.bridge_rules import Choice, choose_anime, choose_manga, earlier_anime, pick_manga, to_manga_info
from APIs.metadata.identity_rules import SAME_ANIME_THRESHOLD, pick_anime
from dataPersistence.animesPersistence import AnimeRecord
from dataPersistence.manga_records import USER, MangaRecord, MediaLink, now
from gui.manga.manga_catalog import FoundWork
from gui.manga.manga_texts import chapters_text, people_text
from utils.site_client import SiteError
from utils.threads import start_thread

#: Temporadas que se remontan, como mucho, buscando una que enlace el manga.
_MAX_CLIMB = 3
#: Tiempo que vale lo que dice AniList de una obra guardada: si ha acabado y qué ids tiene.
_IDENTITY_FRESH = timedelta(days=7)
#: Y el que se deja pasar antes de volver a buscar una que no encontró.
_UNKNOWN_FRESH = timedelta(days=30)
#: Fichas que se abren, como mucho, para comprobar que un resultado es el anime que se busca.
_CANDIDATES = 2

_ANIME_FORMATS = {"TV": "Serie", "TV_SHORT": "Serie corta", "MOVIE": "Película", "OVA": "OVA", "ONA": "ONA", "SPECIAL": "Especial"}

#: Recibe por qué no se ha podido saber, o None si ha acabado bien, haya encontrado algo o no.
OnDone = Callable[[Optional[str]], None]


class _Unknown(Exception):
    """No se ha podido saber. Su texto lo explica y se enseña tal cual."""


@dataclass(frozen=True)
class AnimeRef:
    """El anime de una ficha: quién es para su sitio y lo que ayuda a reconocerlo fuera de él."""

    provider_id: AnimeProviderId
    anime_id: str
    title: str
    alt_titles: Tuple[str, ...] = ()
    year: Optional[int] = None
    mal_id: Optional[int] = None
    cover_url: Optional[str] = None

    @property
    def key(self) -> Hashable:
        """:return: Lo que la distingue de otra búsqueda en marcha."""
        return self.provider_id, self.anime_id

    @classmethod
    def from_info(cls, info: AnimeInfo, provider_id: AnimeProviderId) -> "AnimeRef":
        return cls(provider_id, str(info.id), info.title, tuple(info.alt_titles or ()), info.year, info.mal_id, info.poster)


@dataclass(frozen=True)
class MangaRef:
    """El manga de una ficha, esté en la biblioteca o no."""

    title: str
    #: La obra en cada sitio, y la primera la que le da el título.
    infos: Tuple[MangaInfo, ...]
    work_id: Optional[int] = None
    anilist_id: Optional[int] = None

    @property
    def target(self) -> str:
        """:return: Cómo se le nombra en los cruces que se guardan."""
        first = self.infos[0]
        return MediaLink.target_of(self.anilist_id, first.provider_id, first.id, self.work_id)

    @property
    def key(self) -> Hashable:
        """:return: Lo que la distingue de otra búsqueda en marcha."""
        return self.target

    @property
    def sites(self) -> List[Tuple[MangaProviderId, str]]:
        """:return: Dónde está: pares de sitio e id."""
        return [(info.provider_id, info.id) for info in self.infos if info.provider_id is not None]


@dataclass(frozen=True)
class _Found:
    """Lo que trae un hilo: los cruces que hay que guardar y, de paso, los ids del manga por el que se preguntaba."""

    links: Tuple[MediaLink, ...]
    identity: Optional[MediaNode] = None


class MediaBridge:
    """Cruza un anime con su manga y al revés, y completa la identidad de las obras guardadas."""

    def __init__(self, hub):
        """
        :param hub: MangaHub, del que salen los sitios, la biblioteca y la ventana.
        """
        self.__hub = hub
        self.__anilist = hub.anilist
        self.__animes = hub.main_window.anime_provider_mgr
        self.__persistence = hub.persistence
        #: Búsquedas en marcha y quién las espera: volver a la ficha mientras se busca no la repite.
        self.__running: Dict[Hashable, List[OnDone]] = {}
        #: Fichas de anime que han servido para comprobar un cruce: abrirlas ya no cuesta nada.
        self.__sheets: Dict[Tuple[AnimeProviderId, str], AnimeInfo] = {}
        self.__sheets_lock = threading.Lock()
        #: Lo que ya ha contado AniList de cada obra, por su id: elegir otra de las ofrecidas no la vuelve a preguntar.
        self.__nodes: Dict[int, MediaNode] = {}

    # ------------------------------------------------------------------
    # Lo que ya se sabe, sin red
    # ------------------------------------------------------------------
    def mangas_of(self, anime: AnimeRef) -> List[MediaLink]:
        """:return: Los mangas de un anime que se pueden enseñar, el principal delante; vacío si no se ha buscado."""
        return [link for link in self.__persistence.get_media_links(anime.provider_id, anime.anime_id) if self.__may_show(link)]

    def __may_show(self, link: MediaLink) -> bool:
        """:return: False si el manga de un cruce está oculto. Uno que se ve en la biblioteca se enseña siempre."""
        if self.__hub.is_hidden(link.work_id):
            return False
        return link.manga_provider_id is None or self.record_of(link) is not None or not self.__hub.adult_filter.hides(
            [MangaInfo(link.manga_id or "", link.title or "", "", provider_id=link.manga_provider_id)])

    def animes_of(self, manga: MangaRef) -> List[MediaLink]:
        """Los animes de un manga, el principal delante; vacío si no se ha buscado.

        Cada uno, una vez: el mismo puede haberse cruzado desde su ficha, en uno o varios
        proveedores, y desde AniList. Vale el que ya se sabe dónde se ve.
        """
        links = self.__persistence.get_anime_links(manga.work_id, manga.anilist_id, manga.sites)
        best: Dict[Hashable, MediaLink] = {}
        for link in links:
            key = link.anilist_anime_id or link.key
            if key not in best or (best[key].anime_provider_id is None and link.anime_provider_id is not None):
                best[key] = link
        return [link for link in links if any(link is one for one in best.values())]

    def record_of(self, link: MediaLink) -> Optional[MangaRecord]:
        """:return: La fila de la biblioteca del manga de un cruce, si está guardado."""
        index = self.__hub.last_library
        if link.work_id is not None and index.get(link.work_id) is not None:
            return index.get(link.work_id)
        anilist_id = link.anilist_manga_id
        by_id = next((record for record in index.records if anilist_id is not None and record.external_ids.anilist == anilist_id), None)
        return by_id or index.by_link(link.manga_provider_id, link.manga_id or "")

    def sheet_of(self, link: MediaLink) -> Optional[AnimeInfo]:
        """:return: La ficha del anime de un cruce, si se ha pedido en esta sesión."""
        with self.__sheets_lock:
            return self.__sheets.get((link.anime_provider_id, link.anime_id))

    def wait(self, key: Hashable, on_done: OnDone) -> bool:
        """Se apunta a una búsqueda que ya está en marcha, si la hay. No empieza ninguna.

        :return: False si no hay ninguna.
        """
        if key not in self.__running:
            return False
        self.__running[key].append(on_done)
        return True

    # ------------------------------------------------------------------
    # Del anime al manga
    # ------------------------------------------------------------------
    def find_manga(self, anime: AnimeRef, on_done: OnDone) -> None:
        """Busca el manga de un anime y lo guarda. Vuelve en el acto.

        :param on_done: Se llama en el hilo de Tk al acabar; lo encontrado se lee con ``mangas_of()``.
        """
        self.__run(anime.key, on_done, lambda: self.__search_manga(anime), self.__save)

    def choose_manga(self, anime: AnimeRef, link: MediaLink, on_done: OnDone) -> None:
        """El usuario elige uno de los mangas que se le ofrecían. Si no se sabía dónde se lee, se busca.

        :param link: Uno de los que da ``mangas_of()``.
        """
        chosen = replace(link, origin=USER, is_primary=True, checked_at=None)
        if self.record_of(link) is not None or link.manga_id:
            self.__persistence.save_media_links([chosen])
            on_done(None)
            return

        def _locate() -> _Found:
            node = self.__node(link.anilist_manga_id)
            if node is None:
                raise _Unknown("AniList ya no tiene esa obra.")
            return _Found((self.__located(chosen, node),))

        self.__run(anime.key, on_done, _locate, self.__save)

    def pick_manga(self, anime: AnimeRef, work: FoundWork) -> None:
        """El usuario elige a mano, entre lo que han dado los sitios, cuál es el manga de un anime."""
        info, index = work.infos[0], self.__hub.library()
        record = next((record for record, match in map(index.find, work.infos) if match is Match.SAME), None)
        anilist_id = (next((one.external_ids.anilist for one in work.infos if one.external_ids.anilist), None)
                      or (record.external_ids.anilist if record is not None else None))
        self.__persistence.save_media_links([MediaLink(
            anime.provider_id, anime.anime_id, MediaLink.target_of(anilist_id, info.provider_id, info.id),
            work_id=record.id if record is not None else None, title=info.title, is_primary=True, origin=USER,
            manga_provider_id=info.provider_id, manga_id=info.id, detail=people_text(info.authors, info.artists) or None,
            cover_url=next((one.cover_url for one in work.infos if one.cover_url), None),
            anime_title=anime.title, anime_cover_url=anime.cover_url, starts_at=str(anime.year) if anime.year else None)])

    def reject(self, link: MediaLink) -> None:
        """El usuario dice que ese anime y ese manga no son la misma historia. No se vuelve a proponer."""
        self.__persistence.reject_media_link(link)

    def say_no_manga(self, anime: AnimeRef) -> None:
        """El usuario dice que el anime no tiene manga."""
        self.__persistence.save_media_links([MediaLink(anime.provider_id, anime.anime_id, MediaLink.NONE, origin=USER)])

    def __search_manga(self, anime: AnimeRef) -> _Found:
        titles = [anime.title, *anime.alt_titles]
        node = self.__ask(lambda: self.__anilist.anime_by_mal_id(anime.mal_id)) if anime.mal_id else None
        if node is None:
            found = self.__ask(lambda: self.__anilist.search(anime.title, MediaType.ANIME))
            node = pick_anime(found, titles, anime.year)
        if node is None:
            raise _Unknown("AniList no reconoce este anime por su título.")
        first_id, seen = node.id, {node.id}
        choice = choose_manga(titles, node)
        while not choice.nodes and len(seen) <= _MAX_CLIMB:
            earlier = earlier_anime(node, seen)
            if earlier is None:
                break
            seen.add(earlier.id)
            node = self.__ask(lambda: self.__anilist.by_id(earlier.id))
            if node is None:
                break
            choice = choose_manga(titles, node)

        base = MediaLink(anime.provider_id, anime.anime_id, MediaLink.NONE, anilist_anime_id=first_id, anime_title=anime.title,
                         anime_cover_url=anime.cover_url, starts_at=str(anime.year) if anime.year else None)
        if not choice.nodes:
            return _Found((base,))
        self.__nodes.update((manga.id, manga) for manga in choice.nodes)
        return _Found(tuple(self.__located(self.__to_manga(base, manga, True), manga) if manga is choice.primary
                            else self.__to_manga(base, manga, False) for manga in choice.nodes))

    @staticmethod
    def __to_manga(base: MediaLink, manga: MediaNode, is_primary: bool) -> MediaLink:
        who = " y ".join(manga.artists[:1] or manga.authors[:1])
        return replace(base, target=MediaLink.target_of(manga.id), title=manga.title, is_primary=is_primary, cover_url=manga.cover_url,
                       detail=" · ".join(part for part in (who, str(manga.year or "")) if part) or None)

    def __located(self, link: MediaLink, manga: MediaNode) -> MediaLink:
        """Busca dónde se lee un manga: en la biblioteca y, si no, sitio a sitio hasta que uno lo tenga. Sale a la red.

        :return: El cruce con su sitio, o sin él si ninguno lo tiene.
        """
        info = to_manga_info(manga)
        record, match = self.__hub.last_library.find(info, thorough=True)
        if match is Match.SAME:
            return replace(link, work_id=record.id)
        manager, silent = self.__hub.provider_mgr, []
        providers = manager.list_providers()
        attempts = [(provider_id, info) for provider_id in providers]
        other_title = next((title for title in manga.latin_titles[:2] if title != info.title), None)
        if other_title is not None:
            # Hay sitios que solo la encuentran por su nombre en inglés. Se prueba al final, y solo en los que tienen casi todo.
            second = replace(info, title=other_title, alt_titles=[title for title in manga.titles if title != other_title])
            attempts += [(provider_id, second) for provider_id in providers if manager.get(provider_id).LARGE_CATALOGUE]
        for provider_id, wanted in attempts:
            if manager.get_provider_name(provider_id) in silent:
                continue
            answer = self.__hub.catalog.find_in_site(provider_id, wanted)
            if answer.ok:
                found: MangaInfo = answer.value
                # Solo quien la dibuja: con los dos nombres no cabría lo demás.
                count = len(counted_numbers(chapter.key for chapter in found.chapters or []))
                details = (people_text(None, found.artists or found.authors), chapters_text(count) if count else "")
                return replace(link, manga_provider_id=provider_id, manga_id=found.id, title=found.title,
                               cover_url=found.cover_url or link.cover_url, detail=" · ".join(filter(None, details)) or link.detail)
            if answer.outcome is not Outcome.EMPTY:
                silent.append(manager.get_provider_name(provider_id))
        if silent:
            raise _Unknown(f"Su manga es «{manga.title}», pero no contesta {' ni '.join(silent)}.")
        return link

    # ------------------------------------------------------------------
    # Del manga al anime
    # ------------------------------------------------------------------
    def find_anime(self, manga: MangaRef, on_done: OnDone) -> None:
        """Busca los animes de un manga y los guarda, con el principal localizado. Vuelve en el acto."""
        self.__run(manga.key, on_done, lambda: self.__search_anime(manga), lambda found: self.__save(found, manga.work_id))

    def choose_anime(self, manga: MangaRef, link: MediaLink, on_done: OnDone) -> None:
        """El usuario elige otra de las temporadas que se le ofrecían. Si no se sabía dónde se ve, se busca."""
        chosen = replace(link, origin=USER, is_main_anime=True, checked_at=None)
        if link.anime_provider_id is not None:
            self.__persistence.save_media_links([chosen])
            on_done(None)
            return

        def _locate() -> _Found:
            node = self.__node(link.anilist_anime_id)
            if node is None:
                raise _Unknown("AniList ya no tiene ese anime.")
            return _Found((self.__seen_at(chosen, node),))

        self.__run(manga.key, on_done, _locate, self.__save)

    def pick_anime(self, manga: MangaRef, info: AnimeInfo) -> None:
        """El usuario elige a mano, entre lo que da un proveedor, cuál es el anime de un manga."""
        self.__persistence.save_media_links([replace(
            self.__from_manga(manga), anime_provider_id=info.provider_id, anime_id=str(info.id), is_main_anime=True, origin=USER,
            anime_title=info.title, anime_cover_url=info.poster or None)])

    def say_no_anime(self, manga: MangaRef) -> None:
        """El usuario dice que el manga no tiene anime."""
        self.__persistence.save_media_links([replace(self.__from_manga(manga), origin=USER)])

    @staticmethod
    def __from_manga(manga: MangaRef) -> MediaLink:
        """:return: Un «no tiene anime» de ese manga, que sirve también de molde para los que sí."""
        first = manga.infos[0]
        return MediaLink(None, MediaLink.NONE, manga.target, work_id=manga.work_id, title=manga.title, cover_url=first.cover_url,
                         manga_provider_id=first.provider_id, manga_id=first.id if first.provider_id is not None else None,
                         detail=people_text(first.authors, first.artists) or None)

    def __search_anime(self, manga: MangaRef) -> _Found:
        node = self.__identify(manga)
        if node is None:
            raise _Unknown("AniList no reconoce esta obra por su título.")
        base = replace(self.__from_manga(manga), target=MediaLink.target_of(node.id))
        choice: Choice = choose_anime(node, date.today().isoformat())
        if not choice.nodes:
            return _Found((base,), node)
        self.__nodes.update((anime.id, anime) for anime in choice.nodes)
        links = []
        for anime in choice.nodes:
            details = (_ANIME_FORMATS.get(anime.format or "", ""), str(anime.year or ""))
            link = replace(base, anime_id=f"{MediaLink.ANILIST}{anime.id}", anilist_anime_id=anime.id, anime_title=anime.title,
                           anime_cover_url=anime.cover_url, starts_at=anime.starts_at, is_main_anime=anime is choice.primary,
                           anime_detail=" · ".join(filter(None, details)) or None)
            is_wanted = anime is choice.primary and anime.is_released(date.today().isoformat())
            links.append(self.__seen_at(link, anime) if is_wanted else link)
        return _Found(tuple(links), node)

    def __seen_at(self, link: MediaLink, anime: MediaNode) -> MediaLink:
        """Busca dónde se ve un anime: en la biblioteca y, si no, proveedor a proveedor. Sale a la red.

        :return: El cruce con su proveedor, o sin él si ninguno lo tiene.
        """
        record = self.saved_anime(anime.latin_titles)
        if record is not None and record.provider_id is not None:
            return replace(link, anime_provider_id=record.provider_id, anime_id=str(record.anime_id), anime_title=record.title,
                           anime_cover_url=record.poster_url)
        silent, chosen = [], self.__animes.get_default_provider_id()
        for provider_id in sorted(self.__animes.list_providers(), key=lambda one: one is not chosen):
            try:
                info = self.__find_in_provider(provider_id, anime)
            except Exception as exc:
                # Un proveedor de anime falla de cualquier manera: sin red, o con su web cambiada.
                print(f"[{provider_id.value}] No se ha podido buscar {anime.title!r}: {type(exc).__name__}: {exc}")
                silent.append(self.__animes.get_provider_name(provider_id))
                continue
            if info is not None:
                with self.__sheets_lock:
                    self.__sheets[provider_id, str(info.id)] = info
                return replace(link, anime_provider_id=provider_id, anime_id=str(info.id), anime_title=info.title,
                               anime_cover_url=info.poster or link.anime_cover_url)
        if silent:
            raise _Unknown(f"Su anime es «{anime.title}», pero no contesta {' ni '.join(silent)}.")
        return link

    def __find_in_provider(self, provider_id: AnimeProviderId, anime: MediaNode) -> Optional[AnimeInfo]:
        """Una búsqueda y, si algo se llama igual, su ficha, que confirma con el id o el año que no es otro.

        Si por el título original no aparece, prueba con el inglés. Sin el gestor en medio, que
        contesta lo mismo si el sitio falla que si no lo tiene.
        """
        provider = self.__animes.get(provider_id)
        ranked: List[Tuple[float, AnimeInfo]] = []
        for title in anime.latin_titles[:2]:
            found, _ = provider.search_animes_by_query(title)
            ranked = [(max(ProviderRegistry.title_similarity(own, info.title) for own in anime.latin_titles), info) for info in found]
            ranked = sorted((pair for pair in ranked if pair[0] >= SAME_ANIME_THRESHOLD), key=lambda pair: -pair[0])
            if ranked:
                break
        for _, candidate in ranked[:_CANDIDATES]:
            info = provider.get_anime_info(candidate.id)
            if info is None:
                continue
            if info.mal_id and anime.mal_id:
                is_same = info.mal_id == anime.mal_id
            else:
                is_same = info.year is None or anime.year is None or abs(info.year - anime.year) <= 1
            if is_same:
                return replace(info, provider_id=provider_id)
        return None

    def saved_anime(self, titles: Sequence[str], records: Optional[Sequence[AnimeRecord]] = None) -> Optional[AnimeRecord]:
        """Busca un anime en la biblioteca por su título. Dos temporadas nunca son el mismo.

        :param records: La biblioteca, si quien llama ya la ha leído.
        """
        if records is None:
            records = self.__hub.main_window.animes_persistence.get_all_animes()
        ranked = [(max((ProviderRegistry.title_similarity(title, record.title, SAME_ANIME_THRESHOLD) for title in titles), default=0.0),
                   -index, record) for index, record in enumerate(records)]
        best = max(ranked, key=lambda item: item[:2], default=None)
        return best[2] if best is not None and best[0] >= SAME_ANIME_THRESHOLD else None

    # ------------------------------------------------------------------
    # Identidad de las obras guardadas
    # ------------------------------------------------------------------
    def identify(self, work_id: int, on_done: Callable[[Optional[int]], None]) -> None:
        """Busca una obra de la biblioteca en AniList, para saber con certeza cuál es y si ha acabado.

        No pide nada si lo que se sabe es reciente. Si duda, la deja sin identificador.

        :param on_done: Se llama en el hilo de Tk si algo ha cambiado. Recibe el número de otra obra de la
            biblioteca que resulta ser la misma, o None.
        """
        record = self.__persistence.get_work(work_id)
        if record is None:
            return
        has_id = record.external_ids.anilist is not None
        checked_at = record.anilist_checked_at if has_id else record.ids_checked_at
        if (checked_at or "") >= now(_IDENTITY_FRESH if has_id else _UNKNOWN_FRESH):
            return
        links = self.__persistence.get_links(work_id)
        manga = MangaRef(record.title, tuple([record.to_manga_info(), *(link.info for link in links)]), work_id, record.external_ids.anilist)

        def _apply(found: _Found) -> None:
            node = found.identity
            if node is None:
                self.__persistence.save_external_ids(work_id, ExternalIds())
                return
            twin = self.__note_identity(work_id, node)
            on_done(twin)

        self.__run(("identity", work_id), lambda _why: None, lambda: _Found((), self.__identify(manga)), _apply)

    def look_up(self, manga: MangaRef) -> Optional[MediaNode]:
        """Busca un manga en AniList sin guardar nada. Sale a la red en el hilo que llama.

        :return: None si no aparece, si hay duda de cuál es o si AniList no contesta.
        """
        try:
            return self.__identify(manga)
        except _Unknown:
            return None

    def __identify(self, manga: MangaRef) -> Optional[MediaNode]:
        """:return: El manga en AniList, por su id o reconocido por su título. Sale a la red."""
        if manga.anilist_id is not None:
            return self.__ask(lambda: self.__anilist.by_id(manga.anilist_id))
        titles = dict.fromkeys(title for info in manga.infos for title in (info.title, *(info.alt_titles or [])) if title)
        info = replace(manga.infos[0], title=manga.title, alt_titles=[title for title in titles if title != manga.title])
        title = self.__hub.catalog.search_title(info)
        return pick_manga(self.__ask(lambda: self.__anilist.search(title, MediaType.MANGA)), info)

    def __note_identity(self, work_id: int, node: MediaNode) -> Optional[int]:
        """Guarda los ids de una obra y si AniList la da por acabada.

        :return: Otra obra que ya tenía esos ids, y es por tanto la misma; None si no la hay o el usuario ya dijo que no.
        """
        ids = ExternalIds(anilist=node.id, mal=node.mal_id)
        owner = self.__persistence.find_by_external_ids(ids)
        self.__persistence.save_external_ids(work_id, ids)
        if owner is not None and owner != work_id:
            rejected = self.__persistence.get_work(work_id).rejected_links
            is_known = all(link.manga_id in rejected.get(link.provider_id, []) for link in self.__persistence.get_links(owner))
            return None if is_known else owner
        self.__persistence.save_anilist_status(work_id, node.status)
        self.__hub.update_union(work_id)
        self.__hub.library()
        return None

    # ------------------------------------------------------------------
    # Hilos
    # ------------------------------------------------------------------
    @staticmethod
    def __ask(question: Callable[[], Any]) -> Any:
        """Pregunta a AniList. Que no conteste no es que no haya."""
        try:
            return question()
        except SiteError as exc:
            print(f"[anilist] {exc}")
            raise _Unknown("AniList no responde.") from exc

    def __node(self, anilist_id: int) -> Optional[MediaNode]:
        """:return: Una obra de AniList, sin sus relaciones si ya se sabía de ella. Puede salir a la red."""
        return self.__nodes.get(anilist_id) or self.__ask(lambda: self.__anilist.by_id(anilist_id))

    def __run(self, key: Hashable, on_done: OnDone, work: Callable[[], _Found], apply: Callable[[_Found], None]) -> None:
        """Hace un trabajo en un hilo y aplica su resultado en el de Tk. Si ya se estaba haciendo, solo se apunta a esperarlo."""
        if key in self.__running:
            self.__running[key].append(on_done)
            return
        self.__running[key] = [on_done]

        def _finish(found: Optional[_Found], why: Optional[str]) -> None:
            waiting = self.__running.pop(key, [])
            if found is not None:
                apply(found)
            for listener in waiting:
                listener(why)

        def _work() -> None:
            try:
                found, why = work(), None
            except _Unknown as exc:
                found, why = None, str(exc)
            except Exception as exc:
                print(f"Fallo al cruzar los dos medios: {type(exc).__name__}: {exc}")
                found, why = None, "Algo ha fallado al buscarlo."
            self.__hub.post(_finish, found, why)

        start_thread(_work)

    def __save(self, found: _Found, work_id: Optional[int] = None) -> None:
        self.__persistence.save_media_links(list(found.links))
        if found.identity is not None and work_id is not None:
            self.__note_identity(work_id, found.identity)
