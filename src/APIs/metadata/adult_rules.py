"""
Si una obra que su sitio solo insinúa que es para adultos lo es de verdad, según AniList.

Son reglas puras, sin red. Equivocarse quitando una obra corriente es peor que dejar pasar
una explícita: ante la duda, no se afirma nada.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.metadata"
__module__ = "adult_rules.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re

from enum import Enum
from typing import Iterable, List, Sequence

from APIs.common.provider_base import has_native_letters
from APIs.metadata.anilist import MediaRating

#: En AniList la marca de adultos abarca mucho más en Japón que en Corea: allí hace falta además este género.
_EXPLICIT_GENRE = "Hentai"
_COUNTRY = "KR"
#: La novela de la que sale un manga se llama igual y puede ser mucho más explícita.
_NOVEL = "NOVEL"

#: Lo que dice que los personajes son adultos, y lo que dice que alguno no.
_ADULT_CAST = frozenset({"College", "Primarily Adult Cast"})
_YOUNG_CAST = frozenset({"School", "School Club", "Primarily Teen Cast", "Primarily Child Cast", "Loli", "Shota"})

_LATIN_WORD = re.compile(r"[A-Za-z]{3}")
#: Letras coreanas y japonesas. Los caracteres chinos solos suelen ser de una traducción.
_ORIGINAL_LETTERS = re.compile("[\uac00-\ud7a3\u3040-\u30ff]")


class AdultVerdict(Enum):
    ADULT = "adult"
    NOT_ADULT = "not-adult"
    #: AniList no la tiene con ninguno de esos títulos.
    UNKNOWN = "unknown"


def judge(titles: Iterable[str], ratings: Iterable[MediaRating]) -> AdultVerdict:
    """Decide con las obras que se llaman exactamente igual. Basta una que no sea explícita para no quitarla.

    :param titles: Los títulos que se le conocen.
    :param ratings: Lo que ha encontrado AniList, que siempre trae algo más.
    """
    wanted = {_comparable(title) for title in titles} - {""}
    same = [rating for rating in ratings if rating.format != _NOVEL and not wanted.isdisjoint(map(_comparable, rating.titles))]
    if not same:
        return AdultVerdict.UNKNOWN
    return AdultVerdict.ADULT if all(map(_is_explicit, same)) else AdultVerdict.NOT_ADULT


def is_among_adults(titles: Iterable[str], ratings: Iterable[MediaRating]) -> bool:
    """Si consta que los personajes de una obra son adultos: pasa en la universidad o su reparto lo es.

    Al revés que judge(), ante la duda es que no: decide si se enseña una explícita que pasa en un centro de estudios.

    :param titles: Los títulos que se le conocen.
    :param ratings: Lo que ha encontrado AniList. Tienen que decirlo todas las que se llaman así.
    """
    wanted = {_comparable(title) for title in titles} - {""}
    same = [set(rating.tags) for rating in ratings if rating.format != _NOVEL and not wanted.isdisjoint(map(_comparable, rating.titles))]
    return bool(same) and all(not _ADULT_CAST.isdisjoint(tags) and _YOUNG_CAST.isdisjoint(tags) for tags in same)


def titles_to_ask(asked: str, titles: Sequence[str]) -> List[str]:
    """Por qué otros títulos preguntar si con el primero no aparece: el original y uno en letras latinas.

    :param asked: El título por el que ya se ha preguntado.
    :param titles: Todos los que da la ficha.
    """
    others = sorted(set(titles) - {asked, ""}, key=lambda title: (not title.isascii(), len(title), title))
    native = [title for title in others if has_native_letters(title)]
    original = next(filter(_ORIGINAL_LETTERS.search, native), native[0] if native else None)
    latin = next((title for title in others if _LATIN_WORD.search(title)), None)
    return list(dict.fromkeys(title for title in (original, latin) if title is not None))


def _is_explicit(rating: MediaRating) -> bool:
    return rating.is_adult and (rating.country == _COUNTRY or _EXPLICIT_GENRE in rating.genres)


def _comparable(title: str) -> str:
    """:return: Solo letras y números, en cualquier alfabeto. Quitar las tildes o lo no latino juntaría obras distintas."""
    return re.sub(r"[^\w]+", "", title.lower())
