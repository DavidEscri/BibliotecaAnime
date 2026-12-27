"""
Hilos y recolector de basura sin que la ventana se quede congelada.

Un widget con imagen queda en un ciclo de referencias al destruirse, y su imagen la libera el
recolector en el hilo en el que le toque actuar. Fuera del de Tk tiene que esperar a que Tk la
atienda, y si Tk está esperando a ese hilo se bloquean los dos para siempre. Por eso el
recolector solo actúa en el hilo de Tk.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "utils"
__module__ = "threads.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import gc
import threading
import tkinter
from typing import Any, Callable, Optional

#: Cada cuánto se mira si hay que recoger. Corto, para que haya poco que recoger cada vez.
_COLLECT_EVERY_MS = 200


def collect_only_on_tk(window: tkinter.Misc) -> None:
    """Quita al recolector de basura de los demás hilos y lo deja en el de Tk mientras viva la ventana.

    Recoge con los mismos umbrales que Python. Hay que llamarla antes de lanzar ningún hilo.
    """
    gc.disable()

    def _collect() -> None:
        due = [generation for generation, (count, threshold) in enumerate(zip(gc.get_count(), gc.get_threshold())) if count > threshold]
        if due:
            gc.collect(due[-1])
        window.after(_COLLECT_EVERY_MS, _collect)

    _collect()


def start_thread(target: Callable[..., None], *args: Any, daemon: bool = True, name: Optional[str] = None) -> threading.Thread:
    """Lanza un hilo y vuelve en cuanto ha arrancado.

    :param target: Lo que ejecuta, con esos argumentos.
    :param daemon: False para lo que no puede quedarse a medias al cerrar la aplicación.
    :return: El hilo, ya en marcha.
    """
    thread = threading.Thread(target=target, args=args, daemon=daemon, name=name)
    thread.start()
    return thread
