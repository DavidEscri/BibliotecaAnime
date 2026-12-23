__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "work.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La obra que se está mirando: quién es, en qué sitios está, sus capítulos y lo que llevas leído.

Es lo que hay detrás de la ficha, sin nada de Tk. Decide lo que más daño hace si sale
mal: si la obra ya está en la biblioteca. Una guardada trabaja siempre con su fila, venga
de donde venga el clic, y una que no lo está no crea ninguna hasta que hace falta.
"""

import threading

from dataclasses import replace
from datetime import timedelta
from enum import Enum
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Set

from APIs.common.manga_models import MangaInfo, MangaProviderId
from APIs.common.manga_provider_mgr import Answer, Outcome
from APIs.common.manga_rules import ChapterEntry, Match, Verdict, chapter_order, same_work
from dataPersistence.chapter_set import ChapterSet
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import USER, ChapterProgress, Link, MangaRecord, now
from gui.library_item import statuses_of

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
        self.waiting: Set[MangaProviderId] = set()
        self.failures: Dict[MangaProviderId, Answer] = {}
        self.state = WorkState.LOADING
        #: Lo último que había visto el usuario al abrirla: de ahí sale qué es nuevo.
        self.seen_until: Optional[str] = None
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
        """:return: Lo que se cuenta de ella: lo guardado o, si no lo está, lo que da su sitio."""
        if self.record is not None:
            return self.record.to_manga_info()
        link = self.links.get(self.main_provider_id)
        return link.info if link is not None else self.__infos[0]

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
                if answers[-1].ok:
                    break
            post(self.__on_first, answers)

        threading.Thread(target=_ask, daemon=True).start()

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

        def _ask(provider_id: MangaProviderId, manga_id: Optional[str], rejected: List[str], is_linked: bool) -> None:
            if manga_id is None:
                answer = catalog.find_in_site(provider_id, reference, rejected)
            else:
                answer = catalog.full_info(provider_id, manga_id)
                if answer.ok and not is_linked and same_work(reference, answer.value)[0] is not Match.SAME:
                    # En el listado parecía la misma, pero su ficha la desmiente.
                    answer = Answer(Outcome.EMPTY, None, provider_id)
            post(self.__on_site, provider_id, manga_id, answer)

        for provider_id in self.__hub.provider_mgr.list_providers():
            link = self.links.get(provider_id)
            rejected = self.record.rejected_links.get(provider_id, []) if self.record is not None else []
            if link is not None:
                if (link.checked_at or "") >= now(_LINK_FRESH):
                    continue
                manga_id: Optional[str] = link.manga_id
            else:
                manga_id = known.get(provider_id)
                if manga_id in rejected:
                    manga_id = None
                if (manga_id is None and self.record is not None
                        and self.record.not_found_in.get(provider_id, "") >= now(_MISSING_FRESH)):
                    continue
            self.waiting.add(provider_id)
            threading.Thread(target=_ask, args=(provider_id, manga_id, rejected, link is not None), daemon=True).start()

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
        self.entries, self.publication = self.__hub.judge(list(self.links.values()), self.main_provider_id, previous)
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
        work_id = self.__hub.persistence.create_work(self.info, links)
        if work_id is None:
            return False
        for link in links:
            self.__hub.covers.adopt(work_id, link.provider_id.value, link.manga_id)
            self.__hub.persistence.fill_details(work_id, link.info)
        self.__hub.update_union(work_id)
        self.__hub.persistence.mark_seen(work_id)
        self.record = self.__hub.persistence.get_work(work_id)
        self.reload()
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

    def set_read(self, key: str, read: bool, ask_same: AskSame) -> Optional[List[str]]:
        """Marca un capítulo y todos los anteriores, o desmarca solo ése.

        Como en el anime, marcar en una obra sin ningún estado la pone en «Leyendo».

        :return: Los que han cambiado, para poder deshacerlo; None si no se ha podido guardar.
        """
        if not self.__ensure_record(ask_same):
            return None
        persistence = self.__hub.persistence
        changed = persistence.set_read(self.record.id, self.__up_to(key) if read else [key], read)
        if changed and read and not self.statuses:
            persistence.set_status(self.record.id, LibraryStatus.WATCHING, True)
        self.reload()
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
