__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "searchAnimes.py"
__version__ = "0.9"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Buscar»: la única pestaña que trae cosas de fuera, y la única que puede duplicarte la biblioteca.

Tres piezas propias: el campo grande de arriba (hace de cabecera); las fichas
de género (GenreChips), que muestran el filtro activo sin abrir nada; y el
sello «ya lo tienes» sobre cada resultado guardado.

El sello se resuelve en local y sin petición extra: lo pone el catálogo al
cruzar los resultados con la biblioteca (``CatalogSource.with_library()``).

La paginación aquí no es la de las otras vistas: quien trocea es el sitio
web, no el paginador. Cada página es una petición nueva, y solo se sabe cuál
es la última, no cuántos resultados hay en total.
"""

import customtkinter as ctk

from enum import Enum
from typing import Dict, List, Optional

from PIL import Image

from gui.components.empty_state import EmptyState, glyph as empty_glyph
from gui.components.genre_chips import GenreChips
from gui.components.order_menu import OrderMenu
from gui.components.pager import Pager
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.media_mode import DestinationKey
from gui.media_source import CatalogItem, CatalogSource, SearchPage, SearchRequest
from gui.theme import Metrics, Theme
from utils.buttons import utilsButtons


class SearchButton(utilsButtons.SidebarButton):
    """El buscador: catálogo del proveedor, con aviso de lo que ya es tuyo."""

    #: Ancho del campo de búsqueda.
    QUERY_W: int = 620
    #: Alto del campo de búsqueda.
    QUERY_H: int = 46
    #: Ancho del desplegable de orden, y lo que se separan de él las fichas de género.
    ORDER_W: int = 186
    CHIPS_GAP: int = 200
    #: Margen interior de la pregunta de un resultado dudoso.
    DOUBT_PAD: int = 9
    #: Radio del campo. No es una píldora: el diseño le pone 10.
    QUERY_RADIUS: int = 10
    #: Tamaño de página del paginador. En esta vista **no se usa para cortar
    #: nada** —quien trocea es el proveedor—, pero `Pager` lo pide en el
    #: constructor; se deja el 12 de las rejillas de seis columnas.
    PAGE_SIZE: int = 12

    def __init__(self, main_window, catalog: CatalogSource):
        super().__init__(catalog.texts.titles[DestinationKey.SEARCH], self.show_frame,
                         lambda size: catalog.icon(DestinationKey.SEARCH, size))

        self.main_window = main_window
        self.catalog: CatalogSource = catalog
        #: Texto de cada criterio de orden, por su código. El primero es el de por defecto.
        self.__order_labels: Dict[str, str] = catalog.orders()

        # --- Estado de la búsqueda en curso -------------------------------
        self.__query: str = ""
        self.__genres: List[Enum] = []
        self.__order: str = next(iter(self.__order_labels))
        #: Cada petición lleva su número. Solo pinta la última: sin esto, una
        #: búsqueda lenta repintaría encima de otra más reciente ya en pantalla.
        self.__generation: int = 0
        #: Lo que hay pintado ahora, por clave de celda.
        self.__displayed: Dict[str, CatalogItem] = {}

        # --- Widgets de la vista ------------------------------------------
        #: Página de la vista, donde va también el estado vacío.
        self.__page: Optional[ctk.CTkFrame] = None
        self.__query_entry: Optional[ctk.CTkEntry] = None
        self.__chips: Optional[GenreChips] = None
        self.__order_menu: Optional[OrderMenu] = None
        self.__results_label: Optional[ctk.CTkLabel] = None
        self.__poster_grid: Optional[PosterGrid] = None
        self.__pager: Optional[Pager] = None
        #: Estado vacío de «sin resultados». Se construye y se destruye en cada
        #: búsqueda porque su frase nombra la consulta, que cambia.
        self.__empty_state: Optional[EmptyState] = None

    # ------------------------------------------------------------------
    # Construcción de la vista
    # ------------------------------------------------------------------
    def show_frame(self):
        """Reutiliza la página si la biblioteca no ha cambiado; si no, la reconstruye.

        La última búsqueda no entra en la firma: solo la cambia esta vista, así
        que la página conservada ya la enseña. Lo que sí entra es lo que decide
        los sellos y la fila que se pasa a la ficha.
        """
        page = self.main_window.show_view(self, self.catalog.library_signature())
        if page is not None:
            self.__show_browser(page)
        if self.catalog.is_outdated:
            self.catalog.is_outdated = False
            if self.catalog.last_search is not None:
                self.__launch_search(self.catalog.last_search.request.page)

    def __show_browser(self, content: ctk.CTkFrame):
        self.__page = content
        self.__build_query_box(content)
        self.__build_filters(content)

        self.__results_label = ctk.CTkLabel(
            content,
            text=self.catalog.texts.search_intro,
            font=Theme.font(*Theme.T_SUB),
            text_color=Theme.TXT_3,
            anchor="w"
        )
        self.__results_label.grid(row=2, column=0, sticky="w",
                                  padx=Metrics.CONTENT_PAD_X, pady=(16, 14))

        # Sin on_columns_changed, al revés que las vistas de rejilla paginadas:
        # aquí el contenido de una página lo decide el proveedor, no el ancho,
        # así que la rejilla solo se recoloca con los resultados que ya tiene.
        self.__poster_grid = PosterGrid(content, columns=6, poster_size=Metrics.GRID6_POSTER,
                                        on_click=self.__on_poster_click, extra_builder=self.__build_doubt,
                                        media=self.catalog.media)
        self.__poster_grid.grid(row=3, column=0, sticky="ew", padx=(PosterGrid.OUTER_PAD_X, 0))

        # La fila 4 la ocupa el estado vacío cuando hace falta; el paginador baja
        # a la 5 para que no tengan que compartir celda.
        self.__pager = Pager(content, page_size=self.PAGE_SIZE, on_page=self.__on_page_changed,
                             accent=self.catalog.accent)
        self.__pager.grid(row=5, column=0, sticky="ew",
                          padx=Metrics.CONTENT_PAD_X, pady=(4, 24))
        # Nace escondido: un paginador recién colocado no se ha repintado todavía
        # y se quedaría ocupando su fila, vacío, hasta la primera búsqueda.
        self.__pager.set_pages(1, 1)

        self.__restore_last_search()

    def __build_query_box(self, content: ctk.CTkFrame) -> None:
        """El campo grande de arriba: marco con borde de acento, lupa y entrada.

        Es un marco y no un ``CTkEntry`` suelto porque el diseño mete la lupa
        **dentro** de la caja, y una entrada de Tk no admite adornos interiores.
        """
        query_row = ctk.CTkFrame(content, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        query_row.grid(row=0, column=0, sticky="w",
                       padx=Metrics.CONTENT_PAD_X, pady=(22, 0))

        query_frame = ctk.CTkFrame(
            query_row,
            width=self.QUERY_W,
            height=self.QUERY_H,
            corner_radius=self.QUERY_RADIUS,
            fg_color=Theme.CARD,
            border_width=1,
            border_color=self.catalog.accent.base
        )
        query_frame.grid(row=0, column=0, sticky="w")
        # Sin esto el marco encoge hasta el tamaño de sus hijos y la caja pierde
        # los 620 x 46 del diseño.
        query_frame.grid_propagate(False)
        query_frame.grid_columnconfigure(1, weight=1)
        query_frame.grid_rowconfigure(0, weight=1)

        search_icon = self.catalog.icon(DestinationKey.SEARCH, (16, 16))
        icon_label = ctk.CTkLabel(query_frame, text="", font=Theme.font(*Theme.T_UI), image=search_icon)
        icon_label.grid(row=0, column=0, padx=(16, 11))
        icon_label.bind("<Button-1>", lambda _event: self.__on_query_submitted())
        icon_label.configure(cursor="hand2")

        self.__query_entry = ctk.CTkEntry(
            query_frame,
            placeholder_text=self.catalog.texts.search_placeholder,
            border_width=0,
            fg_color=Theme.TRANSPARENT,
            font=Theme.font(*Theme.T_BODY),
            text_color=Theme.TXT,
            placeholder_text_color=Theme.TXT_3
        )
        self.__query_entry.grid(row=0, column=1, sticky="ew", padx=(0, 16))
        self.__query_entry.bind("<Return>", lambda _event: self.__on_query_submitted())

        # El botón no está en el diseño, que enseña la caja sola con el cursor
        # dentro. Se conserva porque quitarlo dejaría la búsqueda accesible solo
        # con Enter, y eso sí sería una función menos que hoy.
        search_button = ctk.CTkButton(
            query_row,
            text="Buscar",
            width=96,
            height=self.QUERY_H,
            corner_radius=self.QUERY_RADIUS,
            font=Theme.font(*Theme.T_UI),
            fg_color=self.catalog.accent.base,
            hover_color=self.catalog.accent.base,
            text_color=self.catalog.accent.ink,
            command=self.__on_query_submitted
        )
        search_button.grid(row=0, column=1, sticky="w", padx=(12, 0))

    def __build_filters(self, content: ctk.CTkFrame) -> None:
        """Fila de fichas de género a la izquierda y control de orden a la derecha."""
        filters_frame = ctk.CTkFrame(content, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        filters_frame.grid(row=1, column=0, sticky="ew",
                           padx=Metrics.CONTENT_PAD_X, pady=(16, 0))
        filters_frame.grid_columnconfigure(0, weight=1)

        # Primero el desplegable: al crearse coloca lo que hay, y las fichas ya nacen con el ancho de la fila.
        self.__order_menu = OrderMenu(
            filters_frame,
            values=list(self.__order_labels.values()),
            command=self.__on_order_changed,
            width=self.ORDER_W,
            height=GenreChips.CHIP_H,
            corner_radius=Metrics.pill_radius(GenreChips.CHIP_H),
            font=Theme.font(*Theme.T_META),
            text_color=Theme.TXT_2
        )
        self.__order_menu.set(self.__order_labels[self.__order])
        self.__order_menu.grid(row=0, column=1, sticky="ne")

        # El ancho de envuelto se descuenta del que ocupa el control de orden: si
        # las fichas ocuparan la fila entera, la última de cada línea se metería
        # debajo del desplegable.
        self.__chips = GenreChips(filters_frame, self.catalog.genres(), on_change=self.__on_genres_changed,
                                  accent=self.catalog.accent, reserved_width=self.CHIPS_GAP + self.ORDER_W)
        self.__chips.grid(row=0, column=0, sticky="ew", padx=(0, self.CHIPS_GAP))

    def __restore_last_search(self) -> None:
        """Repinta la última búsqueda al volver a entrar en la pestaña.

        No se relanza la petición: lo que se guardó son los resultados, así que
        volver a «Buscar» no vuelve a molestar al sitio.
        """
        last_search = self.catalog.last_search
        if last_search is None:
            return
        self.__query = last_search.request.text
        self.__genres = list(last_search.request.genres)
        self.__order = last_search.request.order

        if self.__query:
            self.__query_entry.insert(0, self.__query)
        self.__chips.set_selected(self.__genres)
        self.__order_menu.set(self.__order_labels[self.__order])
        self.__display_results(last_search, self.__generation)

    # ------------------------------------------------------------------
    # Gestos del usuario
    # ------------------------------------------------------------------
    def __on_query_submitted(self) -> None:
        """Buscar por texto. Vacía los géneros: las dos búsquedas no se combinan.

        Dejar las fichas encendidas mientras se busca por texto enseñaría un
        filtro que no se está aplicando. Manda el último gesto.
        """
        self.__query = self.__query_entry.get().strip()
        if self.__query and self.__chips.selected():
            self.__genres = []
            self.__chips.set_selected([])
        self.__launch_search(page=1)

    def __on_genres_changed(self, genres: List[Enum]) -> None:
        """Filtrar por género. Vacía el texto, por el mismo motivo que el de arriba."""
        self.__genres = genres
        if self.__query:
            self.__query = ""
            self.__query_entry.delete(0, "end")
        self.__launch_search(page=1)

    def __on_order_changed(self, label: str) -> None:
        """Cambia el criterio de orden y relanza la búsqueda por género."""
        for order_value, order_label in self.__order_labels.items():
            if order_label == label:
                self.__order = order_value
                break
        # El orden es del catálogo, no de una búsqueda por texto.
        if self.__query:
            self.__query = ""
            self.__query_entry.delete(0, "end")
        self.__launch_search(page=1)

    def __on_page_changed(self, page: int) -> None:
        """Cada página es una petición nueva: quien trocea es el sitio."""
        self.__launch_search(page=page)

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def __launch_search(self, page: int = 1) -> None:
        """Vacía la rejilla y pide una página de lo que haya elegido."""
        self.__generation += 1
        generation = self.__generation

        # El paginador está al final: sin esto, la página nueva empezaría a verse por donde acababa la otra.
        self.main_window.content_frame._parent_canvas.yview_moveto(0)
        self.__set_status(self.catalog.texts.searching)
        self.__poster_grid.clear()
        self.__displayed.clear()
        self.__pager.set_pages(1, 1)
        # Si no, el «Sin resultados» de la búsqueda anterior se queda debajo del
        # «Buscando animes…» de la nueva.
        self.__clear_empty_state()

        self.catalog.search(SearchRequest(self.__query, tuple(self.__genres), self.__order, page),
                            lambda result: self.__display_results(result, generation))

    def __display_results(self, page: SearchPage, generation: int) -> None:
        """Pinta una página de resultados, o le suma lo que acaba de llegar de otro proveedor."""
        # Dos guardas, y las dos hacen falta: la primera descarta respuestas de
        # búsquedas que ya no son la actual; la segunda, respuestas que llegan
        # cuando el usuario ya se ha ido a otra pestaña y la rejilla no existe
        # (es lo que reventaba con `invalid command name ...!ctkcanvas`).
        if generation != self.__generation:
            return
        if self.__poster_grid is None or not self.__poster_grid.winfo_exists():
            return

        self.catalog.last_search = page
        items = self.catalog.with_library(page.items)
        without_cover = [item for item in items if item.poster_path is None and item.key not in self.__displayed]
        self.__displayed = {item.key: item for item in items}

        self.__poster_grid.extend([self.__poster_item(item) for item in items])
        self.__pager.set_pages(page.last_page, page.request.page, page.open_ended)
        self.__set_status(self.catalog.results_text(page, items))
        self.__refresh_empty_state(page)
        self.catalog.load_covers(without_cover, lambda key, cover: self.__on_cover(key, cover, generation))

    def __on_cover(self, key: str, cover: Image.Image, generation: int) -> None:
        """Pone una carátula que ha llegado después de pintar su celda."""
        if generation == self.__generation and self.__poster_grid is not None and self.__poster_grid.winfo_exists():
            self.__poster_grid.set_poster(key, cover)

    def __set_status(self, text: str) -> None:
        if self.__results_label is not None and self.__results_label.winfo_exists():
            self.__results_label.configure(text=text)

    # ------------------------------------------------------------------
    # Estado vacío
    # ------------------------------------------------------------------
    def __refresh_empty_state(self, page: SearchPage) -> None:
        """Pone o quita el estado vacío según haya resultados o no.

        Se reconstruye en vez de reconfigurarse porque la frase nombra la
        consulta y la acción depende de si lo que estrecha la búsqueda es el
        texto o los géneros.
        """
        self.__clear_empty_state()
        if page.items or page.waiting:
            return

        texts = self.catalog.no_results(page)
        empty_state = EmptyState(
            self.__page,
            texts.message,
            icon=empty_glyph("search"),
            hint=texts.hint,
            action_text=texts.action,
            on_action=self.__clear_search,
            accent=self.catalog.accent
        )
        empty_state.grid(row=4, column=0, pady=(28, 0))
        self.__empty_state = empty_state

    def __clear_empty_state(self) -> None:
        """Quita el estado vacío, si lo hay."""
        if self.__empty_state is not None and self.__empty_state.winfo_exists():
            self.__empty_state.destroy()
        self.__empty_state = None

    def __clear_search(self) -> None:
        """Deja la pestaña como recién abierta: sin texto, sin géneros y sin rejilla."""
        self.__query = ""
        self.__genres = []
        if self.__query_entry is not None and self.__query_entry.winfo_exists():
            self.__query_entry.delete(0, "end")
        self.__chips.set_selected([])
        # Se incrementa la generación para que una respuesta en vuelo no repinte
        # la rejilla que se acaba de vaciar.
        self.__generation += 1
        self.__poster_grid.clear()
        self.__displayed.clear()
        self.__pager.set_pages(1, 1)
        self.catalog.last_search = None
        # Sin estado vacío: la pestaña recién abierta no es «no hay resultados»,
        # es «todavía no has pedido nada». Lo que invita a pedirlo es el campo de
        # arriba, y la línea de estado ya lo dice.
        self.__clear_empty_state()
        self.__set_status(self.catalog.texts.search_intro)

    # ------------------------------------------------------------------
    # Celdas
    # ------------------------------------------------------------------
    def __poster_item(self, item: CatalogItem) -> PosterItem:
        """Traduce un resultado a una celda, con su sello si ya es tuyo."""
        return PosterItem(
            key=item.key,
            title=item.title,
            poster_path=item.poster_path,
            badge=self.catalog.texts.statuses[item.status] if item.status is not None else None,
            badge_status=item.status,
            footer=item.footer,
            data=item.doubt,
            is_adult=item.is_adult
        )

    def __build_doubt(self, cell: ctk.CTkFrame, item: PosterItem) -> Optional[ctk.CTkFrame]:
        """:return: Bajo un resultado que se parece demasiado a otro, la pregunta de si es la misma obra; None si no hay duda."""
        if item.data is None:
            return None
        width, font = Metrics.GRID6_POSTER[0], Theme.font(Theme.T_META[0], True)
        box = ctk.CTkFrame(cell, width=width, height=1, corner_radius=Metrics.RADIUS_CONTROL, fg_color=Theme.TRANSPARENT,
                           border_width=1, border_color=Theme.WARN)
        inner = width - 2 * self.DOUBT_PAD
        ctk.CTkLabel(box, text=Theme.ellipsize(f"¿Es la misma que «{item.data}»?", font, inner - 6, 3), font=font,
                     text_color=Theme.TXT, width=inner, wraplength=inner, justify="left", anchor="w"
                     ).grid(row=0, column=0, columnspan=2, sticky="w", padx=self.DOUBT_PAD, pady=(8, 6))
        for column, (text, is_same) in enumerate((("Sí", True), ("No, es otra", False))):
            ctk.CTkButton(box, text=text, width=1, height=26, corner_radius=Metrics.pill_radius(26), font=Theme.font(*Theme.T_META),
                          fg_color=Theme.CARD, hover_color=Theme.CARD_HOVER, text_color=Theme.TXT, border_width=1,
                          border_color=Theme.LINE, command=lambda answer=is_same: self.__answer_doubt(item.key, answer)
                          ).grid(row=1, column=column, sticky="w", padx=(self.DOUBT_PAD if column == 0 else 6, 0), pady=(0, 9))
        box.grid_columnconfigure(1, weight=1)
        return box

    def __answer_doubt(self, key: str, is_same: bool) -> None:
        # after() porque repintar destruye la celda del botón que se está pulsando.
        page, generation = self.catalog.answer_doubt(key, is_same), self.__generation
        if page is not None:
            self.main_window.after(0, self.__display_results, page, generation)

    def __on_poster_click(self, key: str):
        """Abre la ficha de un resultado."""
        item = self.__displayed.get(key)
        if item is not None:
            self.catalog.open(item)
