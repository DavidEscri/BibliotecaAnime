"""
Qué anime es cuál entre los que devuelve una búsqueda por título en AniList.

Reglas puras, sin red y sin nada del manga: las usa también la ficha del anime.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.metadata"
__module__ = "identity_rules.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from typing import Iterable, Optional, Sequence

from APIs.common.provider_base import ProviderRegistry
from APIs.metadata.anilist import MediaNode

#: Parecido mínimo entre dos títulos de anime para que sean el mismo.
SAME_ANIME_THRESHOLD = 0.9

_MUSIC = "MUSIC"


def looks_like(titles: Iterable[str], node: MediaNode) -> float:
    """:return: El mayor parecido entre unos títulos y los de una obra."""
    names = [title for title in titles if title]
    return max((ProviderRegistry.title_similarity(title, other) for title in names for other in node.titles), default=0.0)


def pick_anime(found: Sequence[MediaNode], titles: Sequence[str], year: Optional[int]) -> Optional[MediaNode]:
    """Reconoce un anime entre los resultados de una búsqueda por título.

    :param titles: Títulos que le da el sitio.
    :param year: Año de estreno, si se sabe; decide entre dos que se llaman igual.
    :return: El anime, o None si ninguno lo es: AniList siempre devuelve algo, se parezca o no.
    """
    ranked = [(round(looks_like(titles, node), 3), year is not None and node.year == year, node.popularity, -index)
              for index, node in enumerate(found)]
    best = max(ranked, default=None)
    return found[-best[3]] if best is not None and best[0] >= SAME_ANIME_THRESHOLD else None


def pick_certain_anime(found: Sequence[MediaNode], titles: Sequence[str], year: Optional[int]) -> Optional[MediaNode]:
    """Como pick_anime(), pero sin elegir por popularidad entre dos que podrían ser: si hay duda, None."""
    scored = [(round(looks_like(titles, node), 3), node) for node in found if node.format != _MUSIC]
    best = max((score for score, _ in scored), default=0.0)
    if best < SAME_ANIME_THRESHOLD:
        return None
    same = [node for score, node in scored if score == best]
    if len(same) > 1:
        same = [node for node in same if year is not None and node.year == year]
    return same[0] if len(same) == 1 else None
