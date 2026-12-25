__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.common"
__module__ = "animeProviderMgr.py"
__version__ = "0.9"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from abc import ABC, abstractmethod
from typing import Any, List, Optional, Tuple, Union

from APIs.common.models import AnimeGenreFilter, AnimeInfo, AnimeProviderId, ServerInfo
from APIs.common.provider_base import ProviderBase, ProviderRegistry, UnknownProviderError

AnimeSearchResult = Tuple[List[AnimeInfo], int]

#: Géneros sin equivalente común ya avisados, por proveedor: el aviso sale una vez por sesión.
_WARNED_GENRES = set()


class AnimeProvider(ProviderBase, ABC):
    """Contrato que debe cumplir cualquier proveedor de anime.

    Cada proveedor concreto define PROVIDER_ID, PROVIDER_NAME, PROVIDER_SHORT_NAME
    y BASE_URL como atributos de clase, implementa los métodos abstractos
    devolviendo siempre las estructuras comunes de APIs.common.models, y traduce
    internamente cualquier slug de género o tipo de relación propio de su sitio.
    """

    ID_ENUM = AnimeProviderId

    #: True si los relacionados de su ficha traen su propio formato. Opcional.
    RELATIONS_CARRY_FORMAT: bool = False

    @abstractmethod
    def search_animes_by_genres_and_order(self, genres: List[AnimeGenreFilter], order: str = None,
                                          page: int = None) -> AnimeSearchResult:
        """Busca animes filtrando por uno o varios géneros, con orden y página opcionales.

        :param genres: Géneros por los que filtrar.
        :param order: Criterio de orden a aplicar, si el proveedor lo soporta.
        :param page: Página de resultados a obtener.
        :return: Tupla (lista de animes, última página disponible).
        """
        raise NotImplementedError

    @abstractmethod
    def search_animes_by_query(self, query: str = None, page: int = None) -> AnimeSearchResult:
        """Busca animes por texto libre.

        :param query: Texto de búsqueda.
        :param page: Página de resultados a obtener.
        :return: Tupla (lista de animes, última página disponible).
        """
        raise NotImplementedError

    @abstractmethod
    def get_anime_episode_servers(self, anime_id: Union[str, int], episode_id: int) -> List[ServerInfo]:
        """Obtiene los servidores de vídeo disponibles para un episodio.

        :param anime_id: Identificador del anime en el proveedor.
        :param episode_id: Número del episodio.
        :return: Lista de servidores disponibles.
        """
        raise NotImplementedError

    @abstractmethod
    def get_recent_animes(self) -> List[AnimeInfo]:
        """Obtiene los animes recientemente añadidos o actualizados en el sitio.

        :return: Lista de animes recientes.
        """
        raise NotImplementedError

    @abstractmethod
    def get_anime_info(self, anime_id: Union[str, int]) -> AnimeInfo:
        """Obtiene la ficha completa de un anime.

        :param anime_id: Identificador del anime en el proveedor.
        :return: Ficha completa (sinopsis, géneros, episodios...).
        """
        raise NotImplementedError

    def get_anime_relations(self, anime_id: Union[str, int]) -> Optional[AnimeInfo]:
        """Obtiene la ficha de un anime sin garantizar sus episodios.

        Basta para leer título, formato, póster y relacionados. Por defecto es
        get_anime_info; un proveedor que pague una petición aparte por los
        episodios la sobrescribe para ahorrársela.

        :param anime_id: Identificador del anime en el proveedor.
        :return: Ficha del anime, con episodes posiblemente a None; o None si falla.
        """
        return self.get_anime_info(anime_id)

    def genre_filters(self, genres: List[str]) -> List[AnimeGenreFilter]:
        """Traduce los géneros de una ficha de este proveedor al catálogo común. Sin red.

        Lo que no tenga equivalente en AnimeGenreFilter se descarta, con un aviso
        la primera vez que aparece en la sesión.

        :param genres: Slugs de género tal como los da AnimeInfo.genres.
        :return: Géneros comunes, en el mismo orden y sin repetir.
        """
        filters: List[AnimeGenreFilter] = []
        for slug in genres or []:
            genre = self._genre_from_slug(slug)
            if genre is None:
                if (self.PROVIDER_ID, slug) not in _WARNED_GENRES:
                    _WARNED_GENRES.add((self.PROVIDER_ID, slug))
                    print(f"Aviso: el género {slug!r} de {self.PROVIDER_NAME} no está en el catálogo común; se ignora")
            elif genre not in filters:
                filters.append(genre)
        return filters

    def _genre_from_slug(self, slug: str) -> Optional[AnimeGenreFilter]:
        """El género común de un slug del sitio. Por defecto, el de igual value; un sitio con slugs propios lo sobrescribe.

        :param slug: Slug de género del sitio.
        :return: Género común, o None si no tiene equivalente.
        """
        try:
            return AnimeGenreFilter(slug)
        except ValueError:
            return None

    def can_combine(self, genres: List[AnimeGenreFilter]) -> bool:
        """Si el catálogo del sitio busca animes que cumplan todos esos géneros a la vez. Sin red.

        :param genres: Géneros del catálogo común; con uno solo, si sabe filtrar por él.
        :return: Por defecto, solo de uno en uno.
        """
        return len(genres) == 1


class AnimeProviderManager(ProviderRegistry):
    """Registro central de proveedores de anime.

    Al registro común le añade las llamadas con fallback automático al resto de
    proveedores cuando el solicitado (o el predeterminado) falla o no devuelve
    resultados, y localizar un anime en otro proveedor por su título.
    """

    #: Umbral de similitud de título por debajo del cual resolve_anime_in_provider
    #: considera que el anime no existe en el proveedor destino.
    TITLE_MATCH_THRESHOLD: float = 0.75

    @staticmethod
    def __stamp_provider(result: Any, provider_id: AnimeProviderId) -> None:
        """Marca en cada AnimeInfo del resultado quién lo ha servido.

        Cubre las tres formas en que viaja un AnimeInfo por esta capa: suelto,
        en lista, o en la tupla (lista, última_página) de las búsquedas.

        :param result: Resultado devuelto por el proveedor.
        :param provider_id: Proveedor que lo sirvió.
        """
        if isinstance(result, tuple) and len(result) > 0:
            result = result[0]
        candidates = result if isinstance(result, list) else [result]
        for candidate in candidates:
            if isinstance(candidate, AnimeInfo):
                candidate.provider_id = provider_id

    @staticmethod
    def __is_empty_result(result: Any) -> bool:
        """:return: True si `result` es None, lista vacía, o (lista_vacía, ...)."""
        if result is None:
            return True
        if isinstance(result, list):
            return len(result) == 0
        if isinstance(result, tuple) and len(result) > 0 and isinstance(result[0], list):
            return len(result[0]) == 0
        return False

    def call_with_fallback(self, method_name: str, *args, provider_id: AnimeProviderId = None,
                           strict: bool = False, **kwargs) -> Tuple[Any, Optional[AnimeProviderId]]:
        """Llama a un método sobre un proveedor, reintentando con el resto si falla.

        Prueba el proveedor solicitado (o el predeterminado); si lanza una
        excepción o devuelve un resultado vacío, continúa con el resto de
        proveedores registrados en orden hasta obtener un resultado útil.

        :param method_name: Nombre del método de AnimeProvider a invocar.
        :param provider_id: Proveedor por el que empezar; por defecto el predeterminado.
        :param strict: Si es True, no hace fallback a otros proveedores.
        :return: Tupla (resultado, provider_id que respondió), o (None, None) si todos fallan.
        """
        providers_to_try = self._ordered_providers(provider_id)
        if strict:
            providers_to_try = providers_to_try[:1]

        last_exception: Optional[Exception] = None
        for provider in providers_to_try:
            try:
                method = getattr(provider, method_name)
                result = method(*args, **kwargs)
            except Exception as exc:
                last_exception = exc
                print(f"[{provider.PROVIDER_ID.value}] Fallo en '{method_name}': {exc}")
                continue

            if self.__is_empty_result(result):
                print(f"[{provider.PROVIDER_ID.value}] '{method_name}' no devolvió resultados, "
                      f"probando siguiente proveedor...")
                continue

            self.__stamp_provider(result, provider.PROVIDER_ID)
            return result, provider.PROVIDER_ID

        if last_exception is not None:
            print(f"Todos los proveedores fallaron en '{method_name}': {last_exception}")
        else:
            print(f"Ningún proveedor devolvió resultados para '{method_name}'")
        return None, None

    # ------------------------------------------------------------------
    # Wrappers de conveniencia, con fallback automático incorporado
    # ------------------------------------------------------------------

    def get_recent_animes(self, provider_id: AnimeProviderId = None, strict: bool = False) -> List[AnimeInfo]:
        """:return: Animes recientes del proveedor solicitado (o con fallback); [] si ninguno responde."""
        result, _ = self.call_with_fallback("get_recent_animes", provider_id=provider_id, strict=strict)
        return result if result is not None else []

    def get_anime_info(self, anime_id, provider_id: AnimeProviderId = None,
                       strict: bool = False) -> Optional[AnimeInfo]:
        """:return: Ficha del anime, o None si ningún proveedor responde."""
        result, _ = self.call_with_fallback("get_anime_info", anime_id, provider_id=provider_id, strict=strict)
        return result

    def get_anime_info_with_provider(self, anime_id, provider_id: AnimeProviderId = None,
                                     strict: bool = False) -> Tuple[Optional[AnimeInfo], Optional[AnimeProviderId]]:
        """Como get_anime_info, pero indicando también qué proveedor sirvió la ficha.

        :return: Tupla (AnimeInfo, provider_id), o (None, None) si nadie respondió.
        """
        return self.call_with_fallback("get_anime_info", anime_id, provider_id=provider_id, strict=strict)

    def get_anime_relations(self, anime_id, provider_id: AnimeProviderId) -> Optional[AnimeInfo]:
        """Ficha ligera de un anime en un proveedor concreto, sin fallback.

        El slug solo significa algo en el sitio que lo dio, así que nunca se
        pregunta a otro proveedor.

        :param anime_id: Identificador del anime en ese proveedor.
        :param provider_id: Proveedor al que se pregunta; debe estar registrado.
        :return: Ficha sin garantía de episodios, o None si no responde.
        """
        if provider_id not in self._providers:
            print(f"No se pueden pedir los relacionados: proveedor no registrado {provider_id}")
            return None
        result, _ = self.call_with_fallback("get_anime_relations", anime_id, provider_id=provider_id,
                                            strict=True)
        return result

    def search_animes_by_query(self, query: str = None, page: int = None,
                               provider_id: AnimeProviderId = None, strict: bool = False):
        """:return: Tupla (lista de animes, última página); ([], 1) si ningún proveedor responde."""
        result, _ = self.call_with_fallback("search_animes_by_query", query, page,
                                            provider_id=provider_id, strict=strict)
        return result if result is not None else ([], 1)

    def search_animes_by_genres_and_order(self, genres, order: str = None, page: int = None,
                                          provider_id: AnimeProviderId = None, strict: bool = False):
        """:return: Tupla (lista de animes, última página); ([], 1) si ningún proveedor responde."""
        result, _ = self.call_with_fallback("search_animes_by_genres_and_order", genres, order, page,
                                            provider_id=provider_id, strict=strict)
        return result if result is not None else ([], 1)

    def genre_filters(self, genres: List[str], provider_id: Optional[AnimeProviderId]) -> List[AnimeGenreFilter]:
        """Géneros de una ficha traducidos al catálogo común por el proveedor que la sirvió. Sin red.

        :param genres: Slugs de género de la ficha.
        :param provider_id: Proveedor que la sirvió.
        :return: Géneros comunes; [] si el proveedor no está registrado.
        """
        provider = self._providers.get(provider_id)
        if provider is None:
            print(f"No se pueden traducir los géneros: proveedor no registrado {provider_id}")
            return []
        return provider.genre_filters(genres)

    def get_anime_episode_servers(self, anime_id, episode_id, provider_id: AnimeProviderId = None,
                                  strict: bool = False) -> List[ServerInfo]:
        """:return: Servidores de vídeo del episodio; [] si ningún proveedor responde."""
        result, _ = self.call_with_fallback("get_anime_episode_servers", anime_id, episode_id,
                                            provider_id=provider_id, strict=strict)
        return result if result is not None else []

    # ------------------------------------------------------------------
    # Identidad de un anime entre proveedores
    # ------------------------------------------------------------------
    def resolve_anime_in_provider(self, anime_info: AnimeInfo, provider_id: AnimeProviderId,
                                  threshold: float = None) -> Optional[AnimeInfo]:
        """Localiza el equivalente de un anime en otro proveedor por similitud de título.

        El id de un anime es el slug del sitio que lo sirvió, así que no es
        válido en otro proveedor: se busca por título y se toma la mejor
        coincidencia por encima del umbral.

        :param anime_info: Ficha del anime tal y como se está viendo ahora.
        :param provider_id: Proveedor en el que se quiere localizar el anime.
        :param threshold: Similitud mínima aceptada; por defecto TITLE_MATCH_THRESHOLD.
        :return: Ficha del anime en el proveedor destino, o None si no se encuentra.
        """
        if provider_id not in self._providers:
            print(f"No se puede resolver el anime: proveedor no registrado {provider_id}")
            return None

        threshold = self.TITLE_MATCH_THRESHOLD if threshold is None else threshold
        if not self.normalize_title(anime_info.title):
            print("No se puede resolver el anime: no tiene título con el que buscar")
            return None

        # strict=True: buscar en OTRO proveedor y que el fallback nos devuelva
        # resultados del actual no resolvería nada, solo confundiría.
        candidates, _ = self.search_animes_by_query(anime_info.title, provider_id=provider_id,
                                                    strict=True)
        if not candidates:
            print(f"[{provider_id.value}] Sin resultados al buscar {anime_info.title!r}")
            return None

        best_candidate: Optional[AnimeInfo] = None
        best_ratio: float = 0.0
        for candidate in candidates:
            ratio = self.title_similarity(anime_info.title, candidate.title)
            if ratio > best_ratio:
                best_candidate, best_ratio = candidate, ratio
            if ratio == 1.0:
                break

        if best_candidate is None or best_ratio < threshold:
            print(f"[{provider_id.value}] {anime_info.title!r} no encontrado "
                  f"(mejor coincidencia {best_ratio:.2f} < {threshold})")
            return None

        resolved = self.get_anime_info(best_candidate.id, provider_id=provider_id, strict=True)
        if resolved is None:
            print(f"[{provider_id.value}] {best_candidate.id!r} apareció en la búsqueda "
                  f"pero su ficha no se pudo obtener")
            return None

        print(f"[{provider_id.value}] {anime_info.title!r} resuelto como {resolved.title!r} "
              f"(id={resolved.id!r}, similitud {best_ratio:.2f})")
        return resolved


class AnimeProviderManagerSingleton:
    __instance = None

    def __new__(cls):
        if AnimeProviderManagerSingleton.__instance is None:
            AnimeProviderManagerSingleton.__instance = AnimeProviderManager()
        return AnimeProviderManagerSingleton.__instance