__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "anime_source.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La biblioteca de anime en el modelo neutro que pintan las vistas."""

from typing import Iterable, List, Optional, Tuple

from APIs.common.animeProviderMgr import AnimeProviderManager
from APIs.common.models import MediaType
from dataPersistence.animesPersistence import AnimeRecord
from gui.library_item import LibraryItem, Progress, statuses_of
from utils.utils import find_cached_poster_paths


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


def _count(number: int) -> str:
    """:return: «1 episodio» o «N episodios»."""
    return f"{number} episodio{'' if number == 1 else 's'}"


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
