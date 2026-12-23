__author__ = "Jose David Escribano Orts"
__subsystem__ = "utils.buttons"
__module__ = "utilsButtons.py"
__version__ = "0.6"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Lo que las vistas comparten y no es un componente de gui/components/.

Quedan tres piezas, ninguna un botón pese al nombre del módulo:
filter_items_by_title(), el filtro local por título; SavedSearch, el buscador de
una pestaña, que lo usa y suma encima lo que encuentren los proveedores; y
SidebarButton, que solo describe un destino de la barra lateral.
"""

import difflib
from typing import Any, Callable, List, Sequence, Tuple

import customtkinter as ctk

from APIs.common.provider_base import ProviderRegistry

#: Parecido mínimo para dar por buena una coincidencia que no es subcadena
#: (tolera erratas tipo "dandandan" → "Dandadan"); alto a propósito para no
#: devolver obras que no vienen a cuento.
TITLE_SEARCH_THRESHOLD = 0.8


def filter_items_by_title(items: Sequence[Any], query: str) -> List[Any]:
    """Filtra obras ya guardadas por su título, sin red y sin mirar el proveedor.

    Compara sobre el título normalizado; coincide si la consulta aparece
    dentro del título (así "One Piece" también encuentra "One Piece Film:
    Red") o si el parecido supera el umbral, para tolerar erratas.

    :param items: Obras con ``title`` y ``alt_titles``, ya filtradas por estado.
    :param query: Texto tal cual lo escribió el usuario; vacío devuelve todo.
    :return: Las que coinciden por cualquiera de sus títulos, en el mismo orden en que llegaron.
    """
    normalized_query = ProviderRegistry.normalize_title(query)
    if not normalized_query:
        return list(items)

    def _matches(title: str) -> bool:
        normalized_title = ProviderRegistry.normalize_title(title)
        return (normalized_query in normalized_title
                or difflib.SequenceMatcher(None, normalized_query, normalized_title).ratio() >= TITLE_SEARCH_THRESHOLD)

    return [item for item in items if any(_matches(title) for title in (item.title, *item.alt_titles))]


class SavedSearch:
    """Buscador de una pestaña de la biblioteca: local al instante, web al llegar.

    La búsqueda local compara títulos ya guardados: es instantánea, funciona
    sin conexión y no depende del proveedor seleccionado. La web pregunta a los
    proveedores y encuentra lo que un título guardado no puede saber, como que
    "Solo Leveling" es "Ore dake Level Up na Ken". Lo local se pinta antes de
    salir a la red; lo de la web se suma después sin quitar nunca resultados.
    """

    def __init__(self, search_online: Callable[[str, Sequence[Any], Callable[[List[str]], None]], None],
                 get_items: Callable[[], List[Any]],
                 display_items: Callable[[List[Any]], None],
                 is_still_visible: Callable[[], bool]):
        """
        :param search_online: Busca en la red cuáles de unas obras responden a un
            texto, sin bloquear, y devuelve sus ``key`` en el hilo de Tk.
        :param get_items: Devuelve las obras de esta pestaña, ya por estado.
        :param display_items: Repinta la pestaña con la lista que se le pase.
        :param is_still_visible: Si la pestaña sigue en pantalla; evita que una
            búsqueda lenta repinte encima de la vista a la que ya se cambió.
        """
        self.__search_online = search_online
        self.__get_items = get_items
        self.__display_items = display_items
        self.__is_still_visible = is_still_visible
        self.__generation = 0

    def search(self, search_text: str) -> None:
        """Muestra al instante las coincidencias locales y suma en segundo plano las de la web.

        :param search_text: Texto de búsqueda escrito por el usuario.
        """
        items = self.__get_items()
        local_matches = filter_items_by_title(items, search_text)
        self.__display_items(local_matches)

        self.__generation += 1
        generation = self.__generation
        if not ProviderRegistry.normalize_title(search_text):
            return                      # sin texto ya se muestra todo: nada que buscar

        def _merge(found_keys: List[str]):
            if generation != self.__generation or not self.__is_still_visible():
                return
            items_by_key = {item.key: item for item in items}
            known = {item.key for item in local_matches}
            extra = [items_by_key[key] for key in found_keys if key not in known]
            if not extra:
                return                  # la web no ha aportado nada nuevo
            print(f"La búsqueda en el proveedor añade {len(extra)} resultado(s) que el título guardado no encontraba")
            self.__display_items(local_matches + extra)

        self.__search_online(search_text, items, _merge)


class SidebarButton:
    """Descriptor de un destino de la barra lateral. No es un widget.

    Solo guarda qué hay que pintar (etiqueta, icono, comando); quien lo pinta es
    gui.components.sidebar.Sidebar.
    """

    def __init__(self, text: str, command: Callable[[], None],
                 icon: Callable[[Tuple[int, int]], ctk.CTkImage]):
        """
        :param text: Etiqueta que la barra lateral muestra para este destino.
        :param command: Qué se ejecuta al pulsarlo.
        :param icon: Construye el icono al tamaño pedido. No se cachea a propósito: la
            barra pide dos tamaños distintos y un CTkImage solo admite uno.
        """
        self.sidebar_text: str = text
        self.sidebar_command: Callable[[], None] = command
        self.sidebar_icon: Callable[[Tuple[int, int]], ctk.CTkImage] = icon

    def show_frame(self):
        """Pinta esta vista en el frame de contenido; cada subclase debe implementarlo."""
        raise NotImplementedError("Subclasses must implement this method")
