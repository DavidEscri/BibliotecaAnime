__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "episode_news.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Qué episodios de lo que sigues son nuevos para ti.

La biblioteca de anime guarda cuántos hay, no cuántos había la última vez que miraste.
Eso se recuerda aquí, en las preferencias: el último episodio que conocías de cada anime.
Es un número de episodio y no una cuenta para que un hueco que se rellena no parezca nuevo.
"""

import threading

from typing import Dict, Iterable, List

from dataPersistence.animesPersistence import AnimeRecord
from dataPersistence.userPersistence import UserPersistence
from utils.threads import start_thread


class EpisodeNews:
    """Recuerda hasta qué episodio se conocía cada anime. Se usa desde el hilo de Tk."""

    def __init__(self, preferences: UserPersistence):
        """
        :param preferences: Ya abiertas: lo guardado se lee aquí.
        """
        self.__preferences = preferences
        self.__seen: Dict[str, int] = preferences.get_seen_episodes()
        self.__save_lock = threading.Lock()

    def new_episodes(self, anime_record: AnimeRecord) -> List[int]:
        """:return: Los que han salido desde que se miró su ficha y siguen sin verse, en orden."""
        seen = self.__seen.get(str(anime_record.anime_id))
        if seen is None:
            return []
        return sorted(episode for episode in set(anime_record.episodes) - set(anime_record.watched_episodes) if episode > seen)

    def note_known(self, anime_records: Iterable[AnimeRecord]) -> None:
        """Da por conocido lo que hay ahora de los animes de los que no se sabía nada.

        Hay que llamarla antes de ponerlos al día: si no, todo lo que tienen sería nuevo.
        """
        unknown = {str(record.anime_id): max(record.episodes) for record in anime_records
                   if record.episodes and str(record.anime_id) not in self.__seen}
        if unknown:
            self.__seen.update(unknown)
            self.__save()

    def mark_seen(self, anime_id: str, episodes: Iterable[int]) -> None:
        """Anota que se ha abierto la ficha de un anime: lo que hay hoy deja de ser nuevo. Si no se sigue, no hace nada."""
        last = max(episodes, default=None)
        if last is not None and self.__seen.get(str(anime_id), last) != last:
            self.__seen[str(anime_id)] = last
            self.__save()

    def follow(self, anime_records: List[AnimeRecord]) -> None:
        """Dice todo lo que se sigue ahora. Lo que ya no, se olvida, para que lo guardado no crezca sin fin."""
        followed = {str(record.anime_id) for record in anime_records}
        if self.__seen.keys() - followed:
            self.__seen = {anime_id: last for anime_id, last in self.__seen.items() if anime_id in followed}
            self.__save()
        self.note_known(anime_records)

    def __save(self) -> None:
        """Lo guarda en un hilo: en un disco mecánico son más de 100 ms."""
        def _save() -> None:
            # Se lee dentro del cerrojo: tras dos cambios seguidos, los dos hilos guardan el último.
            with self.__save_lock:
                self.__preferences.set_seen_episodes(dict(self.__seen))

        # Sin daemon: cerrar justo después no puede dejarlo a medias.
        start_thread(_save, daemon=False)
