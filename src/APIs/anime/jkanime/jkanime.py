"""
jkanime.net mezcla dos técnicas de parseo según la superficie: HTML con
selectores CSS estables en portada, búsqueda y ficha; payload de datos
incrustado en un <script> en el directorio y la lista de episodios.

La petición de episodios (POST /ajax/episodes/<id>/) exige token CSRF y
comparte sesión con la petición de la ficha. El slug del anime (AnimeInfo.id)
y el id numérico interno que exige ese endpoint no son intercambiables.

La ficha tiene dos diseños. El nuevo es una plantilla a medio hacer: junto a los
datos del anime lleva los de otro de muestra (títulos alternativos, episodios,
«50 episodios»…). De él solo es de fiar el título, la sinopsis y la lista de datos,
y no trae ni los relacionados ni el id numérico, que se saca de la página del
primer episodio.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.anime.jkanime"
__module__ = "jkanime.py"
__version__ = "0.7"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import json
import re

import requests

from typing import Dict, List, Optional, Tuple, Union
from bs4 import BeautifulSoup, Tag
from urllib.parse import urlencode, urljoin, urlparse, quote

from APIs.common.animeProviderMgr import AnimeProvider, AnimeProviderManager
from APIs.common.models import (AnimeFormat, AnimeGenreFilter, AnimeInfo, AnimeOrderFilter, AnimeProviderId,
                                AnimeRelationType, EpisodeInfo, RelatedAnime, ServerInfo)

BASE_URL = "https://jkanime.net"
SEARCH_URL = f"{BASE_URL}/buscar"
DIRECTORY_URL = f"{BASE_URL}/directorio"
EPISODES_AJAX_URL = f"{BASE_URL}/ajax/episodes"

# Sin User-Agent de navegador el sitio responde de forma inconsistente.
_USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
_HEADERS = {"User-Agent": _USER_AGENT}

# La búsqueda del sitio devuelve una rejilla fija de 30 resultados y no pagina.
SEARCH_MAX_RESULTS = 30

# Solo se listan las excepciones; __translate_genre() cae al valor del enum si no hay traducción.
_GENRE_TRANSLATIONS: Dict[AnimeGenreFilter, str] = {
    AnimeGenreFilter.CARRERAS: "autos",
    AnimeGenreFilter.CIENCIA_FICCIÓN: "sci-fi",
    AnimeGenreFilter.DEMENCIA: "dementia",
    AnimeGenreFilter.ESCOLARES: "colegial",
    AnimeGenreFilter.ESPACIAL: "space",
    AnimeGenreFilter.INFANTIL: "nios",
    AnimeGenreFilter.POLICÍA: "policial",
    AnimeGenreFilter.RECUENTOS_DE_LA_VIDA: "cosas-de-la-vida",
    AnimeGenreFilter.SUPERPODERES: "super-poderes",
    AnimeGenreFilter.SUSPENSO: "thriller",
}
# La inversa, para leer los géneros de una ficha: el resto de slugs son ya el value del enum.
_GENRES_FROM_SLUG: Dict[str, AnimeGenreFilter] = {slug: genre for genre, slug in _GENRE_TRANSLATIONS.items()}

# Tienen filtro propio en el directorio, aparte del de géneros, y los dos se cruzan.
_DEMOGRAPHICS = frozenset({AnimeGenreFilter.SHOUNEN, AnimeGenreFilter.SEINEN, AnimeGenreFilter.SHOUJO,
                           AnimeGenreFilter.JOSEI, AnimeGenreFilter.INFANTIL})

# 'popularidad' se deja adrede sin 'orden': orden=asc invertiría el criterio.
_ORDER_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    AnimeOrderFilter.ALFABÉTICAMENTE.value: {"filtro": "nombre", "orden": "asc"},
    AnimeOrderFilter.CALIFICACIÓN.value: {"filtro": "popularidad"},
    AnimeOrderFilter.POPULARIDAD.value: {"filtro": "popularidad"},
    # Es el orden del sitio si no se le pide otro.
    AnimeOrderFilter.RECIENTES.value: {},
}

# Rutas de primer nivel que NO son fichas de anime, para no colarlas como tales.
_RESERVED_PATHS = {"directorio", "buscar", "estrenos", "top", "horario", "aleatorio",
                   "perfil", "registro", "login", "logout", "ajax", "jkplayer", "studio"}

# Encabezados <h5> de «Temporadas y relacionados», ya normalizados; el resto se agrupa en OTHER.
_RELATION_LABELS: Dict[str, AnimeRelationType] = {
    "precuela": AnimeRelationType.PREQUEL,
    "secuela": AnimeRelationType.SEQUEL,
    "version alternativa": AnimeRelationType.ALTERNATIVE,
}

# Encabezados conocidos que el modelo común agrupa en OTHER sin aviso.
_OTHER_RELATION_LABELS = {"adicional", "derivado", "resumen", "personaje incluido", "otro",
                          "predecesor", "version completa"}

# Formato del «Tipo:» de la ficha y del paréntesis de cada relación, ya normalizado.
_FORMAT_LABELS: Dict[str, AnimeFormat] = {
    "serie": AnimeFormat.SERIES,
    "pelicula": AnimeFormat.MOVIE,
    "ova": AnimeFormat.OVA,
    "especial": AnimeFormat.SPECIAL,
    "ona": AnimeFormat.ONA,
}


def _fetch(url: str, session: requests.Session = None, **kwargs) -> requests.Response:
    """Descarga una página de jkanime.net con el User-Agent de navegador.

    :param url: URL a descargar.
    :param session: Sesión a reutilizar; necesaria para conservar cookies.
    :param kwargs: Argumentos adicionales para requests.get.
    :return: Respuesta HTTP con response.text ya en UTF-8.
    """
    kwargs.setdefault("timeout", 10)
    headers = dict(_HEADERS)
    headers.update(kwargs.pop("headers", {}))
    getter = session.get if session is not None else requests.get
    response = getter(url, headers=headers, **kwargs)
    if "charset" not in response.headers.get("Content-Type", "").lower():
        response.encoding = "utf-8"
    return response


class JKAnime(AnimeProvider):

    PROVIDER_ID = AnimeProviderId.JKANIME
    PROVIDER_NAME = "JKAnime"
    PROVIDER_SHORT_NAME = "JK"
    BASE_URL = BASE_URL
    RELATIONS_CARRY_FORMAT = True

    def search_animes_by_genres_and_order(self, genres: List[AnimeGenreFilter], order: str = None,
                                          page: int = None) -> Tuple[List[AnimeInfo], int]:
        """Busca animes en el directorio de jkanime.net filtrando por género y orden.

        El sitio cruza un género con una demografía; si se piden géneros que no
        sabe cruzar, solo se aplica el primero. AnimeOrderFilter.CALIFICACIÓN se
        sirve como popularidad, lo más cercano que ofrece a una puntuación.

        :param genres: Lista de géneros por los que filtrar.
        :param order: Valor de AnimeOrderFilter.
        :param page: Página del listado a consultar.
        :return: Tupla (lista de animes, última página).
        """
        params = dict()

        if genres:
            if len(genres) > 1 and self.can_combine(genres):
                demographic = next(genre for genre in genres if genre in _DEMOGRAPHICS)
                params["demografia"] = self.__translate_genre(demographic)
                genres = [genre for genre in genres if genre is not demographic]
            elif len(genres) > 1:
                print(f"Aviso: JKAnime solo cruza un género con una demografía; "
                      f"se usará {genres[0].value!r} y se ignoran los demás.")
            params["genero"] = self.__translate_genre(genres[0])

        order_params = _ORDER_TRANSLATIONS.get(order)
        if order_params is not None:
            params.update(order_params)
        elif order not in (None, AnimeOrderFilter.POR_DEFECTO.value):
            print(f"Aviso: JKAnime no admite el orden {order!r}; se usa el orden por defecto del sitio.")

        if page is not None:
            params["p"] = page

        url = f"{DIRECTORY_URL}?{urlencode(params)}" if params else DIRECTORY_URL

        try:
            response = _fetch(url)
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"Error al consultar el directorio de JKAnime: {exc}")
            return [], 1

        paginator = self.__extract_directory_payload(response.text)
        if paginator is None:
            print("No se pudo extraer el payload del directorio de JKAnime")
            return [], 1

        animes = [anime for anime in
                  (self.__parse_directory_entry(entry) for entry in paginator.get("data") or [])
                  if anime is not None]
        last_page = int(paginator.get("last_page") or 1)

        return animes, last_page

    def search_animes_by_query(self, query: str = None, page: int = None) -> Tuple[List[AnimeInfo], int]:
        """Busca en jkanime.net por texto libre.

        La búsqueda del sitio no pagina: devuelve como mucho 30 resultados y
        siempre 1 como última página. Para recorrer el catálogo completo hay
        que usar search_animes_by_genres_and_order.

        :param query: Texto de búsqueda.
        :param page: Se acepta por compatibilidad con el contrato, pero se ignora.
        :return: Tupla (lista de animes, 1).
        """
        if page is not None and not isinstance(page, int):
            raise TypeError

        if not query:
            # TODO: Si el texto está vacío, en vez de buscar en SEARCH_URL, habría que buscar en DIRECTORY_URL para así poder obtener animes.
            return [], 1

        if page is not None and page > 1:
            print("Aviso: la búsqueda de JKAnime no pagina; solo existe la primera página.")
            return [], 1

        try:
            response = _fetch(f"{SEARCH_URL}/{quote(query)}")
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"Error al buscar {query!r} en JKAnime: {exc}")
            return [], 1

        soup = BeautifulSoup(response.text, "html.parser")
        return self.__parse_anime_cards(soup)[:SEARCH_MAX_RESULTS], 1

    def get_anime_episode_servers(self, anime_id: Union[str, int], episode_id: int) -> List[ServerInfo]:
        """Obtiene la lista de servidores de vídeo de un episodio.

        :param anime_id: Identificador (slug) del anime.
        :param episode_id: Número del episodio.
        :return: Lista de servidores disponibles.
        """
        try:
            response = _fetch(f"{BASE_URL}/{anime_id}/{episode_id}")
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"Error al obtener los servidores del episodio {episode_id} de {anime_id}: {exc}")
            return []

        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        # Nombre visible de cada pestaña, indexado por el N de 'btn-show-N'.
        server_names: Dict[int, str] = {}
        for tab in soup.select("a[id^='btn-show-']"):
            match = re.search(r"btn-show-(\d+)$", tab.get("id", ""))
            if match:
                server_names[int(match.group(1))] = tab.get_text(strip=True)

        # Los reproductores viven en un bloque JS (video[N] = '<iframe .../>') separado
        # de sus nombres (pestañas btn-show-N); se emparejan por ese índice N.
        servers: List[ServerInfo] = []
        for index_text, iframe_html in re.findall(r"video\[(\d+)\]\s*=\s*'(.*?)';", html, re.DOTALL):
            src_match = re.search(r'src="([^"]+)"', iframe_html)
            if src_match is None:
                continue
            index = int(index_text)
            # Algunos servidores (Okru) traen una ruta relativa al propio sitio.
            servers.append(
                ServerInfo(
                    server=server_names.get(index, f"Opción {index + 1}"),
                    url=urljoin(f"{BASE_URL}/", src_match.group(1)),
                )
            )

        return servers

    def get_recent_animes(self) -> List[AnimeInfo]:
        """:return: Animes con episodio recién publicado en la portada de jkanime.net."""
        # TODO: Corregir para que, en vez de obtener todos los animes que aparecen en `https://jkanime.net/` únicamente
        # se obtengan los que se encuentran en la sección de `PROGRAMACIÓN` y, dentro de esta únicamente la secciónd e `Animes`
        try:
            response = _fetch(BASE_URL)
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"Error al conectarse a {BASE_URL} para obtener los animes recientes: {exc}")
            return []

        soup = BeautifulSoup(response.text, "html.parser")

        animes: List[AnimeInfo] = []
        seen_ids = set()

        for card in soup.select("div.card"):
            link = card.select_one("a[href]") or card.find_parent("a", href=True)
            if link is None:
                continue

            anime_id = self.__slug_from_url(link.get("href", ""))
            if anime_id is None or anime_id in seen_ids:
                continue

            title_el = card.select_one("h5.card-title")
            img_el = card.select_one("img")
            if title_el is None or img_el is None:
                continue

            # El <img> lleva dos imágenes: "src" es la captura del episodio y
            # "data-animepic" el póster del anime; se usa la segunda.
            poster = img_el.get("data-animepic") or img_el.get("src", "")

            seen_ids.add(anime_id)
            animes.append(
                AnimeInfo(
                    id=anime_id,
                    title=title_el.get_text(strip=True),
                    poster=poster,
                )
            )

        return animes

    def get_anime_info(self, anime_id: Union[str, int]) -> Optional[AnimeInfo]:
        """Obtiene la ficha completa de un anime.

        Cuesta dos peticiones: la ficha y el POST al endpoint de episodios. Si
        esa segunda llamada falla, se devuelve igualmente la ficha con la lista
        de episodios vacía.

        :param anime_id: Identificador (slug) del anime.
        :return: Ficha del anime, o None si falla la primera petición.
        """
        session = requests.Session()
        page = self.__get_anime_page(anime_id, session)
        if page is None:
            return None
        html, anime_info = page
        anime_info.episodes = self.__get_episodes(html, anime_id, session)
        return anime_info

    def get_anime_relations(self, anime_id: Union[str, int]) -> Optional[AnimeInfo]:
        """Obtiene la ficha de un anime sin el POST de episodios: una sola petición.

        :param anime_id: Identificador (slug) del anime.
        :return: Ficha del anime con episodes a None, o None si falla la petición.
        """
        page = self.__get_anime_page(anime_id)
        return page[1] if page is not None else None

    # ------------------------------------------------------------------
    # Helpers privados de parseo
    # ------------------------------------------------------------------

    @classmethod
    def __get_anime_page(cls, anime_id: Union[str, int],
                         session: requests.Session = None) -> Optional[Tuple[str, AnimeInfo]]:
        """Descarga y parsea la ficha de un anime, sin pedir sus episodios.

        :param anime_id: Identificador (slug) del anime.
        :param session: Sesión a reutilizar; la necesita el POST de episodios posterior.
        :return: Tupla (HTML de la ficha, ficha con episodes a None), o None si falla.
        """
        try:
            response = _fetch(f"{BASE_URL}/{anime_id}", session=session)
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"No se pudo obtener la información del anime {anime_id}: {exc}")
            return None

        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        info_block = soup.select_one("div.anime_info")

        title_el = info_block.select_one("h3") if info_block else soup.select_one("h1.anime-title")
        if info_block is None and title_el is None:
            # Otro diseño: una ficha vacía parecería buena, y así se prueba con el siguiente proveedor.
            print(f"La ficha de {anime_id} en JKAnime no tiene la forma esperada")
            return None
        title = title_el.get_text(strip=True) if title_el else None
        if not title:
            # Fallback: el <title> del documento antepone el nombre del anime.
            og_title = soup.select_one("meta[property='og:title']")
            title = og_title.get("content", "").split(" - ")[0].strip() if og_title else str(anime_id)

        synopsis_el = info_block.select_one("p.scroll") if info_block else soup.select_one("p.anime-synopsis")
        synopsis = synopsis_el.get_text(" ", strip=True) if synopsis_el else None

        og_image = soup.select_one("meta[property='og:image']")
        poster = og_image.get("content", "") if og_image else ""

        return html, AnimeInfo(
            id=anime_id,
            title=title,
            poster=poster,
            synopsis=synopsis,
            genres=cls.__extract_genres(soup),
            format=cls.__extract_format(soup),
            related=cls.__extract_relations(soup),
            year=cls.__extract_year(soup),
            alt_titles=cls.__extract_alt_titles(soup),
        )

    def can_combine(self, genres: List[AnimeGenreFilter]) -> bool:
        """:return: True con un género solo o con uno y una demografía."""
        return len(genres) == 1 or (len(genres) == 2 and len(_DEMOGRAPHICS.intersection(genres)) == 1)

    @staticmethod
    def __translate_genre(genre: AnimeGenreFilter) -> str:
        """Traduce un género del catálogo común al slug propio de JKAnime."""
        return _GENRE_TRANSLATIONS.get(genre, genre.value)

    def _genre_from_slug(self, slug: str) -> Optional[AnimeGenreFilter]:
        """Traduce un slug de género de JKAnime al catálogo común.

        :param slug: Slug de género de la ficha (``/genero/<slug>/``).
        :return: Género común, o None si no tiene equivalente.
        """
        return _GENRES_FROM_SLUG.get(slug) or super()._genre_from_slug(slug)

    @staticmethod
    def __slug_from_url(url: str) -> Optional[str]:
        """Extrae el slug del anime de una URL de ficha o de episodio del sitio.

        :param url: URL del sitio.
        :return: Slug del anime, o None si la URL no apunta a un anime.
        """
        path = urlparse(url).path.strip("/")
        if not path:
            return None
        slug = path.split("/")[0]
        if not slug or slug in _RESERVED_PATHS:
            return None
        return slug

    @classmethod
    def __parse_anime_cards(cls, soup: BeautifulSoup) -> List[AnimeInfo]:
        """Parsea las tarjetas div.anime__item de la búsqueda.

        El póster no está en un <img> sino en el atributo data-setbg del div de la imagen.
        """
        animes: List[AnimeInfo] = []
        seen_ids = set()

        for card in soup.select("div.anime__item"):
            link = card.select_one("a[href]")
            if link is None:
                continue

            anime_id = cls.__slug_from_url(link.get("href", ""))
            if anime_id is None or anime_id in seen_ids:
                continue

            title_el = card.select_one(".anime__item__text h5")
            pic_el = card.select_one(".anime__item__pic")
            if title_el is None:
                continue

            poster = pic_el.get("data-setbg", "") if pic_el is not None else ""

            seen_ids.add(anime_id)
            animes.append(
                AnimeInfo(
                    id=anime_id,
                    title=title_el.get_text(strip=True),
                    poster=poster,
                )
            )

        return animes

    @staticmethod
    def __extract_directory_payload(html: str) -> Optional[dict]:
        """Recorta el objeto JS 'animes = {...}' incrustado en el directorio y lo parsea.

        El recorte cuenta llaves y respeta cadenas y escapes, porque las
        sinopsis llevan comillas dentro y una regex perezosa cortaría mal.

        :param html: HTML de la página del directorio.
        :return: Payload ya parseado, o None si no se encuentra o no es JSON válido.
        """
        match = re.search(r"\banimes\s*=\s*\{", html)
        if match is None:
            return None

        start = match.end() - 1
        depth = 0
        in_string = False
        escaped = False
        quote_char = ""

        for index in range(start, len(html)):
            char = html[index]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == quote_char:
                    in_string = False
            elif char in "\"'":
                in_string, quote_char = True, char
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(html[start:index + 1])
                    except json.JSONDecodeError as exc:
                        print(f"El payload del directorio de JKAnime no es JSON válido: {exc}")
                        return None
        return None

    @classmethod
    def __parse_directory_entry(cls, entry: dict) -> Optional[AnimeInfo]:
        """:return: AnimeInfo a partir de un elemento del payload del directorio, o None."""
        anime_id = cls.__slug_from_url(entry.get("url") or "") or entry.get("slug")
        if not anime_id:
            return None

        return AnimeInfo(
            id=anime_id,
            title=entry.get("title") or entry.get("short_title") or str(anime_id),
            poster=entry.get("image") or "",
            synopsis=entry.get("synopsis"),
        )

    @staticmethod
    def __read_details(soup: BeautifulSoup) -> Dict[str, Tag]:
        """:return: Los datos de la ficha nueva por su nombre normalizado («episodios», «estado»…); vacío en la antigua."""
        details = soup.select_one("dl.anime-meta-list")
        if details is None:
            return {}
        return {AnimeProviderManager.normalize_title(name.get_text(strip=True)): value
                for name, value in zip(details.select("dt"), details.select("dd"))}

    @classmethod
    def __extract_format(cls, soup: BeautifulSoup) -> Optional[AnimeFormat]:
        """Lee el formato del anime del «Tipo:» del bloque de información de la ficha.

        :param soup: Ficha del anime ya parseada.
        :return: Formato del anime, o None si no viene o no se reconoce.
        """
        type_el = soup.select_one("li[rel='tipo']") or cls.__read_details(soup).get("tipo")
        if type_el is None:
            return None
        label = AnimeProviderManager.normalize_title(type_el.get_text(" ", strip=True).replace("Tipo:", ""))
        anime_format = _FORMAT_LABELS.get(label)
        if anime_format is None:
            print(f"Aviso: formato de JKAnime desconocido {label!r}; se deja sin formato")
        return anime_format

    @staticmethod
    def __extract_year(soup: BeautifulSoup) -> Optional[int]:
        """:return: Año de estreno, de «Emitido: Domingo, 06 de Julio de 2025»; None si no viene."""
        texts = (item.get_text(" ", strip=True) for item in soup.select("div.anime_data li"))
        emitted = next((text for text in texts if text.startswith("Emitido")), "")
        # En la ficha nueva el nombre y el valor van en dos elementos.
        emitted = emitted or next((name.find_next_sibling("dd").get_text(strip=True) for name in soup.select("dl.anime-meta-list dt")
                                   if name.get_text(strip=True) == "Emitido"), "")
        match = re.search(r"\b(?:19|20)\d{2}\b", emitted)
        return int(match.group()) if match is not None else None

    @staticmethod
    def __extract_alt_titles(soup: BeautifulSoup) -> List[str]:
        """Lee la sección «Títulos alternativos»: cada idioma es un <b> y su título, el texto que lo sigue.

        :return: Los títulos sin repetir; vacío si la ficha no tiene esa sección.
        """
        section = soup.select_one("div.alternativost div.related_div")
        if section is None:
            return []
        titles = (str(text).strip() for text in section.find_all(string=True, recursive=False))
        return list(dict.fromkeys(title for title in titles if title))

    @classmethod
    def __extract_relations(cls, soup: BeautifulSoup) -> Optional[List[RelatedAnime]]:
        """Lee los relacionados directos de la sección «Temporadas y relacionados».

        Cada <h5> da el tipo de los enlaces que lo siguen; el formato va entre
        paréntesis al final del texto del enlace. No trae año ni póster.

        :param soup: Ficha del anime ya parseada.
        :return: Relacionados; [] si la ficha no tiene esa sección y None si es la nueva, que no los da.
        """
        if soup.select_one("dl.anime-meta-list") is not None:
            return None
        heading = next((h3 for h3 in soup.find_all("h3") if "Temporadas y relacionados" in h3.get_text()), None)
        if heading is None:
            return []

        related: List[RelatedAnime] = []
        relation = AnimeRelationType.OTHER
        for element in heading.find_next_siblings(["h5", "a"]):
            if element.name == "h5":
                relation = cls.__relation_from_label(element.get_text(strip=True))
                continue
            slug = cls.__slug_from_url(element.get("href", ""))
            if slug is None:
                continue
            title, anime_format = cls.__split_format(element.get_text(" ", strip=True))
            related.append(RelatedAnime(id=slug, title=title, relation=relation, format=anime_format))
        return related

    @staticmethod
    def __relation_from_label(label: str) -> AnimeRelationType:
        """Traduce un encabezado <h5> de la sección al tipo de relación común.

        :param label: Texto del encabezado, tal como lo escribe el sitio (sin tildes).
        :return: Tipo de relación; OTHER para cualquier encabezado sin traducción.
        """
        normalized = AnimeProviderManager.normalize_title(label)
        if normalized in _RELATION_LABELS:
            return _RELATION_LABELS[normalized]
        if normalized not in _OTHER_RELATION_LABELS:
            print(f"Aviso: tipo de relación de JKAnime desconocido {label!r}; se trata como «Otro»")
        return AnimeRelationType.OTHER

    @staticmethod
    def __split_format(text: str) -> Tuple[str, Optional[AnimeFormat]]:
        """Separa el «(Formato)» final del título de un relacionado.

        Si el último paréntesis no es un formato conocido, es parte del título («(2011)»).

        :param text: Texto del enlace, p. ej. «Shingeki no Kyojin OVA (OVA)».
        :return: Tupla (título, formato o None).
        """
        match = re.match(r"^(.*\S)\s*\(([^()]*)\)\s*$", text)
        if match is not None:
            anime_format = _FORMAT_LABELS.get(AnimeProviderManager.normalize_title(match.group(2)))
            if anime_format is not None:
                return match.group(1), anime_format
        return text, None

    @staticmethod
    def __extract_genres(soup: BeautifulSoup) -> List[str]:
        """Extrae los slugs de género de los enlaces /genero/<slug>/ de la ficha."""
        genres: List[str] = []
        seen = set()
        for link in soup.select("a[href*='/genero/']"):
            slug = urlparse(link.get("href", "")).path.strip("/").split("/")[-1]
            if slug and slug not in seen:
                seen.add(slug)
                genres.append(slug)
        return genres

    @classmethod
    def __get_episodes(cls, html: str, anime_id: Union[str, int],
                       session: requests.Session) -> List[EpisodeInfo]:
        """Obtiene la lista de episodios: de la ficha nueva si basta, y si no vía POST /ajax/episodes/<id_numerico>/.

        La ficha nueva solo acierta con lo concluido: en emisión dice 0 o los previstos.
        Para esos hace falta una petición más, a la página del primer episodio, que es la
        que lleva el id.

        Del endpoint solo interesa el 'total' de su paginador, ya que los episodios están numerados de 1 a N.

        :param html: HTML de la ficha, de donde se extraen el id numérico y el token CSRF.
        :param anime_id: Slug del anime, usado solo para los mensajes de log.
        :param session: Sesión que comparte cookies con la petición de la ficha.
        :return: Lista de episodios, o [] si no se puede completar la petición.
        """
        id_match = re.search(r"/ajax/episodes/(\d+)", html)
        if id_match is None:
            details = cls.__read_details(BeautifulSoup(html, "html.parser"))
            values = {name: value.get_text(" ", strip=True) for name, value in details.items()}
            if values.get("estado", "").lower() == "concluido" and values.get("episodios", "").isdigit() and int(values["episodios"]):
                return [EpisodeInfo(id=number, anime=anime_id) for number in range(1, int(values["episodios"]) + 1)]
            try:
                response = _fetch(f"{BASE_URL}/{anime_id}/1", session=session)
                response.raise_for_status()
                html = response.text
            except requests.RequestException as exc:
                print(f"No se pudo abrir el primer episodio de {anime_id}: {exc}")
            id_match = re.search(r"/ajax/episodes/(\d+)", html)
        if id_match is None:
            print(f"No se encontró el id numérico interno de {anime_id}; sin lista de episodios")
            return []

        token_match = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)
        if token_match is None:
            print(f"No se encontró el token CSRF en la ficha de {anime_id}; sin lista de episodios")
            return []

        try:
            response = session.post(
                f"{EPISODES_AJAX_URL}/{id_match.group(1)}/",
                headers={**_HEADERS,
                         "X-CSRF-TOKEN": token_match.group(1),
                         "X-Requested-With": "XMLHttpRequest",
                         "Referer": f"{BASE_URL}/{anime_id}"},
                timeout=10,
            )
            response.raise_for_status()
            paginator = response.json()
        except (requests.RequestException, ValueError) as exc:
            print(f"No se pudieron obtener los episodios de {anime_id}: {exc}")
            return []

        total = int(paginator.get("total") or 0)
        return [EpisodeInfo(id=number, anime=anime_id) for number in range(1, total + 1)]


class JKAnimeSingleton:
    __instance = None

    def __new__(cls):
        if JKAnimeSingleton.__instance is None:
            JKAnimeSingleton.__instance = JKAnime()
        return JKAnimeSingleton.__instance
