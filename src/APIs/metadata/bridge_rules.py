"""
Qué manga es el de un anime y qué anime el de un manga, a partir de lo que dice AniList.

Son reglas puras, sin red. Se decide por las relaciones entre obras y su formato, nunca por
el parecido entre un anime y un manga: las temporadas de un anime llevan números que su
manga no tiene. Los títulos solo sirven para reconocer una obra dentro de su propio medio y
para elegir entre varias que ya se sabe que están relacionadas.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.metadata"
__module__ = "bridge_rules.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re

from dataclasses import dataclass
from typing import Collection, List, Optional, Sequence, Tuple

from APIs.common.manga_models import ExternalIds, MangaInfo
from APIs.common.manga_rules import Match, SAME_WORK_THRESHOLD, same_work
from APIs.common.models import MediaType
from APIs.common.provider_base import ProviderRegistry
from APIs.metadata.anilist import MediaNode
from APIs.metadata.identity_rules import looks_like

#: Relaciones que llevan de un anime a su manga, de la más clara a la menos. Un derivado no es su manga.
_TO_MANGA = ("SOURCE", "ALTERNATIVE", "ADAPTATION")
#: Y las que llevan de un manga a sus animes: AniList usa una u otra según cuál salió antes.
_TO_ANIME = ("ADAPTATION", "ALTERNATIVE", "SOURCE")
#: De qué anime sale otro: una temporada puede no enlazar el manga, y la primera sí.
_EARLIER = ("PREQUEL", "PARENT")

_NOVEL = "NOVEL"
_MUSIC = "MUSIC"
#: Formatos de anime, en el orden en que se prefieren para empezar a ver algo.
_ANIME_FORMATS = ("TV", "ONA", "TV_SHORT", "OVA", "MOVIE", "SPECIAL")

#: Cuánto más público que la primera tiene que tener otra serie para no ser una continuación suya. A una segunda
#: temporada siempre la sigue menos gente que a la primera; a una versión nueva puede seguirla mucha más.
_REMAKE_FACTOR = 1.5

_SEASON_SUFFIX = re.compile(r"(?i)[\s:,-]*\b(?:\d+(?:st|nd|rd|th) (?:season|cour)|season \d+|part \d+|cour \d+|ii+|iv|vi{0,3}|(?:the )?final season)\b.*$")


@dataclass(frozen=True)
class Choice:
    """Lo que hay en el otro medio.

    :ivar primary: La que se abre sin preguntar, o None si no la hay o hay que elegir.
    :ivar others: Las demás que también lo son. Sin primary y con varias, elige el usuario.
    """
    primary: Optional[MediaNode] = None
    others: Tuple[MediaNode, ...] = ()

    @property
    def nodes(self) -> Tuple[MediaNode, ...]:
        """:return: Todas, la elegida delante."""
        return ((self.primary,) if self.primary is not None else ()) + self.others


def _related(work: MediaNode, media: MediaType, relations: Sequence[str]) -> List[Tuple[str, MediaNode]]:
    return [(relation, node) for relation, node in work.relations or () if node.media is media and relation in relations]


def to_manga_info(node: MediaNode) -> MangaInfo:
    """:return: La obra como la daría un sitio, para compararla o buscarla en los demás."""
    title = node.search_title
    return MangaInfo(id=str(node.id), title=title, web_url=f"https://anilist.co/manga/{node.id}", cover_url=node.cover_url,
                     alt_titles=[other for other in node.titles if other != title], authors=list(node.authors) or None,
                     artists=list(node.artists) or None, year=node.year,
                     external_ids=ExternalIds(anilist=node.id, mal=node.mal_id))


# ------------------------------------------------------------------
# Del anime al manga
# ------------------------------------------------------------------
def choose_manga(titles: Sequence[str], anime: MediaNode) -> Choice:
    """Elige el manga de un anime entre los que cuelgan de él.

    Las novelas y los derivados no cuentan. Si hay varios manda el que se llama como el
    anime sin su temporada; si no hay uno solo, se ofrecen todos.

    :param titles: Títulos con los que el sitio llama al anime.
    :param anime: El anime en AniList, con sus relaciones.
    """
    found = [(relation, node) for relation, node in _related(anime, MediaType.MANGA, _TO_MANGA) if node.format != _NOVEL]
    if not found:
        return Choice()
    best = min((relation for relation, _ in found), key=_TO_MANGA.index)
    mangas = [node for relation, node in found if relation == best]
    if len(mangas) == 1:
        return Choice(mangas[0])
    base = [_SEASON_SUFFIX.sub("", title).strip() for title in (*titles, *anime.titles)]
    # Solo el título principal y el inglés: los demás los comparten a veces los derivados.
    same = [manga for manga in mangas
            if any(ProviderRegistry.title_similarity(title, other) >= SAME_WORK_THRESHOLD for title in base if title
                   for other in manga.titles[:2])]
    if len(same) != 1:
        return Choice(None, tuple(mangas))
    return Choice(same[0], tuple(manga for manga in mangas if manga is not same[0]))


def earlier_anime(anime: MediaNode, seen: Collection[int]) -> Optional[MediaNode]:
    """:param seen: Ids de los que ya se han mirado, para no dar vueltas.
    :return: La temporada anterior, o la serie de la que sale, donde seguir buscando el manga.
    """
    return next((node for _, node in _related(anime, MediaType.ANIME, _EARLIER) if node.id not in seen), None)


# ------------------------------------------------------------------
# Del manga al anime
# ------------------------------------------------------------------
def choose_anime(manga: MediaNode, today: str) -> Choice:
    """Elige por qué anime empezar entre los que cuelgan de un manga.

    La primera temporada: la serie de televisión más antigua que se llame como él. Lo que
    aún no se ha estrenado solo se elige si no hay otra cosa. Si otra serie tiene mucho más
    público que la primera, no es una continuación sino otra versión, y elige el usuario.

    :param manga: El manga en AniList, con sus relaciones.
    :param today: Hoy, en AAAA-MM-DD.
    """
    animes = [node for _, node in _related(manga, MediaType.ANIME, _TO_ANIME) if node.format != _MUSIC]
    if not animes:
        return Choice()
    ordered = sorted(animes, key=lambda node: node.starts_at or "")
    released = [node for node in ordered if node.is_released(today)] or ordered
    preferred = next(kind for kind in (*_ANIME_FORMATS, None) if kind is None or any(node.format == kind for node in released))
    candidates = [node for node in released if preferred is None or node.format == preferred]
    first = next((node for node in candidates if looks_like(manga.titles, node) >= SAME_WORK_THRESHOLD), candidates[0])
    remake = next((node for node in candidates if node is not first and node.popularity > first.popularity * _REMAKE_FACTOR), None)
    if remake is not None:
        rest = [node for node in ordered if node is not first and node is not remake]
        return Choice(None, (first, remake, *rest))
    return Choice(first, tuple(node for node in ordered if node is not first))


def pick_manga(found: Sequence[MediaNode], info: MangaInfo) -> Optional[MediaNode]:
    """Reconoce una obra de los sitios entre los resultados de una búsqueda por título.

    Prefiere no saberlo a equivocarse: lo dudoso no vale.

    :param info: La obra, con todos los títulos que le dan sus sitios: hay quien solo tiene el suyo en español.
    :return: La obra en AniList, o None si no aparece o duda entre dos.
    """
    same = [node for node in found if node.format != _NOVEL and same_work(to_manga_info(node), info)[0] is Match.SAME]
    if len(same) > 1:
        title = ProviderRegistry.normalize_title(info.title)
        same = [node for node in same if ProviderRegistry.normalize_title(node.title) == title]
    return same[0] if len(same) == 1 else None
