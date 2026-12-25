__author__ = "Jose David Escribano Orts"
__subsystem__ = "gui"
__module__ = "episode_refresher.py"
__version__ = "0.3"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

"""Refresco en segundo plano de los episodios guardados en la biblioteca.

``ANIMES.episodes`` es el recuento del día en que se abrió la ficha, así que un
anime en emisión se queda atrás. Este servicio vuelve a preguntar al proveedor
de cada fila sin que ninguna vista espere: las vistas pintan con lo guardado y
se suscriben para repintar en el sitio lo que cambie.

Escribe en la biblioteca sin que el usuario lo pida, y por eso es conservador:

- cada fila se pide a **su** proveedor (``strict=True``): con fallback, el mismo
  slug en otro sitio puede tener otra cuenta de episodios;
- una respuesta sin episodios no escribe nada;
- solo se toca la columna ``episodes``, y solo si cambia el recuento.

Los turnos, las repeticiones y los proveedores caídos son cosa de ``ProviderQueue``.
"""
import copy

from typing import Callable, Iterable, List, Optional

from APIs.common.animeProviderMgr import AnimeProviderManager
from APIs.common.models import AnimeInfo, AnimeProviderId
from dataPersistence.animesPersistence import AnimeRecord, AnimesPersistence
from gui.provider_queue import ProviderQueue, ProviderTask


class EpisodeRefresher:
    """Refresca filas de la biblioteca de anime y avisa de las que cambian.

    La red va en los hilos de la cola; escribir en la BD y avisar a las vistas, en
    el hilo de Tk.
    """

    def __init__(self, main_window, anime_provider_mgr: AnimeProviderManager,
                 animes_persistence: AnimesPersistence):
        """Crea el servicio, sin lanzar nada todavía.

        :param main_window: Ventana principal; se usa para volver al hilo de Tk.
        :param anime_provider_mgr: Gestor de proveedores.
        :param animes_persistence: Persistencia de la biblioteca.
        """
        self.__main_window = main_window
        self.__anime_provider_mgr = anime_provider_mgr
        self.__animes_persistence = animes_persistence

        self.__queue: ProviderQueue[AnimeInfo] = ProviderQueue(main_window, self.__fetch, self.__apply)
        self.__listeners: List[Callable[[AnimeRecord], None]] = []

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def subscribe(self, listener: Callable[[AnimeRecord], None]) -> None:
        """Registra a quien hay que avisar, en el hilo de Tk, con cada fila que cambie.

        :param listener: Recibe la fila ya releída de la BD. Debe comprobar
            ``winfo_exists()`` de sus widgets: la vista puede no estar en pantalla.
        """
        self.__listeners.append(listener)

    def refresh(self, anime_records: Iterable[AnimeRecord], urgent: bool = False) -> None:
        """Encola las filas que no se hayan comprobado hace poco y vuelve en el acto.

        Se saltan las filas sin proveedor, las que ya están en curso y las de un
        proveedor dado por caído.

        :param anime_records: Filas a comprobar.
        :param urgent: Las pone delante de la cola, en el orden dado: es lo que
            la vista tiene en pantalla.
        """
        self.__queue.add((ProviderTask(record.provider_id, str(record.anime_id))
                          for record in anime_records if record.provider_id is not None), urgent=urgent)

    def forget_failures(self) -> None:
        """Vuelve a preguntar a los proveedores que se habían dado por caídos."""
        self.__queue.forget_failures()

    def cached_info(self, anime_id: str, provider_id: Optional[AnimeProviderId]) -> Optional[AnimeInfo]:
        """La ficha que trajo el último refresco, si es de ese proveedor y sigue fresca.

        :param anime_id: Identificador de la fila.
        :param provider_id: Proveedor al que se iba a pedir la ficha.
        :return: Una copia, porque la ficha reordena sus episodios en el sitio; o
            ``None`` si no hay nada aprovechable.
        """
        if provider_id is None:
            return None
        return copy.deepcopy(self.__queue.result(ProviderTask(provider_id, str(anime_id))))

    # ------------------------------------------------------------------
    # Hilo de cada proveedor
    # ------------------------------------------------------------------
    def __fetch(self, task: ProviderTask) -> Optional[AnimeInfo]:
        """Pide la ficha a su proveedor y a ninguno más. Sin episodios no vale."""
        anime_info, _ = self.__anime_provider_mgr.get_anime_info_with_provider(
            task.key, provider_id=task.provider_id, strict=True)
        return anime_info if anime_info is not None and anime_info.episodes else None

    # ------------------------------------------------------------------
    # Hilo de Tk
    # ------------------------------------------------------------------
    def __apply(self, task: ProviderTask, anime_info: AnimeInfo) -> None:
        """Persiste el recuento nuevo, si cambió, y avisa a las vistas.

        Se relee la fila antes de escribir: mientras llegaba la respuesta pudo
        borrarse o reapuntarse a otro proveedor, y entonces el dato ya no es suyo.
        """
        if not self.__main_window.winfo_exists():
            return
        anime_id, episodes = task.key, anime_info.episodes
        anime_record = self.__animes_persistence.get_anime_by_anime_id(anime_id)
        if anime_record is None or anime_record.provider_id != task.provider_id:
            return
        if len(anime_record.episodes) == len(episodes):
            return
        # Antes de cambiarlo: es lo que había hasta ahora.
        self.__main_window.episode_news.note_known([anime_record])
        if not self.__animes_persistence.update_anime_episodes(anime_id, episodes):
            return
        print(f"«{anime_record.title}» pasa de {len(anime_record.episodes)} a {len(episodes)} episodios")

        updated_record = self.__animes_persistence.get_anime_by_anime_id(anime_id)
        if updated_record is None:
            return
        for listener in list(self.__listeners):
            listener(updated_record)
