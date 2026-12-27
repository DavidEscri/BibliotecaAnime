__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "work_index.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La biblioteca de manga en memoria, para reconocer en ella lo que llega de la red.

Es una foto: se rehace cuando la biblioteca cambia. Sin red ni disco, así que se puede
usar desde cualquier hilo.
"""

from collections import Counter
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from APIs.common.manga_models import MangaInfo, MangaProviderId
from APIs.common.manga_rules import Match, same_work
from APIs.common.provider_base import ProviderRegistry
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import Link, MangaRecord


class WorkIndex:
    """Las obras guardadas, buscables por vínculo, por identificador externo y por título."""

    def __init__(self, records: List[MangaRecord], links_by_work: Dict[int, List[Link]]):
        """
        :param records: Todas las obras.
        :param links_by_work: Sus vínculos, sin la lista de capítulos.
        """
        self.records = records
        self.links_by_work = links_by_work
        self.__by_id: Dict[int, MangaRecord] = {record.id: record for record in records}
        self.__by_link: Dict[Tuple[MangaProviderId, str], int] = {
            (link.provider_id, link.manga_id): work_id for work_id, links in links_by_work.items() for link in links}
        #: Cada obra con todos los títulos que le dan sus sitios, para compararla de una vez.
        self.__infos: Dict[int, MangaInfo] = {}
        self.__by_title: Dict[str, Set[int]] = {}
        for record in records:
            info = record.to_manga_info()
            info.alt_titles = self.titles_of(record)[1:]
            self.__infos[record.id] = info
            for title in (info.title, *info.alt_titles):
                normalized = ProviderRegistry.normalize_title(title)
                if normalized:
                    self.__by_title.setdefault(normalized, set()).add(record.id)

    def get(self, work_id: int) -> Optional[MangaRecord]:
        return self.__by_id.get(work_id)

    def titles_of(self, record: MangaRecord) -> List[str]:
        """:return: El título de la obra y todos los demás que se le conocen, sin repetir."""
        titles = [record.title, *(record.alt_titles or [])]
        for link in self.links_by_work.get(record.id, []):
            titles += [link.info.title, *(link.info.alt_titles or [])]
        return list(dict.fromkeys(title for title in titles if title))

    def by_link(self, provider_id: Optional[MangaProviderId], manga_id: str) -> Optional[MangaRecord]:
        """:return: La obra a la que pertenece el id de un sitio, o None."""
        work_id = self.__by_link.get((provider_id, manga_id))
        return self.__by_id.get(work_id) if work_id is not None else None

    def find(self, info: MangaInfo, thorough: bool = False) -> Tuple[Optional[MangaRecord], Match]:
        """Busca qué obra guardada es ésta: por vínculo, por identificador externo y por título.

        Lo que el usuario separó de una obra no se le vuelve a atribuir.

        :param info: Ficha o resultado de un sitio, sellado con su proveedor.
        :param thorough: Compara con toda la biblioteca, por si el título solo se parece. Es lo que
            hay que usar antes de guardar; para sellar una lista basta con el título exacto.
        :return: La obra y SAME, la más parecida y DOUBTFUL, o None y OTHER.
        """
        linked = self.by_link(info.provider_id, info.id)
        if linked is not None:
            return linked, Match.SAME
        titles = (ProviderRegistry.normalize_title(title) for title in (info.title, *(info.alt_titles or [])))
        candidates: Iterable[int] = self.__by_id if thorough else set().union(
            *(self.__by_title.get(title, ()) for title in titles))
        doubtful: Optional[MangaRecord] = None
        for work_id in sorted(candidates):
            record = self.__by_id[work_id]
            if info.id in record.rejected_links.get(info.provider_id, []):
                continue
            match, _ = same_work(info, self.__infos[work_id])
            if match is Match.SAME:
                return record, match
            if match is Match.DOUBTFUL and doubtful is None:
                doubtful = record
        return doubtful, Match.DOUBTFUL if doubtful is not None else Match.OTHER

    def find_any(self, infos: Sequence[MangaInfo]) -> Optional[MangaRecord]:
        """Busca qué obra guardada es una dada por varios sitios.

        Un vínculo puede ser de otra que se llama casi igual: si entre los sitios está el que sirve la ficha guardada, manda él.

        :return: La obra, o None si no está guardada o es dudoso.
        """
        for record in (record for record, match in map(self.find, infos) if match is Match.SAME):
            main = next((info for info in infos if info.provider_id is record.main_provider_id), None)
            if main is None or self.by_link(main.provider_id, main.id) is record or same_work(main, record.to_manga_info())[0] is Match.SAME:
                return record
        return None

    def counts(self) -> Counter:
        """:return: Cuántas obras hay en cada sección."""
        return Counter(status for record in self.records for status in LibraryStatus if getattr(record, status.value))
