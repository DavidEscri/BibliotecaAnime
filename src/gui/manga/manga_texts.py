__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_texts.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Cómo se dicen los capítulos, las fechas, los géneros y los títulos del manga. Sin red, sin disco y sin Tk."""

import re
import unicodedata

from datetime import date, datetime
from typing import Dict, Iterable, List, Optional, Sequence

from APIs.common.manga_models import MangaFormat, MangaGenre, MangaInfo, PublicationStatus
from APIs.common.manga_rules import NO_NUMBER_KEY
from APIs.common.provider_base import ProviderRegistry
from dataPersistence.manga_records import ChapterProgress
from utils.utils import refactor_genre_text

FORMAT_NAMES = {MangaFormat.MANGA: "Manga", MangaFormat.MANHWA: "Manhwa", MangaFormat.MANHUA: "Manhua",
                MangaFormat.ONE_SHOT: "One-shot"}
#: Los tipos por los que se puede elegir qué se recomienda. None son todos.
FORMAT_CHOICES = {None: "Todos", **{one: FORMAT_NAMES[one] for one in (MangaFormat.MANGA, MangaFormat.MANHWA, MangaFormat.MANHUA)}}

PUBLICATION_NAMES = {PublicationStatus.ONGOING: "en curso", PublicationStatus.FINISHED: "acabado",
                     PublicationStatus.PAUSED: "en pausa", PublicationStatus.CANCELLED: "cancelado"}

#: Con qué se escribe el título original de cada formato: kana, hangul o caracteres chinos.
_NATIVE = {MangaFormat.MANHWA: re.compile("[\uac00-\ud7af]"), MangaFormat.MANHUA: re.compile("[\u4e00-\u9fff]")}
_KANA, _KANJI = re.compile("[\u3040-\u30ff]"), re.compile("[\u4e00-\u9fff]")
#: Lo que se puede leer sin saber otro alfabeto, y palabras que delatan el idioma de un título.
_READABLE = re.compile(r"[ -~áéíóúüñÁÉÍÓÚÜÑ¿¡’…·–—]+")
_SPANISH = re.compile(r"[ñ¿¡]|^(el|la|los|las|un|una|mi)\b|\b(del|los|las|y|en|con|una)\b", re.IGNORECASE)
_NOT_SPANISH = re.compile(r"\b(the|of|and|il|di|da|do|dos|em|os|le|les|et|della|oltre|nel|ang|mga|sa|ng)\b", re.IGNORECASE)
_ENGLISH = re.compile(r"\b(the|of|and|at|with|from|to|my|in|is|i|a)\b", re.IGNORECASE)

_MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def plural(number: int, one: str, many: str) -> str:
    """:return: «1 manga» o «N mangas»."""
    return f"{number} {one if number == 1 else many}"


def join_names(names: Sequence[str]) -> str:
    """:return: «A», «A y B» o «A, B y C»."""
    return " y ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def chapters_text(number: int) -> str:
    return plural(number, "capítulo", "capítulos")


def chapter_number(key: str) -> str:
    """:return: Lo que se lee de una clave de capítulo donde no cabe más: «49», «T2 · 5» o su nombre."""
    if key == NO_NUMBER_KEY:
        return "único"
    if key.startswith("x:"):
        return key[2:].replace("-", " ").capitalize()
    season, _, number = key.rpartition(":")
    return f"{season.upper()} · {number}" if season else number


def chapter_name(key: str) -> str:
    """:return: Nombre de un capítulo a partir de su clave: «Capítulo 49». Lo que no lleva número se llama como su texto."""
    if key.startswith("x:") and key != NO_NUMBER_KEY:
        return chapter_number(key)
    return f"Capítulo {chapter_number(key)}"


def position_text(position: ChapterProgress) -> str:
    """:return: «por el 42 %» en un capítulo en tiras; en uno con páginas, «página 5 de 13»."""
    if position.strips or not position.total_pages:
        return f"por el {round(position.ratio * 100)} %"
    return f"página {min(position.page + 1, position.total_pages)} de {position.total_pages}"


def volume_of(volumes: Dict[str, List[List[int]]], key: str) -> str:
    """:param volumes: Rangos de capítulos de cada tomo: {"10": [[48, 49]]}.
    :return: El tomo de un capítulo, o vacío si no se sabe.
    """
    number = int(key) if key.isascii() and key.isdigit() else None
    return next((name for name, ranges in volumes.items() if number is not None
                 and any(first <= number <= last for first, last in ranges)), "")


def the_chapter(key: str) -> str:
    """:return: Cómo se nombra un capítulo en medio de una frase: «el capítulo 49», o «el extra» si no lleva número."""
    name = chapter_name(key)
    return f"el {name[0].lower()}{name[1:]}"


def gap_text(first: int, last: int, why: str) -> str:
    """:param why: Por qué no están: «No los tiene ningún sitio», con el verbo en plural.
    :return: «Falta el capítulo 42. …» o «Faltan 33 capítulos, del 679 al 711. …».
    """
    if first == last:
        return f"Falta el capítulo {first}. {why.replace('No los', 'No lo').replace('Los ', 'Lo ')}"
    return f"Faltan {last - first + 1} capítulos, del {first} al {last}. {why}"


def other_titles(info: MangaInfo, preferred: Iterable[str] = ()) -> str:
    """Elige, de las decenas de títulos que tiene una obra, los que le dicen algo a quien la busca.

    :param info: La obra, con sus alternativos.
    :param preferred: Títulos que le dan los demás sitios en español: van antes que los alternativos.
    :return: Uno legible y el original, «Los diarios de la boticaria · 薬屋のひとりごと»; vacío si no hay.
    """
    own = ProviderRegistry.normalize_title(info.title)
    alternatives = [title for title in info.alt_titles or [] if title]
    readable = [title for title in alternatives if _READABLE.fullmatch(title) and ProviderRegistry.normalize_title(title) != own]
    spanish = [title for title in [*preferred, *readable] if ProviderRegistry.normalize_title(title) != own
               and _SPANISH.search(title) and not _NOT_SPANISH.search(title)]
    known = (spanish or [title for title in readable if _ENGLISH.search(title)])[:1]
    if info.format in _NATIVE:
        native = [title for title in alternatives if _NATIVE[info.format].search(title)]
    else:
        # Los caracteres chinos sueltos casi siempre son de la edición china.
        native = [title for title in alternatives if _KANA.search(title)] or (
            [title for title in alternatives if _KANJI.search(title)] if info.format is None else [])
    return " · ".join([*known, *native[:1]])


def people_text(authors: Optional[Sequence[str]], artists: Optional[Sequence[str]]) -> str:
    """:return: Quién la escribe y quién la dibuja, sin repetir: «Natsu Hyuuga y Nekokurage». Vacío si no se sabe."""
    names: List[str] = []
    for group in (authors, artists):
        # Cada sitio pone el apellido donde quiere, y alguno añade el nombre original entre paréntesis.
        cleaned = [re.sub(r"\s*[(（].*?[)）]", "", name).strip() for name in group or []]
        words = [set(ProviderRegistry.normalize_title(name).split()) for name in names]
        name = next((name for name in cleaned if name), "")
        if name and set(ProviderRegistry.normalize_title(name).split()) not in words:
            names.append(" ".join(word.capitalize() if word.isupper() and len(word) > 2 else word for word in name.split()))
    return " y ".join(names)


def group_name(group: Optional[str]) -> str:
    """:return: Quién lo ha traducido, en letras que Windows sepa pintar: «𖤐 𝕯𝖆𝖗𝖐 𖤐» es «Dark». Vacío si no se sabe."""
    plain = unicodedata.normalize("NFKC", group or "")
    return " ".join("".join(char for char in plain if ord(char) < 0x10000).split())


def genre_name(value: str) -> str:
    """:return: Nombre legible, con sus tildes, de un género guardado."""
    try:
        return refactor_genre_text(MangaGenre(value).name)
    except ValueError:
        return refactor_genre_text(value)


def day_text(day: date) -> str:
    """:return: «22 dic»."""
    return f"{day.day} {_MONTHS[day.month - 1]}"


def _days_ago(days: int) -> str:
    """:return: Un número de días en la unidad mayor que le cuadre."""
    if days < 7:
        return f"hace {plural(days, 'día', 'días')}"
    if days < 30:
        return f"hace {plural(days // 7, 'semana', 'semanas')}"
    if days < 365:
        return f"hace {plural(days // 30, 'mes', 'meses')}"
    return f"hace {plural(days // 365, 'año', 'años')}"


def ago_text(published_at: Optional[str], released_at: Optional[str], now: datetime) -> str:
    """Hace cuánto salió un capítulo.

    :param published_at: Día, en AAAA-MM-DD.
    :param released_at: Momento exacto en ISO-8601, si se sabe: con él, lo de hoy se dice en horas.
    :return: «hace 2 h», «ayer», «hace 3 semanas»…, o vacío si no hay fecha.
    """
    if released_at is not None and released_at[:10] == now.date().isoformat():
        minutes = max(0, int((now - datetime.fromisoformat(released_at)).total_seconds() // 60))
        if minutes < 1:
            return "ahora mismo"
        return f"hace {minutes} min" if minutes < 60 else f"hace {minutes // 60} h"
    if not published_at:
        return ""
    days = (now.date() - date.fromisoformat(published_at)).days
    return "hoy" if days <= 0 else "ayer" if days == 1 else _days_ago(days)


def left_text(last_read_at: Optional[str], now: datetime) -> str:
    """Cuándo se dejó una obra, a grandes rasgos: no cambia de un minuto a otro.

    :param last_read_at: Momento en ISO-8601.
    :return: «Lo dejaste anoche», «Lo dejaste hace 3 días»…
    """
    if not last_read_at:
        return "Lo último que leías"
    moment = datetime.fromisoformat(last_read_at)
    days = (now.date() - moment.date()).days
    if (days == 1 and moment.hour >= 20) or (days == 0 and moment.hour < 5 and now.hour >= 6):
        return "Lo dejaste anoche"
    if days <= 0:
        return "Lo dejaste hoy"
    return "Lo dejaste ayer" if days == 1 else f"Lo dejaste {_days_ago(days)}"
