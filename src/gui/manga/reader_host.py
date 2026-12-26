__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui.manga"
__module__ = "reader_host.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Leer dentro de la aplicación: el lector y todo lo que hay que decidir a su alrededor.

``MangaReader`` enseña páginas y ``reader_controls`` pinta los mandos; aquí se decide de qué sitio
salen, cuándo se guarda por dónde vas, qué viene al acabar y qué pasa si algo falla: nunca una
pantalla en blanco. Vale para todos los capítulos que se lean seguidos.
"""

import time
import webbrowser

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import customtkinter as ctk

from APIs.common.manga_models import ChapterInfo, ChapterPages, MangaProviderId
from APIs.common.manga_provider_mgr import Answer
from APIs.common.manga_rules import ChapterEntry, counted_numbers
from APIs.common.models import MediaType
from dataPersistence.library_status import LibraryStatus
from dataPersistence.manga_records import ChapterProgress
from gui.components.blurred_popup import BlurredPopup
from gui.components.chapter_end import Action, ChapterEndCard, EndContent
from gui.components.manga_reader import MangaReader, ReaderMode, ReadingSummary, are_strips
from gui.components.reader_controls import RULE_STEPS, ReaderActions, ReaderBar, ReaderInfo, ReaderMargins, ReaderView
from gui.components.reader_help import open_reader_help
from gui.manga.manga_texts import chapter_name, chapter_number, gap_text, group_name, plural, the_chapter
from gui.manga.reading import ChapterEnd, EndKind, ReadingLog, chapter_end, place_in
from gui.manga.work import Work
from gui.theme import MANGA_ACCENT, Metrics, Theme

_CARD_PAD = 28
#: Ancho de la tarjeta de un capítulo que no se puede leer: lleva dos botones.
_FAILURE_W = 470
#: Ancho de la del final cuando va suelta en el centro, y lo mínimo para ponerla en el sitio de una página.
_END_W = 560
_END_PAGE_MIN = (360, 520)
#: Cuánto se ve un aviso.
_TOAST_MS = 6000
#: Cada cuánto se miran el sitio y los mandos mientras se lee.
_TICK_MS = 100
#: Parte del capítulo a partir de la cual se va pidiendo el siguiente.
_AHEAD_FROM = 0.8
#: Páginas que tienen que fallar para ofrecer otro sitio a mitad de capítulo.
_FAILED_PAGES = 3
#: Espera tras el último cambio de tamaño antes de recordarlo.
_REMEMBER_AFTER_S = 1.0
#: Tiempo en el que no se atiende otra vez a una tecla que recrea la ventana o abre algo encima.
_KEY_GUARD_S = 0.6


@dataclass
class _Ahead:
    """Un capítulo pedido antes de llegar a él. pages vale None mientras no contesta nadie."""
    key: str
    pages: Optional[ChapterPages] = None
    version: int = 0


class ReaderHost:
    """El panel del lector sobre una ficha, desde que se abre un capítulo hasta que se vuelve a ella."""

    def __init__(self, hub, work: Work, entry: ChapterEntry, on_closed: Callable[[], None]):
        """
        :param hub: MangaHub.
        :param work: La obra de la ficha.
        :param entry: Capítulo que se quiere leer, con todas sus versiones.
        :param on_closed: Se llama cuando se retira el panel, sea por lo que sea.
        """
        self.__hub = hub
        self.__window = hub.main_window
        self.__preferences = hub.main_window.user_persistence
        self.__work = work
        self.__on_closed = on_closed
        self.__mode = ReaderMode(self.__preferences.get_reader_mode())
        self.__strip_width = self.__preferences.get_reader_width() or Metrics.READER_STRIP_W
        #: Cuándo se cambió el ancho, si aún no se ha recordado.
        self.__resized_at: Optional[float] = None
        #: Si en esta visita se ha enseñado que la obra ha pasado sola a «Finalizados».
        self.told_finished = False

        #: Número de la última petición: una respuesta con otro llega tarde.
        self.__request = 0
        self.__is_open = False
        self.__is_fullscreen = False
        self.__are_margins_hidden = False
        self.__guarded_until = 0.0
        self.__is_noted_as_opened = False
        self.__tick_job: Optional[str] = None
        #: Sitio que tiene la obra en páginas sueltas, si el suyo la da en tiras: de él se lee por páginas y a doble.
        self.__loose_site: Optional[MangaProviderId] = work.loose_site
        #: Si ya se ha mirado que no lo hay: una vez por visita, para no preguntar en cada capítulo.
        self.__has_no_loose = False

        self.__frame: Optional[ctk.CTkFrame] = None
        self.__stage: Optional[ctk.CTkFrame] = None
        self.__reader: Optional[MangaReader] = None
        self.__info: Optional[ReaderInfo] = None
        self.__bar: Optional[ReaderBar] = None
        self.__margins: Optional[ReaderMargins] = None
        self.__help: Optional[BlurredPopup] = None
        self.__card: Optional[ctk.CTkFrame] = None
        self.__loading_bar: Optional[ctk.CTkProgressBar] = None
        self.__toast: Optional[ctk.CTkFrame] = None
        self.__set_chapter(entry)

    def __set_chapter(self, entry: ChapterEntry) -> None:
        """Deja el estado de un capítulo que aún no se ha pedido."""
        self.__entry = entry
        self.__versions = self.__readable_versions(entry)
        #: Versión que se está leyendo o pidiendo: las anteriores ya han fallado.
        self.__version = 0
        #: Lo leído en ella. None hasta que se ve algo.
        self.__log: Optional[ReadingLog] = None
        #: Por dónde se iba al cambiar de sitio a mitad de capítulo: manda sobre lo guardado.
        self.__left_at: Optional[ChapterProgress] = None
        self.__ahead: Optional[_Ahead] = None
        self.__has_offered_site = self.__has_looked_for_loose = False
        #: Las páginas sueltas de este capítulo, si ya se han pedido.
        self.__loose_pages: Optional[ChapterPages] = None
        #: Lo que cuenta la tarjeta del final, si se ha llegado, y si va en el sitio de una página.
        self.__end: Optional[ChapterEnd] = None
        self.__is_read = self.__is_saved = False
        self.__is_end_beside = False
        self.__marked_before: List[str] = []
        self.__is_rating = False
        self.__refresh_work()

    def __readable_versions(self, entry: ChapterEntry) -> List[Tuple[str, ChapterInfo]]:
        """:return: Las versiones de un capítulo que se pueden leer aquí, con el id de la obra en su sitio."""
        links = self.__work.links
        versions = [(links[version.provider_id].manga_id, version) for version in entry.versions
                    if version.external_url is None and version.provider_id in links]
        # En tira se lee del sitio de siempre. sorted() respeta el orden que traen.
        return versions if self.__mode is ReaderMode.STRIP else sorted(
            versions, key=lambda version: version[1].provider_id is not self.__loose_site)

    def __refresh_work(self) -> None:
        """Lo que los mandos cuentan de la obra. Se calcula al cambiar y no en cada vuelta: son mil capítulos."""
        work, key = self.__work, self.__entry.key
        self.__seen_state = (work.record, work.entries)
        preceding, following = work.preceding(key), work.following(key)
        self.__facts = {
            "title": work.info.title, "chapter": chapter_name(key), "number": chapter_number(key), "total": work.total_count,
            "read": work.read_count, "volume": work.volume_of(key), "in_library": bool(work.statuses),
            "previous_number": chapter_number(preceding) if preceding is not None else None,
            "next_number": chapter_number(following) if following is not None else None}

    @property
    def chapter_key(self) -> str:
        """:return: El capítulo que se está leyendo, o el último que se ha leído."""
        return self.__entry.key

    # ------------------------------------------------------------------
    # Abrir y cerrar
    # ------------------------------------------------------------------
    def open(self) -> None:
        """Monta el panel y pide las páginas."""
        self.__frame = self.__window.show_reader_frame(self)
        self.__is_open = True
        self.__build()
        self.__start()
        self.__tick_job = self.__window.after(_TICK_MS, self.__tick)

    def close_reader(self) -> None:
        """Lo llama la ventana al retirar el panel: con «Volver», al cambiar de vista o de medio y al cerrar."""
        self.__is_open = False
        self.__request += 1
        if self.__tick_job is not None:
            self.__window.after_cancel(self.__tick_job)
            self.__tick_job = None
        self.__save_place()
        self.__remember_width()
        if self.__help is not None:
            # Va sobre la ventana y no dentro del panel: nadie más la quitaría.
            self.__help.destroy()
            self.__help = None
        self.__hide_card()
        if self.__reader is not None:
            self.__reader.close()
            self.__reader = None
        self.__on_closed()

    def relayout_reader(self) -> None:
        """El lector se ajusta solo al cambiar de tamaño."""

    def __later(self, command: Callable[[], None]) -> Callable[[], None]:
        """:return: Lo mismo, tras atender el clic: puede destruir el botón que se está pulsando."""
        return lambda: self.__window.after(0, lambda: self.__is_open and command())

    def __go_back(self) -> None:
        self.__window.after(0, self.__window.close_panel)

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def __build(self) -> None:
        frame = self.__frame
        self.__actions = ReaderActions(
            back=self.__go_back, step=self.__step, seek=lambda progress: self.__reader.go_to_progress(progress),
            set_mode=self.__set_mode, change_size=lambda steps: self.__reader.change_size(steps),
            toggle_shifted=lambda: self.__reader.set_shifted(not self.__reader.shifted),
            previous_chapter=self.__later(self.__previous_chapter), next_chapter=self.__later(self.__next_chapter), help=self.__later(self.__toggle_help),
            toggle_fullscreen=self.__later(self.__toggle_fullscreen))
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        self.__info = ReaderInfo(frame, self.__actions, MANGA_ACCENT)
        self.__stage = ctk.CTkFrame(frame, width=1, height=1, corner_radius=0, fg_color=Theme.VIDEO_BG)
        self.__stage.grid_rowconfigure(0, weight=1)
        self.__stage.grid_columnconfigure(0, weight=1)
        self.__bar = ReaderBar(frame, self.__actions, MANGA_ACCENT)
        self.__reader = MangaReader(self.__stage, on_ready=self.__on_ready, on_end=self.__on_end, on_past_end=self.__on_past_end,
                                    on_error=self.__on_reader_error, on_tap=self.__toggle_margins, on_layout=self.__on_layout)
        self.__reader.grid(row=0, column=0, sticky="nsew")
        self.__reader.set_strip_width(self.__strip_width)
        for keys, command in (("nN", self.__next_chapter), ("pP", self.__previous_chapter), ("fF", self.__toggle_fullscreen),
                              ("hH", self.__toggle_help)):
            for key in keys:
                self.__reader.add_key(f"<Key-{key}>", self.__later(command))
        self.__reader.add_key("<Escape>", self.__later(self.__on_escape))
        self.__arrange()
        self.__reader.focus_pages()

    def __arrange(self) -> None:
        """Coloca las páginas y los mandos que tocan: columna y barra dentro de la ventana, márgenes y pie fuera de ella."""
        docked, full = (self.__info, self.__bar), self.__is_fullscreen
        if full and self.__margins is None:
            self.__margins = ReaderMargins(self.__frame, self.__actions, MANGA_ACCENT)
        background = Theme.CARD_HOVER if full else Theme.VIDEO_BG
        if full:
            for widget in docked:
                widget.grid_remove()
            self.__place_margins()
            self.__stage.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        else:
            for widget in self.__margins.widgets if self.__margins is not None else ():
                widget.grid_remove()
            top, side = Metrics.PLAYER_PAD_TOP, (Metrics.PLAYER_GAP, Metrics.CONTENT_PAD_X)
            self.__info.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(Metrics.CONTENT_PAD_X, 0), pady=top)
            self.__stage.grid(row=0, column=1, sticky="nsew", padx=side, pady=(top, 0))
            self.__bar.grid(row=1, column=1, sticky="ew", padx=side, pady=(0, top))
        self.__stage.configure(fg_color=background)
        self.__reader.set_background(background)
        self.__reader.set_cursor_hiding(full)
        self.__refresh_controls()

    def __place_margins(self) -> None:
        cells = ((self.__margins.left, 0, 0, 1, "nsew"), (self.__margins.right, 0, 2, 1, "nsew"),
                 (self.__margins.footer, 1, 0, 3, "ew"))
        for widget, row, column, span, sticky in cells:
            if self.__are_margins_hidden:
                widget.grid_remove()
            else:
                widget.grid(row=row, column=column, columnspan=span, sticky=sticky)

    # ------------------------------------------------------------------
    # Mandos
    # ------------------------------------------------------------------
    def __refresh_controls(self) -> None:
        """Pinta los mandos que se ven con lo que hay ahora en el lector."""
        reader, view = self.__reader, self.__view()
        if self.__is_fullscreen:
            if not self.__are_margins_hidden:
                self.__margins.show(view)
        else:
            self.__info.show(view)
            self.__bar.show(view)
        if reader.strip_width != self.__strip_width:
            self.__strip_width, self.__resized_at = reader.strip_width, time.monotonic()

    def __view(self) -> ReaderView:
        reader, position = self.__reader, self.__reader.position()
        total, strips = position.total, reader.is_strips()
        if self.__log is None or not total:
            place, left, steps, step, progress = "", "", RULE_STEPS, 0, 0.0
        elif strips:
            percent, progress = round(position.ratio * 100), position.ratio
            place, left = f"{percent} %", f"el {100 - percent} %" if percent < 100 else "Nada"
            steps, step = RULE_STEPS, max(1, round(progress * RULE_STEPS))
        else:
            pages, progress = reader.current_pages(), reader.progress()
            step, steps = pages[-1] + 1, total
            place = f"{' y '.join(str(page + 1) for page in pages)} de {total}"
            left = plural(total - step, "página", "páginas") if step < total else "Nada"
        size = f"Ancho {reader.strip_width}" if reader.mode is ReaderMode.STRIP else (
            "Entera" if reader.zoom == 1 else f"{round(reader.zoom * 100)} %")
        return ReaderView(source=self.__source_text(), mode=reader.mode, strips=strips, only_strip=bool(strips) and not self.__has_loose_version(), shifted=reader.shifted, size=size, place=place,
                          left=left, progress=progress, steps=steps, step=step, **self.__facts)

    def __source_text(self) -> str:
        """:return: Quién sirve lo que se lee y quién lo ha traducido, si el sitio lo dice."""
        if self.__version >= len(self.__versions):
            return ""
        group = group_name(self.__versions[self.__version][1].group)
        return f"{self.__site_name(self.__version)}{f' · {group}' if group else ''}"

    def __site_name(self, index: int) -> str:
        return self.__hub.provider_mgr.get_provider_name(self.__versions[index][1].provider_id)

    def __step(self, direction: int) -> None:
        # after() porque al final puede cambiar de capítulo, y con él la tarjeta y los mandos.
        self.__window.after(0, lambda: self.__is_open and (self.__reader.go_next if direction > 0 else self.__reader.go_previous)())
        self.__reader.focus_pages()

    def __set_mode(self, mode: ReaderMode) -> None:
        """El modo que se elige vale para todo lo que se lea desde ahora."""
        if mode is not self.__mode:
            # Lo pedido por adelantado puede ser del sitio que ya no toca.
            self.__ahead = None if self.__loose_site is not None else self.__ahead
            self.__mode = mode
            self.__hub.remember(lambda: self.__preferences.set_reader_mode(self.__mode.value))
        if mode is not ReaderMode.STRIP and self.__has_loose_version():
            self.__read_loose()
        else:
            self.__reader.set_mode(mode)
        self.__reader.focus_pages()

    def __remember_width(self) -> None:
        if self.__resized_at is not None:
            self.__resized_at = None
            self.__hub.remember(lambda: self.__preferences.set_reader_width(self.__strip_width))

    def __on_layout(self) -> None:
        """Ha cambiado el modo o el tamaño: los mandos lo dicen, y la tarjeta del final puede ir de otra forma."""
        if self.__reader is None or self.__bar is None:
            return
        self.__refresh_controls()
        if self.__end is not None and self.__is_end_beside != self.__fits_beside():
            self.__show_end_card()

    def __toggle_margins(self) -> None:
        if self.__is_fullscreen:
            self.__are_margins_hidden = not self.__are_margins_hidden
            self.__place_margins()
            self.__refresh_controls()

    def __is_guarded(self) -> bool:
        """:return: True si esto se acaba de pulsar: al recrearse la ventana se pierde que la tecla sigue pulsada."""
        now, guarded_until = time.monotonic(), self.__guarded_until
        if now >= guarded_until:
            self.__guarded_until = now + _KEY_GUARD_S
        return now < guarded_until

    def __toggle_fullscreen(self) -> None:
        if self.__is_guarded():
            return
        self.__is_fullscreen, self.__are_margins_hidden = not self.__is_fullscreen, False
        if self.__is_fullscreen:
            self.__arrange()
            self.__window.enter_panel_fullscreen()
        else:
            self.__window.exit_panel_fullscreen()
            self.__arrange()
        self.__on_layout()
        self.__reader.focus_pages(force=True)

    def __toggle_help(self) -> None:
        if self.__is_guarded():
            return
        if self.__help is not None:
            self.__close_help()
            return
        self.__help = open_reader_help(self.__window, self.__later(self.__close_help))
        for sequence in ("<Escape>", "<Key-h>", "<Key-H>"):
            self.__help.bind(sequence, lambda _event: self.__later(self.__close_help)())
        # Con el teclado en ella, las flechas no mueven las páginas de debajo.
        self.__help.focus_set()

    def __close_help(self) -> None:
        if self.__help is not None:
            self.__help.destroy()
            self.__help = None
            self.__reader.focus_pages()

    def __on_escape(self) -> None:
        if self.__is_fullscreen:
            self.__guarded_until = 0.0
            self.__toggle_fullscreen()
        else:
            self.__go_back()

    # ------------------------------------------------------------------
    # Mientras se lee
    # ------------------------------------------------------------------
    def __tick(self) -> None:
        """Una vuelta: mandos, sitio, lo que se pide por adelantado y lo que está fallando."""
        self.__tick_job = self.__window.after(_TICK_MS, self.__tick)
        if self.__seen_state[0] is not self.__work.record or self.__seen_state[1] is not self.__work.entries:
            # Otro sitio ha contestado, o la obra acaba de guardarse.
            self.__refresh_work()
            if self.__end is not None:
                self.__show_end_card()
        self.__refresh_controls()
        if self.__resized_at is not None and time.monotonic() - self.__resized_at > _REMEMBER_AFTER_S:
            self.__remember_width()
        if self.__log is None or not self.__reader.is_ready:
            return
        reader = self.__reader
        self.__log.tick(reader.position(), bool(reader.is_strips()), reader.moved)
        self.__note_as_opened()
        if reader.is_strips():
            if not self.__has_loose_version():
                self.__look_for_loose_pages()
            elif self.__mode is not ReaderMode.STRIP:
                self.__read_loose()
                return
        if reader.progress() >= _AHEAD_FROM:
            self.__ask_ahead()
        if not self.__has_offered_site and self.__version + 1 < len(self.__versions) and len(reader.summary().failed) >= _FAILED_PAGES:
            self.__offer_site()

    def __save_place(self) -> None:
        reader = self.__reader
        if self.__log is not None and reader is not None and reader.is_ready:
            self.__log.save(reader.position(), bool(reader.is_strips()), reader.moved)

    def __note_as_opened(self) -> None:
        """Recuerda que es lo último que se ha abierto, entre los dos medios. Una obra sin fila, cuando la tenga."""
        if self.__is_noted_as_opened or self.__work.record is None:
            return
        self.__is_noted_as_opened = True
        key = str(self.__work.record.id)
        self.__hub.remember(lambda: self.__preferences.push_last_opened_media(MediaType.MANGA.value, key))

    def __next_chapter(self) -> None:
        self.__change_chapter(self.__work.following(self.__entry.key), "No hay más capítulos.")

    def __previous_chapter(self) -> None:
        self.__change_chapter(self.__work.preceding(self.__entry.key), "Es el primer capítulo.")

    def __change_chapter(self, key: Optional[str], otherwise: str = "") -> None:
        """Deja el capítulo guardando por dónde iba y pasa a otro. El que se deja a medias no se marca."""
        entry = self.__work.entry(key) if key is not None else None
        if entry is None:
            self.__show_toast(otherwise)
            return
        self.__save_place()
        ahead = self.__ahead
        self.__hide_toast()
        self.__set_chapter(entry)
        if ahead is not None and ahead.key == key and ahead.pages is not None:
            self.__request += 1
            self.__on_pages(ahead.pages, ahead.version)
        else:
            self.__reader.close()
            self.__start()

    def __ask_ahead(self) -> None:
        """Al acercarse al final, pide el capítulo siguiente y baja sus primeras páginas."""
        following = self.__work.following(self.__entry.key)
        if self.__ahead is not None or following is None:
            return
        ahead = self.__ahead = _Ahead(following)
        versions = self.__readable_versions(self.__work.entry(following))
        if not versions:
            return

        def _on_ready(pages: ChapterPages, index: int) -> None:
            if self.__is_open and self.__ahead is ahead:
                ahead.pages, ahead.version = pages, index
                self.__reader.prefetch(pages)

        # Si no lo da nadie se callará: al abrirlo se vuelve a intentar, y entonces sí se dice.
        self.__hub.catalog.pages(versions, _on_ready, lambda _answers: None)

    # ------------------------------------------------------------------
    # Páginas
    # ------------------------------------------------------------------
    def __start(self) -> None:
        """Pide el capítulo actual desde su primera versión."""
        self.__refresh_controls()
        if self.__versions:
            self.__ask(0)
        else:
            self.__show_failure("Este capítulo se abre en tu navegador", f"{chapter_name(self.__entry.key)} solo se puede leer en la web oficial.", False)

    def __ask(self, version: int) -> None:
        """Pide las páginas a partir de una versión; las de antes ya se han probado."""
        self.__version = version
        self.__request += 1
        request = self.__request
        self.__show_loading()

        def _on_ready(pages: ChapterPages, index: int) -> None:
            if request == self.__request and self.__is_open:
                self.__on_pages(pages, version + index)

        def _on_failed(answers: List[Answer]) -> None:
            if request == self.__request and self.__is_open:
                self.__give_up(answers)

        self.__hub.catalog.pages(self.__versions[version:], _on_ready, _on_failed)

    def __on_pages(self, pages: ChapterPages, version: int) -> None:
        self.__version = version
        self.__show_loading()
        total, progress = len(pages.urls), self.__left_at or self.__work.position(self.__entry.key)
        position = place_in(progress, total)
        if version:
            moved = position is not None and progress.total_pages != total
            self.__show_toast(f"{self.__site_name(0)} no responde. Seguimos en {self.__site_name(version)}"
                              f"{', cerca de donde ibas' if moved else ''}.")
        self.__reader.open(pages, position, self.__mode)
        self.__refresh_controls()

    def __on_ready(self) -> None:
        self.__hide_card()
        self.__log = ReadingLog(self.__work, self.__entry.key, self.__versions[self.__version][1].provider_id, self.__reader.position())
        self.__refresh_controls()

    def __on_reader_error(self, _reason: str) -> None:
        """El sitio ha dado las páginas pero no se ven: vale tanto como no darlas."""
        if self.__version + 1 < len(self.__versions):
            self.__ask(self.__version + 1)
        else:
            self.__give_up([])

    def __offer_site(self) -> None:
        """A mitad de capítulo no se cambia solo: lo que ya ha llegado se puede seguir leyendo."""
        self.__has_offered_site = True
        name = self.__site_name(self.__version + 1)
        self.__show_toast(f"A {self.__site_name(self.__version)} se le resisten varias páginas.",
                          (f"Seguir en {name}", lambda: self.__switch_site(self.__version + 1)), lasts=False)

    def __has_loose_version(self) -> bool:
        """:return: Si lo que se lee viene en tiras y queda por probar un sitio que lo tiene en páginas sueltas."""
        return bool(self.__reader.is_strips()) and any(version.provider_id is self.__loose_site
                                                       for _, version in self.__versions[self.__version + 1:])

    def __look_for_loose_pages(self) -> None:
        """El capítulo viene en tiras pegadas: mira si otro sitio lo tiene en páginas sueltas. Si es así, los modos se activan solos."""
        if self.__has_looked_for_loose or self.__has_no_loose:
            return
        self.__has_looked_for_loose = True
        versions, entry = self.__versions[self.__version + 1:], self.__entry

        def _on_answer(pages: Optional[ChapterPages], index: int) -> None:
            if pages is None:
                self.__has_no_loose = True
                return
            self.__loose_site = versions[index][1].provider_id
            if self.__is_open and self.__entry is entry:
                self.__loose_pages = pages
                self.__refresh_controls()

        self.__hub.catalog.loose_pages(versions, are_strips, _on_answer)

    def __read_loose(self) -> None:
        """Pasa al sitio que lo tiene en páginas sueltas, por la misma altura y sin decir nada: es el mismo capítulo."""
        # Pasa a ser su primera versión; si fallara, detrás siguen las demás.
        self.__versions, self.__ahead = self.__readable_versions(self.__entry), None
        self.__switch_site(0, self.__loose_pages)

    def __switch_site(self, version: int, pages: Optional[ChapterPages] = None) -> None:
        """Sigue en otro sitio por la misma altura del capítulo. Cada uno lo reparte en sus páginas.

        :param pages: Las que da esa versión, si ya se han pedido.
        """
        position = self.__reader.position()
        self.__save_place()
        self.__hide_toast()
        self.__left_at = ChapterProgress(self.__entry.key, position.page, position.fraction, position.total)
        self.__log = None
        if pages is not None:
            self.__request += 1
            self.__on_pages(pages, version)
        else:
            self.__reader.close()
            self.__ask(version)

    def __give_up(self, answers: List[Answer]) -> None:
        """No queda ningún sitio: se dice por qué y se ofrece reintentar o el navegador."""
        names = [self.__site_name(index) for index in range(len(self.__versions))]
        others = ("" if len(names) < 2 else f", y {names[1]} tampoco" if len(names) == 2 else ", y los demás sitios que lo tienen tampoco")
        if answers and all(answer.detail.startswith("no contesta") for answer in answers):
            self.__show_failure("No se ha podido abrir el capítulo", f"{names[0]} no contesta{others}. Puede que no haya conexión.", True)
        else:
            self.__show_failure("Este capítulo se abre en tu navegador", f"{names[0]} no lo está sirviendo{others}.", True)

    def __retry(self) -> None:
        self.__log = None
        self.__reader.close()
        self.__start()

    def __open_browser(self) -> None:
        """Abre el capítulo fuera, en un sitio sin anuncios que engañen si lo tiene alguno."""
        manager = self.__hub.provider_mgr
        chapter = min(self.__entry.versions, key=lambda version: (
            version.external_url is None, version.provider_id not in manager.list_providers()
            or not manager.get(version.provider_id).CLEAN_WEBSITE))
        webbrowser.open(chapter.external_url or chapter.web_url)

    # ------------------------------------------------------------------
    # El final
    # ------------------------------------------------------------------
    def __on_end(self, summary: ReadingSummary) -> None:
        """Se ha llegado a la última página: se marca si se ha leído, y se pone detrás la tarjeta."""
        key, reader = self.__entry.key, self.__reader
        if self.__log is None:
            return
        if not self.__is_read:
            self.__is_read = key in self.__work.read or self.__log.is_read(summary, reader.position(), reader.current_pages())
        elif self.__end is not None:
            # Ha vuelto atrás y ha llegado otra vez: no hay nada que cambiar.
            return
        self.__finish()

    def __finish(self) -> None:
        if self.__is_read:
            self.__is_saved = self.__log.finish(self.__reader.position(), bool(self.__reader.is_strips()))
        self.__refresh_work()
        self.__show_end_card()
        self.__ask_ahead()

    def __on_past_end(self) -> None:
        """Se quiere seguir: a la tarjeta del final y, desde ella, al capítulo siguiente."""
        if self.__log is None:
            return
        if self.__end is None:
            # La última página aún no ha llegado.
            self.__on_end(self.__reader.summary())
            self.__reader.show_end()
        elif self.__end.following is not None:
            self.__window.after(0, lambda: self.__is_open and self.__next_chapter())

    def __fits_beside(self) -> bool:
        """:return: Si la tarjeta va en el sitio de una página: a doble, a pantalla completa y si cabe."""
        if not self.__is_fullscreen or self.__reader.mode is not ReaderMode.DOUBLE:
            return False
        width, height = self.__reader.end_page_size()
        return width >= _END_PAGE_MIN[0] and height >= _END_PAGE_MIN[1]

    def __show_end_card(self) -> None:
        """Pone detrás de la última página la tarjeta del final, o la rehace con lo que haya cambiado."""
        reader, is_strip = self.__reader, self.__reader.mode is ReaderMode.STRIP
        self.__end = chapter_end(self.__work, self.__entry.key)
        beside = self.__is_end_beside = self.__fits_beside()
        if beside:
            width = reader.end_page_size()[0]
        else:
            low, high = Metrics.READER_END_W
            width = min(max(low, min(reader.strip_width, high)) if is_strip else _END_W,
                        max(320, Metrics.to_logical(reader, reader.winfo_width()) - 20))
        reader.set_end(ChapterEndCard(reader.end_parent, self.__end_content(self.__end, beside), MANGA_ACCENT, width,
                                      is_page=beside, is_floating=not beside and not is_strip), beside)

    def __end_content(self, end: ChapterEnd, beside: bool) -> EndContent:
        """Lo que dice la tarjeta en cada uno de los finales."""
        work, key = self.__work, self.__entry.key
        title, body, undo, warning = f"Has terminado {the_chapter(key)}", "", None, ""
        done = "Leído" if self.__is_read and self.__is_saved else ""
        if done and counted_numbers([key]) and not work.is_part(key):
            # Una parte o un extra no suman: «0 de 865» después de leer uno parecería un error.
            done += f" · {work.read_count} de {work.total_count}"
        rating, primary, next_text = None, None, ""
        others: List[Action] = []

        if end.kind is EndKind.FINISHED:
            title, done = f"Has terminado {work.info.title}", f"{work.read_count} de {work.total_count} leídos" if done else ""
            if work.auto_finished_from is not None:
                body, undo = "La obra está acabada y la hemos pasado a «Finalizados».", ("Deshacer", self.__later(self.__undo_finish))
                self.told_finished = True
            elif LibraryStatus.FINISHED in work.statuses:
                body = "La tienes en «Finalizados»."
            else:
                body = "La obra está acabada."
            if self.__is_rating:
                rating = (work.record.rating, work.set_rating)
            else:
                primary = ("Puntuarla", self.__later(self.__rate))
            if end.following is not None:
                others.append((f"Ver el {chapter_number(end.following)}", self.__later(self.__next_chapter)))
        elif end.kind is EndKind.UP_TO_DATE:
            title, body = "Estás al día", f"Has leído el último capítulo, el {chapter_number(key)}."
            if key.startswith("x:"):
                title, body = f"Has terminado {the_chapter(key)}", ""
            elif LibraryStatus.WATCHING in work.statuses:
                body += " Sigue en «Leyendo», y en la portada verás el próximo en cuanto salga."
        else:
            number = chapter_number(end.following)
            go = self.__later(self.__next_chapter)
            if end.kind is EndKind.PART:
                body, primary = f"Después viene el {number}.", (f"Ver el {number}", go)
                warning = "Puede ser el mismo capítulo en otra versión."
                if end.missing is not None:
                    warning += f" {gap_text(*end.missing, work.missing_reason())}"
                if end.skip_to is not None:
                    skip_to = end.skip_to
                    others.append((f"Saltar al {chapter_number(skip_to)}", self.__later(lambda: self.__change_chapter(skip_to))))
            else:
                body, primary = f"Sigue el {number}.", (f"Seguir por el {number}", go)
                if end.missing is not None:
                    body = f"El siguiente que hay es el {number}."
                    warning = gap_text(*end.missing, work.missing_reason())
            next_text = body[:-1]
            if beside:
                primary = ("Pasar la página", go)

        offer, accept = self.__offer_text(end)
        if not self.__is_read:
            title = f"Final d{the_chapter(key)}"
            offer, accept = "No lo hemos marcado como leído: has pasado las páginas muy deprisa.", ("Marcarlo como leído", self.__later(self.__mark_read))
        elif not self.__is_saved:
            warning = "No se ha podido guardar que lo has leído."
        elif self.__marked_before and undo is None:
            undo = ("Deshacer", self.__later(self.__undo_before))
        others.append(("Volver a la ficha", self.__go_back))
        return EndContent(title, body, done, undo, warning, offer, accept, rating, primary, tuple(others),
                          number=chapter_number(key) if beside and next_text else "", next_text=next_text if beside else "")

    def __offer_text(self, end: ChapterEnd) -> Tuple[str, Optional[Action]]:
        """:return: «Tienes 8 anteriores sin marcar, del 41 al 48.» y su botón, o nada si no hay."""
        unread = end.unread_before
        if not unread:
            return "", None
        action = self.__later(self.__mark_before)
        if len(unread) == 1:
            return f"Tienes el {unread[0]} sin marcar.", ("Marcarlo también", action)
        where = f", del {unread[0]} al {unread[-1]}" if unread[-1] - unread[0] == len(unread) - 1 else ""
        return f"Tienes {len(unread)} anteriores sin marcar{where}.", ("Marcarlos también", action)

    def __mark_read(self) -> None:
        self.__is_read = True
        self.__finish()

    def __mark_before(self) -> None:
        """Marca también los anteriores. Si con eso queda leída y ha acabado, la obra pasa a «Finalizados»."""
        self.__marked_before = self.__work.set_read(self.__entry.key, True, lambda _record: None, finishes=True) or []
        self.__refresh_end()

    def __undo_before(self) -> None:
        self.__work.undo_read(self.__marked_before)
        self.__marked_before = []
        self.__refresh_end()

    def __undo_finish(self) -> None:
        self.__work.undo_auto_finish()
        self.__refresh_end()

    def __rate(self) -> None:
        self.__is_rating = True
        self.__refresh_end()

    def __refresh_end(self) -> None:
        self.__refresh_work()
        self.__show_end_card()
        self.__reader.focus_pages()

    # ------------------------------------------------------------------
    # Tarjetas y avisos sobre las páginas
    # ------------------------------------------------------------------
    def __new_card(self, width: int = Metrics.PLAYER_CARD_W) -> ctk.CTkFrame:
        """:return: El interior de una tarjeta nueva, en el centro y en lugar de la que hubiera."""
        self.__hide_card()
        # Hermana del lector y opaca: un widget hijo del lienzo quedaría debajo de las páginas.
        self.__card = ctk.CTkFrame(self.__stage, width=width, height=1, corner_radius=14, fg_color=Theme.CARD,
                                   border_width=1, border_color=Theme.LINE)
        self.__card.place(relx=0.5, rely=0.5, anchor="center")
        content = ctk.CTkFrame(self.__card, width=width - 2 * _CARD_PAD, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        content.grid(row=0, column=0, padx=_CARD_PAD, pady=(24, 26))
        Metrics.strut(content, width - 2 * _CARD_PAD).grid(row=9, column=0)
        return content

    @staticmethod
    def __card_text(content: ctk.CTkFrame, title: str, body: str, width: int = Metrics.PLAYER_CARD_W) -> None:
        for row, (text, font, color, gap) in enumerate(((title, Theme.font(20, True), Theme.TXT, 0),
                                                        (body, Theme.font(*Theme.T_UI), Theme.TXT_2, 8))):
            ctk.CTkLabel(content, text=text, font=font, text_color=color, anchor="w", justify="left",
                         wraplength=width - 2 * _CARD_PAD).grid(row=row, column=0, sticky="w", pady=(gap, 0))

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

    def __show_loading(self) -> None:
        content = self.__new_card()
        self.__card_text(content, f"Cargando {the_chapter(self.__entry.key)}", f"{self.__work.info.title} · {self.__site_name(self.__version)}")
        bar = ctk.CTkProgressBar(content, width=Metrics.PLAYER_CARD_W - 2 * _CARD_PAD, height=Metrics.PROGRESS_H,
                                 corner_radius=Metrics.PROGRESS_RADIUS, fg_color=Theme.LINE,
                                 progress_color=MANGA_ACCENT.base, mode="indeterminate")
        bar.grid(row=2, column=0, sticky="w", pady=(18, 0))
        bar.start()
        self.__loading_bar = bar

    def __show_failure(self, title: str, reason: str, can_retry: bool) -> None:
        self.__log = None
        content = self.__new_card(_FAILURE_W)
        self.__card_text(content, title, reason, _FAILURE_W)
        buttons = ctk.CTkFrame(content, height=1, corner_radius=0, fg_color=Theme.TRANSPARENT)
        buttons.grid(row=2, column=0, sticky="w", pady=(20, 0))
        self.__button(buttons, "Abrir en el navegador ↗", self.__open_browser, True).grid(row=0, column=0)
        second = ("Reintentar", self.__later(self.__retry)) if can_retry else ("Volver a la ficha", self.__go_back)
        self.__button(buttons, *second, False).grid(row=0, column=1, padx=(10, 0))

    def __hide_card(self) -> None:
        if self.__loading_bar is not None:
            # Destruida en marcha, su animación seguiría llamando a un widget que ya no existe.
            self.__loading_bar.stop()
            self.__loading_bar = None
        if self.__card is not None and self.__card.winfo_exists():
            self.__card.destroy()
        self.__card = None

    def __hide_toast(self) -> None:
        if self.__toast is not None and self.__toast.winfo_exists():
            self.__toast.destroy()
        self.__toast = None

    def __show_toast(self, text: str, action: Optional[Action] = None, lasts: bool = True) -> None:
        """Un aviso abajo, sin tapar lo que se lee.

        :param action: Lo que ofrece, si ofrece algo.
        :param lasts: Se va solo al rato. Si no, se queda hasta que se cambie de capítulo.
        """
        self.__hide_toast()
        toast = self.__toast = ctk.CTkFrame(self.__stage, width=1, height=1, corner_radius=8, fg_color=Theme.BADGE_BG,
                                            border_width=1, border_color=Theme.TXT_3)
        ctk.CTkLabel(toast, text=text, font=Theme.font(*Theme.T_UI), text_color=Theme.BADGE_INK).grid(row=0, column=0, padx=16, pady=7)
        if action is not None:
            ctk.CTkButton(toast, text=action[0], command=self.__later(action[1]), width=1, height=28, corner_radius=6,
                          font=Theme.font(Theme.T_UI[0], True), fg_color=Theme.BADGE_INK, hover_color=Theme.BADGE_INK,
                          text_color=Theme.BADGE_BG).grid(row=0, column=1, padx=(0, 8), pady=7)
        toast.place(relx=0.5, rely=1.0, y=-18, anchor="s")
        if lasts:
            self.__window.after(_TOAST_MS, lambda: toast.winfo_exists() and toast.destroy())
