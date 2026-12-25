"""
Qué géneros caracterizan a una obra, a partir de lo que dice AniList, y por cuáles empezar a buscar parecidas.

Reglas puras, sin red y sin nada del manga. Los géneros van como el valor de AnimeGenreFilter y de
MangaGenre, que es el mismo donde coinciden: cada ficha se queda con los que conoce su catálogo.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.metadata"
__module__ = "genre_rules.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from itertools import combinations
from typing import Callable, Dict, List, Optional, Sequence, Tuple, TypeVar

from APIs.common.models import MediaType
from APIs.metadata.anilist import MediaNode

_T = TypeVar("_T")

#: Etiquetas de AniList que dicen de por sí un género.
_GENRE_OF_TAG: Dict[str, str] = {
    "Shounen": "shounen", "Seinen": "seinen", "Shoujo": "shoujo", "Josei": "josei", "Kids": "infantil",
    "Super Power": "superpoderes", "Superhero": "superpoderes", "Magic": "magia", "Demons": "demonios", "Vampire": "vampiros",
    "Zombie": "zombis", "Isekai": "isekai", "Reincarnation": "reencarnacion", "Cultivation": "cultivo", "Wuxia": "cultivo",
    "School": "escolares", "School Club": "escolares", "Boarding School": "escolares", "Historical": "historico",
    "Samurai": "samurai", "Military": "militar", "Police": "policia", "Martial Arts": "artes-marciales", "Revenge": "venganza",
    "Tragedy": "tragedia", "Gore": "gore", "Survival": "supervivencia", "Death Game": "supervivencia",
    "Post-Apocalyptic": "apocaliptico", "Crime": "crimen", "Criminal Organization": "crimen", "Mafia": "crimen",
    "Yakuza": "crimen", "Medicine": "medicina", "Food": "cocina", "Parody": "parodia", "Boys' Love": "yaoi", "Yuri": "yuri",
    "Female Harem": "harem", "Male Harem": "harem", "Mixed Gender Harem": "harem", "Time Manipulation": "viajes-en-el-tiempo",
    "Time Loop": "viajes-en-el-tiempo", "Space": "espacial", "Space Opera": "espacial", "Cars": "carreras",
    "Video Games": "juegos", "E-Sports": "juegos", "Board Game": "juegos", "Card Battle": "juegos",
}

#: Géneros de AniList, que no llevan nota, con las etiquetas que dicen cuánto pesan en la obra: la suya es la mayor de ellas.
_SUPPORT_OF_GENRE: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "Action": ("accion", ("Swordplay", "Guns", "Martial Arts", "Battle Royale", "Espionage", "Assassins", "Spearplay", "Archery",
                          "Super Power")),
    "Adventure": ("aventura", ("Travel", "Dungeon", "Pirates", "Ships")),
    "Comedy": ("comedia", ("Slapstick", "Surreal Comedy", "Satire", "Parody", "Manzai")),
    "Drama": ("drama", ("Coming of Age", "Class Struggle", "Bullying", "Rehabilitation", "Tragedy", "Suicide")),
    "Ecchi": ("ecchi", ("Nudity",)),
    "Fantasy": ("fantasia", ("Magic", "Elf", "Dungeon", "Mythology", "Dragons", "Isekai", "Medieval")),
    "Horror": ("terror", ("Body Horror", "Cosmic Horror", "Gore", "Ghost")),
    "Mahou Shoujo": ("magia", ("Magic",)),
    "Mecha": ("mecha", ("Real Robot", "Super Robot", "Robots")),
    "Music": ("musica", ("Band", "Classical Music", "Rock Music", "Dancing", "Idol")),
    "Mystery": ("misterio", ("Detective", "Conspiracy", "Crime")),
    "Psychological": ("psicologico", ("Philosophy", "Dissociative Identities", "Memory Manipulation", "Suicide", "Denpa")),
    "Romance": ("romance", ("Heterosexual", "Love Triangle", "Unrequited Love", "Fake Relationship", "Cohabitation", "Marriage",
                            "Boys' Love", "Yuri", "Teens' Love")),
    "Sci-Fi": ("ciencia-ficcion", ("Cyberpunk", "Artificial Intelligence", "Aliens", "Space", "Robots", "Dystopian",
                                   "Time Manipulation")),
    "Slice of Life": ("recuentos-de-la-vida", ("Family Life", "Iyashikei", "Cute Girls Doing Cute Things",
                                               "Cute Boys Doing Cute Things", "Parenthood", "Work")),
    "Sports": ("deportes", ("Athletics", "American Football", "Badminton", "Baseball", "Basketball", "Boxing", "Cycling",
                            "Fitness", "Football", "Golf", "Handball", "Ice Sports", "Judo", "Rugby", "Swimming",
                            "Table Tennis", "Tennis", "Volleyball", "Wrestling")),
    "Supernatural": ("sobrenatural", ("Ghost", "Youkai", "Exorcism", "Curses", "Urban Fantasy", "Vampire", "Demons",
                                      "Monster Boy", "Monster Girl")),
    "Thriller": ("thriller", ("Conspiracy", "Death Game", "Espionage", "Crime", "Terrorism", "Survival")),
}

#: Un género que cada catálogo llama de una manera.
_SAME_GENRE: Dict[str, str] = {"suspenso": "thriller"}

#: Lo que solo dice el sitio de la obra: descubrirlo por otro lado sobra.
_ONLY_FROM_SITE = frozenset({"ecchi", "yaoi", "yuri"})

#: Nota de un género de AniList sin ninguna etiqueta que lo respalde.
_UNSUPPORTED_RANK = 60
#: Desde qué nota se añade un género que el sitio no le pone a la obra.
_DISCOVERY_RANK = 70
#: Lo que vale uno de esos frente a otro en el que coinciden los dos.
_DISCOVERY_FACTOR = 0.85

#: De cada 100 obras conocidas, cuántas son de cada género, en manga y en anime. Drama o Acción están en la mitad, así que
#: dicen poco de una.
_FREQUENCY: Dict[str, Tuple[int, int]] = {
    "accion": (52, 60), "apocaliptico": (9, 9), "artes-marciales": (12, 8), "aventura": (29, 35),
    "ciencia-ficcion": (11, 16), "cocina": (5, 5), "comedia": (34, 43), "crimen": (16, 15), "cultivo": (7, 7),
    "demonios": (17, 20), "deportes": (5, 3), "drama": (52, 57), "ecchi": (8, 9), "escolares": (33, 37), "espacial": (3, 2),
    "fantasia": (32, 37), "gore": (28, 31), "harem": (9, 16), "historico": (10, 8), "isekai": (6, 12), "juegos": (4, 5),
    "magia": (22, 26), "mecha": (1, 4), "militar": (7, 12), "misterio": (15, 17), "parodia": (5, 10), "policia": (5, 4),
    "psicologico": (24, 20), "recuentos-de-la-vida": (23, 22), "reencarnacion": (11, 8), "romance": (30, 28),
    "seinen": (30, 13), "shoujo": (5, 4), "shounen": (37, 42), "sobrenatural": (25, 34), "superpoderes": (24, 37),
    "supervivencia": (15, 19), "terror": (10, 7), "thriller": (6, 10), "tragedia": (51, 55), "vampiros": (5, 5),
    "venganza": (23, 23), "viajes-en-el-tiempo": (13, 11), "yaoi": (3, 2), "yuri": (3, 3),
}
_MIN_FREQUENCY = 2
#: Cuánto pesa la rareza: con esto, uno que tiene el 4 % de las obras vale vez y media lo que otro que tiene la mitad.
_RARITY_EXPONENT = -0.15


def rank_genres(work: MediaNode, site_genres: Sequence[str]) -> Optional[List[str]]:
    """Ordena los géneros de una obra por cuánto la caracterizan.

    Una etiqueta que destripa la obra solo cuenta si el sitio ya enseña ese género: nunca lo descubre.

    :param work: La obra en AniList.
    :param site_genres: Los géneros que le pone su sitio, en su orden.
    :return: Primero los que tienen nota y después el resto de los del sitio, como los da; None si AniList no
        cuenta nada de ella.
    """
    if not work.tags and not work.genres:
        return None
    of_site = {_SAME_GENRE.get(genre, genre): genre for genre in site_genres}
    ranks: Dict[str, int] = {}

    def _note(genre: str, rank: int) -> None:
        ranks[genre] = max(rank, ranks.get(genre, 0))

    visible: Dict[str, int] = {tag.name: tag.rank for tag in work.tags or () if not tag.is_spoiler}
    for tag in work.tags or ():
        genre = _GENRE_OF_TAG.get(tag.name)
        if genre is not None and (genre in of_site or (tag.rank >= _DISCOVERY_RANK and not tag.is_spoiler)):
            _note(genre, tag.rank)
    for name in work.genres or ():
        if name in _SUPPORT_OF_GENRE:
            genre, support = _SUPPORT_OF_GENRE[name]
            _note(genre, max((visible[tag] for tag in support if tag in visible), default=_UNSUPPORTED_RANK))

    def _weight(genre: str) -> float:
        in_manga, in_anime = _FREQUENCY.get(genre, (0, 0))
        rarity = max(in_anime if work.media is MediaType.ANIME else in_manga, _MIN_FREQUENCY) ** _RARITY_EXPONENT
        return ranks[genre] * rarity * (1 if genre in of_site else _DISCOVERY_FACTOR)

    known = sorted((genre for genre in ranks if genre in of_site or genre not in _ONLY_FROM_SITE), key=lambda genre: (-_weight(genre), genre))
    return [of_site.get(genre, genre) for genre in known] + [name for genre, name in of_site.items() if genre not in ranks]


def same_in_catalogue(genre: str, catalogue: Sequence[str]) -> Optional[str]:
    """:return: El género con el nombre que le da un catálogo, o None si no lo tiene."""
    names = [genre, *(other for other, common in _SAME_GENRE.items() if common == genre)]
    return next((name for name in names if name in catalogue), None)


def starting_points(genres: Sequence[_T], can_combine: Callable[[List[_T]], bool], limit: int) -> List[List[_T]]:
    """Por qué géneros empezar a buscar: parejas que el sitio sepa cruzar o, si no cruza ninguna, de uno en uno.

    :param genres: Los de la obra, los que más la caracterizan delante.
    :param can_combine: Si el sitio busca obras que cumplan todos esos a la vez.
    :param limit: Cuántas propuestas, como mucho.
    :return: La mejor delante; las demás, por si con esa sale muy poco.
    """
    able = [genre for genre in genres if can_combine([genre])]
    pairs = [(first + second, first, [able[first], able[second]]) for first, second in combinations(range(len(able)), 2)
             if can_combine([able[first], able[second]])]
    return [pair for _, _, pair in sorted(pairs, key=lambda one: one[:2])[:limit]] or [[genre] for genre in able[:limit]]
