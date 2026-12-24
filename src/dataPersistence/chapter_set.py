"""
Un conjunto de capítulos y las cuentas que se hacen con él: cuántos has leído,
cuántos hay nuevos y por cuál seguir.

Sin red ni disco. Se usa para los capítulos que existen y para los leídos, y no
recorre claves de texto salvo las pocas que no son un número entero: así una vista
entera se calcula en milisegundos aunque haya obras de mil capítulos.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "DataPersistence"
__module__ = "chapter_set.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from math import ceil
from typing import Any, Dict, Iterable, Iterator, List, Optional, Set, Tuple

from APIs.common.manga_rules import chapter_order, counted_numbers


class ChapterSet:
    """Claves de capítulo, con los números enteros aparte para guardarlos en rangos.

    numbers son los capítulos enteros y extras, las claves de todo lo demás:
    partes ("10.5"), temporadas ("t2:1") y lo que no lleva número ("x:…").
    """

    __slots__ = ("numbers", "extras")

    def __init__(self, keys: Iterable[str] = ()):
        self.numbers: Set[int] = set()
        self.extras: Set[str] = set()
        self.add(keys)

    # ------------------------------------------------------------------
    # Como conjunto
    # ------------------------------------------------------------------
    @staticmethod
    def __whole(key: str) -> Optional[int]:
        """:return: El número de una clave entera, o None si es de otro tipo."""
        return int(key) if key.isascii() and key.isdigit() and (key == "0" or key[0] != "0") else None

    def add(self, keys: Iterable[str]) -> None:
        for key in keys:
            number = self.__whole(key)
            if number is None:
                self.extras.add(key)
            else:
                self.numbers.add(number)

    def discard(self, keys: Iterable[str]) -> None:
        for key in keys:
            number = self.__whole(key)
            if number is None:
                self.extras.discard(key)
            else:
                self.numbers.discard(number)

    def __contains__(self, key: str) -> bool:
        number = self.__whole(key)
        return key in self.extras if number is None else number in self.numbers

    def __iter__(self) -> Iterator[str]:
        """Recorre las claves del primer capítulo al último."""
        return iter(sorted([*map(str, self.numbers), *self.extras], key=chapter_order))

    def __len__(self) -> int:
        return len(self.numbers) + len(self.extras)

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, ChapterSet) and (self.numbers, self.extras) == (other.numbers, other.extras)

    def __repr__(self) -> str:
        return f"ChapterSet({self.to_json_value()})"

    # ------------------------------------------------------------------
    # Hacia la BD y desde ella
    # ------------------------------------------------------------------
    def to_json_value(self) -> Dict[str, list]:
        """:return: {"n": [[1, 85]], "x": ["139.2"]}: los enteros en rangos y las demás claves, en orden."""
        ranges: List[List[int]] = []
        for number in sorted(self.numbers):
            if ranges and number == ranges[-1][1] + 1:
                ranges[-1][1] = number
            else:
                ranges.append([number, number])
        return {"n": ranges, "x": sorted(self.extras, key=chapter_order)}

    @classmethod
    def from_json_value(cls, value: Any) -> "ChapterSet":
        """Lee lo que escribió to_json_value(). Lo que no tenga esa forma, lo ignora."""
        chapters = cls()
        if isinstance(value, dict):
            try:
                for first, last in value.get("n") or []:
                    chapters.numbers.update(range(first, last + 1))
                chapters.extras.update(value.get("x") or [])
            except (TypeError, ValueError):
                print(f"Conjunto de capítulos ilegible: {str(value)[:60]}")
        return chapters

    # ------------------------------------------------------------------
    # Cuentas. Un capítulo que solo existe en partes cuenta por su número
    # ------------------------------------------------------------------
    def __parts(self) -> Dict[Tuple[str, int], List[str]]:
        """:return: Las claves de extras que llevan número, agrupadas por temporada y número; el 0 incluido."""
        groups: Dict[Tuple[str, int], List[str]] = {}
        for key in self.extras:
            if not key.startswith("x:"):
                season, _, number = key.rpartition(":")
                groups.setdefault((season, int(number.split(".")[0])), []).append(key)
        return groups

    def __only_in_parts(self) -> Dict[Tuple[str, int], List[str]]:
        """:return: Los grupos de __parts() cuyo capítulo entero no está; en una temporada, el entero solo es su clave."""
        groups: Dict[Tuple[str, int], List[str]] = {}
        for (season, number), keys in self.__parts().items():
            whole = f"{season}:{number}"
            if season and whole in keys:
                groups[season, number] = [whole]
            elif season or number not in self.numbers:
                groups[season, number] = keys
        return groups

    def count(self) -> int:
        """:return: Cuántos capítulos cuentan para el progreso: los números desde el 1, sin sus partes."""
        return len(self.numbers - {0}) + sum(1 for _, number in self.__only_in_parts() if number >= 1)

    def count_read(self, read: "ChapterSet") -> int:
        """:return: Cuántos de los que cuentan están en read. De uno que solo existe en partes hacen falta todas."""
        return (len((self.numbers & read.numbers) - {0})
                + sum(1 for (season, number), keys in self.__only_in_parts().items()
                      if number >= 1 and self.__is_read(season, number, keys, read)))

    @staticmethod
    def __is_read(season: str, number: int, keys: List[str], read: "ChapterSet") -> bool:
        """:return: True si está leído el capítulo entero o todas sus partes."""
        return (f"{season}:{number}" if season else str(number)) in read or all(key in read for key in keys)

    def count_new(self, seen_until: Optional[str], read: "ChapterSet") -> int:
        """Cuántos números hay por encima del último que se había visto, sin contar los ya leídos.

        Una parte nueva o un hueco que se rellena no son novedades.

        :param seen_until: Clave del último capítulo que había; None si nunca se ha mirado.
        """
        if seen_until is None or seen_until.startswith("x:"):
            return 0
        season_seen, seen = chapter_order(seen_until)[0], int(chapter_order(seen_until)[1])
        new = sum(1 for number in self.numbers if not season_seen and number > seen and number not in read.numbers)
        return new + sum(1 for (season, number), keys in self.__only_in_parts().items()
                         if number >= 1 and (int(season[1:]) if season else 0, number) > (season_seen, seen)
                         and not self.__is_read(season, number, keys, read))

    def last_number(self) -> Optional[int]:
        """:return: El número más alto de los que cuentan, el mismo que usa publication_verdict()."""
        return max([*(self.numbers - {0}), *(number for _, number in counted_numbers(self.extras))], default=None)

    def last_key(self) -> Optional[str]:
        """:return: La clave del último capítulo con número, o la última que haya si ninguno lo lleva."""
        numbered = [key for key in self.extras if not key.startswith("x:")]
        if self.numbers:
            numbered.append(str(max(self.numbers)))
        return max(numbered or self.extras, key=chapter_order, default=None)

    def next_unread(self, read: "ChapterSet", since: Optional[str]) -> Optional[str]:
        """El primer capítulo sin leer desde uno dado, incluido él.

        Va de número en número y se salta las partes de un capítulo que existe
        entero. Lo anterior al 1 sí va entero: hay obras que empiezan en el 0.01.

        :param since: Clave desde la que se busca; None para el principio de la obra.
        :return: Clave, o None si no queda nada por delante.
        """
        steps: List[str] = []
        parts = self.__parts()
        for (season, number), keys in parts.items():
            whole = f"{season}:{number}" if season else str(number)
            if number == 0 or whole not in self:
                steps += [] if whole in read and number else keys
            elif season:
                steps.append(whole)
        if not self.numbers and not parts:
            steps = list(self.extras)
        start = chapter_order(since) if since is not None else (0, 0, "")
        pending = [key for key in steps if key not in read and chapter_order(key) >= start]
        # Los enteros se comparan como números: por su clave costaría cien veces más.
        if start[0] == 0:
            lowest = ceil(start[1])
            first = min((number for number in self.numbers - read.numbers if number >= lowest), default=None)
            pending += [] if first is None else [str(first)]
        return min(pending, key=chapter_order, default=None)
