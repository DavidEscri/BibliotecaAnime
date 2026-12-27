# 01 — Arquitectura

| | |
|---|---|
| **Fecha** | 2026-12-24 · rama `release/0.6.0` |
| **Última revisión** | 2026-12-27: el diagrama y la tabla de dependencias, contra los `import` reales. Lo propio del manga, en [14](14-manga.md) |
| **Cubre** | `src/app.py`, `src/APIs/**`, `src/dataPersistence/**`, `src/gui/**`, `src/utils/**` |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

---

## 1. Las cuatro capas

```mermaid
graph TD
    subgraph L0["Arranque"]
        APP["app.py<br/><i>main() → MainWindow().mainloop()</i>"]
    end

    subgraph L1["GUI — src/gui/"]
        MW["main_window.py<br/><b>MainWindow (CTk)</b><br/><i>hub de estado compartido</i>"]
        VIEWS["start_view.py · sidebarButtons/*<br/>inicio · recent · favourite · finished<br/>watching · pending · search"]
        AW["anime_window.py<br/><b>AnimeWindowViewer</b><br/><i>ficha de detalle</i>"]
        BTN["utils/buttons/utilsButtons.py<br/><i>SidebarButton · SavedSearch</i>"]
        VP["components/video_player.py<br/><b>VideoPlayer · PlayerControls</b><br/><i>mpv incrustado</i>"]
        SRV["episode_refresher.py · franchise_service.py<br/><b>EpisodeRefresher · FranchiseService</b><br/><i>servicios sin interfaz</i>"]
        SRCS["media_source.py · anime_source.py<br/><b>LibrarySource · CatalogSource</b><br/><i>lo que una vista pide a su medio</i>"]
        MG["manga/*<br/><b>MangaHub</b> · MangaSheet · ReaderHost<br/><i>solo si se entra en el modo manga</i>"]
    end

    subgraph L2["Dominio / acceso a datos"]
        MGR["APIs/common/animeProviderMgr.py<br/><b>AnimeProviderManager</b><br/><i>registro + fallback</i>"]
        MODELS["APIs/common/models.py<br/><b>AnimeInfo · EpisodeInfo · ServerInfo</b><br/><b>AnimeProviderId · ProviderInfo</b><br/>AnimeGenreFilter · AnimeOrderFilter<br/>RelatedAnime · AnimeRelationType · AnimeFormat"]
        PERS["dataPersistence/animesPersistence.py<br/><b>AnimesPersistence · AnimeRecord</b>"]
        UPERS["dataPersistence/userPersistence.py<br/><b>UserPersistence</b><br/><i>preferencias</i>"]
        MMGR["APIs/common/manga_provider_mgr.py<br/><b>MangaProviderManager</b><br/><i>pregunta a uno; sin fallback</i>"]
        MPERS["dataPersistence/mangasPersistence.py<br/><b>MangasPersistence · MangaRecord</b>"]
        RES["APIs/resolvers/<br/><b>registry · Resolver · MediaSource</b><br/>zilla · jkplayer · mp4upload"]
    end

    subgraph L3["Infraestructura"]
        AV1["APIs/anime/animeav1/animeav1.py"]
        JK["APIs/anime/jkanime/jkanime.py"]
        FLV["APIs/anime/animeflv/animeflv.py"]
        MSITES["APIs/manga/*<br/><i>seis sitios</i>"]
        ANI["APIs/metadata/<br/><i>AniList y las reglas del puente</i>"]
        SQL["utils/db/sqlite.py<br/><i>SqlUtils · ServiceDB</i>"]
        UTL["utils/utils.py<br/><i>rutas · imágenes · descargas</i>"]
    end

    NET(["Sitios web<br/>animeav1.com · jkanime.net · www3.animeflv.net"])
    HOST(["Hosters de vídeo<br/>zilla · mp4upload · playmudos · jkplayers"])
    MPV(["vendor/libmpv-2.dll<br/><i>vía python-mpv</i>"])
    BR(["Navegador del sistema<br/><i>degradación</i>"])
    DB[("resources/DB/DB_Animes.db")]
    UDB[("resources/DB/DB_user.db")]
    MDB[("resources/DB/DB_Mangas.db")]
    MNET(["Sitios de manga y AniList"])
    FS[("resources/images/&lt;categoría&gt;/")]

    APP --> MW
    MW --> VIEWS
    VIEWS --> BTN
    MW --> MGR
    VIEWS --> SRCS
    SRCS --> AW
    SRCS --> MGR
    SRCS --> PERS
    MW -.->|al entrar en manga| MG
    MG --> SRCS
    MG --> MMGR
    MG --> MPERS
    MG --> ANI
    MMGR --> MSITES
    MSITES --> MNET
    ANI --> MNET
    MPERS --> SQL
    SQL --> MDB
    AW --> MGR
    MW --> PERS
    MW --> UPERS
    UPERS --> SQL
    SQL --> UDB
    AW --> PERS
    MGR --> AV1
    MGR --> JK
    MGR --> FLV
    AV1 --> MODELS
    JK --> MODELS
    FLV --> MODELS
    PERS --> MODELS
    PERS --> SQL
    AV1 --> NET
    JK --> NET
    FLV --> NET
    SQL --> DB
    UTL --> FS
    UTL --> NET
    MW --> UTL
    SRCS --> UTL
    AW --> UTL
    PERS -.->|get_resource_path| UTL
    AW --> RES
    AW --> ANI
    AW --> VP
    MW --> SRV
    MW --> ANI
    AW --> SRV
    SRV --> MGR
    AW -.->|webbrowser.open| BR
    VP -.->|MediaSource| RES
    VP --> MPV
    RES --> HOST
    MPV --> HOST

    classDef gui fill:#dbeafe,stroke:#3b82f6
    classDef dom fill:#dcfce7,stroke:#22c55e
    classDef inf fill:#fef3c7,stroke:#f59e0b
    classDef ext fill:#f3e8ff,stroke:#a855f7
    class MW,VIEWS,AW,BTN,VP,SRV,SRCS,MG gui
    class MGR,MODELS,PERS,UPERS,RES,MMGR,MPERS dom
    class AV1,JK,FLV,SQL,UTL,MSITES,ANI inf
    class NET,DB,UDB,MDB,FS,HOST,MPV,BR,MNET ext
```

> **La capa de resolución no cuelga del manager** (2026-10-20): `AnimeProviderManager` no la conoce
> y el *fallback* no interviene. La llama **la ficha**, con la URL de un `ServerInfo` que el manager
> ya le dio, y si no resuelve, la ficha **abre el navegador** ([I10 e I11](#i10--la-resolución-es-una-capa-aparte-no-un-método-de-animeprovider--2026-10-20)).

---

## 2. Dependencias: permitidas y prohibidas

📖 Reglas deducidas de los `import` reales. ✅ Comprobadas con `ast` sobre todos los módulos el 2026-12-27.

| Desde | Puede importar | **Nunca debe importar** |
|---|---|---|
| `gui/**` | `APIs.common.*`, `APIs.metadata.*`, `dataPersistence.*`, `utils.*` | `APIs.anime.*` **salvo `main_window.py`** · `APIs.manga.*` **salvo `gui/manga/manga_hub.py`** · `APIs.resolvers` **salvo `anime_window.py` y `video_player.py`** · `gui.manga.*` **salvo `main_window.py`, y dentro de una función** (I12) |
| `gui/sidebarButtons/**` | `gui.media_source`, `gui.library_item`, `gui.media_mode`, `gui.theme`, `gui.components.*`, `library_status`, `utils.buttons`, `userPersistence` para los códigos de orden, y `ProviderRegistry.normalize_title()` (`favouriteAnimes.py`) | `animesPersistence`, `mangasPersistence`, los gestores de proveedores: reciben una **fuente** (I13) |
| `gui/components/**` | `gui.theme`, `gui.animation`, `gui.library_item`, `gui.media_mode`, `gui.media_source`, `gui.sheet_history`, `library_status`, `APIs.common.models` y `manga_models`, `utils.*`. Solo `sidebar.py`, `userPersistence`; solo `video_player.py`, `APIs.resolvers.base` | `animesPersistence`, `mangasPersistence`, los gestores. Reciben `LibraryItem` y `accent=` |
| `gui/components/page_pipeline.py` | `utils.http_session`, `utils.threads`, `manga_models`, `PIL`, `requests` | `tkinter` y `gui.*`: ningún hilo suyo puede llamar a la interfaz |
| `gui/anime_source.py` · `gui/manga/manga_source.py` | Persistencia y gestor **de su medio** | Los del otro. Los únicos que cruzan son `gui/manga/media_bridge.py` y `bridge_sides.py` |
| `gui/franchise_service.py` | solo `APIs.common.*`, `utils.threads` y stdlib | `customtkinter`, el resto de `gui/**`, `dataPersistence/**`: de la ventana solo usa `after()` y `winfo_exists()` |
| `APIs/anime/<sitio>/` · `APIs/manga/<sitio>/` | `APIs.common.*`, `utils.http_session`; los de manga, `utils.site_client` | cualquier cosa de `gui/` o `dataPersistence/` |
| `APIs/common/` | solo stdlib + `requests`. **Excepción**: `manga_provider_mgr.py` importa `utils.site_client`, para distinguir «no hay» de «ha fallado» | lo demás de `utils.*`, `gui/**`, `dataPersistence/**` |
| `APIs/metadata/` | `APIs.common.*`, `utils.site_client`, `requests` | `gui/**`, `dataPersistence/**`, los sitios |
| `APIs/resolvers/` | solo stdlib + `requests` + **ella misma** | `APIs.<sitio>.*`, `APIs.common.*`, `gui/**`, `dataPersistence/**`, `utils.*` |
| `dataPersistence/` | `APIs.common.models`, `manga_models`, `manga_rules`, `utils.db.sqlite`, `utils.utils` | `gui/**`, los sitios |
| `utils/db/sqlite.py` | solo stdlib | todo lo demás |
| `utils/utils.py` | stdlib + `PIL` + `customtkinter` + `utils.http_session` | `gui/**`, `APIs/**`, `dataPersistence/**` |
| `utils/http_session.py` · `utils/threads.py` | solo stdlib, y `requests` el primero | todo lo demás |
| `utils/site_client.py` | `utils.http_session`, `requests` | todo lo demás |
| `utils/covers.py` | `PIL`, `requests`, `utils.http_session`, `utils.threads`, `utils.utils` | `gui/**`, `APIs/**` |
| `utils/buttons/utilsButtons.py` | `APIs.common.provider_base`, `customtkinter` | `dataPersistence.*`, los sitios, `gui/**` |

**Quién importa `APIs.resolvers`** 📖: solo `gui/anime_window.py` (`registry` y `MediaSource`) y
`gui/components/video_player.py` (`MediaSource`, como tipo). Ni el manager ni los proveedores. El UA
de navegador está **duplicado a propósito** en `resolvers/base.py` respecto a `jkanime.py`: importarlo
de allí ataría la capa a un proveedor concreto. ✅ Comprobado el 2026-12-27 con
`git grep -n "APIs.resolvers" -- src/`: fuera de la propia capa, solo esos dos ficheros de la GUI.

**Las dos excepciones legítimas** 📖: `gui/main_window.py` importa los **tres** proveedores de anime y
`gui/manga/manga_hub.py`, los **seis** de manga, para registrarlos. Ningún otro módulo de `gui/` debe
conocer un sitio concreto.

```python
# gui/main_window.py  — el ÚNICO sitio donde la GUI nombra un proveedor de anime.
# El orden de registro ES el orden del fallback.
self.anime_provider_mgr.register(AnimeAV1Singleton(), default=True)
self.anime_provider_mgr.register(JKAnimeSingleton())    # 2026-08-06
self.anime_provider_mgr.register(AnimeFLVSingleton())
```

> ✅ **JKAnime se registró en medio a propósito** (2026-08-06). Hasta entonces el fallback tenía una
> sola parada y estaba en desuso, así que en la práctica no existía. Cambiar este orden cambia a
> quién se recurre cuando el predeterminado falla.

**Import dentro de una función, a propósito** 📖: `MainWindow` importa `gui.manga.manga_hub` al entrar en el
modo manga (I12). PyInstaller puede no verlo: por eso todo módulo va en `hiddenimports`.

**Por qué `http_session` vive en `utils/` y no en `APIs/common/`** (2026-10-27): la usan AnimeAV1
y las descargas de pósters de `utils.py`, y `utils/utils.py` tiene prohibido importar de `APIs/**`.
Es un módulo aparte, y no una función más de `utils.py`, para que el proveedor no arrastre
`customtkinter` ni `PIL` al importarla.

---

## 3. Invariantes de diseño

### I1 — El código de GUI nunca habla con un sitio concreto
📖 Todo lo que se pide a un sitio de anime pasa por `AnimeProviderManager`, que las vistas ni conocen: se lo
piden a su fuente (I13). Los wrappers del manager tienen la misma firma que `AnimeProvider` más `provider_id=` y `strict=`
(`APIs/common/animeProviderMgr.py`), salvo `get_anime_relations()` y `genre_filters()`, que no hacen *fallback* y no llevan
`strict=`.

### I2 — `APIs/common/models.py` es la única fuente de verdad de los tipos de dominio
📖 `models.py`. Ningún proveedor redefine `AnimeInfo`, `EpisodeInfo` ni `ServerInfo`. Si un sitio
usa slugs de género distintos, **el proveedor traduce internamente**; quien llama siempre pasa el
enum común (`animeProviderMgr.py`).

### I3 — El manager nunca propaga excepciones
✅ Verificado. `call_with_fallback` captura todo y devuelve `(None, None)` si nadie responde
(`animeProviderMgr.py`). Los wrappers convierten ese `None` en `[]`, `None` o `([], 1)`.
**Consecuencia**: la GUI no distingue «sitio caído» de «no hay resultados». Detalle exacto en
[05 §5](05-proveedores-y-scraping.md).

### I4 — Dos tipos distintos según el origen del dato
📖 `AnimeInfo` = lo que viene de la red. `AnimeRecord` = lo que está en BD. **No son
intercambiables** (`anime_record.anime_id` vs `anime_info.id`; `poster_url` vs `poster`).
Tabla campo a campo en [04 §1](04-modelo-de-datos.md).

### I5 — Estado compartido en `MainWindow`, sin router
📖 No hay router. Cada vista recibe `main_window` y muta su estado directamente (`main_window.py`).
`content_frame` es **un único `CTkScrollableFrame`**: cada vista construye en **su página**, que `show_view()`
conserva mientras no cambie su firma, y `clear_frame()` la esconde. Solo la ficha se destruye al salir
([06 §5](06-gui-y-vistas.md)).

### I6 — Nada de HTTP en el hilo de Tkinter
📖 Toda petición va en un hilo daemon. ✅ **Sin excepciones desde el 2026-10-21**: la última que
quedaba —el póster de la ficha cuando no estaba en disco, que nadie había contado— salió con la
auditoría de rendimiento. La anterior, los servidores de un episodio, con la fase 2 del reproductor. Ver
[07](07-concurrencia-e-hilos.md), que lleva el inventario de hilos y la regla aparte del hilo de mpv.

### I7 — El cwd es irrelevante
✅ `get_resource_path()` calcula la raíz del proyecto desde la ubicación de `src/utils/utils.py`,
no desde el directorio de trabajo (`utils/utils.py`). Bajo PyInstaller usa `sys._MEIPASS`.

### I10 — La resolución es una capa aparte, no un método de `AnimeProvider` 🆕 *(2026-10-20)*
📖 Pasar de la URL de un servidor al vídeo es trabajo **del hoster**, no del proveedor: un mismo
hoster lo embeben varios sitios, así que `APIs/resolvers/` se indexa por **dominio** y no por
proveedor. Por eso no es un sexto método del contrato, `ServerInfo` no cambia y el manager no
interviene. Detalle en [05 §9](05-proveedores-y-scraping.md).

### I11 — Todo fallo de reproducción acaba en el navegador 🆕 *(2026-10-20)*
✅ Si no hay resolutor, si el resolutor no puede, si libmpv no carga o si el medio da error, la ficha
hace `webbrowser.open(url)` —lo que hacía la aplicación antes del reproductor— y lo dice en el
recuadro del vídeo. **Ningún cambio puede dejar la reproducción peor que eso.** Las piezas no lanzan:
`Resolver.resolve()` devuelve `None`, `load_mpv()` devuelve `None` y `VideoPlayer` convierte todo
fallo en `on_error`.

### I8 — Una conexión SQLite por operación
📖 `utils/db/sqlite.py` abre y cierra en cada método; no hay pool. Varias escrituras juntas, todo o nada, con
`SqlUtils.run_transaction()`. **`DB_Mangas.db` es la excepción**: mantiene una abierta. Los errores se **imprimen**, no se lanzan; los métodos devuelven `bool`.

### I9 — El proveedor es un tipo, no una cadena 🆕 *(2026-08-16)*
📖 `AnimeProviderId` (`models.py`) es el tipo del proveedor en **todas** las firmas del manager,
en `AnimeInfo.provider_id` y en la columna `ANIMES.provider_id`. Solo se degrada a texto en **tres
fronteras**, todas de persistencia: `USER_SETTINGS.default_anime_provider`, la propia columna y, desde la 0.6.0,
`MEDIA_LINKS.anime_provider_id`, de `DB_Mangas.db` ([04 §0](04-modelo-de-datos.md)).

**Las vueltas toleran basura**: un valor que ya no corresponde a ningún miembro se ignora con un
aviso y se sigue funcionando. Un proveedor retirado del código no puede impedir arrancar ni leer la
biblioteca.

**Consecuencia de diseño**: el `value` de cada miembro queda escrito en la biblioteca del usuario en
cuanto guarda un anime desde ese proveedor. Cambiarlo después convierte esas filas en «proveedor
desconocido». Es, igual que el de
`MangaProviderId`, una constante **de facto inmutable**.

### I12 — Quien no entra en el manga no paga nada 🆕 *(2026-12-23)*
✅ `MainWindow.__open_manga()` y `fill_manga_panel()` son las únicas puertas a `gui.manga`. Hasta que se
cruza una no se importa ningún módulo de manga, no existen `DB_Mangas.db` ni `resources/images/manga/` y
no se pide nada. Detalle en [14 §4.3](14-manga.md).

### I13 — Las vistas no saben de qué medio son 🆕 *(2026-12-23)*
📖 «Inicio» y cinco de las otras seis vistas son **las mismas** en el anime y en el manga. Reciben una `LibrarySource` o una
`CatalogSource` (`gui/media_source.py`), que les da `LibraryItem` con las frases ya hechas, y no conocen
`AnimeRecord`, la persistencia ni los proveedores. Solo la portada de manga es propia. Una diferencia entre
medios se resuelve en la fuente o con un parámetro del componente, **nunca copiando el fichero**.

---

## 4. Registro de proveedores hoy

✅ AnimeAV1 y AnimeFLV verificados contra los sitios reales el 2026-07-28; **JKAnime el 2026-08-06**.

| Orden | `PROVIDER_ID` | Rol | Estado observado |
|---|---|---|---|
| 1 | `AnimeProviderId.ANIMEAV1` | **Por defecto** | Los 5 métodos responden correctamente |
| 2 | `AnimeProviderId.JKANIME` | **Primer fallback** | Los 5 métodos responden; 50/50 comprobaciones ([09 §3d](09-verificacion-y-pruebas.md)) |
| 3 | `AnimeProviderId.ANIMEFLV` | Último fallback | ❌ **Cerrado**, según el usuario (2026-12-24, **B23**). En julio daba listados y ficha, y `get_anime_episode_servers` devolvía `[]` |

**El orden de registro ya no es lo único que decide.** Un anime **guardado** se abre por el
proveedor que consta en su fila, y una desviación del desplegable gana a las dos cosas
([13 §8](13-selector-de-proveedor.md)). El orden de registro sigue mandando en lo no guardado
—portada, búsquedas— y como último recurso cuando falla el proveedor pedido.

⚠️ **Registrar un proveedor exige ahora un miembro en `AnimeProviderId`** (`models.py`), o el
módulo no importa. El `value` de ese miembro **se persiste** en la biblioteca del usuario: es una
decisión permanente ([11 §3](11-playbooks.md)).

Hasta la llegada de JKAnime
(2026-08-06) el fallback tenía una sola parada y era precisamente esa, así que **en la práctica no
existía**. Detalle de los tres en [05 §2 y §3b](05-proveedores-y-scraping.md).

**Los seis de manga** los registra `MangaHub`, en su orden de preferencia: LeerCapitulo, ManhwaWeb,
HeavenManga, MangaDex, InManga y AnimeBBG. 🔴 **Ahí no hay *fallback***: una obra se busca en todos y se junta
([14 §1](14-manga.md)). Los dos gestores comparten `ProviderRegistry` (`provider_base.py`).

---

## 5. Persistencia: tres bases de datos

📖 `dataPersistence/animesPersistence.py`. Tabla única `ANIMES` en
`resources/DB/DB_Animes.db`. `start()` crea el fichero si no existe y **después llama siempre a
`validate_db_integrity()`**, que alinea el esquema físico con el declarado.

| BD | Clase | Contenido | Reemplazable |
|---|---|---|---|
| `DB_Animes.db` | `AnimesPersistence` | tabla `ANIMES`: la biblioteca real | ❌ irrecuperable |
| `DB_Mangas.db` | `MangasPersistence` | seis tablas: las obras, dónde está cada una, por dónde vas y sus cruces con el anime. En modo **WAL**, con una conexión abierta. No existe hasta entrar en el modo manga ([14 §3](14-manga.md)) | ❌ irrecuperable |
| `DB_user.db` | `UserPersistence` | tabla `USER_SETTINGS`: preferencias, de los dos medios | ✅ se regenera |

El motor de migración de `utils/db/sqlite.py` es **genérico** y sirve a las tres: `ServiceDB` no sabe
nada de animes. Por qué están separadas: [13 D1](13-selector-de-proveedor.md).

> ✅ **Sí hay migraciones (desde 2026-07-30).** El esquema declarado vive en
> `AnimesPersistence.SCHEMA` (lista de `TableSchema`) y `validate_db_integrity()` corrige la BD en
> caliente: crea tablas que falten, añade columnas con `ALTER TABLE` y reconstruye la tabla cuando
> cambia el orden o la afinidad de tipo, copiando los datos **por nombre de columna** y dejando una
> copia de seguridad en `resources/DB/backups/`. Ver [04 §3](04-modelo-de-datos.md),
> [11 §2](11-playbooks.md) y regla R1.

---

## 6. Dependencias externas

📖 `requirements.txt`:
`beautifulsoup4==4.12.3` · `Pillow==11.0.0` · `Requests==2.32.3` · `pyinstaller==6.11.0` ·
`customtkinter==5.2.2` · `typing_extensions==4.12.2` · `python-mpv==1.0.8`

✅ **La lista está completa** (2026-07-28, revisada el 2026-10-20): `src/` no importa nada fuera de la
stdlib y de esos siete paquetes.

**Y una dependencia que no es de pip**: `vendor/libmpv-2.dll` (build `20260923` de
`shinchiro/mpv-winbuild-cmake`, 120 MB), que **no está en el repositorio** —supera el límite de
GitHub— y se descarga siguiendo el paso 4 del `README.md`. `python-mpv` la busca en `%PATH%`
([trampa 12e](10-invariantes-y-trampas.md)). Sin ella la app funciona igual, pero todo servidor se
abre en el navegador (I11).

> **Histórico**: hasta 2026-07-28 `searchAnimes.py` hacía `from attr import dataclass`, del
> paquete **`attrs`**, que no estaba declarado y solo existía en el entorno como transitiva de
> `selenium`. Se sustituyó por `dataclasses` de la stdlib. Ver
> [12 §4 → Resuelto](12-deuda-tecnica-y-roadmap.md).

---

## 7. Qué NO existe en este proyecto

Para evitar que alguien lo busque:

- ❌ Tests, linter, formateador, CI. `TESTS/` está en `.gitignore` y es material de terceros.
- ❌ Logging estructurado — se usa `print` (📖, en todos los módulos).
- ❌ Router de vistas, inyección de dependencias.
- ❌ Backend propio, API, autenticación, telemetría. Todo el estado es local.
- ❌ Restricciones de integridad en `ANIMES`: **ni `UNIQUE`, ni `NOT NULL`, ni claves foráneas**. Lo
  que impide duplicar una fila son comprobaciones en Python ([trampa 15](10-invariantes-y-trampas.md)).
- ❌ Lectura sin conexión, capítulo ↔ episodio y una vista «Ambos»: descartados o sin hacer ([14](14-manga.md)).
