__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "genre_offers.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Por qué géneros recomendar en «Te puede interesar»: lo que las dos fichas le proponen a la pestaña.

No importa nada del manga, porque también lo usa la ficha del anime.
"""

from enum import Enum
from itertools import combinations
from typing import Callable, List, Optional, Sequence, Type

from APIs.metadata.anilist import MediaNode
from APIs.metadata.genre_rules import rank_genres, same_in_catalogue, starting_points
from gui.components.recommendations_tab import GenreOffer

#: Cuántas propuestas se prueban, como mucho, si con las primeras sale muy poco. Cada una es una petición al sitio.
MAX_STARTS = 3


def offer_from_site(genres: Sequence[Enum], can_combine: Callable[[List[Enum]], bool]) -> GenreOffer:
    """Los géneros tal y como los da el sitio de la obra, empezando por los dos primeros que sepa cruzar, o por uno.

    :param genres: Al menos uno, y todos de los que el sitio sabe filtrar.
    """
    start = next((list(pair) for pair in combinations(genres, 2) if can_combine(list(pair))), [genres[0]])
    return GenreOffer(tuple(genres), (start,))


def offer_from_work(work: Optional[MediaNode], site_genres: Sequence[str], catalogue: Type[Enum],
                    can_combine: Callable[[List[Enum]], bool]) -> Optional[GenreOffer]:
    """Los géneros que de verdad caracterizan a la obra, delante.

    :param work: La obra en AniList, o None si no se sabe cuál es.
    :param site_genres: Los que le pone su sitio, como valores del catálogo.
    :param catalogue: AnimeGenreFilter o MangaGenre.
    :return: None si no se sabe nada mejor que lo del sitio.
    """
    ranked = rank_genres(work, site_genres) if work is not None else None
    if ranked is None:
        return None
    values = [genre.value for genre in catalogue]
    names = filter(None, (same_in_catalogue(genre, values) for genre in ranked))
    genres = [genre for genre in map(catalogue, dict.fromkeys(names)) if can_combine([genre])]
    return GenreOffer(tuple(genres), starting_points(genres, can_combine, MAX_STARTS)) if genres else None
