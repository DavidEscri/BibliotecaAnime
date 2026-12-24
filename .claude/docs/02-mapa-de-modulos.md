# 02 — Mapa de módulos

| | |
|---|---|
| **Fecha** | 2026-10-28 · rama `release/0.5.0` · último commit de código **`7bbbb3c`** |
| **Última revisión** | 2026-11-08 (**citas a trampas**): las citas a [10](10-invariantes-y-trampas.md) siguen su renumeración (37 trampas), y las de las trampas que pasaron a [05](05-proveedores-y-scraping.md) o a [09 §6m](09-verificacion-y-pruebas.md) apuntan allí. Antes, 2026-10-30 (**el reproductor no congela la ventana**): `video_player.py` gana `mpv_load_finished()` y el cerrojo de `load_mpv()`; la ficha, `__load_player_library()` y `__show_episode_loading()`; recuentos (**16 959 → 16 995**). Antes, 2026-10-29 (**estabilizar la 0.5.0**): recuentos de `anime_window.py`, `anime_row.py`, `sidebar.py`, las vistas «Viendo», «Pendientes» y «Buscar», `tab_bar.py` y `franchise_cards.py` (**16 931 → 16 959**); «Buscar» usa `library_status()` (C13) y `AnimeRow` gana `refresh_hover()` (regla R22). Antes, 2026-10-28 (**versión 0.5.0**): **tres módulos nuevos** con su ficha —`gui/franchise_service.py`, `gui/components/tab_bar.py` y `gui/components/franchise_cards.py`—; fichas de `models.py`, `animeProviderMgr.py`, `animeav1.py`, `jkanime.py`, `main_window.py`, `anime_window.py`, `poster_grid.py`, `sidebar.py`, `utils.py`, `utilsButtons.py` y las seis vistas al día; inventario recontado (**13 676 → 16 931** líneas, **43** módulos). Antes, 2026-10-27 (**conexiones y `<Configure>`**, B16-B17): **módulo nuevo `utils/http_session.py`**; `animeav1._fetch` y las descargas de `utils.py` piden con `thread_session()`; `main_window.py` gana `__bind_window_configure()`. Antes, 2026-10-27 (**refresco de episodios**): **módulo nuevo `gui/episode_refresher.py`**; `AnimeRow` y `SidePanel` ganan `update_record()`, y `recentAnimes.py` pierde `__refresh_resume_episodes()`. Antes, 2026-10-20 (**reproductor in-app**): **7 módulos nuevos** —los 6 de `APIs/resolvers/` (5 con contenido + `__init__.py` vacío) y `gui/components/video_player.py`— con su ficha; `main_window.py` y `anime_window.py` ganan su bloque del reproductor; inventario **recontado de cero** (**13 676** líneas en **37** módulos) y con la convención de conteo corregida, porque el commit `cbd2721` dejó la mitad de los ficheros terminando en salto de línea. Antes, 2026-09-02 (**rejillas adaptables y sinopsis**): recuentos rehechos (**11 599 → 11 920**); `poster_grid.py` **234 → 396** —calcula sus columnas del ancho—, `anime_window.py` **1 875 → 1 924** con `wrap_synopsis()`, `pager.py` **247 → 277** con `set_page_size()`, y las cuatro vistas de rejilla ([reglas R12 y R13](10-invariantes-y-trampas.md)). Antes, 2026-09-01 (**abrir la ficha por un episodio**): recuentos rehechos (**11 430 → 11 599**); `anime_window.py` **1 745 → 1 875** con `focus_episode` / `force_ascending` y sus dos métodos nuevos, `anime_row.py` **333 → 349** con la corrección de sus ataduras ([regla R11](10-invariantes-y-trampas.md)), y las dos vistas de cascada. Antes, 2026-09-01 (**ancho de las fichas de género**): recuentos rehechos (**11 403 → 11 430**); `genre_chips.py` **333 → 360** con la aritmética real del ancho de un `CTkButton` ([regla R10](10-invariantes-y-trampas.md)). Antes, 2026-09-01 (**refresco de la banda «Retomar»**): recuentos rehechos (**11 309 → 11 403**); `resume_card.py` estrena `update_record()` en sus **dos** clases y `recentAnimes.py`, `__refresh_resume_episodes()`; la tabla de «cómo abre la ficha» reanclada, que iba ~125 líneas desplazada. Antes, 2026-09-01 (**hover de la lista de episodios**): **ficha de `EpisodeRow` nueva** —no la tenía—, y recuentos rehechos con la convención del documento explicada. Antes, 2026-08-31 (**fondo de la pantalla de carga**): ficha de `MainWindow` reanclada —sus líneas iban ~29 desplazadas—, `show_loading_screen()` descrito de verdad y `__config_main_window()` añadido. Antes, 2026-08-21 (**rediseño de interfaz**): **12 módulos nuevos** en `gui/` —`theme.py` y los 11 de `gui/components/`— con su ficha; recuentos rehechos (**6 245 → 11 309** líneas); `utilsButtons.py` pierde 5 clases y `main_window.py` gana `navigate_to()`. Antes, 2026-08-16 (**columna `provider_id`**): recuentos rehechos — el proyecto pasa de 5 460 a **6 245** líneas; fichas de `models.py`, `animeProviderMgr.py`, `animesPersistence.py`, `utils.py`, `utilsButtons.py`, `main_window.py` y `anime_window.py` actualizadas |
| **Cubre** | los **64** ficheros `.py` de `src/` (**44** con contenido + **20** `__init__.py` vacíos) |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.
Todas las líneas citadas corresponden al **árbol de trabajo actual**, no al último commit.

---

## Inventario

| Ruta | Líneas | Capa |
|---|---:|---|
| `src/app.py` | 17 | arranque |
| `src/APIs/common/models.py` | 164 | dominio |
| `src/APIs/common/animeProviderMgr.py` | 567 | dominio |
| `src/APIs/animeav1/animeav1.py` | 523 | infraestructura |
| `src/APIs/jkanime/jkanime.py` | 614 | infraestructura |
| `src/APIs/animeflv/animeflv.py` | 243 | infraestructura |
| `src/APIs/resolvers/base.py` | 67 | resolución |
| `src/APIs/resolvers/registry.py` | 63 | resolución |
| `src/APIs/resolvers/zilla.py` | 54 | resolución |
| `src/APIs/resolvers/jkplayer.py` | 115 | resolución |
| `src/APIs/resolvers/mp4upload.py` | 63 | resolución |
| `src/dataPersistence/animesPersistence.py` | 729 | dominio/datos |
| `src/dataPersistence/userPersistence.py` | 358 | dominio/datos |
| `src/utils/db/sqlite.py` | 494 | infraestructura |
| `src/utils/utils.py` | 343 | infraestructura |
| `src/utils/http_session.py` | 34 | infraestructura |
| `src/utils/threads.py` | 46 | infraestructura |
| `src/utils/buttons/utilsButtons.py` | 200 | GUI |
| `src/gui/theme.py` | 295 | GUI · tokens |
| `src/gui/components/sidebar.py` | 518 | GUI · componente |
| `src/gui/components/anime_row.py` | 417 | GUI · componente |
| `src/gui/components/genre_chips.py` | 339 | GUI · componente |
| `src/gui/components/status_pill.py` | 213 | GUI · componente |
| `src/gui/components/pager.py` | 256 | GUI · componente |
| `src/gui/components/poster_grid.py` | 405 | GUI · componente |
| `src/gui/components/empty_state.py` | 198 | GUI · componente |
| `src/gui/components/resume_card.py` | 230 | GUI · componente |
| `src/gui/components/side_panel.py` | 231 | GUI · componente |
| `src/gui/components/rating_stars.py` | 206 | GUI · componente |
| `src/gui/components/view_header.py` | 80 | GUI · componente |
| `src/gui/components/order_menu.py` | 53 | GUI · componente |
| `src/gui/components/video_player.py` | 1 283 | GUI · componente |
| `src/gui/components/tab_bar.py` 🆕 | **229** | GUI · componente |
| `src/gui/components/franchise_cards.py` 🆕 | **603** | GUI · componente |
| `src/gui/episode_refresher.py` | 210 | GUI · servicio |
| `src/gui/franchise_service.py` 🆕 | **455** | GUI · servicio |
| `src/gui/main_window.py` | 773 | GUI |
| `src/gui/anime_window.py` | 3 287 | GUI |
| `src/gui/sidebarButtons/recentAnimes/recentAnimes.py` | 216 | GUI · vista |
| `src/gui/sidebarButtons/favouriteAnimes/favouriteAnimes.py` | 332 | GUI · vista |
| `src/gui/sidebarButtons/finishedAnimes/finishedAnimes.py` | 260 | GUI · vista |
| `src/gui/sidebarButtons/watchingAnimes/watchingAnimes.py` | 309 | GUI · vista |
| `src/gui/sidebarButtons/pendingAnimes/pendingAnimes.py` | 367 | GUI · vista |
| `src/gui/sidebarButtons/searchAnimes/searchAnimes.py` | 582 | GUI · vista |

**16 995 líneas** en **43 módulos** (más 20 `__init__.py`, ✅ **todos vacíos**). 🆕 2026-10-30: +26 en
`anime_window.py` y +10 en `video_player.py` (cargar libmpv fuera del hilo de Tk). ✅ Recontado el
2026-10-29 en `release/0.5.0` (eran 16 931 sobre `7bbbb3c`: «Buscar» pierde su copia de la regla del
sello, −14; `AnimeRow.refresh_hover()` y el alto conservado de «Te puede interesar», +37), con la misma convención: los saltos de línea, más uno si el fichero no
acaba en salto.

**De dónde salen** respecto a las 13 676 del 2026-10-20:

- **Entre el reproductor y la 0.5.0** (2026-10-21 a 2026-10-27): `order_menu.py` (53),
  `http_session.py` (34) y `episode_refresher.py` (210), más la auditoría de rendimiento y B12.
- **La 0.5.0** (2026-10-28, fases 1-5 del plan `plan-050/`): **+2 842 / −155** en `src/`. Tres módulos
  nuevos —`gui/franchise_service.py` (455), `gui/components/tab_bar.py` (228) y
  `gui/components/franchise_cards.py` (601)—, `anime_window.py` **+888** (pestañas, temporadas,
  relacionados, «Te puede interesar», historial), `animeav1.py` **+192** y `jkanime.py` **+156**
  (relaciones y formato), `animeProviderMgr.py` **+99** (siglas, `get_anime_relations`,
  `genre_filters`), `models.py` **+50** y las seis vistas (páginas conservadas, B13).

Antes, el 2026-10-20: **13 676 líneas** en **37 módulos**, recontado de cero sobre `f3fc229`, **como las enseña un editor**: los saltos de línea, más uno si el
fichero no acaba en salto. ⚠️ **La convención de antes —`wc -l` + 1 por módulo— ya no vale**: suponía
que casi ningún fichero terminaba en salto, y desde `cbd2721` la mitad sí, así que habría dado 13 706.

**De dónde salen** respecto a las 11 920 del 2026-09-02, en dos tandas muy distintas:

- **`cbd2721` y el merge de `develop`** (antes del plan del reproductor): reescribieron los
  comentarios de 30 módulos con el formato Sphinx del proyecto y dejaron **−400 líneas netas**. Por
  eso casi todos los módulos antiguos **encogen** respecto a la tabla de septiembre —`poster_grid.py`
  396 → 356, `models.py` 130 → 118— y **sus anclas `:línea` en esta documentación pueden ir
  desplazadas**.
- **El reproductor** (fases 1-5, 2026-09-24 a 2026-10-20): **+2 542 líneas netas** en `src/` —los 6
  ficheros de `APIs/resolvers/` (362), `video_player.py` (1 237), `anime_window.py` **+878 / −93**
  (servidores en hilo, B1 y el panel), `main_window.py` **+173** (el panel y la pantalla completa),
  `theme.py` **+20** (`VIDEO_BG` y las medidas `PLAYER_*`) y `jkanime.py` **+5** (B2)—.

⚠️ **`utilsButtons.py` encogió además por su cuenta** (350 → 205 con el rediseño, 188 hoy): el paso
9.4 retiró las cinco clases de botón que ya no usaba nadie.

⚠️ **`anime_window.py` es hoy el módulo más grande del proyecto**, con diferencia, y el más citado por
esta documentación. Cualquier inserción en él desplaza decenas de anclas: reubícalas comparando el
**contenido** de la línea, no sumando un desplazamiento ([README](README.md)).

Los **19** `__init__.py` están **vacíos** (0 bytes) y solo marcan paquete; el decimonoveno es el de `gui/components/`. ✅ El último con contenido,
`watchingAnimes/__init__.py`, se vació en `e6d1a73` (2026-08-07).

> Recuentos actualizados el 2026-08-06 tras integrar **JKAnime**, que añade `jkanime.py` y su
> `__init__.py` vacío y toca `main_window.py`. **19 módulos reales** (antes 18).
> El salto anterior, de 17 a 18, lo trajo el selector de proveedor
> ([13](13-selector-de-proveedor.md)) con `userPersistence.py`.

---

## `src/app.py`

**Responsabilidad**: punto de entrada. Nada más.
**API**: `main()` (`:9-14`) → instancia `MainWindow()` y llama a `mainloop()`.
**Entrantes**: nadie (es el script). **Salientes**: `gui.main_window.MainWindow` (`:7`).
**Efectos**: ninguno propio.

> 📖 Debe lanzarse **como script** (`python src/app.py`), lo que pone `src` en `sys.path`. Los
> imports del proyecto son absolutos con raíz en `src`, así que `python -m src.app` **no** funciona.

---

## `src/APIs/common/models.py`

**Responsabilidad**: única fuente de verdad de los tipos de dominio (`:1-6`).

| Símbolo | Línea | Detalle |
|---|---|---|
| 🆕 `AnimeProviderId(Enum)` | `:16-24` | **3 miembros**. Valor = id corto y **estable**: es lo que se persiste |
| 🆕 `ProviderInfo` | `:32-42` | `frozen`. `id: AnimeProviderId`, `name: str`, `base_url: str`, 🆕 `short_name: str` (2026-10-28, sin default) |
| `AnimeGenreFilter(Enum)` | `:45-90` | **40 miembros**. Valor = slug (`ACCIÓN = "accion"`) |
| `AnimeOrderFilter(Enum)` | `:93-96` | `POR_DEFECTO="default"`, `ALFABÉTICAMENTE="title"`, `CALIFICACIÓN="rating"` |
| 🆕 `AnimeFormat(Enum)` | `:99-108` | `SERIES`, `MOVIE`, `OVA`, `SPECIAL`, `ONA` (2026-10-28) |
| 🆕 `AnimeRelationType(Enum)` | `:111-120` | `PREQUEL`, `SEQUEL`, `ALTERNATIVE`, `OTHER` — **solo cuatro**, a propósito |
| 🆕 `RelatedAnime` | `:123-134` | `id`, `title`, `relation` + `format=None`, `year=None`, `poster=None` |
| `ServerInfo` | `:137-140` | `server: str`, `url: str` |
| `EpisodeInfo` | `:143-146` | `id: Union[str,int]`, `anime: str` |
| `AnimeInfo` | `:149-163` | `id`, `title`, `poster` + `synopsis=None`, `genres=None`, `episodes=None`, `provider_id=None`, 🆕 `format=None`, `related=None` (`[]` = no tiene · `None` = no se sabe) |

**Entrantes**: proveedores, `animeProviderMgr`, `animesPersistence`, `utilsButtons`, `main_window`,
`anime_window`, todas las vistas.
**Salientes**: solo stdlib. **Efectos**: ninguno.

> 📖 Los tres campos opcionales originales de `AnimeInfo` valen `None` en los **listados**
> (recientes/búsqueda) y solo se rellenan al pedir `get_anime_info()`. ✅ Verificado en los tres
> proveedores.

> 🆕 **`provider_id` es distinto**: no lo rellena el proveedor sino
> `AnimeProviderManager.call_with_fallback()`, que es el único que sabe cuál acabó respondiendo.
> `None` significa «este `AnimeInfo` **no pasó por el manager**» (lo construyó alguien a mano), no
> «no se sabe». Detalle en [04 §1b](04-modelo-de-datos.md).

> 🆕 **`format` y `related` no se persisten** (2026-10-28): viven en memoria la sesión. Ver
> [04 §1c](04-modelo-de-datos.md). Versión del módulo: **0.3**.

> ⚠️ **Añadir un proveedor obliga a tocar este fichero**, que antes no hacía falta: un miembro más en
> `AnimeProviderId`. Sin él, la clase del proveedor **no importa** ([11 §3](11-playbooks.md)).

---

## `src/APIs/common/animeProviderMgr.py`

**Responsabilidad**: contrato `AnimeProvider` (ABC) + registro y fallback (`AnimeProviderManager`).

Versión **0.7** (2026-10-28).

### `AnimeProvider` (`:26-179`)

| Miembro | Línea |
|---|---|
| `PROVIDER_ID` / `PROVIDER_NAME` / 🆕 `PROVIDER_SHORT_NAME` / `BASE_URL` | `:36` / `:39` / `:42` / `:45` — `PROVIDER_ID` es un `AnimeProviderId`; las siglas, desde el 2026-10-28 |
| 🆕 `RELATIONS_CARRY_FORMAT = False` | `:48` — **opcional**: `True` si los relacionados de su ficha traen formato (JKAnime) |
| `__init_subclass__` | `:50-63` — valida los **4** atributos **y** que `PROVIDER_ID` sea del enum |
| `provider_info() -> ProviderInfo` *(classmethod)* | `:65-72` — **ya implementado**; no lo sobrescribas |
| `search_animes_by_genres_and_order(genres, order=None, page=None) -> (List[AnimeInfo], int)` | `:74-84` |
| `search_animes_by_query(query=None, page=None) -> (List[AnimeInfo], int)` | `:86-94` |
| `get_anime_episode_servers(anime_id, episode_id) -> List[ServerInfo]` | `:96-104` |
| `get_recent_animes() -> List[AnimeInfo]` | `:106-112` |
| `get_anime_info(anime_id) -> AnimeInfo` | `:114-120` |
| 🆕 `get_anime_relations(anime_id) -> Optional[AnimeInfo]` | `:122-132` — **no abstracto**: por defecto `get_anime_info`; JKAnime lo sobrescribe sin el POST |
| 🆕 `genre_filters(genres) -> List[AnimeGenreFilter]` | `:134-152` — **no abstracto, sin red**; descarta lo que no traduce con un aviso por sesión (`_WARNED_GENRES`, `:19`) |
| 🆕 `_genre_from_slug(slug)` | `:154-163` — el gancho que sobrescribe un sitio con slugs propios |
| `is_available(timeout=5.0) -> bool` | `:165-175` — `GET BASE_URL` |

> ✅ **Trampa**: la comprobación es `if ABC not in cls.__bases__` (`:52`). Como solo `AnimeProvider`
> lista `ABC` entre sus bases, **cualquier** subclase — incluida una clase base intermedia
> abstracta — debe definir los 4 atributos o `NotImplementedError` salta **al importar**.

### `AnimeProviderManager` (`:181-559`)

Anclas de esta tabla y de la siguiente reubicadas contra el código el 2026-10-28.

| Método | Línea | Nota |
|---|---|---|
| `register(provider, default=False)` | `:203-211` | el primero registrado queda por defecto aunque no lo pidas |
| `unregister(provider_id)` | `:213-220` | si era el default, pasa al siguiente registrado |
| `set_default` / `get_default_provider_id` | `:222-233` | `set_default` lanza `UnknownProviderError` |
| `get(provider_id=None)` | `:235-246` | lanza `UnknownProviderError` |
| `list_providers()` / `list_available_providers()` | `:248` / `:287` | la segunda hace **una petición HTTP por proveedor** |
| `_ordered_providers(provider_id=None)` | `:291-303` | preferido primero, resto por orden de registro |
| 🆕 `__stamp_provider(result, provider_id)` | `:305-320` | sella quién respondió en cada `AnimeInfo` del resultado |
| `__is_empty_result(result)` | `:322-330` | `None`, `[]`, o `([], …)` cuentan como vacío |
| `call_with_fallback(...) -> (Any, Optional[AnimeProviderId])` | `:332-375` | devuelve `(None, None)` si todos fallan |
| wrappers `get_recent_animes`, `get_anime_info`, `search_animes_by_query`, `search_animes_by_genres_and_order`, `get_anime_episode_servers` | `:377-449` | mismos nombres que el contrato + `provider_id=`, `strict=` |
| 🆕 `get_anime_relations(anime_id, provider_id)` | `:396-411` | **siempre `strict=True`**, sin parámetro `strict`; valida que el proveedor esté registrado (trampa 10). Lo usa `FranchiseService` |
| 🆕 `genre_filters(genres, provider_id)` | `:427-438` | sin red; `[]` si el proveedor no está registrado. Lo usa «Te puede interesar» |
| `AnimeProviderManagerSingleton` | `:561-567` | |

**Añadidos el 2026-07-30** ([13](13-selector-de-proveedor.md)) — v0.1 → v0.2, **revisados el
2026-08-16** (v0.3): todo lo que era `str` ahora es `AnimeProviderId`.

| Método | Línea | Nota |
|---|---|---|
| `get_provider_name(provider_id)` | `:265-274` | nombre legible. 🆕 **tolera `None`** → `"desconocido"`; si el id no está registrado devuelve su `.value` |
| 🆕 `get_provider_info(provider_id) -> ProviderInfo\|None` | `:252-259` | ficha de un proveedor registrado |
| 🆕 `list_providers_info() -> List[ProviderInfo]` | `:261-263` | **única** fuente del contenido de los desplegables de la GUI, en orden de registro. Sustituye a `get_provider_names()` |
| 🆕 `get_provider_info_by_name(nombre)` | `:276-285` | vuelta atrás: los widgets muestran nombre, el código usa enums. Sustituye a `get_provider_id_by_name()` |
| `get_anime_info_with_provider(...)` | `:388-394` | expone el `provider_id` que `call_with_fallback` ya devolvía y los wrappers tiraban |
| `normalize_title(title)` *(static)* | `:451-465` | minúsculas, sin tildes, resto a espacios |
| 🆕 `title_numbers(title)` *(class)* | `:467-485` | los números del título, ordenados: dígitos de cada palabra («2nd» → 2) y romanos II-IX de `ROMAN_NUMERALS` (`:196-197`, sin «i» ni «x») |
| 🆕 `title_similarity(a, b)` *(class)* | `:486-505` | **el** parecido para decidir identidad: 1.0 si son iguales normalizados, **0.0 si sus números difieren**, si no `SequenceMatcher`. La usan `resolve_anime_in_provider()`, `find_saved_duplicate()` y `match_animes_from_search()` ([regla R19](10-invariantes-y-trampas.md), v0.4, 2026-10-26) |
| `resolve_anime_in_provider(anime_info, provider_id, threshold=None)` | `:506-559` | localiza el mismo anime en otro proveedor por título. **2 peticiones HTTP** → solo desde hilo secundario. Devuelve `None` antes que un falso positivo. ✅ **Vuelve a tener llamantes** desde el 2026-08-16: `open_saved_anime()` y el botón «Actualizar a …» |
| `TITLE_MATCH_THRESHOLD = 0.75` | `:192` | ✅ **calibrado el 2026-08-16** contra los 3 sitios reales; no ha necesitado moverse. ⚠️ Con las temporadas sí fallaba —«X» / «X 2nd Season» da 0.80—: lo separa `title_similarity()`, no el umbral |

> ⚠️ **Dos métodos desaparecieron** en el cambio a enum: `get_provider_names()` y
> `get_provider_id_by_name()`. Si encuentras una cita a ellos en documentación o en un script del
> scratchpad, es anterior al 2026-08-16.

**Efectos**: red (indirecta, vía proveedores) + `print` de diagnóstico.
Semántica exacta y casos límite verificados: [05 §5](05-proveedores-y-scraping.md).

---

## `src/dataPersistence/userPersistence.py`

**Responsabilidad**: preferencias del usuario en `resources/DB/DB_user.db`. Tabla `USER_SETTINGS` de
clave/valor. Esquema y razonamiento: [04 §0](04-modelo-de-datos.md), [13](13-selector-de-proveedor.md).

| Símbolo | Nota |
|---|---|
| `UserSettingField` | enum columna + tipo SQLite, igual que `AnimeField` |
| `UserSettingKey` | claves válidas. Añadir una preferencia es **un miembro aquí**, sin migración |
| `UserSetting` | dataclass de una fila, con `from_db_dict()` |
| `UserPersistence(ServiceDB)` | `start()`, `validate_db_integrity()`, `get_setting()`, `set_setting()` (upsert), `get_all_settings()`, `get_default_provider_id()`, `set_default_provider_id()`, y un par `get_*` / `set_*` por preferencia: plegado de la barra, últimos vistos, orden de Favoritos y 🆕 orden de Pendientes (`get_pending_order()` / `set_pending_order()`) |
| `UserPersistenceSingleton` | `__new__` devuelve la instancia real |

**Dependencias**: `utils.db.sqlite` (`ServiceDB`, `TableSchema`), `utils.utils.get_resource_path`.
**No** importa nada de `APIs/` ni de `gui/`.

**Efectos**: crea `resources/DB/DB_user.db` y, si el esquema cambiara, una copia en
`resources/DB/backups/`. `print` de diagnóstico.

⚠️ **Nunca lanza**: si la BD no es accesible, `available` queda a `False` y todo degrada a los valores
por defecto. Una preferencia perdida no puede impedir arrancar la aplicación.

---

## `src/APIs/animeav1/animeav1.py` — proveedor **por defecto**

**Responsabilidad**: scraping de `animeav1.com` (SvelteKit). **v0.3** desde el 2026-07-30 (`94b497e`).
**Constantes**: `BASE_URL` `:28`, `CATALOG_URL=/catalogo` `:29`, `MEDIA_URL=/media` `:30`,
`_SVELTE_PAYLOAD_MARKER = "kit.start(app, element, {"` `:34`.

**Helper de módulo**: `_fetch(url, **kwargs) -> Response` `:33-46`. **Único punto del módulo que sale
a la red** —con `thread_session().get` desde el 2026-10-27 (v0.6, B16); antes `requests.get`—, con
`timeout=10` por defecto; fuerza UTF-8 cuando el sitio no declara charset. Los 5 métodos de red pasan
por él — saltárselo reintroduce el mojibake ([05 §7](05-proveedores-y-scraping.md), regla R3).

| Método público | Línea | Efecto de red |
|---|---|---|
| `search_animes_by_genres_and_order` | `:65-95` | `GET /catalogo?genre=…&page=N` |
| `search_animes_by_query` | `:97-125` | `GET /catalogo?search=…&page=N` |
| `get_anime_episode_servers` | `:127-159` | `GET /media/{slug}/{n}`, timeout 10 |
| `get_recent_animes` | `:161-175` | `GET /`, timeout 10 |
| `get_anime_info` | `:177-244` | `GET /media/{slug}`, timeout 5, **3 intentos** con `sleep(1)` |

**Helpers privados**: `__extract_svelte_payload` `:250-262` · `__parse_anime_cards` `:264-298` ·
`__get_last_page` `:300-312` · `__extract_genres` `:314-331` · `__count_episodes_from_dom` `:333-346` ·
`__apply_client_side_order` `:348-358`. Singleton `:361-367`.

**Salientes**: `APIs.common.*`. Desde el 2026-10-27 no importa nada de `utils/`: el *slug* sale con `str.removeprefix`.
✅ Verificado: los 5 métodos funcionan. Detalle del payload en [05 §2](05-proveedores-y-scraping.md).

🆕 **v0.7 (2026-10-28, relaciones y formato)** — anclas al día de lo nuevo; las de las tablas de
arriba van desplazadas (`get_anime_info` está hoy en `:201-276`):

| Pieza | Línea | Qué hace |
|---|---|---|
| `PROVIDER_SHORT_NAME = "AV1"` | clase | siglas ([05 §1](05-proveedores-y-scraping.md)) |
| `COVER_URL` | `:30` | `https://cdn.animeav1.com/covers/{id}.jpg`, el póster de un relacionado |
| `_RELATION_CODES` / `_OTHER_RELATION_CODES` | `:39-46` | `1`/`2`/`4` → precuela/secuela/alternativa; `6`/`7`/`8`/`10` → `OTHER` sin aviso |
| `_DOM_RELATION_LABELS` / `_FORMAT_CODES` | `:49-63` | etiquetas del *fallback* y `category.malId` → `AnimeFormat` |
| `__extract_format(payload)` | `:371-384` | formato del propio anime |
| `__extract_relations(payload)` | `:386-415` | el array `relations`, entrada a entrada con regex independientes del orden |
| `__relation_from_code(code)` | `:417-428` | código desconocido → `OTHER` con `print` |
| `__extract_relations_from_dom(soup)` | `:430-462` | *fallback*: la sección «Relacionados» del DOM |
| `__extract_js_array(payload, key)` | `:464-497` | recorta un array JS **contando corchetes y respetando cadenas** ([05 §3](05-proveedores-y-scraping.md)) |

`get_anime_info` rellena `format` y `related` (siempre lista, `[]` sin sección). `get_anime_relations`
es el de la clase base: la misma ficha, con sus 3 reintentos ([trampa 30](10-invariantes-y-trampas.md)).

---

## `src/APIs/jkanime/jkanime.py` — segundo del fallback *(nuevo el 2026-08-06)*

**Responsabilidad**: scraping de `jkanime.net` (Laravel). **v0.1**.
**Constantes**: `BASE_URL` `:37`, `SEARCH_URL=/buscar` `:38`, `DIRECTORY_URL=/directorio` `:39`,
`EPISODES_AJAX_URL=/ajax/episodes` `:40`, `SEARCH_MAX_RESULTS=30` `:50`,
`_GENRE_TRANSLATIONS` `:55` (10 excepciones), `_ORDER_TRANSLATIONS` `:72`.

**Helper de módulo**: `_fetch(url, session=None, **kwargs)` `:82-99`. Añade el User-Agent de
navegador —sin él el sitio responde de forma inconsistente— y acepta una `Session` para las
llamadas que necesitan conservar cookies.

| Método público | Línea | Efecto de red |
|---|---|---|
| `search_animes_by_genres_and_order` | `:107-168` | `GET /directorio?genero=…&filtro=…&orden=…&p=N` |
| `search_animes_by_query` | `:170-206` | `GET /buscar/<query>` |
| `get_anime_episode_servers` | `:208-251` | `GET /<slug>/<n>` |
| `get_recent_animes` | `:253-300` | `GET /` |
| `get_anime_info` | `:302-356` | **2 peticiones**: `GET /<slug>` + `POST /ajax/episodes/<id>/` |

**Helpers privados**: `__translate_genre` `:359` · `__slug_from_url` `:364` ·
`__parse_anime_cards` `:379` · `__extract_directory_payload` `:415` · `__parse_directory_entry`
`:458` · `__extract_genres` `:472` · `__get_episodes` `:487`. Singleton `:525-531`.

**Salientes**: solo `APIs.common.*`. No depende de `utils.utils`.

Tres cosas que lo separan de los otros dos proveedores:

- **Mezcla las dos técnicas de parseo** según la superficie (CSS en portada/búsqueda/ficha,
  payload JS en directorio, JSON en episodios). Ver [05 §3b](05-proveedores-y-scraping.md) antes
  de tocar nada.
- **Es el único que abre una `Session`**, y solo en `get_anime_info`: el `POST` de episodios
  necesita cookies y token CSRF. Se crea una por llamada en vez de compartir una del módulo,
  porque las peticiones salen desde hilos daemon distintos.
- **Es el único que traduce géneros** (10 de 40).

✅ Verificado el 2026-08-06: 50/50 comprobaciones sobre el sitio real, más 12/12 de registro y
fallback ([09 §3d](09-verificacion-y-pruebas.md)).

🆕 **v0.5 (2026-10-28, relaciones, formato y géneros de vuelta)** — anclas al día de lo nuevo:

| Pieza | Línea | Qué hace |
|---|---|---|
| `PROVIDER_SHORT_NAME = "JK"`, `RELATIONS_CARRY_FORMAT = True` | clase | sus relacionados traen formato |
| `_GENRES_FROM_SLUG` | `:56` | la inversa de `_GENRE_TRANSLATIONS`, para `_genre_from_slug` (`:365-372`) |
| `_RELATION_LABELS` / `_OTHER_RELATION_LABELS` / `_FORMAT_LABELS` | `:69-86` | etiquetas normalizadas, sin tildes como las escribe el sitio |
| `get_anime_info` | `:285-301` | `__get_anime_page()` + el POST de episodios: **2 peticiones**, como antes |
| `get_anime_relations` | `:303-310` | solo `__get_anime_page()`: **1 petición**, sin `Session` ni POST |
| `__get_anime_page(anime_id, session=None)` | `:317-359` | descarga y parsea la ficha sin episodios; devuelve `(html, AnimeInfo)` |
| `__extract_format(soup)` | `:482-496` | el primer `li[rel='tipo']` |
| `__extract_relations(soup)` | `:498-523` | recorre los hermanos `h5`/`a` del `<h3>Temporadas y relacionados</h3>` ([05 §3b](05-proveedores-y-scraping.md)) |
| `__relation_from_label` / `__split_format` | `:525-553` | tipo por etiqueta; formato solo si el paréntesis es uno conocido ([05 §3b](05-proveedores-y-scraping.md)) |

El resto de anclas de las tablas de arriba van desplazadas ~+90 líneas.

---

## `src/APIs/animeflv/animeflv.py` — fallback

**Responsabilidad**: scraping de `www3.animeflv.net` con selectores CSS clásicos.
**Constantes**: `BASE_URL` `:21`, `BROWSE_URL=/browse` `:22`, `ANIME_VIDEO_URL=/ver/` `:23`,
`ANIME_URL=/anime` `:24`.

| Método público | Línea | Estado ✅ 2026-07-28 |
|---|---|---|
| `search_animes_by_genres_and_order` | `:33-68` | OK (24 res., `last_page=79`) |
| `search_animes_by_query` | `:70-117` | OK (12 res. para «naruto») |
| `get_anime_episode_servers` | `:119-147` | **devuelve `[]`** — el marcador `var videos = {` ya no aparece |
| `get_recent_animes` | `:149-177` | OK (24 res.) |
| `get_anime_info` | `:179-236` | OK (1167 eps. para `one-piece-tv`) |

Singleton `:239-245`. El usuario confirma que el sitio está **caído / en desuso**; no se invierte más
esfuerzo en diagnosticarlo.

🆕 **v0.5 (2026-10-28)**: solo `PROVIDER_SHORT_NAME = "FLV"`. Sin relaciones: su `related` queda en
`None` y la ficha no enseña la pestaña de temporadas.

> ✅ **Asimetría real de pósters**: `get_recent_animes` `:174` y `get_anime_info` `:197` **prefijan**
> `BASE_URL` al `src`; las dos búsquedas (`:65`, `:114`) **no**. Es correcto: en la portada el `src`
> es relativo y en `/browse` es absoluto.

---

## `src/APIs/resolvers/` 🆕 — de la URL del servidor al vídeo *(2026-09-24)*

**Responsabilidad**: dada la URL de *embed* de un servidor (`ServerInfo.url`), obtener la URL del
medio que mpv puede abrir y las cabeceras que exige. Por qué es una capa y no un método de
`AnimeProvider`, qué entrega cada hoster y cómo se diagnostica: [05 §9](05-proveedores-y-scraping.md).
`__subsystem__ = "APIs.resolvers"` en los cinco.

**Dependencias**: stdlib, `requests` y la propia capa. **Nada** de `APIs.<sitio>`, `APIs.common`,
`gui/` ni `utils/` ([01 §2](01-arquitectura.md)). **La importan** solo `anime_window.py` y
`video_player.py`.

| Módulo | API pública | Red | Notas |
|---|---|---|---|
| `base.py` | `MediaSource(url, headers={}, kind="mp4", expires_at=None)`, `Resolver` (ABC: `matches`, `resolve`), `url_host(url)`, `BROWSER_USER_AGENT`, `REQUEST_TIMEOUT = 10` | no | `url_host` quita `www.` y nunca lanza. El UA está **duplicado a propósito** respecto a `jkanime.py` |
| `registry.py` | `has_resolver(url)`, `resolve(url)` | `resolve` sí | Único punto de entrada. `_RESOLVERS` = zilla, jkplayer, mp4upload, **en ese orden**, y gana el primero que acepta la URL. **Sin caché**. Captura cualquier excepción de los resolutores (segunda capa del «nunca lanza») |
| `zilla.py` | `ZillaResolver`, `ZILLA_HOST`, `M3U8_URL` | **no** | Sintáctico: `play/<hash>` → `m3u8/<hash>` con `Sec-Fetch-Site: same-origin`. Rechaza hashes que no midan 32 hex ([05 §9](05-proveedores-y-scraping.md)) |
| `jkplayer.py` | `JKPlayerResolver`, `JKANIME_HOST` | sí, 1 GET | `um`/`umv` → HLS (en claro o en `atob()`), `jk` → MP4 **sin cabeceras** ([05 §9](05-proveedores-y-scraping.md)). `expires_at` del parámetro `e=` |
| `mp4upload.py` | `MP4UploadResolver`, `MP4UPLOAD_HOST`, `MP4UPLOAD_REFERER` | sí, 1 GET | `player.src({…})` de video.js, con una segunda regex de respaldo. Exige **su** `Referer` |

**Efectos secundarios**: peticiones HTTP (las de `jkplayer` y `mp4upload`) y `print` cuando no
resuelven. Ni disco ni BD ni widgets. **Se llaman siempre desde un hilo daemon**
([07 §1](07-concurrencia-e-hilos.md), #13 y #14).

---

## `src/dataPersistence/animesPersistence.py`

**Responsabilidad**: única puerta a la tabla `ANIMES`.

| Símbolo | Línea |
|---|---|
| `AnimeStatus(Enum)` | `:21-25` — el **valor** es el nombre de la columna |
| `AnimeField(Enum)` | `:28-57` — `(columna, tipo SQLite)`, props `.column` / `.sql_type`. 🆕 `PROVIDER_ID` en **posición 2** |
| `AnimeRecord` | `:63-236` — 🆕 campo `provider_id: Optional[AnimeProviderId]` |
| `AnimeRecord.to_db_dict()` | `:88-110` — **invierte `episodes`** (`:90`), comprime `watched` (`:91`), 🆕 `provider_id` → `.value` o `None` (`:94`) |
| `AnimeRecord.from_db_dict()` | `:112-150` — **no** deshace la inversión |
| 🆕 `AnimeRecord._provider_id_from_db()` | `:152-171` — texto → enum; **degrada a `None`** ante un valor desconocido, sin lanzar |
| `AnimeRecord.from_anime_info()` | `:176-207` — 🆕 acepta `provider_id=`; si falta, toma el del `AnimeInfo` |
| `_episodes_to_ranges` / `_ranges_to_episodes` | `:209-224` / `:226-236` |
| `AnimesPersistence` | `:239-697` |
| `FIELDS` / `FIELD_TYPES` / `PRIMARY_KEY` | `:242-244` — derivados del enum |
| `SCHEMA: List[TableSchema]` | `:250-256` — **esquema declarado de la BD**; añadir una tabla = añadir un `TableSchema` |
| `start()` | `:265-277` — crea la BD si falta **y llama siempre a `validate_db_integrity()`** |
| `validate_db_integrity()` | `:279-306` — ✅ alinea la BD con `SCHEMA`; delega en `ServiceDB.validate_schema` |
| `get_anime_by_anime_id` | `:308-317` |
| 🆕 `get_all_animes()` | `:319-331` — **todas** las filas, incluidas las que no están en ninguna categoría. Para detectar duplicados |
| `get_watched_episodes` | `:333-338` |
| `get_favourite/watching/pending/finished_animes` | `:340-354` |
| `get_anime_by_genre_and_order` | `:356-395` |
| `update_watched_episodes` | `:397-417` — **devuelve `False` si el anime no existe** |
| 🆕 `update_anime_provider_id(anime_id, provider_id)` | `:419-440` — anota o corrige el proveedor de una fila. `False` si no existe |
| 🆕 `migrate_anime_identity(current_anime_id, anime_info, provider_id=None)` | `:442-516` — **la única reescritura de identidad**. Conserva episodios vistos y estados; **rechaza el destino ocupado** ([trampa 15](10-invariantes-y-trampas.md)) |
| `update_anime_episodes` | `:518-529` — invierte con `[::-1]` (`:519-520`) |
| `update_anime_to_[not_]favourite/watching/finished/pending` | `:531-592` |
| `_query_by_status` / `_insert_anime` / `_update_flag` / `_set_status` | `:594-684` — 🆕 `_set_status` **autorrellena** `provider_id` si la fila lo tenía a `NULL` (`:643-644`) |
| `_create_db_animes()` | `:686-697` — crea **todas** las tablas de `SCHEMA` |
| `AnimesPersistenceSingleton` | `:700-706` |

**Efectos**: escribe en `resources/DB/DB_Animes.db`. **Salientes**: `APIs.common.models`,
`utils.db.sqlite.ServiceDB`, `utils.utils.get_resource_path`.
Todo verificado ✅ sobre una copia de la BD → [04](04-modelo-de-datos.md).

---

## `src/utils/db/sqlite.py`

**Responsabilidad**: capa mínima sobre `sqlite3` + **motor de migraciones de esquema**. Sin ORM, sin
pool; transacciones solo en las migraciones.

| Símbolo | Línea | Nota |
|---|---|---|
| `sqlite_affinity(declared_type) -> str` | `:18-40` | las 5 reglas de afinidad de SQLite; `VARCHAR(100)` y `VARCHAR(200)` → ambas `TEXT` |
| `TableSchema` | `:43-82` | esquema declarativo: `name`, `fields` **ordenados**, `primary_key`, `defaults` |
| `TableSchema.create_sql(table_name=None)` | `:73-82` | el parámetro permite crear la tabla temporal de la reconstrucción |
| `SqlUtils.insert_sql(sql, params) -> bool` | `:90-104` | conexión abierta y cerrada por llamada |
| `SqlUtils.update_sql(sql, params) -> bool` | `:106-120` | ✅ **devuelve `True` aunque no afecte a ninguna fila** |
| `SqlUtils.query_sql(sql, params, list_field) -> Tuple[bool, list]` | `:122-144` | mapea **por posición** `columna[i] → list_field[i]` |
| `SqlUtils.create_db(sql) -> bool` | `:146-160` | |
| `SqlUtils.execute_transaction(statements) -> bool` | `:162-192` | todo o nada, con `ROLLBACK`; usado por las migraciones |
| `SqlUtils.get_table_names()` | `:194-210` | tablas de usuario (excluye `sqlite_%`) |
| `SqlUtils.get_table_columns(table)` | `:212-225` | `[(columna, tipo_declarado)]` en **orden físico** |
| `SqlUtils.get_conn() -> Connection` | `:227-228` | sin uso en el proyecto 📖 |
| `ServiceDB.__init__(db_path)` | `:232-237` | crea el directorio padre si falta |
| `ServiceDB.create_table(...)` | `:239-253` | `CREATE TABLE IF NOT EXISTS`; API antigua, hoy sin llamantes |
| `ServiceDB.validate_schema(schemas, backup=True)` | `:255-292` | orquesta la migración y **re-verifica** al terminar |
| `ServiceDB.diff_table(schema)` | `:294-330` | `exists` · `missing` · `extra` · `retyped` · `reordered` · `needs_migration` |
| `ServiceDB.apply_table_migration(schema, diff)` | `:332-357` | elige `CREATE` / `ADD COLUMN` / reconstrucción |
| `ServiceDB.__rebuild_table(schema, diff)` | `:359-394` | tabla temporal → `INSERT…SELECT` **por nombre** → `DROP` → `RENAME` |
| `ServiceDB.backup_db()` | `:396-417` | `resources/DB/backups/<nombre>_<timestamp>.db` vía `Connection.backup` |
| `ServiceDB.validate_record(...)` | `:419-424` | |
| `ServiceDB.insert_record_db(...)` | `:426-446` | `"NULL"` literal → `NULL` sin bind (`:439`) |

> ⚠️ **Por qué el orden de `FIELDS` importa**: `query_sql` (`:131-137`) recorre la tupla de la fila por
> índice y le asigna el nombre de `list_field` en la **misma posición**. Como todas las consultas son
> `SELECT *`, si el orden de `AnimeField` deja de coincidir con el de las columnas físicas, los
> valores se asignan a claves equivocadas **sin ningún error**. ✅ Hoy coinciden — y desde el
> 2026-07-30 `validate_schema` lo **restaura** automáticamente si dejan de coincidir.

> 📌 `ServiceDB` es genérica: cualquier subclase futura obtiene las migraciones declarando su lista de
> `TableSchema` y llamando a `validate_schema()`.

---

## `src/utils/utils.py`

**Responsabilidad**: rutas de recursos, caché de pósters, descargas, helpers de texto.
**Constantes**: `_MAX_DOWNLOAD_WORKERS = 8` `:19`, `_REQUEST_TIMEOUT = 10` `:22`.

| Función | Línea | Efecto |
|---|---|---|
| `refactor_genre_text(genre_text)` | `:41-45` | `capitalize()` + `-`/`_` → espacio |
| `download_anime_poster_by_status(status, anime)` | `:38` | red + disco → `resources/images/{status.name.lower()}/{id}.jpg`, `(248, 372)`. Desde el 2026-10-27 solo la llaman `sync_status_posters` y la migración de fila, las dos fuera del hilo de Tk |
| 🆕 `move_anime_poster_by_status(status, old_id, new_id) -> bool` | `:62-79` | **renombra** el póster cacheado al cambiar el `anime_id`. `False` si no había nada que mover → quien llama lo descarga. Usa `os.replace`, no `os.rename`: en Windows `rename` falla si el destino existe |
| 🆕 `sync_status_posters(anime, statuses)` | `:71` | deja `{id}.jpg` en las carpetas de los estados activos (`statuses`: estado → bool) **y solo en ésas**: completa primero —copiando de cualquiera de las 6 carpetas antes que descargar— y borra después. Puede salir a la red: **no desde el hilo de Tk**. Nunca lanza. Sustituye a `remove_anime_poster_by_status`, retirada el 2026-10-27 (B7) |
| `download_animes_poster(images_path, animes)` | `:90-124` | descarga las que faltan (8 hilos) y **purga huérfanas** `:116-124` |
| `download_images_progress(images_path, recent_animes, on_progress)` 🆕 | `:149` | igual + progreso 90 %→100 % por el callback, **desde los workers**; desde el 2026-10-21 ya no recibe widgets |
| `find_cached_poster_path(anime_id) -> str \| None` | `:215` | busca `{id}.jpg` en las **6** carpetas de `POSTER_FOLDERS` (`:212`), sin red |
| `download_poster(poster_url) -> Image \| None` 🆕 | `:232` | `GET` con timeout de 10 s; **no toca Tk**, así que va en un hilo. `None` si falla, nunca lanza. Sustituye a `get_anime_image` y `load_image`, que ya no existen |
| `load_rounded_image(image_path, image_size, radius=0)` | `:247` | 🆕 acepta `None`: cuadro gris si no hay ruta o fichero |
| `round_image(image, image_size, radius=0)` 🆕 | `:265` | lo de PIL de `load_rounded_image`, para una imagen ya cargada (el póster recién descargado) |
| `get_resource_path(relative_path)` | `:204-217` | `sys._MEIPASS` si está congelado; si no, raíz calculada desde este fichero |

> ✅ **Los dos bugs que tenía `get_anime_image` están resueltos** (2026-07-30, `83a8448`): la lista de
> carpetas incluye ya `watching` (era B1) y la rama de red pasa `size=` (era A4, el póster salía a
> 20×20). Ver [reglas R4 y R5](10-invariantes-y-trampas.md), que conservan el invariante vigente:
> **toda carpeta a la que escriba `download_anime_poster_by_status` debe estar en `:187`**, y todo
> `CTkImage` nuevo necesita `size=` explícito.

🆕 *(2026-10-27, v0.6, B16)* Las cuatro descargas —`download_anime_poster_by_status`,
`download_animes_poster`, `download_images_progress` y `download_poster`— piden con
`thread_session().get(…, timeout=_REQUEST_TIMEOUT)`, así que cada *worker* del pool reutiliza su
conexión entre pósters. El módulo ya no importa `requests`.

🆕 *(2026-10-28, v0.7, B13)* `find_cached_poster_paths(anime_ids)` (`:228-251`): la ruta en disco de
**muchos** pósters con **un listado por carpeta** en vez de un `stat` por póster. La usan las vistas
para calcular su firma al entrar ([03 §18](03-flujos-de-ejecucion.md)); costaba 8 ms con `stat`.

---

## `src/utils/threads.py` 🆕 *(2026-12-24)*

`start_thread(target, *args, daemon=True, name=None)`: lanza un hilo sin que el recolector actúe mientras
arranca. `collector_paused()`: lo mismo para un bloque de código ajeno. Solo stdlib. Por qué hace falta:
[regla R28](10-invariantes-y-trampas.md).

## `src/utils/http_session.py` 🆕 *(2026-10-27)*

**Responsabilidad**: dar a cada hilo su propia `requests.Session`, para reutilizar la conexión TCP +
TLS entre las peticiones de ese hilo sin compartir nada entre hilos (B16).
**Dependencias**: solo stdlib (`threading`, `http.cookiejar`) y `requests`.

| Función | Línea | Efecto |
|---|---|---|
| `thread_session() -> requests.Session` | `:21` | la sesión del hilo que llama, guardada en un `threading.local` y creada la primera vez. **Sin cookies** (`DefaultCookiePolicy(allowed_domains=[])`): las recibe pero no las guarda ni las reenvía. Muere con el hilo |

**La usan**: `animeav1._fetch` y las cuatro descargas de `utils.py`. **No la usan**, a propósito,
JKAnime (su ficha necesita cookies para el CSRF), AnimeFLV, el manager ni los resolutores
([07 §1c](07-concurrencia-e-hilos.md)).

---

## `src/utils/buttons/utilsButtons.py`

⚠️ **Ya no contiene ni un botón, pese al nombre.** El paso 9.4 del rediseño (2026-08-21) retiró las
**cinco** clases de botón que quedaban huérfanas —`BaseButton`, `EpisodeButton`, `SearchButton`,
`ApplyFiltersButton` y `AccordionFilterButton`—, sustituidas por los componentes de
`gui/components/` y por `EpisodeRow`. El módulo pasó de **361 a 205 líneas**. Renombrarlo se dejó
fuera del plan: el rediseño es solo interfaz y esto vive en `utils/`.

| Símbolo | Línea | Rol |
|---|---|---|
| `filter_animes_by_title(records, query)` | `:33-57` | búsqueda **local** en la biblioteca, sin red y sin mirar el proveedor ([regla R6](10-invariantes-y-trampas.md)) |
| `match_animes_from_search(records, results)` | `:59-89` | traduce resultados web → filas guardadas, por slug **y** por título, con `title_similarity()` ≥ 0.75: dos temporadas no se cruzan ([regla R19](10-invariantes-y-trampas.md)) |
| `SavedAnimeSearch` | `:90-150` | el buscador de las 4 vistas de estado: local al instante + web con `after(0,…)`. Contador de generación y guarda de visibilidad |
| 🆕 `saved_rows_signature(records)` | `:152-163` | *(2026-10-28, v0.5)* la firma de una lista de filas guardadas: lo que la vista pinta de cada una. Es lo que `MainWindow.show_view()` compara para decidir si reutiliza la página ([03 §18](03-flujos-de-ejecucion.md)) |
| `SidebarButton` | `:166-200` | **no es un widget**: describe un destino (`sidebar_text`, `sidebar_command`, `sidebar_icon(size)`) y declara `show_frame()` abstracto. Quien pinta es `gui.components.sidebar.Sidebar` |

**Efectos**: lee iconos de disco (`load_dual_image`) y **la red** en `SavedAnimeSearch` (hilo daemon).
Ya **no consulta la BD**: la consulta por género y orden se fue con `AccordionFilterButton`.

⚠️ **Homónimos**: el `SearchButton` que existe hoy es el de `searchAnimes.py` —la vista «Buscar»—, no
el botón que había aquí.

> ✅ **Bug**: `__apply_filters` (`:341`) pasa `self.selected_order.get()`, un **`str`**, a
> `get_anime_by_genre_and_order`, que compara contra el **enum** (`animesPersistence.py:384`). La
> comparación siempre es `True` → *return* temprano → **la ordenación por coincidencias de género
> nunca se aplica**. ✅ **Resuelto el 2026-10-21** en la persistencia, que ahora acepta
> las dos formas; este llamante ya no existe.

---

## `src/gui/theme.py` 🆕

**Rol**: la **única fuente de verdad** de color, tipografía y medida de toda la interfaz.

**API pública**:

| Símbolo | Qué es |
|---|---|
| `Theme` | 20 tokens de color como tuplas `(claro, oscuro)`, los 10 roles tipográficos y las dos familias |
| `Theme.font(size, bold, mono)` | Construye —y cachea— un `CTkFont`. **Solo después de crear la raíz de Tk** |
| `Theme.ellipsize(texto, fuente, ancho, líneas)` | Recorta a N líneas midiendo con `font.measure()`. Ver [trampa 17](10-invariantes-y-trampas.md) |
| `Theme.clear_font_cache()` | Solo hace falta si se destruye la raíz de Tk |
| `Metrics` | Las medidas de `DISENO.md` §3 |
| `Metrics.pill_radius(alto)` | Radio de una píldora: la mitad de su alto |
| 🆕 `Metrics.to_logical(widget, píxeles)` | *(2026-12-23)* De píxeles físicos a escala 1. La usan `PosterGrid`, `GenreChips`, `RelatedGrid` y la ficha ([regla R25](10-invariantes-y-trampas.md)) |
| `ColorToken` | Alias de `Tuple[str, str]` |

**Dependencias**: solo `customtkinter` y `typing`. **No importa nada del proyecto**, y por eso puede
importarlo cualquier módulo de `gui/`.

**Efectos secundarios**: ninguno, salvo la caché de fuentes.

⚠️ `Metrics.POSTER_CACHE_SIZE` está **duplicado a mano** en `utils/utils.py:24-33`, con un comentario
que nombra a su pareja: `utils/` tiene prohibido importar de `gui/` ([01 §2](01-arquitectura.md)).
Si cambia uno, cambia el otro.

---

## `src/gui/components/` — las 15 piezas compartidas

Todas viven en `gui/components/`, todas importan de `gui.theme` y **ninguna conoce a `MainWindow`**:
reciben datos y callbacks. Una vista **compone**; si necesita una variante, se añade un **parámetro**,
nunca una copia del fichero.

| Módulo | API pública | Nace en | Notas |
|---|---|---|---|
| `sidebar.py` | `Sidebar` (+ `_NavItem`, privado) | fase 1 | La barra entera: 6 destinos, plegado persistido, proveedor con pin y apariencia. `navigate_to(etiqueta)` 🆕. *(0.5.0, v0.3)* `_NavItem.set_active()` no repinta si no cambia |
| `view_header.py` | `ViewHeader` | fase 1 | Título + subtítulo + `controls_frame`. Alto fijo 80 |
| `order_menu.py` 🆕 | `OrderMenu` | auditoría de rendimiento (2026-10-21) | El desplegable de orden de Favoritos, Pendientes y Buscar, con los colores del tema. Su `destroy()` saca su menú interno del registro de escalado, que `CTkOptionMenu` no hace ([regla R17](10-invariantes-y-trampas.md)) |
| `poster_grid.py` | `PosterGrid`, `PosterItem` | fase 2 | Rejilla que **calcula sus columnas del ancho** (`columns_that_fit()`); `columns` pasó a ser la referencia del diseño, no el número real. 🆕 *(0.5.0, v0.5)* `max_columns` (tope aunque quepan más; «Te puede interesar» usa 4) y `set_poster(key, imagen)` para pósters que llegan después, guardados en PIL para sobrevivir al repintado por columnas; la etiqueta del póster lleva `font=` ([regla R20](10-invariantes-y-trampas.md)). Sello con `place()` —el ítem trae `badge_status` y la rejilla dibuja el glifo 🆕—, pie y `extra_builder`. 🆕 Su `destroy()` suelta las imágenes ([regla R16](10-invariantes-y-trampas.md)). 🔴 La vista **tiene** que colocarla con `sticky="ew"` ([regla R12](10-invariantes-y-trampas.md)); `on_columns_changed` traspasa el repintado a quien lo pasa |
| `pager.py` | `Pager` | fase 2 | `set_total()` (corta la lista) o `set_pages()` (pagina el proveedor). 🆕 `set_page_size()`, porque el tamaño de página sale de las columnas que quepan y conserva el **primer elemento visible**, no el número de página |
| `resume_card.py` | `ResumeBand`, `ResumeCard`, `resume_progress()`, `resume_caption()` | fase 2 | `resume_progress()` es el **único** sitio donde se calcula por dónde ibas. 🆕 `update_record()` repinta el pie y la barra de **una** tarjeta sin recrear la banda |
| `anime_row.py` | `AnimeRow`, `RowAction` | fase 3 | Fila en cascada con acción en hover. La comparten «Viendo» y «Pendientes». 🔴 `__bind_interactions()` ata el **hover** a todos los descendientes de `__body` y el **clic** a todos menos el **subárbol** de la píldora, con `add="+"` para no pisar lo que CustomTkinter monta dentro ([regla R11](10-invariantes-y-trampas.md)). 🆕 `update_record(record, action, meta_text)` repinta barra, texto de la derecha y píldora en el sitio; si crea la barra o la píldora después de construirse, las ata con `__bind_widget()` igual que al principio. 🆕 `refresh_hover()` recalcula el resaltado con el puntero real; lo llaman las dos vistas al reutilizar su página ([regla R22](10-invariantes-y-trampas.md)) |
| `side_panel.py` | `SidePanel` | fase 3 | Los 290 px de la derecha en «Viendo». 🆕 `update_record()` repinta pie, barra, contador y botón |
| `rating_stars.py` | `RatingStars` | fase 5 | Cinco estrellas con medios puntos, dibujadas con PIL |
| `status_pill.py` | `StatusPill` | fase 5 | Texto, colores y glifo de los 4 estados. `other_status()`, `icon()` |
| `genre_chips.py` | `GenreChips` | fase 7 | Fichas de género. Colocadas con `place()`, no con `grid()`, así que el componente **lleva a mano la cuenta del ancho** — y esa cuenta incluye lo que `CTkButton` reserva por dentro ([regla R10](10-invariantes-y-trampas.md)) |
| `empty_state.py` | `EmptyState`, `glyph()`, `ICON_SIZE` | fase 9 | Icono, frase, pista y acción. Dibuja «nube tachada» y «lupa» con PIL |
| `tab_bar.py` 🆕 | `TabBar` | 0.5.0, fase 3 (2026-10-28) | Pestañas con contador opcional y herramientas a la derecha de la activa. `add_tab(key, texto, builder, count=None)`, `select(key)`, `selected()`, `has_tab(key)`, `on_change`. 🔴 **El cuerpo es perezoso**: `builder(body, tools)` se llama **la primera vez** que se abre la pestaña, y es lo que mantiene el coste de abrir la ficha. Raya de 2 px colocada medio fuera ([trampa 31](10-invariantes-y-trampas.md)) |
| `franchise_cards.py` 🆕 | `SeasonLink`, `SeasonCarousel`, `CarouselItem`, `RelatedCard`, `RelatedGrid`, `ClickableCard`, `format_chip()` | 0.5.0, fase 3 | La franquicia en la ficha: enlace de temporada de la cabecera, carrusel de 5 con flechas de una en una, tarjetas de «otros» de 300 px mínimo y la ficha de formato con borde continuo, discontinuo (deducido) o punteado (pidiéndose), **dibujado con PIL**. `ClickableCard.bind_card()` ata clic y hover a todo el subárbol con el `bind` de Tk ([trampa 33](10-invariantes-y-trampas.md)). **No salen a la red**: los pósters los entrega la ficha con `set_poster()` |
| `video_player.py` 🆕 | `VideoPlayer`, `PlayerControls`, `PlaybackState`, `player_icon()`, `load_mpv()`, `mpv_load_finished()`, `format_time()` | reproductor, fase 3 (2026-09-24) | **El único componente que no es solo de pintar**: incrusta mpv vía `wid`, recoge sus eventos con una cola y un sondeo, y crea dos `Toplevel` (barra flotante y deslizador de volumen). Constantes `POLL_MS`, `SEEK_STEP`, `IDLE_HIDE_MS`, `VOLUME_GRACE_MS`, `FOREGROUND_CHECK_MS`, `NETWORK_TIMEOUT_S`, `END_TOLERANCE_S`. API completa en [06 §12](06-gui-y-vistas.md) |

**Quién usa qué**:

| Componente | Lo usan |
|---|---|
| `ViewHeader` | las 5 vistas con título (todas menos «Buscar») |
| `PosterGrid` | Nuevos, Favoritos, Finalizados, Buscar y, desde la 0.5.0, la ficha («Te puede interesar») |
| `Pager` | Nuevos, Favoritos, Finalizados, Buscar |
| `AnimeRow` | Viendo, Pendientes |
| `StatusPill` | Favoritos, Finalizados, Buscar, la ficha, `EmptyState` y `franchise_cards` |
| `EmptyState` | las 6 vistas |
| `Sidebar` | `MainWindow` |
| `SidePanel`, `ResumeBand`, `RatingStars`, `GenreChips` | una vista cada uno |
| `VideoPlayer` | la ficha (`AnimeWindowViewer`), dentro de `player_frame` del hub |
| 🆕 `TabBar`, `franchise_cards` | la ficha |

⚠️ **`resume_card.py` es dos cosas, y la tabla de arriba solo cuenta una.** Sus *widgets*
(`ResumeBand` / `ResumeCard`) los usa **una** vista, la portada; pero sus dos **funciones puras**
—`resume_progress()` y `resume_caption()`— tienen **cinco** llamantes: `resume_card.py:155`,
`anime_row.py:190` (la barra de «Viendo» y «Pendientes»), `side_panel.py:112`,
`watchingAnimes.py:162` (el subtítulo «M episodios pendientes») y `watchingAnimes.py:238` (la píldora
«Episodio N →»). Por eso `anime_row.py` y `side_panel.py`, que no pintan ninguna tarjeta, importan de
un módulo que se llama «tarjeta»: `resume` es *retomar*, no *resumen*. Si algún día molesta, la
separación limpia es llevarse las dos funciones a un módulo propio y dejar aquí los widgets.

**Efectos secundarios**: `poster_grid.py`, `anime_row.py`, `side_panel.py` y `resume_card.py` **leen
del disco** los JPG cacheados (`find_cached_poster_path()` + `load_rounded_image()`); ninguno sale a
la red. `rating_stars.py`, `status_pill.py` y `empty_state.py` **dibujan con PIL** en tiempo de
ejecución y cachean **el dibujo**, no el `CTkImage`: cada llamada da uno nuevo, que muere con su
widget ([regla R16](10-invariantes-y-trampas.md)). Igual `video_player.py` con `player_icon()` y el aro.

🆕 `video_player.py` es otra cosa: **carga una DLL** (`load_mpv()` toca `os.environ["PATH"]` y
`os.add_dll_directory`, [trampa 12e](10-invariantes-y-trampas.md)). 🔴 Desde el 2026-10-30 va bajo
un cerrojo y **no se llama desde el hilo de Tk**: la primera carga de una copia nueva tarda segundos
porque la revisa el antivirus, y la ficha la hace en el hilo del resolutor; `mpv_load_finished()` dice,
sin esperar, si ya se intentó ([regla R24](10-invariantes-y-trampas.md)). mpv **sale a la red** por su
cuenta con las URLs ya resueltas, llama a `user32` por `ctypes` (`GetForegroundWindow`) y arranca el
hilo de eventos de `python-mpv` ([07 §1b](07-concurrencia-e-hilos.md)). También dibuja sus 15 glifos
y el aro de «Cargando» con PIL.

⚠️ **Todo componente nuevo hay que declararlo en `hiddenimports` del `.spec`**, o el `.exe` no
arranca ([11 §6](11-playbooks.md)).

---

## `src/gui/episode_refresher.py` 🆕 *(2026-10-27)*

**Rol**: refresca en segundo plano la columna `episodes` de las filas guardadas y avisa a las vistas
para que repinten en el sitio. Es el **único** sitio del proyecto que escribe en `ANIMES` **sin que el
usuario haya pedido nada** ([03 §11](03-flujos-de-ejecucion.md), [regla R9](10-invariantes-y-trampas.md)).

**API pública** (`EpisodeRefresher`, una instancia en `MainWindow.episode_refresher`):

| Símbolo | Qué hace |
|---|---|
| `refresh(records, urgent=False)` | Encola lo que no se haya comprobado en `FRESH_FOR_S` y vuelve en ~1 ms. Se salta las filas sin `provider_id`, las que ya están en curso y las de un proveedor caído. `urgent` las pone delante, en el orden dado |
| `subscribe(listener)` | `listener(AnimeRecord)` en el hilo de Tk, con la fila **releída** tras escribirla |
| `cached_info(anime_id, provider_id)` | Una **copia** de la ficha que trajo el refresco, si es de ese proveedor y sigue fresca; si no, `None`. La usa `open_saved_anime()` |
| `FRESH_FOR_S` | 30 min: cuánto vale una comprobación, y cuánto se deja de pedir a un proveedor caído |
| `PROVIDER_FAILURES_LIMIT` | 2 fallos seguidos dan el proveedor por caído |

**Dependencias**: `APIs.common` (gestor y modelos) y `dataPersistence.animesPersistence`. **No importa
nada de `gui/`** ni de CustomTkinter: de la ventana solo usa `after()` y `winfo_exists()`.

**Efectos secundarios**: un hilo daemon **por proveedor** mientras tenga cola; peticiones con
`strict=True`; `update_anime_episodes()` en el hilo de Tk, solo si el recuento cambió y la fila sigue
siendo de ese proveedor.

---

## `src/gui/franchise_service.py` 🆕 *(2026-10-28, versión 0.5.0)*

**Rol**: recorre en segundo plano la **línea principal** de una franquicia (precuela ← anime →
secuela, salto a salto) y completa el **formato** de los relacionados, con una caché de páginas de
sesión. Sin interfaz: lo usa la ficha al abrir sus pestañas ([03 §15](03-flujos-de-ejecucion.md)).
Versión **0.3**.

**API pública** (`FranchiseService`, una instancia en `MainWindow.franchise_service`, creada justo
detrás de `episode_refresher`):

| Símbolo | Línea | Qué hace |
|---|---|---|
| `request_franchise(anime_info, provider_id, callback)` | `:158-171` | Hilo daemon; `callback(FranchiseLine)` en el hilo de Tk. Vuelve en el acto |
| `request_formats(anime_info, provider_id, callback)` | `:173-187` | Hilo daemon; `callback({id: FormatHint})`, una entrada por relacionado |
| `walk_franchise(...)` / `find_formats(...)` | `:230` / `:259` | Las versiones **síncronas**, para scripts. ⚠️ Pueden salir a la red: nunca desde el hilo de Tk |
| `known_franchise_ids(anime_info, provider_id)` | `:286` | Slugs de la franquicia **ya conocidos**, sin red. Lo usa «Te puede interesar» |
| `closest_related(related, relation, …)` | `:60` | Función de módulo: la precuela (año más tardío) o la secuela (más temprano) entre varias. La comparten el recorrido, la cabecera, el carrusel y la tarjeta de fin |
| `deduce_format_from_title(title)` | `:45` | Función de módulo, sin red: Película > OVA > ONA > Especial > Serie por palabras del título |
| `FranchiseLine(entries, current_index, truncated, interrupted)` | `:98` | La línea; `truncated` = paró por el tope, `interrupted` = falló una petición |
| `FranchiseEntry(id, title, format, year, poster)` | `:84` | Una temporada de la línea |
| `FormatHint(format, deduced, short_name)` | `:113` | `deduced` → borde discontinuo; `short_name` = siglas si lo dio otro proveedor |
| `MAX_LINE_LENGTH` · `REQUEST_SPACING_S` · `RETRY_FAILED_AFTER_S` | `:134-138` | 25 entradas · 0,5 s · 2 min |

**Dependencias**: `APIs.common` (gestor y modelos). **No importa nada de `gui/`** ni de
CustomTkinter: de la ventana solo usa `after()` y `winfo_exists()`.

**Efectos secundarios**: un hilo daemon **por llamada**; peticiones `get_anime_relations` con
`strict=True`, turnadas y espaciadas por un lock **por proveedor**; como mucho **una** ficha a un
proveedor con `RELATIONS_CARRY_FORMAT` por petición de formatos. Estado compartido (caché, fallos)
bajo `Lock` ([07 §1](07-concurrencia-e-hilos.md)). ⚠️ **No numera peticiones**: quien llama descarta
lo que llegue tarde.

---

## `src/gui/main_window.py`

**Responsabilidad**: ventana raíz y **hub de estado compartido**. Composition root de proveedores.

**Estado público mutable** — quién lo muta en [06 §2](06-gui-y-vistas.md):
`recent_animes`, `favourite_animes`, `finished_animes`, `watching_animes`, `pending_animes`,
`last_search_instance`, `images_path`, `animes_persistence`, `anime_provider_mgr`,
**`user_persistence`**, `sidebar_frame`, `content_frame` y 🆕 `player_frame` (`:127`).
🆕 *(2026-10-28)* `franchise_service` (`FranchiseService`, creado justo detrás de `episode_refresher`).

🆕 **v0.9 (2026-10-28, B13): las páginas de las vistas.**

| Pieza | Línea | Qué hace |
|---|---|---|
| `ViewPage(frame, signature)` | `:41-46` | *dataclass*: el marco de una vista y la firma de lo que tiene pintado. Viven toda la sesión en `__view_pages` |
| `clear_frame()` | `:157-170` | cierra el reproductor, **esconde** (`grid_remove`) las páginas y **destruye** lo demás, que es la ficha |
| `show_view(vista, firma) -> CTkFrame \| None` | `:172-207` | `clear_frame()` + vuelve a colocar la página de la vista; `None` si la firma coincide (reutilizar) o la página **vacía** para construir. Guarda `deepcopy(firma)` ([trampa 37](10-invariantes-y-trampas.md)), entra siempre arriba y mide la página recién creada ([trampa 35](10-invariantes-y-trampas.md)) |

Flujo en [03 §18](03-flujos-de-ejecucion.md). Las anclas de la tabla siguiente son anteriores a la
0.5.0: búscalas por nombre.

| Método | Nota |
|---|---|
| `__init__` | registra proveedores, **captura el predeterminado del registro** (`:63`) **antes** de aplicar la preferencia guardada, arranca `UserPersistence` de forma síncrona, `load_sidebar_buttons()`, `show_loading_screen()` |
| `clear_frame()` | 🆕 **cierra antes el reproductor** (`close_player()`); desde el 2026-10-28 esconde las páginas de las vistas y destruye el resto (ver arriba) |
| 🆕 `show_player_frame(dueño)` | `:165` — `player_frame` a la fila 0 y `content_frame` a la fila 1. Si otro dueño tenía el panel, se le cierra |
| 🆕 `hide_player_frame()` | `:184` — retira el panel y devuelve la columna entera a `content_frame`, **reponiendo el peso** de la fila 0 |
| 🆕 `close_player()` | `:199` — llama al `close_player()` del dueño y retira el panel. Sin efecto si no hay |
| 🆕 `enter_player_fullscreen()` / `exit_player_fullscreen()` / `is_player_fullscreen()` | `:214`, `:246`, `:210` — pantalla completa **manual** en el monitor de la ventana ([trampa 28](10-invariantes-y-trampas.md)) |
| 🆕 `__monitor_rect()` | `:271` — `MonitorFromWindow` + `GetMonitorInfoW` por `ctypes`; si falla, la pantalla principal |
| 🆕 `__bind_window_configure()` | `:297` — *(2026-10-27, B17)* ata el `<Configure>` de la raíz con un script Tcl que descarta los de los demás widgets **antes** de llegar a Python (`"%W" eq "."`), y dentro llama al `_update_dimensions_event` de CTk —al que sustituye— y a `__on_window_configure()` |
| 🆕 `__on_window_configure()` / `__on_close()` | `:309`, `:314` — reajustar el reproductor también cuando cambia **solo el alto** (sin argumentos desde el 2026-10-27: el filtro ya está en Tcl); parar mpv antes de destruir la ventana (`WM_DELETE_WINDOW`) |
| `create_sidebar_frame` / `create_content_frame` | |
| `__config_main_window()` | `:96-108` — título, geometría, icono, **`fg_color=Theme.BG` de la raíz de Tk** (`:104`) y pesos de la rejilla |
| 🆕 `deiconify()` / `__work_area()` / `__title_bar_height()` | *(2026-12-23)* si 1440 × 910 no cabe en el área de trabajo, la primera vez se muestra maximizada ([06 §2](06-gui-y-vistas.md), [regla R26](10-invariantes-y-trampas.md)) |
| `load_sidebar_buttons()` | instancia las 6 vistas + **desplegable de proveedor y su pin** (en un frame propio) + selector de apariencia |
| `__apply_saved_provider_preference()` | lee `DB_user.db`, **convierte el texto a `AnimeProviderId`** (`:236`), aplica el proveedor fijado y recuerda cuál es; una preferencia inválida —texto huérfano o proveedor no registrado— solo avisa por consola y deja el pin sin marcar |
| `change_anime_provider_event(nombre)` | `set_default` + recargar recientes. **No persiste**: eso es el pin ([13 §12](13-selector-de-proveedor.md)) |
| `toggle_pinned_provider_event()` | fija el proveedor en uso como predeterminado, o lo desfija (`set_default_provider_id(None)`). Persiste el **`.value`** (`:279`). No cambia qué proveedor se usa |
| `__refresh_pin_provider_button()` | icono azul si lo que usas es tu predeterminado, gris si te has desviado |
| 🆕 `reference_provider_id()` | `:306-314` — el pin, o el predeterminado del **registro** si no hay pin. Es contra esto, y no contra el predeterminado vivo del manager, contra lo que se mide una desviación |
| 🆕 `provider_for_saved_anime(record_provider_id) -> (id, hay_desviación)` | `:316-341` — **implementa el orden de prioridad** de [13 §8](13-selector-de-proveedor.md). Devuelve además si hay desviación, porque eso obliga a re-resolver el anime por título (2 peticiones más) |
| `__reload_recent_animes()` | guarda antidoble + incrementa la **generación** y lanza el hilo |
| `__reload_recent_animes_worker(gen)` | **hilo daemon**: red + pósters; devuelve al hilo de UI con `after(0, …)` |
| `__on_recent_animes_reloaded(animes, gen)` | **hilo de UI**: descarta resultados de una generación caducada |
| `change_appearance_mode_event(mode)` | |
| `show_loading_screen()` | `:412-463` — **cubre la ventana entera con `Theme.BG`** y centra dentro el título, el GIF y la barra; lanza el hilo daemon. 🆕 Antes era un marco del tamaño de su contenido y **sin `fg_color`**: salía del gris por defecto de CustomTkinter ([regla R7](10-invariantes-y-trampas.md)) |
| `download_images_and_show_animes(on_progress, loading_frame)` | **hilo daemon**: BD, red y disco, **sin tocar widgets**; acaba con `after(0, __on_startup_loaded, …)` 🆕 |
| `__on_startup_loaded(recent_animes, loading_frame)` 🆕 | **hilo de UI**: retira la pantalla de carga, avisa si no hay estrenos, revela la portada y lanza la precarga |
| `__preload_recent_animes_info(gen)` | **hilo daemon**; aborta si la generación cambió (si no, escribiría el anime equivocado en el índice equivocado tras un cambio de proveedor) |
| `load_animes(on_progress)` | BD, progreso 0→40 % por el callback |

**Efectos**: red, disco, BD (`DB_Animes.db` y `DB_user.db`), widgets Tk, 🆕 `user32` por `ctypes` (geometría del monitor).

⚠️ Las anclas de esta tabla anteriores al 2026-10-20 (las que no llevan 🆕) **no se han reverificado**
tras `cbd2721`: búscalas por nombre.

> ⚠️ Las filas 9-12 del `sidebar_frame` están ocupadas por los dos selectores (9 etiqueta de
> proveedor, 10 desplegable **+ pin**, 11 etiqueta de apariencia, 12 tema). La fila **8** tiene
> `weight=1` y es el espaciador que los empuja al fondo: no metas nada en ella. El pin va **dentro
> del frame de la fila 10**, no en una fila propia, para no desplazar las de abajo.

---

## `src/gui/anime_window.py`

**Responsabilidad**: `AnimeWindowViewer` — la ficha de detalle. **No es una ventana**: reemplaza el
contenido de `content_frame`.

**Constantes de módulo**: 🆕 `DUPLICATE_TITLE_THRESHOLD = 0.9` (`:65`), `STATUS_SECTION_NAMES`
(`:69`, cómo se llama cada estado de cara al usuario), 🆕 `FOCUS_DELAY_MS = 50` /
`FOCUS_SCROLL_MARGIN = 24` (`:149` y `:152`, la apertura por un episodio) y 🆕 *(0.5.0)* las claves
de pestaña `TAB_EPISODES` / `TAB_RELATIONS` / `TAB_RECOMMENDATIONS` (`:172-174`) y
`RECOMMENDATIONS_SHOWN = 4`, `RECOMMENDATION_GENRES = 2`, `RECOMMENDATION_POSTER` (216 × 324)
(`:178-181`).

Versión **0.16** (2026-10-29). **3 261 líneas**: es con diferencia el módulo más grande.

**Funciones de módulo** (públicas, las importan las 6 vistas):

| Función | Línea | Nota |
|---|---|---|
| `show_anime_info_error(anime_id)` | `:50-66` | `print` + `messagebox.showerror`. Se llama cuando `get_anime_info` devuelve `None`; sin ella, el clic no hacía nada (regla R2) |
| `wrap_synopsis(synopsis)` | `:235-253` | saltos sueltos a espacio, párrafos conservados ([regla R13](10-invariantes-y-trampas.md)) |
| 🆕 `SheetVisit(anime_info, provider_id, anime_record)` | `:209-219` | *(0.5.0)* una ficha de la que se salió abriendo un relacionado; la cadena va en `history=` de ficha a ficha, sin estado en el hub |
| 🆕 `find_saved_duplicate(records, title, exclude_anime_id=None)` | `:275-306` | el mismo anime guardado con otro slug, con `title_similarity()` ≥ 0.9. Pone también el sello de «Buscar», que abre la ficha **con esa fila**: por eso dos temporadas no pueden cruzarse ([regla R19](10-invariantes-y-trampas.md)). **No** detecta títulos completamente distintos («Solo Leveling» / «Ore dake Level Up na Ken»): eso necesitaría red y esto corre en el hilo de la UI |
| 🆕 `_related_poster(url, disk_id, size)` | `:330` | *(0.5.0)* el póster de un relacionado: disco → memoria de sesión acotada a 120 PIL (por tamaño + URL) → red. **Solo desde un hilo** |
| 🆕 `library_status(anime_record)` | `:368-382` | *(0.5.0)* el estado que enseña un sello: el excluyente, o Favorito si no hay. Es la regla de **todos** los sellos: desde el 2026-10-29 (C13) también la usa «Buscar», que tenía su copia |
| 🆕 `open_saved_anime(main_window, anime_id, focus_episode=None, force_ascending=False, history=None)` | `:384-` | **punto de entrada único de las 4 vistas de estado** y, desde la 0.5.0, de abrir un relacionado guardado. Elige el proveedor con `provider_for_saved_anime()`, re-resuelve por título si hay desviación, y saca la petición del hilo de Tkinter. 🆕 Los dos últimos parámetros (2026-09-01) dejan la ficha abierta **por un episodio** ([03 §12](03-flujos-de-ejecucion.md)); solo los usan «Viendo» y «Pendientes» |

### 🆕 El reproductor acoplado *(2026-09-24 a 2026-10-20)*

Bloque «Reproductor acoplado» (`:1916` en adelante) más tres piezas anteriores que el plan tocó.
Comportamiento en [03 §8 y §13](03-flujos-de-ejecucion.md) y [06 §12](06-gui-y-vistas.md).

| Método | Línea | Nota |
|---|---|---|
| `__toggle_servers_frame(ep, scroll_into_view=False)` | `:1739` | **Ya no sale a la red en el hilo de Tk**: abre el hueco y lanza `_fetch` |
| `__open_servers_frame(ep)` / `__fetch_servers(ep, provider_id)` / `__show_servers(…)` | `:1771`, `:1800`, `:1821` | Hueco con «Buscando servidores…» y número de despliegue / petición con `strict=True` (**solo desde un hilo**) / pintado, que descarta respuestas viejas |
| `__server_url_map(servers)` | `:1894` | Numera los repetidos: «Desu», «Desu 2» ([regla R14](10-invariantes-y-trampas.md)) |
| `__server_text(label, url)` | `:1912` | Añade ↗ si `registry.has_resolver()` dice que no |
| `__play_video(ep, servers, label)` | `:1933` | Monta el panel si hace falta (`__open_player`), enseña «Cargando» y resuelve en un hilo. **Si el panel no se puede montar, `webbrowser.open()`** |
| `__load_player_library(request, title, subtitle)` / `__show_episode_loading(…)` | — | 🆕 2026-10-30. Desde el hilo de `__play_video` y de `__play_episode`: `load_mpv()` y, al acabar, de «Cargando las librerías del reproductor» a la tarjeta del episodio, si la petición sigue siendo la última ([regla R24](10-invariantes-y-trampas.md)) |
| `__on_media_resolved(request, source)` | `:1973` | `None` → navegador; si no, `VideoPlayer.play()` |
| `__play_adjacent(step)` / `__play_episode(ep)` / `__on_episode_resolved(…)` | `:1982`, `:1990`, `:2051` | Anterior / siguiente: una sola petición de servidores para la fila y para el reproductor; prefiere el mismo servidor |
| `__adjacent_episode(id, step)` | `:2089` | Por **número**, entre **todos** los episodios del proveedor, no los 25 pintados |
| `__on_player_ended()` / `__mark_finished_episode(id)` | `:2106`, `:2128` | Tarjeta de fin y marcado como visto: **solo si hay fila**, con la identidad de persistencia |
| `__on_player_error(reason)` / `__fall_back_to_browser()` | `:2147`, `:2151` | Navegador + tarjeta con «Ver aquí con X» si queda otro servidor sin intentar |
| `__open_player()` / `close_player()` / `relayout_player()` | `:2190`, `:2218`, `:2234` | Los dos últimos son el contrato que el hub espera de un dueño |
| `__set_player_fullscreen(bool)` | `:2238` | Esconde la columna, estira el vídeo y delega en el hub y en `VideoPlayer` |
| `__build_player_info()` / `__refresh_player_info()` / `__build_player_servers()` / `__refresh_player_navigation()` | `:2260`, `:2375`, `:2387`, `:2343` | La columna de 330 px |

**Estado nuevo** (todo privado): `__servers_requests`, `__servers_states`, `__servers_request_seq`
(despliegues); `__player`, `__player_info`, `__playing_episode`, `__playing_servers`,
`__playing_label`, `__playing_status`, `__play_request_seq`, `__failed_servers` (reproductor).
Constantes: `PLAYER_STATUS_LABELS` (`:142`) y las medidas `PLAYER_BLOCK_GAP` / `PLAYER_CHIP_H` /
`PLAYER_CHIP_GAP` / `PLAYER_NEXT_H`.

### `EpisodeRow` — la fila de la lista de episodios

📖 `anime_window.py:311-469`. Un `CTkFrame` con cinco hijos: las etiquetas del número y del estado, el
interruptor «Visto», el separador de 1 px (con `place`, para no gastar una fila de rejilla) y —por
CustomTkinter— su propio `_canvas` interno.

| Miembro | Línea | Nota |
|---|---|---|
| 🆕 `__hovered` *(atributo de **clase**)* | `:280` | la fila resaltada ahora mismo. La que se enciende apaga a la anterior: **nunca hay dos** |
| `set_watched(watched)` | `:344-358` | mueve el interruptor **sin** disparar su `command` (`select()`/`deselect()` no lo llaman) |
| `set_expanded(expanded)` | `:363-370` | resalta la fila mientras sus servidores están desplegados. 🆕 Al **plegar**, vuelve al color de hover si el puntero sigue encima, no a transparente |
| 🆕 `__bind_interactions()` | `:401-409` | **dos bucles**: el hover a los **cinco** hijos, el clic solo a la fila y a las dos etiquetas |
| `__handle_enter` / `__handle_leave` / 🆕 `__release_hover` | `:395-416` | encender, apagar comprobando el puntero, y apagar sin preguntar |
| `__pointer_inside()` | `:418-424` | `winfo_pointerxy()` contra el rectángulo real de la fila |

🔴 **El interruptor y el separador reciben `<Enter>` / `<Leave>` pero no `<Button-1>`.** Sin el hover
quedaban como salidas mudas de las que no llega ningún `<Leave>` ([regla R8](10-invariantes-y-trampas.md));
con el clic, marcar un episodio abriría sus servidores. Si añades un hijo, va al **primer** bucle.

**v0.1 → v0.2 el 2026-07-30**: la clase maneja **dos identidades del mismo anime**
(**[trampa 13](10-invariantes-y-trampas.md)**, [13 D5](13-selector-de-proveedor.md)).
**v0.2 → v0.3 el 2026-08-06**: se retira el desplegable de proveedor de la ficha; queda una etiqueta.
**v0.5 → v0.6 el 2026-08-16**: la identidad de persistencia sale de la **fila guardada**, no del
`AnimeInfo` de apertura; y la ficha gana la migración de proveedor y el aviso de duplicado.

| Atributo | Qué es |
|---|---|
| `anime_info` | identidad de **visualización**: la del proveedor que sirvió la ficha |
| `provider_id` | quién sirvió lo que se está viendo; es lo que muestra la etiqueta y lo que se pasa con `strict=True` a `get_anime_episode_servers` |
| `persistence_anime_id`, `persistence_poster_url`, 🆕 `persistence_provider_id` | identidad de **persistencia**: la de la fila guardada. **No cambia mientras la ficha está en pantalla** |
| 🆕 `__is_saved`, `__saved_provider_id` | si hay fila en `ANIMES` y de quién es. Son datos **distintos**: una fila anterior a la columna está guardada y no declara proveedor |

| Método | Línea | Nota |
|---|---|---|
| `__init__(main_window, anime_info, provider_id=None, anime_record=None)` | `:232-295` | **contrato**: `anime_info=None` → `ValueError`. 🆕 `anime_record` es de donde sale la identidad de persistencia cuando los slugs difieren |
| `__with_episodes(anime_info)` *(static)* | `:297-307` | normaliza `episodes=None` sobre una **copia** |
| `__persistence_anime_info()` | `:309-321` | copia de la ficha con `id`/`poster`/`provider_id` de persistencia. **Lo que hay que pasar a la BD y a los helpers de póster** |
| `display_anime_info()` | `:323-326` | punto de entrada |
| `__load_anime_status()` | `:328-356` | estados + episodios vistos. 🆕 **autorrellena `provider_id`** si la fila lo tenía a `NULL` (`:341-345`) |
| `__display_anime_info()` | `:358-429` | póster + título + sinopsis + géneros. Filas **1-3** (la 0 es la del proveedor) |
| `__show_provider_label()` | `:434-511` | bloque **no interactivo** de hasta 3 líneas, `row=0, column=1, columnspan=3`. Detalle en [06 §4](06-gui-y-vistas.md) |
| 🆕 `__has_split_identity()` | `:513-526` | si la fila guardada y lo que se ve no son la misma cosa |
| 🆕 `__repair_target_provider_id()` | `:528-554` | a qué proveedor se ofrece migrar, o `None` |
| 🆕 `__repair_to_target_provider()` | `:556-600` | el `command` del botón. Si el destino ya sirve la ficha, 0 peticiones; si no, hilo + cursor `watch` |
| 🆕 `__confirm_and_migrate(anime_info, target)` | `:602-683` | diálogo enumerando cambios y episodios conservados → `migrate_anime_identity` + pósters, en hilo. Al terminar **reconstruye la ficha entera** en vez de mutar atributos que el resto de la clase da por inmutables |
| 🆕 `__move_posters(...)` | `:685-709` | renombra el póster en cada categoría activa, o lo baja. Un fallo aquí **no revierte** la migración: el peor caso es un recuadro gris |
| `__show_anime_status()` / `__display_anime_status()` | `:711-770` | los 4 botones de estado, fila **4** |
| 🆕 `__confirm_save(status)` | `:779-828` | guarda de duplicado antes de los 4 `add_to_*` |
| `add_to_*` / `remove_from_*` | `:830-903` | BD + póster + refresco. **Siempre con la identidad de persistencia** |
| `__display_episodes(episodes_to_show=None)` | `:915-981` | **`[:25]`**; frame en la fila **5** |
| `__toggle_sort_order` | `:1004-1014` | ordena `anime_info.episodes` **in place** |
| `__search_episodes` | `:1016-1030` | filtra por número exacto |
| `__previous_episode` / `__next_episode` | `:1032-1050` | |
| `__toggle_episode_switch(episode_id)` | `:1052-1105` | marcado **acumulativo**; desmarcado unitario. Sin ningún estado (sin fila o los cuatro a 0), `add_to_watching()` antes de marcar (2026-11-08, [03 §4](03-flujos-de-ejecucion.md)) |
| `__toggle_servers_frame(...)` | `:1802-1871` | `provider_id=self.provider_id, strict=True`. ⚠️ **HTTP en el hilo de Tkinter** ([07 C5](07-concurrencia-e-hilos.md)) |
| 🆕 `__focus_on_episode()` | `:1610-1656` | deja la ficha abierta **por el episodio** con el que se entró. Se dispara con `after(FOCUS_DELAY_MS)` tras pintar; **consume** `__focus_episode`. Si el episodio cae fuera de los 25, lo enseña solo con sus botones de navegación y escribe el número en «Ir al episodio…» |
| 🆕 `__scroll_to_episode(episode_id)` | `:1658-1695` | desplaza el `content_frame` **solo si la fila y sus servidores no caben** en lo que se ve. 🔴 Usa `content_frame._parent_canvas`: `CTkScrollableFrame` no expone el desplazamiento en customtkinter 5.2.2 |
| `__toggle_servers_frame` | ⚠️ **HTTP en el hilo de UI**. Pide los servidores con `provider_id=self.provider_id, strict=True`; si no hay, lo dice y sugiere cambiar de proveedor |
| `__play_video(url)` | `webbrowser.open` |

> Las citas `fichero:línea` de este módulo se han retirado: la tarea del selector desplazó ~150 líneas
> y mantenerlas a mano es la vía rápida a documentación falsa (ver la nota de mantenimiento en
> [README](README.md)).

---

## Las 5 vistas «de estado» + buscador

`recentAnimes.py`, `favouriteAnimes.py`, `finishedAnimes.py`, `watchingAnimes.py`,
`pendingAnimes.py` y `searchAnimes.py`. Patrón común y diferencias en
[06 §3](06-gui-y-vistas.md).

| Fichero | Clase | Carpeta de pósters | `AnimeStatus` |
|---|---|---|---|
| `recentAnimes.py` | `RecentAnimeButton` | `recent_animes` | — |
| `favouriteAnimes.py` | `FavouritesButton` | `favourite` | `FAVOURITE` |
| `finishedAnimes.py` | `FinishedAnimeButton` | `finished` | `FINISHED` |
| `watchingAnimes.py` | `WatchingAnimeButton` | `watching` | `WATCHING` |
| `pendingAnimes.py` | `PendingAnimeButton` | `pending` | `PENDING` |
| `searchAnimes.py` | `SearchButton` + `AnimeSearch` | `search` | — |

🆕 **Ya no hay una «única» que cargue la ficha en hilo secundario**: desde el 2026-08-16 lo hacen las
seis. `recentAnimes.py` sigue siendo la única con `show_frame()` que revela la sidebar (`:31`).

| Vista | Cómo abre la ficha | Buscador |
|---|---|---|
| `recentAnimes.py` | hilo propio (`:205-232`) → `after(0,…)`; pide al proveedor que trajo la portada | — |
| las **4 de estado** | 🆕 `open_saved_anime()` (`anime_window.py:384`) | 🆕 `SavedAnimeSearch`: local + web |
| `searchAnimes.py` | 🆕 hilo propio (`:363-382`) → `after(0,…)`; **arrastra el `provider_id`** del resultado, porque su `id` es el slug de ESE sitio | propio, contra el proveedor |

`searchAnimes.py` añade `AnimeSearch` (`:24-31`, `dataclasses.dataclass` de la stdlib), paginación
(`:273-330`) y un frame de carga con GIF (`:171-216`).

🆕 **`recentAnimes.py`, `watchingAnimes.py` y `pendingAnimes.py` refrescan sus datos guardados a
través de `EpisodeRefresher`** (2026-10-27; antes solo la portada, con su propio
`__refresh_resume_episodes()`, ya retirado): piden `refresh(..., urgent=True)` al entrar y se
suscriben en su `__init__` para repintar en el sitio la fila que cambie. La escritura en `ANIMES` la
hace el servicio, nunca la vista ([03 §11](03-flujos-de-ejecucion.md), [regla R9](10-invariantes-y-trampas.md)).

🆕 **Desde el 2026-10-28 (B13) las seis construyen en su página, no en `content_frame`**: leen lo de
siempre, calculan su firma (`saved_rows_signature()` en las de biblioteca) y llaman a
`main_window.show_view(self, firma)`; si devuelve `None`, la página conservada ya está a la vista y
no se construye nada. Versiones: `recentAnimes` 0.8, `favouriteAnimes` 0.6, `finishedAnimes` 0.6,
`watchingAnimes` 0.8, `pendingAnimes` 0.10, `searchAnimes` 0.5 (su estado vacío cuelga de la página).
Flujo y firmas en [03 §18](03-flujos-de-ejecucion.md).

> ⚠️ **Las 4 vistas de estado ya no son intercambiables con las otras dos** en lo que toca al clic y
> al buscador. Al copiar código de una a otra, mira primero cuál de los dos grupos es: las de estado
> trabajan con `AnimeRecord` (la biblioteca), las otras con `AnimeInfo` (el catálogo).

---

## ~~`src/gui/sidebarButtons/watchingAnimes/__init__.py` — código muerto~~ ✅ **Eliminado (2026-08-07, `e6d1a73`)**

Contenía un stub de 2 líneas, `class WatchingAnimeButton: pass`, que ensombrecía a la clase real.
`main_window.py:25` importa desde `gui.sidebarButtons.watchingAnimes.watchingAnimes`, así que nunca
llegó a usarse; pero un `from gui.sidebarButtons.watchingAnimes import WatchingAnimeButton` habría
importado el stub y roto en tiempo de ejecución sin ningún error de importación.

✅ Hoy el fichero está vacío, como los otros 17.
