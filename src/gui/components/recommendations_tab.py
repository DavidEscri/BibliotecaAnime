__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "recommendations_tab.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Te puede interesar»: por qué se recomienda, cuatro carátulas y el botón para ver otras cuatro.

Lleva la cuenta de lo que ya ha visto, de las páginas y de las respuestas que llegan
tarde. Qué se busca, qué se aparta y qué hace un clic lo pone la ficha, que es quien
sabe de proveedores y de la biblioteca.
"""

from collections import Counter
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.components.status_pill import StatusPill
from gui.media_source import CatalogItem
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme
from utils.threads import start_thread

#: Cuántas se enseñan a la vez y a qué tamaño.
RECOMMENDATIONS_SHOWN = 4
RECOMMENDATION_POSTER = Metrics.GRID5_POSTER
#: Separación entre la explicación, las carátulas y el botón de abajo.
RECOMMENDATIONS_GAP = 12
#: Fila de las carátulas en el cuerpo de la pestaña.
GRID_ROW = 1
#: Lo que la fila de las carátulas conserva su alto al repintarse; Tk recoloca en unos 15 ms.
KEEP_HEIGHT_MS = 200


class Exclusion(Enum):
    """Por qué no se recomienda algo que ha salido en la búsqueda. El valor es cómo se cuenta."""
    FINISHED = "que ya has terminado"
    SAME_SERIES = "de esta misma franquicia"


class RecommendationsTab:
    """El contenido de la pestaña. No es un widget: lo pone todo en el cuerpo que recibe.

    La búsqueda se pide al construirla, que es al abrir la pestaña.
    """

    def __init__(self, body: ctk.CTkFrame, genres: Sequence[str], noun: str, provider_name: str,
                 search: Callable[[int], Tuple[Optional[List[Any]], int]],
                 judge: Callable[[List[Any]], List[Tuple[CatalogItem, Optional[Exclusion]]]],
                 find_cover: Callable[[CatalogItem], Optional[str]],
                 load_covers: Callable[[List[CatalogItem], Callable[[str, Image.Image], None]], None],
                 on_open: Callable[[CatalogItem], None],
                 media: MediaType = MediaType.ANIME, status_texts: Optional[Dict[LibraryStatus, str]] = None,
                 accent: Accent = ANIME_ACCENT):
        """
        :param body: Cuerpo de la pestaña.
        :param genres: Nombres de los géneros por los que se busca.
        :param noun: Qué se recomienda, en plural: «animes».
        :param provider_name: Dónde se busca, para decirlo si no contesta.
        :param search: Trae una página de resultados y cuántas hay; None en vez de la lista
            si no se ha podido buscar. Se llama en un hilo.
        :param judge: Prepara una página en el hilo de Tk, sin la propia obra: cada
            resultado, con su estado en la biblioteca y con el motivo si se aparta.
        :param find_cover: Ruta en disco de la carátula, o None si hay que bajarla.
        :param load_covers: Baja en segundo plano las que faltan y las entrega, por su
            ``key``, en el hilo de Tk.
        :param on_open: Abre la ficha de una recomendación.
        :param media: Medio de las obras.
        :param status_texts: Nombre de cada estado en su sello; por defecto, los del anime.
        :param accent: Acento de ese medio.
        """
        self.__body = body
        self.__window = body.winfo_toplevel()
        self.__genres = list(genres)
        self.__noun = noun
        self.__provider_name = provider_name
        self.__search = search
        self.__judge = judge
        self.__find_cover = find_cover
        self.__load_covers = load_covers
        self.__on_open = on_open
        self.__status_texts = status_texts

        self.__forget_results()
        #: Última búsqueda pedida: una respuesta con otro número llega tarde.
        self.__request_seq: int = 0

        reason = ctk.CTkFrame(body, height=1, fg_color=Theme.TRANSPARENT)
        reason.grid(row=0, column=0, sticky="w")
        text_font = Theme.font(*Theme.T_UI)
        self.__reason_labels = [
            ctk.CTkLabel(reason, text="", font=text_font, text_color=Theme.TXT_3, height=20),
            ctk.CTkLabel(reason, text="", font=Theme.font(Theme.T_UI[0], True), text_color=Theme.TXT, height=20),
            ctk.CTkLabel(reason, text="", font=text_font, text_color=Theme.TXT_3, height=20),
        ]
        for column, label in enumerate(self.__reason_labels):
            label.grid(row=0, column=column, padx=(0 if column == 0 else 5, 0))

        self.__grid = PosterGrid(body, columns=RECOMMENDATIONS_SHOWN, poster_size=RECOMMENDATION_POSTER,
                                 on_click=self.__open, max_columns=RECOMMENDATIONS_SHOWN, media=media)
        self.__grid.grid(row=GRID_ROW, column=0, sticky="ew", pady=(RECOMMENDATIONS_GAP, 0))
        self.__button = ctk.CTkButton(
            body,
            text="",
            width=1,
            height=30,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(Theme.T_UI[0], True),
            fg_color=Theme.TRANSPARENT,
            hover_color=accent.soft,
            text_color=accent.base,
            command=self.__on_button
        )
        self.__request(view=0, may_continue=True)

    def __forget_results(self) -> None:
        #: Lo que queda tras apartar, en el orden del proveedor.
        self.__candidates: List[CatalogItem] = []
        #: Claves ya vistas en alguna página, para no contar dos veces lo que repita el sitio.
        self.__seen: Set[str] = set()
        self.__dropped: Counter = Counter()
        self.__next_page: int = 1
        self.__last_page: int = 1
        #: Primer candidato a la vista: 0 o RECOMMENDATIONS_SHOWN.
        self.__view: int = 0

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def restart(self, noun: str, search: Callable[[int], Tuple[Optional[List[Any]], int]]) -> None:
        """Empieza de cero con otra búsqueda, por los mismos géneros. Lo que llegue de la anterior se descarta.

        :param noun: Qué se recomienda ahora, en plural.
        :param search: Como la del constructor.
        """
        self.__noun, self.__search = noun, search
        self.__forget_results()
        self.__request(view=0, may_continue=True)

    def __request(self, view: int, may_continue: bool) -> None:
        """Pide en un hilo la página siguiente.

        :param view: Primer candidato que se enseñará cuando llegue.
        :param may_continue: Si puede pedir una página más, sin que nadie la pida, cuando
            tras apartar no lleguen para llenar la vista.
        """
        self.__request_seq += 1
        request, page, search = self.__request_seq, self.__next_page, self.__search
        self.__show_loading(view)

        def _search():
            found, last_page = search(page)
            try:
                self.__window.after(0, self.__on_found, request, page, found, last_page, view, may_continue)
            except RuntimeError:
                pass

        start_thread(_search)

    def __on_found(self, request: int, page: int, found: Optional[List[Any]], last_page: int, view: int,
                   may_continue: bool) -> None:
        """Aparta lo que sobra de la página llegada y pinta. En el hilo de Tk, y puede llegar tarde."""
        if request != self.__request_seq or not self.__grid.winfo_exists():
            return
        if found is None:
            self.__last_page = page - 1
            if not self.__seen:
                self.__show_error()
            else:
                self.__show(view)
            return
        self.__next_page, self.__last_page = page + 1, max(1, last_page)
        for item, exclusion in self.__judge(found):
            if item.key in self.__seen:
                continue
            self.__seen.add(item.key)
            if exclusion is not None:
                self.__dropped[exclusion] += 1
            else:
                self.__candidates.append(item)
        if (may_continue and len(self.__candidates) < view + RECOMMENDATIONS_SHOWN
                and self.__next_page <= self.__last_page):
            self.__request(view, may_continue=False)
            return
        self.__show(view)

    # ------------------------------------------------------------------
    # Lo que se ve
    # ------------------------------------------------------------------
    def __show_loading(self, view: int) -> None:
        """Cuatro carátulas vacías mientras llega la búsqueda."""
        if view == 0 and not self.__candidates:
            self.__set_reason(f"Buscando {self.__noun} de {self.__genres_text(' y ')}…")
        else:
            self.__set_reason(f"Buscando otros {RECOMMENDATIONS_SHOWN}…")
        self.__show_items([PosterItem(key=None, title="") for _ in range(RECOMMENDATIONS_SHOWN)])
        self.__button.grid_remove()

    def __show_items(self, items: List[PosterItem]) -> None:
        """Repinta la rejilla sin que la ficha salte arriba.

        Cada celda nueva pide 200 px hasta que Tk coloca lo que lleva dentro, y ese
        instante más baja basta para que el lienzo recorte el desplazamiento a cero.
        La fila conserva su alto mientras tanto.
        """
        body = self.__body
        body.grid_rowconfigure(GRID_ROW, minsize=self.__grid.winfo_height() + RECOMMENDATIONS_GAP)
        self.__grid.grid()
        self.__grid.show(items)
        self.__window.after(KEEP_HEIGHT_MS, lambda: body.winfo_exists() and body.grid_rowconfigure(GRID_ROW, minsize=0))

    def __hide_items(self) -> None:
        """Quita la rejilla. Vacía conservaría su alto, y lo de debajo quedaría fuera de la ventana."""
        self.__grid.clear()
        self.__grid.grid_remove()

    def __show(self, view: int) -> None:
        """Pinta los candidatos a partir de ``view``, con su sello si ya son tuyos, y el botón que toque."""
        self.__view = view
        if not self.__candidates:
            works = f"{self.__noun} de {self.__genres_text(' y ')}"
            self.__set_reason(f"No hay más {works} que no tengas terminados" if self.__dropped
                              else f"No hay {works} que recomendarte en {self.__provider_name}")
            self.__hide_items()
            self.__button.grid_remove()
            return

        self.__set_reason("Porque te gusta", self.__genres_text(" · "), self.__dropped_text())
        items: List[PosterItem] = []
        without_cover: List[CatalogItem] = []
        for item in self.__candidates[view:view + RECOMMENDATIONS_SHOWN]:
            poster_path = self.__find_cover(item)
            items.append(PosterItem(key=item.key, title=item.title, poster_path=poster_path,
                                    badge=self.__status_text(item.status), badge_status=item.status))
            if poster_path is None:
                without_cover.append(item)
        self.__show_items(items)
        if without_cover:
            self.__load_covers(without_cover, self.__on_cover)

        if view > 0:
            self.__show_button("← Ver los primeros")
        elif len(self.__candidates) > RECOMMENDATIONS_SHOWN:
            self.__show_button(f"Ver otros {RECOMMENDATIONS_SHOWN} →")
        else:
            self.__button.grid_remove()

    def __show_error(self) -> None:
        """La búsqueda no ha devuelto nada: se dice y se ofrece repetirla, solo a mano."""
        self.__set_reason(f"No se han podido buscar {self.__noun} de {self.__genres_text(' y ')} "
                          f"en {self.__provider_name}.")
        self.__hide_items()
        self.__show_button("Reintentar")

    def __on_button(self) -> None:
        """«Ver otros 4», «← Ver los primeros» o «Reintentar». Solo sale a la red si lo bajado no llega para cuatro más."""
        if not self.__seen:
            self.__request(view=0, may_continue=True)
        elif self.__view > 0:
            self.__show(0)
        elif len(self.__candidates) < 2 * RECOMMENDATIONS_SHOWN and self.__next_page <= self.__last_page:
            self.__request(RECOMMENDATIONS_SHOWN, may_continue=False)
        else:
            self.__show(RECOMMENDATIONS_SHOWN)

    def __show_button(self, text: str) -> None:
        self.__button.configure(text=text)
        self.__button.grid(row=2, column=0, sticky="e")

    def __set_reason(self, *parts: str) -> None:
        """Rellena la línea de arriba: texto en gris, géneros en negrita y lo quitado en gris. Lo vacío se esconde."""
        for label, text in zip(self.__reason_labels, list(parts) + [""] * len(self.__reason_labels)):
            label.configure(text=text)
            if text:
                label.grid()
            else:
                label.grid_remove()

    def __genres_text(self, separator: str) -> str:
        return separator.join(self.__genres)

    def __dropped_text(self) -> str:
        """«· se han quitado 2 que ya has terminado y 1 de esta misma franquicia», o nada."""
        parts = [f"{self.__dropped[exclusion]} {exclusion.value}" for exclusion in Exclusion if self.__dropped[exclusion]]
        return f"· se han quitado {' y '.join(parts)}" if parts else ""

    def __status_text(self, status: Optional[LibraryStatus]) -> Optional[str]:
        if status is None:
            return None
        return self.__status_texts[status] if self.__status_texts is not None else StatusPill.text(status)

    # ------------------------------------------------------------------
    # Carátulas y clic
    # ------------------------------------------------------------------
    def __on_cover(self, key: str, image: Image.Image) -> None:
        if self.__grid.winfo_exists():
            self.__grid.set_poster(key, image)

    def __open(self, key: Any) -> None:
        item = next((item for item in self.__candidates if item.key == key), None)
        if item is not None:
            self.__on_open(item)
