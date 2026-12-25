__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "chapter_refresher.py"
__version__ = "0.4"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Refresco en segundo plano de los capítulos de la biblioteca de manga.

Lo guardado es lo que había el día en que se miró. Con varios sitios por obra,
preguntar a todos serían cientos de peticiones, así que se ahorra de tres maneras:

- de cada obra se mira solo el vínculo que va más adelantado; los demás, al abrir su ficha;
- una portada ya descargada dice qué ha cambiado: lo que no sale en ella y se miró
  después de su novedad más antigua, sigue igual;
- como mucho ``MAX_PER_PASS`` peticiones cada vez, empezando por lo que lleva más sin mirarse.

Escribe en la biblioteca sin que el usuario lo pida, y por eso una respuesta vacía o
más corta que lo guardado no toca nada: el sitio puede estar a medias.
"""

import os

from dataclasses import replace
from datetime import timedelta
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from APIs.common.manga_models import ExternalIds, MangaInfo, MangaProviderId
from APIs.common.manga_provider_mgr import Answer, Outcome
from APIs.common.manga_rules import chapter_order
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import APP, AUTO, Link, MangaRecord, now
from gui.manga.manga_catalog import FeedStatus
from gui.provider_queue import ProviderQueue, ProviderTask

#: Tiempo durante el que no se vuelve a mirar un vínculo del que el sitio ha dicho que ya no existe. Es poco
#: porque un sitio en obras contesta lo mismo.
GONE_FRESH = timedelta(days=1)

#: Lo que identifica una tarea: la obra y su id en el sitio.
_LinkKey = Tuple[int, str]


class ChapterRefresher:
    """Pone al día las obras guardadas y avisa de las que cambian.

    La red va en los hilos de la cola; escribir en la BD y avisar a las vistas, en el de Tk.
    """

    #: Peticiones que puede encolar cada llamada a refresh().
    MAX_PER_PASS: int = 12

    def __init__(self, hub):
        """
        :param hub: MangaHub, del que salen la biblioteca, los proveedores y las portadas.
        """
        self.__hub = hub
        self.__queue: ProviderQueue[Answer] = ProviderQueue(hub.main_window, self.__fetch, self.__apply)
        self.__listeners: List[Callable[[int], None]] = []

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def subscribe(self, listener: Callable[[int], None]) -> None:
        """Registra a quien hay que avisar, en el hilo de Tk, con el número de cada obra que cambie."""
        self.__listeners.append(listener)

    def refresh(self, work_ids: Iterable[int], urgent: bool = False) -> None:
        """Encola las obras que no se hayan mirado hace poco y vuelve en el acto.

        :param work_ids: Obras, en el orden en que interesan.
        :param urgent: Las pone delante de la cola: es lo que la vista tiene en pantalla.
        """
        pending = [(link.checked_at or "", work_id, link) for work_id, link in self.__stale_links(work_ids)
                   if not self.__unchanged_in_feed(work_id, link)]
        # Lo que lleva más sin mirarse, primero: con más obras que el tope, a todas les llega el turno.
        pending.sort(key=lambda item: item[0])
        self.__queue.add([ProviderTask(link.provider_id, (work_id, link.manga_id))
                          for _, work_id, link in pending[:self.MAX_PER_PASS]], urgent=urgent)

    def needs_check(self, work_ids: Iterable[int]) -> bool:
        """:return: True si alguna de esas obras lleva un rato sin mirarse."""
        return bool(self.__stale_links(work_ids))

    def forget_failures(self) -> None:
        """Vuelve a preguntar a los sitios que se habían dado por caídos."""
        self.__queue.forget_failures()

    # ------------------------------------------------------------------
    # Qué merece una petición
    # ------------------------------------------------------------------
    def __stale_links(self, work_ids: Iterable[int]) -> List[Tuple[int, Link]]:
        """:return: De cada obra que no se haya mirado hace poco, el vínculo por el que hay que preguntar."""
        library = self.__hub.last_library
        recent = now(timedelta(seconds=self.__queue.FRESH_FOR_S))
        stale: List[Tuple[int, Link]] = []
        for work_id in work_ids:
            record = library.get(work_id)
            link = self.__leading_link(library.links_by_work.get(work_id, []), record.not_found_in if record is not None else {})
            if link is not None and (link.checked_at or "") < recent:
                stale.append((work_id, link))
        return stale

    def __leading_link(self, links: List[Link], not_found_in: Dict[MangaProviderId, str]) -> Optional[Link]:
        """:param not_found_in: Cuándo dijo cada sitio que no tiene la obra.
        :return: El vínculo que va más adelantado de los que se pueden consultar, o None.
        """
        provider_mgr = self.__hub.provider_mgr
        usable = [link for link in links
                  if link.provider_id in provider_mgr.list_providers() and not provider_mgr.is_paused(link.provider_id)
                  and not_found_in.get(link.provider_id, "") < now(GONE_FRESH)]
        # A igualdad gana el primero, que es el sitio preferido.
        return max(usable, key=lambda link: chapter_order(link.info.last_chapter or "0"), default=None)

    def __unchanged_in_feed(self, work_id: int, link: Link) -> bool:
        """:return: True si la portada de su sitio, ya descargada, basta para saber que la obra sigue igual."""
        feed, age = self.__hub.catalog.feed(link.provider_id), self.__hub.catalog.feed_age(link.provider_id)
        if feed.status is not FeedStatus.READY or age is None or age > self.__queue.FRESH_FOR_S:
            return False
        listed: Optional[MangaInfo] = next((info for info in feed.items if info.id == link.manga_id), None)
        if listed is not None:
            known = {chapter.key for full in self.__hub.persistence.get_links(work_id)
                     if full.provider_id is link.provider_id for chapter in full.info.chapters or []}
            return bool(known) and all(chapter.key in known for chapter in listed.latest_chapters or [])
        moments = [info.latest_chapters[0].released_at for info in feed.items if info.latest_chapters]
        oldest = min((moment for moment in moments if moment), default=None)
        return oldest is not None and (link.checked_at or "") > oldest

    # ------------------------------------------------------------------
    # Hilo de cada proveedor
    # ------------------------------------------------------------------
    def __fetch(self, task: ProviderTask) -> Optional[Answer]:
        """Pide la ficha con sus capítulos, o la busca si el sitio le ha cambiado el id. Que ya no la tenga es una
        respuesta, no un fallo suyo.
        """
        work_id, manga_id = task.key
        library = self.__hub.last_library
        record = library.get(work_id)
        if record is None:
            return Answer(Outcome.EMPTY, None, task.provider_id)
        info = replace(record.to_manga_info(), alt_titles=library.titles_of(record)[1:])
        answer = self.__hub.catalog.refresh_in_site(task.provider_id, manga_id, info, record.rejected_links.get(task.provider_id, []))
        return answer if answer.outcome in (Outcome.OK, Outcome.EMPTY) else None

    # ------------------------------------------------------------------
    # Hilo de Tk
    # ------------------------------------------------------------------
    def __apply(self, task: ProviderTask, answer: Answer) -> None:
        if self.__hub.main_window.winfo_exists():
            work_id, manga_id = task.key
            self.update_link(work_id, task.provider_id, manga_id, answer.value)

    def update_link(self, work_id: int, provider_id: MangaProviderId, manga_id: str, info: Optional[MangaInfo]) -> None:
        """Guarda lo que haya cambiado de una obra en un sitio y avisa a las vistas.

        Se relee el vínculo antes de escribir: mientras llegaba la respuesta pudo
        separarse de la obra o cambiar de id.

        :param info: Su ficha recién pedida, con capítulos; None si el sitio dice que no la tiene. Si llega
            con otro id, es que el sitio se lo ha cambiado.
        """
        persistence = self.__hub.persistence
        link = next((link for link in persistence.get_links(work_id)
                     if (link.provider_id, link.manga_id) == (provider_id, manga_id)), None)
        if link is None:
            return
        if info is None:
            print(f"[{provider_id.value}] {manga_id}: dice que ya no la tiene; se deja lo que había")
            persistence.mark_checked(provider_id, manga_id)
            persistence.mark_not_found(work_id, provider_id)
            return
        known, was_missing = link.info.chapters or [], provider_id in persistence.get_work(work_id).not_found_in
        if info.id != manga_id:
            if not persistence.relocate_link(provider_id, manga_id, info.id):
                return
            # Los capítulos se cambian aunque sean menos: los de antes llevan a direcciones que ya no existen.
            print(f"[{provider_id.value}] {manga_id} es ahora {info.id}")
            manga_id, was_missing = info.id, True
        elif len(info.chapters or []) < len(known):
            print(f"[{provider_id.value}] {manga_id}: contesta con menos capítulos de los guardados; se dejan los que había")
            persistence.mark_checked(provider_id, manga_id)
            return
        self.save_ids(work_id, info.external_ids)
        self.__fetch_cover(work_id, info)
        if (not was_missing and [chapter.key for chapter in info.chapters] == [chapter.key for chapter in known]
                and info.declared_status is link.info.declared_status):
            persistence.mark_checked(provider_id, manga_id)
            return
        if persistence.save_link(work_id, Link(provider_id, manga_id, info, now(), link.origin)):
            self.__announce(work_id)

    def add_link(self, work_id: int, info: MangaInfo, origin: str = AUTO) -> bool:
        """Suma a una obra guardada un sitio en el que se acaba de encontrar, y avisa a las vistas.

        :return: False si no se ha podido: ya es de otra obra, o ésta ya está en ese sitio con otro id.
        """
        persistence = self.__hub.persistence
        if not persistence.save_link(work_id, Link.from_info(info, origin)):
            return False
        persistence.fill_details(work_id, info)
        self.save_ids(work_id, info.external_ids)
        self.__fetch_cover(work_id, info)
        self.__announce(work_id)
        return True

    def __fetch_cover(self, work_id: int, info: MangaInfo) -> None:
        """Baja la carátula que da un sitio, si la obra no tiene ninguna, y avisa cuando llega."""
        record = self.__hub.persistence.get_work(work_id)
        if record is None:
            return
        path = self.__hub.covers.library_path(record.cover_name)
        if info.cover_url and not os.path.exists(path):
            self.__hub.covers.fetch([self.__hub.catalog.cover_request(work_id, info, path)],
                                    lambda _request: self.__hub.post(self.__tell, work_id))

    def __tell(self, work_id: int) -> None:
        for listener in list(self.__listeners):
            listener(work_id)

    def save_ids(self, work_id: int, ids: ExternalIds) -> None:
        """Anota los identificadores externos que da un sitio, si la obra no los tenía."""
        record = self.__hub.persistence.get_work(work_id)
        if record is not None and any(value and not getattr(record.external_ids, name) for name, value in vars(ids).items()):
            self.__hub.persistence.save_external_ids(work_id, ids)

    def __reopen_if_returned(self, before: MangaRecord) -> None:
        """Devuelve a «Leyendo» una obra que la aplicación dio por terminada y ha seguido. Lo que terminó el usuario, no se toca.

        :param before: La obra antes de sumarle los capítulos que acaban de llegar.
        """
        after, last = self.__hub.persistence.get_work(before.id), before.chapters.last_number()
        if not before.is_finished or before.finished_by != APP or after is None or (after.chapters.last_number() or 0) <= (last or 0):
            return
        key = after.chapters.next_unread(after.read, str(last))
        if key is not None and self.__hub.persistence.set_status(before.id, LibraryStatus.WATCHING, True, by=APP):
            print(f"«{after.title}» ha vuelto con el capítulo {key}")
            self.__hub.set_returned(before.id, key)

    def check(self, work_id: int, provider_id: MangaProviderId) -> None:
        """Encola el vínculo de una obra con un sitio, si no se ha mirado hace poco."""
        recent = now(timedelta(seconds=self.__queue.FRESH_FOR_S))
        self.__queue.add([ProviderTask(link.provider_id, (work_id, link.manga_id))
                          for link in self.__hub.last_library.links_by_work.get(work_id, [])
                          if link.provider_id is provider_id and (link.checked_at or "") < recent])

    def __announce(self, work_id: int) -> None:
        """Rehace la cuenta de capítulos de una obra y avisa si ha cambiado algo de ella."""
        before = self.__hub.library().get(work_id)
        self.__hub.update_union(work_id)
        if before is not None:
            self.__reopen_if_returned(before)
        after = self.__hub.library().get(work_id)
        if before is None or after is None or before == after:
            return
        if before.total_count != after.total_count:
            print(f"«{after.title}» pasa de {before.total_count} a {after.total_count} capítulos")
        self.__tell(work_id)
