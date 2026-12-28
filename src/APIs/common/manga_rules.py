"""
Las reglas que deciden qué capítulo es cuál, qué obra es cuál y si ha acabado.

Funciones puras, sin red ni disco: el progreso del usuario y que un manga no
acabe dos veces en su biblioteca dependen de lo que contesten.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.common"
__module__ = "manga_rules.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Sequence, Set, Tuple

from APIs.common.manga_models import ChapterInfo, MangaInfo, MangaProviderId, PublicationStatus
from APIs.common.provider_base import ProviderRegistry, has_native_letters

# ------------------------------------------------------------------
# Textos
# ------------------------------------------------------------------

# Marcas de dirección, espacios de ancho cero y el relleno del hangul: no se ven y estropean comparar y ordenar.
_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\u3164\ufeff]")


def clean_text(text: Optional[str]) -> str:
    """:return: El texto en una línea, sin espacios sobrantes ni caracteres invisibles."""
    return re.sub(r"\s+", " ", _INVISIBLE.sub(" ", text or "")).strip()


# ------------------------------------------------------------------
# Qué capítulo es cuál
# ------------------------------------------------------------------

_NUMBER = re.compile(r"(?i)^\s*(?:cap(?:[íi]tulo)?s?|chapter|ch|ep)?\.?\s*0*(\d+)(?:[.,](\d+))?\s*(?:[-_ ].*)?$")
_SEASON = re.compile(r"(?i)^\s*(?:t|temp(?:orada)?|s|season)\.?\s*0*(\d+)\s*[-,:·]?\s*(?=\D)(.+)$")
_UNNUMBERED = "x:"

#: Clave de un capítulo que el sitio no numera de ninguna forma.
NO_NUMBER_KEY = "x:sin-numero"


def chapter_key(raw: Any) -> str:
    """Clave con la que se reconoce un capítulo en cualquier sitio.

    "010" da "10", "401.00" da "401", "T2 cap. 1" da "t2:1" y lo que no lleva
    número, "x:" y su texto. Los decimales se conservan enteros: "5.20" no es "5.2".

    :param raw: Número tal como lo da el sitio, en texto o como número.
    :return: Clave normalizada; nunca vacía.
    """
    text = "" if raw is None else str(raw)
    season = _SEASON.match(text)
    if season and _NUMBER.match(season[2]):
        return f"t{int(season[1])}:{chapter_key(season[2])}"
    number = _NUMBER.match(text)
    if number:
        return number[1] + (f".{number[2]}" if number[2] and int(number[2]) else "")
    slug = re.sub(r"[^a-z0-9]+", "-", ProviderRegistry.normalize_title(text)).strip("-")
    return f"{_UNNUMBERED}{slug}" if slug else NO_NUMBER_KEY


def chapter_order(key: str) -> Tuple[int, Decimal, str]:
    """:return: Clave de orden por valor (2 < 10 < 10.5 < 11): temporada, número y, al final, lo que no tiene número."""
    if key.startswith(_UNNUMBERED):
        return 10 ** 6, Decimal(0), key
    season, _, number = key.rpartition(":")
    return (int(season[1:]) if season else 0), Decimal(number), key


def counted_numbers(keys: Iterable[str]) -> Set[Tuple[str, int]]:
    """Los capítulos que cuentan para el progreso: números enteros desde el 1.

    El N cuenta aunque solo exista en partes (N.5). El 0, los 0.x y lo que no
    tiene número se pueden leer, pero no suman.

    :param keys: Claves de capítulo.
    :return: Pares (temporada, número); la temporada es "" si no la hay.
    """
    numbers: Set[Tuple[str, int]] = set()
    for key in keys:
        if key.startswith(_UNNUMBERED):
            continue
        season, _, number = key.rpartition(":")
        whole = int(number.split(".")[0])
        if whole >= 1:
            numbers.add((season, whole))
    return numbers


def number_single_chapter(chapters: List[ChapterInfo]) -> None:
    """Da la clave "1" al único capítulo de una obra si el sitio no lo numera.

    Un tomo único es «1» en unos sitios y no lleva número en otros.

    :param chapters: Lista completa de capítulos de la obra en un sitio; se modifica en el sitio.
    """
    if len(chapters) == 1 and chapters[0].key == NO_NUMBER_KEY:
        chapters[0].key = "1"


# ------------------------------------------------------------------
# Qué obra es cuál
# ------------------------------------------------------------------

class Match(Enum):
    """Si dos fichas son de la misma obra. Lo dudoso se pregunta: nunca se junta solo."""
    SAME = "same"
    DOUBTFUL = "doubtful"
    OTHER = "other"


#: Parecido mínimo entre títulos. Con 0,9 pasan parodias por el original.
SAME_WORK_THRESHOLD = 0.97

_COLOR_EDITION = re.compile(r"(?i)\b(full ?colou?r|colou?red|a color|digital colou?r\w*|colou?r edition)\b")


def title_signs(title: str) -> List[str]:
    """:return: Las admiraciones e interrogaciones de un título, que normalizarlo pierde: «100 Days!!» no es «100 DAYS»."""
    return sorted(char for char in title if char in "!?")


def same_work(a: MangaInfo, b: MangaInfo, mind_signs: bool = True) -> Tuple[Match, str]:
    """Dice si dos fichas de sitios distintos son la misma obra.

    Manda un identificador externo común; si no lo hay, el título y los
    alternativos, y luego los autores. Prefiere dudar a juntar dos obras distintas.

    :param mind_signs: Si es dudoso que lo sean cuando sus títulos solo se distinguen por las admiraciones e interrogaciones.
    :return: Veredicto y su porqué, para el registro.
    """
    ids = [(x, y) for x, y in ((a.external_ids.anilist, b.external_ids.anilist), (a.external_ids.mal, b.external_ids.mal),
                               (a.external_ids.mangaupdates, b.external_ids.mangaupdates)) if x and y]
    if ids:
        return (Match.SAME, "mismo id externo") if any(x == y for x, y in ids) else (Match.OTHER, "ids externos distintos")
    if bool(_COLOR_EDITION.search(a.title)) != bool(_COLOR_EDITION.search(b.title)):
        return Match.OTHER, "una es la edición a color"

    titles_a, titles_b = [a.title, *(a.alt_titles or [])], [b.title, *(b.alt_titles or [])]
    shared, has_same_signs = _shared_title(titles_a, titles_b)
    if shared is None:
        # Un derivado suele llevar también el título original de la obra de la que sale.
        if _native_titles(titles_a) & _native_titles(titles_b):
            return Match.DOUBTFUL, "solo coincide el título original"
        return Match.OTHER, "ningún título coincide"

    people_a, people_b = _people(a), _people(b)
    if people_a and people_b and not any(x & y for x in people_a for y in people_b):
        return Match.DOUBTFUL, f"coincide el título {shared!r}, pero no los autores"
    if mind_signs and not has_same_signs and not (people_a and people_b):
        return Match.DOUBTFUL, f"coincide el título {shared!r}, pero no sus signos"
    return Match.SAME, f"coincide el título {shared!r}"


def _shared_title(titles_a: List[str], titles_b: List[str]) -> Tuple[Optional[str], bool]:
    """Un título de `a` que casa con alguno de `b`. Mismo criterio que title_similarity() >= SAME_WORK_THRESHOLD,
    pero descartando antes por números y por longitud: cada obra trae decenas de alternativos.

    :return: El título, mejor uno con los mismos signos, y si los tiene. None si no casa ninguno.
    """
    normalize = ProviderRegistry.normalize_title
    # normalize_title() se queda solo con lo latino: «ONE PIECE学園», que es otra obra, sería «one piece».
    normalized_b: Dict[str, List[List[str]]] = {}
    for title in titles_b:
        text = "" if has_native_letters(title) else normalize(title)
        if text:
            normalized_b.setdefault(text, []).append(title_signs(title))
    pending, loose = [], None
    for title in titles_a:
        if has_native_letters(title):
            continue
        text = normalize(title)
        if text in normalized_b:
            if title_signs(title) in normalized_b[text]:
                return title, True
            loose = loose or title
        if text:
            pending.append((title, text, ProviderRegistry.title_numbers(text)))
    candidates_b = [(text, ProviderRegistry.title_numbers(text)) for text in normalized_b]
    for title, text, numbers in pending:
        for other, other_numbers in candidates_b:
            if numbers != other_numbers or 2 * min(len(text), len(other)) < SAME_WORK_THRESHOLD * (len(text) + len(other)):
                continue
            if difflib.SequenceMatcher(None, text, other).ratio() >= SAME_WORK_THRESHOLD:
                if title_signs(title) in normalized_b[other]:
                    return title, True
                loose = loose or title
    return loose, False


def _native_titles(titles: List[str]) -> Set[str]:
    """Títulos en japonés, coreano o chino, reducidos a sus letras y números: normalize_title() pierde lo que no es latino."""
    natives = ("".join(char for char in unicodedata.normalize("NFKC", title).casefold() if char.isalnum())
               for title in titles if has_native_letters(title))
    return {native for native in natives if len(native) >= 2}


def _people(info: MangaInfo) -> Set[FrozenSet[str]]:
    """Autores y dibujantes como conjuntos de palabras: cada sitio pone el apellido en un orden."""
    names = (ProviderRegistry.normalize_title(name) for name in [*(info.authors or []), *(info.artists or [])])
    return {frozenset(name.split()) for name in names if name}


# ------------------------------------------------------------------
# Una sola lista con los capítulos de todos los sitios
# ------------------------------------------------------------------

@dataclass
class ChapterEntry:
    """Un capítulo de la obra, con todas sus versiones. La primera es la que se abre;
    las demás son el respaldo si falla.
    """
    key: str
    versions: List[ChapterInfo] = field(default_factory=list)


_PREFERENCE = {provider_id: position for position, provider_id in enumerate(MangaProviderId)}


def merge_chapters(by_provider: Dict[MangaProviderId, List[ChapterInfo]], main: MangaProviderId) -> List[ChapterEntry]:
    """Junta en una fila por capítulo lo que ofrece cada sitio.

    Las versiones van así: el sitio principal, los demás por orden de preferencia,
    español de España antes que latino y la más reciente. Las que solo se leen en
    la web oficial, al final.

    :param by_provider: Capítulos de la misma obra en cada sitio.
    :param main: Sitio que sirve la ficha.
    :return: Filas ordenadas del primer capítulo al último.
    """
    entries: Dict[str, ChapterEntry] = {}
    ranked = [(chapter.external_url is not None, provider_id != main, _PREFERENCE[provider_id],
               chapter.language == "es-la", _newest_first(chapter.published_at), chapter)
              for provider_id, chapters in by_provider.items() for chapter in chapters]
    for *_, chapter in sorted(ranked, key=lambda item: item[:-1]):
        entries.setdefault(chapter.key, ChapterEntry(chapter.key)).versions.append(chapter)
    return sorted(entries.values(), key=lambda entry: chapter_order(entry.key))


def _newest_first(published_at: Optional[str]) -> int:
    """:return: Valor que ordena las fechas de la más nueva a la más vieja; sin fecha, la última."""
    return -date.fromisoformat(published_at).toordinal() if published_at else 0


# ------------------------------------------------------------------
# ¿Ha acabado la obra?
# ------------------------------------------------------------------

#: Días sin capítulos a partir de los cuales basta un solo sitio para darla por acabada.
QUIET_DAYS = 180


@dataclass
class Evidence:
    """Lo que dice una fuente de una obra.

    status, solo si lo que declara esa fuente es de fiar; last_date, solo si sus
    fechas son reales. checked_at es cuándo se miró. Fechas en AAAA-MM-DD.
    """
    source: str
    status: Optional[PublicationStatus]
    last_date: Optional[str]
    checked_at: str


@dataclass
class Verdict:
    """Estado de publicación al que se llega entre todas las fuentes.

    status vale None si no está confirmado. final_number es el último número que
    había al darla por acabada, y reopened_at, desde cuándo se sabe que siguió.
    """
    status: Optional[PublicationStatus] = None
    sources: List[str] = field(default_factory=list)
    final_number: Optional[int] = None
    reopened_at: Optional[str] = None


def publication_verdict(evidence: List[Evidence], union: Sequence[str], previous: Optional[Verdict] = None) -> Verdict:
    """Decide si una obra ha acabado, sin fiarse de un solo sitio.

    Acabada son dos votos y ninguno en contra, o uno si lleva QUIET_DAYS sin
    capítulos. Un número mayor que el final la reabre, y entonces solo valen los
    votos de «acabada» posteriores a ese día.

    :param evidence: Lo que dice cada fuente.
    :param union: Claves de todos los capítulos que existen entre todos los sitios.
    :param previous: Último veredicto, si lo había.
    :return: Veredicto nuevo.
    """
    last_number = max((number for _, number in counted_numbers(union)), default=None)
    reopened_at = previous.reopened_at if previous is not None else None
    if (previous is not None and previous.final_number is not None and last_number is not None
            and last_number > previous.final_number):
        reopened_at = max((item.checked_at for item in evidence), default=reopened_at)

    def sources_saying(status: PublicationStatus) -> List[str]:
        return [item.source for item in evidence if item.status is status]

    finished = [item.source for item in evidence if item.status is PublicationStatus.FINISHED
                and (reopened_at is None or item.checked_at > reopened_at)]
    unfinished = {status: sources_saying(status) for status in (PublicationStatus.ONGOING, PublicationStatus.PAUSED)}
    if any(unfinished.values()):
        if not finished:
            status = PublicationStatus.ONGOING if unfinished[PublicationStatus.ONGOING] else PublicationStatus.PAUSED
            return Verdict(status, unfinished[status], reopened_at=reopened_at)
    elif len(finished) >= 2 or (finished and any(map(_is_quiet, evidence))):
        return Verdict(PublicationStatus.FINISHED, finished, last_number)
    elif not finished and sources_saying(PublicationStatus.CANCELLED):
        return Verdict(PublicationStatus.CANCELLED, sources_saying(PublicationStatus.CANCELLED), reopened_at=reopened_at)
    return Verdict(reopened_at=reopened_at)


def _is_quiet(item: Evidence) -> bool:
    """:return: True si al mirar esa fuente su último capítulo tenía ya más de QUIET_DAYS."""
    return (item.last_date is not None
            and (date.fromisoformat(item.checked_at[:10]) - date.fromisoformat(item.last_date[:10])).days > QUIET_DAYS)
