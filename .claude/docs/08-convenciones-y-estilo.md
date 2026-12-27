# 08 — Convenciones y estilo

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Cubre** | los 118 módulos con contenido de `src/` |
| **Última revisión** | 2026-12-27: contrastado con el código |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

> No hay linter ni formateador configurados. Estas convenciones se cumplen **por costumbre**, no por
> herramienta. Si las rompes, nadie te avisará.

---

## 1. Cabecera de módulo — **obligatoria**

✅ Presente en los 118 módulos con contenido, y los 118 con su nombre bien puesto en `__module__` (2026-12-27). Plantilla copiable:

```python
__author__ = "Jose David Escribano Orts"
__subsystem__ = "<subsistema>"
__module__ = "<nombre_fichero.py>"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}
```

Si el módulo necesita explicación de fondo, el **docstring va antes** de la cabecera
(`models.py`, `animeav1.py`).

### Valores reales de `__subsystem__` en uso

📖 Inventario completo:

| `__subsystem__` | Módulos |
|---|---|
| `main` | `app.py` |
| `APIs.models` | `models.py` |
| `APIs.common` | los demás de `APIs/common/` |
| `APIs.anime.<sitio>` · `APIs.manga.<sitio>` | uno por proveedor |
| `APIs.metadata` · `APIs.resolvers` | los de su carpeta |
| `DataPersistence` | los de `dataPersistence/` |
| `utils` · `utils.db` · `utils.buttons` | los de su carpeta |
| `gui` · `gui.components` · `gui.manga` | los de su carpeta |
| `sidebarButtons` | las 6 vistas |

⚠️ **No es sistemático**: `models.py` usa `APIs.models` (no `APIs.common`) aunque vive en
`APIs/common/`, y los de `dataPersistence/` usan `DataPersistence` con mayúscula inicial mientras
el resto va en minúscula. Al añadir un módulo, **copia el `__subsystem__` de su vecino de carpeta**.

---

## 2. Idioma

📖 Regla observada sin excepciones:

| Elemento | Idioma |
|---|---|
| Nombres de clase, función, variable, módulo | **inglés** (`get_recent_animes`, `watched_episodes`) |
| Comentarios y docstrings | **español con tildes** |
| Textos de UI | **español con tildes** (`"Buscar un anime…"`, `"Pidiendo los estrenos…"`) |
| Mensajes de `print` | **español con tildes** |

**Excepción deliberada**: los miembros de `AnimeGenreFilter`, `MangaGenre` y `AnimeOrderFilter` van en **español
con tildes** (`ACCIÓN`, `CIENCIA_FICCIÓN`, `ALFABÉTICAMENTE`) porque son vocabulario de dominio; su
*valor* es el slug ASCII (`"accion"`). 📖 `models.py` y `manga_models.py`.

---

## 3. Métodos privados: name mangling `__`

📖 Prefijo `__` (doble guion bajo) para lo privado; `_` simple para lo «protegido» dentro de la capa
de persistencia (`_set_status`, `_update_flag`, `_query_by_status`, `_episodes_to_ranges`).

**Consecuencia práctica del mangling**: `self.__x` dentro de `class Foo` se almacena como
`_Foo__x`. Por eso, para leer un privado desde fuera (p. ej. depurando) hace falta el nombre
mangleado:

```python
main_window._MainWindow__recent_animes_button   # main_window.py
```

⚠️ **Trampa de herencia**: si defines `self.__episodes_frame` en una subclase de `SidebarButton`, el
atributo se llama `_TuClase__episodes_frame`. Cada vista tiene el suyo, aislado — por eso las 4 vistas
de estado pueden declarar el mismo nombre sin pisarse.

---

## 4. Patrón Singleton

📖 **14** singletons en el proyecto (contados el 2026-12-26 buscando `class …Singleton` en `src/`).
**No son singletons clásicos**: la clase envoltorio devuelve en `__new__` una
instancia de **otra** clase.

```python
class AnimesPersistenceSingleton:
    __instance: Optional[AnimesPersistence] = None

    def __new__(cls) -> AnimesPersistence:      # ← devuelve AnimesPersistence, NO el wrapper
        if cls.__instance is None:
            cls.__instance = AnimesPersistence()
        return cls.__instance
```

**Por eso se anotan con el tipo real**, nunca con el del wrapper:

```python
self.animes_persistence:   AnimesPersistence   = AnimesPersistenceSingleton()
self.anime_provider_mgr:   AnimeProviderManager = AnimeProviderManagerSingleton()
```

| Wrapper | Devuelve | Fichero, en `src/` |
|---|---|---|
| `AnimeAV1Singleton` | `AnimeAV1` | `APIs/anime/animeav1/animeav1.py` |
| `JKAnimeSingleton` | `JKAnime` | `APIs/anime/jkanime/jkanime.py` |
| `AnimeFLVSingleton` | `AnimeFLV` | `APIs/anime/animeflv/animeflv.py` |
| `LeerCapituloSingleton` | `LeerCapitulo` | `APIs/manga/leercapitulo/leercapitulo.py` |
| `ManhwaWebSingleton` | `ManhwaWeb` | `APIs/manga/manhwaweb/manhwaweb.py` |
| `HeavenMangaSingleton` | `HeavenManga` | `APIs/manga/heavenmanga/heavenmanga.py` |
| `MangaDexSingleton` | `MangaDex` | `APIs/manga/mangadex/mangadex.py` |
| `InMangaSingleton` | `InManga` | `APIs/manga/inmanga/inmanga.py` |
| `AnimeBBGSingleton` | `AnimeBBG` | `APIs/manga/animebbg/animebbg.py` |
| `AnimeProviderManagerSingleton` | `AnimeProviderManager` | `APIs/common/animeProviderMgr.py` |
| `MangaProviderManagerSingleton` | `MangaProviderManager` | `APIs/common/manga_provider_mgr.py` |
| `AnimesPersistenceSingleton` | `AnimesPersistence` | `dataPersistence/animesPersistence.py` |
| `MangasPersistenceSingleton` | `MangasPersistence` | `dataPersistence/mangasPersistence.py` |
| `UserPersistenceSingleton` | `UserPersistence` | `dataPersistence/userPersistence.py` |

⚠️ Dos estilos conviven: los tres de `dataPersistence/` usan `if cls.__instance is None`; los demás,
`if NombreSingleton.__instance is None` (nombre de clase explícito). Ambos funcionan; **copia el del
vecino**.

⚠️ **No son thread-safe**: dos hilos podrían crear dos instancias. En la práctica todos se
instancian antes de lanzar hilos.

---

## 5. Type hints

📖 Se **mezclan** dos estilos, deliberadamente o no:

```python
from typing import List, Optional, Union, Dict, Set, Tuple, Any, Callable

def get_anime_info(self, anime_id: Union[str, int]) -> AnimeInfo | None:   # ambos en una firma
```

- `typing.List/Optional/Union/Dict/Set/Tuple` — mayoritario.
- Sintaxis 3.10 (`X | None`) — en 13 módulos, entre ellos `animeflv.py`, `animeav1.py`, `main_window.py`, `utils.py` y
  `anime_window.py`.
- `tuple[int, int]` en minúscula — `utils.py`.

**El proyecto requiere Python 3.10+.** ✅ Entorno verificado: `biblio_anime_env` usa **Python 3.10.6**.

⚠️ Una función que devuelve dos cosas se anota `Tuple[bool, list]`, no `(bool, list)`, que en Python es una **tupla
literal**, no un tipo.

---

## 6. Logging: `print`, y nada más

📖 No hay `logging` en ningún módulo. Convenciones observadas:

```python
print(f"Error al descargar el poster de {anime.id}: {e}")                 # utils.py
print(f"[{provider.PROVIDER_ID.value}] Fallo en '{method_name}': {exc}")  # animeProviderMgr.py
print(f"{self.anime_info.title} añadido a favoritos.")                    # anime_window.py
```

- Errores: `f"Error al <acción>: {excepción}"`.
- Proveedores: prefijo **`[{PROVIDER_ID.value}]`** — desde el 2026-08-16 `PROVIDER_ID` es un enum, y
  sin `.value` el log sale como `[AnimeProviderId.ANIMEAV1]`, que es ruido. Mismo criterio en
  cualquier `print` que mencione un proveedor.
- Acciones del usuario: frase afirmativa en pasado.

⚠️ **Consecuencia de empaquetar**: `MiBibliotecaAnime.spec` fija `console=False`, así que en el
`.exe` **todos estos `print` se pierden**. Depurar el ejecutable requiere cambiar temporalmente a
`console=True`.

---

## 7. Plantillas copiables

### 7.1 Módulo nuevo

```python
"""
(Opcional) Explicación de fondo: por qué existe este módulo y qué decisión no obvia encapsula.
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "<copia el de tu carpeta vecina>"
__module__ = "<nombre_fichero.py>"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import os
from typing import List, Optional

from APIs.common.models import AnimeInfo          # imports absolutos con raíz en src/
```

### 7.2 Vista de sidebar nueva

Crea `src/gui/sidebarButtons/<vista>/__init__.py` **vacío** y `<vista>.py`. ⚠️ Este esqueleto está sacado de
`finishedAnimes.py`, la vista más sencilla, y no se ha ejecutado: si algo no cuadra, manda ese fichero.

```python
__author__ = "Jose David Escribano Orts"
__subsystem__ = "sidebarButtons"
__module__ = "miVista.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

from typing import List, Optional

import customtkinter as ctk

from dataPersistence.library_status import LibraryStatus
from gui.components.pager import Pager
from gui.components.poster_grid import PosterGrid, PosterItem
from gui.components.view_header import ViewHeader
from gui.library_item import LibraryItem
from gui.media_mode import DestinationKey
from gui.media_source import LibrarySource
from gui.theme import Metrics
from utils.buttons import utilsButtons


class MiVistaButton(utilsButtons.SidebarButton):

    ROWS_PER_PAGE: int = 2

    def __init__(self, main_window, library: LibrarySource):
        super().__init__(library.texts.titles[DestinationKey.MI_VISTA], self.show_frame,
                         lambda size: library.icon(DestinationKey.MI_VISTA, size))
        self.main_window = main_window
        self.library: LibrarySource = library
        self.__items: List[LibraryItem] = []
        self.__poster_grid: Optional[PosterGrid] = None
        self.__pager: Optional[Pager] = None

    def show_frame(self):
        """Reutiliza la página si no ha cambiado nada; si no, la reconstruye."""
        items = self.library.items(LibraryStatus.FINISHED)          # el estado que toque
        page = self.main_window.show_view(self, tuple(items))       # la firma: lo que se pinta
        if page is not None:
            self.__build(page, items)

    def __build(self, page: ctk.CTkFrame, items: List[LibraryItem]):
        """Compone en la página, nunca en content_frame."""
        self.__items = items
        ViewHeader(page, self.library.texts.titles[DestinationKey.MI_VISTA],
                   self.library.subtitle(DestinationKey.MI_VISTA, items)).grid(row=0, column=0, sticky="ew")
        self.__poster_grid = PosterGrid(page, columns=6, poster_size=Metrics.GRID6_POSTER,
                                        on_click=self.library.open,
                                        on_columns_changed=self.__on_columns_changed,
                                        media=self.library.media)
        self.__poster_grid.grid(row=1, column=0, sticky="ew", padx=(PosterGrid.OUTER_PAD_X, 0))
        self.__pager = Pager(page, page_size=self.__poster_grid.columns * self.ROWS_PER_PAGE,
                             on_page=self.__render_page, accent=self.library.accent)
        self.__pager.grid(row=2, column=0, sticky="ew", padx=Metrics.CONTENT_PAD_X, pady=(4, 24))
        self.__pager.set_total(len(items), page=1)
        self.__render_page(1)

    def __on_columns_changed(self, columns: int) -> None:
        if self.__pager is None or not self.__pager.winfo_exists():
            return
        self.__pager.set_page_size(columns * self.ROWS_PER_PAGE)
        self.__render_page(self.__pager.page())

    def __render_page(self, page: int) -> None:
        start, end = self.__pager.slice_bounds(page)
        self.__poster_grid.show([PosterItem(key=item.key, title=item.title, poster_path=item.poster_path,
                                            footer=item.provider_name) for item in self.__items[start:end]])
```

La biblioteca vacía lleva su `EmptyState`, y el buscador local, su `SavedSearch`: cómo se montan, en `finishedAnimes.py`.

Se registra en el `MediaContext` de cada medio que la tenga, con su miembro en `DestinationKey`:
`MainWindow.load_sidebar_buttons()` y `MangaHub.build_context()`.

```python
DestinationKey.MI_VISTA: MiVistaButton(self, library),      # en destinations=
```

La barra la coloca `Sidebar`: no hay filas que mover. Los demás ficheros que se tocan, en [11 §1](11-playbooks.md).

### 7.3 Proveedor nuevo

```python
"""
(Si el sitio tiene alguna particularidad de parseo —framework JS, payload embebido, API oculta—,
explícala aquí. Es lo primero que leerá quien tenga que arreglarlo cuando se rompa.)
"""
__author__ = "Jose David Escribano Orts"
__subsystem__ = "APIs.anime.misitio"
__module__ = "misitio.py"
__version__ = "0.1"
__info__ = {"subsystem": __subsystem__, "module_name": __module__, "version": __version__}

import re
import time
from typing import List, Optional, Union, Tuple

import requests
from bs4 import BeautifulSoup
from urllib.parse import urlencode, urlparse, parse_qs

from APIs.common.animeProviderMgr import AnimeProvider
from APIs.common.models import (AnimeGenreFilter, AnimeOrderFilter, AnimeProviderId, ServerInfo,
                                EpisodeInfo, AnimeInfo)

BASE_URL = "https://misitio.com"

# Solo si los slugs del sitio NO coinciden con los de AnimeGenreFilter:
_GENRE_MAP = {AnimeGenreFilter.ACCIÓN: "action", AnimeGenreFilter.AVENTURA: "adventure"}


class MiSitio(AnimeProvider):
    # Antes, en models.py:  MISITIO = "misitio"
    PROVIDER_ID = AnimeProviderId.MISITIO
    PROVIDER_NAME = "MiSitio"
    PROVIDER_SHORT_NAME = "MS"   # siglas; obligatorio desde la 0.5.0 (trampa 8)
    BASE_URL = BASE_URL

    def search_animes_by_genres_and_order(self, genres: List[AnimeGenreFilter], order: str = None,
                                          page: int = None) -> Tuple[List[AnimeInfo], int]:
        raise NotImplementedError

    def search_animes_by_query(self, query: str = None,
                               page: int = None) -> Tuple[List[AnimeInfo], int]:
        raise NotImplementedError

    def get_anime_episode_servers(self, anime_id: str, episode_id: int) -> List[ServerInfo]:
        raise NotImplementedError

    def get_recent_animes(self) -> List[AnimeInfo]:
        raise NotImplementedError

    def get_anime_info(self, anime_id: Union[str, int]) -> AnimeInfo | None:
        raise NotImplementedError


class MiSitioSingleton:
    __instance = None

    def __new__(cls):
        if MiSitioSingleton.__instance is None:
            MiSitioSingleton.__instance = MiSitio()
        return MiSitioSingleton.__instance
```

> ✅ **Los 4 atributos de clase son obligatorios ya en el esqueleto**: sin ellos, el módulo
> **no importa** (`NotImplementedError` desde `__init_subclass__`).
>
> Y `PROVIDER_ID` tiene que ser un **miembro de `AnimeProviderId`**, no la cadena: el registro
> indexa por enum, y `__init_subclass__` lo comprueba también al importar
> ([05 §1](05-proveedores-y-scraping.md)). El paso 0 del playbook es añadir ese miembro
> ([11 §3](11-playbooks.md)).
>
> **No implementes `provider_info()`**: ya viene de `ProviderBase` y se construye desde estos cuatro
> atributos. Es lo que evita que la GUI mantenga su propia lista de nombres.

> ⚠️ **Fija la codificación** si el sitio no envía `charset`: haz pasar **todas** las peticiones por un `_fetch()` de
> módulo, como el de `animeav1.py`, con `thread_session()` y `timeout`. No uses `apparent_encoding`. El código y el
> porqué, en [11 §3, paso 4](11-playbooks.md).

---

## 8. Estructura de carpetas

📖 Convención observada: **una carpeta por vista y por proveedor**, con un `__init__.py` **vacío** y
un módulo del mismo nombre que la carpeta.

```
src/APIs/anime/<sitio>/__init__.py  ← vacío      (los de manga, en src/APIs/manga/<sitio>/)
src/APIs/anime/<sitio>/<sitio>.py
src/gui/sidebarButtons/<vista>/__init__.py   ← vacío
src/gui/sidebarButtons/<vista>/<vista>.py
```

⚠️ **Deja los `__init__.py` vacíos.** ✅ Los **30** de `src/` lo están hoy (0 bytes). El último con
contenido era `watchingAnimes/__init__.py`, con un stub `class WatchingAnimeButton: pass` que
ensombrecía a la clase real; se vació el 2026-08-07 en `e6d1a73`.
