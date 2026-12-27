__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "adult_filter.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Dice qué obras no se enseñan: las que son para adultos, si están ocultas, y las que no se enseñan nunca.

Servicio sin interfaz. Las que no se enseñan nunca las dicen dos sitios y se reconocen por su
título en todos, porque los demás no las distinguen. De las que son para adultos, unas las marca
su sitio, y vale para los demás. Otras solo las insinúa: da las sospechosas y, si no las marca
otro sitio, AniList dice cuáles lo son. Son muchas, así que se pregunta en segundo plano, primero por las
que se tienen delante, y lo averiguado se guarda para seguir otro día. Mientras no se sepa, una
sospechosa se enseña.

Mira lo que ya se tiene, sin pedir nada: por eso ocultarlas otra vez es inmediato. De la
biblioteca solo se ocultan las que se guardaron estando a la vista; de eso se encarga MangaHub.
"""

import threading
import time

from dataclasses import replace
from datetime import date, timedelta
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from APIs.common.manga_models import ExternalIds, MangaInfo, MangaProviderId, RelatedManga, Suspect
from APIs.common.manga_provider_mgr import MangaProviderManager, Outcome
from APIs.common.manga_rules import Match, same_work
from APIs.common.provider_base import ProviderRegistry
from APIs.metadata.adult_rules import AdultVerdict, is_among_adults, judge, titles_to_ask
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
    #: Palabras desde las que un título es bastante largo para reconocerlo dentro de otro.
    LONG_TITLE: int = 6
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
        #: Las que no se enseñan nunca, por cada uno de sus títulos y vengan del sitio que vengan.
        self.__barred: Dict[str, List[MangaInfo]] = {}
        #: Las que algún sitio marca como para adultos, por cada uno de sus títulos.
        self.__marked: Dict[str, List[MangaInfo]] = {}
        self.__marking_sites: Set[MangaProviderId] = set()
        #: Los títulos largos de esas, en palabras, por las LONG_TITLE primeras.
        self.__long_marked: Dict[Tuple[str, ...], List[List[str]]] = {}
        #: Los manhwa «boys' love» que otro sitio tiene clasificados, por título: los que son para adultos y los que no.
        self.__rated: Dict[bool, Dict[str, List[MangaInfo]]] = {True: {}, False: {}}
        #: De todas esas, las que pasan en un centro de estudios.
        self.__schools: Dict[str, List[MangaInfo]] = {}
        #: Las que han fallado en esta sesión: no se insiste.
        self.__skipped: Set[_Key] = set()
        self.__unsaved: int = 0
        self.__failures: int = 0
        self.__stopped_until: float = float("-inf")
        #: Hasta cuándo no se vuelve a pedir cada clase de lista, si ha fallado.
        self.__lists_stopped_until: Dict[str, float] = {}
        self.__is_running = False
        self.__has_news_to_check = False
        self.__is_closed = False
        self.__read_suspects()
        self.__read_barred()
        self.__read_marked()
        self.__read_rated()

    # ------------------------------------------------------------------
    # Qué se enseña
    # ------------------------------------------------------------------
    def hides(self, infos: Sequence[MangaInfo], by_name: bool = True) -> bool:
        """Decide si una obra se puede enseñar ahora. No sale a la red.

        :param infos: La obra, dada en uno o varios sitios. Basta que lo diga uno.
        :param by_name: Si se ha buscado por su nombre: hay obras que solo se enseñan así.
        :return: True si no hay que enseñarla.
        """
        if (any(map(self.__is_barred, infos)) or self.__is_school(infos)
                or any(self.__provider_mgr.get(provider_id).never_shows(manga_id) for provider_id, manga_id in self.__sites_of(infos))):
            return True
        if self.__provider_mgr.includes_adults:
            return False
        if any(not self.__provider_mgr.get(provider_id).is_ready() for provider_id, _ in self.__sites_of(infos)):
            # Se ha ocultado antes de que ese sitio supiera cuáles son.
            return True
        return (self.is_adult(infos) or (not by_name and any(info.by_name_only for info in infos))
                or any(map(self.is_hidden_work, infos)))

    def __is_barred(self, info: MangaInfo) -> bool:
        """:return: True si es alguna de las que no se enseñan nunca, aunque el sitio de donde viene no lo diga."""
        return self.__is_in(self.__barred, info)

    def __is_school(self, infos: Sequence[MangaInfo]) -> bool:
        """:return: True si es explícita y pasa en un centro de estudios, salvo que conste que sus personajes son adultos.
        Con menores no se enseña nunca.
        """
        suspects = self.__suspects
        known = [suspects[key] for key in self.__sites_of(infos) if key in suspects]
        if any(one.is_among_adults for one in known):
            return False
        return any(one.in_school and one.is_adult for one in known) or any(self.__is_in(self.__schools, info) for info in infos)

    @staticmethod
    def __is_in(by_title: Dict[str, List[MangaInfo]], info: MangaInfo, same_signs: bool = False) -> bool:
        """Busca una obra en un índice por título.

        :param same_signs: Exige las mismas admiraciones e interrogaciones. Para cuando el título es lo único que hay:
            muchas se llaman casi igual.
        :return: True si es alguna de las que hay.
        """
        return any(same_work(info, other, mind_signs=same_signs)[0] is Match.SAME for title in (info.title, *(info.alt_titles or []))
                   for other in by_title.get(ProviderRegistry.normalize_title(title), ()))

    @staticmethod
    def __index(works: Iterable[MangaInfo]) -> Dict[str, List[MangaInfo]]:
        """:return: Las obras por cada uno de sus títulos, para __is_in()."""
        by_title: Dict[str, List[MangaInfo]] = {}
        for work in works:
            for title in {ProviderRegistry.normalize_title(title) for title in (work.title, *(work.alt_titles or []))} - {""}:
                by_title.setdefault(title, []).append(work)
        return by_title

    def is_adult(self, infos: Sequence[MangaInfo]) -> bool:
        """:return: True si se sabe que una obra es para adultos: la marca un sitio, aunque no sea de donde viene, o lo ha confirmado AniList."""
        suspects = self.__suspects
        return any(info.is_adult for info in infos) or self.__is_marked(infos) or any(
            suspects[key].is_adult if key in suspects else self.__provider_mgr.get(key[0]).is_known_adult(key[1])
            for key in self.__sites_of(infos))

    def __is_marked(self, infos: Sequence[MangaInfo]) -> bool:
        """:return: True si la marca un sitio de los que marcan. No, si viene de uno de ellos sin marca: entonces es otra que se llama igual."""
        return (not any(info.provider_id in self.__marking_sites for info in infos)
                and any(self.__is_in(self.__marked, info, same_signs=True) or self.__extends_marked(info.title) for info in infos))

    def __extends_marked(self, title: str) -> bool:
        """:return: True si un título lleva dentro, entero, uno largo de los marcados: es la misma con un añadido, o una secuela."""
        words = ProviderRegistry.normalize_title(title).split()
        return any(words[start:start + len(marked)] == marked for start in range(len(words) - self.LONG_TITLE + 1)
                   for marked in self.__long_marked.get(tuple(words[start:start + self.LONG_TITLE]), ()))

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
        """Avisa de que ha cambiado qué se enseña o lo que saben los sitios. Desde el hilo de Tk."""
        # Un sitio puede haber traído sus listas al preparar la portada, y no porque se le hayan pedido desde aquí.
        self.__read_barred()
        self.__read_suspects()
        self.__notify()

    def subscribe(self, listener: Callable[[], None]) -> None:
        """Registra a quien hay que avisar, en el hilo de Tk, cuando hay que quitar algo que se tiene delante."""
        self.__listeners.append(listener)

    def __keys_of(self, info: MangaInfo, suspects: Dict[_Key, Suspect]) -> List[_Key]:
        """Las sospechosas que son esa obra: ella misma o la que se llama igual, del sitio que sea.

        También del mismo: LeerCapitulo repite obras con otro id, y a la copia no le pone los géneros que la harían sospechosa.

        :param suspects: Las conocidas al empezar a mirar: otro hilo puede cambiarlas entre medias.
        """
        key = info.provider_id, info.id
        if key in suspects and suspects[key].is_adult is not None:
            return [key]
        # Si de ella no se sabe aún nada, vale lo que se sepa de su copia.
        same_title = self.__by_title.get(ProviderRegistry.normalize_title(info.title), [])
        copies = [other for other in same_title if other in suspects and other != key
                  and same_work(info, MangaInfo(other[1], suspects[other].title, ""))[0] is Match.SAME]
        return [key, *copies] if key in suspects else copies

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
        """Hace lo siguiente que toque: lo que no se enseña nunca, lo que se tiene delante, las listas de sospechosas y el resto.

        :return: False si no queda nada, o si hay que dejarlo por ahora.
        """
        if self.__refresh_barred():
            self.__post(self.__notify)
            return not self.__must_stop(finish=True)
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
        # La clasificación, antes que las sospechosas: si no, se preguntaría a AniList por las que ella decide mejor.
        if self.__refresh_lists("refresh_rated", self.__read_rated) or self.__refresh_lists("refresh_suspects", self.__read_suspects):
            return True
        if self.__refresh_lists("refresh_marked", self.__read_marked):
            # Puede haber alguna a la vista que no fuera ni sospechosa.
            self.__post(self.__notify)
            return True
        if self.__settle_unknown():
            self.__post(self.__notify)
        if self.__settle_school():
            return not self.__must_stop(finish=True)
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

    def __refresh_lists(self, method: str, on_changed: Callable[[], None]) -> bool:
        """Pide a los sitios una clase de lista. Sale a la red.

        :param method: El método de MangaProvider que la pone al día.
        :param on_changed: Vuelve a leer lo que dan los sitios.
        :return: True si alguno ha cambiado algo.
        """
        if time.monotonic() < self.__lists_stopped_until.get(method, float("-inf")):
            return False
        for provider_id in self.__provider_mgr.list_providers():
            answer = self.__provider_mgr.ask(provider_id, method)
            if answer.ok and answer.value:
                on_changed()
                self.__catalog.save_provider_state(provider_id)
                return True
            if not answer.ok:
                self.__lists_stopped_until[method] = time.monotonic() + self.RETRY_AFTER_S
        return False

    def __refresh_barred(self) -> bool:
        """:return: True si ha cambiado algo de lo que no se enseña nunca. Sale a la red."""
        return self.__refresh_lists("refresh_barred", self.__read_barred) or self.__settle_barred()

    def __settle_barred(self) -> bool:
        """Pregunta por las que su sitio pone entre lo que no se enseña sin decir claramente que sean para adultos.

        :return: True si se ha sabido algo.
        """
        if time.monotonic() < self.__lists_stopped_until.get("adult_flags", float("-inf")):
            return False
        for provider_id in self.__provider_mgr.list_providers():
            provider = self.__provider_mgr.get(provider_id)
            pending = [(manga_id, one.anilist_id) for manga_id, one in provider.barred().items()
                       if one.is_adult is None and one.anilist_id is not None][:self.__anilist.IDS_PER_REQUEST]
            if not pending:
                continue
            try:
                self.__wait_for_room()
                flags = self.__anilist.adult_flags([anilist_id for _, anilist_id in pending])
            except SiteError as exc:
                if not self.__is_closed:
                    print(f"No se ha podido saber qué obras se pueden enseñar: {exc}")
                self.__lists_stopped_until["adult_flags"] = time.monotonic() + self.RETRY_AFTER_S
                return False
            for manga_id, anilist_id in pending:
                provider.settle_barred(manga_id, flags.get(anilist_id))
            self.__read_barred()
            self.__catalog.save_provider_state(provider_id)
            return True
        return False

    def __read_barred(self) -> None:
        """Vuelve a leer las que no se enseñan nunca. Mientras no se sepa que una se puede enseñar, no se enseña."""
        self.__barred = self.__index(
            MangaInfo(manga_id, one.titles[0], "", alt_titles=list(one.titles[1:]), provider_id=provider_id,
                      external_ids=ExternalIds(anilist=one.anilist_id))
            for provider_id in self.__provider_mgr.list_providers()
            for manga_id, one in self.__provider_mgr.get(provider_id).barred().items() if one.is_adult is not False)

    def __read_marked(self) -> None:
        """Vuelve a leer las que algún sitio marca como para adultos."""
        marked = [MangaInfo("", titles[0], "", alt_titles=list(titles[1:]), provider_id=provider_id)
                  for provider_id in self.__provider_mgr.list_providers()
                  for titles, _ in self.__provider_mgr.get(provider_id).marked_adults() if titles]
        long_marked: Dict[Tuple[str, ...], List[List[str]]] = {}
        for words in (title.split() for title in self.__index(marked)):
            if len(words) >= self.LONG_TITLE:
                long_marked.setdefault(tuple(words[:self.LONG_TITLE]), []).append(words)
        self.__marked, self.__marking_sites, self.__long_marked = self.__index(marked), {info.provider_id for info in marked}, long_marked
        self.__read_schools()

    def __read_schools(self) -> None:
        """Vuelve a leer cuáles de las que algún sitio da por explícitas pasan en un centro de estudios."""
        providers = [self.__provider_mgr.get(provider_id) for provider_id in self.__provider_mgr.list_providers()]
        self.__schools = self.__index(
            MangaInfo("", titles[0], "", alt_titles=list(titles[1:])) for provider in providers for titles, in_school in
            [*provider.marked_adults(), *((titles, is_adult and in_school) for titles, is_adult, in_school in provider.rated_boys_love())]
            if titles and in_school)

    def __read_rated(self) -> None:
        """Vuelve a leer los manhwa «boys' love» clasificados."""
        rated = [(MangaInfo("", titles[0], "", alt_titles=list(titles[1:]), provider_id=provider_id), is_adult)
                 for provider_id in self.__provider_mgr.list_providers()
                 for titles, is_adult, _ in self.__provider_mgr.get(provider_id).rated_boys_love() if titles]
        self.__rated = {which: self.__index(info for info, is_adult in rated if is_adult is which) for which in (True, False)}
        self.__read_schools()

    def __settle_school(self) -> bool:
        """Pregunta por el reparto de la primera explícita que pase en un centro de estudios y de la que no se sepa. Sale a la red.

        :return: True si había alguna.
        """
        key = next((key for key, one in self.__suspects.items() if one.is_adult and one.is_among_adults is None and key not in self.__skipped
                    and (one.in_school or self.__is_in(self.__schools, MangaInfo(key[1], one.title, "")))), None)
        if key is None:
            return False
        title = self.__suspects[key].title
        try:
            among_adults = is_among_adults([title], self.__ratings(title))
        except SiteError as exc:
            if not self.__is_closed:
                print(f"No se ha podido saber si los personajes de «{title}» son adultos: {exc}")
                self.__failures += 1
                self.__skipped.add(key)
            return True
        self.__failures = 0
        self.__provider_mgr.get(key[0]).settle_cast(key[1], among_adults)
        self.__suspects[key] = replace(self.__suspects[key], is_among_adults=among_adults)
        self.__unsaved += 1
        if self.__unsaved >= self.SAVE_EVERY:
            self.__save()
        if among_adults:
            self.__post(self.__notify)
        return True

    def __rating_of(self, key: _Key) -> Optional[bool]:
        """Lo que se sabe de una sospechosa por otro sitio, que manda sobre AniList.

        :return: True si alguno la marca como para adultos. De las «boys' love», además, lo que diga quien las tiene
            clasificadas. None si no se sabe, o si hay dos que se llaman así y no coinciden.
        """
        suspect = self.__suspects[key]
        info = MangaInfo(key[1], suspect.title, "")
        if self.__is_in(self.__marked, info):
            return True
        if not suspect.is_boys_love:
            return None
        is_adult, is_clean = self.__is_in(self.__rated[True], info), self.__is_in(self.__rated[False], info)
        return is_adult if is_adult is not is_clean else None

    def __settle_unknown(self) -> bool:
        """Decide sin salir a la red las sospechosas de las que ya se sabe algo por otro sitio, se haya preguntado a AniList o no.

        :return: True si ha cambiado alguna.
        """
        found: Dict[_Key, bool] = {}
        for key, suspect in self.__suspects.items():
            if suspect.is_adult:
                continue
            rating = self.__rating_of(key)
            if rating is not None and rating is not suspect.is_adult:
                found[key] = rating
        for key, is_adult in found.items():
            self.__settle(key, is_adult)
        # Pueden ser cientos: se guardan de una vez.
        self.__save()
        return bool(found)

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
        rating = self.__rating_of(key)
        if rating is not None:
            self.__settle(key, rating)
            return rating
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
        self.__settle(key, is_adult)
        if self.__unsaved >= self.SAVE_EVERY:
            self.__save()
        return is_adult is True

    def __settle(self, key: _Key, is_adult: Optional[bool]) -> None:
        """Anota lo que se ha averiguado de una sospechosa. Guardarlo es cosa de quien llama."""
        provider_id, manga_id = key
        self.__provider_mgr.get(provider_id).settle_suspect(manga_id, is_adult)
        self.__suspects[key] = replace(self.__suspects[key], is_adult=is_adult, checked_at=date.today().isoformat())
        self.__unsaved += 1

    def __ask_about(self, provider_id: MangaProviderId, manga_id: str, title: str) -> AdultVerdict:
        """Pregunta por el título del listado y, si así no aparece, por los demás que da su ficha.

        Con los títulos de la ficha delante se mira otra vez si la marca otro sitio, que manda sobre AniList.
        """
        verdict = judge([title], self.__ratings(title))
        if verdict is not AdultVerdict.UNKNOWN:
            return verdict
        answer = self.__provider_mgr.ask(provider_id, "get_manga_info", manga_id)
        if answer.outcome not in (Outcome.OK, Outcome.EMPTY):
            raise SiteError("network", answer.detail)
        if not answer.ok:
            return verdict
        titles = [title, answer.value.title, *(answer.value.alt_titles or [])]
        if self.__is_in(self.__marked, MangaInfo(manga_id, title, "", alt_titles=titles)):
            return AdultVerdict.ADULT
        for other in titles_to_ask(title, titles):
            verdict = judge(titles, self.__ratings(other))
            if verdict is not AdultVerdict.UNKNOWN:
                return verdict
        return verdict

    def __ratings(self, title: str):
        self.__wait_for_room()
        return self.__anilist.ratings(title)

    def __wait_for_room(self) -> None:
        """Espera a que preguntar a AniList no le quite el sitio a nadie. Lanza SiteError si se cierra la aplicación."""
        while not self.__anilist.has_room():
            if self.__is_closed:
                raise SiteError("network", "se está cerrando la aplicación")
            time.sleep(self.ROOM_POLL_S)

    def __save(self) -> None:
        if self.__unsaved:
            self.__unsaved = 0
            for provider_id in {provider_id for provider_id, _ in self.__suspects}:
                self.__catalog.save_provider_state(provider_id)

    def __notify(self) -> None:
        for listener in list(self.__listeners):
            listener()
