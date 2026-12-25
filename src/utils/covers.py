"""
Carátulas de manga en disco, aparte de los pósters de anime: un mismo nombre puede
ser las dos cosas, y «one-piece.jpg» ya es del anime.

library/ guarda la de cada obra de la biblioteca, por su nombre, y no se borra sola.
catalog/ guarda las de portadas y búsquedas, por sitio, y se borra lo que lleve días
sin usarse: nunca por no estar en la lista de ahora.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "utils"
__module__ = "covers.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import hashlib
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from typing import Callable, Dict, Hashable, Iterable, List, Optional, Set, Tuple

import requests
from PIL import Image, ImageOps

from utils.http_session import thread_session
from utils.threads import start_thread
from utils.utils import POSTER_CACHE_SIZE, get_resource_path


@dataclass(frozen=True)
class CoverRequest:
    """Una carátula que hace falta: de quién es, dónde se guarda y cómo se pide."""

    #: Lo que recibe quien la pidió, para saber cuál ha llegado.
    key: Hashable
    path: str
    url: str
    headers: Dict[str, str]
    #: Sitio al que se pide. Si rechaza una, se deja de pedir a ese sitio un rato.
    site: str


class CoverStore:
    """Encuentra, baja y limpia las carátulas de manga."""

    #: Días sin usarse tras los que se borra una carátula del catálogo.
    KEPT_DAYS: int = 14
    #: Descargas a la vez.
    WORKERS: int = 4
    TIMEOUT_S = (5, 10)
    #: Tiempo sin pedir carátulas a un sitio que ha rechazado una.
    PAUSE_S: float = 30 * 60

    def __init__(self):
        root = get_resource_path("resources/images/manga")
        self.__library = os.path.join(root, "library")
        self.__catalog = os.path.join(root, "catalog")
        for folder in (self.__library, self.__catalog):
            os.makedirs(folder, exist_ok=True)
        self.__lock = threading.Lock()
        #: Rutas que se están bajando ahora.
        self.__in_flight: Set[str] = set()
        #: Rutas que el sitio dice que no tiene o que no son una imagen: no se insiste.
        self.__failed: Set[str] = set()
        self.__paused_until: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # Dónde está cada una
    # ------------------------------------------------------------------
    def library_path(self, name: str) -> str:
        """:param name: El de la carátula de la obra (MangaRecord.cover_name).
        :return: Ruta de la carátula de una obra guardada, exista o no.
        """
        return os.path.join(self.__library, f"{name}.jpg")

    def rename_numbered(self, works: Iterable[Tuple[int, str, Optional[str]]]) -> None:
        """Pone su nombre a las carátulas guardadas solo con el número de la obra, si son suyas.

        Una anterior a la obra es de otra biblioteca en la que ese número era de otra: no se usa ni se borra.

        :param works: Número de cada obra, nombre de su carátula y cuándo se creó.
        """
        for work_id, name, created_at in works:
            old, path = self.library_path(str(work_id)), self.library_path(name)
            if created_at is None or old == path or os.path.exists(path) or not os.path.exists(old):
                continue
            try:
                # Las dos fechas: usarla renueva la de modificación, y copiar la carpeta, la de creación.
                saved_at = min(os.path.getctime(old), os.path.getmtime(old))
                if saved_at >= datetime.fromisoformat(created_at).timestamp():
                    os.replace(old, path)
            except (OSError, ValueError) as exc:
                print(f"No se pudo renombrar la carátula de la obra {work_id}: {exc}")

    def catalog_path(self, site: str, manga_id: str) -> str:
        """:return: Ruta de la carátula de una obra de un sitio, exista o no. El id puede llevar barras: va su huella."""
        digest = hashlib.sha1(manga_id.encode("utf-8")).hexdigest()[:16]
        return os.path.join(self.__catalog, f"{site}_{digest}.jpg")

    def adopt(self, name: str, site: str, manga_id: str) -> bool:
        """Da a una obra guardada la carátula que ya se bajó para el catálogo.

        :param name: El de la carátula de la obra (MangaRecord.cover_name).
        :return: True si ya la tiene, de antes o de ahora.
        """
        target = self.library_path(name)
        if os.path.exists(target):
            return True
        source = self.catalog_path(site, manga_id)
        if not os.path.exists(source):
            return False
        try:
            shutil.copyfile(source, target)
        except OSError as exc:
            print(f"No se pudo guardar la carátula {name}: {exc}")
            return False
        return True

    # ------------------------------------------------------------------
    # Descarga
    # ------------------------------------------------------------------
    def fetch(self, wanted: Iterable[CoverRequest], on_ready: Callable[[CoverRequest], None]) -> None:
        """Baja en segundo plano las que falten y vuelve en el acto.

        Lo que ya se está bajando o no existe no se vuelve a pedir; lo que no llegó por
        falta de conexión, sí, la próxima vez que haga falta.

        :param on_ready: Se llama desde un hilo de descarga con cada una que queda en disco.
        """
        pending: List[CoverRequest] = []
        with self.__lock:
            for request in wanted:
                if (request.url and request.path not in self.__in_flight and request.path not in self.__failed
                        and not os.path.exists(request.path)):
                    self.__in_flight.add(request.path)
                    pending.append(request)
        if pending:
            start_thread(self.__download_all, pending, on_ready)

    def get(self, request: CoverRequest) -> bool:
        """Baja una carátula en el hilo que llama, si no estaba ya.

        :return: True si está en disco.
        """
        if not os.path.exists(request.path) and request.url and request.path not in self.__failed:
            if self.__download(request) is False:
                with self.__lock:
                    self.__failed.add(request.path)
        return os.path.exists(request.path)

    def __download_all(self, pending: List[CoverRequest], on_ready: Callable[[CoverRequest], None]) -> None:
        def _one(request: CoverRequest) -> None:
            saved = self.__download(request)
            with self.__lock:
                self.__in_flight.discard(request.path)
                if saved is False:
                    self.__failed.add(request.path)
            if saved:
                on_ready(request)

        with ThreadPoolExecutor(max_workers=self.WORKERS) as executor:
            list(executor.map(_one, pending))

    def __download(self, request: CoverRequest) -> Optional[bool]:
        """:return: True si ha quedado en disco, False si no la hay y None si se puede volver a intentar."""
        with self.__lock:
            if time.monotonic() < self.__paused_until.get(request.site, float("-inf")):
                return None
        try:
            response = thread_session().get(request.url, headers=request.headers, timeout=self.TIMEOUT_S)
            if response.status_code in (403, 429):
                with self.__lock:
                    self.__paused_until[request.site] = time.monotonic() + self.PAUSE_S
                print(f"[{request.site}] rechaza las carátulas (HTTP {response.status_code}): se dejan de pedir un rato")
                return None
            response.raise_for_status()
            image = Image.open(BytesIO(response.content)).convert("RGB")
        except (requests.ConnectionError, requests.Timeout):
            return None
        except (requests.RequestException, OSError, ValueError) as exc:
            print(f"[{request.site}] No se pudo bajar una carátula: {type(exc).__name__}")
            return False
        # Se recorta a la proporción de la interfaz y nunca se amplía: ampliada solo pesaría más.
        width, height = POSTER_CACHE_SIZE
        scale = min(1.0, image.width / width, image.height / height)
        image = ImageOps.fit(image, (max(1, round(width * scale)), max(1, round(height * scale))), Image.LANCZOS)
        # Con otro nombre hasta que está entera: una vista puede ir a leerla mientras tanto.
        partial = f"{request.path}.{threading.get_ident()}.part"
        try:
            image.save(partial, "JPEG", quality=90)
            os.replace(partial, request.path)
        except OSError as exc:
            print(f"No se pudo guardar una carátula: {exc}")
            return False
        return True

    # ------------------------------------------------------------------
    # Limpieza
    # ------------------------------------------------------------------
    def touch(self, paths: Iterable[str]) -> None:
        """Anota que se acaban de usar, para que purge() no las borre."""
        for path in paths:
            try:
                os.utime(path)
            except OSError:
                continue

    def purge(self) -> int:
        """Borra del catálogo lo que lleve KEPT_DAYS sin usarse.

        :return: Cuántas ha borrado.
        """
        oldest, removed = time.time() - self.KEPT_DAYS * 86400, 0
        with os.scandir(self.__catalog) as entries:
            for entry in entries:
                try:
                    if entry.stat().st_mtime < oldest:
                        os.remove(entry.path)
                        removed += 1
                except OSError:
                    continue
        return removed
