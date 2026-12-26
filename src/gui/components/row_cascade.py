__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "row_cascade.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""La lista de filas de una vista en cascada, con solo las que hacen falta construidas.

Windows da a cada proceso 10 000 ventanas, y una biblioteca puede tener cientos de
obras. La lista mide desde el principio lo que medirían todas, así que la barra de
desplazamiento no cambia, pero cada fila se construye al acercarse a lo que se ve y
se destruye al alejarse.

Las que ya se ven se construyen en el acto, antes de que Tk pinte; las de alrededor,
de una en una y en los ratos libres.
"""

import tkinter

from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

from gui.components.anime_row import AnimeRow
from gui.theme import Theme

#: Filas que se adelantan por encima y por debajo de lo que se ve.
_MARGIN = 5
#: Cuánto se puede alejar una fila antes de destruirla. Más que el margen, para no rehacer la misma al ir y venir.
_KEEP = 12
#: Filas que se destruyen de una vez, y cuántas lejanas se toleran antes de que destruirlas pase por delante de todo.
_DROP_AT_ONCE = 6
_MAX_FAR = 30
#: Milisegundos entre dos filas adelantadas: deja sitio a la rueda y al ratón.
_STEP_MS = 8


class RowCascade(ctk.CTkFrame):
    """El marco donde van las filas. Todas miden lo mismo, y la última no lleva separador."""

    def __init__(self, parent, page: ctk.CTkScrollableFrame):
        """
        :param page: Lo que se desplaza, con la lista dentro.
        """
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__page = page
        self.__view: tkinter.Canvas = page._parent_canvas
        self.__build: Optional[Callable[[int], AnimeRow]] = None
        self.__count = 0
        #: Alto en píxeles de una fila con su separador, y de la lista entera.
        self.__slot = 1
        self.__total = 0
        self.__rows: Dict[int, AnimeRow] = {}
        #: Las que se ven, según la última vez que se miró.
        self.__shown: Optional[Tuple[int, int]] = None
        #: Las primeras no se destruyen: a una vista se entra siempre por arriba.
        self.__first_screen = 0
        self.__job: Optional[str] = None
        self.__refit_job: Optional[str] = None
        # Una etiqueta propia: quitar un bind() de un widget que no es nuestro se llevaría también los suyos.
        self.__tag = f"RowCascade{id(self)}"
        self.__command = self.__view.register(self.__on_page_moved)
        for widget in (self.__page, self.__view):
            widget.bindtags((*widget.bindtags(), self.__tag))
        self.tk.call("bind", self.__tag, "<Configure>", self.__command)

    def destroy(self) -> None:
        """Destruye la lista y se desconecta de la página, que vive toda la sesión."""
        self.__cancel_job()
        if self.__refit_job is not None:
            self.after_cancel(self.__refit_job)
        try:
            self.tk.call("bind", self.__tag, "<Configure>", "")
            for widget in (self.__page, self.__view):
                widget.bindtags(tuple(tag for tag in widget.bindtags() if tag != self.__tag))
            self.__view.deletecommand(self.__command)
        except tkinter.TclError:
            # La ventana se está cerrando y ya no queda nada de lo que desconectarse.
            pass
        self.__rows, self.__build, self.__count = {}, None, 0
        super().destroy()

    # ------------------------------------------------------------------
    # Contenido
    # ------------------------------------------------------------------
    @property
    def rows(self) -> Dict[int, AnimeRow]:
        """:return: Las filas construidas, por su posición en la lista."""
        return self.__rows

    def clear(self) -> None:
        """Destruye todo lo que hay en la lista, sean filas o no."""
        self.__cancel_job()
        self.__rows, self.__build, self.__count, self.__shown = {}, None, 0, None
        for widget in self.winfo_children():
            widget.destroy()

    def show(self, count: int, build: Callable[[int], AnimeRow]) -> None:
        """Pone una lista nueva en lugar de la que hubiera.

        :param count: Cuántas filas tiene.
        :param build: Crea la fila de una posición, sin colocarla. Se la puede llamar más
            de una vez para la misma, así que tiene que mirar los datos de ese momento.
        """
        self.clear()
        self.__count, self.__build, self.__total = count, build, 0
        if count:
            self.__ensure(0)
            self.__measure()
        self.show_visible(from_top=self.__scroll_back())

    def show_visible(self, from_top: bool = False) -> None:
        """Construye ya lo que se ve. Hace falta al enseñar la lista; al desplazarla se hace solo.

        :param from_top: La página va a verse desde arriba, aunque todavía no se haya movido.
        """
        if not self.__count:
            return
        first, last = self.__visible_range(from_top)
        self.__first_screen = max(self.__first_screen, self.__view.winfo_height() // self.__slot + 1)
        self.__shown = (first, last)
        for index in range(first, last + 1):
            self.__ensure(index)
        self.__schedule()

    # ------------------------------------------------------------------
    # Medidas, en píxeles
    # ------------------------------------------------------------------
    def __measure(self) -> None:
        """Toma el alto de una fila y pide el de todas."""
        row = self.__rows[0]
        self.__slot = row.slot_height
        self.__total = self.__slot * self.__count - row.separator_height
        # Va entre su escala porque lo que se suma son píxeles.
        self.configure(height=self.__total / self._get_widget_scaling())

    def __scroll_back(self) -> bool:
        """Sube la página si lo que se veía ya no existe, porque la lista se ha acortado.

        Tk no recoloca una página que se ha quedado entera por encima de lo que se ve:
        se quedaría en blanco.

        :return: True si la ha subido.
        """
        if not self.winfo_viewable() or self.__view.winfo_rooty() - self.winfo_rooty() < max(1, self.__total):
            return False
        self.__view.yview_moveto(0)
        return True

    def __visible_range(self, from_top: bool = False) -> Tuple[int, int]:
        """:return: Primera y última fila que se ven; la última es menor si no se ve ninguna."""
        height = self.__view.winfo_height()
        # Una lista que todavía no está en pantalla va a salir desde arriba.
        top = 0 if from_top or not self.winfo_viewable() else self.__view.winfo_rooty() - self.winfo_rooty()
        # Si se acaba de acortar, Tk todavía no ha subido la página.
        top = min(top, max(0, self.__total - height))
        return max(0, top // self.__slot), min(self.__count - 1, (top + height - 1) // self.__slot)

    # ------------------------------------------------------------------
    # Construir y destruir
    # ------------------------------------------------------------------
    def __ensure(self, index: int) -> None:
        """Construye una fila en su sitio, si no lo está."""
        if index in self.__rows:
            return
        row = self.__build(index)
        self.__rows[index] = row
        self.__place(index, row)

    def __place(self, index: int, row: AnimeRow) -> None:
        row.place(x=0, y=index * self.__slot / self._get_widget_scaling(), relwidth=1)

    def __on_page_moved(self) -> None:
        """La página se ha movido o ha cambiado de tamaño, sea cual sea la vista que se ve."""
        if not self.__count or not self.winfo_viewable():
            return
        shown = self.__visible_range()
        if shown == self.__shown:
            return
        self.__shown = shown
        for index in range(shown[0], shown[1] + 1):
            self.__ensure(index)
        self.__schedule()

    def __schedule(self) -> None:
        if self.__job is None:
            self.__job = self.after(_STEP_MS, self.__work_ahead)

    def __cancel_job(self) -> None:
        if self.__job is not None:
            self.after_cancel(self.__job)
            self.__job = None

    def __work_ahead(self) -> None:
        """Adelanta una fila de las de alrededor o, si no falta ninguna, destruye unas pocas de las lejanas."""
        self.__job = None
        if not self.__count or not self.winfo_viewable():
            return
        first, last = self.__visible_range()
        far = [index for index in self.__rows
               if index >= self.__first_screen and not first - _KEEP <= index <= last + _KEEP]
        if len(far) > _MAX_FAR:
            self.__drop(far)
        for distance in range(1, _MARGIN + 1):
            for index in (last + distance, first - distance):
                if 0 <= index < self.__count and index not in self.__rows:
                    self.__ensure(index)
                    self.__schedule()
                    return
        if far:
            self.__drop(far)
            self.__schedule()

    def __drop(self, far: List[int]) -> None:
        for index in far[:_DROP_AT_ONCE]:
            row = self.__rows.pop(index, None)
            if row is not None:
                row.destroy()

    # ------------------------------------------------------------------
    # Escala
    # ------------------------------------------------------------------
    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        # Después de que se enteren las filas, que es cuando ya miden lo nuevo. No vale
        # after_idle(): CustomTkinter atiende lo pendiente mientras los va avisando.
        if self.__refit_job is None:
            self.__refit_job = self.after(0, self.__refit)

    def __refit(self) -> None:
        self.__refit_job = None
        if not self.__count:
            return
        self.__measure()
        for index, row in self.__rows.items():
            row.refit()
            self.__place(index, row)
        self.show_visible()
