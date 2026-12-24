"""
Lanzar hilos desde el de Tk sin que se bloqueen el uno al otro.

Un widget con imagen queda en un ciclo de referencias al destruirse, y su imagen la libera
el recolector de basura en el hilo en el que le toque actuar. Si es uno que está arrancando,
la imagen llama a Tk y espera a que la atienda, mientras el hilo de Tk espera a que ese hilo
arranque: la aplicación se queda congelada para siempre.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "utils"
__module__ = "threads.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import gc
import threading
from typing import Any, Callable, Optional


def start_thread(target: Callable[..., None], *args: Any, daemon: bool = True, name: Optional[str] = None) -> threading.Thread:
    """Lanza un hilo y vuelve en cuanto ha arrancado. Mientras arranca, el recolector no actúa.

    :param target: Lo que ejecuta, con esos argumentos.
    :param daemon: False para lo que no puede quedarse a medias al cerrar la aplicación.
    :return: El hilo, ya en marcha.
    """
    thread = threading.Thread(target=target, args=args, daemon=daemon, name=name)
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        thread.start()
    finally:
        if was_enabled:
            gc.enable()
    return thread
