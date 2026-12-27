__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "animation.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Animaciones cortas de la interfaz.

Tk no trae ninguna: aquí se cambia un valor unas 60 veces por segundo, en el hilo de la
interfaz, y quien anima redibuja solo lo suyo. Hay un único bucle para todas, que se para
cuando no queda ninguna.
"""

import tkinter

from dataclasses import dataclass
from time import perf_counter
from typing import Callable, Dict, Optional, Tuple

#: Lo que dura cada una, en milisegundos.
HOVER_MS = 140
SWITCH_MS = 160
SLIDE_MS = 200
BAR_MS = 380
FADE_MS = 220
ZOOM_MS = 180
THEME_MS = 260
CROSS_MS = 280
#: Entre un interruptor y el siguiente al mover varios de golpe, y lo que tarda como mucho en empezar el último.
CASCADE_MS = 22
CASCADE_MAX_MS = 300

#: Espera entre fotogramas. El reloj de Windows la sube hasta completar 15,6 ms; pidiéndole 16 se saltaría uno de cada pocos.
_FRAME_WAIT_MS = 5
#: En un equipo modesto se espera más, la mitad de lo que cueste cada uno: salen menos, y queda sitio para lo demás.
_MAX_WAIT_MS = 40

#: Recibe cuánto se lleva recorrido, de 0 a 1.
Step = Callable[[float], None]


@dataclass
class _Motion:
    """Una animación en marcha. Los tiempos van en segundos."""

    delay: float
    duration: float
    step: Step
    #: Cuándo empieza. Se sabe en su primer fotograma: lo que Tk tarde en pintar lo demás no se le descuenta.
    start: Optional[float] = None


class Animator:
    """El bucle y lo que se está moviendo. Solo se usa desde el hilo de la interfaz."""

    def __init__(self):
        self.__motions: Dict[Tuple[tkinter.Misc, str], _Motion] = {}
        self.__is_ticking = False

    def run(self, widget: tkinter.Misc, name: str, duration_ms: float, step: Step, delay_ms: float = 0) -> None:
        """Anima algo de un widget. Si eso mismo ya se estaba moviendo, lo sustituye.

        La última llamada a ``step`` es siempre con 1.0, salvo que el widget se destruya
        antes, y ninguna es con 0. Si no se ve, es la única, y llega antes de volver.

        :param name: Qué se mueve, para distinguirlo de lo demás que se mueva en ese widget.
        :param delay_ms: Lo que espera antes de empezar. Hasta entonces no llama a ``step``.
        """
        self.cancel(widget, name)
        if not widget.winfo_viewable():
            step(1.0)
            return
        self.__motions[(widget, name)] = _Motion(delay_ms / 1000, duration_ms / 1000, step)
        if not self.__is_ticking:
            self.__is_ticking = True
            # Si el mismo clic cambia de vista, primero se pinta la vista.
            tkinter._get_default_root().after_idle(self.__schedule, _FRAME_WAIT_MS)

    def cancel(self, widget: tkinter.Misc, name: str) -> None:
        """Deja de mover algo, tal como esté."""
        self.__motions.pop((widget, name), None)

    def __schedule(self, wait_ms: int) -> None:
        # En la ventana, y no en el widget: si se destruyera, se llevaría el bucle de todos.
        tkinter._get_default_root().after(wait_ms, self.__tick)

    def __on_drawn(self, start: float) -> None:
        """Tk ya ha pintado el fotograma, que se empezó a calcular en ese momento: pide el siguiente."""
        cost = (perf_counter() - start) * 1000
        self.__schedule(min(_MAX_WAIT_MS, max(_FRAME_WAIT_MS, round(cost / 2))))

    def __tick(self) -> None:
        now = perf_counter()
        for key, motion in list(self.__motions.items()):
            if motion.start is None:
                motion.start = now + motion.delay
            # Con lo recorrido a 0 no hay nada que mover todavía. Y un paso puede haber parado o sustituido a otro de esta misma vuelta.
            if self.__motions.get(key) is motion and now > motion.start:
                self.__advance(key, motion, min(1.0, (now - motion.start) / motion.duration))
        self.__is_ticking = bool(self.__motions)
        if self.__is_ticking:
            # Tk pinta cuando no tiene otra cosa que hacer, y lo hace por orden: esto va detrás de lo que acaba de cambiar.
            tkinter._get_default_root().after_idle(self.__on_drawn, now)

    def __advance(self, key: Tuple[tkinter.Misc, str], motion: _Motion, elapsed: float) -> None:
        widget, name = key
        if elapsed >= 1 or not widget.winfo_exists():
            del self.__motions[key]
        if not widget.winfo_exists():
            return
        try:
            # Empieza deprisa y acaba despacio.
            motion.step(1 - (1 - elapsed) ** 3)
        except Exception as exc:
            # Un fallo aquí no puede parar a los demás.
            self.cancel(widget, name)
            print(f"No se pudo animar {name!r} de {widget}: {exc}")


#: El de toda la aplicación.
animator = Animator()


def cascade_delay(position: int, total: int) -> float:
    """:return: Lo que espera, en ms, el elemento de una posición cuando se mueven varios seguidos."""
    return position * min(CASCADE_MS, CASCADE_MAX_MS / max(1, total))


def mix(start: str, end: str, t: float) -> str:
    """:return: El color que hay a una fracción del camino entre dos, en hexadecimal. Si son el mismo, valen también los nombres de Tk."""
    if start == end:
        return start
    channels = ((int(start[i:i + 2], 16), int(end[i:i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(a + (b - a) * t):02x}" for a, b in channels)
