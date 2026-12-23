__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "manga_texts.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Cómo se dicen los capítulos, las fechas y los géneros del manga. Sin red, sin disco y sin Tk."""

from datetime import date, datetime
from typing import Optional

from APIs.common.manga_models import MangaFormat, MangaGenre, PublicationStatus
from APIs.common.manga_rules import NO_NUMBER_KEY
from utils.utils import refactor_genre_text

FORMAT_NAMES = {MangaFormat.MANGA: "Manga", MangaFormat.MANHWA: "Manhwa", MangaFormat.MANHUA: "Manhua",
                MangaFormat.ONE_SHOT: "One-shot"}

PUBLICATION_NAMES = {PublicationStatus.ONGOING: "en curso", PublicationStatus.FINISHED: "acabado",
                     PublicationStatus.PAUSED: "en pausa", PublicationStatus.CANCELLED: "cancelado"}

_MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def plural(number: int, one: str, many: str) -> str:
    """:return: «1 manga» o «N mangas»."""
    return f"{number} {one if number == 1 else many}"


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
