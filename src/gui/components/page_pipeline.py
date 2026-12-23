"""
Canal de páginas del lector: baja las imágenes de un capítulo, las decodifica y
las entrega cortadas en mosaicos del tamaño al que se van a pintar.

No importa tkinter ni sabe de qué sitio son las páginas. Trabaja en sus propios
hilos y el dueño recoge el resultado cuando quiere, así que ningún hilo llama a la
interfaz. Los bytes van a disco y los mosaicos solo existen mientras se piden:
una tira larga ocupa 40 MB descomprimida y un capítulo tiene ochenta.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "page_pipeline.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import ctypes
import itertools
import os
import queue
import shutil
import tempfile
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Deque, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

import requests
from PIL import Image

from APIs.common.manga_models import ChapterPages, PageReport
from utils.http_session import thread_session

#: Alto de un mosaico, en píxeles de pantalla.
TILE_H = 512
#: Una página y el tamaño al que se pinta: (página, ancho, alto, número de mosaico).
TileKey = Tuple[int, int, int, int]

DOWNLOAD_THREADS = 3
DECODE_THREADS = 2
#: Mosaicos hechos que esperan a que los recoja la interfaz. Limita la memoria en vuelo.
MAX_READY_TILES = 3
#: Por encima de estos píxeles solo se decodifica una página a la vez.
BIG_PAGE_PIXELS = 5_000_000
#: Cuánto más grande que lo pintado tiene que quedar un JPEG para reducirlo al decodificar.
DRAFT_MARGIN = 1.5
#: Páginas ya decodificadas que se guardan en los modos por páginas, para ampliar sin releer.
KEPT_PAGES = 3

#: Tope para conectar y para recibir algo, y tope total de una página con sus intentos.
HTTP_TIMEOUT_S = (5, 15)
PAGE_DEADLINE_S = 30
MAX_ATTEMPTS = 3
RETRY_PAUSE_S = 1.0
#: Tiempo mínimo entre dos renovaciones de las direcciones de un capítulo.
RENEW_SPACING_S = 60
#: Rechazos seguidos tras los que se deja de pedir al sitio por iniciativa propia.
MAX_REJECTIONS = 3

#: Un dibujo partido en dos páginas: parecido mínimo entre los bordes que se tocan,
#: contraste mínimo de cada uno (dos márgenes blancos también se parecen) y diferencia de alto.
SEAM_MIN_CORRELATION = 0.55
SEAM_MIN_CONTRAST = 30
SEAM_MAX_HEIGHT_RATIO = 1.03
_EDGE_SAMPLES = 300

_CACHE_ROOT = os.path.join(tempfile.gettempdir(), "MiBiblioteca", "lector")
_cache_counter = itertools.count(1)


@dataclass(frozen=True)
class PageFailure:
    """Por qué falta una página.

    kind es "network" (no ha llegado), "missing" (el sitio dice que no está),
    "rejected" (la ha rechazado) o "unreadable" (ha llegado y no es una imagen).
    attempts es cuántas veces se ha pedido.
    """
    kind: str
    attempts: int = 1


class _PageError(Exception):
    """Fallo de una página con el tipo que se le va a contar al usuario."""

    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind = kind


# ---- Carpeta temporal ----
def new_cache_dir() -> str:
    """:return: Ruta sin usar para los bytes de un capítulo, dentro de la carpeta de este proceso."""
    return os.path.join(_CACHE_ROOT, str(os.getpid()), str(next(_cache_counter)))


def _process_alive(pid: int) -> bool:
    """:return: Si sigue vivo ese proceso; ante la duda, True."""
    synchronize, still_running = 0x00100000, 0x102
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    handle = kernel32.OpenProcess(synchronize, False, pid)
    if not handle:
        access_denied = 5
        return kernel32.GetLastError() == access_denied
    try:
        return kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 0) == still_running
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(handle))


def remove_stale_caches() -> None:
    """Borra los capítulos que dejó en disco una aplicación que ya no está en marcha."""
    if not os.path.isdir(_CACHE_ROOT):
        return
    for name in os.listdir(_CACHE_ROOT):
        if name.isdigit() and int(name) != os.getpid() and not _process_alive(int(name)):
            shutil.rmtree(os.path.join(_CACHE_ROOT, name), ignore_errors=True)


# ---- Dibujos partidos en dos páginas ----
def _edge_profile(image: Image.Image, left: bool) -> List[int]:
    """:return: Luminosidad del borde de una página de arriba abajo, siempre con las mismas muestras."""
    width = max(2, round(image.width * 0.004))
    box = (0, 0, width, image.height) if left else (image.width - width, 0, image.width, image.height)
    strip = image.crop(box).convert("L").resize((1, _EDGE_SAMPLES), Image.BOX)
    return list(strip.tobytes())


def edges_match(page_left: Sequence[int], next_right: Sequence[int]) -> bool:
    """Dice si dos páginas seguidas son las dos mitades de un mismo dibujo.

    El manga se dibuja de derecha a izquierda, así que se tocan el borde izquierdo
    de una página y el derecho de la siguiente. Ante la duda, no.
    :param page_left: Borde izquierdo de la página.
    :param next_right: Borde derecho de la siguiente.
    """
    count = len(page_left)
    mean_a, mean_b = sum(page_left) / count, sum(next_right) / count
    var_a = sum((value - mean_a) ** 2 for value in page_left)
    var_b = sum((value - mean_b) ** 2 for value in next_right)
    if min(var_a, var_b) < count * SEAM_MIN_CONTRAST ** 2:
        return False
    covariance = sum((a - mean_a) * (b - mean_b) for a, b in zip(page_left, next_right))
    return covariance / (var_a * var_b) ** 0.5 >= SEAM_MIN_CORRELATION


class PagePipeline:
    """Páginas de un capítulo, de la dirección al mosaico.

    Lo que se quiere se sustituye entero en cada llamada a want(): tras un salto no
    queda trabajo viejo por delante. Una página que falla se anota y no vuelve a
    pedirse hasta retry(). Se usa para un solo capítulo y se cierra con close().
    """

    def __init__(self, pages: ChapterPages, cache_dir: str):
        """:param cache_dir: Carpeta propia de este capítulo; se crea ahora y se borra al cerrar."""
        self.total = len(pages.urls)
        #: Sube cada vez que cambia lo que devuelven sizes(), failed() o seams().
        self.revision = 0
        self.__pages = pages
        self.__cache_dir = cache_dir
        self.__cond = threading.Condition()
        self.__big_page_lock = threading.Lock()
        self.__renew_lock = threading.Lock()
        self.__closed = False

        self.__wanted_pages: List[int] = []
        self.__wanted_tiles: List[TileKey] = []
        self.__downloading: Set[int] = set()
        self.__decoding: Set[TileKey] = set()
        self.__ready: Deque[Tuple[TileKey, Image.Image]] = deque()

        self.__sizes: Dict[int, Tuple[int, int]] = {}
        self.__failures: Dict[int, PageFailure] = {}
        self.__rejections = 0
        self.__renewed_at: Optional[float] = None
        self.__generation = 0

        self.__find_seams = False
        self.__edges: Dict[int, Tuple[List[int], List[int]]] = {}
        self.__edging: Set[int] = set()
        self.__seams: Set[int] = set()
        self.__keep_pages = False
        self.__kept: "OrderedDict[int, Image.Image]" = OrderedDict()

        os.makedirs(cache_dir, exist_ok=True)
        targets = [self.__download_loop] * DOWNLOAD_THREADS + [self.__decode_loop] * DECODE_THREADS
        self.__alive_threads = len(targets)
        self.__reports: Optional["queue.Queue[Optional[PageReport]]"] = None
        if pages.report is not None:
            self.__reports = queue.Queue()
            threading.Thread(target=self.__report_loop, args=(pages.report, self.__reports), daemon=True).start()
        for target in targets:
            threading.Thread(target=self.__run, args=(target,), daemon=True, name="lector").start()

    # ------------------------------------------------------------------
    # Lo que usa el lector, desde el hilo de la interfaz
    # ------------------------------------------------------------------

    def want(self, tiles: List[TileKey], pages: Sequence[int] = ()) -> None:
        """Sustituye lo que se quería por esto, por orden de prisa.

        :param tiles: Mosaicos que faltan por pintar. Se entregan cuando su página ha llegado.
        :param pages: Páginas que conviene tener bajadas, además de las de los mosaicos.
        """
        with self.__cond:
            self.__wanted_tiles = tiles
            self.__wanted_pages = list(dict.fromkeys([tile[0] for tile in tiles] + list(pages)))
            self.__cond.notify_all()

    def take(self) -> Optional[Tuple[TileKey, Image.Image]]:
        """:return: El siguiente mosaico hecho, o None si no hay ninguno esperando."""
        with self.__cond:
            if not self.__ready:
                return None
            tile, image = self.__ready.popleft()
            self.__decoding.discard(tile)
            # Sin quitarlo de lo pedido, el otro hilo lo decodificaría otra vez.
            self.__wanted_tiles = [wanted for wanted in self.__wanted_tiles if wanted != tile]
            self.__cond.notify_all()
            return tile, image

    def busy(self) -> bool:
        """:return: Si queda algo pedido que todavía puede llegar."""
        with self.__cond:
            return bool(self.__ready or self.__decoding or self.__downloading or self.__edging
                        or self.__next_page() is not None or self.__next_tiles())

    def sizes(self) -> Dict[int, Tuple[int, int]]:
        """:return: Ancho y alto originales de las páginas que ya han llegado."""
        with self.__cond:
            return dict(self.__sizes)

    def failed(self) -> Dict[int, PageFailure]:
        """:return: Las páginas que no se pueden enseñar, con el motivo."""
        with self.__cond:
            return dict(self.__failures)

    def seams(self) -> FrozenSet[int]:
        """:return: Páginas que forman un solo dibujo con la siguiente."""
        with self.__cond:
            return frozenset(self.__seams)

    def set_paged(self, paged: bool, find_seams: bool) -> None:
        """Ajusta el trabajo al modo de lectura.

        :param paged: Guarda las últimas páginas decodificadas, para que ampliar sea inmediato.
        :param find_seams: Busca dibujos partidos también en las páginas que aún no se han pintado.
        """
        with self.__cond:
            self.__find_seams = find_seams
            self.__keep_pages = paged
            if not paged:
                self.__kept.clear()
            self.__cond.notify_all()

    def retry(self, page: int) -> None:
        """Olvida el fallo de una página y vuelve a pedir esa y ninguna más."""
        with self.__cond:
            failure = self.__failures.pop(page, None)
            if failure is None or self.__closed:
                return
            self.__rejections = 0
            self.revision += 1
            if failure.kind == "unreadable":
                self.__sizes.pop(page, None)
                try:
                    os.remove(self.__path(page))
                except OSError:
                    pass
            self.__cond.notify_all()

    def close(self) -> None:
        """Suelta todo y deja que los hilos terminen solos; el último borra la carpeta."""
        with self.__cond:
            if self.__closed:
                return
            self.__closed = True
            self.__wanted_tiles, self.__wanted_pages = [], []
            self.__ready.clear()
            self.__kept.clear()
            self.__edges.clear()
            self.__cond.notify_all()
        if self.__reports is not None:
            self.__reports.put(None)

    # ------------------------------------------------------------------
    # Hilos
    # ------------------------------------------------------------------

    def __run(self, loop) -> None:
        """Cuerpo de cada hilo: el último en salir borra lo que quede en disco."""
        try:
            loop()
        finally:
            with self.__cond:
                self.__alive_threads -= 1
                last = self.__alive_threads == 0
            if last:
                shutil.rmtree(self.__cache_dir, ignore_errors=True)

    def __path(self, page: int) -> str:
        return os.path.join(self.__cache_dir, f"{page:04d}.img")

    # ---- Descarga ----
    def __next_page(self) -> Optional[int]:
        """:return: La siguiente página por bajar, o None. Se llama con el cerrojo cogido."""
        return next((page for page in self.__wanted_pages if page not in self.__sizes
                     and page not in self.__downloading and page not in self.__failures), None)

    def __download_loop(self) -> None:
        while True:
            with self.__cond:
                while not self.__closed and (page := self.__next_page()) is None:
                    self.__cond.wait()
                if self.__closed:
                    return
                self.__downloading.add(page)
            size, failure = self.__obtain(page)
            with self.__cond:
                self.__downloading.discard(page)
                if self.__closed:
                    return
                if size is not None:
                    self.__sizes[page] = size
                    self.__rejections = 0
                else:
                    self.__failures[page] = failure
                self.revision += 1
                self.__cond.notify_all()

    def __obtain(self, page: int) -> Tuple[Optional[Tuple[int, int]], Optional[PageFailure]]:
        """Deja la página en disco. Repite solo los fallos de red, y nunca más allá de su plazo.

        :return: El tamaño de la imagen, o el motivo por el que no se tiene.
        """
        deadline = time.monotonic() + PAGE_DEADLINE_S
        attempt, renewed = 0, False
        while True:
            attempt += 1
            generation = self.__generation
            try:
                self.__store(page, self.__fetch(page, deadline))
                with Image.open(self.__path(page)) as image:
                    return image.size, None
            except _PageError as exc:
                error = exc
            except Exception as exc:
                error = _PageError("unreadable", f"{type(exc).__name__}: {exc}")
            if self.__closed:
                return None, PageFailure("network", attempt)
            if error.kind in ("missing", "rejected") and not renewed and self.__renew(generation):
                renewed = True
                continue
            if (error.kind == "network" and attempt < MAX_ATTEMPTS and self.__pages.fetch is None
                    and time.monotonic() + RETRY_PAUSE_S < deadline):
                time.sleep(RETRY_PAUSE_S)
                continue
            if error.kind == "rejected":
                with self.__cond:
                    self.__rejections += 1
            if attempt > 1 or error.kind != "rejected" or self.__rejections <= MAX_REJECTIONS:
                print(f"No se ha podido cargar la página {page + 1}: {error}")
            return None, PageFailure(error.kind, attempt)

    def __store(self, page: int, data: bytes) -> None:
        with open(self.__path(page), "wb") as file:
            file.write(data)

    def __fetch(self, page: int, deadline: float) -> bytes:
        """:return: Los bytes de la página. Lanza _PageError si el sitio no los da."""
        if self.__pages.fetch is not None:
            return self.__pages.fetch(page)
        if self.__rejections >= MAX_REJECTIONS:
            raise _PageError("rejected", "el sitio está rechazando las descargas")
        expires_at = self.__pages.expires_at
        if expires_at is not None and time.time() > expires_at:
            self.__renew(self.__generation)
        url, started = self.__pages.urls[page], time.monotonic()
        data = b""
        try:
            data = self.__read(url, deadline)
            self.__report(url, True, data, started)
            return data
        except requests.RequestException as exc:
            self.__report(url, False, data, started)
            raise _PageError("network", f"no llega ({type(exc).__name__})") from exc
        except _PageError:
            self.__report(url, False, data, started)
            raise

    def __read(self, url: str, deadline: float) -> bytes:
        """Descarga por trozos, para poder dejarlo al cerrar o al pasarse del plazo."""
        with thread_session().get(url, headers=self.__pages.headers, timeout=HTTP_TIMEOUT_S, stream=True) as response:
            status = response.status_code
            if status in (404, 410):
                raise _PageError("missing", f"HTTP {status}")
            if status in (401, 403, 429):
                raise _PageError("rejected", f"HTTP {status}")
            if status >= 400:
                raise _PageError("network", f"HTTP {status}")
            chunks = []
            for chunk in response.iter_content(65536):
                chunks.append(chunk)
                if self.__closed or time.monotonic() > deadline:
                    raise _PageError("network", "tarda demasiado")
            return b"".join(chunks)

    def __renew(self, generation: int) -> bool:
        """Vuelve a pedir las direcciones del capítulo, por si han caducado.

        :param generation: La de las direcciones que han fallado; si ya hay otras más nuevas, valen.
        :return: Si hay direcciones nuevas con las que probar.
        """
        if self.__pages.renew is None:
            return False
        with self.__renew_lock:
            if self.__generation != generation:
                return True
            now = time.monotonic()
            if self.__closed or (self.__renewed_at is not None and now - self.__renewed_at < RENEW_SPACING_S):
                return False
            self.__renewed_at = now
            try:
                pages = self.__pages.renew()
            except Exception as exc:
                print(f"No se han podido renovar las páginas del capítulo: {exc}")
                return False
            if pages is None or len(pages.urls) != self.total:
                return False
            self.__pages = pages
            self.__generation += 1
            return True

    def __report(self, url: str, success: bool, data: bytes, started: float) -> None:
        if self.__reports is not None:
            self.__reports.put(PageReport(url, success, False, len(data), int((time.monotonic() - started) * 1000)))

    @staticmethod
    def __report_loop(report, reports: "queue.Queue[Optional[PageReport]]") -> None:
        """Cuenta al sitio cómo fue cada descarga, sin frenar a nadie ni insistir."""
        while (item := reports.get()) is not None:
            try:
                report(item)
            except Exception as exc:
                print(f"No se ha podido avisar del resultado de una página: {exc}")

    # ---- Decodificación ----
    def __next_tiles(self) -> List[TileKey]:
        """:return: Los mosaicos más urgentes de una misma página ya bajada, para decodificarla una vez."""
        done = {tile for tile, _ in self.__ready}
        for tile in self.__wanted_tiles:
            if tile[0] in self.__sizes and tile[0] not in self.__failures and tile not in self.__decoding and tile not in done:
                return [other for other in self.__wanted_tiles
                        if other[:3] == tile[:3] and other not in self.__decoding and other not in done]
        return []

    def __next_edges(self) -> Optional[int]:
        """:return: Una página bajada cuyos bordes faltan por mirar, si se buscan dibujos partidos."""
        if not self.__find_seams:
            return None
        return next((page for page in self.__wanted_pages if page in self.__sizes and page not in self.__edges
                     and page not in self.__edging and page not in self.__failures), None)

    def __decode_loop(self) -> None:
        while True:
            with self.__cond:
                page = None
                while not self.__closed:
                    tiles = self.__next_tiles()
                    page = tiles[0][0] if tiles else self.__next_edges()
                    if page is not None:
                        break
                    self.__cond.wait()
                if self.__closed:
                    return
                self.__decoding.update(tiles)
                self.__edging.add(page)
                size = self.__sizes[page]
            target = tiles[0][1:3] if tiles else size
            big = max(size[0] * size[1], target[0] * target[1]) > BIG_PAGE_PIXELS
            try:
                if big:
                    with self.__big_page_lock:
                        self.__process(page, tiles, target, size)
                else:
                    self.__process(page, tiles, target, size)
            except Exception as exc:
                print(f"No se ha podido leer la página {page + 1}: {type(exc).__name__}: {exc}")
                with self.__cond:
                    if not self.__closed:
                        self.__failures[page] = PageFailure("unreadable")
                        self.revision += 1
            finally:
                with self.__cond:
                    self.__edging.discard(page)
                    # Los entregados siguen en curso hasta que la interfaz los recoge.
                    delivered = {tile for tile, _ in self.__ready}
                    self.__decoding.difference_update(tile for tile in tiles if tile not in delivered)

    def __process(self, page: int, tiles: List[TileKey], target: Tuple[int, int], size: Tuple[int, int]) -> None:
        """Decodifica una página, mira sus bordes si faltan y entrega los mosaicos que se sigan queriendo."""
        image = self.__decode(page, target, size)
        self.__note_edges(page, image)
        width, height = target
        scale_y = image.height / height
        resample = Image.LANCZOS if image.width > width else Image.BICUBIC
        for tile in tiles:
            with self.__cond:
                if self.__closed:
                    return
                if tile not in self.__wanted_tiles:
                    continue
            top, bottom = tile[3] * TILE_H, min(height, (tile[3] + 1) * TILE_H)
            # Con box= el filtro mira los píxeles de fuera del trozo: los mosaicos no dejan junta.
            piece = image.resize((width, bottom - top), resample, box=(0, top * scale_y, image.width, bottom * scale_y))
            if piece.mode == "RGBX":
                piece = piece.convert("RGB")
            with self.__cond:
                while len(self.__ready) >= MAX_READY_TILES and not self.__closed:
                    self.__cond.wait()
                if self.__closed:
                    return
                self.__ready.append((tile, piece))

    def __decode(self, page: int, target: Tuple[int, int], size: Tuple[int, int]) -> Image.Image:
        """:return: La página entera en RGB, RGBX o gris, a su tamaño o reducida si el formato lo permite."""
        with self.__cond:
            kept = self.__kept.get(page)
        if kept is not None:
            return kept
        with open(self.__path(page), "rb") as file:
            opened = Image.open(file)
            image = self.__decode_webp(opened) or self.__decode_any(opened, target)
        if image.size == size and size[0] * size[1] <= BIG_PAGE_PIXELS:
            with self.__cond:
                if self.__keep_pages and not self.__closed:
                    self.__kept[page] = image
                    while len(self.__kept) > KEPT_PAGES:
                        self.__kept.popitem(last=False)
        return image

    @staticmethod
    def __decode_webp(opened: Image.Image) -> Optional[Image.Image]:
        """Decodifica un WebP grande soltando el decodificador antes de construir la imagen.

        load() de Pillow retiene a la vez dos lienzos y los bytes: 149 MB con una tira de
        800 × 12 000. Usa atributos privados, así que si faltan se deja a load().
        :return: La imagen, o None si no es un caso para esto.
        """
        if opened.format != "WEBP" or opened.mode != "RGB" or opened.width * opened.height <= BIG_PAGE_PIXELS // 2:
            return None
        decoder = getattr(opened, "_decoder", None)
        if not hasattr(decoder, "get_next") or getattr(opened, "rawmode", None) != "RGBX":
            return None
        frame = decoder.get_next()
        if frame is None or len(frame[0]) != opened.width * opened.height * 4:
            raise ValueError("WebP incompleto")
        opened._decoder = decoder = None
        return Image.frombuffer("RGBX", opened.size, frame[0], "raw", "RGBX", 0, 1)

    @staticmethod
    def __decode_any(image: Image.Image, target: Tuple[int, int]) -> Image.Image:
        """Decodifica cualquier formato y lo deja sin transparencia, sobre blanco."""
        # En JPEG, la propia librería reduce a la mitad o a la cuarta parte mientras decodifica. Si se
        # queda casi en el tamaño final, la segunda reducción ablanda el dibujo: de ahí el margen.
        image.draft("RGB", (round(target[0] * DRAFT_MARGIN), round(target[1] * DRAFT_MARGIN)))
        image.load()
        if image.mode in ("RGBA", "LA", "PA", "P"):
            image = image.convert("RGBA")
            flat = Image.new("RGB", image.size, "white")
            flat.paste(image, mask=image.getchannel("A"))
            return flat
        if image.mode not in ("RGB", "L"):
            return image.convert("RGB")
        # La imagen abierta guarda además una copia de sus píxeles: quedarse solo con la decodificada.
        return image._new(image.im) if hasattr(image, "_new") else image.copy()

    def __note_edges(self, page: int, image: Image.Image) -> None:
        """Apunta los bordes de una página y los compara con los de sus vecinas."""
        with self.__cond:
            if page in self.__edges or self.__closed:
                return
        edges = _edge_profile(image, True), _edge_profile(image, False)
        with self.__cond:
            if self.__closed:
                return
            self.__edges[page] = edges
            for first in (page - 1, page):
                if (first in self.__edges and first + 1 in self.__edges and self.__similar_height(first)
                        and edges_match(self.__edges[first][0], self.__edges[first + 1][1])):
                    self.__seams.add(first)
                    self.revision += 1

    def __similar_height(self, first: int) -> bool:
        """:return: Si la página y la siguiente son verticales y miden casi lo mismo de alto."""
        (width_a, height_a), (width_b, height_b) = self.__sizes[first], self.__sizes[first + 1]
        ratio = max(height_a, height_b) / min(height_a, height_b)
        return width_a <= height_a and width_b <= height_b and ratio <= SEAM_MAX_HEIGHT_RATIO
