__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "start_view.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""«Inicio»: lo primero que se ve, con lo tuyo de los dos medios.

Se pinta solo con lo guardado, así que no espera a la red. Lo que llega después cambia
textos y sellos en su sitio, nunca el tamaño de nada ni qué tarjetas hay: quien ya está
mirando la pantalla no puede encontrarse con que se le mueve lo que iba a pulsar. Lo que
no quepa así se ve en la visita siguiente.

No importa nada del manga: recibe su biblioteca con ``add_library()`` cuando la hay.
"""

from dataclasses import dataclass
from itertools import chain, zip_longest
from typing import Dict, List, Optional, Sequence, Tuple

import customtkinter as ctk

from APIs.common.models import MediaType
from gui.components.empty_state import EmptyState, glyph as empty_glyph
from gui.components.media_icons import manga_nav_icon
from gui.components.start_boards import NewsBoard, NewsColumn, PendingBoard, ResumeBoard
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem, NewsItem, ResumeItem, StartContent
from gui.media_mode import MANGA_ENABLED, MEDIA_ACCENTS, START_TITLE, DestinationKey
from gui.media_source import LibrarySource
from gui.theme import Metrics, Theme
from utils.buttons.utilsButtons import SidebarButton

#: Obras a medias que se ofrecen.
_RESUME_LIMIT = 6
#: Las pendientes que se preparan: más de las que caben en la pantalla más ancha.
_PENDING_LIMIT = 24
#: Espera antes de repintar lo que va llegando.
_REPAINT_DELAY_MS = 40


@dataclass(frozen=True)
class _StartState:
    """Todo lo que pinta «Inicio», que es también su firma."""

    subtitle: str
    #: Por qué no se sabe si ha salido algo nuevo, o None si no ha fallado nada.
    problem: Optional[str]
    resume: Tuple[ResumeItem, ...]
    #: Vacío si no hay nada que seguir en ningún medio.
    news: Tuple[NewsColumn, ...]
    #: Filas que caben en cada columna: las que hagan falta, y una aunque no haya nada.
    news_rows: int
    pending: Tuple[LibraryItem, ...]


def _alternate(groups: Sequence[Sequence]) -> List:
    """:return: Uno de cada grupo por turnos, hasta acabarlos todos."""
    return [item for item in chain.from_iterable(zip_longest(*groups)) if item is not None]


class StartView(SidebarButton):
    """La vista. Es una sola para los dos medios, y abrir algo de uno pasa la barra a él."""

    def __init__(self, main_window):
        """
        :param main_window: Hub de la aplicación.
        """
        super().__init__(START_TITLE, self.show_frame, lambda size: manga_nav_icon(DestinationKey.START, size))
        self.__main_window = main_window
        self.__libraries: Dict[MediaType, LibrarySource] = {}
        self.__page: Optional[ctk.CTkFrame] = None
        self.__painted: Optional[_StartState] = None
        self.__problem: Optional[str] = None
        #: True cuando ya ha contestado alguien: hasta entonces no se pregunta nada más.
        self.__is_connected: bool = False
        self.__repaint_job: Optional[str] = None
        self.__header: Optional[ViewHeader] = None
        self.__notice: Optional[ctk.CTkFrame] = None
        self.__resume_board: Optional[ResumeBoard] = None
        self.__news_board: Optional[NewsBoard] = None
        self.__pending_board: Optional[PendingBoard] = None

    # ------------------------------------------------------------------
    # Lo que le cuenta el hub
    # ------------------------------------------------------------------
    def add_library(self, library: LibrarySource) -> None:
        """Suma la biblioteca de un medio."""
        self.__libraries[library.media] = library
        library.subscribe(lambda _item: self.__repaint_soon())
        if self.__is_connected:
            library.check_news()

    def set_connection(self, problem: Optional[str]) -> None:
        """Recibe cómo ha ido la petición de una portada. La primera vez que va bien, mira si ha salido algo.

        :param problem: Por qué ha fallado, en una frase; None si han contestado.
        """
        if problem is None and self.__is_connected:
            # Otra portada, por ejemplo la de otro proveedor: lo que se sigue ya se ha mirado.
            return
        retried, self.__problem = self.__problem is not None, problem
        self.__is_connected = problem is None
        if self.__painted is not None and self.__painted.problem == problem is not None:
            # Se ha reintentado y sigue igual: para lo pintado no hay cambio, pero el botón está esperando.
            self.__show_notice(problem)
        self.__repaint()
        if problem is None:
            for library in self.__libraries.values():
                library.check_news(retry=retried)

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def show_frame(self) -> None:
        """Enseña «Inicio» con lo que hay guardado ahora mismo."""
        state = self.__read_state()
        page = self.__main_window.show_view(self, state)
        if page is not None:
            self.__page, self.__painted = page, state
            self.__build(page, state)
        else:
            for board in (self.__resume_board, self.__news_board, self.__pending_board):
                if board is not None:
                    board.refresh_hover()
        if self.__is_connected:
            for library in self.__libraries.values():
                library.check_news()

    def __read_state(self, painted: Optional[_StartState] = None) -> _StartState:
        """Lee las bibliotecas. No sale a la red.

        :param painted: Si se da, se conservan sus tarjetas y su orden, y solo cambia lo que dicen.
        """
        contents = {media: library.start_content() for media, library in self.__libraries.items()}
        resume = self.__sorted_resume(contents)
        pending = _alternate([content.pending for content in contents.values()])
        if painted is None:
            resume, pending = resume[:_RESUME_LIMIT], pending[:_PENDING_LIMIT]
        else:
            fresh_resume = {(card.item.media, card.item.key): card for card in resume}
            fresh_pending = {(item.media, item.key): item for item in pending}
            resume = [fresh_resume.get((card.item.media, card.item.key), card) for card in painted.resume]
            pending = [fresh_pending.get((item.media, item.key), item) for item in painted.pending]
        has_something = any(content.resume or content.pending or content.ongoing for content in contents.values())
        news = self.__news_columns(contents) if has_something else ()
        if painted is not None:
            rows = painted.news_rows
        else:
            # Un hueco con botón, el de la invitación, necesita el alto de dos.
            needed = [2 if column.empty_action is not None else len(column.rows) for column in news]
            rows = min(Metrics.START_NEWS_ROWS, max(1, *needed)) if needed else 1
        return _StartState(self.__subtitle(contents), self.__problem, tuple(resume), news, rows, tuple(pending))

    def __sorted_resume(self, contents: Dict[MediaType, StartContent]) -> List[ResumeItem]:
        """:return: Lo que está a medias en los dos medios: lo último que se abrió y, detrás, el resto por turnos."""
        opened = {pair: index for index, pair in enumerate(self.__main_window.user_persistence.get_last_opened_media())}
        rank = lambda card: opened.get((card.item.media.value, card.item.key))
        recent = [card for content in contents.values() for card in content.resume if rank(card) is not None]
        rest = [[card for card in content.resume if rank(card) is None] for content in contents.values()]
        return [*sorted(recent, key=rank), *_alternate(rest)]

    def __subtitle(self, contents: Dict[MediaType, StartContent]) -> str:
        """:return: «6 animes y 6 mangas a medias»."""
        parts = []
        for media, content in contents.items():
            if content.ongoing:
                texts = self.__libraries[media].texts
                parts.append(f"{content.ongoing} {texts.one_work if content.ongoing == 1 else texts.many_works}")
        return f"{' y '.join(parts)} a medias" if parts else "Lo tuyo, al abrir la aplicación"

    def __news_columns(self, contents: Dict[MediaType, StartContent]) -> Tuple[NewsColumn, ...]:
        columns = []
        for media, content in contents.items():
            texts = self.__libraries[media].texts
            if media is MediaType.MANGA and not content.has_works:
                columns.append(self.__invitation())
                continue
            title, text = texts.no_news_title, texts.no_news_text
            if self.__problem is not None:
                title, text = "No se ha podido mirar", "Cuando vuelva la conexión, aquí saldrá lo nuevo de lo que sigues."
            columns.append(NewsColumn(media, texts.units, content.news, title, text))
        if MANGA_ENABLED and MediaType.MANGA not in contents:
            columns.append(self.__invitation())
        return tuple(columns)

    @staticmethod
    def __invitation() -> NewsColumn:
        """:return: Lo que ve en el sitio del manga quien no ha leído ninguno."""
        return NewsColumn(MediaType.MANGA, "", (), "También puedes leer manga",
                          "Está al otro lado del título: pulsa «Manga» cuando quieras. Aquí aparecerá lo que empieces.",
                          "Ver los mangas")

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build(self, page: ctk.CTkFrame, state: _StartState) -> None:
        self.__notice = self.__resume_board = self.__news_board = self.__pending_board = None
        self.__header = ViewHeader(page, START_TITLE, state.subtitle)
        self.__header.grid(row=0, column=0, sticky="ew")
        self.__show_notice(state.problem)
        if not (state.resume or state.news or state.pending):
            self.__build_empty(page)
            return
        width, row = self.__content_width(page), 2
        if state.resume:
            self.__resume_board = ResumeBoard(page, state.resume, self.__continue, self.__hide, width)
            row = self.__place(page, row, "Sigue donde lo dejaste", self.__resume_board)
        if state.news:
            self.__news_board = NewsBoard(page, state.news, state.news_rows, self.__open, self.__main_window.set_mode, width)
            row = self.__place(page, row, "Ha salido algo nuevo", self.__news_board, "De lo que sigues y de tus pendientes")
        if state.pending:
            self.__pending_board = PendingBoard(page, state.pending, self.__open, width)
            self.__place(page, row, "Pendientes de empezar", self.__pending_board)

    @staticmethod
    def __content_width(page: ctk.CTkFrame) -> int:
        """:return: Ancho útil de la página, a escala 1."""
        width = page.winfo_width()
        available = Metrics.to_logical(page, width) if width > 1 else Metrics.WINDOW_W - Metrics.SIDEBAR_W
        return available - 2 * Metrics.CONTENT_PAD_X

    @staticmethod
    def __place(page: ctk.CTkFrame, row: int, title: str, board: ctk.CTkFrame, detail: str = "") -> int:
        """Coloca una parte bajo su título.

        :param row: Primera fila libre.
        :param detail: Aclaración a la derecha del título.
        :return: La siguiente fila libre.
        """
        heading = ctk.CTkFrame(page, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        heading.grid(row=row, column=0, sticky="w", padx=Metrics.CONTENT_PAD_X, pady=(0, 11))
        ctk.CTkLabel(heading, text=title, font=Theme.font(*Theme.T_SECTION), text_color=Theme.TXT, height=24).grid(row=0, column=0)
        if detail:
            ctk.CTkLabel(heading, text=detail, font=Theme.font(*Theme.T_SUB), text_color=Theme.TXT_3, height=24
                         ).grid(row=0, column=1, padx=(12, 0), pady=(3, 0))
        board.grid(row=row + 1, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(0, 26))
        return row + 2

    def __build_empty(self, page: ctk.CTkFrame) -> None:
        """Lo que ve quien aún no ha guardado nada."""
        media = self.__main_window.current_media
        library = self.__libraries.get(media, self.__libraries[MediaType.ANIME])
        EmptyState(
            page, "Aquí verás lo tuyo",
            hint="Lo que empieces, lo que dejes pendiente y lo que vaya saliendo de lo que sigues.",
            action_text=f"Ir a {library.texts.titles[DestinationKey.HOME]}",
            on_action=lambda: self.__main_window.navigate_to(DestinationKey.HOME),
            accent=MEDIA_ACCENTS[media]
        ).grid(row=2, column=0, pady=(60, 0))

    def __show_notice(self, problem: Optional[str]) -> None:
        """Pone o quita la franja que dice que no se ha podido preguntar."""
        if self.__notice is not None:
            self.__notice.destroy()
            self.__notice = None
        if problem is None:
            return
        self.__notice = ctk.CTkFrame(self.__page, width=1, height=1, corner_radius=10, border_width=1, border_color=Theme.WARN,
                                     fg_color=Theme.TRANSPARENT)
        self.__notice.grid(row=1, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(0, 16))
        self.__notice.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.__notice, text="", image=empty_glyph("offline", 18, Theme.WARN), font=Theme.font(*Theme.T_UI)
                     ).grid(row=0, column=0, padx=(16, 12), pady=11)
        ctk.CTkLabel(self.__notice, text=f"{problem} Lo tuyo sigue aquí; no sabemos si ha salido algo nuevo.",
                     font=Theme.font(*Theme.T_UI), text_color=Theme.TXT, anchor="w", justify="left").grid(row=0, column=1, sticky="w")
        button = ctk.CTkButton(self.__notice, text="Reintentar", width=98, height=32, corner_radius=9,
                               font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.CARD, hover_color=Theme.CARD_HOVER,
                               text_color=Theme.TXT, border_width=1, border_color=Theme.LINE)
        button.configure(command=lambda: self.__retry(button))
        button.grid(row=0, column=2, padx=(12, 15), pady=11)

    # ------------------------------------------------------------------
    # Lo que llega después
    # ------------------------------------------------------------------
    def __repaint_soon(self) -> None:
        """Repinta una vez aunque avisen de varias obras seguidas."""
        if self.__repaint_job is None:
            self.__repaint_job = self.__main_window.after(_REPAINT_DELAY_MS, self.__repaint)

    def __repaint(self) -> None:
        """Pone al día lo que se está viendo, sin mover nada. Escondida no hace falta: al volver se relee."""
        self.__repaint_job = None
        if self.__painted is None or not self.__main_window.is_view_shown(self):
            return
        state, previous = self.__read_state(self.__painted), self.__painted
        if bool(state.news) != bool(previous.news):
            # No había nada en ninguna biblioteca y ahora sí, o al revés: es otra pantalla.
            self.show_frame()
            return
        if state == previous:
            return
        self.__painted = state
        self.__main_window.keep_view_signature(self, state)
        if state.subtitle != previous.subtitle:
            self.__header.set_subtitle(state.subtitle)
        if state.problem != previous.problem:
            self.__show_notice(state.problem)
        if self.__resume_board is not None:
            self.__resume_board.show(state.resume)
        if self.__news_board is not None:
            self.__news_board.show(state.news)
        if self.__pending_board is not None:
            self.__pending_board.show(state.pending)

    def __retry(self, button: ctk.CTkButton) -> None:
        button.configure(text="Probando…", state="disabled")
        self.__main_window.retry_connection()

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def __continue(self, media: MediaType, key: str) -> None:
        """Abre una obra por donde se dejó: el episodio que toca, o el lector en su página."""
        self.__open(media, key, at_next=True)

    def __open(self, media: MediaType, key: str, at_next: bool = False) -> None:
        """Abre la ficha de una obra, pasando antes a su medio si no es el que está puesto."""
        if media is self.__main_window.current_media:
            self.__libraries[media].open(key, at_next)
            return
        title = next(item.title for item in self.__items() if (item.media, item.key) == (media, key))
        self.__main_window.enter_media(media, waiting_for=title, active=DestinationKey.START)
        self.__libraries[media].open(key, at_next, on_failed=lambda: self.__main_window.navigate_to(DestinationKey.START))

    def __items(self) -> List[LibraryItem]:
        """:return: Todas las obras que se están enseñando."""
        news: List[NewsItem] = [row for column in self.__painted.news for row in column.rows]
        return [*(card.item for card in self.__painted.resume), *(row.item for row in news), *self.__painted.pending]

    def __hide(self, media: MediaType, key: str) -> None:
        """Quita una tarjeta. Es lo que ha pedido el usuario, así que las demás sí se recolocan."""
        self.__libraries[media].hide_from_resume(key)
        self.show_frame()
