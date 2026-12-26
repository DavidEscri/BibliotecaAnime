"""
Lo común a los proveedores de cualquier medio: la identidad que declara cada uno
y el registro que los guarda, los ordena y compara títulos entre sitios.

Qué se le pide a un proveedor y cómo se reparten las peticiones es de cada medio:
animeProviderMgr.py y manga_provider_mgr.py.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.common"
__module__ = "provider_base.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import difflib
import re
import unicodedata
from abc import ABC
from enum import Enum
from functools import lru_cache
from typing import Dict, List, Optional, Type

import requests

from APIs.common.models import ProviderInfo


class UnknownProviderError(Exception):
    """Se lanza al pedir un proveedor con un PROVIDER_ID no registrado."""


def has_native_letters(title: str) -> bool:
    """:return: Si lleva algo en japonés, coreano o chino, aunque también lleve letras latinas."""
    return any(char.isalpha() and ord(char) > 0x2E7F for char in unicodedata.normalize("NFKC", title))


@lru_cache(maxsize=8192)
def _normalize(title: str) -> str:
    """Lo que hace ProviderRegistry.normalize_title(). Se guarda porque la biblioteca entera se compara una y otra vez."""
    decomposed = unicodedata.normalize("NFKD", title)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", without_accents.lower()).strip()


class ProviderBase(ABC):
    """Identidad de un proveedor, comprobada al importar su módulo.

    El contrato de cada medio hereda de aquí y fija ID_ENUM. Una clase que liste
    ABC entre sus bases se considera intermedia y no tiene que definir nada.
    """

    #: Enum del que tiene que ser miembro PROVIDER_ID; lo fija el contrato de cada medio.
    ID_ENUM: Type[Enum] = NotImplemented

    #: Identificador único del proveedor; debe ser un miembro de ID_ENUM.
    PROVIDER_ID: Enum = NotImplemented

    #: Nombre legible para mostrar en la interfaz.
    PROVIDER_NAME: str = NotImplemented

    #: Siglas con las que la interfaz marca un dato que aporta este proveedor.
    PROVIDER_SHORT_NAME: str = NotImplemented

    #: URL base del sitio.
    BASE_URL: str = NotImplemented

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if ABC not in cls.__bases__:
            for attr in ("PROVIDER_ID", "PROVIDER_NAME", "PROVIDER_SHORT_NAME", "BASE_URL"):
                if getattr(cls, attr, NotImplemented) is NotImplemented:
                    raise NotImplementedError(
                        f"{cls.__name__} debe definir el atributo de clase '{attr}'"
                    )
            if not isinstance(cls.PROVIDER_ID, cls.ID_ENUM):
                raise NotImplementedError(
                    f"{cls.__name__}.PROVIDER_ID debe ser un miembro de {cls.ID_ENUM.__name__}, "
                    f"no {type(cls.PROVIDER_ID).__name__}"
                )

    @classmethod
    def provider_info(cls) -> ProviderInfo:
        """Ficha de identidad del proveedor, construida desde sus atributos de clase.

        :return: ProviderInfo con id, nombre, URL base y siglas.
        """
        return ProviderInfo(id=cls.PROVIDER_ID, name=cls.PROVIDER_NAME, base_url=cls.BASE_URL,
                            short_name=cls.PROVIDER_SHORT_NAME)

    def is_available(self, timeout: float = 5.0) -> bool:
        """Comprueba si el proveedor responde, haciendo una petición a BASE_URL.

        :param timeout: Tiempo máximo de espera, en segundos.
        :return: True si el sitio responde correctamente.
        """
        try:
            response = requests.get(self.BASE_URL, timeout=timeout)
            return response.ok
        except requests.RequestException:
            return False

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} provider_id={self.PROVIDER_ID.value!r}>"


class ProviderRegistry:
    """Registro de los proveedores de un medio.

    Guarda los registrados, cuál es el predeterminado y en qué orden se prueban,
    y compara títulos entre sitios. No hace ninguna petición salvo
    list_available_providers().
    """

    #: Numerales romanos que cuentan como número de temporada ("Overlord II").
    #: Sin "i" ni "x", que sueltos suelen ser palabras ("Hunter x Hunter").
    ROMAN_NUMERALS: Dict[str, int] = {"ii": 2, "iii": 3, "iv": 4, "v": 5,
                                      "vi": 6, "vii": 7, "viii": 8, "ix": 9}

    def __init__(self):
        self._providers: Dict[Enum, ProviderBase] = {}
        self._default_provider_id: Optional[Enum] = None

    def register(self, provider: ProviderBase, default: bool = False) -> None:
        """Registra un proveedor. El primero registrado queda como predeterminado.

        :param provider: Proveedor a registrar.
        :param default: Si es True, lo fija como predeterminado aunque ya hubiera otro.
        """
        self._providers[provider.PROVIDER_ID] = provider
        if default or self._default_provider_id is None:
            self._default_provider_id = provider.PROVIDER_ID

    def unregister(self, provider_id: Enum) -> None:
        """Elimina un proveedor del registro y reasigna el predeterminado si era él.

        :param provider_id: Proveedor a eliminar.
        """
        self._providers.pop(provider_id, None)
        if self._default_provider_id == provider_id:
            self._default_provider_id = next(iter(self._providers), None)

    def set_default(self, provider_id: Optional[Enum]) -> None:
        """Fija el proveedor predeterminado.

        :param provider_id: Proveedor a marcar como predeterminado; debe estar registrado.
        """
        if provider_id is None or provider_id not in self._providers:
            raise UnknownProviderError(f"Proveedor desconocido: {provider_id}")
        self._default_provider_id = provider_id

    def get_default_provider_id(self) -> Optional[Enum]:
        """:return: Id del proveedor predeterminado, o None si no hay ninguno registrado."""
        return self._default_provider_id

    def get(self, provider_id: Enum = None) -> ProviderBase:
        """Devuelve un proveedor concreto, o el predeterminado si no se indica ninguno.

        :param provider_id: Proveedor solicitado; opcional.
        :return: Instancia del proveedor.
        """
        target_id = provider_id or self._default_provider_id
        if target_id is None:
            raise UnknownProviderError("No hay ningún proveedor registrado")
        if target_id not in self._providers:
            raise UnknownProviderError(f"Proveedor desconocido: {target_id}")
        return self._providers[target_id]

    def list_providers(self) -> List[Enum]:
        """:return: Ids de todos los proveedores registrados."""
        return list(self._providers.keys())

    def get_provider_info(self, provider_id: Enum) -> Optional[ProviderInfo]:
        """Ficha de identidad de un proveedor registrado.

        :param provider_id: Proveedor consultado.
        :return: ProviderInfo, o None si no está registrado.
        """
        provider = self._providers.get(provider_id)
        return provider.provider_info() if provider is not None else None

    def list_providers_info(self) -> List[ProviderInfo]:
        """:return: Ficha de todos los proveedores registrados, en orden de registro."""
        return [provider.provider_info() for provider in self._providers.values()]

    def get_provider_name(self, provider_id: Optional[Enum]) -> str:
        """Nombre legible de un proveedor.

        :param provider_id: Proveedor consultado; admite None.
        :return: Nombre legible, su propio id si no está registrado, o "desconocido" si es None.
        """
        if provider_id is None:
            return "desconocido"
        provider = self._providers.get(provider_id)
        return provider.PROVIDER_NAME if provider is not None else provider_id.value

    def get_provider_info_by_name(self, provider_name: str) -> Optional[ProviderInfo]:
        """Traduce un PROVIDER_NAME de vuelta a la ficha de su proveedor.

        :param provider_name: Nombre legible del proveedor.
        :return: ProviderInfo del proveedor, o None si no coincide ninguno.
        """
        for provider in self._providers.values():
            if provider.PROVIDER_NAME == provider_name:
                return provider.provider_info()
        return None

    def list_available_providers(self) -> List[Enum]:
        """:return: Ids de los proveedores registrados que responden ahora mismo."""
        return [pid for pid, provider in self._providers.items() if provider.is_available()]

    def _ordered_providers(self, provider_id: Enum = None) -> List[ProviderBase]:
        """Orden en el que se prueban los proveedores.

        :param provider_id: Proveedor a intentar primero; por defecto el predeterminado.
        :return: Proveedores ordenados: el preferido primero, el resto por orden de registro.
        """
        preferred_id = provider_id or self._default_provider_id
        ordered = []
        if preferred_id in self._providers:
            ordered.append(self._providers[preferred_id])
        ordered.extend(provider for pid, provider in self._providers.items() if pid != preferred_id)
        return ordered

    # ------------------------------------------------------------------
    # Comparación de títulos entre sitios
    # ------------------------------------------------------------------
    @staticmethod
    def normalize_title(title: str) -> str:
        """Normaliza un título para poder compararlo entre sitios distintos.

        Pasa a minúsculas, quita tildes y reduce cualquier otro carácter a un
        espacio, de forma que variantes de formato del mismo título coincidan.

        :param title: Título a normalizar.
        :return: Título normalizado.
        """
        if not title:
            return ""
        return _normalize(title)

    @classmethod
    def title_numbers(cls, title: str) -> List[int]:
        """Los números de un título (temporada, parte, año…), ordenados.

        "2nd Season", "Season 2" y "II" dan todos [2], para que la misma obra
        escrita a la manera de cada sitio siga coincidiendo.

        :param title: Título, normalizado o no.
        :return: Números del título de menor a mayor; vacío si no lleva ninguno.
        """
        numbers: List[int] = []
        for token in cls.normalize_title(title).split():
            digits = re.search(r"\d+", token)
            if digits is not None:
                numbers.append(int(digits.group()))
            elif token in cls.ROMAN_NUMERALS:
                numbers.append(cls.ROMAN_NUMERALS[token])
        return sorted(numbers)

    @classmethod
    def title_similarity(cls, title_a: str, title_b: str, at_least: float = 0.0) -> float:
        """Parecido entre dos títulos para decidir si son la misma obra.

        Si sus números no coinciden es 0: "X 2nd Season" y "X 3rd Season" se
        parecen mucho como texto, pero son obras distintas.

        :param title_a: Primer título.
        :param title_b: Segundo título.
        :param at_least: Lo mínimo que le sirve a quien pregunta. Con él, dos títulos que
            no pueden llegar se descartan sin compararlos a fondo.
        :return: 1.0 si son iguales normalizados; 0.0 si alguno está vacío, si sus
            números difieren o si no llegan a at_least; si no, el ratio de difflib.
        """
        normalized_a, normalized_b = cls.normalize_title(title_a), cls.normalize_title(title_b)
        if not normalized_a or not normalized_b:
            return 0.0
        if normalized_a == normalized_b:
            return 1.0
        # El tope del ratio por longitud, que es lo más barato de mirar.
        lengths = len(normalized_a), len(normalized_b)
        if 2 * min(lengths) / sum(lengths) < at_least:
            return 0.0
        if cls.title_numbers(normalized_a) != cls.title_numbers(normalized_b):
            return 0.0
        matcher = difflib.SequenceMatcher(None, normalized_a, normalized_b)
        if at_least and matcher.quick_ratio() < at_least:
            return 0.0
        ratio = matcher.ratio()
        return ratio if ratio >= at_least else 0.0
