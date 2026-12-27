__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "recommendations_tab.py"
__version__ = "0.2"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Te puede interesar»: los géneros por los que se recomienda, que se pueden cambiar, cuatro carátulas y otras cuatro.

Lleva la cuenta de lo que ya ha visto, de las páginas y de las respuestas que llegan
tarde. De qué géneros es la obra, qué se busca, qué se aparta y qué hace un clic lo pone
la ficha, que es quien sabe de proveedores y de la biblioteca.
"""

from collections import Counter
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from gui.components.genre_chips import GenreChips
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.components.status_pill import StatusPill
from gui.media_source import CatalogItem
from gui.theme import ANIME_ACCENT, Accent, Metrics, Theme
from utils.threads import start_thread
from utils.utils import refactor_genre_text

#: Cuántas se enseñan a la vez y a qué tamaño.
RECOMMENDATIONS_SHOWN = 4
RECOMMENDATION_POSTER = Metrics.GRID5_POSTER
#: Alto del desplegable que acompaña a los géneros.
RECOMMENDATION_MENU_H = GenreChips.CHIP_H + 1
#: Géneros a la vista antes de «Más».
GENRES_SHOWN = 6
#: Separación entre los géneros, las carátulas y el botón de abajo.
RECOMMENDATIONS_GAP = 12
#: Fila de las carátulas en el cuerpo de la pestaña.
GRID_ROW = 1
#: Alto de la línea de abajo, que se reserva para que la página no cambie de largo.
FOOTER_H = 30
#: Lo que la fila de las carátulas conserva su alto al repintarse; Tk recoloca en unos 15 ms.
KEEP_HEIGHT_MS = 200
#: Lo que se espera a saber qué géneros caracterizan a la obra antes de empezar por los de su sitio.
OFFER_WAIT_MS = 2500
#: Lo que se espera tras pulsar un género por si se pulsa otro: los sitios atienden una petición por segundo.
CHOICE_DELAY_MS = 300
#: Fichas vacías mientras no se sabe cuáles serán.
BLANK_CHIPS_W = (104, 96, 112)


class Exclusion(Enum):
    """Por qué no se recomienda algo que ha salido en la búsqueda. El valor es cómo se cuenta."""
    FINISHED = "que ya has terminado"
    SAME_SERIES = "de esta misma franquicia"


@dataclass(frozen=True)
class GenreOffer:
    """Los géneros de una obra por los que se puede buscar, los que más la caracterizan delante."""
    genres: Sequence[Enum]
    #: Por cuáles empezar, la mejor propuesta delante. Las demás son por si con ella sale muy poco.
    starts: Sequence[Sequence[Enum]]


#: Trae una página de lo que hay de unos géneros y cuántas páginas son; None en vez de la lista si no se ha podido buscar.
Search = Callable[[Sequence[Enum], int], Tuple[Optional[List[Any]], int]]


class RecommendationsTab:
    """El contenido de la pestaña. No es un widget: lo pone todo en el cuerpo que recibe.

    La búsqueda se pide al construirla, que es al abrir la pestaña. Nada se mueve de sitio
    al llegar una respuesta: los géneros se colocan una vez, y los que se sepan tarde ya no
    cuentan.
    """

    def __init__(self, body: ctk.CTkFrame, noun: str, provider_name: str, offer: GenreOffer,
                 find_offer: Callable[[], Optional[GenreOffer]], can_combine: Callable[[List[Enum]], bool], search: Search,
                 judge: Callable[[List[Any]], List[Tuple[CatalogItem, Optional[Exclusion]]]],
                 find_cover: Callable[[CatalogItem], Optional[str]],
                 load_covers: Callable[[List[CatalogItem], Callable[[str, Image.Image], None]], None],
                 on_open: Callable[[CatalogItem], None],
                 build_menu: Optional[Callable[[ctk.CTkFrame], ctk.CTkBaseClass]] = None,
                 media: MediaType = MediaType.ANIME, status_texts: Optional[Dict[LibraryStatus, str]] = None,
                 accent: Accent = ANIME_ACCENT):
        """
        :param body: Cuerpo de la pestaña.
        :param noun: Qué se recomienda, en plural: «animes».
        :param provider_name: Dónde se busca, para decirlo si no contesta.
        :param offer: Los géneros que da el sitio de la obra, por si no se averigua nada mejor.
        :param find_offer: Averigua cuáles la caracterizan de verdad, o None. Se llama en un hilo y puede tardar.
        :param can_combine: Si el sitio busca obras que cumplan todos esos géneros a la vez.
        :param search: Se llama en un hilo.
        :param judge: Prepara una página en el hilo de Tk, sin la propia obra: cada
            resultado, con su estado en la biblioteca y con el motivo si se aparta.
        :param find_cover: Ruta en disco de la carátula, o None si hay que bajarla.
        :param load_covers: Baja en segundo plano las que faltan y las entrega, por su
            ``key``, en el hilo de Tk.
        :param on_open: Abre la ficha de una recomendación.
        :param build_menu: Crea en el marco que recibe el desplegable de la derecha, si lo hay.
        :param media: Medio de las obras.
        :param status_texts: Nombre de cada estado en su sello; por defecto, los del anime.
        :param accent: Acento de ese medio.
        """
        self.__body = body
        self.__window = body.winfo_toplevel()
        self.__noun = noun
        self.__provider_name = provider_name
        self.__offer = offer
        self.__can_combine = can_combine
        self.__search = search
        self.__judge = judge
        self.__find_cover = find_cover
        self.__load_covers = load_covers
        self.__on_open = on_open
        self.__status_texts = status_texts
        self.__accent = accent

        self.__forget_results()
        #: Última búsqueda pedida: una respuesta con otro número llega tarde.
        self.__request_seq: int = 0
        #: Lo que ha salido con cada propuesta probada; None en cuanto se decide por cuáles se busca.
        self.__tried: Optional[List[int]] = []

        # minsize va en píxeles físicos, y el alto del botón, no.
        body.grid_rowconfigure(2, minsize=round(FOOTER_H * ctk.ScalingTracker.get_widget_scaling(body)))
        self.__genres_row = ctk.CTkFrame(body, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__genres_row.grid(row=0, column=0, sticky="ew")
        self.__genres_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.__genres_row, text="Porque te gusta", font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_3,
                     height=GenreChips.CHIP_H).grid(row=0, column=0, sticky="nw", padx=(0, 10))
        if build_menu is not None:
            build_menu(self.__genres_row).grid(row=0, column=2, sticky="ne", padx=(10, 0))
        self.__chips: Optional[GenreChips] = None
        self.__blank_chips = self.__build_blank_chips()

        self.__grid = PosterGrid(body, columns=RECOMMENDATIONS_SHOWN, poster_size=RECOMMENDATION_POSTER,
                                 on_click=self.__open, max_columns=RECOMMENDATIONS_SHOWN, media=media)
        self.__grid.grid(row=GRID_ROW, column=0, sticky="ew", pady=(RECOMMENDATIONS_GAP, 0))
        self.__message = ctk.CTkFrame(body, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        self.__message.grid_columnconfigure(0, weight=1)
        self.__message_label = ctk.CTkLabel(self.__message, text="", font=Theme.font(*Theme.T_BODY), text_color=Theme.TXT_2)
        self.__message_label.grid(row=0, column=0, pady=(48, 12))
        self.__way_out = ctk.CTkButton(
            self.__message, text="", width=1, height=34, corner_radius=Metrics.RADIUS_CONTROL, font=Theme.font(Theme.T_UI[0], True),
            fg_color=Theme.CARD, hover_color=Theme.CARD_HOVER, text_color=accent.base, border_width=1, border_color=Theme.LINE)
        self.__dropped_label = ctk.CTkLabel(body, text="", font=Theme.font(*Theme.T_UI), text_color=Theme.TXT_3, height=20)
        self.__button = ctk.CTkButton(
            body,
            text="",
            width=1,
            height=FOOTER_H,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(Theme.T_UI[0], True),
            fg_color=Theme.TRANSPARENT,
            hover_color=accent.soft,
            text_color=accent.base,
            command=self.__on_button
        )
        self.__show_loading()
        self.__ask_offer(find_offer)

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
    # Géneros
    # ------------------------------------------------------------------
    def __build_blank_chips(self) -> ctk.CTkFrame:
        row = ctk.CTkFrame(self.__genres_row, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        row.grid(row=0, column=1, sticky="nw")
        for column, width in enumerate(BLANK_CHIPS_W):
            ctk.CTkFrame(row, width=width, height=GenreChips.CHIP_H, corner_radius=Metrics.pill_radius(GenreChips.CHIP_H),
                         fg_color=Theme.CARD).grid(row=0, column=column, padx=(0, GenreChips.CHIP_GAP))
        return row

    def __ask_offer(self, find_offer: Callable[[], Optional[GenreOffer]]) -> None:
        """Averigua en un hilo los géneros que caracterizan a la obra. Si tarda, se empieza sin saberlo."""
        too_late = self.__window.after(OFFER_WAIT_MS, self.__start, None)

        def _found(offer: Optional[GenreOffer]) -> None:
            self.__window.after_cancel(too_late)
            self.__start(offer)

        def _find() -> None:
            offer = find_offer()
            try:
                self.__window.after(0, _found, offer)
            except RuntimeError:
                pass

        start_thread(_find)

    def __start(self, offer: Optional[GenreOffer]) -> None:
        """Coloca los géneros y busca por los primeros. Solo cuenta la primera llamada."""
        if self.__chips is not None or not self.__grid.winfo_exists():
            return
        if offer is not None and offer.starts:
            self.__offer = offer
        self.__blank_chips.destroy()
        self.__chips = GenreChips(self.__genres_row, self.__offer.genres, on_change=self.__on_genres, accent=self.__accent,
                                  can_combine=self.__can_combine, visible=GENRES_SHOWN)
        self.__chips.grid(row=0, column=1, sticky="ew")
        self.__chips.set_selected(list(self.__offer.starts[0]))
        self.__request(view=0, may_continue=True)

    def __on_genres(self, _genres: List[Enum]) -> None:
        """El usuario ha puesto o quitado un género: se ve ya, y se busca en cuanto deje de pulsar."""
        self.__tried = None
        self.__forget_results()
        self.__request(view=0, may_continue=True, delay_ms=CHOICE_DELAY_MS)

    def __try_next_start(self) -> bool:
        """Si con los géneros propuestos sale muy poco, prueba los siguientes y, si tampoco, vuelve a los que más dieron.

        :return: True si ha vuelto a buscar.
        """
        if self.__tried is None:
            return False
        self.__tried.append(len(self.__candidates))
        starts, current = self.__offer.starts, len(self.__tried) - 1
        if len(self.__candidates) >= 2 * RECOMMENDATIONS_SHOWN or self.__next_page <= self.__last_page:
            chosen = current
        elif len(self.__tried) < len(starts):
            chosen = len(self.__tried)
        else:
            chosen = self.__tried.index(max(self.__tried))
        if chosen <= current:
            self.__tried = None
        if chosen == current:
            return False
        self.__chips.set_selected(list(starts[chosen]))
        self.__forget_results()
        self.__request(view=0, may_continue=True)
        return True

    def __genres_text(self) -> str:
        """:return: Los géneros encendidos: «Terror, Gore y Romance»."""
        names = [refactor_genre_text(genre.name) for genre in self.__chips.selected()]
        return " y ".join(filter(None, (", ".join(names[:-1]), names[-1])))

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def restart(self, noun: str, search: Search) -> None:
        """Empieza de cero con otra búsqueda, por los mismos géneros. Lo que llegue de la anterior se descarta.

        :param noun: Qué se recomienda ahora, en plural.
        :param search: Como la del constructor.
        """
        self.__noun, self.__search = noun, search
        if self.__chips is None:
            return
        self.__tried = None
        self.__forget_results()
        self.__request(view=0, may_continue=True)

    def __request(self, view: int, may_continue: bool, delay_ms: int = 0) -> None:
        """Pide en un hilo la página siguiente.

        :param view: Primer candidato que se enseñará cuando llegue.
        :param may_continue: Si puede pedir una página más, sin que nadie la pida, cuando
            tras apartar no lleguen para llenar la vista.
        :param delay_ms: Lo que se espera antes, por si mientras tanto se pide otra cosa.
        """
        self.__request_seq += 1
        request = self.__request_seq
        self.__show_loading()
        if delay_ms:
            self.__window.after(delay_ms, self.__send, request, view, may_continue)
        else:
            self.__send(request, view, may_continue)

    def __send(self, request: int, view: int, may_continue: bool) -> None:
        if request != self.__request_seq or not self.__grid.winfo_exists():
            return
        page, search, genres = self.__next_page, self.__search, self.__chips.selected()

        def _search():
            found, last_page = search(genres, page)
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
        if not self.__try_next_start():
            self.__show(view)

    # ------------------------------------------------------------------
    # Lo que se ve
    # ------------------------------------------------------------------
    def __show_loading(self) -> None:
        """Cuatro carátulas vacías mientras llega la búsqueda."""
        self.__show_items([PosterItem(key=None, title="") for _ in range(RECOMMENDATIONS_SHOWN)])
        self.__button.grid_remove()
        self.__dropped_label.grid_remove()

    def __show_items(self, items: List[PosterItem]) -> None:
        """Repinta la rejilla sin que la ficha salte arriba.

        Cada celda nueva pide 200 px hasta que Tk coloca lo que lleva dentro, y ese
        instante más baja basta para que el lienzo recorte el desplazamiento a cero.
        La fila conserva su alto mientras tanto.
        """
        body = self.__body
        if self.__grid.winfo_ismapped():
            body.grid_rowconfigure(GRID_ROW, minsize=self.__grid.winfo_height() + RECOMMENDATIONS_GAP)
        self.__message.grid_remove()
        self.__grid.grid()
        self.__grid.show(items)
        self.__window.after(KEEP_HEIGHT_MS, self.__release_height)

    def __release_height(self) -> None:
        if self.__body.winfo_exists() and not self.__message.winfo_ismapped():
            self.__body.grid_rowconfigure(GRID_ROW, minsize=0)

    def __show(self, view: int) -> None:
        """Pinta los candidatos a partir de ``view``, con su sello si ya son tuyos, y el botón que toque."""
        self.__view = view
        if not self.__candidates:
            self.__show_nothing()
            return

        items: List[PosterItem] = []
        without_cover: List[CatalogItem] = []
        for item in self.__candidates[view:view + RECOMMENDATIONS_SHOWN]:
            poster_path = self.__find_cover(item)
            items.append(PosterItem(key=item.key, title=item.title, poster_path=poster_path,
                                    badge=self.__status_text(item.status), badge_status=item.status,
                                    is_adult=item.is_adult))
            if poster_path is None:
                without_cover.append(item)
        self.__show_items(items)
        if without_cover:
            self.__load_covers(without_cover, self.__on_cover)

        dropped = self.__dropped_text()
        if dropped:
            self.__dropped_label.configure(text=dropped)
            self.__dropped_label.grid(row=2, column=0, sticky="w")
        if view > 0:
            self.__show_button("← Ver los primeros")
        elif len(self.__candidates) > RECOMMENDATIONS_SHOWN:
            self.__show_button(f"Ver otros {RECOMMENDATIONS_SHOWN} →")

    def __show_nothing(self) -> None:
        """No hay nada con esos géneros: se dice y se ofrece quitar el último añadido o, si es el único, probar con otro."""
        genres, names = self.__chips.selected(), self.__genres_text()
        if self.__dropped:
            text = f"No hay más {self.__noun} de {names} que no tengas terminados."
        elif len(genres) > 1:
            text = f"No hay {self.__noun} que sean a la vez de {names}."
        else:
            text = f"No hay {self.__noun} de {names} en {self.__provider_name}."
        other = next((genre for genre in self.__offer.genres if genre not in genres), None)
        if len(genres) > 1:
            self.__show_message(text, f"Quitar {refactor_genre_text(genres[-1].name)}", lambda: self.__chips.choose(genres[:-1]))
        elif other is not None:
            self.__show_message(text, f"Probar con {refactor_genre_text(other.name)}", lambda: self.__chips.choose([other]))
        else:
            self.__show_message(text)

    def __show_error(self) -> None:
        """No se ha podido buscar: se dice y se ofrece repetir, solo a mano."""
        self.__show_message(f"No se han podido buscar {self.__noun} de {self.__genres_text()} en {self.__provider_name}.",
                            "Reintentar", lambda: self.__request(view=0, may_continue=True))

    def __show_message(self, text: str, action: Optional[str] = None, command: Optional[Callable[[], None]] = None) -> None:
        """Pone un aviso donde van las carátulas, sin que la página cambie de largo.

        :param action: Texto del botón que lo resuelve, o None si no lleva.
        """
        self.__body.grid_rowconfigure(GRID_ROW, minsize=self.__grid.winfo_height() + RECOMMENDATIONS_GAP)
        self.__grid.clear()
        self.__grid.grid_remove()
        self.__message_label.configure(text=text)
        if action is not None:
            self.__way_out.configure(text=action, command=command)
            self.__way_out.grid(row=1, column=0)
        else:
            self.__way_out.grid_remove()
        self.__message.grid(row=GRID_ROW, column=0, sticky="new")

    def __on_button(self) -> None:
        """«Ver otros 4» o «← Ver los primeros». Solo sale a la red si lo bajado no llega para cuatro más."""
        if self.__view > 0:
            self.__show(0)
        elif len(self.__candidates) < 2 * RECOMMENDATIONS_SHOWN and self.__next_page <= self.__last_page:
            self.__request(RECOMMENDATIONS_SHOWN, may_continue=False)
        else:
            self.__show(RECOMMENDATIONS_SHOWN)

    def __show_button(self, text: str) -> None:
        self.__button.configure(text=text)
        self.__button.grid(row=2, column=0, sticky="e")

    def __dropped_text(self) -> str:
        """:return: «Se han quitado 2 que ya has terminado y 1 de esta misma franquicia», o nada."""
        parts = [f"{self.__dropped[exclusion]} {exclusion.value}" for exclusion in Exclusion if self.__dropped[exclusion]]
        verb = "Se ha quitado" if sum(self.__dropped.values()) == 1 else "Se han quitado"
        return f"{verb} {' y '.join(parts)}" if parts else ""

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
