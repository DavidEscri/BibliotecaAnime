__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "favouriteAnimes.py"
__version__ = "0.8"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Favoritos»: rejilla de cinco con la calificación personal debajo de cada título.

Rejilla y no cascada porque a favoritos se entra a mirar, con el póster más
grande de las tres rejillas. La calificación (estrellas con medios puntos) se
guarda con la obra y se puede ordenar por ella.

Sin calificar no es cero: esas filas van al final del orden por calificación,
nunca las primeras. Y calificar no reordena la rejilla al vuelo: el orden se
aplica al pintar la vista o al cambiar el criterio, no en cada clic.

Todo sale de la biblioteca guardada, así que la pestaña funciona sin conexión;
solo salen a la red la búsqueda del proveedor (que se suma a la local) y abrir
una ficha.
"""

import customtkinter as ctk

from dataclasses import replace
from typing import Dict, List, Optional

from APIs.common.provider_base import ProviderRegistry
from dataPersistence.library_status import LibraryStatus
from dataPersistence.userPersistence import UserPersistence
from gui.components.empty_state import EmptyState, ICON_SIZE as EMPTY_ICON_SIZE
from gui.components.order_menu import OrderMenu
from gui.components.pager import Pager
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.components.rating_stars import RatingStars
from gui.components.status_pill import StatusPill
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem
from gui.media_mode import DestinationKey
from gui.media_source import LibrarySource
from gui.theme import Metrics, Theme
from utils.buttons import utilsButtons

#: Texto de cada criterio de orden en el desplegable. La clave es lo que se
#: persiste; así renombrar una opción no invalida la preferencia guardada.
ORDER_LABELS: Dict[str, str] = {
    UserPersistence.FAVOURITES_ORDER_RATING: "Mi calificación",
    UserPersistence.FAVOURITES_ORDER_TITLE:  "Título (A-Z)",
}


class FavouritesButton(utilsButtons.SidebarButton):
    """La estantería de lo que más te gusta, ordenada por lo que tú le has puesto."""

    #: Filas por página. El tamaño de página sale de multiplicar esto por las
    #: columnas que quepan, así que una página es siempre dos filas llenas.
    ROWS_PER_PAGE: int = 2

    def __init__(self, main_window, library: LibrarySource):
        super().__init__(library.texts.titles[DestinationKey.FAVOURITES], self.__show_items,
                         lambda size: library.icon(DestinationKey.FAVOURITES, size))

        self.main_window = main_window
        self.library: LibrarySource = library
        self.__poster_grid: Optional[PosterGrid] = None
        self.__pager: Optional[Pager] = None
        self.__message_label: Optional[ctk.CTkLabel] = None
        #: Última lista recibida, sin ordenar: cambiar el orden reordena lo que
        #: hay en pantalla sin deshacer la búsqueda.
        self.__displayed_items: List[LibraryItem] = []
        #: Esa misma lista ya ordenada. Es de donde corta el paginador, así que
        #: página y orden no pueden discrepar.
        self.__sorted_items: List[LibraryItem] = []
        #: Criterio elegido; se persiste entre sesiones.
        self.__order: str = UserPersistence.FAVOURITES_ORDER_RATING
        # Buscador de la pestaña: coincidencias locales al instante, completadas
        # después con lo que encuentren los proveedores.
        self.__search = utilsButtons.SavedSearch(
            search_online=library.search_online,
            get_items=lambda: library.items(LibraryStatus.FAVOURITE),
            display_items=self.__display_items,
            is_still_visible=lambda: (self.__poster_grid is not None and self.__poster_grid.winfo_exists())
        )

    def show_frame(self):
        self.__show_items()

    def __show_items(self):
        """Reutiliza la página si los favoritos no han cambiado; si no, la reconstruye."""
        items = self.library.items(LibraryStatus.FAVOURITE)
        # El orden no entra en la firma: solo lo cambia esta vista, así que la
        # página conservada ya lo enseña.
        page = self.main_window.show_view(self, tuple(items))
        if page is not None:
            self.__show_browser(page, items)

    # ------------------------------------------------------------------
    # Construcción de la vista
    # ------------------------------------------------------------------
    def __show_browser(self, content: ctk.CTkFrame, items: List[LibraryItem]):
        self.__order = self.library.get_order(DestinationKey.FAVOURITES)

        header = ViewHeader(content, self.library.texts.titles[DestinationKey.FAVOURITES],
                            self.library.subtitle(DestinationKey.FAVOURITES, items))
        header.grid(row=0, column=0, sticky="ew")
        self.__build_controls(header)

        if not items:
            texts = self.library.texts.empty[DestinationKey.FAVOURITES]
            empty_state = EmptyState(
                content,
                texts.message,
                icon=StatusPill.icon(LibraryStatus.FAVOURITE, EMPTY_ICON_SIZE, Theme.TXT_3, gap=0),
                hint=texts.hint,
                action_text=texts.action,
                on_action=lambda: self.main_window.navigate_to(texts.target),
                accent=self.library.accent
            )
            empty_state.grid(row=1, column=0, pady=(60, 0))
            return

        self.__poster_grid = PosterGrid(content, columns=5, poster_size=Metrics.GRID5_POSTER,
                                        on_click=self.library.open,
                                        extra_builder=self.__build_rating,
                                        on_columns_changed=self.__on_columns_changed,
                                        media=self.library.media)
        # sticky="ew" y no "w": es lo que da a la rejilla el ancho de la ventana
        # para que decida cuántas columnas caben.
        self.__poster_grid.grid(row=1, column=0, sticky="ew", padx=(PosterGrid.OUTER_PAD_X, 0))

        # Mensaje de «la búsqueda no encontró nada». Nace escondido: aparece y
        # desaparece con grid()/grid_remove(), que conserva dónde iba colocado.
        self.__message_label = ctk.CTkLabel(
            content,
            text=self.library.texts.no_match,
            font=Theme.font(*Theme.T_UI),
            text_color=Theme.TXT_2,
            anchor="w"
        )
        self.__message_label.grid(row=2, column=0, sticky="w",
                                  padx=Metrics.CONTENT_PAD_X, pady=(20, 0))
        self.__message_label.grid_remove()

        self.__pager = Pager(content, page_size=self.__poster_grid.columns * self.ROWS_PER_PAGE,
                             on_page=self.__render_page, accent=self.library.accent)
        self.__pager.grid(row=3, column=0, sticky="ew",
                          padx=Metrics.CONTENT_PAD_X, pady=(4, 24))

        self.__display_items(items)

    def __build_controls(self, header: ViewHeader) -> None:
        """Orden y buscador local, en la zona de controles de la cabecera."""
        order_optionmenu = OrderMenu(header.controls_frame, values=list(ORDER_LABELS.values()),
                                     command=self.__on_order_changed)
        order_optionmenu.set(ORDER_LABELS[self.__order])
        order_optionmenu.grid(row=0, column=0, padx=(0, 14))

        search_entry = ctk.CTkEntry(
            header.controls_frame,
            placeholder_text=f"Buscar en {self.library.texts.titles[DestinationKey.FAVOURITES].lower()}…",
            width=240,
            height=34,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            fg_color=Theme.CARD,
            border_width=1,
            border_color=Theme.LINE,
            text_color=Theme.TXT,
            placeholder_text_color=Theme.TXT_3
        )
        search_entry.grid(row=0, column=1)
        # Enter además del botón: el buscador es local y responder a la tecla que
        # todo el mundo pulsa no cuesta nada.
        search_entry.bind("<Return>", lambda _event: self.__search_items(search_entry))

        search_button = ctk.CTkButton(
            header.controls_frame,
            text="Buscar",
            width=80,
            height=34,
            corner_radius=Metrics.RADIUS_CONTROL,
            font=Theme.font(*Theme.T_UI),
            fg_color=self.library.accent.base,
            hover_color=self.library.accent.base,
            text_color=self.library.accent.ink,
            command=lambda: self.__search_items(search_entry)
        )
        search_button.grid(row=0, column=2, padx=(9, 0))

    # ------------------------------------------------------------------
    # Orden
    # ------------------------------------------------------------------
    def __on_order_changed(self, label: str) -> None:
        """Guarda el criterio y reordena lo que ya está en pantalla."""
        for order, order_label in ORDER_LABELS.items():
            if order_label == label:
                self.__order = order
                break
        self.library.set_order(DestinationKey.FAVOURITES, self.__order)
        self.__display_items(self.__displayed_items)

    def __sort_items(self, items: List[LibraryItem]) -> List[LibraryItem]:
        """Ordena por el criterio elegido.

        Sin calificar no es cero: una obra con rating a None va al final,
        detrás incluso de la que tiene media estrella. A igualdad de
        calificación desempata el título.

        :param items: Favoritos a ordenar.
        :return: Lista ordenada.
        """
        by_title = lambda item: ProviderRegistry.normalize_title(item.title)
        if self.__order == UserPersistence.FAVOURITES_ORDER_TITLE:
            return sorted(items, key=by_title)
        # -rating ordena de mayor a menor; el `0 if ... else 1` mete a las obras
        # sin calificar en un grupo posterior a todas las calificadas.
        return sorted(
            items,
            key=lambda item: (1 if item.rating is None else 0,
                              -(item.rating or 0),
                              by_title(item))
        )

    # ------------------------------------------------------------------
    # Rejilla
    # ------------------------------------------------------------------
    def __display_items(self, items: List[LibraryItem]):
        """Reordena, repagina y repinta. Lo llaman el arranque, el buscador y el orden."""
        if self.__poster_grid is None or not self.__poster_grid.winfo_exists():
            return

        self.__displayed_items = items
        self.__sorted_items = self.__sort_items(items)
        self.__pager.set_total(len(self.__sorted_items), page=1)

        if self.__message_label is not None:
            if items:
                self.__message_label.grid_remove()
            else:
                self.__message_label.grid()

        self.__render_page(1)

    def __on_columns_changed(self, columns: int) -> None:
        """La ventana ha cambiado de ancho y ahora cabe otro número de columnas.

        Repintar es cosa de la vista y no de la rejilla porque el ancho no cambia
        solo cómo se coloca la página: cambia **qué obras entran en ella**. El
        paginador conserva el primero que se estaba viendo.
        """
        if self.__pager is None or not self.__pager.winfo_exists():
            return
        self.__pager.set_page_size(columns * self.ROWS_PER_PAGE)
        self.__render_page(self.__pager.page())

    def __render_page(self, page: int) -> None:
        """Repinta la rejilla con la página pedida. Lo llama el paginador."""
        if self.__poster_grid is None or not self.__poster_grid.winfo_exists():
            return
        start, end = self.__pager.slice_bounds(page)
        self.__poster_grid.show([self.__poster_item(item) for item in self.__sorted_items[start:end]])

    def __poster_item(self, item: LibraryItem) -> PosterItem:
        """Traduce una obra de la biblioteca a una celda de la rejilla."""
        # El sello dice qué más es esta obra aparte de favorita, para no
        # repetir el mismo dato en las diez celdas.
        status = StatusPill.other_status(item.statuses)
        # Colores por defecto de PosterGrid (fondo oscuro opaco, texto blanco,
        # color del estado solo en el glifo): el par pastel de la píldora no se
        # lee bien sobre una carátula clara.
        return PosterItem(
            key=item.key,
            title=item.title,
            poster_path=item.poster_path,
            badge=self.library.texts.statuses[status] if status is not None else None,
            badge_status=status,
            footer=item.provider_name,
            data=item,
            is_adult=item.is_adult
        )

    def __build_rating(self, cell: ctk.CTkFrame, poster_item: PosterItem) -> ctk.CTkBaseClass:
        """Construye la fila de estrellas de una celda. Lo llama ``PosterGrid``."""
        return RatingStars(
            cell,
            value=poster_item.data.rating,
            on_change=lambda rating: self.__on_rating_changed(poster_item.data, rating)
        )

    # ------------------------------------------------------------------
    # Navegación y acciones
    # ------------------------------------------------------------------
    def __on_rating_changed(self, item: LibraryItem, rating: Optional[int]) -> None:
        """Persiste la calificación y la deja también en la lista que ya está en memoria.

        No repinta: las estrellas ya se han actualizado solas y **la celda no se
        mueve de sitio** aunque el orden sea por calificación. Reordenar aquí
        cambiaría la obra que hay bajo el cursor entre dos clics.

        La lista en memoria se actualiza para que el siguiente orden —o la
        siguiente página— use el valor nuevo sin volver a la BD.
        """
        if not self.library.set_rating(item.key, rating):
            print(f"No se pudo guardar la calificación de {item.title!r}")
            return

        def _rate(items: List[LibraryItem]) -> List[LibraryItem]:
            return [replace(shown, rating=rating) if shown.key == item.key else shown for shown in items]

        self.__displayed_items = _rate(self.__displayed_items)
        self.__sorted_items = _rate(self.__sorted_items)

    def __search_items(self, search_entry: ctk.CTkEntry):
        # Las dos búsquedas se suman: la local no depende del proveedor y la
        # del proveedor encuentra alias que el título guardado no conoce
        # ("Solo Leveling" -> "Ore dake Level Up na Ken"). Ver SavedSearch.
        self.__search.search(search_entry.get())
