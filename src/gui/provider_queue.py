__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "provider_queue.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Cola de peticiones en segundo plano, con un hilo por proveedor y memoria de lo ya pedido.

Dentro de un sitio las peticiones van de una en una, y un sitio lento no retrasa a
los demás. No sabe qué se pide ni qué se hace con la respuesta: eso lo ponen
``fetch`` y ``apply``.
"""

import threading
import time

from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Deque, Dict, Generic, Hashable, Iterable, List, Optional, Set, Tuple, TypeVar
from utils.threads import start_thread

Result = TypeVar("Result")


@dataclass(frozen=True)
class ProviderTask:
    """Algo que pedir a un proveedor. ``key`` lo identifica en toda la cola."""

    provider_id: Enum
    key: Hashable


class ProviderQueue(Generic[Result]):
    """Reparte tareas entre un hilo por proveedor, y recuerda la sesión.

    El estado compartido va bajo ``__lock``. ``fetch`` corre en el hilo del
    proveedor y ``apply``, en el de Tk.
    """

    #: Segundos durante los que algo ya pedido no se vuelve a pedir.
    FRESH_FOR_S: float = 30 * 60
    #: Fallos seguidos con los que un proveedor se da por caído hasta ``FRESH_FOR_S``.
    PROVIDER_FAILURES_LIMIT: int = 2

    def __init__(self, main_window, fetch: Callable[[ProviderTask], Optional[Result]],
                 apply: Callable[[ProviderTask, Result], None]):
        """Crea la cola, sin lanzar nada todavía.

        :param main_window: Ventana principal; se usa para volver al hilo de Tk.
        :param fetch: Hace la petición. Devuelve None si no ha traído nada que valga.
        :param apply: Recibe en el hilo de Tk lo que haya traído ``fetch``.
        """
        self.__main_window = main_window
        self.__fetch = fetch
        self.__apply = apply

        self.__lock = threading.Lock()
        self.__queues: Dict[Enum, Deque[Hashable]] = {}
        self.__workers: Set[Enum] = set()
        self.__in_flight: Set[Hashable] = set()
        self.__checked_at: Dict[Hashable, float] = {}
        self.__failures: Dict[Enum, int] = {}
        self.__down_until: Dict[Enum, float] = {}
        #: Último resultado de cada tarea: (proveedor, resultado, cuándo).
        self.__results: Dict[Hashable, Tuple[Enum, Result, float]] = {}

    def add(self, tasks: Iterable[ProviderTask], urgent: bool = False) -> None:
        """Encola lo que no se haya pedido hace poco y vuelve en el acto.

        Se salta lo que ya está en curso y lo de un proveedor dado por caído.

        :param tasks: Tareas, en el orden en que interesan.
        :param urgent: Las pone delante de la cola, en el orden dado: es lo que la
            vista tiene en pantalla.
        """
        pending = list(tasks)
        if urgent:
            pending.reverse()
        now = time.monotonic()
        providers_to_start: List[Enum] = []
        with self.__lock:
            for task in pending:
                provider_id, key = task.provider_id, task.key
                if self.__down_until.get(provider_id, 0.0) > now:
                    continue
                if key in self.__in_flight or self.__is_fresh(key, now):
                    continue
                queue = self.__queues.setdefault(provider_id, deque())
                if key in queue:
                    if not urgent:
                        continue
                    queue.remove(key)
                if urgent:
                    queue.appendleft(key)
                else:
                    queue.append(key)
                if provider_id not in self.__workers:
                    self.__workers.add(provider_id)
                    providers_to_start.append(provider_id)

        for provider_id in providers_to_start:
            start_thread(self.__work, provider_id)

    def forget_failures(self) -> None:
        """Vuelve a admitir a los proveedores dados por caídos: se sabe que la conexión ha vuelto, o se quiere probar."""
        with self.__lock:
            self.__down_until.clear()
            self.__failures.clear()

    def result(self, task: ProviderTask) -> Optional[Result]:
        """:return: Lo último que trajo esa tarea si es de ese proveedor y sigue fresco, o None. No es una copia."""
        with self.__lock:
            entry = self.__results.get(task.key)
        if entry is None:
            return None
        provider_id, result, fetched_at = entry
        if provider_id != task.provider_id or time.monotonic() - fetched_at > self.FRESH_FOR_S:
            return None
        return result

    # ------------------------------------------------------------------
    # Hilo de cada proveedor
    # ------------------------------------------------------------------
    def __is_fresh(self, key: Hashable, now: float) -> bool:
        """:return: ``True`` si se pidió hace menos de ``FRESH_FOR_S``. Requiere el lock."""
        checked_at = self.__checked_at.get(key)
        return checked_at is not None and now - checked_at < self.FRESH_FOR_S

    def __work(self, provider_id: Enum) -> None:
        """Vacía la cola de un proveedor, una petición detrás de otra, y termina.

        :param provider_id: Proveedor del que se encarga este hilo.
        """
        while True:
            with self.__lock:
                queue = self.__queues.get(provider_id)
                if not queue or self.__down_until.get(provider_id, 0.0) > time.monotonic():
                    if queue:
                        queue.clear()
                    self.__workers.discard(provider_id)
                    return
                task = ProviderTask(provider_id, queue.popleft())
                self.__in_flight.add(task.key)

            result = self.__fetch(task)

            with self.__lock:
                now = time.monotonic()
                self.__in_flight.discard(task.key)
                self.__checked_at[task.key] = now
                if result is not None:
                    self.__failures[provider_id] = 0
                    self.__results[task.key] = (provider_id, result, now)
                else:
                    self.__failures[provider_id] = self.__failures.get(provider_id, 0) + 1
                    if self.__failures[provider_id] >= self.PROVIDER_FAILURES_LIMIT:
                        self.__down_until[provider_id] = now + self.FRESH_FOR_S
                        print(f"[{provider_id.value}] no responde: se deja de refrescar "
                              f"su biblioteca durante {int(self.FRESH_FOR_S // 60)} min")

            if result is None:
                continue
            try:
                self.__main_window.after(0, self.__apply, task, result)
            except RuntimeError:
                # La ventana ya se cerró y Tk no admite más trabajo.
                return
