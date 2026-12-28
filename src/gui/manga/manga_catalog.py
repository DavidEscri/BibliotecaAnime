__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_catalog.py"
__version__ = "0.5"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Lo que dan los sitios de manga: la portada del elegido, las búsquedas en todos a la vez,
la ficha de una obra en cada uno y las páginas de un capítulo.

Servicio sin interfaz: los hilos y la caché de la sesión son suyos, y lo que entrega
llega siempre al hilo de Tk. No sabe qué hay en la biblioteca.
"""

import difflib
import re
import threading
import time

from collections import OrderedDict
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from APIs.common.manga_models import (Capability, ChapterInfo, ChapterPages, MangaFormat, MangaGenre, MangaInfo, MangaOrder,
                                      MangaProviderId, RelatedManga)
from APIs.common.manga_provider_mgr import Answer, MangaProviderManager, Outcome
from APIs.common.manga_rules import Match, chapter_order, same_work
from APIs.common.provider_base import ProviderRegistry
from dataPersistence.mangasPersistence import MangasPersistence
from utils.covers import CoverRequest, CoverStore
from utils.threads import start_thread

#: Parecido con el texto buscado a partir del cual un resultado va delante.
_LOOKS_LIKE = 0.6

#: Hay sitios que disfrazan los títulos: «Solo L3vel1ng».
_DISGUISED_TITLE = re.compile(r"[^\W\d_]\d+[^\W\d_]")
#: Resultados hasta los que una búsqueda va a tiro hecho, y merece la pena mirar el primero aunque se llame de otra forma.
_NARROW_SEARCH = 5
#: Fichas completas que se recuerdan. Son pocas porque una puede llevar más de mil capítulos.
_REMEMBERED_WORKS = 12


class FeedStatus(Enum):
    LOADING = "loading"
    READY = "ready"
    FAILED = "failed"


@dataclass(frozen=True)
class Feed:
    """La portada de un sitio, o en qué punto está pedirla. Viene entera: lo que no se enseña lo quita quien la pinta."""

    provider_id: MangaProviderId
    status: FeedStatus
    items: Tuple[MangaInfo, ...] = ()
    #: Lo que ha pasado por ella estos días y ya no sale: hay sitios que solo enseñan unas horas.
    earlier: Tuple[MangaInfo, ...] = ()
    #: Por qué ha fallado: una frase que sigue al nombre del sitio («no contesta»).
    detail: str = ""
    #: Si el sitio tiene que prepararse antes de dar su primer listado, que tarda.
    first_time: bool = False


@dataclass(frozen=True)
class FoundWork:
    """Un resultado de búsqueda: la misma obra en uno o varios sitios. El primero le pone el título."""

    infos: Tuple[MangaInfo, ...]
    #: Clave de otro resultado que puede ser la misma obra: hay que preguntarlo.
    doubt: Optional[str] = None

    @property
    def key(self) -> str:
        """:return: Identificador estable mientras se le van sumando sitios."""
        return f"{self.infos[0].provider_id.value}:{self.infos[0].id}"

    @property
    def last_chapter(self) -> Optional[str]:
        """:return: Clave del último capítulo que dice alguno de los sitios, o None."""
        return max((info.last_chapter for info in self.infos if info.last_chapter), key=chapter_order, default=None)


@dataclass(frozen=True)
class SearchState:
    """Cómo va una búsqueda: lo encontrado hasta ahora y a quién se espera."""

    works: Tuple[FoundWork, ...]
    waiting: Tuple[MangaProviderId, ...]
    has_more: bool
    #: Los sitios que no han podido contestar y por qué.
    failures: Tuple[Answer, ...]
    #: A cuántos se ha preguntado.
    asked: int = 0


@dataclass
class _Search:
    """Una búsqueda en marcha. La tocan los hilos de cada sitio, siempre con su cerrojo."""

    waiting: List[MangaProviderId]
    works: List[FoundWork] = field(default_factory=list)
    has_more: Set[MangaProviderId] = field(default_factory=set)
    failures: List[Answer] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)


class MangaCatalog:
    """Pide portadas, búsquedas y carátulas, y avisa en el hilo de Tk."""

    #: Tiempo que vale una portada, y el que se espera antes de repetir una que ha fallado.
    FRESH_FOR_S: float = 30 * 60
    RETRY_AFTER_S: float = 60

    def __init__(self, post: Callable[..., None], provider_mgr: MangaProviderManager,
                 persistence: MangasPersistence, covers: CoverStore):
        """
        :param post: Ejecuta una función en el hilo de Tk, desde cualquier hilo.
        """
        self.__post = post
        self.__provider_mgr = provider_mgr
        self.__persistence = persistence
        self.__covers = covers
        self.__feeds: Dict[MangaProviderId, Feed] = {}
        self.__feed_at: Dict[MangaProviderId, float] = {}
        #: Portadas que se están pidiendo, también las que ya se enseñan y solo se renuevan.
        self.__loading: Set[MangaProviderId] = set()
        #: Las que, al llegar, ya no valen: mientras venían ha cambiado lo que hay que pedir.
        self.__outdated: Set[MangaProviderId] = set()
        self.__listeners: List[Callable[[Feed], None]] = []
        #: Qué sitios tenían más tras cada página de una búsqueda, para no preguntar a los demás.
        self.__continues: Dict[tuple, Set[MangaProviderId]] = {}
        #: Fichas pedidas hace poco, y en qué sitios se ha buscado una obra sin encontrarla.
        self.__works_lock = threading.Lock()
        self.__works: "OrderedDict[Tuple[MangaProviderId, str], Tuple[Answer, float]]" = OrderedDict()
        self.__missing: Dict[Tuple[MangaProviderId, str], float] = {}
        #: Las relacionadas que ha dado un sitio con cada ficha. Aparte, porque duran toda la sesión.
        self.__related: Dict[Tuple[MangaProviderId, str], List[RelatedManga]] = {}
        #: Y sus carátulas, que se piden aparte, por el sitio y los ids por los que se preguntó.
        self.__related_covers: Dict[Tuple[MangaProviderId, Tuple[str, ...]], List[RelatedManga]] = {}
        #: Páginas de «Te puede interesar» ya pedidas.
        self.__by_genres: Dict[tuple, Answer] = {}
        #: Obras de las que ya se ha pedido el reparto en tomos.
        self.__volumes_asked: Set[int] = set()
        self.__state_lock = threading.Lock()
        #: Se llama en el hilo de Tk cuando un sitio ha aprendido algo que puede cambiar lo que se enseña. Lo pone MangaHub.
        self.on_learned: Callable[[], None] = lambda: None
        self.__keeping_up = threading.Lock()
        #: Lo que ha contestado el usuario de dos resultados parecidos: si son la misma obra.
        self.__answers: Dict[FrozenSet[Tuple[MangaProviderId, str]], bool] = {}

    # ------------------------------------------------------------------
    # Portada
    # ------------------------------------------------------------------
    def subscribe(self, listener: Callable[[Feed], None]) -> None:
        """Registra a quien hay que avisar, en el hilo de Tk, cuando una portada llega o falla."""
        self.__listeners.append(listener)

    def feed(self, provider_id: Optional[MangaProviderId] = None) -> Feed:
        """:return: La portada de un sitio tal y como está ahora, sin pedir nada. Por defecto, el elegido."""
        provider_id = provider_id or self.__provider_mgr.get_default_provider_id()
        return self.__feeds.get(provider_id) or Feed(provider_id, FeedStatus.LOADING, first_time=self.is_unprepared(provider_id))

    def feed_age(self, provider_id: MangaProviderId) -> Optional[float]:
        """:return: Segundos desde que llegó la portada de un sitio, o None si no la hay."""
        feed = self.__feeds.get(provider_id)
        return time.monotonic() - self.__feed_at[provider_id] if feed is not None and feed.status is FeedStatus.READY else None

    def load_feed(self, force: bool = False) -> None:
        """Pide la portada del sitio elegido, si no la hay o es vieja. Vuelve en el acto.

        Una que ya se está enseñando no desaparece mientras se renueva.

        :param force: La pide aunque acabe de fallar.
        """
        provider_id = self.__provider_mgr.get_default_provider_id()
        if provider_id is None or provider_id in self.__loading:
            return
        current = self.__feeds.get(provider_id)
        if current is not None:
            valid_for = self.FRESH_FOR_S if current.status is FeedStatus.READY else self.RETRY_AFTER_S
            if not force and time.monotonic() - self.__feed_at[provider_id] < valid_for:
                return
        self.__loading.add(provider_id)
        first_time = self.is_unprepared(provider_id)
        if current is None or current.status is FeedStatus.FAILED:
            self.__feeds[provider_id] = Feed(provider_id, FeedStatus.LOADING, first_time=first_time)
        start_thread(self.__load_feed_worker, provider_id, first_time)

    def is_unprepared(self, provider_id: Optional[MangaProviderId]) -> bool:
        """:return: True si el sitio va a tener que prepararse antes de su primer listado, que entonces tarda."""
        if provider_id is None:
            return False
        return not self.__provider_mgr.get(provider_id).is_ready()

    def forget_listings(self, with_feeds: bool) -> None:
        """Olvida los listados pedidos porque ha cambiado qué se pide a los sitios.

        La portada de un sitio que aún no sabe qué hay que ocultar se quita sin esperar a la nueva.

        :param with_feeds: También las demás portadas: se siguen viendo hasta que llegue la nueva.
        """
        self.__by_genres.clear()
        self.__continues.clear()
        self.__missing.clear()
        for provider_id in {*self.__feeds, *self.__loading}:
            is_unprepared = self.is_unprepared(provider_id)
            if is_unprepared and not self.__provider_mgr.includes_adults:
                self.__feeds.pop(provider_id, None)
            if (with_feeds or is_unprepared) and provider_id in self.__loading:
                self.__outdated.add(provider_id)
            if with_feeds or is_unprepared:
                self.__feed_at[provider_id] = float("-inf")

    def prepare_ahead(self) -> None:
        """Adelanta en un hilo lo que los sitios necesitan antes de su primer listado.

        Nada más: lo que puede esperar le quitaría el turno a la portada, que quizá se esté pidiendo.
        """
        def _prepare_all() -> None:
            for provider_id in self.__provider_mgr.list_providers():
                if self.is_unprepared(provider_id):
                    self.__prepare(provider_id)

        start_thread(_prepare_all)

    def __keep_up(self) -> None:
        """Pone al día lo que saben los sitios, parte a parte, y avisa tras cada una. Sale a la red."""
        # Si ya hay otro hilo en ello, sobra.
        if not self.__keeping_up.acquire(blocking=False):
            return
        try:
            for provider_id in self.__provider_mgr.list_providers():
                while (answer := self.__provider_mgr.ask(provider_id, "keep_up")).ok and answer.value:
                    self.save_provider_state(provider_id)
                    self.__post(self.on_learned)
        finally:
            self.__keeping_up.release()

    def first_wait_text(self) -> str:
        """:return: Lo que tarda un sitio en prepararse antes de su primer listado."""
        return "unos segundos" if self.__provider_mgr.includes_adults else "unos 20 segundos"

    def __prepare(self, provider_id: MangaProviderId) -> Answer:
        """Deja al sitio listo para listar y guarda lo aprendido si es nuevo. Sale a la red."""
        answer = self.__provider_mgr.ask(provider_id, "prepare")
        if answer.ok and answer.value:
            self.save_provider_state(provider_id)
        return answer

    def save_provider_state(self, provider_id: MangaProviderId) -> None:
        """Guarda lo que un sitio quiere recordar entre sesiones. Vale desde cualquier hilo."""
        # De uno en uno: si no, el que lo leyó antes podría escribir el último.
        with self.__state_lock:
            self.__persistence.save_provider_state(provider_id, self.__provider_mgr.get(provider_id).export_state())

    def __load_feed_worker(self, provider_id: MangaProviderId, first_time: bool) -> None:
        answer = self.__prepare(provider_id) if first_time else None
        if answer is None or answer.ok:
            answer = self.__provider_mgr.ask(provider_id, "get_latest_updates")
        earlier: List[MangaInfo] = []
        if answer.ok:
            self.__persistence.save_latest(answer.value.items)
            current = {info.id for info in answer.value.items}
            earlier = [info for info in self.__persistence.get_latest(provider_id) if info.id not in current]
        self.__post(self.__on_feed, provider_id, answer, tuple(earlier))
        if answer.ok:
            # Con la portada ya pintada, lo que no hacía falta para ello.
            self.__keep_up()

    def __on_feed(self, provider_id: MangaProviderId, answer: Answer, earlier: Tuple[MangaInfo, ...]) -> None:
        """Guarda la portada recién llegada y avisa. Si falla una renovación, se queda la que había."""
        self.__loading.discard(provider_id)
        if provider_id in self.__outdated:
            self.__outdated.discard(provider_id)
            self.__feed_at[provider_id] = float("-inf")
            self.load_feed()
            return
        self.__feed_at[provider_id] = time.monotonic()
        current = self.__feeds.get(provider_id)
        if answer.ok:
            self.__feeds[provider_id] = Feed(provider_id, FeedStatus.READY, tuple(answer.value.items), earlier)
        elif current is not None and current.status is FeedStatus.READY:
            return
        else:
            detail = "no ha publicado nada" if answer.outcome is Outcome.EMPTY else answer.detail
            self.__feeds[provider_id] = Feed(provider_id, FeedStatus.FAILED, detail=detail)
        for listener in list(self.__listeners):
            listener(self.__feeds[provider_id])

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def search(self, text: str, genres: Sequence[MangaGenre], order: MangaOrder, page: int,
               on_state: Callable[[SearchState], None]) -> None:
        """Pregunta a todos los sitios a la vez y junta lo que es la misma obra.

        Lo de cada sitio va detrás de lo que ya había: nada de lo entregado cambia de sitio.

        :param text: Título; si lo hay, manda sobre los géneros y el orden.
        :param on_state: Recibe en el hilo de Tk el estado tras cada respuesta.
        """
        query = (text, tuple(genres), order)
        # Al que no filtra nunca por género no se le pregunta: contarlo como un fallo cada vez sería ruido.
        providers = [provider_id for provider_id in self.__provider_mgr.list_providers()
                     if text or Capability.GENRES in self.__provider_mgr.get(provider_id).CAPABILITIES]
        continuing = self.__continues.get((query, page - 1))
        if page > 1 and continuing is not None:
            providers = [provider_id for provider_id in providers if provider_id in continuing]
        search = _Search(waiting=list(providers))

        def _ask(provider_id: MangaProviderId) -> None:
            if self.is_unprepared(provider_id):
                # Lo haría él solo al buscar, pero entonces lo aprendido no se guardaría.
                self.__prepare(provider_id)
            if text:
                answer = self.__provider_mgr.ask(provider_id, "search_by_query", text, page)
            else:
                answer = self.__provider_mgr.ask(provider_id, "search_by_genres_and_order", list(genres), order, page)
            with search.lock:
                search.waiting.remove(provider_id)
                if answer.ok:
                    self.__merge(search.works, self.__by_relevance(answer.value.items, text))
                    if answer.value.has_more:
                        search.has_more.add(provider_id)
                elif answer.outcome is not Outcome.EMPTY:
                    search.failures.append(answer)
                self.__continues[query, page] = set(search.has_more)
                # Puede haber contestado a una duda mientras llegaban los demás.
                search.works = self.__settle(search.works)
                # Dentro del cerrojo, para que lleguen en el orden en que se han juntado.
                self.__post(on_state, SearchState(tuple(search.works), tuple(search.waiting),
                                                  bool(search.has_more), tuple(search.failures), len(providers)))

        for provider_id in providers:
            start_thread(_ask, provider_id)

    @staticmethod
    def __by_relevance(items: List[MangaInfo], text: str) -> List[MangaInfo]:
        """Pone delante lo que coincide por el título, y deja detrás el resto tal y como venía.

        No quita nada: un sitio encuentra también por títulos que en el listado no
        enseña («Tower of God» da «Torre de Dios»), y desde aquí parece ruido.
        """
        query = ProviderRegistry.normalize_title(text)
        if not query:
            return items

        def _rank(info: MangaInfo) -> Tuple[int, float]:
            best = 0.0
            for title in map(ProviderRegistry.normalize_title, (info.title, *(info.alt_titles or []))):
                ratio = difflib.SequenceMatcher(None, query, title).ratio()
                if ratio >= _LOOKS_LIKE or all(word in title for word in query.split()):
                    best = max(best, ratio)
            return (0, -best) if best else (1, 0.0)

        return sorted(items, key=_rank)

    def compare(self, a: MangaInfo, b: MangaInfo) -> Match:
        """:return: Si dos fichas son la misma obra. Lo que haya contestado el usuario manda sobre lo que parezca."""
        answer = self.__answers.get(self.__pair(a, b))
        return same_work(a, b)[0] if answer is None else Match.SAME if answer else Match.OTHER

    def __merge(self, works: List[FoundWork], items: List[MangaInfo]) -> None:
        """Suma a cada obra ya encontrada su ficha en otro sitio, y añade al final las que son nuevas."""
        found_before = len(works)
        for info in items:
            doubt: Optional[str] = None
            for index, work in enumerate(works[:found_before]):
                # Dos resultados del mismo sitio no son la misma obra, aunque se llamen igual.
                if any(other.provider_id is info.provider_id for other in work.infos):
                    continue
                matches = [self.compare(other, info) for other in work.infos]
                if Match.SAME in matches:
                    works[index] = replace(work, infos=(*work.infos, info))
                    break
                if Match.DOUBTFUL in matches and doubt is None:
                    doubt = work.key
            else:
                works.append(FoundWork((info,), doubt))

    def answer_doubt(self, works: Sequence[FoundWork], key: str, is_same: bool) -> List[FoundWork]:
        """Aplica a unos resultados lo que dice el usuario de una obra dudosa, y lo recuerda el resto de la sesión.

        :param key: El resultado por el que se preguntaba.
        :return: Los mismos resultados, con las dos juntas en una o ya sin la duda.
        """
        by_key = {work.key: work for work in works}
        for a in by_key[key].infos:
            for b in by_key[by_key[key].doubt].infos:
                self.__answers[self.__pair(a, b)] = is_same
        return self.__settle(works)

    def __settle(self, works: Sequence[FoundWork]) -> List[FoundWork]:
        """:return: Los resultados con las dudas que ya ha contestado el usuario resueltas: juntas en una, o cada una por su lado."""
        settled: Dict[str, FoundWork] = {}
        for work in works:
            # Una obra dudosa va siempre detrás de aquella a la que se parece.
            other = settled.get(work.doubt) if work.doubt is not None else None
            answer = self.__answers.get(self.__pair(work.infos[0], other.infos[0])) if other is not None else None
            if answer:
                settled[other.key] = replace(other, infos=(*other.infos, *work.infos))
            else:
                settled[work.key] = work if answer is None and other is not None else replace(work, doubt=None)
        return list(settled.values())

    @staticmethod
    def __pair(a: MangaInfo, b: MangaInfo) -> FrozenSet[Tuple[MangaProviderId, str]]:
        return frozenset(((a.provider_id, a.id), (b.provider_id, b.id)))

    # ------------------------------------------------------------------
    # Una obra en un sitio. Salen a la red en el hilo que llama
    # ------------------------------------------------------------------
    def full_info(self, provider_id: MangaProviderId, manga_id: str, fresh: bool = False) -> Answer:
        """Ficha de una obra en un sitio, con todos sus capítulos. Una reciente no se vuelve a pedir.

        Lleva el id con el que se ha pedido: hay sitios que contestan con otro equivalente.

        :param fresh: La pide aunque se tenga una de hace poco.
        """
        key = (provider_id, manga_id)
        with self.__works_lock:
            answer, asked_at = self.__works.get(key, (None, 0.0))
            if answer is not None and not fresh and time.monotonic() - asked_at < self.FRESH_FOR_S:
                self.__works.move_to_end(key)
                return answer
        answer = self.__provider_mgr.ask(provider_id, "get_manga_info", manga_id)
        if not answer.ok:
            return answer
        chapters = answer.value.chapters
        if chapters is None:
            listed = self.__provider_mgr.ask(provider_id, "get_chapters", manga_id)
            if listed.outcome not in (Outcome.OK, Outcome.EMPTY):
                return listed
            chapters = listed.value or []
        if answer.value.related is not None:
            self.__related[key] = answer.value.related
        answer = replace(answer, value=replace(answer.value, id=manga_id, chapters=chapters))
        with self.__works_lock:
            self.__works[key] = (answer, time.monotonic())
            while len(self.__works) > _REMEMBERED_WORKS:
                self.__works.popitem(last=False)
        return answer

    def refresh_in_site(self, provider_id: MangaProviderId, manga_id: str, info: MangaInfo, rejected: Sequence[str] = ()) -> Answer:
        """Vuelve a pedir la ficha de una obra que se sabe que está en un sitio.

        Si el sitio dice que ese id ya no existe, la busca por su título: algunos los han cambiado
        todos de golpe. Entonces la ficha llega con el id nuevo.

        :param info: La obra, con todos los títulos que se le conozcan.
        :param rejected: Ids de ese sitio que el usuario dijo que no son esta obra.
        """
        answer = self.full_info(provider_id, manga_id, fresh=True)
        return self.find_in_site(provider_id, info, [*rejected, manga_id]) if answer.outcome is Outcome.EMPTY else answer

    def claim_volumes(self, work_id: int) -> bool:
        """:return: True la primera vez que se llama para una obra: el reparto en tomos se pide una vez por sesión, aunque no lo haya."""
        is_first = work_id not in self.__volumes_asked
        self.__volumes_asked.add(work_id)
        return is_first

    def related(self, provider_id: MangaProviderId, manga_id: str) -> List[RelatedManga]:
        """:return: Las obras relacionadas que venían en una ficha de esta sesión, sin pedir nada; vacío si no se sabe."""
        return self.__related.get((provider_id, manga_id), [])

    def by_genres(self, provider_id: MangaProviderId, genres: Sequence[MangaGenre], order: MangaOrder, page: int,
                  work_format: Optional[MangaFormat] = None) -> Answer:
        """Una página de un sitio filtrando por género. Sale a la red en el hilo que llama; la misma, solo la primera vez.

        :param work_format: Solo las obras de ese tipo, si el sitio tiene Capability.FORMATS.
        """
        key = (provider_id, tuple(genres), order, page, work_format)
        if key not in self.__by_genres:
            answer = self.__provider_mgr.ask(provider_id, "search_by_genres_and_order", list(genres), order, page, work_format)
            if not answer.ok:
                return answer
            self.__by_genres[key] = answer
        return self.__by_genres[key]

    def related_covers(self, provider_id: MangaProviderId, related: List[RelatedManga],
                       on_ready: Callable[[List[RelatedManga]], None]) -> None:
        """Pide aparte las carátulas de unas relacionadas y vuelve en el acto. Si fallan, no avisa: se ven sin ellas."""
        known = self.__related_covers.get((provider_id, tuple(one.id for one in related)))
        if known is not None:
            self.__post(on_ready, known)
            return

        def _ask() -> None:
            answer = self.__provider_mgr.ask(provider_id, "get_related_covers", related)
            if answer.ok:
                self.__related_covers[provider_id, tuple(one.id for one in related)] = answer.value
                self.__post(on_ready, answer.value)

        start_thread(_ask)

    def find_in_site(self, provider_id: MangaProviderId, info: MangaInfo, rejected: Sequence[str] = ()) -> Answer:
        """Busca una obra en otro sitio y trae su ficha: una búsqueda y, si aparece, una ficha.

        Solo vale la que es la misma sin duda. Lo que se parece se da por no encontrado.

        :param info: La obra, con todos los títulos que se le conozcan.
        :param rejected: Ids de ese sitio que el usuario dijo que no son esta obra.
        :return: EMPTY si el sitio no la tiene.
        """
        key = (provider_id, info.title)
        if time.monotonic() - self.__missing.get(key, float("-inf")) < self.FRESH_FOR_S:
            return Answer(Outcome.EMPTY, None, provider_id)
        if self.is_unprepared(provider_id):
            self.__prepare(provider_id)
        answer = self.__provider_mgr.ask(provider_id, "search_by_query", self.search_title(info))
        if answer.outcome not in (Outcome.OK, Outcome.EMPTY):
            return answer
        items = [item for item in answer.value.items if item.id not in rejected] if answer.ok else []
        candidate = self.__same_in(items, info)
        if candidate is None and 0 < len(items) <= _NARROW_SEARCH:
            # El sitio la conoce por un título que en el listado no enseña; su ficha sí los trae todos.
            candidate = items[0]
        if candidate is not None:
            answer = self.full_info(provider_id, candidate.id)
            if answer.outcome is not Outcome.EMPTY and not (answer.ok and self.compare(info, answer.value) is not Match.SAME):
                return answer
        self.__missing[key] = time.monotonic()
        return Answer(Outcome.EMPTY, None, provider_id)

    @staticmethod
    def search_title(info: MangaInfo) -> str:
        """:return: El título por el que buscarla: el suyo o, si está disfrazado, otro que se pueda escribir."""
        titles = [info.title, *(info.alt_titles or [])]
        return next((title for title in titles if ProviderRegistry.normalize_title(title)
                     and not _DISGUISED_TITLE.search(title)), info.title)

    def __same_in(self, items: List[MangaInfo], info: MangaInfo) -> Optional[MangaInfo]:
        """:return: El resultado que es esa obra. Si casan varios, el que se llama igual; si aún empatan, ninguno."""
        same = [item for item in items if self.compare(info, item) is Match.SAME]
        if len(same) > 1:
            title = ProviderRegistry.normalize_title(info.title)
            same = [item for item in same if ProviderRegistry.normalize_title(item.title) == title]
        return same[0] if len(same) == 1 else None

    def pages(self, versions: Sequence[Tuple[str, ChapterInfo]], on_ready: Callable[[ChapterPages, int], None],
              on_failed: Callable[[List[Answer]], None]) -> None:
        """Pide las páginas de un capítulo, probando cada versión una vez y en orden.

        :param versions: Id de la obra en cada sitio y el capítulo en ese sitio, la preferida primero.
        :param on_ready: Recibe en el hilo de Tk las páginas y qué versión las ha dado.
        :param on_failed: Si no las da ninguna, recibe en el hilo de Tk lo que ha contestado cada una.
        """
        def _ask() -> None:
            answers: List[Answer] = []
            for index, (manga_id, chapter) in enumerate(versions):
                answer = self.__provider_mgr.ask(chapter.provider_id, "get_chapter_pages", manga_id, chapter)
                if answer.ok:
                    self.__post(on_ready, answer.value, index)
                    return
                answers.append(answer)
            self.__post(on_failed, answers)

        start_thread(_ask)

    def loose_pages(self, versions: Sequence[Tuple[str, ChapterInfo]], are_strips: Callable[[List[Tuple[int, int]]], bool],
                    on_answer: Callable[[Optional[ChapterPages], int], None]) -> None:
        """Busca una versión de un capítulo que venga en páginas sueltas, sin bajar ninguna.

        Solo pregunta a los sitios que dicen cuánto mide cada página.

        :param are_strips: Dice si unas páginas de esos tamaños son en realidad tiras.
        :param on_answer: Recibe en el hilo de Tk las páginas y qué versión las ha dado, o None si no la hay.
        """
        candidates = [(index, manga_id, chapter) for index, (manga_id, chapter) in enumerate(versions)
                      if Capability.PAGE_SIZES in self.__provider_mgr.get(chapter.provider_id).CAPABILITIES]

        def _ask() -> None:
            for index, manga_id, chapter in candidates:
                answer = self.__provider_mgr.ask(chapter.provider_id, "get_chapter_pages", manga_id, chapter)
                if answer.ok and answer.value.sizes and not are_strips(answer.value.sizes):
                    self.__post(on_answer, answer.value, index)
                    return
            self.__post(on_answer, None, 0)

        if candidates:
            start_thread(_ask)

    # ------------------------------------------------------------------
    # Carátulas
    # ------------------------------------------------------------------
    def cover_path(self, info: MangaInfo) -> str:
        """:return: Dónde va la carátula de una obra de un sitio, exista o no."""
        return self.__covers.catalog_path(info.provider_id.value, info.id)

    def cover_request(self, key: object, info: MangaInfo, path: Optional[str] = None) -> CoverRequest:
        """:param path: Dónde guardarla; por defecto, en el catálogo."""
        return CoverRequest(key, path or self.cover_path(info), info.cover_url or "",
                            self.__provider_mgr.get(info.provider_id).image_headers(), info.provider_id.value)
