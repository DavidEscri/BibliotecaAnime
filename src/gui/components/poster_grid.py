__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.components"
__module__ = "poster_grid.py"
__version__ = "0.9"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Rejilla de pósters: el componente que comparten nuevos, favoritos, finalizados, buscar y «Te puede interesar».

Una celda son hasta cinco piezas: el póster, un sello opcional superpuesto en la
esquina, el título a dos líneas, una fila libre que construye la vista (las
estrellas de «Favoritos») y un pie opcional (el proveedor, en las vistas de
biblioteca). El tamaño del póster es un parámetro, así que la rejilla de
«Nuevos lanzamientos» y la de «Favoritos» son la misma clase con otros
argumentos. El sello, igualmente, es de la rejilla y no de ninguna vista: llega
desde fuera con su texto y su estado, y la rejilla dibuja el glifo.

El número de columnas se calcula del ancho disponible: ``columns_that_fit()``
divide el ancho de la rejilla entre póster + hueco. Por eso la vista tiene que
colocarla con ``sticky="ew"`` — con ``sticky="w"`` la rejilla mediría su propio
contenido y el cálculo no cambiaría nunca de columnas. Las columnas llevan
``weight=1`` y un ``uniform`` común para repartir el sobrante a partes iguales;
ese peso sobrevive a destruir las celdas, así que al encoger hay que quitárselo
a las columnas que dejan de usarse.

Cada celda es un ``CTkFrame`` propio que ocupa una sola fila de la rejilla del
contenedor, así que añadir o quitar una línea de contenido no toca ningún índice.
"""

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from gui.components.media_icons import cover_placeholder
from gui.components.status_pill import StatusPill
from gui.theme import Metrics, Theme
from utils.utils import load_rounded_image, round_image


@dataclass
class PosterItem:
    """Una celda de la rejilla.

    :param key: lo que recibe ``on_click``: el identificador de la obra.
    :param title: título de la obra, a dos líneas.
    :param poster_path: ruta del JPG cacheado. Si no existe, se pinta el
        placeholder gris de ``load_rounded_image()``.
    :param badge: texto del sello superpuesto (el «12 / 12» de finalizados).
        ``None`` no pinta nada.
    :param badge_status: estado cuyo glifo de ``StatusPill.icon()`` va delante de
        ese texto. El hueco que lo separa del texto viene dentro del propio
        dibujo. ``None`` deja el sello con texto solo.
    :param footer: línea de apoyo bajo el título (el proveedor). ``None`` la omite
        y la celda queda más baja.
    :param data: lo que la vista necesite recuperar en ``extra_builder`` sin
        volver a buscarlo por ``key`` (en «Favoritos», el ``LibraryItem``). La
        rejilla no lo mira: solo lo transporta.

    El sello siempre usa la superficie oscura opaca de ``BADGE_BG`` y texto
    blanco, con el color del estado únicamente en el glifo: los pares pastel de
    ``StatusPill`` no se leen sobre un póster claro.
    """
    key: Any
    title: str
    poster_path: Optional[str] = None
    badge: Optional[str] = None
    badge_status: Optional[LibraryStatus] = None
    footer: Optional[str] = None
    data: Any = None


class PosterGrid(ctk.CTkFrame):
    """Rejilla de pósters que ajusta sus columnas al ancho disponible."""

    #: Padding izquierdo con el que la vista debe colocar la rejilla para que el
    #: borde del primer póster caiga en los 28 px de margen del diseño. La celda
    #: ya aporta media separación por lado, así que hay que descontarla.
    OUTER_PAD_X: int = Metrics.CONTENT_PAD_X - Metrics.GRID_GAP_X // 2

    #: Alto del sello superpuesto. El radio es la mitad (píldora = alto / 2).
    BADGE_H: int = 20

    #: Separación del sello a las dos esquinas del póster. Arriba a la
    #: **izquierda**, que es donde lo pone el diseño: es la esquina por la que se
    #: empieza a leer y la que menos tapa de una carátula.
    BADGE_INSET: int = 8

    #: Alto reservado para el título. Dos líneas de `T_UI` más el interlineado:
    #: fijarlo es lo que mantiene alineadas las celdas de una misma fila cuando
    #: unos títulos ocupan una línea y otros dos.
    TITLE_H: int = 38

    #: Grupo ``uniform`` de Tk al que se apuntan todas las columnas para que
    #: repartan el ancho sobrante a partes iguales. El nombre solo tiene que ser
    #: único dentro de este contenedor.
    UNIFORM_GROUP: str = "poster"

    #: Espera antes de repintar tras un cambio de ancho, en milisegundos.
    #: ✅ Medido: repintar 16 celdas cuesta ~350 ms **en el hilo de la interfaz**,
    #: porque cada una abre su JPG y lo reescala con PIL. Arrastrar el borde de la
    #: ventana justo por encima de un límite de columna repintaría a cada tirón y
    #: se notaría. Con esta espera un arrastre entero cuesta **un** repintado, el
    #: de cuando el usuario suelta, y 75 ms no se ven. Solo afecta al
    #: redimensionado: entrar en una vista pinta de inmediato.
    RELAYOUT_DELAY_MS: int = 75

    def __init__(self, parent, columns: int = 6,
                 poster_size: Tuple[int, int] = Metrics.GRID6_POSTER,
                 on_click: Optional[Callable[[Any], None]] = None,
                 extra_builder: Optional[Callable[[ctk.CTkFrame, PosterItem],
                                                  Optional[ctk.CTkBaseClass]]] = None,
                 on_columns_changed: Optional[Callable[[int], None]] = None,
                 max_columns: Optional[int] = None,
                 media: MediaType = MediaType.ANIME,
                 **kwargs):
        """Construye la rejilla.

        :param parent: normalmente ``main_window.content_frame``.
        :param columns: columnas de referencia, usadas mientras la rejilla
            todavía no se puede medir por ancho; de ahí sale también el tamaño
            de página inicial de la vista.
        :param poster_size: tamaño **pintado** del póster, y con él la anchura de
            columna a partir de la cual se decide cuántas caben. La caché en disco
            está a 248 x 372 y se reduce desde ahí.
        :param on_click: recibe el ``key`` del ítem pulsado.
        :param extra_builder: construye la fila libre que va bajo el título.
            Recibe la celda (que es su padre) y el ítem, y devuelve el widget ya
            creado —la rejilla lo coloca— o ``None`` para no poner nada en esa
            celda. Es lo que usa «Favoritos» para las estrellas.

            ⚠️ Ese widget **no hereda el clic de la celda**: los eventos de Tk no
            burbujean, así que un control pulsable ahí dentro (las estrellas) se
            queda con su clic y no abre la ficha. Es justo lo que se busca.
        :param on_columns_changed: aviso de que el ancho da ahora para otro número
            de columnas. **Quien lo pasa se compromete a repintar**: la rejilla no
            vuelve a pintar por su cuenta, porque en las vistas paginadas el número
            de columnas cambia también el tamaño de página y pintar aquí sería
            pintar dos veces. Sin él, la rejilla se recoloca sola con los últimos
            ítems que recibió, que es lo que necesita «Buscar» (allí quien pagina
            es el proveedor, y qué animes trae una página no depende del ancho).
        :param max_columns: tope de columnas aunque quepan más, para una rejilla
            de número fijo de pósters («Te puede interesar»); el ancho sobrante se
            reparte entre ellas. None no pone tope.
        :param media: medio de las obras. Decide el glifo de los sellos y el relleno de
            una carátula que aún no ha llegado.
        """
        super().__init__(parent, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT, **kwargs)

        self.__media = media
        self.__max_columns = max_columns
        #: Columnas del diseño. Solo se usan cuando no hay ancho que medir.
        self.reference_columns = max(1, columns if max_columns is None else min(columns, max_columns))
        #: Columnas que se están pintando ahora mismo.
        self.columns = self.reference_columns
        self.poster_size = poster_size
        self.__on_click = on_click
        self.__extra_builder = extra_builder
        self.__on_columns_changed = on_columns_changed
        #: Lo último que se pintó. Hace falta para recolocarlo al cambiar el ancho
        #: sin obligar a la vista a reconstruir los ítems.
        self.__items: List[PosterItem] = []
        #: Cuántas columnas llevan peso puesto. Los pesos sobreviven a destruir las
        #: celdas, así que hay que saber a cuáles quitárselo al encoger.
        self.__weighted_columns: int = 0
        #: Repintado pendiente por un cambio de ancho, o None si no hay ninguno.
        self.__relayout_job: Optional[str] = None
        #: Las imágenes hay que guardarlas: Tk no mantiene referencia a la imagen
        #: de un widget y el recolector se la llevaría, dejando la celda en blanco.
        self.__images: List[ctk.CTkImage] = []
        #: Póster de cada celda pintada, por ``key``, para cambiarlo con ``set_poster()``.
        self.__poster_labels: Dict[Any, ctk.CTkLabel] = {}
        #: Celda de cada ítem pintado, por ``key``.
        self.__cells: Dict[Any, ctk.CTkFrame] = {}
        #: Pósters llegados después de pintar, por ``key``. Se guarda el dibujo PIL, no
        #: el CTkImage, y sobreviven al repintado por cambio de columnas.
        self.__late_posters: Dict[Any, Image.Image] = {}

        # add="+" y no un bind a secas: CTkBaseClass ya tiene atado su propio
        # <Configure> (mantiene _current_width / _current_height) y sustituirlo lo rompería.
        self.bind("<Configure>", self.__on_configure, add="+")

        # Se resuelve ya, antes de que la vista siga construyendo: el paginador se
        # crea justo después y su tamaño de página sale de estas columnas.
        self.columns = self.columns_that_fit()

    # ------------------------------------------------------------------
    # Columnas
    # ------------------------------------------------------------------
    def columns_that_fit(self) -> int:
        """Cuántas columnas caben en el ancho que la rejilla tiene ahora mismo.

        Una columna ocupa el póster más el hueco entre pósters. El margen
        izquierdo del contenido no entra en la cuenta: la vista coloca la rejilla
        con ``padx=(OUTER_PAD_X, 0)`` y su ancho medido ya lo deja fuera.

        Nunca devuelve menos de 1: con la ventana muy estrecha es preferible que
        la rejilla se salga por la derecha —como ya hacía— a que no pinte nada.
        """
        available = self.__available_width()
        if available <= 0:
            return self.reference_columns
        columns = max(1, available // (self.poster_size[0] + Metrics.GRID_GAP_X))
        return columns if self.__max_columns is None else min(columns, self.__max_columns)

    def __available_width(self) -> int:
        """Ancho útil a escala 1, como el póster y el hueco, o 0 si todavía no hay nada que medir.

        Mientras el widget no está mapeado ``winfo_width()`` vale 1. En ese caso el
        ancho sale del contenedor menos el hueco con el que esta misma clase obliga
        a colocarla: así una vista construida con la ventana ya maximizada nace con
        sus columnas en vez de pintar seis y repintar ocho acto seguido.
        """
        width = self.winfo_width()
        if width > 1:
            return Metrics.to_logical(self, width)
        parent_width = self.master.winfo_width() if self.master is not None else 1
        if parent_width <= 1:
            return 0
        return Metrics.to_logical(self, parent_width) - self.OUTER_PAD_X

    def __on_configure(self, _event=None) -> None:
        """Anota que hay que repintar, pero solo si cambia el número de columnas.

        Redimensionar la ventana dispara decenas de ``<Configure>``. Filtrar por
        columnas descarta casi todos —el reparto del ancho sobrante lo resuelve Tk
        solo, con los pesos— y la espera de ``RELAYOUT_DELAY_MS`` junta los que
        quedan cuando el arrastre cruza un límite de columna.
        """
        if not self.winfo_exists():
            return
        if self.columns_that_fit() == self.columns:
            return
        if self.__relayout_job is not None:
            self.after_cancel(self.__relayout_job)
        self.__relayout_job = self.after(self.RELAYOUT_DELAY_MS, self.__relayout)

    def __relayout(self) -> None:
        """Repinta con el número de columnas que quepa ahora. Va tras la espera."""
        self.__relayout_job = None
        # La rejilla puede haberse destruido durante la espera (otra vista). Un
        # `after` no se cancela solo al destruir el widget: pintar aquí es lo que
        # revienta con `invalid command name ...!ctkcanvas`.
        if not self.winfo_exists():
            return
        columns = self.columns_that_fit()
        if columns == self.columns:
            return
        self.columns = columns
        if self.__on_columns_changed is not None:
            # Quien puso el contenido es quien lo repinta (ver el constructor).
            self.__on_columns_changed(columns)
            return
        self.__render(self.__items)

    def __configure_columns(self, columns: int) -> None:
        """Da peso a las columnas en uso y se lo quita a las que dejaron de estarlo."""
        for column in range(columns):
            self.grid_columnconfigure(column, weight=1, uniform=self.UNIFORM_GROUP)
        # La configuración de rejilla sobrevive a destruir los hijos, y una
        # columna con peso y sin widgets sigue reclamando su parte del ancho.
        for column in range(columns, self.__weighted_columns):
            self.grid_columnconfigure(column, weight=0, uniform="")
        self.__weighted_columns = columns

    # ------------------------------------------------------------------
    # Pintado
    # ------------------------------------------------------------------
    def show(self, items: List[PosterItem]) -> None:
        """Repinta la rejilla entera con estos ítems. Sustituye a los anteriores."""
        self.columns = self.columns_that_fit()
        self.__render(items)

    def extend(self, items: List[PosterItem]) -> None:
        """Como ``show()``, pero deja en su sitio las celdas que ya están y siguen igual.

        :param items: Los ítems pintados, en el mismo orden, y los nuevos detrás. Si no
            empieza por los que hay, se repinta entera.
        """
        shown = self.__items
        if (not shown or self.columns != self.columns_that_fit()
                or [item.key for item in items[:len(shown)]] != [item.key for item in shown]):
            self.show(items)
            return
        self.__items = items
        for index, item in enumerate(items):
            if index < len(shown):
                previous = shown[index]
                if ((item.title, item.badge, item.footer, item.data)
                        == (previous.title, previous.badge, previous.footer, previous.data)):
                    continue
                self.__cells[item.key].destroy()
            self.__build_cell(item, index // self.columns, index % self.columns)

    def clear(self) -> None:
        """Destruye las celdas y suelta las imágenes."""
        self.__clear_cells()
        self.__items = []
        self.__late_posters.clear()

    def set_poster(self, key: Any, image: Image.Image) -> None:
        """Pone el póster de una celda que se pintó sin él, porque había que bajarlo.

        :param key: ``key`` del ítem.
        :param image: Póster ya cargado, a cualquier tamaño: se reduce al de la rejilla.
        """
        self.__late_posters[key] = image
        poster_label = self.__poster_labels.get(key)
        if poster_label is None or not poster_label.winfo_exists():
            return
        poster = round_image(image, self.poster_size, Metrics.RADIUS_POSTER)
        self.__images.append(poster)
        poster_label.configure(image=poster)

    def destroy(self) -> None:
        """Destruye la rejilla soltando sus imágenes, porque la vista conserva la referencia a ella."""
        self.__images.clear()
        self.__items = []
        self.__poster_labels.clear()
        self.__cells.clear()
        self.__late_posters.clear()
        super().destroy()

    def __render(self, items: List[PosterItem]) -> None:
        self.__clear_cells()
        self.__items = items
        self.__configure_columns(self.columns)
        for index, item in enumerate(items):
            self.__build_cell(item, index // self.columns, index % self.columns)

    def __clear_cells(self) -> None:
        # winfo_children() de un CTkFrame no incluye su canvas interno —CustomTkinter
        # lo filtra—, así que esto destruye las celdas y nada más. Si lo incluyera se
        # llevaría por delante el <Configure> de arriba, que va atado a ese canvas.
        for widget in self.winfo_children():
            widget.destroy()
        self.__images.clear()
        self.__poster_labels.clear()
        self.__cells.clear()

    def __build_cell(self, item: PosterItem, row: int, column: int) -> None:
        """Construye y coloca una celda completa: póster, sello, título, fila libre y pie."""
        gap_x = Metrics.GRID_GAP_X // 2
        cell = ctk.CTkFrame(self, fg_color=Theme.TRANSPARENT)
        # sticky="n" y no "nw": con las columnas repartiéndose el ancho sobrante,
        # dejar la celda centrada en la suya es lo que convierte ese sobrante en
        # huecos iguales en vez de acumularlo entero al final de la fila.
        cell.grid(row=row, column=column, padx=gap_x, pady=(0, Metrics.GRID_GAP_Y), sticky="n")
        cell.grid_columnconfigure(0, minsize=self.poster_size[0])
        self.__cells[item.key] = cell

        late_poster = self.__late_posters.get(item.key)
        if late_poster is not None:
            image = round_image(late_poster, self.poster_size, Metrics.RADIUS_POSTER)
        elif item.poster_path is None and self.__media is MediaType.MANGA:
            image = cover_placeholder(self.poster_size, Metrics.RADIUS_POSTER)
        else:
            image = load_rounded_image(item.poster_path or "", self.poster_size, Metrics.RADIUS_POSTER)
        self.__images.append(image)
        # font= aunque no lleve texto: sin él, CTkLabel crea su propio CTkFont, que
        # muere en el hilo que recoja la basura, y su __del__ llama a Tcl desde ahí:
        # si ese hilo está arrancando, el de Tk espera por él y se bloquean los dos.
        poster_label = ctk.CTkLabel(cell, text="", image=image, font=Theme.font(*Theme.T_UI))
        poster_label.grid(row=0, column=0)
        self.__poster_labels[item.key] = poster_label

        if item.badge:
            # El glifo se crea aquí y no en la vista: un CTkImage que sobrevive a su
            # widget lo retiene, con la celda entera, mientras la vista guarde el ítem.
            badge_icon = (StatusPill.icon(item.badge_status, media=self.__media)
                          if item.badge_status is not None else None)
            badge_label = ctk.CTkLabel(
                poster_label,
                text=item.badge,
                image=badge_icon,
                # Con imagen y texto a la vez hay que decir dónde va cada uno:
                # por defecto CTkLabel los superpone (compound="center") y el
                # glifo saldría debajo de la cifra.
                compound="left",
                height=self.BADGE_H,
                corner_radius=Metrics.pill_radius(self.BADGE_H),
                font=Theme.font(*Theme.T_META),
                fg_color=Theme.BADGE_BG,
                text_color=Theme.BADGE_INK
            )
            if badge_icon is not None:
                self.__images.append(badge_icon)
            # place() y no grid: el sello se superpone al póster, no ocupa sitio.
            # Mezclar los dos gestores en el mismo contenedor es lo que produce
            # widgets que no aparecen o que se comen a sus hermanos.
            badge_label.place(relx=0.0, rely=0.0, x=self.BADGE_INSET, y=self.BADGE_INSET,
                              anchor="nw")

        # ellipsize() y no solo wraplength: wraplength envuelve todas las líneas
        # que haga falta y el CTkLabel crece por encima de su `height`, así que un
        # título de tres líneas desnivelaba la fila entera.
        title_font = Theme.font(*Theme.T_UI)
        title_label = ctk.CTkLabel(
            cell,
            text=Theme.ellipsize(item.title, title_font, self.poster_size[0], 2),
            font=title_font,
            text_color=Theme.TXT_2,
            wraplength=self.poster_size[0],
            height=self.TITLE_H,
            justify="center",
            anchor="n"
        )
        title_label.grid(row=1, column=0, sticky="ew", pady=(8, 0))

        clickable = [cell, poster_label, title_label]

        # La fila libre y el pie se numeran sobre la marcha: si una vista no pone
        # fila libre, el pie sube a la fila 2 y la celda no deja un hueco vacío.
        next_row = 2
        if self.__extra_builder is not None:
            extra_widget = self.__extra_builder(cell, item)
            if extra_widget is not None:
                extra_widget.grid(row=next_row, column=0, pady=(7, 0))
                next_row += 1

        if item.footer:
            footer_label = ctk.CTkLabel(
                cell,
                text=item.footer,
                font=Theme.font(*Theme.T_META),
                text_color=Theme.TXT_3,
                anchor="n"
            )
            footer_label.grid(row=next_row, column=0, sticky="ew", pady=(4, 0))
            clickable.append(footer_label)

        if self.__on_click is None:
            return
        # Los eventos de Tk no burbujean desde los hijos: hay que atar el clic a
        # cada pieza de la celda, no solo al marco.
        for widget in clickable:
            widget.bind("<Button-1>", lambda _event, key=item.key: self.__on_click(key))
            widget.configure(cursor="hand2")
