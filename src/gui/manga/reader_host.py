__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "reader_host.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Leer un capítulo dentro de la ventana: el lector y todo lo que hay que decidir a su alrededor.

``MangaReader`` enseña páginas; aquí se decide de qué sitio salen. Si uno falla se prueba el
siguiente que tenga el capítulo, y se dice. Si no queda ninguno, se ofrece el navegador con el
motivo: nunca una pantalla en blanco.
"""

import webbrowser

from typing import Callable, List, Optional, Tuple

import customtkinter as ctk

from APIs.common.manga_models import ChapterInfo, ChapterPages
from APIs.common.manga_rules import ChapterEntry
from dataPersistence.manga_records import ChapterProgress
from gui.components.manga_reader import MangaReader, ReadingPosition
from gui.components.seen_bar import SeenBar
from gui.manga.manga_texts import chapter_name, group_name
from gui.manga.work import Work
from gui.theme import MANGA_ACCENT, Metrics, Theme

#: Separación entre los bloques de la columna de la izquierda.
_BLOCK_GAP = 24
_CARD_PAD = 28
#: Cuánto se ve el aviso de que se ha cambiado de sitio.
_TOAST_MS = 6000


class ReaderHost:
    """El panel del lector sobre una ficha. Uno por capítulo abierto; al cerrarse, la ficha está debajo, igual."""

    def __init__(self, hub, work: Work, entry: ChapterEntry, on_closed: Callable[[], None]):
        """
        :param hub: MangaHub.
        :param work: La obra de la ficha.
        :param entry: Capítulo que se quiere leer, con todas sus versiones.
        :param on_closed: Se llama cuando se retira el panel, sea por lo que sea.
        """
        self.__hub = hub
        self.__work = work
        self.__entry = entry
        self.__on_closed = on_closed
        #: Las versiones que se pueden leer aquí, con el id de la obra en su sitio.
        self.__versions: List[Tuple[str, ChapterInfo]] = [
            (work.links[version.provider_id].manga_id, version) for version in entry.versions
            if version.external_url is None and version.provider_id in work.links]
        #: Versión que se está leyendo o pidiendo: las anteriores ya han fallado.
        self.__version = 0
        #: Número de la última petición: una respuesta con otro llega tarde.
        self.__request = 0
        self.__is_open = False
        self.__reader: Optional[MangaReader] = None
        self.__stage: Optional[ctk.CTkFrame] = None
        self.__card: Optional[ctk.CTkFrame] = None
        self.__loading_bar: Optional[ctk.CTkProgressBar] = None
        self.__toast: Optional[ctk.CTkFrame] = None
        self.__site_label: Optional[ctk.CTkLabel] = None

    # ------------------------------------------------------------------
    # Abrir y cerrar
    # ------------------------------------------------------------------
    def open(self) -> None:
        """Monta el panel y pide las páginas."""
        frame = self.__hub.main_window.show_reader_frame(self)
        self.__is_open = True
        self.__build(frame)
        if self.__versions:
            self.__ask(0)
        else:
            self.__show_browser_card(f"{chapter_name(self.__entry.key)} solo se puede leer en la web oficial.")

    def close_reader(self) -> None:
        """Lo llama la ventana al retirar el panel: con «Volver», al cambiar de vista o de medio y al cerrar."""
        self.__is_open = False
        self.__request += 1
        self.__hide_card()
        if self.__reader is not None:
            self.__reader.close()
            self.__reader = None
        self.__on_closed()

    def relayout_reader(self) -> None:
        """El lector se ajusta solo al cambiar de tamaño."""

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build(self, frame: ctk.CTkFrame) -> None:
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        self.__build_info(frame).grid(row=0, column=0, sticky="nsew",
                                      padx=(Metrics.CONTENT_PAD_X, 0), pady=(Metrics.PLAYER_PAD_TOP, Metrics.PLAYER_PAD_TOP))
        self.__stage = ctk.CTkFrame(frame, width=1, height=1, corner_radius=0, fg_color=Theme.VIDEO_BG)
        self.__stage.grid(row=0, column=1, sticky="nsew", padx=(Metrics.PLAYER_GAP, Metrics.CONTENT_PAD_X),
                          pady=(Metrics.PLAYER_PAD_TOP, Metrics.PLAYER_PAD_TOP))
        self.__stage.grid_rowconfigure(0, weight=1)
        self.__stage.grid_columnconfigure(0, weight=1)
        self.__reader = MangaReader(self.__stage, on_ready=self.__hide_card, on_error=self.__on_reader_error)
        self.__reader.grid(row=0, column=0, sticky="nsew")

    def __build_info(self, frame: ctk.CTkFrame) -> ctk.CTkFrame:
        """La columna de la izquierda, como la del reproductor: volver, qué se lee, de dónde sale y tu progreso."""
        work = self.__work
        info = ctk.CTkFrame(frame, width=Metrics.PLAYER_INFO_W, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        info.grid_columnconfigure(0, weight=1, minsize=Metrics.PLAYER_INFO_W)

        self.__button(info, "← Volver a la ficha", self.__go_back, False, height=32).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(info, text="LEYENDO", font=Theme.font(*Theme.T_LABEL), text_color=Theme.TXT_3, anchor="w", height=16
                     ).grid(row=1, column=0, sticky="w", pady=(_BLOCK_GAP, 6))
        title_font = Theme.font(22, True)
        ctk.CTkLabel(info, text=Theme.ellipsize(work.info.title, title_font, Metrics.PLAYER_INFO_W), font=title_font,
                     text_color=Theme.TXT, anchor="w", justify="left").grid(row=2, column=0, sticky="w")

        where = ctk.CTkFrame(info, height=1, fg_color=Theme.TRANSPARENT)
        where.grid(row=3, column=0, sticky="w", pady=(6, 0))
        name_font = Theme.font(Theme.T_SUB[0], True)
        ctk.CTkLabel(where, text=Theme.ellipsize(chapter_name(self.__entry.key), name_font, Metrics.PLAYER_INFO_W - 60, 1),
                     font=name_font, text_color=Theme.TXT, height=18).grid(row=0, column=0)
        ctk.CTkLabel(where, text=f" de {work.total_count}", font=Theme.font(*Theme.T_SUB), text_color=Theme.TXT_2, height=18
                     ).grid(row=0, column=1)
        self.__site_label = ctk.CTkLabel(info, text="", font=Theme.font(12), text_color=Theme.TXT_3, anchor="w", height=16)
        self.__site_label.grid(row=4, column=0, sticky="w", pady=(3, 0))
        self.__refresh_site()

        ctk.CTkLabel(info, text="TU PROGRESO", font=Theme.font(*Theme.T_LABEL), text_color=Theme.TXT_3, anchor="w", height=16
                     ).grid(row=5, column=0, sticky="w", pady=(_BLOCK_GAP, 8))
        seen_bar = SeenBar(info, Metrics.PLAYER_INFO_W, MANGA_ACCENT)
        seen_bar.grid(row=6, column=0, sticky="w")
        seen_bar.show(work.read_count, work.total_count, f"{work.read_count} de {work.total_count}")
        return info

    @staticmethod
    def __button(parent, text: str, command: Callable[[], None], is_primary: bool, height: int = 40) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent, text=f" {text} ", width=1, height=height, corner_radius=Metrics.RADIUS_CONTROL, command=command,
            font=Theme.font(Theme.T_UI[0], is_primary),
            fg_color=MANGA_ACCENT.base if is_primary else Theme.CARD,
            hover_color=MANGA_ACCENT.base if is_primary else Theme.CARD_HOVER,
            text_color=MANGA_ACCENT.ink if is_primary else Theme.TXT_2,
            border_width=0 if is_primary else 1, border_color=Theme.LINE
        )

    def __go_back(self) -> None:
        # after() porque cerrar el panel destruye el botón cuyo clic se está atendiendo.
        self.__hub.main_window.after(0, self.__hub.main_window.close_panel)

    def __site_name(self, index: int) -> str:
        return self.__hub.provider_mgr.get_provider_name(self.__versions[index][1].provider_id)

    def __refresh_site(self) -> None:
        """Quién sirve lo que se lee y quién lo ha traducido, si el sitio lo dice."""
        if not self.__versions or self.__version >= len(self.__versions):
            return
        chapter = self.__versions[self.__version][1]
        parts = [self.__site_name(self.__version), group_name(chapter.group), "en tu biblioteca" if self.__work.statuses else ""]
        self.__site_label.configure(text=Theme.ellipsize(" · ".join(part for part in parts if part), Theme.font(12),
                                                         Metrics.PLAYER_INFO_W, 1))

    # ------------------------------------------------------------------
    # Páginas
    # ------------------------------------------------------------------
    def __ask(self, version: int) -> None:
        """Pide las páginas a partir de una versión; las de antes ya se han probado."""
        self.__version = version
        self.__request += 1
        request = self.__request
        self.__show_loading()

        def _on_ready(pages: ChapterPages, index: int) -> None:
            if request == self.__request and self.__is_open:
                self.__on_pages(pages, version + index)

        def _on_failed() -> None:
            if request == self.__request and self.__is_open:
                self.__give_up()

        self.__hub.catalog.pages(self.__versions[version:], _on_ready, _on_failed)

    def __on_pages(self, pages: ChapterPages, version: int) -> None:
        self.__version = version
        self.__refresh_site()
        self.__show_loading()
        if version:
            self.__show_toast(f"{self.__site_name(0)} no responde. Seguimos en {self.__site_name(version)}.")
        self.__reader.open(pages, self.__place(self.__work.position(self.__entry.key), len(pages.urls)))

    def __place(self, progress: Optional[ChapterProgress], total: int) -> Optional[ReadingPosition]:
        """:return: Por dónde se dejó. Si este sitio lo reparte en otras páginas, hacia la misma altura del capítulo."""
        if progress is None or not total:
            return None
        if progress.total_pages == total:
            return ReadingPosition(progress.page, progress.fraction, total)
        page, fraction = divmod(progress.ratio * total, 1)
        return ReadingPosition(int(page), fraction, total)

    def __on_reader_error(self, _reason: str) -> None:
        """El sitio ha dado las páginas pero no se ven: vale tanto como no darlas."""
        if self.__version + 1 < len(self.__versions):
            self.__ask(self.__version + 1)
        else:
            self.__give_up()

    def __give_up(self) -> None:
        name = self.__site_name(0)
        others = ("" if len(self.__versions) < 2 else f", y {self.__site_name(1)} tampoco" if len(self.__versions) == 2
                  else ", y los demás sitios que lo tienen tampoco")
        self.__show_browser_card(f"{name} no lo está sirviendo{others}.")

    # ------------------------------------------------------------------
    # Tarjetas sobre las páginas
    # ------------------------------------------------------------------
    def __new_card(self) -> ctk.CTkFrame:
        """:return: El interior de una tarjeta nueva, en el centro y en lugar de la que hubiera."""
        self.__hide_card()
        # Hermana del lector y opaca: un widget hijo del lienzo quedaría debajo de las páginas.
        self.__card = ctk.CTkFrame(self.__stage, width=Metrics.PLAYER_CARD_W, height=1, corner_radius=14, fg_color=Theme.CARD,
                                   border_width=1, border_color=Theme.LINE)
        self.__card.place(relx=0.5, rely=0.5, anchor="center")
        content = ctk.CTkFrame(self.__card, width=Metrics.PLAYER_CARD_W - 2 * _CARD_PAD, height=1, fg_color=Theme.TRANSPARENT)
        content.grid(row=0, column=0, padx=_CARD_PAD, pady=(24, 26))
        content.grid_columnconfigure(0, minsize=Metrics.PLAYER_CARD_W - 2 * _CARD_PAD)
        return content

    def __card_text(self, content: ctk.CTkFrame, title: str, body: str) -> None:
        for row, (text, font, color, gap) in enumerate(((title, Theme.font(20, True), Theme.TXT, 0),
                                                        (body, Theme.font(*Theme.T_UI), Theme.TXT_2, 8))):
            ctk.CTkLabel(content, text=text, font=font, text_color=color, anchor="w", justify="left",
                         wraplength=Metrics.PLAYER_CARD_W - 2 * _CARD_PAD).grid(row=row, column=0, sticky="w", pady=(gap, 0))

    def __show_loading(self) -> None:
        content = self.__new_card()
        self.__card_text(content, f"Cargando el {chapter_name(self.__entry.key)[0].lower()}{chapter_name(self.__entry.key)[1:]}",
                         f"{self.__work.info.title} · {self.__site_name(self.__version)}")
        bar = ctk.CTkProgressBar(content, width=Metrics.PLAYER_CARD_W - 2 * _CARD_PAD, height=Metrics.PROGRESS_H,
                                 corner_radius=Metrics.PROGRESS_RADIUS, fg_color=Theme.LINE,
                                 progress_color=MANGA_ACCENT.base, mode="indeterminate")
        bar.grid(row=2, column=0, sticky="w", pady=(18, 0))
        bar.start()
        self.__loading_bar = bar

    def __show_browser_card(self, reason: str) -> None:
        content = self.__new_card()
        self.__card_text(content, "Este capítulo se abre en tu navegador", reason)
        buttons = ctk.CTkFrame(content, height=1, fg_color=Theme.TRANSPARENT)
        buttons.grid(row=2, column=0, sticky="w", pady=(20, 0))
        self.__button(buttons, "Abrir en el navegador ↗", self.__open_browser, True).grid(row=0, column=0)
        self.__button(buttons, "Volver a la ficha", self.__go_back, False).grid(row=0, column=1, padx=(10, 0))

    def __open_browser(self) -> None:
        chapter = self.__entry.versions[0]
        webbrowser.open(chapter.external_url or chapter.web_url)

    def __hide_card(self) -> None:
        if self.__loading_bar is not None:
            # Destruida en marcha, su animación seguiría llamando a un widget que ya no existe.
            self.__loading_bar.stop()
            self.__loading_bar = None
        if self.__card is not None and self.__card.winfo_exists():
            self.__card.destroy()
        self.__card = None

    def __show_toast(self, text: str) -> None:
        """Un aviso que se va solo, abajo, sin tapar lo que se lee."""
        if self.__toast is not None and self.__toast.winfo_exists():
            self.__toast.destroy()
        toast = self.__toast = ctk.CTkFrame(self.__stage, width=1, height=1, corner_radius=8, fg_color=Theme.BADGE_BG)
        ctk.CTkLabel(toast, text=text, font=Theme.font(*Theme.T_UI), text_color=Theme.BADGE_INK
                     ).grid(row=0, column=0, padx=16, pady=7)
        toast.place(relx=0.5, rely=1.0, y=-18, anchor="s")
        self.__hub.main_window.after(_TOAST_MS, lambda: toast.winfo_exists() and toast.destroy())
