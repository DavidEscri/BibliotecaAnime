__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "main_window.py"
__version__ = "0.20"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import copy
import ctypes
import os
import sys
import threading
import time
import tkinter
import customtkinter as ctk

from tkinter import messagebox
from ctypes import wintypes
from dataclasses import dataclass
from typing import Any, Callable, Dict, Hashable, List, Optional, Sequence, Tuple

from APIs.anime.animeav1.animeav1 import AnimeAV1Singleton
from APIs.anime.animeflv.animeflv import AnimeFLVSingleton
from APIs.anime.jkanime.jkanime import JKAnimeSingleton
from APIs.common.animeProviderMgr import AnimeProviderManagerSingleton, AnimeProviderManager
from APIs.common.models import AnimeInfo, AnimeOrderFilter, AnimeProviderId, MediaType
from APIs.common.provider_base import ProviderRegistry
from APIs.metadata.anilist import AniListClient
from dataPersistence.animesPersistence import AnimesPersistenceSingleton, AnimesPersistence, AnimeRecord
from dataPersistence.userPersistence import UserPersistenceSingleton, UserPersistence
from gui.sidebarButtons.favouriteAnimes.favouriteAnimes import FavouritesButton
from gui.sidebarButtons.finishedAnimes.finishedAnimes import FinishedAnimeButton
from gui.sidebarButtons.pendingAnimes.pendingAnimes import PendingAnimeButton
from gui.sidebarButtons.recentAnimes.recentAnimes import RecentAnimeButton
from gui.sidebarButtons.searchAnimes.searchAnimes import SearchButton
from gui.sidebarButtons.watchingAnimes.watchingAnimes import WatchingAnimeButton
from gui.anime_source import AnimeCatalogSource, AnimeLibrarySource
from gui.components.blurred_popup import repaint
from gui.components.counterpart_panel import CounterpartPanel, PanelActions, PanelState, PanelStatus
from gui.components.empty_state import EmptyState
from gui.components.media_icons import manga_nav_icon
from gui.components.settings_popup import SettingsPopup
from gui.components.sheet_header import SheetHeader
from gui.components.sidebar import Sidebar
from gui.components.toast import Toast
from gui.components.view_header import ViewHeader
from gui.components.window_cover import WindowCover
from gui.episode_news import EpisodeNews
from gui.episode_refresher import EpisodeRefresher
from gui.franchise_service import FranchiseService
from gui.media_mode import MANGA_ENABLED, MANGA_TITLES, DestinationKey, MediaContext, has_mangas, is_manga_known
from gui.media_source import SearchPage
from gui.sheet_history import BackLink, SheetVisit
from gui.start_view import StartView
from gui.theme import ANIME_ACCENT, MANGA_ACCENT, Metrics, Theme

from utils.buttons.utilsButtons import SidebarButton
from utils.threads import collect_only_on_tk, start_thread
from utils.utils import get_resource_path, download_animes_poster


@dataclass
class ViewPage:
    """Página conservada de una vista: su marco y la firma de lo que tiene pintado."""

    frame: ctk.CTkFrame
    signature: Any


@dataclass(frozen=True)
class _Panel:
    """Lo que ocupa la columna de contenido encima de la vista, o en su lugar."""

    frame: ctk.CTkFrame
    owner: Any
    #: Para lo que el dueño tenga en marcha. El marco lo retira el hub después.
    close: Callable[[], None]
    #: Lo reajusta al cambiar el tamaño de la ventana.
    relayout: Callable[[], None]
    #: Si tapa la vista entera, en vez de dejarla debajo, encogida.
    hides_content: bool


@dataclass(frozen=True)
class _FullscreenRestore:
    """Lo que hay que devolver a su sitio al salir de la pantalla completa."""

    panel: _Panel
    geometry: str
    was_zoomed: bool
    sidebar_minsize: int


class MainWindow(ctk.CTk):
    """Ventana principal y hub compartido de la aplicación.

    Mantiene el contenido, la barra lateral, las listas de animes cacheadas,
    la persistencia y el gestor de proveedores; cada vista recibe la instancia
    y muta ese estado directamente.
    """

    MAIN_WINDOW_ANCHO = 1440
    MAIN_WINDOW_LARGO = 910

    #: Lo que se espera antes de decir que se está abriendo: casi siempre termina antes, y sería un parpadeo.
    LOADING_TEXT_DELAY_MS = 400
    #: Lo que se deja a Tk para dibujar «Inicio» antes de salir a la red: atiende lo que llega de un hilo antes que
    #: a dibujar, y una respuesta rápida retrasaría la primera pantalla.
    HOME_REQUEST_DELAY_MS = 60
    #: Lo que se espera desde que se ve «Inicio» para preparar el manga: que antes esté servido lo que se está mirando.
    MANGA_AHEAD_DELAY_MS = 5000
    #: Veces que insiste el hilo de arranque en entregar lo leído. Cada una espera hasta 1 s a que empiece el bucle de Tk.
    STARTUP_ATTEMPTS = 30
    #: Lo que se deja a Tk para dibujar lo que Windows le ha pedido repintar, antes de retratar la ventana.
    REPAINT_MS = 20
    #: Desde aquí Windows repinta la barra de título en cuanto se le cambia el tono.
    WINDOWS_11_BUILD = 22000

    #: True mientras falte mostrar por primera vez una ventana que no cabe a su
    #: tamaño de diseño. De clase, porque CTk puede llamar a deiconify() al construirse.
    __start_maximized: bool = False
    #: Los ajustes, si están abiertos. De clase por lo mismo: el tema puede cambiar al construirse.
    __settings: Optional[SettingsPopup] = None

    def __init__(self):
        self.user_persistence: UserPersistence = UserPersistenceSingleton()
        self.user_persistence.start()
        #: Tema elegido: "system", "light" o "dark". Se pone antes de crear la ventana, para que nazca con él.
        self.__theme: str = self.user_persistence.get_appearance()
        ctk.set_appearance_mode(self.__theme)
        #: Si se enseña el contenido para adultos, que solo hay en el manga.
        self.__shows_adults: bool = MANGA_ENABLED and self.user_persistence.get_shows_adults()
        self.__toast: Optional[Toast] = None
        super().__init__()
        collect_only_on_tk(self)
        self.__config_main_window()
        self.__config_main_frames()

        self.animes_persistence: AnimesPersistence = AnimesPersistenceSingleton()
        self.anime_provider_mgr: AnimeProviderManager = AnimeProviderManagerSingleton()
        # El orden de registro es el orden del fallback.
        self.anime_provider_mgr.register(AnimeAV1Singleton(), default=True)
        self.anime_provider_mgr.register(JKAnimeSingleton())
        self.anime_provider_mgr.register(AnimeFLVSingleton())

        # Proveedor fijado con el pin. None = sin preferencia guardada, en cuyo
        # caso manda el predeterminado del registro.
        self.__pinned_provider_id: AnimeProviderId | None = None
        # Predeterminado del registro antes de aplicar ninguna preferencia: es la
        # referencia contra la que se decide si el desplegable está desviado, y
        # hay que capturarlo antes de que __apply_saved_provider_preference() lo
        # sobrescriba con set_default().
        self.__registry_default_provider_id: AnimeProviderId | None = self.anime_provider_mgr.get_default_provider_id()
        self.__apply_saved_provider_preference()

        # Evita que dos cambios de proveedor seguidos lancen hilos que se pisen
        # al escribir self.recent_animes.
        self.__reloading_recent_animes: bool = False
        # Se incrementa en cada recarga: la precarga en segundo plano comprueba que
        # su generación sigue vigente antes de escribir en la lista.
        self.__recent_animes_generation: int = 0

        self.__recent_animes_button: RecentAnimeButton | None = None

        #: Medio de la barra. Se arranca en el último que se usó.
        self.__media: MediaType = self.__starting_media()
        self.__contexts: Dict[MediaType, MediaContext] = {}
        #: Todo lo del manga. No existe hasta que se entra en ese modo o se prepara por adelantado.
        self.__manga: Any = None
        #: Vista de manga que se ha pulsado mientras se preparaba.
        self.__wanted_manga_view: DestinationKey = DestinationKey.HOME
        self.__is_opening_manga: bool = False
        #: Quién espera a que el modo manga esté preparado, sin haber entrado en él.
        self.__manga_waiters: List[Callable[[Any], None]] = []
        #: True si se ha llegado al anime por la ficha de un manga y su portada aún no se ha pedido.
        self.__is_anime_home_pending: bool = False
        #: True si los estrenos de anime aún no han llegado: se piden con «Inicio» ya a la vista.
        self.is_waiting_for_recent_animes: bool = False
        self.__saving_lock = threading.Lock()
        #: Quién tenía el teclado al abrir los ajustes, para devolvérselo.
        self.__focus_before_settings: Optional[tkinter.Misc] = None
        #: Sube con cada gesto que lleva a otro sitio: una ficha que llega con un número viejo ya no se quiere.
        self.__navigation: int = 0
        #: La ficha que se está esperando, para no pedirla otra vez si se insiste en ella.
        self.__awaited_sheet: Optional[Hashable] = None

        self.recent_animes: List[AnimeRecord | AnimeInfo] = []
        self.favourite_animes: List[AnimeRecord] = []
        self.finished_animes: List[AnimeRecord] = []
        self.watching_animes: List[AnimeRecord] = []
        self.pending_animes: List[AnimeRecord] = []
        self.last_search_instance: SearchPage | None = None
        self.images_path = get_resource_path("resources/images/recent_animes")
        # Antes que las vistas: los usan, y se suscriben al refresco al construirse.
        self.episode_news: EpisodeNews = EpisodeNews(self.user_persistence)
        self.episode_refresher: EpisodeRefresher = EpisodeRefresher(self, self.anime_provider_mgr,
                                                                    self.animes_persistence)
        self.franchise_service: FranchiseService = FranchiseService(self, self.anime_provider_mgr)
        #: Uno para los dos medios: el límite de peticiones de AniList es de toda la aplicación. Crearlo no pide nada.
        self.anilist: AniListClient = AniListClient()
        #: En qué orden recomienda «Te puede interesar» del anime. Vale para las demás fichas de la sesión.
        self.recommended_order: AnimeOrderFilter = AnimeOrderFilter.POPULARIDAD

        #: «Inicio», que es la misma vista en los dos medios.
        self.start_view: StartView = StartView(self)

        self.load_sidebar_buttons()
        self.protocol("WM_DELETE_WINDOW", self.__on_close)
        self.__bind_window_configure()
        self.__open_libraries()

    def deiconify(self) -> None:
        """Muestra la ventana; la primera vez, maximizada si el tamaño de diseño no cabe en la pantalla.

        Se hace aquí porque mainloop() oculta la ventana y la vuelve a mostrar al
        entrar, lo que deshace un maximizado anterior. Con ``after()`` se pintaría
        antes de que el bucle atienda al hilo de arranque, que falla si espera más de 1 s.
        """
        if self.__start_maximized:
            self.__start_maximized = False
            self.state("zoomed")
            return
        super().deiconify()

    def __config_main_window(self) -> None:
        """Configura tamaño, posición e icono de la ventana principal."""
        self.title("Mi Biblioteca")
        # geometry() escala el tamaño pero no la posición, que va en píxeles
        # físicos, igual que las medidas de la pantalla.
        scaling = self._get_window_scaling()
        width, height = round(self.MAIN_WINDOW_ANCHO * scaling), round(self.MAIN_WINDOW_LARGO * scaling)
        left, top, right, bottom = self.__work_area()
        free_height = bottom - top - self.__title_bar_height()
        if width <= right - left and height <= free_height:
            x = int((self.winfo_screenwidth() / 2) - (width / 2))
            y = int((self.winfo_screenheight() / 2) - (height / 2))
            self.geometry(f"{self.MAIN_WINDOW_ANCHO}x{self.MAIN_WINDOW_LARGO}+{x}+{y}")
        else:
            self.__start_maximized = True
            # El tamaño al que vuelve al restaurarla: lo que quepa del de diseño.
            width, height = min(width, right - left), min(height, free_height)
            self.geometry(f"{int(width / scaling)}x{int(height / scaling)}"
                          f"+{left + (right - left - width) // 2}+{top + (free_height - height) // 2}")
        self.iconbitmap(get_resource_path("resources/images/utils/app_icon.ico"))
        self.configure(fg_color=Theme.BG)

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure((0, 1, 2), weight=1)

    def __work_area(self) -> Tuple[int, int, int, int]:
        """:return: (izquierda, arriba, derecha, abajo) de la pantalla principal sin la barra de tareas."""
        rect = wintypes.RECT()
        # 0x30 = SPI_GETWORKAREA.
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

    @staticmethod
    def __title_bar_height() -> int:
        """:return: Alto en píxeles de la barra de título, que geometry() no cuenta."""
        # SM_CYCAPTION, SM_CYSIZEFRAME y SM_CXPADDEDBORDER.
        return sum(ctypes.windll.user32.GetSystemMetrics(metric) for metric in (4, 33, 92))

    def __config_main_frames(self):
        """Prepara el contenedor de contenido; la barra lateral se construye después.

        sidebar_frame se declara ya a None porque se consulta antes de que exista.
        """
        self.sidebar_frame: Sidebar | None = None
        self.content_frame: ctk.CTkScrollableFrame = self.create_content_frame()
        # Hermano de content_frame y no hijo: una superficie nativa dentro de un
        # CTkScrollableFrame se desplaza con el lienzo. Nace oculto y con alto
        # explícito, porque un CTkFrame vacío pide 200 × 200 y estiraría la fila.
        self.player_frame: ctk.CTkFrame = ctk.CTkFrame(
            self,
            height=Metrics.PLAYER_VIDEO_H + Metrics.PLAYER_BAR_H,
            corner_radius=0,
            fg_color=Theme.BG
        )
        #: El del lector de manga. No existe hasta que se lee algo.
        self.__reader_frame: Optional[ctk.CTkFrame] = None
        #: El panel abierto, si lo hay. Solo puede haber uno.
        self.__panel: Optional[_Panel] = None
        #: Cómo estaba todo antes de la pantalla completa; None fuera de ella.
        self.__fullscreen_restore: Optional[_FullscreenRestore] = None
        #: Página de cada vista de la barra lateral, por vista. Viven toda la sesión.
        self.__view_pages: Dict[Any, ViewPage] = {}

    def clear_frame(self):
        """Vacía el content_frame: esconde las páginas de las vistas y destruye lo demás.

        Lo demás es la ficha, que se rehace cada vez. Cambiar de vista pasa
        siempre por aquí, así que también cierra el panel que hubiera abierto:
        si no, mpv seguiría sonando debajo.
        """
        self.close_panel()
        page_frames = [page.frame for page in self.__view_pages.values()]
        for widget in self.content_frame.winfo_children():
            if any(widget is frame for frame in page_frames):
                widget.grid_remove()
            else:
                widget.destroy()

    def show_view(self, view: Any, signature: Any) -> Optional[ctk.CTkFrame]:
        """Enseña la página de una vista: la que ya tenía si sus datos no han cambiado.

        Reconstruir una vista cuesta cientos de milisegundos de widgets nuevos.
        La firma es lo que la vista pinta, sacado de lo que ya lee al entrar:
        si coincide con la de la última vez, la página se vuelve a colocar tal
        cual; si no, se vacía para que la vista construya encima.

        :param view: Vista de la barra lateral que se quiere enseñar.
        :param signature: Datos de los que depende lo pintado, comparables con ``==``.
            Se guarda una copia: la vista puede modificar sus filas en memoria.
        :return: ``None`` si se ha reutilizado la página, o la página vacía donde construir.
        """
        self.clear_frame()
        if self.__is_anime_home_pending and view is self.__recent_animes_button:
            # after() para que la portada se pinte antes: mientras llegan, dice que se están pidiendo.
            self.__is_anime_home_pending = False
            self.after(0, self.__reload_recent_animes)
        page = self.__view_pages.get(view)
        reused = page is not None and page.signature == signature
        if page is None:
            frame = ctk.CTkFrame(self.content_frame, width=1, height=1, corner_radius=0,
                                 fg_color=Theme.TRANSPARENT)
            frame.grid_columnconfigure(0, weight=1)
            page = ViewPage(frame, copy.deepcopy(signature))
            self.__view_pages[view] = page
        elif not reused:
            for widget in page.frame.winfo_children():
                widget.destroy()
            page.signature = copy.deepcopy(signature)
        page.frame.grid(row=0, column=0, sticky=ctk.NSEW)
        # Toda vista entra arriba, venga de donde venga el desplazamiento.
        self.content_frame._parent_canvas.yview_moveto(0)
        if reused:
            return None
        if page.frame.winfo_width() <= 1:
            # Recién creada no mide nada todavía, y las rejillas sacan sus columnas
            # del ancho de la página: sin esto pintarían las del diseño y repintarían.
            page.frame.update_idletasks()
        return page.frame

    def is_view_shown(self, view: Any) -> bool:
        """:return: True si la página de esa vista es la que se está viendo."""
        page = self.__view_pages.get(view)
        return page is not None and bool(page.frame.winfo_ismapped())

    def keep_view_signature(self, view: Any, signature: Any) -> None:
        """Anota que una vista ha repintado su página por su cuenta, para que siga valiendo al volver.

        :param signature: Los datos de lo que tiene pintado ahora. Se guarda una copia.
        """
        if view in self.__view_pages:
            self.__view_pages[view].signature = copy.deepcopy(signature)

    def create_content_frame(self) -> ctk.CTkScrollableFrame:
        """:return: CTkScrollableFrame compartido por todas las vistas, ya en el grid."""
        main_frame = ctk.CTkScrollableFrame(
            self,
            corner_radius=0,
            fg_color=Theme.BG
        )
        main_frame.grid(row=0, column=1, rowspan=8, sticky=ctk.NSEW)

        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        return main_frame

    # ------------------------------------------------------------------
    # Paneles: el reproductor, acoplado encima de la ficha, y el lector, en su lugar
    # ------------------------------------------------------------------
    def show_player_frame(self, owner: Any) -> ctk.CTkFrame:
        """Muestra el panel del reproductor en la fila de encima de content_frame.

        content_frame no se destruye: encoge y la ficha sigue debajo tal y como
        estaba. Si otro dueño tenía un panel abierto, se le cierra primero.

        :param owner: Objeto con ``close_player()``, que para el reproductor, y
            ``relayout_player()``, que lo reajusta al cambiar el tamaño de la ventana.
        :return: El frame donde el dueño compone el panel.
        """
        self.__show_panel(_Panel(self.player_frame, owner, owner.close_player, owner.relayout_player,
                                 hides_content=False))
        return self.player_frame

    def show_reader_frame(self, owner: Any) -> ctk.CTkFrame:
        """Muestra el panel del lector de manga, que ocupa toda la columna.

        La ficha no se destruye: se esconde, y al volver está igual.

        :param owner: Objeto con ``close_reader()``, que para el lector, y ``relayout_reader()``.
        :return: El frame donde el dueño lo compone.
        """
        if self.__reader_frame is None:
            self.__reader_frame = ctk.CTkFrame(self, width=1, height=1, corner_radius=0, fg_color=Theme.BG)
        self.__show_panel(_Panel(self.__reader_frame, owner, owner.close_reader, owner.relayout_reader, hides_content=True))
        return self.__reader_frame

    def close_player(self) -> None:
        """Cierra el reproductor si hay uno abierto y retira su panel. Sin efecto si no lo hay."""
        self.close_panel()

    def is_player_fullscreen(self) -> bool:
        """:return: True mientras el reproductor ocupa la pantalla entera."""
        return self.__fullscreen_restore is not None

    def enter_player_fullscreen(self) -> None:
        """Deja solo el reproductor, a pantalla completa."""
        self.enter_panel_fullscreen()

    def exit_player_fullscreen(self) -> None:
        """Devuelve el reproductor a su sitio, encima de la ficha."""
        self.exit_panel_fullscreen()

    def __show_panel(self, panel: _Panel) -> None:
        """Abre un panel, cerrando antes el que hubiera si es de otro dueño."""
        if self.__panel is not None and self.__panel.owner is not panel.owner:
            self.close_panel()
        self.__panel = panel
        self.__dock_panel(panel)

    def __dock_panel(self, panel: _Panel) -> None:
        """Coloca un panel en la columna de contenido, encima de la vista o en su lugar."""
        if panel.hides_content:
            self.grid_rowconfigure(0, weight=1)
            panel.frame.grid(row=0, column=1, columnspan=1, rowspan=8, sticky="nsew", padx=0, pady=0)
            self.content_frame.grid_remove()
            return
        self.grid_rowconfigure(0, weight=0)
        panel.frame.grid(row=0, column=1, columnspan=1, rowspan=1, sticky="ew",
                         padx=Metrics.CONTENT_PAD_X, pady=(Metrics.PLAYER_PAD_TOP, Metrics.PLAYER_PAD_BOTTOM))
        self.content_frame.grid(row=1, column=1, rowspan=7, sticky=ctk.NSEW)

    def close_panel(self) -> None:
        """Cierra el panel abierto, si lo hay, y devuelve a content_frame toda la columna.

        La fila 0 recupera su peso: la configuración de rejilla sobrevive a que
        se quiten sus widgets.
        """
        # Se suelta antes de avisar al dueño: su cierre puede volver a pasar por aquí.
        panel, self.__panel = self.__panel, None
        if panel is None:
            return
        try:
            panel.close()
        except Exception as exc:
            print(f"Error al cerrar el panel: {exc}")
        if self.__fullscreen_restore is not None:
            self.exit_panel_fullscreen()
        for widget in panel.frame.winfo_children():
            widget.destroy()
        panel.frame.grid_remove()
        self.content_frame.grid(row=0, column=1, rowspan=8, sticky=ctk.NSEW)
        self.grid_rowconfigure(0, weight=1)

    def enter_panel_fullscreen(self) -> None:
        """Deja solo el panel abierto, a pantalla completa en el monitor de la ventana.

        No usa ``-fullscreen``, que con dos monitores lleva la ventana al
        principal: quita el marco y ocupa el rectángulo del monitor donde está.
        """
        if self.__fullscreen_restore is not None or self.__panel is None:
            return
        left, top, right, bottom = self.__monitor_rect()
        was_zoomed = self.state() == "zoomed"
        if was_zoomed:
            self.state("normal")
            self.update_idletasks()
        self.__fullscreen_restore = _FullscreenRestore(
            panel=self.__panel,
            # tkinter.Tk y no CTk: la de CTk aplica el escalado de DPI y el
            # rectángulo del monitor ya viene en píxeles físicos.
            geometry=tkinter.Tk.wm_geometry(self),
            was_zoomed=was_zoomed,
            sidebar_minsize=int(self.grid_columnconfigure(0).get("minsize", 0))
        )

        if self.sidebar_frame is not None:
            self.sidebar_frame.grid_remove()
        self.content_frame.grid_remove()
        # El minsize de la columna de la barra sobrevive a quitarla: sin esto
        # quedaría una franja del ancho de la barra a la izquierda del panel.
        self.grid_columnconfigure(0, minsize=0)
        self.grid_rowconfigure(0, weight=1)
        self.__panel.frame.grid(row=0, column=0, columnspan=2, rowspan=8, sticky="nsew", padx=0, pady=0)

        self.overrideredirect(True)
        self.__keep_taskbar_button()
        self.__drop_topmost()
        tkinter.Tk.wm_geometry(self, f"{right - left}x{bottom - top}+{left}+{top}")
        self.update_idletasks()

    def exit_panel_fullscreen(self) -> None:
        """Vuelve de la pantalla completa a la ventana y la disposición de antes.

        La barra lateral vuelve plegada o desplegada como estaba: ese estado es
        suyo y aquí no se toca.
        """
        restore, self.__fullscreen_restore = self.__fullscreen_restore, None
        if restore is None:
            return

        self.overrideredirect(False)
        self.__drop_topmost()
        tkinter.Tk.wm_geometry(self, restore.geometry)
        if restore.was_zoomed:
            self.state("zoomed")

        self.grid_columnconfigure(0, minsize=restore.sidebar_minsize)
        self.__dock_panel(restore.panel)
        if self.sidebar_frame is not None:
            self.sidebar_frame.grid()
        self.update_idletasks()

    def __keep_taskbar_button(self) -> None:
        """Devuelve a la ventana sin marco su botón en la barra de tareas, Alt+Tab y minimizar.

        ``overrideredirect()`` la convierte en ventana de herramientas, que no tiene
        ninguna de las tres: tapada o minimizada, no habría forma de volver a ella.
        La barra de tareas solo relee los estilos al mostrarse la ventana.
        """
        try:
            user32 = ctypes.windll.user32
            hwnd = wintypes.HWND(int(self.wm_frame(), 16))
            # GWL_EXSTYLE: fuera WS_EX_TOOLWINDOW (0x80), dentro WS_EX_APPWINDOW (0x40000).
            ex_style = user32.GetWindowLongW(hwnd, -20)
            user32.SetWindowLongW(hwnd, -20, (ex_style & ~0x80) | 0x40000)
            # GWL_STYLE: WS_MINIMIZEBOX (0x20000) y WS_SYSMENU (0x80000), sin dibujar marco.
            style = user32.GetWindowLongW(hwnd, -16)
            user32.SetWindowLongW(hwnd, -16, style | 0x20000 | 0x80000)
            user32.ShowWindow(hwnd, 0)  # SW_HIDE
            user32.ShowWindow(hwnd, 5)  # SW_SHOW
        except Exception as exc:
            print(f"No se pudo dejar la ventana en la barra de tareas: {exc}")

    def __drop_topmost(self) -> None:
        """Saca la ventana de la banda «siempre encima», donde la puede dejar ``overrideredirect()``.

        Tk recrea la ventana nativa detrás de la que tenía encima, y si ésa es
        «siempre encima» (la barra flotante, el volumen o la barra de tareas), la
        nueva hereda la banda y ninguna otra aplicación puede ponérsele delante.
        """
        try:
            # -2 = HWND_NOTOPMOST; 0x13 = SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE.
            ctypes.windll.user32.SetWindowPos(wintypes.HWND(int(self.wm_frame(), 16)), wintypes.HWND(-2),
                                              0, 0, 0, 0, 0x13)
        except Exception as exc:
            print(f"No se pudo sacar la ventana de «siempre encima»: {exc}")

    def __monitor_rect(self) -> Tuple[int, int, int, int]:
        """:return: (izquierda, arriba, derecha, abajo) del monitor donde está la ventana."""

        class MonitorInfo(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        try:
            user32 = ctypes.windll.user32
            user32.MonitorFromWindow.restype = wintypes.HANDLE
            user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            # 2 = MONITOR_DEFAULTTONEAREST: el monitor que más ventana tiene.
            monitor = user32.MonitorFromWindow(wintypes.HWND(int(self.wm_frame(), 16)), 2)
            info = MonitorInfo()
            info.cbSize = ctypes.sizeof(MonitorInfo)
            if user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
                rect = info.rcMonitor
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception as exc:
            print(f"No se pudo leer el monitor de la ventana: {exc}")
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

    def __bind_window_configure(self) -> None:
        """Ata el <Configure> de la raíz descartando en Tcl el de los demás widgets.

        Por los bindtags, el <Configure> de cualquier widget llega también a la raíz,
        cientos de veces por cambio de vista. Sustituye al de CTk, que tiene el mismo
        coste, y lo conserva dentro del filtro.
        """
        ctk_command = self.register(self._update_dimensions_event)
        own_command = self.register(self.__on_window_configure)
        self.tk.call("bind", self._w, "<Configure>",
                     f'if {{"%W" eq "{self._w}"}} {{{ctk_command}; {own_command}}}')

    def __on_window_configure(self) -> None:
        """Reajusta el panel abierto al cambiar el tamaño de la ventana, también solo en alto."""
        if self.__panel is not None:
            self.__panel.relayout()

    def __on_close(self) -> None:
        """Cierra la aplicación parando antes el panel abierto, para no dejar mpv vivo."""
        self.close_panel()
        if self.__manga is not None:
            self.__manga.close()
        self.destroy()

    def load_sidebar_buttons(self) -> None:
        """Instancia las vistas y construye la barra lateral con ellas, sin colocarla todavía."""
        library, catalog = AnimeLibrarySource(self), AnimeCatalogSource(self)
        self.__recent_animes_button: RecentAnimeButton = RecentAnimeButton(self, library, catalog)
        self.start_view.add_library(library)
        context = MediaContext(
            media=MediaType.ANIME,
            destinations={
                DestinationKey.START:      self.start_view,
                DestinationKey.HOME:       self.__recent_animes_button,
                DestinationKey.FAVOURITES: FavouritesButton(self, library),
                DestinationKey.WATCHING:   WatchingAnimeButton(self, library),
                DestinationKey.PENDING:    PendingAnimeButton(self, library),
                DestinationKey.FINISHED:   FinishedAnimeButton(self, library),
                DestinationKey.SEARCH:     SearchButton(self, catalog),
            },
            # Los contadores salen de las listas cacheadas del hub, no de la BD.
            counters={
                # En blanco hasta que lleguen: un 0 diría que no hay ninguno.
                DestinationKey.HOME:       lambda: len(self.recent_animes) or None,
                DestinationKey.FAVOURITES: lambda: len(self.favourite_animes),
                DestinationKey.WATCHING:   lambda: len(self.watching_animes),
                DestinationKey.PENDING:    lambda: len(self.pending_animes),
                DestinationKey.FINISHED:   lambda: len(self.finished_animes),
            },
            provider_mgr=self.anime_provider_mgr,
            list_providers=self.anime_provider_mgr.list_providers_info,
            provider_label="PROVEEDOR",
            on_provider_change=self.change_anime_provider_event,
            on_toggle_pin=self.toggle_pinned_provider_event,
            is_pinned=self.__is_provider_pinned,
            accent=ANIME_ACCENT
        )

        self.__contexts[MediaType.ANIME] = context
        if self.__media is MediaType.MANGA:
            context = self.__waiting_manga_context()
        self.sidebar_frame = Sidebar(self, context, on_media=self.set_mode if MANGA_ENABLED else None)
        self.sidebar_frame.refresh_pin_button()
        self.sidebar_frame.set_adults(self.__shows_adults)

    def refresh_sidebar_counts(self) -> None:
        """Repinta los contadores de la barra lateral.

        Punto de entrada para las fases siguientes: se llama después de guardar o
        de quitar un anime, cuando las listas cacheadas del hub ya se han
        actualizado. Tolera que la barra aún no exista (arranque).
        """
        if self.sidebar_frame is not None:
            self.sidebar_frame.refresh_counts()

    def navigate_to(self, destination: DestinationKey) -> None:
        """Abre otra vista del medio en uso.

        Es lo que usan los botones de los estados vacíos («Ir a Pendientes»,
        «Buscar un anime»): navegar desde el contenido tiene que dejar la barra
        marcando el destino igual que si se hubiera pulsado allí.
        """
        self.sidebar_frame.navigate_to(destination)

    # ------------------------------------------------------------------
    # La ficha que está por llegar
    # ------------------------------------------------------------------
    def note_navigation(self) -> None:
        """Anota que el usuario ha ido a otro sitio: la ficha que estuviera por llegar ya no se enseña.

        Lo llaman los gestos, y no show_view() ni clear_frame(): una vista también se
        repinta sola cuando le llegan datos, y eso no es cambiar de vista.
        """
        self.__navigation += 1
        if self.__awaited_sheet is not None:
            self.__awaited_sheet = None
            self.configure(cursor="")

    def await_sheet(self, key: Hashable) -> Optional[int]:
        """Anota que se pide una ficha, que pasa a ser lo último que quiere el usuario, y pone el cursor de espera.

        :param key: Qué ficha es y por dónde se abre.
        :return: Número con el que reclamarla al llegar, o None si ya se está esperando esa misma.
        """
        if key == self.__awaited_sheet:
            return None
        self.note_navigation()
        self.__awaited_sheet = key
        self.configure(cursor="watch")
        return self.__navigation

    def claim_sheet(self, request: int) -> bool:
        """Reclama una ficha que acaba de llegar, bien o mal. Hay que llamarla en el hilo de Tk.

        :param request: El número que dio await_sheet().
        :return: False si el usuario ya ha ido a otro sitio: entonces no se pinta ni se avisa de nada.
        """
        if not self.winfo_exists() or request != self.__navigation:
            return False
        self.__awaited_sheet = None
        self.configure(cursor="")
        return True

    def reload_shown_view(self) -> None:
        """Vuelve a leer la vista que se está viendo, si la hay: ha cambiado una fila que puede estar enseñando."""
        for context in self.__contexts.values():
            for view in context.destinations.values():
                if self.is_view_shown(view):
                    view.sidebar_command()
                    return

    def retry_recent_animes(self) -> None:
        """Vuelve a pedir los estrenos al proveedor. Lo llama «Reintentar».

        Es el mismo camino que recorre el cambio de proveedor —hilo daemon,
        descarga de pósters y repintado de la portada—, porque el problema es el
        mismo: la lista está vacía y hay que ir a buscarla otra vez.
        """
        self.__reload_recent_animes()

    def set_active_sidebar_destination(self, destination) -> None:
        """Marca qué destino está activo cuando la navegación no viene de un clic.

        La recarga de proveedor llama a ``show_frame()`` directamente, y sin esto
        la barra se quedaría señalando otra vista.
        """
        if self.sidebar_frame is not None:
            self.sidebar_frame.set_active(destination)

    # ------------------------------------------------------------------
    # Anime y manga
    # ------------------------------------------------------------------
    @property
    def current_media(self) -> MediaType:
        """:return: El medio que se está enseñando. Lo que llegue tarde de la red de otro no debe pintarse."""
        return self.__media

    def set_mode(self, media: MediaType) -> None:
        """Pasa a enseñar un medio por su portada: vistas, contadores, proveedores y acento.

        La primera vez que se entra en el manga hay que prepararlo, y eso va en un hilo:
        mientras tanto la barra ya es la suya y la página dice qué está pasando.

        :param media: Medio pulsado. Si es el que está en uso, solo vuelve a su portada.
        """
        self.note_navigation()
        if media is self.__media:
            if media in self.__contexts:
                self.navigate_to(DestinationKey.HOME)
            return
        self.__media = media
        self.__remember_mode()
        self.clear_frame()
        context = self.__contexts.get(media)
        if context is None:
            context = self.__waiting_manga_context()
            self.sidebar_frame.set_context(context)
            self.sidebar_frame.set_active(context.destinations[DestinationKey.HOME])
            self.__show_manga_waiting_page()
            self.__ensure_manga()
            return
        self.sidebar_frame.set_context(context)
        if media is MediaType.ANIME:
            self.__load_anime_home_if_missing()
        self.navigate_to(DestinationKey.HOME)

    def __starting_media(self) -> MediaType:
        """:return: El último medio usado, o el anime si el modo manga está apagado."""
        if MANGA_ENABLED and self.user_persistence.get_last_media_mode() == MediaType.MANGA.value:
            return MediaType.MANGA
        return MediaType.ANIME

    def __remember_mode(self) -> None:
        """Guarda el medio en uso, en un hilo: en un disco mecánico son más de 100 ms."""
        def _save() -> None:
            # Se lee dentro del cerrojo: tras dos cambios seguidos, los dos hilos guardan el último.
            with self.__saving_lock:
                self.user_persistence.set_last_media_mode(self.__media.value)

        # Sin daemon: cerrar justo después de cambiar no puede dejarlo a medias.
        start_thread(_save, daemon=False)

    def __waiting_manga_context(self) -> MediaContext:
        """:return: El modo manga antes de estar listo: sus vistas, que anotan cuál se quiere, y nada más."""
        def _destination(key: DestinationKey) -> SidebarButton:
            def _want() -> None:
                self.__wanted_manga_view = key
                if key is DestinationKey.START:
                    # Es la única que no necesita nada del manga.
                    self.start_view.show_frame()

            return SidebarButton(MANGA_TITLES[key], _want, lambda size: manga_nav_icon(key, size))

        return MediaContext(
            media=MediaType.MANGA,
            destinations={key: _destination(key) for key in DestinationKey},
            counters={},
            provider_mgr=ProviderRegistry(),
            list_providers=lambda: [],
            provider_label="PORTADA DESDE",
            on_provider_change=lambda _name: None,
            on_toggle_pin=lambda: None,
            is_pinned=lambda: False,
            accent=MANGA_ACCENT
        )

    def __show_manga_waiting_page(self) -> None:
        """Pinta en el sitio de la portada que el modo manga se está abriendo."""
        self.content_frame._parent_canvas.yview_moveto(0)
        page = ctk.CTkFrame(self.content_frame, width=1, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        page.grid_columnconfigure(0, weight=1)
        page.grid(row=0, column=0, sticky=ctk.NSEW)
        ViewHeader(page, MANGA_TITLES[DestinationKey.HOME]).grid(row=0, column=0, sticky="ew")
        EmptyState(page, "Abriendo tu biblioteca de manga…").grid(row=1, column=0, pady=(60, 0))

    def __ensure_manga(self) -> None:
        """Prepara el modo manga en un hilo, si no se está haciendo ya, y lo enseña al acabar."""
        self.__wanted_manga_view = DestinationKey.HOME
        self.__start_opening_manga()

    def __start_opening_manga(self) -> None:
        if self.__is_opening_manga:
            return
        self.__is_opening_manga = True

        def _open() -> None:
            hub = self.__open_manga()
            try:
                self.after(0, self.__on_manga_ready, hub)
            except RuntimeError:
                # La ventana se ha cerrado mientras tanto.
                self.__is_opening_manga = False

        start_thread(_open)

    def __open_manga(self) -> Any:
        """Importa y abre todo lo del manga. Es lento y no toca Tk: va en un hilo.

        :return: MangaHub, o None si no se ha podido.
        """
        try:
            from gui.manga.manga_hub import MangaHub
            return MangaHub(self)
        except Exception as exc:
            print(f"No se ha podido abrir el modo manga: {type(exc).__name__}: {exc}")
            return None

    def __on_manga_ready(self, hub: Any) -> None:
        """Conecta el modo manga recién preparado y, si se sigue en él, enseña la vista que se quería."""
        self.__is_opening_manga = False
        waiters, self.__manga_waiters = self.__manga_waiters, []
        if hub is None:
            for waiter in waiters:
                waiter(None)
            if self.__media is MediaType.MANGA:
                messagebox.showwarning("Aviso!", "No se ha podido abrir el modo manga.")
                self.set_mode(MediaType.ANIME)
            return
        self.__connect_manga(hub)
        for waiter in waiters:
            waiter(self.__manga)
        if self.__media is not MediaType.MANGA:
            return
        self.sidebar_frame.set_context(self.__contexts[MediaType.MANGA])
        self.navigate_to(self.__wanted_manga_view)
        if not hub.persistence.available:
            self.__warn_manga_unavailable()

    @staticmethod
    def __warn_manga_unavailable() -> None:
        messagebox.showwarning("Aviso!", "No se ha podido abrir tu biblioteca de manga.\n\n"
                                         "Puedes seguir viendo la portada y buscando, pero no se guardará nada.")

    def __connect_manga(self, hub: Any) -> None:
        """Suma al hub el modo manga recién preparado, si no lo estaba ya."""
        if self.__manga is None:
            self.__manga = hub
            self.__contexts[MediaType.MANGA] = hub.build_context()
            hub.catalog.subscribe(self.__on_manga_feed)
            self.start_view.add_library(hub.library_source)
            # Ha podido cambiar mientras se abría.
            hub.set_shows_adults(self.__shows_adults)

    def __on_manga_feed(self, _feed: Any) -> None:
        """Cuenta a «Inicio» si el sitio de la portada ha contestado. Con el anime puesto, quien lo dice son los estrenos."""
        if self.__media is MediaType.MANGA:
            self.start_view.set_connection(self.__manga.home_problem())

    def retry_connection(self) -> None:
        """Vuelve a pedir la portada del medio en uso. Lo llama «Reintentar» de «Inicio»."""
        if self.__media is MediaType.MANGA and self.__manga is not None:
            self.__manga.catalog.load_feed(force=True)
        else:
            self.is_waiting_for_recent_animes = True
            self.__reload_recent_animes()

    def __load_anime_home_if_missing(self) -> None:
        """Pide los estrenos si aún no se han pedido en toda la sesión."""
        if self.__is_anime_home_missing():
            self.is_waiting_for_recent_animes = True
            self.__reload_recent_animes()

    def __is_anime_home_missing(self) -> bool:
        return not (self.recent_animes or self.__recent_animes_generation or self.is_waiting_for_recent_animes)

    # ------------------------------------------------------------------
    # De una ficha a la del otro medio
    # ------------------------------------------------------------------
    def enter_media(self, media: MediaType, waiting_for: Optional[str] = None, history: Sequence[SheetVisit] = (),
                    active: Optional[DestinationKey] = None) -> None:
        """Pasa a un medio para abrir una ficha suya, sin enseñar ninguna de sus vistas. Si ya se está en él, no hace nada.

        No pide la portada del anime si aún no la hay: se pedirá al ir a verla.

        :param waiting_for: Título de lo que se va a abrir, si puede tardar: se dice mientras llega.
        :param history: Fichas de las que se viene, para poder volver mientras tanto.
        :param active: Vista desde la que se abre, si la hay también en ese medio: se queda marcada en la barra.
        """
        if media is self.__media:
            return
        self.note_navigation()
        self.__media = media
        self.__remember_mode()
        self.clear_frame()
        if media is MediaType.ANIME and self.__is_anime_home_missing():
            self.is_waiting_for_recent_animes = self.__is_anime_home_pending = True
        self.sidebar_frame.set_context(self.__contexts[media])
        self.sidebar_frame.set_active(self.__contexts[media].destinations[active] if active is not None else None)
        if waiting_for is not None:
            self.content_frame._parent_canvas.yview_moveto(0)
            header = SheetHeader(self.content_frame, history)
            EmptyState(header.frame, f"Abriendo «{waiting_for}»…").grid(row=0, column=0, columnspan=2, pady=(60, 0))

    def fill_manga_panel(self, panel: CounterpartPanel, anime_info: AnimeInfo, provider_id: AnimeProviderId,
                         history: Callable[[], List[SheetVisit]]) -> None:
        """Conecta el panel «El manga» de la ficha de un anime. No carga nada del manga hasta que hace falta.

        Hace falta al pulsar «Buscar el manga», o si ese anime ya se cruzó otro día.

        :param history: Devuelve las fichas a las que se podrá volver desde la del manga.
        """
        def _connect(hub: Any, search: bool) -> None:
            if not panel.winfo_exists():
                return
            if hub is None:
                panel.show(PanelState(PanelStatus.UNKNOWN, title="No se ha podido saber", text="No se ha podido abrir el modo manga."))
                return
            side = hub.connect_manga_panel(panel, anime_info, provider_id, history)
            if search:
                side.search()

        if self.__manga is not None:
            _connect(self.__manga, False)
            return

        def _search() -> None:
            panel.show(PanelState(PanelStatus.SEARCHING))
            self.__with_manga(lambda hub: _connect(hub, True))

        def _look() -> None:
            if is_manga_known(provider_id.value, str(anime_info.id)):
                try:
                    self.after(0, self.__with_manga, lambda hub: _connect(hub, False))
                except RuntimeError:
                    pass

        panel.set_actions(PanelActions.only_search(_search))
        if os.path.isfile(get_resource_path("resources/DB/DB_Mangas.db")):
            start_thread(_look)

    def __with_manga(self, on_ready: Callable[[Any], None]) -> None:
        """Llama con MangaHub en cuanto esté preparado, sin entrar en el modo manga; con None si no se ha podido."""
        if self.__manga is not None:
            on_ready(self.__manga)
            return
        self.__manga_waiters.append(on_ready)
        self.__start_opening_manga()

    # ------------------------------------------------------------------
    # Proveedor de anime
    # ------------------------------------------------------------------
    def __apply_saved_provider_preference(self) -> None:
        """Aplica el proveedor predeterminado guardado en DB_user.db, si lo hay."""
        saved_value = self.user_persistence.get_default_provider_id()
        if saved_value is None:
            current_provider_id = self.anime_provider_mgr.get_default_provider_id()
            print(f"Sin proveedor fijado, se usa "
                  f"{current_provider_id.value if current_provider_id else 'ninguno'}")
            return
        try:
            # ValueError (enum ya no existe) o UnknownProviderError (existe pero no
            # está registrado) acaban igual: se ignora la preferencia guardada.
            saved_provider_id = AnimeProviderId(saved_value)
            self.anime_provider_mgr.set_default(saved_provider_id)
            self.__pinned_provider_id = saved_provider_id
            print(f"Proveedor fijado por el usuario: {saved_provider_id.value}")
        except Exception as e:
            print(f"El proveedor fijado ({saved_value}) no es válido: {e}")

    def change_anime_provider_event(self, new_provider_name: str) -> None:
        """Cambia el proveedor **solo para esta sesión** y recarga los recientes.

        No escribe en DB_user.db: fijar el predeterminado es una acción aparte
        (el pin). Así se puede probar otro proveedor sin tocar la configuración.
        """
        provider_info = self.anime_provider_mgr.get_provider_info_by_name(new_provider_name)
        if provider_info is None:
            print(f"Proveedor no reconocido: {new_provider_name!r}")
            return
        if provider_info.id == self.anime_provider_mgr.get_default_provider_id():
            return

        self.anime_provider_mgr.set_default(provider_info.id)
        print(f"Proveedor de anime cambiado a {new_provider_name} (solo esta sesión)")
        self.sidebar_frame.refresh_pin_button()
        # Lleva a la portada en cuanto lleguen sus estrenos.
        self.note_navigation()
        self.__reload_recent_animes()

    def toggle_pinned_provider_event(self) -> None:
        """Fija el proveedor seleccionado como predeterminado, o lo desfija.

        Fijado significa «este es el que quiero al arrancar». Al desfijar no hace
        falta borrar la fila: ``get_setting()`` ya devuelve el valor por defecto
        cuando ``setting_value`` es NULL, y sin preferencia manda el
        predeterminado del registro.
        """
        current_provider_id = self.anime_provider_mgr.get_default_provider_id()
        if current_provider_id is None:
            return

        pin_it = current_provider_id != self.__pinned_provider_id
        new_pinned_id = current_provider_id if pin_it else None
        # Frontera hacia la BD: se persiste el valor del enum, no el miembro.
        if not self.user_persistence.set_default_provider_id(new_pinned_id.value if new_pinned_id is not None else None):
            # La sesión sigue siendo válida; lo único que falla es recordarlo.
            print(f"No se pudo guardar el proveedor fijado ({new_pinned_id})")
            messagebox.showwarning(
                "Aviso!",
                "No se ha podido guardar la preferencia de proveedor.\n\n"
                "El proveedor seleccionado sigue en uso durante esta sesión."
            )
            return

        self.__pinned_provider_id = new_pinned_id
        print(f"Proveedor {current_provider_id.value} {'fijado' if pin_it else 'desfijado'}")
        self.sidebar_frame.refresh_pin_button()

    def __is_provider_pinned(self) -> bool:
        """:return: True si lo que se está usando es el predeterminado del usuario, y no una desviación de esta sesión."""
        return (self.__pinned_provider_id is not None
                and self.__pinned_provider_id == self.anime_provider_mgr.get_default_provider_id())

    def reference_provider_id(self) -> AnimeProviderId | None:
        """Proveedor «de referencia»: el pin, o el predeterminado del registro si no hay.

        Es contra este valor —y no contra el predeterminado vivo del manager, que
        el desplegable va cambiando— contra el que se mide si el usuario se ha
        desviado a propósito en esta sesión.
        """
        return (self.__pinned_provider_id if self.__pinned_provider_id is not None
                else self.__registry_default_provider_id)

    def provider_for_saved_anime(self, record_provider_id: AnimeProviderId | None
                                 ) -> Tuple[AnimeProviderId | None, bool]:
        """Decide con qué proveedor abrir un anime de la biblioteca.

        Orden de prioridad: 1) la selección del desplegable, si difiere de la
        de referencia (una desviación deliberada manda); 2) el provider_id de
        la fila; 3) la de referencia (pin, o predeterminado del registro).

        :param record_provider_id: Proveedor guardado en la fila, o None si no lo declara.
        :return: Tupla (proveedor, hay_desviación). La desviación obliga a
            re-resolver el anime por título, porque el slug guardado es de otro sitio.
        """
        selected_provider_id = self.anime_provider_mgr.get_default_provider_id()
        reference_provider_id = self.reference_provider_id()
        if selected_provider_id is not None and selected_provider_id != reference_provider_id:
            return selected_provider_id, True
        if record_provider_id is not None:
            return record_provider_id, False
        return reference_provider_id, False

    def __reload_recent_animes(self) -> None:
        """Vuelve a pedir los animes recientes al proveedor recién elegido.

        Sin esto el selector parecería no hacer nada: la portada seguiría mostrando
        el catálogo del proveedor anterior hasta reiniciar la aplicación.
        """
        if self.__reloading_recent_animes:
            print("Ya hay una recarga de animes recientes en curso, se ignora el cambio")
            return
        self.__reloading_recent_animes = True
        self.__recent_animes_generation += 1
        if not self.is_waiting_for_recent_animes:
            # Los primeros no los ha pedido nadie con un clic: quien mire otra cosa no tiene que esperar por ellos.
            self.configure(cursor="watch")
        start_thread(self.__reload_recent_animes_worker, self.__recent_animes_generation)

    def __reload_recent_animes_worker(self, generation: int) -> None:
        """Parte de red de la recarga. Corre en un hilo daemon: no toca widgets.

        El resultado se devuelve al hilo de Tkinter con after(0, ...) en vez de
        pintar directamente desde aquí.

        :param generation: Generación de recarga con la que se lanzó este hilo.
        """
        recent_animes: List[AnimeInfo] = []
        try:
            recent_animes = self.anime_provider_mgr.get_recent_animes()
            if recent_animes:
                download_animes_poster(self.images_path, recent_animes)
        except Exception as e:
            print(f"Error al recargar los animes recientes: {e}")
            recent_animes = []
        try:
            self.after(0, self.__on_recent_animes_reloaded, recent_animes, generation)
        except RuntimeError:
            # La ventana se ha cerrado mientras llegaban.
            pass

    def __on_recent_animes_reloaded(self, recent_animes: List[AnimeInfo], generation: int) -> None:
        """Parte de UI de la recarga. Corre en el hilo de Tkinter."""
        self.__reloading_recent_animes = False
        self.configure(cursor="watch" if self.__awaited_sheet is not None else "")
        was_waiting, self.is_waiting_for_recent_animes = self.is_waiting_for_recent_animes, False
        if generation != self.__recent_animes_generation:
            # Llegó tarde: hubo otro cambio de proveedor por medio.
            return
        if self.__media is not MediaType.ANIME:
            # Se ha pasado al manga mientras llegaban: se quedan para cuando se vuelva.
            self.recent_animes = recent_animes or self.recent_animes
            return
        if not recent_animes:
            if was_waiting:
                # Nadie ha cambiado de proveedor: lo dicen «Inicio» y la propia portada.
                self.start_view.set_connection("Sin conexión.")
                if self.is_view_shown(self.__recent_animes_button):
                    # Sin navigate_to(): nadie ha pulsado nada, y puede haber una ficha por llegar.
                    self.__recent_animes_button.show_frame()
                return
            messagebox.showwarning(
                "Aviso!",
                "No se pudieron obtener los animes recientes del proveedor seleccionado.\n\n"
                "El proveedor queda cambiado para las próximas búsquedas."
            )
            return
        self.recent_animes = recent_animes
        self.refresh_sidebar_counts()
        # Detrás de los estrenos: así «Viendo» y «Pendientes» encuentran el recuento al día cuando se entra en ellas.
        self.start_view.set_connection(None)
        # Si nadie los ha pedido con un clic, no quitan de delante lo que se esté viendo.
        if not was_waiting or self.is_view_shown(self.__recent_animes_button):
            self.set_active_sidebar_destination(self.__recent_animes_button)
            self.__recent_animes_button.show_frame()
        start_thread(self.__preload_recent_animes_info, generation)

    # ------------------------------------------------------------------
    # Tema y ajustes
    # ------------------------------------------------------------------
    def change_appearance_mode_event(self, new_appearance_mode: str) -> None:
        """Cambia de tema con un fundido y lo guarda. CustomTkinter repinta todos los widgets.

        :param new_appearance_mode: "system", "light" o "dark".
        """
        self.__theme = new_appearance_mode.lower()
        cover = WindowCover.over(self) if self.__is_dark(self.__theme) != self.__is_dark() else None
        ctk.set_appearance_mode(self.__theme)
        # Con el del sistema, CustomTkinter lo mira por su cuenta un poco después: así cambia ya, debajo de la tapa.
        ctk.AppearanceModeTracker.init_appearance_mode()
        self.__save_theme()

        def _uncover() -> None:
            if cover is not None:
                self.update_idletasks()
                cover.fade_out()

        self.__refresh_settings(_uncover)

    def toggle_theme(self) -> None:
        """Pasa del tema claro al oscuro, o al revés. Deja de seguir al de Windows."""
        self.change_appearance_mode_event("light" if self.__is_dark() else "dark")

    @staticmethod
    def __is_dark(theme: Optional[str] = None) -> bool:
        """:return: Si se ve oscuro un tema o, sin decir cuál, lo que hay ahora."""
        if theme == "system":
            return ctk.AppearanceModeTracker.detect_appearance_mode() == 1
        return (theme or ctk.get_appearance_mode()).lower() == "dark"

    def __save_theme(self) -> None:
        """Guarda el tema en un hilo, como el medio en uso."""
        def _save() -> None:
            with self.__saving_lock:
                self.user_persistence.set_appearance(self.__theme)

        start_thread(_save, daemon=False)

    def _set_appearance_mode(self, mode_string: str) -> None:
        super()._set_appearance_mode(mode_string)
        if self.__settings is not None:
            # Lo ha podido cambiar Windows. Después de los demás widgets, a los que aún no les ha llegado.
            self.after(0, self.__refresh_settings)

    def _windows_set_titlebar_color(self, color_mode: str) -> None:
        """Cambia el tono de la barra de título sin esconder la ventana, que es como lo hace CustomTkinter.

        Antes de Windows 11 puede no repintarse hasta que la ventana se vuelve a mostrar: ahí se deja como lo hace él.
        """
        if not self._window_exists or sys.getwindowsversion().build < self.WINDOWS_11_BUILD:
            super()._windows_set_titlebar_color(color_mode)
            return
        # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE.
        is_dark = ctypes.c_int(color_mode.lower() == "dark")
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(self.wm_frame(), 16)), 20, ctypes.byref(is_dark), ctypes.sizeof(is_dark))

    def open_settings(self) -> None:
        """Abre los ajustes encima de lo que haya. Sin efecto si ya lo están."""
        if self.__settings is not None:
            return
        self.__focus_before_settings = self.focus_get()
        self.__show_settings()

    def close_settings(self) -> None:
        """Cierra los ajustes y devuelve el teclado a quien lo tenía."""
        if self.__settings is None:
            return
        self.__settings.destroy()
        self.__settings = None
        before, self.__focus_before_settings = self.__focus_before_settings, None
        (before if before is not None and before.winfo_exists() else self).focus_set()

    def __show_settings(self) -> None:
        accent = MANGA_ACCENT if self.__media is MediaType.MANGA else ANIME_ACCENT
        self.__settings = SettingsPopup(self, self.__theme, accent, self.change_appearance_mode_event, self.close_settings,
                                        self.__shows_adults if MANGA_ENABLED else None, self.user_persistence.get_is_of_age(),
                                        self.__set_adults_from_settings)

    # ------------------------------------------------------------------
    # Contenido para adultos
    # ------------------------------------------------------------------
    def __set_adults_from_settings(self, shown: bool) -> None:
        if shown:
            self.user_persistence.set_is_of_age(True)
        self.set_shows_adults(shown)

    def hide_adults(self) -> None:
        """Oculta el contenido para adultos. Es lo que hace la señal de la barra."""
        self.set_shows_adults(False)

    def set_shows_adults(self, shown: bool) -> None:
        """Enseña u oculta el contenido para adultos en todas partes, y lo guarda.

        Ocultarlo no espera a nada. Enseñarlo vuelve a pedir la portada: lo oculto no se había pedido.
        """
        if shown == self.__shows_adults:
            return
        cover = WindowCover.over(self) if self.__settings is not None else None
        self.__shows_adults = shown
        # Aquí y no en un hilo: si el manga se está abriendo ahora, lo lee.
        if not self.user_persistence.set_shows_adults(shown):
            print(f"No se pudo guardar si se enseña el contenido para adultos ({shown})")
        self.sidebar_frame.set_adults(shown)
        if self.__manga is not None:
            self.__manga.set_shows_adults(shown)
        elif shown:
            # Quien lo pide va a entrar en el manga: que la portada esté cuando llegue.
            self.__with_manga(lambda hub: hub.catalog.load_feed() if hub is not None else None)
        self.__leave_or_reload(shown)
        self.__refresh_settings(cover.destroy if cover is not None else None, is_outdated=True)
        if not shown:
            self.__show_toast("Contenido para adultos oculto", ("Deshacer", lambda: self.set_shows_adults(True)))
        elif self.__toast is not None and self.__toast.winfo_exists():
            self.__toast.destroy()

    def __leave_or_reload(self, shown: bool) -> None:
        """Pone al día lo que se está viendo o, si no puede seguir ahí, vuelve a «Inicio»."""
        sheet = self.__manga.open_sheet if self.__manga is not None else None
        if not shown and ((sheet is not None and sheet.is_adult) or self.__leads_to_adults()):
            self.navigate_to(DestinationKey.START)
        elif sheet is not None:
            sheet.on_adults_changed()
        else:
            self.reload_shown_view()

    def __leads_to_adults(self) -> bool:
        """:return: True si la ficha abierta tiene un enlace para volver a la de una obra para adultos."""
        pending = list(tkinter.Misc.winfo_children(self.content_frame))
        while pending:
            widget = pending.pop()
            if isinstance(widget, BackLink):
                return widget.leads_to_adults
            pending += tkinter.Misc.winfo_children(widget)
        return False

    def __show_toast(self, text: str, action: Optional[Tuple[str, Callable[[], None]]] = None) -> None:
        """Enseña un aviso al pie, en lugar del que hubiera."""
        if self.__toast is not None and self.__toast.winfo_exists():
            self.__toast.destroy()
        self.__toast = Toast(self, text, action)

    def __refresh_settings(self, on_ready: Optional[Callable[[], None]] = None, is_outdated: bool = False) -> None:
        """Pone al día los ajustes, si están abiertos. Con otro tono se abren otra vez: llevan de fondo una foto.

        :param is_outdated: Si ha cambiado lo que hay detrás, y hay que abrirlos otra vez aunque el tono sea el mismo.
        :param on_ready: Se llama cuando ya están, o en el acto si no hay nada que esperar.
        """
        def _is_stale() -> bool:
            return self.__settings is not None and (is_outdated or self.__settings.tone != int(self.__is_dark()))

        def _reopen() -> None:
            if _is_stale():
                self.__settings.destroy()
                self.__show_settings()
                if self.__toast is not None and self.__toast.winfo_exists():
                    self.__toast.lift()
            if on_ready is not None:
                on_ready()

        if _is_stale():
            # Sin la tarjeta delante, para que la foto salga entera con el tema nuevo.
            self.__settings.place_forget()
            repaint(self)
            self.after(self.REPAINT_MS, _reopen)
            return
        if self.__settings is not None:
            self.__settings.show_theme(self.__theme)
        if on_ready is not None:
            on_ready()

    # ------------------------------------------------------------------
    # Arranque
    # ------------------------------------------------------------------
    def __open_libraries(self) -> None:
        """Lee lo guardado en un hilo y enseña «Inicio». La red no interviene: se le pide después."""
        cover = ctk.CTkFrame(self, corner_radius=0, fg_color=Theme.BG)
        cover.place(relx=0, rely=0, relwidth=1, relheight=1)

        def _say_so() -> None:
            if cover.winfo_exists():
                ctk.CTkLabel(cover, text="Abriendo tu biblioteca…", font=Theme.font(*Theme.T_VIEW), text_color=Theme.TXT
                             ).place(relx=0.5, rely=0.5, anchor=ctk.CENTER)

        self.after(self.LOADING_TEXT_DELAY_MS, _say_so)

        def _open() -> None:
            self.load_animes()
            # A quien no tiene ningún manga se le prepara después, con «Inicio» ya a la vista.
            needs_manga = self.__media is MediaType.MANGA or (MANGA_ENABLED and has_mangas())
            hub = self.__open_manga() if needs_manga else None
            for _ in range(self.STARTUP_ATTEMPTS):
                try:
                    self.after(0, self.__on_libraries_open, hub, cover)
                    return
                except RuntimeError:
                    # after() se rinde si el bucle de Tk tarda más de 1 s en empezar, y la ventana se quedaría tapada.
                    time.sleep(0.05)

        start_thread(_open)

    def __on_libraries_open(self, hub: Any, cover: ctk.CTkFrame) -> None:
        """Coloca la barra, enseña «Inicio» y pide la portada del medio en uso.

        :param hub: MangaHub, o None si no hace falta o no se ha podido abrir.
        :param cover: Lo que tapa la ventana mientras tanto.
        """
        if hub is not None:
            self.__connect_manga(hub)
        could_not_open = hub is None and self.__media is MediaType.MANGA
        if could_not_open:
            self.__media = MediaType.ANIME
        if self.__media is MediaType.MANGA or could_not_open:
            self.sidebar_frame.set_context(self.__contexts[self.__media])
        # destroy() y no place_forget(): no se vuelve a usar.
        cover.destroy()
        self.sidebar_frame.grid(row=0, column=0, rowspan=8, sticky="nsew")
        self.refresh_sidebar_counts()
        self.navigate_to(DestinationKey.START)
        if could_not_open:
            messagebox.showwarning("Aviso!", "No se ha podido abrir el modo manga.")
        elif hub is not None and not hub.persistence.available:
            self.__warn_manga_unavailable()
        self.after_idle(self.after, self.HOME_REQUEST_DELAY_MS, self.__request_home)
        if MANGA_ENABLED:
            self.after(self.MANGA_AHEAD_DELAY_MS, self.__with_manga, self.__prepare_manga_ahead)

    @staticmethod
    def __prepare_manga_ahead(hub: Any) -> None:
        """Deja el manga listo en segundo plano, se vaya a entrar en él o no: la primera vez tarda.

        :param hub: MangaHub, o None si no se ha podido abrir. Entonces se dirá si se entra.
        """
        if hub is not None:
            hub.prepare_ahead()

    def __request_home(self) -> None:
        """Pide la portada del medio en uso, con «Inicio» ya pintado. Lo que siga a su respuesta lo lanza ella."""
        if self.__media is MediaType.MANGA:
            self.__manga.catalog.load_feed()
        else:
            self.__load_anime_home_if_missing()

    def __preload_recent_animes_info(self, generation: int):
        """Rellena synopsis, géneros y episodios de los animes recientes, en segundo plano.

        :param generation: Generación de recarga con la que arrancó esta precarga; si
            no coincide con la actual, self.recent_animes ya es otra lista y se aborta.
        """
        recent_animes = self.recent_animes
        for index, anime in enumerate(recent_animes):
            if generation != self.__recent_animes_generation:
                print("Precarga de animes recientes abortada: la lista ha cambiado")
                return
            if anime.synopsis is not None and anime.genres is not None and anime.episodes is not None:
                continue
            try:
                anime_info = self.anime_provider_mgr.get_anime_info(anime.id)
                if anime_info is not None and generation == self.__recent_animes_generation:
                    self.recent_animes[index] = anime_info
            except Exception as e:
                print(f"Error al precargar info del anime {anime.id}: {e}")

    def load_animes(self) -> None:
        """Carga desde BD las cuatro listas de biblioteca."""
        self.animes_persistence.start()
        self.favourite_animes = self.animes_persistence.get_favourite_animes()
        self.finished_animes = self.animes_persistence.get_finished_animes()
        self.watching_animes = self.animes_persistence.get_watching_animes()
        self.pending_animes = self.animes_persistence.get_pending_animes()
