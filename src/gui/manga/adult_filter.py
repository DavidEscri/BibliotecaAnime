__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "adult_filter.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Dice qué obras no se enseñan: las que son para adultos, si están ocultas, y las que no se enseñan nunca.

Servicio sin interfaz. Unas las marca su sitio. Otras solo las insinúa: da las sospechosas y
AniList dice cuáles lo son. Son muchas, así que se pregunta en segundo plano, primero por las
que se tienen delante, y lo averiguado se guarda para seguir otro día. Mientras no se sepa, una obra se enseña.

Mira lo que ya se tiene, sin pedir nada: por eso ocultarlas otra vez es inmediato. De la
biblioteca solo se ocultan las que se guardaron estando a la vista; de eso se encarga MangaHub.
"""

import threading
import time

from datetime import date, timedelta
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from APIs.common.manga_models import MangaInfo, MangaProviderId, RelatedManga, Suspect
from APIs.common.manga_provider_mgr import MangaProviderManager, Outcome
from APIs.common.manga_rules import Match, same_work
from APIs.common.provider_base import ProviderRegistry
from APIs.metadata.adult_rules import AdultVerdict, judge, titles_to_ask
from APIs.metadata.anilist import AniListClient
from gui.manga.manga_catalog import FoundWork, MangaCatalog
from utils.site_client import SiteError
from utils.threads import start_thread

#: Una obra en un sitio.
_Key = Tuple[MangaProviderId, str]


class AdultFilter:
    """Sabe qué obras no hay que enseñar, y lo va averiguando. Preguntarle no sale a la red."""

    #: Respuestas que se juntan antes de guardar: el estado se escribe entero cada vez.
    SAVE_EVERY: int = 10
    #: Lo que se tarda en volver a preguntar por una que AniList no tenía, y solo si se tiene delante.
    UNKNOWN_FRESH = timedelta(days=30)
    #: Fallos seguidos con los que se deja de preguntar, y durante cuánto.
    FAILURES_LIMIT: int = 3
    RETRY_AFTER_S: float = 10 * 60
    #: Espera entre dos miradas a si AniList tiene sitio.
    ROOM_POLL_S: float = 0.5
    #: Obras que se recuerdan de las últimas pantallas, para preguntar antes por ellas.
    ON_SCREEN_LIMIT: int = 400

    def __init__(self, post: Callable[..., None], provider_mgr: MangaProviderManager, catalog: MangaCatalog, anilist: AniListClient):
        """
        :param post: Ejecuta una función en el hilo de Tk, desde cualquier hilo.
        """
        self.__post = post
        self.__provider_mgr = provider_mgr
        self.__catalog = catalog
        self.__anilist = anilist
        #: Reconoce una obra de la biblioteca que está oculta. Lo pone MangaHub.
        self.is_hidden_work: Callable[[MangaInfo], bool] = lambda _info: False
        self.__listeners: List[Callable[[], None]] = []
        self.__lock = threading.Lock()
        self.__on_screen: Dict[Tuple[Optional[MangaProviderId], str], MangaInfo] = {}
        self.__suspects: Dict[_Key, Suspect] = {}
        #: Las sospechosas por su título, para reconocerlas en los demás sitios.
        self.__by_title: Dict[str, List[_Key]] = {}
        #: Las que han fallado en esta sesión: no se insiste.
        self.__skipped: Set[_Key] = set()
        self.__unsaved: int = 0
        self.__failures: int = 0
        self.__stopped_until: float = float("-inf")
        #: Hasta cuándo no se vuelven a pedir las listas de sospechosas, si han fallado.
        self.__lists_stopped_until: float = float("-inf")
        self.__is_running = False
        self.__has_news_to_check = False
        self.__is_closed = False
        self.__read_suspects()

    # ------------------------------------------------------------------
    # Qué se enseña
    # ------------------------------------------------------------------
    def hides(self, infos: Sequence[MangaInfo], by_name: bool = True) -> bool:
        """Decide si una obra se puede enseñar ahora. No sale a la red.

        :param infos: La obra, dada en uno o varios sitios. Basta que lo diga uno.
        :param by_name: Si se ha buscado por su nombre: hay obras que solo se enseñan así.
        :return: True si no hay que enseñarla.
        """
        if any(self.__provider_mgr.get(provider_id).never_shows(manga_id) for provider_id, manga_id in self.__sites_of(infos)):
            return True
        if self.__provider_mgr.includes_adults:
            return False
        if any(not self.__provider_mgr.get(provider_id).is_ready() for provider_id, _ in self.__sites_of(infos)):
            # Se ha ocultado antes de que ese sitio supiera cuáles son.
            return True
        return (self.is_adult(infos) or (not by_name and any(info.by_name_only for info in infos))
                or any(map(self.is_hidden_work, infos)))

    def is_adult(self, infos: Sequence[MangaInfo]) -> bool:
        """:return: True si se sabe que una obra es para adultos: la marca un sitio o lo ha confirmado AniList."""
        suspects = self.__suspects
        return any(info.is_adult for info in infos) or any(
            suspects[key].is_adult if key in suspects else self.__provider_mgr.get(key[0]).is_known_adult(key[1])
            for key in self.__sites_of(infos))

    def __sites_of(self, infos: Sequence[MangaInfo]) -> List[_Key]:
        """:return: Dónde está una obra: los sitios que se dan y, si alguna sospechosa es ella, también esa."""
        suspects = self.__suspects
        sites = [(info.provider_id, info.id) for info in infos if info.provider_id is not None]
        return [*sites, *(key for info in infos for key in self.__keys_of(info, suspects) if key not in sites)]

    def shown(self, infos: Iterable[MangaInfo]) -> List[MangaInfo]:
        """:return: Las obras de un listado que se pueden enseñar."""
        return [info for info in infos if not self.hides([info], by_name=False)]

    def shown_works(self, works: Iterable[FoundWork], by_name: bool = True) -> List[FoundWork]:
        """Quita de una búsqueda lo que no hay que enseñar.

        :param by_name: Si se han buscado por su nombre, y no por género.
        :return: Los resultados de una búsqueda que se pueden enseñar.
        """
        return [work for work in works if not self.hides(work.infos, by_name)]

    def shown_related(self, provider_id: MangaProviderId, related: Iterable[RelatedManga]) -> List[RelatedManga]:
        """:return: Las relacionadas de una ficha que se pueden enseñar."""
        return [one for one in related
                if not self.hides([MangaInfo(one.id, one.title, "", provider_id=provider_id, is_adult=one.is_adult)])]

    def changed(self) -> None:
        """Avisa de que ha cambiado qué se enseña. Desde el hilo de Tk."""
        self.__notify()

    def subscribe(self, listener: Callable[[], None]) -> None:
        """Registra a quien hay que avisar, en el hilo de Tk, cuando hay que quitar algo que se tiene delante."""
        self.__listeners.append(listener)

    def __keys_of(self, info: MangaInfo, suspects: Dict[_Key, Suspect]) -> List[_Key]:
        """Las sospechosas que son esa obra: ella misma o, si es de otro sitio, la que se llama igual y es la misma.

        :param suspects: Las conocidas al empezar a mirar: otro hilo puede cambiarlas entre medias.
        """
        key = info.provider_id, info.id
        if key in suspects:
            return [key]
        same_title = self.__by_title.get(ProviderRegistry.normalize_title(info.title), [])
        # Dos obras del mismo sitio no son la misma, aunque se llamen igual.
        return [other for other in same_title if other in suspects and other[0] is not info.provider_id
                and same_work(info, MangaInfo(other[1], suspects[other].title, ""))[0] is Match.SAME]

    # ------------------------------------------------------------------
    # Averiguarlo
    # ------------------------------------------------------------------
    def check(self, infos: Iterable[MangaInfo]) -> None:
        """Pregunta por las obras que se tienen delante y sigue después con las demás. Vuelve en el acto."""
        with self.__lock:
            recent = {(info.provider_id, info.id): info for info in infos}
            merged = [*recent.items(), *(item for item in self.__on_screen.items() if item[0] not in recent)]
            self.__on_screen = dict(merged[:self.ON_SCREEN_LIMIT])
            self.__has_news_to_check = True
            if self.__is_running or self.__is_closed or time.monotonic() < self.__stopped_until:
                return
            self.__is_running = True
        start_thread(self.__work)

    def close(self) -> None:
        """Deja de preguntar y guarda lo que falte. Hay que llamarlo antes de cerrar la biblioteca."""
        self.__is_closed = True
        self.__save()

    def __work(self) -> None:
        try:
            while self.__step():
                pass
        except Exception as exc:
            print(f"Fallo al apartar las obras explícitas: {type(exc).__name__}: {exc}")
            with self.__lock:
                self.__is_running = False
        self.__save()

    def __step(self) -> bool:
        """Hace lo siguiente que toque: lo que se tiene delante, las listas de sospechosas y el resto.

        :return: False si no queda nada, o si hay que dejarlo por ahora.
        """
        with self.__lock:
            self.__has_news_to_check = False
            keys = [key for info in self.__on_screen.values() for key in self.__keys_of(info, self.__suspects)]
        batch = [key for key in dict.fromkeys(keys) if self.__is_worth_asking(key, True)]
        if batch:
            found = False
            for key in batch:
                found |= self.__find_out(key)
                if self.__must_stop():
                    break
            if found:
                self.__post(self.__notify)
            return not self.__must_stop(finish=True)
        if self.__refresh_suspects():
            return True
        # Lo que falle al pedir las listas no impide preguntar por las que ya se conocen.
        pending = next((key for key in self.__suspects if self.__is_worth_asking(key, False)), None)
        if pending is not None:
            self.__find_out(pending)
            return not self.__must_stop(finish=True)
        with self.__lock:
            # Puede haber llegado otra pantalla mientras se miraba que no quedaba nada.
            self.__is_running = self.__has_news_to_check
            return self.__is_running

    def __must_stop(self, finish: bool = False) -> bool:
        """:param finish: Si hay que parar, da el trabajo por acabado hasta que alguien vuelva a pedirlo."""
        with self.__lock:
            must_stop = self.__is_closed or self.__failures >= self.FAILURES_LIMIT
            if must_stop and finish:
                self.__is_running, self.__failures = False, 0
                self.__stopped_until = time.monotonic() + self.RETRY_AFTER_S
        return must_stop

    def __is_worth_asking(self, key: _Key, on_screen: bool) -> bool:
        suspect = self.__suspects[key]
        if key in self.__skipped or suspect.is_adult is not None:
            return False
        return suspect.checked_at is None or (on_screen and suspect.checked_at < (date.today() - self.UNKNOWN_FRESH).isoformat())

    def __refresh_suspects(self) -> bool:
        """:return: True si algún sitio ha puesto al día parte de sus sospechosas. Sale a la red."""
        if time.monotonic() < self.__lists_stopped_until:
            return False
        for provider_id in self.__provider_mgr.list_providers():
            answer = self.__provider_mgr.ask(provider_id, "refresh_suspects")
            if answer.ok and answer.value:
                self.__read_suspects()
                self.__catalog.save_provider_state(provider_id)
                return True
            if not answer.ok:
                self.__lists_stopped_until = time.monotonic() + self.RETRY_AFTER_S
        return False

    def __read_suspects(self) -> None:
        """Vuelve a leer las sospechosas de todos los sitios, con lo que se sabe de cada una."""
        suspects = {(provider_id, manga_id): suspect for provider_id in self.__provider_mgr.list_providers()
                    for manga_id, suspect in self.__provider_mgr.get(provider_id).suspects().items()}
        by_title: Dict[str, List[_Key]] = {}
        for key, suspect in suspects.items():
            title = ProviderRegistry.normalize_title(suspect.title)
            if title:
                by_title.setdefault(title, []).append(key)
        self.__suspects, self.__by_title = suspects, by_title

    def __find_out(self, key: _Key) -> bool:
        """Averigua si una sospechosa es explícita y lo anota. Sale a la red.

        :return: True si lo es.
        """
        provider_id, manga_id = key
        try:
            verdict = self.__ask_about(provider_id, manga_id, self.__suspects[key].title)
        except SiteError as exc:
            if not self.__is_closed:
                print(f"No se ha podido saber si «{self.__suspects[key].title}» es para adultos: {exc}")
                self.__failures += 1
                self.__skipped.add(key)
            return False
        self.__failures = 0
        is_adult = {AdultVerdict.ADULT: True, AdultVerdict.NOT_ADULT: False}.get(verdict)
        provider = self.__provider_mgr.get(provider_id)
        provider.settle_suspect(manga_id, is_adult)
        self.__suspects[key] = Suspect(self.__suspects[key].title, is_adult, date.today().isoformat())
        self.__unsaved += 1
        if self.__unsaved >= self.SAVE_EVERY:
            self.__save()
        return is_adult is True

    def __ask_about(self, provider_id: MangaProviderId, manga_id: str, title: str) -> AdultVerdict:
        """Pregunta por el título del listado y, si así no aparece, por los demás que da su ficha."""
        verdict = judge([title], self.__ratings(title))
        if verdict is not AdultVerdict.UNKNOWN:
            return verdict
        answer = self.__provider_mgr.ask(provider_id, "get_manga_info", manga_id)
        if answer.outcome not in (Outcome.OK, Outcome.EMPTY):
            raise SiteError("network", answer.detail)
        if not answer.ok:
            return verdict
        titles = [title, answer.value.title, *(answer.value.alt_titles or [])]
        for other in titles_to_ask(title, titles):
            verdict = judge(titles, self.__ratings(other))
            if verdict is not AdultVerdict.UNKNOWN:
                break
        return verdict

    def __ratings(self, title: str):
        """Pregunta a AniList cuando no le quite el sitio a nadie."""
        while not self.__anilist.has_room():
            if self.__is_closed:
                raise SiteError("network", "se está cerrando la aplicación")
            time.sleep(self.ROOM_POLL_S)
        return self.__anilist.ratings(title)

    def __save(self) -> None:
        if self.__unsaved:
            self.__unsaved = 0
            for provider_id in {provider_id for provider_id, _ in self.__suspects}:
                self.__catalog.save_provider_state(provider_id)

    def __notify(self) -> None:
        for listener in list(self.__listeners):
            listener()
