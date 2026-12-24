"""
Peticiones a un sitio, una detrás de otra y espaciadas, con timeout y con los
fallos clasificados. No reintenta: decidir qué hacer con un fallo es de quien llama.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "utils"
__module__ = "site_client.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re
import threading
import time
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urljoin

import requests

from utils.http_session import thread_session

BROWSER_USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# Solo en el <title>: en el cuerpo saltaría con una obra que se llame así.
_CHALLENGE_TITLE = re.compile(r"<title>\s*(?:just a moment|un momento|attention required|ddos-guard)", re.IGNORECASE)
_MAINTENANCE_TITLE = re.compile(r"<title>[^<]*(?:mantenimiento|maintenance)", re.IGNORECASE)
_BANNED = re.compile(r"account banned|access denied", re.IGNORECASE)
# Un veto es una respuesta corta; en una página entera esas palabras pueden ser de una sinopsis.
_SHORT_BODY_BYTES = 3000


class SiteError(Exception):
    """Fallo al pedir algo a un sitio o al leer lo que contestó.

    kind es "network" (no contesta), "http" (código de error), "blocked" (veto,
    límite o reto: no hay que insistir), "notice" (un aviso en vez de los datos)
    o "parse" (contestó, pero no con la forma esperada). retry_after son los segundos
    que pide esperar, si lo dice.
    """

    def __init__(self, kind: str, detail: str, status: Optional[int] = None, retry_after: Optional[float] = None):
        super().__init__(detail)
        self.kind = kind
        self.status = status
        self.retry_after = retry_after


class SiteClient:
    """Cliente HTTP de un solo sitio, compartido por todos los hilos que le piden algo.

    Un cerrojo turna las peticiones y deja un mínimo de tiempo entre ellas, vengan
    del hilo que vengan. La conexión es la del hilo que llama y no guarda cookies.
    """

    def __init__(self, base_url: str, user_agent: str, spacing_s: float = 1.0,
                 timeout: Tuple[float, float] = (5, 15), headers: Optional[Dict[str, str]] = None):
        """:param spacing_s: Segundos mínimos entre el final de una petición y la siguiente.
        :param timeout: Tope para conectar y para recibir datos, en segundos.
        :param headers: Cabeceras que lleva toda petición a este sitio.
        """
        self.base_url = base_url
        self.__headers = {"User-Agent": user_agent, **(headers or {})}
        self.__spacing_s = spacing_s
        self.__timeout = timeout
        self.__lock = threading.Lock()
        self.__last_request_at: Optional[float] = None

    def get(self, path: str, *, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None,
            timeout: Optional[Tuple[float, float]] = None) -> requests.Response:
        """Pide una ruta del sitio. Lanza SiteError si no llega una respuesta buena.

        :param path: Ruta relativa a la dirección del sitio, o URL completa.
        :return: Respuesta con código de éxito.
        """
        return self.__request("GET", path, timeout, headers, params=params)

    def post(self, path: str, *, data: Any = None, json: Any = None, headers: Optional[Dict[str, str]] = None,
             timeout: Optional[Tuple[float, float]] = None) -> requests.Response:
        """Como get(), pero enviando un formulario o un JSON.

        :return: Respuesta con código de éxito.
        """
        return self.__request("POST", path, timeout, headers, data=data, json=json)

    def __request(self, method: str, path: str, timeout: Optional[Tuple[float, float]],
                  headers: Optional[Dict[str, str]], **kwargs) -> requests.Response:
        """Hace la petición en su turno y clasifica el resultado."""
        url = urljoin(self.base_url, path)
        with self.__lock:
            if self.__last_request_at is not None:
                time.sleep(max(0.0, self.__last_request_at + self.__spacing_s - time.monotonic()))
            try:
                response = thread_session().request(method, url, headers={**self.__headers, **(headers or {})},
                                                    timeout=timeout or self.__timeout, **kwargs)
            except requests.RequestException as exc:
                raise SiteError("network", f"no contesta ({type(exc).__name__})") from exc
            finally:
                self.__last_request_at = time.monotonic()
        self.__check(response)
        if "charset" not in response.headers.get("Content-Type", "").lower():
            response.encoding = "utf-8"
        return response

    @staticmethod
    def __check(response: requests.Response) -> None:
        """Lanza SiteError si la respuesta es un error, un veto, un reto o un aviso."""
        status = response.status_code
        if status in (403, 429) or "cf-mitigated" in response.headers:
            wait = response.headers.get("Retry-After", "")
            raise SiteError("blocked", f"rechaza la petición (HTTP {status})", status, float(wait) if wait.isdigit() else None)
        is_text = not response.headers.get("Content-Type", "").lower().startswith("image/")
        head = response.content[:_SHORT_BODY_BYTES].decode("utf-8", "replace") if is_text else ""
        if _CHALLENGE_TITLE.search(head):
            raise SiteError("blocked", "pide una comprobación antirrobots", status)
        if status >= 400:
            raise SiteError("http", f"responde con un error (HTTP {status})", status)
        if len(response.content) < _SHORT_BODY_BYTES and _BANNED.search(head):
            raise SiteError("blocked", "contesta que el acceso está vetado", status)
        if _MAINTENANCE_TITLE.search(head):
            raise SiteError("notice", "está en mantenimiento", status)
