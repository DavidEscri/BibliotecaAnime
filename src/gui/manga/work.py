__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "work.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La obra que se está mirando: quién es, en qué sitios está, sus capítulos y lo que llevas leído.

Es lo que hay detrás de la ficha, sin nada de Tk. Decide lo que más daño hace si sale
mal: si la obra ya está en la biblioteca. Una guardada trabaja siempre con su fila, venga
de donde venga el clic, y una que no lo está no crea ninguna hasta que hace falta.
"""


from dataclasses import replace
from datetime import timedelta
from enum import Enum
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from APIs.common.manga_models import Capability, MangaInfo, MangaProviderId, PublicationStatus, RelatedManga
from APIs.common.manga_provider_mgr import Answer, Outcome
from APIs.common.manga_rules import ChapterEntry, Match, Verdict, chapter_order, counted_numbers
from dataPersistence.chapter_set import ChapterSet
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import APP, USER, ChapterProgress, Link, MangaRecord, now
from gui.library_item import statuses_of
from gui.manga.chapter_refresher import GONE_FRESH
from gui.manga.manga_texts import volume_of
from utils.threads import start_thread

#: Tiempo durante el que lo mirado de un sitio vale, y durante el que no se vuelve a buscar donde no estaba.
_LINK_FRESH = timedelta(minutes=30)
_MISSING_FRESH = timedelta(days=7)

#: Pregunta si una obra parecida que ya está guardada es la misma: True, False o None si no se contesta.
AskSame = Callable[[MangaRecord], Optional[bool]]


class WorkState(Enum):
    LOADING = "loading"
    READY = "ready"
    FAILED = "failed"


class Work:
    """Una obra abierta. Se usa desde el hilo de Tk; lo que sale a la red va en los suyos.

    :ivar record: Su fila en la biblioteca, o None si no la tiene. Una fila puede no tener ningún
        estado: es una obra que se ha empezado sin guardarla.
    :ivar links: La obra en cada sitio, con sus capítulos.
    :ivar entries: Una entrada por capítulo, del primero al último, entre todos los sitios.
    :ivar doubt: Obra guardada que se parece tanto que hay que preguntar si es ésta.
    :ivar twin: Otra obra guardada que es la misma con otro título: lo dicen sus identificadores.
    :ivar waiting: Sitios a los que se está preguntando.
    :ivar failures: Sitios que no han podido contestar.
    """

    def __init__(self, hub, infos: Sequence[MangaInfo] = (), record: Optional[MangaRecord] = None):
        """
        :param hub: MangaHub.
        :param infos: La obra en uno o varios sitios, como la da un listado o ya completa.
        :param record: Su fila, si está en la biblioteca. Quien la conozca tiene que pasarla.
        """
        self.__hub = hub
        self.__infos: List[MangaInfo] = list(infos)
        self.record: Optional[MangaRecord] = None
        self.links: Dict[MangaProviderId, Link] = {}
        self.entries: List[ChapterEntry] = []
        self.publication: Verdict = Verdict()
        self.progress: Dict[str, ChapterProgress] = {}
        self.doubt: Optional[MangaRecord] = None
        self.twin: Optional[MangaRecord] = None
        self.waiting: Set[MangaProviderId] = set()
        self.failures: Dict[MangaProviderId, Answer] = {}
        self.state = WorkState.LOADING
        #: Lo último que había visto el usuario al abrirla: de ahí sale qué es nuevo.
        self.seen_until: Optional[str] = None
        #: Sección de la que ha salido al pasar sola a «Finalizados» en esta visita; None si no ha pasado.
        self.auto_finished_from: Optional[LibraryStatus] = None
        #: Ids que el usuario ha separado de una obra sin guardar; de una guardada, los sabe su fila.
        self.__rejected: Dict[MangaProviderId, List[str]] = {}
        self.__on_change: Callable[[], None] = lambda: None
        self.__chapters = ChapterSet()
        if record is not None:
            self.__adopt(record)
            return
        for info in self.__infos:
            if info.chapters is not None:
                self.links.setdefault(info.provider_id, Link.from_info(info))
        if self.links:
            self.__recognize()
            self.__recount()

    # ------------------------------------------------------------------
    # Lo que se puede consultar
    # ------------------------------------------------------------------
    @property
    def info(self) -> MangaInfo:
        """:return: Lo que se cuenta de ella: lo guardado o, si no lo está, lo que da su sitio y, donde calle, los demás."""
        if self.record is not None:
            return self.record.to_manga_info()
        link = self.links.get(self.main_provider_id)
        if link is None:
            return self.__infos[0]
        missing = {name: next((value for other in self.links.values() if (value := getattr(other.info, name))), None)
                   for name in ("synopsis", "genres", "authors", "artists", "format", "year") if not getattr(link.info, name)}
        return replace(link.info, **{name: value for name, value in missing.items() if value})

    @property
    def main_provider_id(self) -> Optional[MangaProviderId]:
        """:return: El sitio que sirve la ficha."""
        if self.record is not None:
            return self.record.main_provider_id
        return next(iter(self.links), self.__infos[0].provider_id)

    @property
    def statuses(self) -> FrozenSet[LibraryStatus]:
        return statuses_of(self.record) if self.record is not None else frozenset()

    @property
    def read(self) -> ChapterSet:
        return self.record.read if self.record is not None else ChapterSet()

    @property
    def total_count(self) -> int:
        """:return: Capítulos que cuentan, entre todos los sitios."""
        return self.__chapters.count()

    @property
    def read_count(self) -> int:
        return self.__chapters.count_read(self.read)

    @property
    def titles(self) -> List[str]:
        """:return: Todos los títulos que se le conocen, el principal delante."""
        titles = [self.info.title, *(self.info.alt_titles or [])]
        for info in [*(link.info for link in self.links.values()), *self.__infos]:
            titles += [info.title, *(info.alt_titles or [])]
        return list(dict.fromkeys(title for title in titles if title))

    def next_chapter(self) -> Optional[str]:
        """:return: Clave del capítulo por el que toca seguir, o None si no queda ninguno por delante."""
        if self.record is not None:
            upcoming = self.record.next_chapter()
            return upcoming[0] if upcoming is not None else None
        return self.__chapters.next_unread(ChapterSet(), None)

    def position(self, key: str) -> Optional[ChapterProgress]:
        """:return: Por dónde se dejó un capítulo a medias, o None si no se ha empezado o ya está leído."""
        progress = self.progress.get(key)
        return progress if progress is not None and progress.finished_at is None and key not in self.read else None

    def entry(self, key: str) -> Optional[ChapterEntry]:
        return next((entry for entry in self.entries if entry.key == key), None)

    @property
    def rejected(self) -> Dict[MangaProviderId, List[str]]:
        """:return: Ids de cada sitio que el usuario dijo que no son esta obra."""
        return self.record.rejected_links if self.record is not None else self.__rejected

    @property
    def loose_site(self) -> Optional[MangaProviderId]:
        """:return: El sitio en el que ya se ha leído en páginas sueltas porque el de la ficha la da en tiras; None si no se sabe."""
        read_loose = {progress.provider_id for progress in self.progress.values() if progress.total_pages and not progress.strips}
        return next((provider_id for provider_id in self.__hub.provider_mgr.providers_with(Capability.PAGE_SIZES)
                     if provider_id in read_loose and provider_id in self.links and provider_id is not self.main_provider_id), None)

    @property
    def related(self) -> List[Tuple[MangaProviderId, RelatedManga]]:
        """:return: Las obras relacionadas y el sitio que las da; vacío si ninguno las ha dado todavía."""
        catalog = self.__hub.catalog
        shown = self.__hub.adult_filter.shown_related
        return next(([(link.provider_id, work) for work in works] for link in self.links.values()
                     if (works := shown(link.provider_id, catalog.related(link.provider_id, link.manga_id)))), [])

    @property
    def is_adult(self) -> bool:
        """:return: True si es para adultos: de una guardada, si se guardó como tal."""
        return self.record.is_adult if self.record is not None else self.__hub.adult_filter.is_adult(self.full_infos())

    def full_infos(self) -> List[MangaInfo]:
        """:return: Todo lo que se sabe de ella, para volver a abrirla sin salir a la red."""
        return [link.info for link in self.links.values()] or list(self.__infos)

    # ------------------------------------------------------------------
    # Carga
    # ------------------------------------------------------------------
    def load(self, on_change: Callable[[], None]) -> None:
        """Pide lo que falte y vuelve en el acto. Lo guardado ya se puede enseñar.

        Primero, la ficha en el sitio del que se viene; con ella, los demás a la vez.

        :param on_change: Se llama en el hilo de Tk cada vez que cambia algo.
        """
        self.__on_change = on_change
        if self.record is None and not self.links:
            self.__load_first()
        else:
            self.__complete()

    def __load_first(self) -> None:
        """Pide la ficha a los sitios en los que se sabe que está, hasta que conteste uno."""
        self.state, self.failures = WorkState.LOADING, {}
        infos, catalog, post = list(self.__infos), self.__hub.catalog, self.__hub.post

        def _ask() -> None:
            answers = []
            for info in infos:
                answers.append(catalog.full_info(info.provider_id, info.id))
                if answers[-1].outcome is Outcome.EMPTY and info.title:
                    # El sitio puede haberle cambiado el id desde que se supo de ella.
                    answers[-1] = catalog.find_in_site(info.provider_id, info, [info.id])
                if answers[-1].ok:
                    break
            post(self.__on_first, answers)

        start_thread(_ask)

    def __on_first(self, answers: List[Answer]) -> None:
        self.failures = {answer.provider_id: answer for answer in answers if not answer.ok}
        if not answers[-1].ok:
            self.state = WorkState.FAILED
            self.__on_change()
            return
        info: MangaInfo = answers[-1].value
        self.links[info.provider_id] = Link.from_info(info)
        self.__recognize()
        self.__recount()
        # Antes de avisar: así lo primero que se pinta ya sabe a quién se está preguntando.
        self.__complete()
        self.__on_change()

    def __complete(self) -> None:
        """Pregunta por ella, en segundo plano, a los sitios donde no se sabe si está y a los que hace rato que no se mira."""
        reference = replace(self.info, alt_titles=self.titles[1:])
        known = {info.provider_id: info.id for info in reversed(self.__infos)}
        catalog, post = self.__hub.catalog, self.__hub.post
        infos = list(self.__infos)

        def _ask(provider_id: MangaProviderId, manga_id: Optional[str], rejected: List[str], is_linked: bool) -> None:
            if manga_id is None:
                answer = catalog.find_in_site(provider_id, reference, rejected)
            elif is_linked:
                answer = catalog.refresh_in_site(provider_id, manga_id, reference, rejected)
            else:
                answer = catalog.full_info(provider_id, manga_id)
                # Vale también si es la misma que otro de los resultados con los que se ha abierto: puede haberlo dicho el usuario.
                if answer.ok and all(catalog.compare(known_info, answer.value) is not Match.SAME
                                     for known_info in (reference, *infos)):
                    # En el listado parecía la misma, pero su ficha la desmiente.
                    answer = Answer(Outcome.EMPTY, None, provider_id)
            post(self.__on_site, provider_id, manga_id, answer)

        for provider_id in self.__hub.provider_mgr.list_providers():
            link = self.links.get(provider_id)
            rejected = self.rejected.get(provider_id, [])
            missing_since = self.record.not_found_in.get(provider_id, "") if self.record is not None else ""
            if link is not None:
                if (link.checked_at or "") >= now(_LINK_FRESH) or missing_since >= now(GONE_FRESH):
                    continue
                manga_id: Optional[str] = link.manga_id
            else:
                manga_id = known.get(provider_id)
                if manga_id in rejected:
                    manga_id = None
                if manga_id is None and missing_since >= now(_MISSING_FRESH):
                    continue
            self.waiting.add(provider_id)
            start_thread(_ask, provider_id, manga_id, rejected, link is not None)
        self.__ask_volumes()
        self.__identify()

    def __identify(self) -> None:
        """Averigua con certeza qué obra es, si está guardada y no se sabe. Con todos los sitios ya contestados: uno puede decirlo."""
        if self.record is None or self.waiting:
            return
        work_id = self.record.id

        def _on_known(twin_id: Optional[int]) -> None:
            if self.record is not None and self.record.id == work_id:
                self.reload()
                self.twin = self.__hub.library().get(twin_id) if twin_id is not None else None
                self.__on_change()

        self.__hub.bridge.identify(work_id, _on_known)

    def __ask_volumes(self) -> None:
        """Pide en qué tomo va cada capítulo, una vez por obra guardada, si está en algún sitio que lo sepa."""
        manager, record = self.__hub.provider_mgr, self.record
        link = next((self.links[provider_id] for provider_id in manager.providers_with(Capability.VOLUMES)
                     if provider_id in self.links), None)
        if record is None or record.volumes or link is None or not self.__hub.catalog.claim_volumes(record.id):
            return
        persistence, post = self.__hub.persistence, self.__hub.post

        def _save(volumes: Dict[str, List[str]]) -> None:
            persistence.save_volumes(record.id, {name: ranges for name, keys in volumes.items()
                                                 if (ranges := ChapterSet(keys).to_json_value()["n"])})
            if self.record is not None and self.record.id == record.id:
                self.reload()
            self.__hub.library()
            self.__on_change()

        def _ask() -> None:
            answer = manager.ask(link.provider_id, "get_volumes", link.manga_id)
            if answer.ok:
                post(_save, answer.value)

        start_thread(_ask)

    def __on_site(self, provider_id: MangaProviderId, manga_id: Optional[str], answer: Answer) -> None:
        """Suma lo que ha contestado un sitio. Se guarda aunque la ficha ya se haya cerrado: la petición está hecha."""
        self.waiting.discard(provider_id)
        refresher, link = self.__hub.refresher, self.links.get(provider_id)
        if answer.outcome not in (Outcome.OK, Outcome.EMPTY):
            self.failures[provider_id] = answer
        elif self.record is not None:
            if link is not None:
                refresher.update_link(self.record.id, provider_id, link.manga_id, answer.value)
            elif answer.ok:
                refresher.add_link(self.record.id, answer.value)
            elif manga_id is None:
                self.__hub.persistence.mark_not_found(self.record.id, provider_id)
            self.reload()
        elif answer.ok:
            self.links[provider_id] = Link.from_info(answer.value)
            self.__recognize()
            self.__recount()
        if provider_id in self.__hub.provider_mgr.providers_with(Capability.VOLUMES):
            self.__ask_volumes()
        self.__identify()
        self.__on_change()

    # ------------------------------------------------------------------
    # Identidad
    # ------------------------------------------------------------------
    def __recognize(self) -> None:
        """Busca en la biblioteca la obra que se ha abierto sin fila, con todo lo que se sabe de ella."""
        index = self.__hub.library()
        self.doubt = None
        for link in self.links.values():
            record, match = index.find(link.info, thorough=True)
            if match is Match.SAME:
                self.__adopt(record)
                return
            if match is Match.DOUBTFUL:
                self.doubt = self.doubt or record

    def __adopt(self, record: MangaRecord, origin: Optional[str] = None) -> None:
        """Pasa a trabajar con una fila de la biblioteca y le suma los sitios que no tuviera."""
        found = list(self.links.values())
        self.record, self.doubt, self.seen_until = record, None, record.seen_until
        self.reload()
        for link in found:
            if link.provider_id not in self.links:
                self.__hub.refresher.add_link(record.id, link.info, origin or link.origin)
        if found:
            self.reload()

    def reload(self) -> None:
        """Vuelve a leer de la biblioteca lo suyo. Sin fila no hay nada que releer."""
        if self.record is None:
            return
        persistence = self.__hub.persistence
        record = persistence.get_work(self.record.id)
        if record is None:
            return
        self.record = record
        self.links = {link.provider_id: link for link in persistence.get_links(record.id)}
        self.progress = persistence.get_progress(record.id)
        self.__recount()

    def __recount(self) -> None:
        """Junta los capítulos de todos los sitios."""
        self.state = WorkState.READY
        previous = self.record.publication if self.record is not None else None
        self.entries, self.publication = self.__hub.judge(
            list(self.links.values()), self.main_provider_id, previous, self.__hub.anilist_vote(self.record))
        self.__chapters = ChapterSet(entry.key for entry in self.entries)

    def answer_doubt(self, is_same: bool) -> None:
        """Lo que contesta el usuario a si es la que ya tiene. Se recuerda y no se vuelve a preguntar."""
        record = self.doubt
        if record is None:
            return
        if is_same:
            self.__adopt(record, USER)
            return
        self.doubt = None
        for link in self.links.values():
            self.__hub.persistence.reject_link(record.id, link.provider_id, link.manga_id)
        self.__hub.library()

    def answer_twin(self, merge: bool) -> None:
        """Junta esta obra con la otra fila que resulta ser la misma, sin perder lo leído en ninguna, o las deja aparte.

        Si se dejan, se recuerda y no se vuelve a preguntar.
        """
        twin, self.twin = self.twin, None
        persistence = self.__hub.persistence
        if twin is None or self.record is None:
            return
        if not merge:
            for link in persistence.get_links(twin.id):
                persistence.reject_link(self.record.id, link.provider_id, link.manga_id)
            self.__hub.library()
            return
        if persistence.merge_works(twin.id, self.record.id):
            self.__hub.update_union(twin.id)
            self.links = {}
            self.__adopt(persistence.get_work(twin.id))
            self.__hub.library()

    def separate(self, provider_id: MangaProviderId) -> bool:
        """Quita un sitio porque lo que tiene no es esta obra. Se recuerda, y lo leído no se toca.

        :return: False si no se puede: es el que sirve la ficha, o no se ha podido guardar.
        """
        link = self.links.get(provider_id)
        if link is None or provider_id is self.main_provider_id:
            return False
        if self.record is None:
            self.__rejected.setdefault(provider_id, []).append(link.manga_id)
            del self.links[provider_id]
            self.__recount()
            return True
        if not self.__hub.persistence.remove_link(provider_id, link.manga_id):
            return False
        self.__hub.update_union(self.record.id)
        self.reload()
        self.__hub.library()
        return True

    def rejoin(self, provider_id: MangaProviderId) -> None:
        """Deshace separate(): vuelve a pedir la ficha de ese sitio y la suma otra vez."""
        manga_id = self.rejected[provider_id][-1]
        catalog, post = self.__hub.catalog, self.__hub.post
        self.waiting.add(provider_id)

        def _on_answer(answer: Answer) -> None:
            self.waiting.discard(provider_id)
            if not answer.ok:
                self.failures[provider_id] = answer
            elif self.record is not None:
                self.__hub.refresher.add_link(self.record.id, answer.value, USER)
                self.reload()
            else:
                self.__rejected[provider_id].remove(manga_id)
                self.links[provider_id] = Link.from_info(answer.value, USER)
                self.__recount()
            self.__on_change()

        start_thread(lambda: post(_on_answer, catalog.full_info(provider_id, manga_id)))

    # ------------------------------------------------------------------
    # Orden de lectura
    # ------------------------------------------------------------------
    def __neighbour(self, key: str, step: int) -> Optional[str]:
        index = next((index for index, entry in enumerate(self.entries) if entry.key == key), None)
        if index is None or not 0 <= index + step < len(self.entries):
            return None
        return self.entries[index + step].key

    def following(self, key: str) -> Optional[str]:
        """:return: El capítulo que va detrás en la lista, partes incluidas. Tras el último número no van los que no lo llevan."""
        after = self.__neighbour(key, 1)
        return after if after is not None and after.startswith("x:") == key.startswith("x:") else None

    def preceding(self, key: str) -> Optional[str]:
        """:return: El que va delante en la lista, o None si es el primero."""
        return self.__neighbour(key, -1)

    def is_part(self, key: str) -> bool:
        """:return: Si es una parte (139.1) de un capítulo que existe entero: puede ser el mismo en otra versión."""
        season, _, number = key.rpartition(":")
        whole = number.split(".")[0]
        return "." in number and whole != "0" and self.entry(f"{season}:{whole}" if season else whole) is not None

    def following_number(self, key: str) -> Optional[str]:
        """:return: El siguiente capítulo saltándose las partes de éste."""
        after = self.following(key)
        while after is not None and self.is_part(after):
            after = self.following(after)
        return after

    def missing_before(self, key: str, following: str) -> Optional[Tuple[int, int]]:
        """:return: Primer y último número que faltan entre dos capítulos seguidos de la lista, o None si no falta ninguno."""
        (season, number, _), (next_season, next_number, _) = chapter_order(key), chapter_order(following)
        first, last = int(number) + 1, int(next_number) - 1
        return (first, last) if season == next_season and first <= last and not following.startswith("x:") else None

    def missing_reason(self) -> str:
        """:return: Por qué faltan capítulos: nadie los tiene, o es que aún no lo sabemos."""
        if self.waiting:
            return "Los estamos buscando en los demás sitios."
        manager = self.__hub.provider_mgr
        if self.failures or any(map(manager.is_paused, manager.list_providers())):
            return "No los tiene ninguno de los sitios que han contestado."
        return "No los tiene ningún sitio."

    def unread_before(self, key: str) -> List[int]:
        """Los números sin leer que van antes de un capítulo, para ofrecer marcarlos.

        Solo si el que va justo antes es uno de ellos: a quien empezó por el 86 se le pregunta
        al acabar el 86, y no otra vez en cada uno de los siguientes.
        """
        if key.startswith("x:"):
            return []
        season, number, _ = chapter_order(key)
        by_number: Dict[int, List[str]] = {}
        for entry in self.entries:
            order = chapter_order(entry.key)
            if order[0] == season and 1 <= int(order[1]) < int(number):
                by_number.setdefault(int(order[1]), []).append(entry.key)
        prefix = f"t{season}:" if season else ""
        unread = [number for number, keys in by_number.items()
                  if f"{prefix}{number}" not in self.read and not all(key in self.read for key in keys)]
        return unread if unread and unread[-1] == max(by_number) else []

    def volume_of(self, key: str) -> str:
        """:return: El tomo en el que está un capítulo, o vacío si no se sabe."""
        known = volume_of(self.record.volumes, key) if self.record is not None else ""
        entry = self.entry(key)
        return known or next((version.volume for version in (entry.versions if entry is not None else ()) if version.volume), "")

    # ------------------------------------------------------------------
    # Leer
    # ------------------------------------------------------------------
    def save_place(self, progress: ChapterProgress) -> bool:
        """Guarda por dónde va un capítulo. Si la obra no está en la biblioteca, le crea la fila, sin ningún estado.

        Releer uno terminado no cambia nada: por dónde se sigue es por el que toca, no por el que se repasa.

        :return: False si no se ha podido, o si antes hay que preguntar si es otra que ya se tiene.
        """
        if progress.chapter_key in self.read:
            return True
        if not self.__ensure_record(lambda _record: None):
            return False
        if not self.__hub.persistence.save_position(self.record.id, progress):
            return False
        self.progress[progress.chapter_key] = progress
        return True

    def finish(self, progress: ChapterProgress) -> bool:
        """Marca como leído un capítulo, y solo ése, al terminarlo en el lector.

        La obra que se empieza pasa a «Leyendo»; la que se termina, si ha acabado, a «Finalizados».

        :return: False si no se ha podido guardar.
        """
        if progress.chapter_key in self.read:
            return True
        if not self.__ensure_record(lambda _record: None):
            return False
        persistence = self.__hub.persistence
        if not persistence.finish_chapter(self.record.id, progress):
            return False
        if self.record.library_status in (None, LibraryStatus.PENDING):
            persistence.set_status(self.record.id, LibraryStatus.WATCHING, True)
        self.reload()
        self.__finish_if_read_whole()
        self.__hub.library()
        return True

    def is_read_whole(self) -> bool:
        """:return: Si se ha leído el último capítulo y no queda ninguno desde el primero que se leyó.

        No pide que se empezara por el 1: quien sigue en el 86 después del anime también la termina. Haber
        abierto solo el último no es leerla.
        """
        last = self.__chapters.last_number()
        first_read = next((key for key in self.read if counted_numbers([key])), None)
        if last is None or first_read is None or self.__chapters.next_unread(self.read, first_read) is not None:
            return False
        return self.read_count > 1 or self.total_count == 1

    def __finish_if_read_whole(self) -> None:
        """Pasa la obra a «Finalizados» si ha acabado y se ha leído, salvo que el usuario ya dijera que no."""
        record, last = self.record, self.__chapters.last_number()
        if (self.publication.status is not PublicationStatus.FINISHED or record.is_finished or not self.is_read_whole()
                or (record.auto_finish_declined is not None and last <= record.auto_finish_declined)):
            return
        previous = record.library_status
        if self.__hub.persistence.set_status(record.id, LibraryStatus.FINISHED, True, by=APP):
            self.auto_finished_from = previous
            self.reload()

    def undo_auto_finish(self) -> None:
        """Devuelve a su sección la obra que se acaba de pasar sola a «Finalizados»."""
        self.__hub.persistence.undo_auto_finish(self.record.id, self.auto_finished_from)
        self.auto_finished_from = None
        self.reload()
        self.__hub.library()

    def set_rating(self, rating: Optional[int]) -> bool:
        saved = self.__hub.persistence.set_rating(self.record.id, rating)
        self.reload()
        self.__hub.library()
        return saved

    # ------------------------------------------------------------------
    # Lo que cambia el usuario
    # ------------------------------------------------------------------
    def __ensure_record(self, ask_same: AskSame) -> bool:
        """Le crea una fila si no la tiene, asegurándose antes de que no esté ya con otro nombre.

        :return: False si no se ha podido guardar o el usuario no ha querido seguir.
        """
        if self.record is not None:
            return True
        # Entre que se abrió y ahora puede haberse guardado desde otro sitio.
        self.__recognize()
        if self.record is None and self.doubt is not None:
            is_same = ask_same(self.doubt)
            if is_same is None:
                return False
            self.answer_doubt(is_same)
        if self.record is not None:
            return True
        links = list(self.links.values())
        # Con ello oculto no se marca: lo que se guarda viéndolo no puede desaparecer después.
        is_adult = self.__hub.provider_mgr.includes_adults and self.is_adult
        work_id = self.__hub.persistence.create_work(replace(self.info, is_adult=is_adult), links)
        if work_id is None:
            return False
        cover_name = self.__hub.persistence.get_work(work_id).cover_name
        for link in links:
            self.__hub.covers.adopt(cover_name, link.provider_id.value, link.manga_id)
            self.__hub.persistence.fill_details(work_id, link.info)
            self.__hub.refresher.save_ids(work_id, link.info.external_ids)
        for provider_id, manga_ids in self.__rejected.items():
            for manga_id in manga_ids:
                self.__hub.persistence.reject_link(work_id, provider_id, manga_id)
        self.__hub.update_union(work_id)
        self.__hub.persistence.mark_seen(work_id)
        self.record = self.__hub.persistence.get_work(work_id)
        self.reload()
        self.__identify()
        return True

    def toggle_status(self, status: LibraryStatus, ask_same: AskSame) -> bool:
        """Enciende o apaga un estado, guardando la obra si hace falta.

        :param ask_same: Pregunta por la obra parecida que ya esté guardada.
        :return: False si no ha cambiado nada.
        """
        turn_on = status not in self.statuses
        if not self.__ensure_record(ask_same) or (turn_on and status in self.statuses):
            # Era una obra guardada que aún no se había reconocido, y ya lo tenía.
            return False
        changed = self.__hub.persistence.set_status(self.record.id, status, turn_on)
        self.reload()
        self.__hub.library()
        return changed

    def set_read(self, key: str, read: bool, ask_same: AskSame, finishes: bool = False) -> Optional[List[str]]:
        """Marca un capítulo y todos los anteriores, o desmarca solo ése.

        Como en el anime, marcar en una obra sin ningún estado la pone en «Leyendo».

        :param finishes: Si con eso queda leída entera, la da por terminada. Es cosa del lector, no del interruptor.
        :return: Los que han cambiado, para poder deshacerlo; None si no se ha podido guardar.
        """
        if not self.__ensure_record(ask_same):
            return None
        persistence = self.__hub.persistence
        changed = persistence.set_read(self.record.id, self.__up_to(key) if read else [key], read)
        if changed and read and not self.statuses:
            persistence.set_status(self.record.id, LibraryStatus.WATCHING, True)
        self.reload()
        if finishes and changed:
            self.__finish_if_read_whole()
        self.__hub.library()
        return changed

    def undo_read(self, keys: Sequence[str]) -> None:
        """Desmarca los capítulos que marcó set_read()."""
        self.__hub.persistence.set_read(self.record.id, keys, False)
        self.reload()
        self.__hub.library()

    def __up_to(self, key: str) -> List[str]:
        """:return: Un capítulo y los que van antes. Uno sin número no va detrás de ninguno: solo él."""
        if key.startswith("x:"):
            return [key]
        last = chapter_order(key)
        return [entry.key for entry in self.entries if chapter_order(entry.key) <= last]

    def hide_from_resume(self) -> None:
        """La quita de «Seguir leyendo» sin borrar por dónde iba."""
        self.__hub.persistence.set_resume_hidden(self.record.id, True)
        self.reload()
        self.__hub.library()

    def mark_seen(self) -> None:
        """Anota que se ha visto hasta el último capítulo. Lo que era nuevo al abrirla lo sigue siendo mientras se mira."""
        if self.record is not None and self.record.seen_until != self.record.last_chapter_key:
            self.__hub.persistence.mark_seen(self.record.id)
            self.reload()
