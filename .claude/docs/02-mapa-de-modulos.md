# 02 — Mapa de módulos

| | |
|---|---|
| **Fecha** | 2026-12-26 · rama `release/0.8.2` |
| **Última revisión** | 2026-12-26 (animaciones): `animation.py` y `cover_motion.py`, que faltan en el total de líneas. 2026-12-26 (**0.8.2**): los cinco módulos nuevos de `components/` y el total; las líneas de cada módulo son de la 0.8.1. 2026-12-25 (**0.8.1**): inventario recontado y lo nuevo de `MainWindow`, `utils.py` y `covers.py`. 2026-12-25 (**0.8.0**): inventario recontado, con `genre_rules.py`, `identity_rules.py` y `genre_offers.py`. 2026-12-25 (**0.7.0**): inventario recontado, seis módulos nuevos y el arranque de `main_window.py`. 2026-12-24 (**versión 0.6.0, el manga**): inventario rehecho de cero (43 → **101** módulos), proveedores de anime en `APIs/anime/`, fichas nuevas de `provider_base.py`, `media_source.py`, `library_item.py`, `anime_source.py`, `media_mode.py`, `provider_queue.py`, `sheet_history.py` y de los componentes de la ficha. Las citas `:línea` se han reubicado comparando el contenido; donde no se pudo, se ha quitado el número. **La ficha de cada módulo de manga está en [14](14-manga.md)** |
| **Cubre** | los **141** ficheros `.py` de `src/`: `app.py`, **110** módulos y **30** `__init__.py`, todos vacíos |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.
Todas las líneas citadas corresponden al **árbol de trabajo actual**, no al último commit.

---

## Inventario

| Ruta | Líneas | Capa |
|---|---:|---|
| `src/app.py` | 17 | arranque |
| `src/APIs/common/animeProviderMgr.py` | 353 | dominio |
| `src/APIs/common/manga_models.py` | 243 | dominio |
| `src/APIs/common/manga_provider_mgr.py` | 342 | dominio |
| `src/APIs/common/manga_rules.py` | 307 | dominio |
| `src/APIs/common/models.py` | 183 | dominio |
| `src/APIs/common/provider_base.py` | 271 | dominio |
| `src/APIs/anime/animeav1/animeav1.py` | 559 | infraestructura · anime |
| `src/APIs/anime/animeflv/animeflv.py` | 246 | infraestructura · anime |
| `src/APIs/anime/jkanime/jkanime.py` | 690 | infraestructura · anime |
| `src/APIs/manga/animebbg/animebbg.py` | 298 | infraestructura · manga |
| `src/APIs/manga/heavenmanga/heavenmanga.py` | 227 | infraestructura · manga |
| `src/APIs/manga/inmanga/inmanga.py` | 123 | infraestructura · manga |
| `src/APIs/manga/leercapitulo/leercapitulo.py` | 435 | infraestructura · manga |
| `src/APIs/manga/mangadex/mangadex.py` | 377 | infraestructura · manga |
| `src/APIs/manga/manhwaweb/manhwaweb.py` | 264 | infraestructura · manga |
| `src/APIs/metadata/adult_rules.py` 🆕 | 71 | infraestructura · filtro +18 |
| `src/APIs/metadata/anilist.py` | 306 | infraestructura · puente |
| `src/APIs/metadata/bridge_rules.py` | 151 | infraestructura · puente |
| `src/APIs/metadata/genre_rules.py` | 150 | infraestructura · AniList |
| `src/APIs/metadata/identity_rules.py` | 51 | infraestructura · AniList |
| `src/APIs/resolvers/base.py` | 67 | resolución |
| `src/APIs/resolvers/jkplayer.py` | 115 | resolución |
| `src/APIs/resolvers/mp4upload.py` | 63 | resolución |
| `src/APIs/resolvers/registry.py` | 63 | resolución |
| `src/APIs/resolvers/zilla.py` | 54 | resolución |
| `src/dataPersistence/animesPersistence.py` | 723 | dominio/datos |
| `src/dataPersistence/chapter_set.py` | 192 | dominio/datos |
| `src/dataPersistence/library_status.py` | 19 | dominio/datos |
| `src/dataPersistence/manga_records.py` | 660 | dominio/datos |
| `src/dataPersistence/mangasPersistence.py` | 809 | dominio/datos |
| `src/dataPersistence/userPersistence.py` | 505 | dominio/datos |
| `src/utils/buttons/utilsButtons.py` | 128 | infraestructura |
| `src/utils/covers.py` | 208 | infraestructura |
| `src/utils/db/sqlite.py` | 520 | infraestructura |
| `src/utils/http_session.py` | 34 | infraestructura |
| `src/utils/site_client.py` | 120 | infraestructura |
| `src/utils/threads.py` | 46 | infraestructura |
| `src/utils/utils.py` | 309 | infraestructura |
| `src/gui/theme.py` | 469 | GUI · tokens |
| `src/gui/components/anime_row.py` | 437 | GUI · componente |
| `src/gui/components/blurred_popup.py` | 238 | GUI · componente |
| `src/gui/components/canvas_board.py` 🆕 | 222 | GUI · componente |
| `src/gui/components/chapter_end.py` | 151 | GUI · componente |
| `src/gui/components/chapter_list.py` | 707 | GUI · componente |
| `src/gui/components/continue_panel.py` | 199 | GUI · componente |
| `src/gui/components/counterpart_panel.py` | 325 | GUI · componente |
| `src/gui/components/empty_state.py` | 200 | GUI · componente |
| `src/gui/components/franchise_cards.py` | 607 | GUI · componente |
| `src/gui/components/genre_chips.py` | 483 | GUI · componente |
| `src/gui/components/manga_reader.py` | 1 319 | GUI · componente |
| `src/gui/components/media_icons.py` | 268 | GUI · componente |
| `src/gui/components/notice_card.py` | 53 | GUI · componente |
| `src/gui/components/order_menu.py` | 53 | GUI · componente |
| `src/gui/components/page_pipeline.py` | 601 | GUI · componente |
| `src/gui/components/pager.py` | 265 | GUI · componente |
| `src/gui/components/pick_popup.py` | 174 | GUI · componente |
| `src/gui/components/poster_grid.py` | 440 | GUI · componente |
| `src/gui/components/rating_stars.py` | 206 | GUI · componente |
| `src/gui/components/reader_controls.py` | 459 | GUI · componente |
| `src/gui/components/reader_help.py` | 81 | GUI · componente |
| `src/gui/components/recommendations_tab.py` | 456 | GUI · componente |
| `src/gui/components/release_section.py` | 211 | GUI · componente |
| `src/gui/components/resume_card.py` | 197 | GUI · componente |
| `src/gui/components/seen_bar.py` | 74 | GUI · componente |
| `src/gui/components/sheet_flow.py` | 156 | GUI · componente |
| `src/gui/components/sheet_header.py` | 129 | GUI · componente |
| `src/gui/components/sheet_poster.py` | 59 | GUI · componente |
| `src/gui/components/sheet_text.py` | 281 | GUI · componente |
| `src/gui/components/side_panel.py` | 202 | GUI · componente |
| `src/gui/components/sidebar.py` | 651 | GUI · componente |
| `src/gui/components/start_boards.py` 🆕 | 333 | GUI · componente |
| `src/gui/components/status_buttons.py` | 387 | GUI · componente |
| `src/gui/components/status_pill.py` | 234 | GUI · componente |
| `src/gui/components/tab_bar.py` | 243 | GUI · componente |
| `src/gui/components/video_player.py` | 1 315 | GUI · componente |
| `src/gui/components/view_header.py` | 80 | GUI · componente |
| `src/gui/manga/adult_filter.py` 🆕 | 268 | GUI · manga |
| `src/gui/manga/bridge_sides.py` | 556 | GUI · manga |
| `src/gui/manga/chapter_refresher.py` | 256 | GUI · manga |
| `src/gui/manga/manga_catalog.py` | 537 | GUI · manga |
| `src/gui/manga/manga_home.py` | 330 | GUI · manga |
| `src/gui/manga/manga_hub.py` | 408 | GUI · manga |
| `src/gui/manga/manga_source.py` | 619 | GUI · manga |
| `src/gui/manga/manga_texts.py` | 200 | GUI · manga |
| `src/gui/manga/manga_window.py` | 941 | GUI · manga |
| `src/gui/manga/media_bridge.py` | 529 | GUI · manga |
| `src/gui/manga/reader_host.py` | 838 | GUI · manga |
| `src/gui/manga/reading.py` | 144 | GUI · manga |
| `src/gui/manga/site_list.py` | 72 | GUI · manga |
| `src/gui/manga/work.py` | 692 | GUI · manga |
| `src/gui/manga/work_index.py` | 93 | GUI · manga |
| `src/gui/sidebarButtons/favouriteAnimes/favouriteAnimes.py` | 315 | GUI · vista |
| `src/gui/sidebarButtons/finishedAnimes/finishedAnimes.py` | 233 | GUI · vista |
| `src/gui/sidebarButtons/pendingAnimes/pendingAnimes.py` | 280 | GUI · vista |
| `src/gui/sidebarButtons/recentAnimes/recentAnimes.py` | 151 | GUI · vista |
| `src/gui/sidebarButtons/searchAnimes/searchAnimes.py` | 431 | GUI · vista |
| `src/gui/sidebarButtons/watchingAnimes/watchingAnimes.py` | 277 | GUI · vista |
| `src/gui/anime_source.py` | 641 | GUI |
| `src/gui/anime_window.py` | 2 952 | GUI |
| `src/gui/episode_news.py` 🆕 | 75 | GUI |
| `src/gui/episode_refresher.py` | 131 | GUI |
| `src/gui/franchise_service.py` | 454 | GUI |
| `src/gui/genre_offers.py` | 48 | GUI |
| `src/gui/library_item.py` | 175 | GUI |
| `src/gui/main_window.py` | 1 221 | GUI |
| `src/gui/media_mode.py` | 121 | GUI |
| `src/gui/media_source.py` | 314 | GUI |
| `src/gui/provider_queue.py` | 168 | GUI |
| `src/gui/start_view.py` 🆕 | 334 | GUI |
| `src/gui/sheet_history.py` | 64 | GUI |

**39 184 líneas** en `app.py` y **115 módulos** (más 30 `__init__.py`, ✅ **todos vacíos**). ✅ Contado el 2026-12-26 en
`release/0.8.2`, línea a línea y sin contar los `__init__.py`. En la 0.8.1 eran 38 132 en 110, en la 0.8.0 eran 38 071 en 110, en la 0.7.0 eran 37 364 en 107, en la 0.6.0 eran 35 706 en 101, y en la 0.5.0, 16 995 en 43.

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

**Responsabilidad**: única fuente de verdad de los tipos de dominio.

| Símbolo | Línea | Detalle |
|---|---|---|
| 🆕 `AnimeProviderId(Enum)` | `:16-24` | **3 miembros**. Valor = id corto y **estable**: es lo que se persiste |
| 🆕 `ProviderInfo` | `:33-44` | `frozen`. `id: AnimeProviderId`, `name: str`, `base_url: str`, 🆕 `short_name: str` (2026-10-28, sin default) |
| `AnimeGenreFilter(Enum)` | `:47-92` | **40 miembros**. Valor = slug (`ACCIÓN = "accion"`) |
| `AnimeOrderFilter(Enum)` | `:95-98` | `POR_DEFECTO="default"`, `ALFABÉTICAMENTE="title"`, `CALIFICACIÓN="rating"` y, para «Te puede interesar», `POPULARIDAD="popularity"` y `RECIENTES="recent"` |
| 🆕 `AnimeFormat(Enum)` | `:101-110` | `SERIES`, `MOVIE`, `OVA`, `SPECIAL`, `ONA` (2026-10-28) |
| 🆕 `AnimeRelationType(Enum)` | `:113-122` | `PREQUEL`, `SEQUEL`, `ALTERNATIVE`, `OTHER` — **solo cuatro**, a propósito |
| 🆕 `RelatedAnime` | `:126-136` | `id`, `title`, `relation` + `format=None`, `year=None`, `poster=None` |
| `ServerInfo` | `:140-142` | `server: str`, `url: str` |
| `EpisodeInfo` | `:146-148` | `id: Union[str,int]`, `anime: str` |
| `AnimeInfo` | `:152-173` | `id`, `title`, `poster` + `synopsis=None`, `genres=None`, `episodes=None`, `provider_id=None`, 🆕 `format=None`, `related=None` (`[]` = no tiene · `None` = no se sabe) |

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

## `src/APIs/common/provider_base.py` 🆕 *(2026-12-23)*

**Responsabilidad**: lo que comparten los proveedores de los dos medios.

| Símbolo | Nota |
|---|---|
| `ProviderBase` | la identidad: `PROVIDER_ID`, `PROVIDER_NAME`, `PROVIDER_SHORT_NAME`, `BASE_URL`, `provider_info()` e `is_available()`. `__init_subclass__` los exige al importar ([trampa 8](10-invariantes-y-trampas.md)). `ID_ENUM` dice de qué enum tiene que ser el id |
| `ProviderRegistry` | registro, orden, predeterminado y búsqueda por nombre. De él heredan `AnimeProviderManager` y `MangaProviderManager` |
| `ProviderRegistry.normalize_title()` · `title_numbers()` · `title_similarity()` | la comparación de títulos entre sitios ([regla R19](10-invariantes-y-trampas.md)). 🔴 No vale entre un anime y su manga |
| `UnknownProviderError` | se lanza al pedir uno sin registrar |

Los demás de manga en `APIs/common/` —`manga_models.py`, `manga_rules.py`, `manga_provider_mgr.py`—, en [14 §1.1](14-manga.md).

---

## `src/APIs/common/animeProviderMgr.py`

**Responsabilidad**: contrato `AnimeProvider` (ABC) y fallback (`AnimeProviderManager`). La identidad, el registro y la
comparación de títulos están desde el 2026-12-23 en `provider_base.py`, y se siguen llamando igual desde aquí: es herencia.

Versión **0.7** (2026-10-28).

### `AnimeProvider` (`:19-123`)

| Miembro | Línea |
|---|---|
| `PROVIDER_ID` / `PROVIDER_NAME` / 🆕 `PROVIDER_SHORT_NAME` / `BASE_URL` | `PROVIDER_ID` es un `AnimeProviderId`; las siglas, desde el 2026-10-28 |
| 🆕 `RELATIONS_CARRY_FORMAT = False` | `:31` — **opcional**: `True` si los relacionados de su ficha traen formato (JKAnime) |
| `__init_subclass__` | valida los **4** atributos **y** que `PROVIDER_ID` sea del enum |
| `provider_info() -> ProviderInfo` *(classmethod)* | **ya implementado**; no lo sobrescribas |
| `search_animes_by_genres_and_order(genres, order=None, page=None) -> (List[AnimeInfo], int)` | `:34-44` |
| `search_animes_by_query(query=None, page=None) -> (List[AnimeInfo], int)` | `:46-54` |
| `get_anime_episode_servers(anime_id, episode_id) -> List[ServerInfo]` | `:56-64` |
| `get_recent_animes() -> List[AnimeInfo]` | `:66-72` |
| `get_anime_info(anime_id) -> AnimeInfo` | `:74-80` |
| 🆕 `get_anime_relations(anime_id) -> Optional[AnimeInfo]` | `:82-92` — **no abstracto**: por defecto `get_anime_info`; JKAnime lo sobrescribe sin el POST |
| 🆕 `genre_filters(genres) -> List[AnimeGenreFilter]` | `:94-112` — **no abstracto, sin red**; descarta lo que no traduce con un aviso por sesión (`_WARNED_GENRES`, `:16`) |
| 🆕 `can_combine(genres) -> bool` | **no abstracto, sin red**: si el sitio busca lo que cumple todos a la vez. Por defecto, de uno en uno; JKAnime cruza un género y una demografía; AnimeAV1 niega además los que no tiene |
| 🆕 `_genre_from_slug(slug)` | `:114-123` — el gancho que sobrescribe un sitio con slugs propios |
| `is_available(timeout=5.0) -> bool` | `GET BASE_URL` |

> ✅ **Trampa**: la comprobación es `if ABC not in cls.__bases__`, en `ProviderBase`. Una clase base intermedia tiene que
> **listar `ABC` entre sus bases**; si no, tiene que definir los 4 atributos o `NotImplementedError` salta **al importar**.

### `AnimeProviderManager` (`:126-336`)

Anclas de esta tabla y de la siguiente reubicadas contra el código el 2026-10-28.

| Método | Línea | Nota |
|---|---|---|
| `register(provider, default=False)` | `:268` | el primero registrado queda por defecto aunque no lo pidas |
| `unregister(provider_id)` | — | si era el default, pasa al siguiente registrado |
| `set_default` / `get_default_provider_id` | — | `set_default` lanza `UnknownProviderError` |
| `get(provider_id=None)` | — | lanza `UnknownProviderError` |
| `list_providers()` / `list_available_providers()` | — | la segunda hace **una petición HTTP por proveedor** |
| `_ordered_providers(provider_id=None)` | — | preferido primero, resto por orden de registro |
| 🆕 `__stamp_provider(result, provider_id)` | `:139-154` | sella quién respondió en cada `AnimeInfo` del resultado |
| `__is_empty_result(result)` | `:156-164` | `None`, `[]`, o `([], …)` cuentan como vacío |
| `call_with_fallback(...) -> (Any, Optional[AnimeProviderId])` | `:166-209` | devuelve `(None, None)` si todos fallan |
| wrappers `get_recent_animes`, `get_anime_info`, `search_animes_by_query`, `search_animes_by_genres_and_order`, `get_anime_episode_servers` | `:211-283` | mismos nombres que el contrato + `provider_id=`, `strict=` |
| 🆕 `get_anime_relations(anime_id, provider_id)` | `:230-245` | **siempre `strict=True`**, sin parámetro `strict`; valida que el proveedor esté registrado (trampa 10). Lo usa `FranchiseService` |
| 🆕 `genre_filters(genres, provider_id)` | `:261-272` | sin red; `[]` si el proveedor no está registrado. Lo usa «Te puede interesar» |
| `AnimeProviderManagerSingleton` | `:339-345` | |

**Añadidos el 2026-07-30** ([13](13-selector-de-proveedor.md)) — v0.1 → v0.2, **revisados el
2026-08-16** (v0.3): todo lo que era `str` ahora es `AnimeProviderId`.

| Método | Línea | Nota |
|---|---|---|
| `get_provider_name(provider_id)` | — | nombre legible. 🆕 **tolera `None`** → `"desconocido"`; si el id no está registrado devuelve su `.value` |
| 🆕 `get_provider_info(provider_id) -> ProviderInfo\|None` | — | ficha de un proveedor registrado |
| 🆕 `list_providers_info() -> List[ProviderInfo]` | — | **única** fuente del contenido de los desplegables de la GUI, en orden de registro. Sustituye a `get_provider_names()` |
| 🆕 `get_provider_info_by_name(nombre)` | — | vuelta atrás: los widgets muestran nombre, el código usa enums. Sustituye a `get_provider_id_by_name()` |
| `get_anime_info_with_provider(...)` | `:222-228` | expone el `provider_id` que `call_with_fallback` ya devolvía y los wrappers tiraban |
| `normalize_title(title)` *(static)* | — | minúsculas, sin tildes, resto a espacios |
| 🆕 `title_numbers(title)` *(class)* | — | los números del título, ordenados: dígitos de cada palabra («2nd» → 2) y romanos II-IX de `ROMAN_NUMERALS` (sin «i» ni «x») |
| 🆕 `title_similarity(a, b)` *(class)* | — | **el** parecido para decidir identidad: 1.0 si son iguales normalizados, **0.0 si sus números difieren**, si no `SequenceMatcher`. La usan `resolve_anime_in_provider()`, `find_saved_duplicate()` y `match_animes_from_search()` ([regla R19](10-invariantes-y-trampas.md), v0.4, 2026-10-26) |
| `resolve_anime_in_provider(anime_info, provider_id, threshold=None)` | `:284-337` | localiza el mismo anime en otro proveedor por título. **2 peticiones HTTP** → solo desde hilo secundario. Devuelve `None` antes que un falso positivo. ✅ **Vuelve a tener llamantes** desde el 2026-08-16: `open_saved_anime()` y el botón «Actualizar a …» |
| `TITLE_MATCH_THRESHOLD = 0.75` | `:136` | ✅ **calibrado el 2026-08-16** contra los 3 sitios reales; no ha necesitado moverse. ⚠️ Con las temporadas sí fallaba —«X» / «X 2nd Season» da 0.80—: lo separa `title_similarity()`, no el umbral |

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

🆕 *(0.6.0)* Las del manga y las comunes a los dos medios: `last_media_mode`, `default_manga_provider`, los dos órdenes
de manga, `reader_mode`, `reader_width`, `last_opened_media` y `returned_manga` ([13 §4](13-selector-de-proveedor.md)).
`push_last_watched_id()` escribe también `last_opened_media`, en la misma transacción.

**Dependencias**: `utils.db.sqlite` (`ServiceDB`, `TableSchema`), `utils.utils.get_resource_path`.
**No** importa nada de `APIs/` ni de `gui/`.

**Efectos**: crea `resources/DB/DB_user.db` y, si el esquema cambiara, una copia en
`resources/DB/backups/`. `print` de diagnóstico.

⚠️ **Nunca lanza**: si la BD no es accesible, `available` queda a `False` y todo degrada a los valores
por defecto. Una preferencia perdida no puede impedir arrancar la aplicación.

---

## `src/APIs/anime/animeav1/animeav1.py` — proveedor **por defecto**

**Responsabilidad**: scraping de `animeav1.com` (SvelteKit). **v0.3** desde el 2026-07-30 (`94b497e`).
**Constantes**: `BASE_URL`, `CATALOG_URL=/catalogo`, `MEDIA_URL=/media`,
`_SVELTE_PAYLOAD_MARKER = "kit.start(app, element, {"`.

**Helper de módulo**: `_fetch(url, **kwargs) -> Response`. **Único punto del módulo que sale
a la red** —con `thread_session().get` desde el 2026-10-27 (v0.6, B16); antes `requests.get`—, con
`timeout=10` por defecto; fuerza UTF-8 cuando el sitio no declara charset. Los 5 métodos de red pasan
por él — saltárselo reintroduce el mojibake ([05 §7](05-proveedores-y-scraping.md), regla R3).

| Método público | Línea | Efecto de red |
|---|---|---|
| `search_animes_by_genres_and_order` | — | `GET /catalogo?genre=…&order=…&page=N` |
| `search_animes_by_query` | — | `GET /catalogo?search=…&page=N` |
| `get_anime_episode_servers` | — | `GET /media/{slug}/{n}`, timeout 10 |
| `get_recent_animes` | — | `GET /`, timeout 10 |
| `get_anime_info` | — | `GET /media/{slug}`, timeout 5, **3 intentos** con `sleep(1)` |

**Helpers privados**: `__extract_svelte_payload` · `__parse_anime_cards` ·
`__get_last_page` · `__extract_genres` · `__count_episodes_from_dom`.

**Salientes**: `APIs.common.*`. Desde el 2026-10-27 no importa nada de `utils/`: el *slug* sale con `str.removeprefix`.
✅ Verificado: los 5 métodos funcionan. Detalle del payload en [05 §2](05-proveedores-y-scraping.md).

🆕 **v0.7 (2026-10-28, relaciones y formato)** — anclas al día de lo nuevo; las de las tablas de
arriba van desplazadas:

| Pieza | Línea | Qué hace |
|---|---|---|
| `PROVIDER_SHORT_NAME = "AV1"` | clase | siglas ([05 §1](05-proveedores-y-scraping.md)) |
| `COVER_URL` | — | `https://cdn.animeav1.com/covers/{id}.jpg`, el póster de un relacionado |
| `_RELATION_CODES` / `_OTHER_RELATION_CODES` | — | `1`/`2`/`4` → precuela/secuela/alternativa; `6`/`7`/`8`/`10` → `OTHER` sin aviso |
| `_DOM_RELATION_LABELS` / `_FORMAT_CODES` | — | etiquetas del *fallback* y `category.malId` → `AnimeFormat` |
| `__extract_format(payload)` | — | formato del propio anime |
| `__extract_relations(payload)` | — | el array `relations`, entrada a entrada con regex independientes del orden |
| `__relation_from_code(code)` | — | código desconocido → `OTHER` con `print` |
| `__extract_relations_from_dom(soup)` | — | *fallback*: la sección «Relacionados» del DOM |
| `__extract_js_array(payload, key)` | — | recorta un array JS **contando corchetes y respetando cadenas** ([05 §3](05-proveedores-y-scraping.md)) |

`get_anime_info` rellena `format` y `related` (siempre lista, `[]` sin sección). `get_anime_relations`
es el de la clase base: la misma ficha, con sus 3 reintentos ([trampa 30](10-invariantes-y-trampas.md)).

---

## `src/APIs/anime/jkanime/jkanime.py` — segundo del fallback *(nuevo el 2026-08-06)*

**Responsabilidad**: scraping de `jkanime.net` (Laravel). **v0.1**.
**Constantes**: `BASE_URL` `:35`, `SEARCH_URL=/buscar` `:36`, `DIRECTORY_URL=/directorio` `:37`,
`EPISODES_AJAX_URL=/ajax/episodes` `:38`, `SEARCH_MAX_RESULTS=30` `:46`,
`_GENRE_TRANSLATIONS` `:49` (10 excepciones), `_ORDER_TRANSLATIONS` `:65`.

**Helper de módulo**: `_fetch(url, session=None, **kwargs)` `:95-111`. Añade el User-Agent de
navegador —sin él el sitio responde de forma inconsistente— y acepta una `Session` para las
llamadas que necesitan conservar cookies.

| Método público | Línea | Efecto de red |
|---|---|---|
| `search_animes_by_genres_and_order` | `:121-170` | `GET /directorio?genero=…&filtro=…&orden=…&p=N` |
| `search_animes_by_query` | `:172-202` | `GET /buscar/<query>` |
| `get_anime_episode_servers` | `:204-244` | `GET /<slug>/<n>` |
| `get_recent_animes` | `:246-289` | `GET /` |
| `get_anime_info` | `:291-345` | **2 peticiones**: `GET /<slug>` + `POST /ajax/episodes/<id>/` |

**Helpers privados**: `__translate_genre` `:373` · `__slug_from_url` `:386` ·
`__parse_anime_cards` `:401` · `__extract_directory_payload` `:437` · `__parse_directory_entry`
`__extract_genres` `:601` · `__get_episodes` `:613`. Singleton `:613-666`.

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
| `_GENRES_FROM_SLUG` | `:62` | la inversa de `_GENRE_TRANSLATIONS`, para `_genre_from_slug` (`:377-384`) |
| `_RELATION_LABELS` / `_OTHER_RELATION_LABELS` / `_FORMAT_LABELS` | `:75-92` | etiquetas normalizadas, sin tildes como las escribe el sitio |
| `get_anime_info` | `:291-307` | `__get_anime_page()` + el POST de episodios: **2 peticiones**, como antes |
| `get_anime_relations` | `:309-316` | solo `__get_anime_page()`: **1 petición**, sin `Session` ni POST |
| `__get_anime_page(anime_id, session=None)` | `:323-371` | descarga y parsea la ficha sin episodios; devuelve `(html, AnimeInfo)` |
| `__extract_format(soup)` | `:503-516` | el primer `li[rel='tipo']` |
| `__extract_relations(soup)` | `:542-568` | recorre los hermanos `h5`/`a` del `<h3>Temporadas y relacionados</h3>` ([05 §3b](05-proveedores-y-scraping.md)) |
| `__relation_from_label` / `__split_format` | `:571-599` | tipo por etiqueta; formato solo si el paréntesis es uno conocido ([05 §3b](05-proveedores-y-scraping.md)) |

El resto de anclas de las tablas de arriba van desplazadas ~+90 líneas.

---

## `src/APIs/anime/animeflv/animeflv.py` — fallback

**Responsabilidad**: scraping de `www3.animeflv.net` con selectores CSS clásicos.
**Constantes**: `BASE_URL` `:20`, `BROWSE_URL=/browse` `:21`, `ANIME_VIDEO_URL=/ver/` `:22`,
`ANIME_URL=/anime` `:23`.

| Método público | Línea | Estado ✅ 2026-07-28 |
|---|---|---|
| `search_animes_by_genres_and_order` | `:33-74` | OK (24 res., `last_page=79`) |
| `search_animes_by_query` | `:76-122` | OK (12 res. para «naruto») |
| `get_anime_episode_servers` | `:124-150` | **devuelve `[]`** — el marcador `var videos = {` ya no aparece |
| `get_recent_animes` | `:152-176` | OK (24 res.) |
| `get_anime_info` | `:178-234` | OK (1167 eps. para `one-piece-tv`) |

El usuario confirma que el sitio está **caído / en desuso**; no se invierte más
esfuerzo en diagnosticarlo.

🆕 **v0.5 (2026-10-28)**: solo `PROVIDER_SHORT_NAME = "FLV"`. Sin relaciones: su `related` queda en
`None` y la ficha no enseña la pestaña de temporadas.

> ✅ **Asimetría real de pósters**: `get_recent_animes` `:173` y `get_anime_info` `:195` **prefijan**
> `BASE_URL` al `src`; las dos búsquedas (`:71`, `:119`) **no**. Es correcto: en la portada el `src`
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
| `AnimeStatus(Enum)` | el **valor** es el nombre de la columna |
| `AnimeField(Enum)` | `:22-52` — `(columna, tipo SQLite)`, props `.column` / `.sql_type`. 🆕 `PROVIDER_ID` en **posición 2** |
| `AnimeRecord` | `:58-261` — 🆕 campo `provider_id: Optional[AnimeProviderId]` |
| `AnimeRecord.to_db_dict()` | `:91-114` — **invierte `episodes`** (`:93`), comprime `watched` (`:94`), 🆕 `provider_id` → `.value` o `None` (`:97`) |
| `AnimeRecord.from_db_dict()` | `:116-155` — **no** deshace la inversión |
| 🆕 `AnimeRecord._provider_id_from_db()` | `:179-196` — texto → enum; **degrada a `None`** ante un valor desconocido, sin lanzar |
| `AnimeRecord.from_anime_info()` | `:201-232` — 🆕 acepta `provider_id=`; si falta, toma el del `AnimeInfo` |
| `_episodes_to_ranges` / `_ranges_to_episodes` | `:252-258` / `:252-258` |
| `AnimesPersistence` | `:264-714` |
| `FIELDS` / `FIELD_TYPES` / `PRIMARY_KEY` | `:267-269` — derivados del enum |
| `SCHEMA: List[TableSchema]` | `:273-279` — **esquema declarado de la BD**; añadir una tabla = añadir un `TableSchema` |
| `start()` | `:288-300` — crea la BD si falta **y llama siempre a `validate_db_integrity()`** |
| `validate_db_integrity()` | `:302-316` — ✅ alinea la BD con `SCHEMA`; delega en `ServiceDB.validate_schema` |
| `get_anime_by_anime_id` | `:318-327` |
| 🆕 `get_all_animes()` | `:329-341` — **todas** las filas, incluidas las que no están en ninguna categoría. Para detectar duplicados |
| `get_watched_episodes` | `:343-348` |
| `get_favourite/watching/pending/finished_animes` | — |
| `get_anime_by_genre_and_order` | `:366-412` |
| `update_watched_episodes` | `:414-434` — **devuelve `False` si el anime no existe** |
| 🆕 `update_anime_provider_id(anime_id, provider_id)` | `:436-454` — anota o corrige el proveedor de una fila. `False` si no existe |
| 🆕 `migrate_anime_identity(current_anime_id, anime_info, provider_id=None)` | `:436-510` — **la única reescritura de identidad**. Conserva episodios vistos y estados; **rechaza el destino ocupado** ([trampa 15](10-invariantes-y-trampas.md)) |
| `update_anime_episodes` | `:539-550` — invierte con `[::-1]` (`:540-541`) |
| `update_anime_to_[not_]favourite/watching/finished/pending` | — |
| `_query_by_status` / `_insert_anime` / `_update_flag` / `_set_status` | `:615-701` — 🆕 `_set_status` **autorrellena** `provider_id` si la fila lo tenía a `NULL` (`:660-661`) |
| `_create_db_animes()` | `:703-714` — crea **todas** las tablas de `SCHEMA` |
| `AnimesPersistenceSingleton` | `:717-723` |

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
| `TableSchema` | `:43-80` | esquema declarativo: `name`, `fields` **ordenados**, `primary_key`, `defaults` |
| `TableSchema.create_sql(table_name=None)` | `:71-80` | el parámetro permite crear la tabla temporal de la reconstrucción |
| `SqlUtils.insert_sql(sql, params) -> bool` | `:93-113` | conexión abierta y cerrada por llamada |
| `SqlUtils.update_sql(sql, params) -> bool` | `:115-135` | ✅ **devuelve `True` aunque no afecte a ninguna fila** |
| `SqlUtils.query_sql(sql, params, list_field) -> Tuple[bool, list]` | `:122-144` | mapea **por posición** `columna[i] → list_field[i]` |
| `SqlUtils.create_db(sql) -> bool` | `:171-190` | |
| `SqlUtils.execute_transaction(statements) -> bool` | `:192-248` | todo o nada, con `ROLLBACK`; usado por las migraciones |
| `SqlUtils.run_transaction(statements) -> bool` 🆕 | — | varias escrituras **con parámetros**, todo o nada |
| `SqlUtils.get_table_names()` | `:250-266` | tablas de usuario (excluye `sqlite_%`) |
| `SqlUtils.get_table_columns(table)` | `:268-281` | `[(columna, tipo_declarado)]` en **orden físico** |
| `SqlUtils.get_conn() -> Connection` | `:283-285` | sin uso en el proyecto 📖 |
| `ServiceDB.__init__(db_path)` | `:291-297` | crea el directorio padre si falta |
| `ServiceDB.create_table(...)` | `:299-321` | `CREATE TABLE IF NOT EXISTS`; API antigua, hoy sin llamantes |
| `ServiceDB.validate_schema(schemas, backup=True)` | `:323-356` | orquesta la migración y **re-verifica** al terminar |
| `ServiceDB.diff_table(schema)` | `:358-391` | `exists` · `missing` · `extra` · `retyped` · `reordered` · `needs_migration` |
| `ServiceDB.apply_table_migration(schema, diff)` | `:393-422` | elige `CREATE` / `ADD COLUMN` / reconstrucción |
| `ServiceDB.__rebuild_table(schema, diff)` | `:424-460` | tabla temporal → `INSERT…SELECT` **por nombre** → `DROP` → `RENAME` |
| `ServiceDB.backup_db()` | `:462-483` | `resources/DB/backups/<nombre>_<timestamp>.db` vía `Connection.backup` |
| `ServiceDB.validate_record(...)` | `:485-491` | |
| `ServiceDB.insert_record_db(...)` | `:493-520` | `"NULL"` literal → `NULL` sin bind (`:512`) |

> ⚠️ **Por qué el orden de `FIELDS` importa**: `query_sql` (`:156-162`) recorre la tupla de la fila por
> índice y le asigna el nombre de `list_field` en la **misma posición**. Como todas las consultas son
> `SELECT *`, si el orden de `AnimeField` deja de coincidir con el de las columnas físicas, los
> valores se asignan a claves equivocadas **sin ningún error**. ✅ Hoy coinciden — y desde el
> 2026-07-30 `validate_schema` lo **restaura** automáticamente si dejan de coincidir.

> 📌 `ServiceDB` es genérica: cualquier subclase futura obtiene las migraciones declarando su lista de
> `TableSchema` y llamando a `validate_schema()`.

---

## `src/utils/utils.py`

**Responsabilidad**: rutas de recursos, caché de pósters, descargas, helpers de texto.
**Constantes**: `_MAX_DOWNLOAD_WORKERS = 8` `:20`, `_REQUEST_TIMEOUT = 10` `:22`.

| Función | Línea | Efecto |
|---|---|---|
| `refactor_genre_text(genre_text)` | `:30-36` | `capitalize()` + `-`/`_` → espacio |
| `_flatten(image)` 🆕 | — | *(0.8.1)* deja un póster en RGB, con lo transparente en blanco, antes de reducirlo. Un JPEG normal pasa tal cual. La usan las tres descargas (B22) |
| `download_anime_poster_by_status(status, anime)` | `:39` | red + disco → `resources/images/{status.name.lower()}/{id}.jpg`, `(248, 372)`. Desde el 2026-10-27 solo la llaman `sync_status_posters` y la migración de fila, las dos fuera del hilo de Tk |
| 🆕 `move_anime_poster_by_status(status, old_id, new_id) -> bool` | `:53-70` | **renombra** el póster cacheado al cambiar el `anime_id`. `False` si no había nada que mover → quien llama lo descarga. Usa `os.replace`, no `os.rename`: en Windows `rename` falla si el destino existe |
| 🆕 `sync_status_posters(anime, statuses)` | `:72` | deja `{id}.jpg` en las carpetas de los estados activos (`statuses`: estado → bool) **y solo en ésas**: completa primero —copiando de cualquiera de las 6 carpetas antes que descargar— y borra después. Puede salir a la red: **no desde el hilo de Tk**. Nunca lanza. Sustituye a `remove_anime_poster_by_status`, retirada el 2026-10-27 (B7) |
| `download_animes_poster(images_path, animes)` | `:107-143` | descarga las que faltan (8 hilos) y **purga huérfanas** `:107-143` |
| `find_cached_poster_path(anime_id) -> str \| None` | `:211` | busca `{id}.jpg` en las **6** carpetas de `POSTER_FOLDERS` (`:208`), sin red |
| `download_poster(poster_url) -> Image \| None` 🆕 | `:253` | `GET` con timeout de 10 s; **no toca Tk**, así que va en un hilo. `None` si falla, nunca lanza. Sustituye a `get_anime_image` y `load_image`, que ya no existen |
| `load_rounded_image(image_path, image_size, radius=0)` | `:268` | 🆕 acepta `None`: cuadro gris si no hay ruta o fichero |
| `round_image(image, image_size, radius=0)` 🆕 | `:286` | lo de PIL de `load_rounded_image`, para una imagen ya cargada (el póster recién descargado) |
| `get_resource_path(relative_path)` | `:340-354` | `sys._MEIPASS` si está congelado; si no, raíz calculada desde este fichero |

> ✅ **Los dos bugs que tenía `get_anime_image` están resueltos** (2026-07-30, `83a8448`): la lista de
> carpetas incluye ya `watching` (era B1) y la rama de red pasa `size=` (era A4, el póster salía a
> 20×20). Ver [reglas R4 y R5](10-invariantes-y-trampas.md), que conservan el invariante vigente:
> **toda carpeta a la que escriba `download_anime_poster_by_status` debe estar en `:39`**, y todo
> `CTkImage` nuevo necesita `size=` explícito.

🆕 *(2026-10-27, v0.6, B16)* Las tres descargas —`download_anime_poster_by_status`,
`download_animes_poster` y `download_poster`— piden con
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

## `src/utils/site_client.py` y `src/utils/covers.py` 🆕 *(0.6.0)*

`SiteClient`: peticiones a un sitio, de una en una, espaciadas, con *timeout* y con los fallos clasificados. No
reintenta. `CoverStore`: las carátulas de manga en disco, **aparte** de los pósters de anime. Los dos, en
[14 §1.1 y §4.9](14-manga.md).

---

## `src/utils/http_session.py` 🆕 *(2026-10-27)*

**Responsabilidad**: dar a cada hilo su propia `requests.Session`, para reutilizar la conexión TCP +
TLS entre las peticiones de ese hilo sin compartir nada entre hilos (B16).
**Dependencias**: solo stdlib (`threading`, `http.cookiejar`) y `requests`.

| Función | Línea | Efecto |
|---|---|---|
| `thread_session() -> requests.Session` | `:21` | la sesión del hilo que llama, guardada en un `threading.local` y creada la primera vez. **Sin cookies** (`DefaultCookiePolicy(allowed_domains=[])`): las recibe pero no las guarda ni las reenvía. Muere con el hilo |

**La usan**: `animeav1._fetch`, las tres descargas de `utils.py`, `SiteClient`, `CoverStore` y el canal de páginas del lector. **No la usan**, a propósito,
JKAnime (su ficha necesita cookies para el CSRF), AnimeFLV, el manager ni los resolutores
([07 §1c](07-concurrencia-e-hilos.md)).

---

## `src/utils/buttons/utilsButtons.py`

⚠️ **No contiene ni un botón, pese al nombre**: las cinco clases que había se retiraron con el rediseño (2026-08-21).

| Símbolo | Rol |
|---|---|
| `filter_items_by_title(items, query)` | búsqueda **local** en la biblioteca, sin red y sin mirar el proveedor ([regla R6](10-invariantes-y-trampas.md)). Hasta la 0.5.4, `filter_animes_by_title()` |
| `SavedSearch` | el buscador de las cuatro vistas de estado, en los dos medios: local al instante y web cuando llega (la pide a la fuente, `search_online()`). Contador de generación y guarda de visibilidad. Antes, `SavedAnimeSearch` |
| `SidebarButton(text, command, icon)` | **no es un widget**: describe un destino y declara `show_frame()`. Quien pinta es `Sidebar` |

⚠️ **Homónimos**: el `SearchButton` que existe hoy es la vista «Buscar» (`searchAnimes.py`).

---

## `src/gui/theme.py` 🆕

**Rol**: la **única fuente de verdad** de color, tipografía y medida de toda la interfaz.

**API pública**:

| Símbolo | Qué es |
|---|---|
| `Theme` | Los tokens de color como tuplas `(claro, oscuro)`, los roles tipográficos y las familias. 🆕 *(0.6.0)* `MANGA_ACCENT*`, `NAV_*`, `FAMILY_HEAVY`, `T_MEDIA` y `T_DAY`; un rol puede llevar un cuarto valor |
| `Accent` 🆕 | los tres colores del acento de un medio, que los componentes reciben en `accent=` |
| `Theme.wrap_lines()` · `painted_font()` 🆕 | en cuántas líneas cae un texto y con qué fuente se pinta de verdad: lo usa `SheetFlow` para **calcular** los altos |
| `Theme.font(size, bold, mono)` | Construye —y cachea— un `CTkFont`. **Solo después de crear la raíz de Tk** |
| `Theme.ellipsize(texto, fuente, ancho, líneas)` | Recorta a N líneas midiendo con `font.measure()`. Ver [trampa 17](10-invariantes-y-trampas.md) |
| `Theme.clear_font_cache()` | Solo hace falta si se destruye la raíz de Tk |
| `Metrics` | Las medidas de `DISENO.md` §3 |
| `Metrics.pill_radius(alto)` | Radio de una píldora: la mitad de su alto |
| 🆕 `Metrics.to_logical(widget, píxeles)` | *(2026-12-23)* De píxeles físicos a escala 1. La usan `PosterGrid`, `GenreChips`, `RelatedGrid` y la ficha ([regla R25](10-invariantes-y-trampas.md)) |
| `Metrics.strut(parent, ancho)` 🆕 | Un marco invisible que da ancho a una columna: `minsize` no lo escala CustomTkinter |
| `ColorToken` | Alias de `Tuple[str, str]` |

**Dependencias**: solo `customtkinter` y `typing`. **No importa nada del proyecto**, y por eso puede
importarlo cualquier módulo de `gui/`.

**Efectos secundarios**: ninguno, salvo la caché de fuentes.

⚠️ `Metrics.POSTER_CACHE_SIZE` está **duplicado a mano** en `utils/utils.py:28`, con un comentario
que nombra a su pareja: `utils/` tiene prohibido importar de `gui/` ([01 §2](01-arquitectura.md)).
Si cambia uno, cambia el otro.

---

## `src/gui/animation.py` 🆕 *(2026-12-26)*

`animator` (el único `Animator` de la aplicación: `run()`, `cancel()`), las duraciones, `cascade_delay()` y `mix()`. No conoce
ningún componente. Cómo se usa: [regla R35](10-invariantes-y-trampas.md).

---

## `src/gui/components/` — las 43 piezas compartidas

Todas viven en `gui/components/` y **ninguna conoce la persistencia ni los proveedores**: reciben datos
(`LibraryItem`, no `AnimeRecord`), callbacks y, si van en los dos medios, `accent=` y `media=`. Una vista **compone**; si necesita una variante, se añade un **parámetro**,
nunca una copia del fichero.

| Módulo | API pública | Nace en | Notas |
|---|---|---|---|
| `sidebar.py` | `Sidebar` (+ `_NavItem`, privado) | fase 1 | La barra entera: 6 destinos, plegado persistido, proveedor con pin y apariencia. `navigate_to(DestinationKey)`. 🆕 *(0.6.0)* `Sidebar(main_window, context, on_media=)`: con `on_media` sale el selector de medio en el título, y `set_context()` cambia de medio sin rehacer la barra. *(0.5.0, v0.3)* `_NavItem.set_active()` no repinta si no cambia |
| `view_header.py` | `ViewHeader` | fase 1 | Título + subtítulo + `controls_frame`. Alto fijo 80 |
| `order_menu.py` 🆕 | `OrderMenu` | auditoría de rendimiento (2026-10-21) | El desplegable de orden de Favoritos, Pendientes y Buscar, y los de «Te puede interesar» —tipo de obra en el manga, orden en el anime—, con los colores del tema. Su `destroy()` saca su menú interno del registro de escalado, que `CTkOptionMenu` no hace ([regla R17](10-invariantes-y-trampas.md)) |
| `poster_grid.py` | `PosterGrid`, `PosterItem` | fase 2 | Rejilla que **calcula sus columnas del ancho** (`columns_that_fit()`); `columns` pasó a ser la referencia del diseño, no el número real. 🆕 *(0.5.0, v0.5)* `max_columns` (tope aunque quepan más; «Te puede interesar» usa 4) y `set_poster(key, imagen)` para pósters que llegan después, guardados en PIL para sobrevivir al repintado por columnas; la etiqueta del póster lleva `font=` ([regla R20](10-invariantes-y-trampas.md)). Sello con `place()` —el ítem trae `badge_status` y la rejilla dibuja el glifo 🆕—, pie y `extra_builder`. 🆕 Su `destroy()` suelta las imágenes ([regla R16](10-invariantes-y-trampas.md)). 🔴 La vista **tiene** que colocarla con `sticky="ew"` ([regla R12](10-invariantes-y-trampas.md)); `on_columns_changed` traspasa el repintado a quien lo pasa |
| `pager.py` | `Pager` | fase 2 | `set_total()` (corta la lista) o `set_pages()` (pagina el proveedor). 🆕 `set_page_size()`, porque el tamaño de página sale de las columnas que quepan y conserva el **primer elemento visible**, no el número de página |
| `resume_card.py` | `ResumeBand`, `ResumeCard` | fase 2 | La banda «Retomar» del anime. `update_item()` repinta el pie y la barra de **una** tarjeta sin recrear la banda. Por dónde ibas lo calcula `resume_progress()`, en `gui/anime_source.py` |
| `anime_row.py` | `AnimeRow`, `RowAction` | fase 3 | Fila en cascada con acción en hover. La comparten «Viendo» y «Pendientes». 🔴 `__bind_interactions()` ata el **hover** a todos los descendientes de `__body` y el **clic** a todos menos el **subárbol** de la píldora, con `add="+"` para no pisar lo que CustomTkinter monta dentro ([regla R11](10-invariantes-y-trampas.md)). `update_item(item, action, meta_text)` repinta barra, texto de la derecha y píldora en el sitio; si crea la barra o la píldora después de construirse, las ata con `__bind_widget()` igual que al principio. 🆕 `refresh_hover()` recalcula el resaltado con el puntero real; lo llaman las dos vistas al reutilizar su página ([regla R22](10-invariantes-y-trampas.md)) |
| `side_panel.py` | `SidePanel` | fase 3 | Los 290 px de la derecha en «Viendo». `update_item()` repinta pie, barra, contador y botón |
| `rating_stars.py` | `RatingStars` | fase 5 | Cinco estrellas con medios puntos, dibujadas con PIL |
| `status_pill.py` | `StatusPill` | fase 5 | Texto, colores y glifo de los 4 estados. `other_status()`, `icon()` |
| `genre_chips.py` | `GenreChips` | fase 7 | Fichas de género. 🆕 Con `can_combine=` no se mueven ni cambian de ancho, siempre queda una encendida y la ✕ y el + solo salen si pulsar quita o añade; es como las usa «Te puede interesar». Colocadas con `place()`, no con `grid()`, así que el componente **lleva a mano la cuenta del ancho** — y esa cuenta incluye lo que `CTkButton` reserva por dentro ([regla R10](10-invariantes-y-trampas.md)) |
| `empty_state.py` | `EmptyState`, `glyph()`, `ICON_SIZE` | fase 9 | Icono, frase, pista y acción. Dibuja «nube tachada» y «lupa» con PIL |
| `tab_bar.py` 🆕 | `TabBar` | 0.5.0, fase 3 (2026-10-28) | Pestañas con contador opcional y herramientas a la derecha de la activa. `add_tab(key, texto, builder, count=None)`, `select(key)`, `selected()`, `has_tab(key)`, `on_change`. 🔴 **El cuerpo es perezoso**: `builder(body, tools)` se llama **la primera vez** que se abre la pestaña, y es lo que mantiene el coste de abrir la ficha. Raya de 2 px colocada medio fuera ([trampa 31](10-invariantes-y-trampas.md)) |
| `franchise_cards.py` 🆕 | `SeasonLink`, `SeasonCarousel`, `CarouselItem`, `RelatedCard`, `RelatedGrid`, `ClickableCard`, `format_chip()` | 0.5.0, fase 3 | La franquicia en la ficha: enlace de temporada de la cabecera, carrusel de 5 con flechas de una en una, tarjetas de «otros» de 300 px mínimo y la ficha de formato con borde continuo, discontinuo (deducido) o punteado (pidiéndose), **dibujado con PIL**. `ClickableCard.bind_card()` ata clic y hover a todo el subárbol con el `bind` de Tk ([trampa 33](10-invariantes-y-trampas.md)). **No salen a la red**: los pósters los entrega la ficha con `set_poster()` |
| `video_player.py` 🆕 | `VideoPlayer`, `PlayerControls`, `PlaybackState`, `player_icon()`, `load_mpv()`, `mpv_load_finished()`, `format_time()` | reproductor, fase 3 (2026-09-24) | **El único componente que no es solo de pintar**: incrusta mpv vía `wid`, recoge sus eventos con una cola y un sondeo, y crea dos `Toplevel` (barra flotante y deslizador de volumen). Constantes `POLL_MS`, `SEEK_STEP`, `IDLE_HIDE_MS`, `VOLUME_GRACE_MS`, `FOREGROUND_CHECK_MS`, `NETWORK_TIMEOUT_S`, `END_TOLERANCE_S`. API completa en [06 §12](06-gui-y-vistas.md) |

🆕 **Las que llegaron con la 0.6.0**. Las de la ficha se sacaron de `anime_window.py` y las usan las dos fichas:

| Módulo | Qué es | La usan |
|---|---|---|
| `sheet_header.py` | `SheetHeader`: la cabecera de una ficha, con «← Volver a …» y el hueco del panel del otro medio (debajo, si no cabe al lado) | las dos fichas |
| `sheet_flow.py` | `SheetFlow`: reparte la información alrededor de la carátula ([06 §8](06-gui-y-vistas.md)) | las dos fichas |
| `sheet_poster.py` | `SheetPoster`: la carátula; si no está en disco, la baja en un hilo | las dos fichas |
| `sheet_text.py` | `SheetText` y `wrap_synopsis()`: título, línea de datos, sinopsis y géneros | las dos fichas |
| `status_buttons.py` | `StatusButtons`: el corazón y la sección, sobre la carátula | las dos fichas |
| `seen_bar.py` | `SeenBar`: la barra de vistos o leídos | las fichas, la columna del reproductor y el lector |
| `recommendations_tab.py` | `RecommendationsTab` y `GenreOffer`: «Te puede interesar». No sabe de proveedores ni de AniList: qué géneros se proponen lo prepara `gui/genre_offers.py`, y qué se aparta, la ficha | las dos fichas |
| `counterpart_panel.py` | `CounterpartPanel`: «El manga» / «El anime» | las dos fichas |
| `media_icons.py` | iconos por medio, y la carátula de una obra o su relleno: `cover_or_placeholder()`. El relleno es el mismo en los dos medios, con el icono de cada uno | casi todas |
| `notice_card.py` | «Ha vuelto …», encima de «Leyendo» | «Viendo» / «Leyendo» |
| `blurred_popup.py` · `pick_popup.py` · `reader_help.py` | una tarjeta sobre la ventana difuminada, y dos usos suyos | manga |
| `continue_panel.py` · `release_section.py` | la portada de manga | manga |
| `chapter_list.py` | `ChapterList`: la lista de capítulos, en un lienzo | manga |
| `painted_frame.py` 🆕 | `PaintedFrame`: la base de lo que se dibuja en vez de llenarse de widgets ([regla R33](10-invariantes-y-trampas.md)) | casi todas |
| `episode_row.py` 🆕 · `poster_cell.py` 🆕 · `text_line.py` 🆕 | `EpisodeRow`, la celda de `PosterGrid` y una línea con trozos de distinta letra | la ficha de anime, las rejillas y las dos fichas |
| `cover_motion.py` 🆕 | `zoomed()`, `zoom_label()`, `fade_label()`, `flattened()` e `image_for()`: cómo crece y cómo aparece una carátula ([regla R35](10-invariantes-y-trampas.md)) | las rejillas, «Inicio», las fichas y la franquicia |
| `row_cascade.py` 🆕 | `RowCascade`: la lista de `AnimeRow`, con solo las que se ven ([regla R34](10-invariantes-y-trampas.md)) | «Viendo» y «Pendientes» |
| `page_pipeline.py` · `manga_reader.py` · `reader_controls.py` · `chapter_end.py` | el lector | manga |

Las de manga, explicadas en [14](14-manga.md).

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

🆕 *(0.6.0)* La cola —un hilo por proveedor, caducidad y sitio caído— está en `gui/provider_queue.py`
(`ProviderTask`, `ProviderQueue`), que comparte con `ChapterRefresher`, el del manga.

**Dependencias**: `APIs.common` (gestor y modelos), `dataPersistence.animesPersistence` y `gui.provider_queue`. Nada
de CustomTkinter: de la ventana solo usa `after()` y `winfo_exists()`.

**Efectos secundarios**: un hilo daemon **por proveedor** mientras tenga cola; peticiones con
`strict=True`; `update_anime_episodes()` en el hilo de Tk, solo si el recuento cambió y la fila sigue
siendo de ese proveedor.

---

## Los que dejan que una vista sirva a dos medios 🆕 *(2026-12-23)*

| Módulo | API | Qué es |
|---|---|---|
| `gui/library_item.py` | `LibraryItem`, `Progress`, `ReadingPlace`, `statuses_of()` | Una obra guardada **lista para pintar**, con sus frases hechas. Lo único que conocen las vistas y los componentes |
| `gui/media_source.py` | `LibrarySource`, `CatalogSource`, `MediaTexts`, `CatalogItem`, `HomeState`, `SearchRequest`, `SearchPage`, `LibraryNotice` | El contrato: lo que una vista puede pedir a su medio |
| `gui/anime_source.py` | `AnimeLibrarySource`, `AnimeCatalogSource`, `resume_progress()`, `match_animes_from_search()` | El contrato, para el anime. `resume_progress()` es el **único** sitio donde se calcula por dónde ibas |
| `gui/media_mode.py` | `MANGA_ENABLED`, `DestinationKey`, `MediaContext`, `is_manga_known()` | El interruptor y lo que la barra necesita de cada medio. No importa nada del manga |
| `gui/provider_queue.py` | `ProviderQueue`, `ProviderTask` | La cola de los dos refrescos |
| `gui/sheet_history.py` | `SheetVisit`, `BackLink` | De qué ficha se viene y cómo se vuelve a ella, también al otro medio |

`gui/manga/` y `APIs/metadata/`, en [14](14-manga.md).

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
| `request_franchise(anime_info, provider_id, callback)` | `:159-172` | Hilo daemon; `callback(FranchiseLine)` en el hilo de Tk. Vuelve en el acto |
| `request_formats(anime_info, provider_id, callback)` | `:173-187` | Hilo daemon; `callback({id: FormatHint})`, una entrada por relacionado |
| `walk_franchise(...)` / `find_formats(...)` | `:229` / `:258` | Las versiones **síncronas**, para scripts. ⚠️ Pueden salir a la red: nunca desde el hilo de Tk |
| `known_franchise_ids(anime_info, provider_id)` | `:285` | Slugs de la franquicia **ya conocidos**, sin red. Lo usa «Te puede interesar» |
| `closest_related(related, relation, …)` | `:61` | Función de módulo: la precuela (año más tardío) o la secuela (más temprano) entre varias. La comparten el recorrido, la cabecera, el carrusel y la tarjeta de fin |
| `deduce_format_from_title(title)` | `:46` | Función de módulo, sin red: Película > OVA > ONA > Especial > Serie por palabras del título |
| `FranchiseLine(entries, current_index, truncated, interrupted)` | `:99` | La línea; `truncated` = paró por el tope, `interrupted` = falló una petición |
| `FranchiseEntry(id, title, format, year, poster)` | `:85` | Una temporada de la línea |
| `FormatHint(format, deduced, short_name)` | `:114` | `deduced` → borde discontinuo; `short_name` = siglas si lo dio otro proveedor |
| `MAX_LINE_LENGTH` · `REQUEST_SPACING_S` · `RETRY_FAILED_AFTER_S` | `:135-139` | 25 entradas · 0,5 s · 2 min |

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
**`user_persistence`**, `sidebar_frame`, `content_frame` y 🆕 `player_frame` (`:232`).
🆕 *(2026-10-28)* `franchise_service` (`FranchiseService`, creado justo detrás de `episode_refresher`).

🆕 **v0.9 (2026-10-28, B13): las páginas de las vistas.**

| Pieza | Línea | Qué hace |
|---|---|---|
| `ViewPage(frame, signature)` | `:54-83` | *dataclass*: el marco de una vista y la firma de lo que tiene pintado. Viven toda la sesión en `__view_pages` |
| `clear_frame()` | `:247-260` | cierra el reproductor, **esconde** (`grid_remove`) las páginas y **destruye** lo demás, que es la ficha |
| `show_view(vista, firma) -> CTkFrame \| None` | `:262-301` | `clear_frame()` + vuelve a colocar la página de la vista; `None` si la firma coincide (reutilizar) o la página **vacía** para construir. Guarda `deepcopy(firma)` ([trampa 37](10-invariantes-y-trampas.md)), entra siempre arriba y mide la página recién creada ([trampa 35](10-invariantes-y-trampas.md)) |

Flujo en [03 §18](03-flujos-de-ejecucion.md).

| Método | Nota |
|---|---|
| `__init__` | registra proveedores, **captura el predeterminado del registro** (`:124`) **antes** de aplicar la preferencia guardada, arranca `UserPersistence` de forma síncrona, `load_sidebar_buttons()`, `__open_libraries()` |
| `clear_frame()` | 🆕 **cierra antes el reproductor** (`close_player()`); desde el 2026-10-28 esconde las páginas de las vistas y destruye el resto (ver arriba) |
| 🆕 `show_player_frame(dueño)` | `:332` — `player_frame` a la fila 0 y `content_frame` a la fila 1. Si otro dueño tenía el panel, se le cierra |
| `close_panel()` | cierra el panel abierto, el que sea, y devuelve la columna entera a `content_frame`, **reponiendo el peso** de la fila 0 |
| 🆕 `show_reader_frame(dueño)` | *(0.6.0)* el segundo panel, el del lector: **tapa** la vista en vez de encogerla. Los dos son `_Panel`; `enter_panel_fullscreen()` y `exit_panel_fullscreen()` valen para ambos |
| 🆕 `current_media` · `set_mode(media)` · `enter_media(media, …)` | *(0.6.0)* el medio que se enseña; pasar a otro por su portada; pasar para abrir una ficha, sin enseñar ninguna vista ([14 §4.4 y §6.6](14-manga.md)) |
| 🆕 `note_navigation()` · `await_sheet(clave)` · `claim_sheet(número)` | *(0.8.1)* la ficha que está por llegar ([regla R32](10-invariantes-y-trampas.md)) |
| 🆕 `reload_shown_view()` | *(0.8.1)* relee la vista que se ve, tras mudar una fila de proveedor desde una ficha que ya no está |
| 🆕 `fill_manga_panel(panel, …)` · `__open_manga()` | *(0.6.0)* las dos puertas a `gui.manga` ([01 I12](01-arquitectura.md)) |
| 🆕 `is_view_shown(vista)` · `keep_view_signature(vista, firma)` | *(0.6.0)* si esa página es la que se ve; y anotar que la vista se ha repintado sola |
| 🆕 `close_player()` | `:359` — llama al `close_player()` del dueño y retira el panel. Sin efecto si no hay |
| 🆕 `enter_player_fullscreen()` / `exit_player_fullscreen()` / `is_player_fullscreen()` | `:363`, `:363` — pantalla completa **manual** en el monitor de la ventana ([trampa 28](10-invariantes-y-trampas.md)) |
| 🆕 `__monitor_rect()` | `:510` — `MonitorFromWindow` + `GetMonitorInfoW` por `ctypes`; si falla, la pantalla principal |
| 🆕 `__bind_window_configure()` | `:532` — *(2026-10-27, B17)* ata el `<Configure>` de la raíz con un script Tcl que descarta los de los demás widgets **antes** de llegar a Python (`"%W" eq "."`), y dentro llama al `_update_dimensions_event` de CTk —al que sustituye— y a `__on_window_configure()` |
| 🆕 `__on_window_configure()` / `__on_close()` | `:544`, `:549` — reajustar el reproductor también cuando cambia **solo el alto** (sin argumentos desde el 2026-10-27: el filtro ya está en Tcl); parar mpv antes de destruir la ventana (`WM_DELETE_WINDOW`) |
| `create_sidebar_frame` / `create_content_frame` | |
| `__config_main_window()` | `:182-206` — título, geometría, icono, **`fg_color=Theme.BG` de la raíz de Tk** (`:202`) y pesos de la rejilla |
| 🆕 `deiconify()` / `__work_area()` / `__title_bar_height()` | *(2026-12-23)* si 1440 × 910 no cabe en el área de trabajo, la primera vez se muestra maximizada ([06 §2](06-gui-y-vistas.md), [regla R26](10-invariantes-y-trampas.md)) |
| `load_sidebar_buttons()` | instancia las 6 vistas + **desplegable de proveedor y su pin** (en un frame propio) + selector de apariencia |
| `__apply_saved_provider_preference()` | lee `DB_user.db`, **convierte el texto a `AnimeProviderId`** (`:864`), aplica el proveedor fijado y recuerda cuál es; una preferencia inválida —texto huérfano o proveedor no registrado— solo avisa por consola y deja el pin sin marcar |
| `change_anime_provider_event(nombre)` | `set_default` + recargar recientes. **No persiste**: eso es el pin ([13 §12](13-selector-de-proveedor.md)) |
| `toggle_pinned_provider_event()` | fija el proveedor en uso como predeterminado, o lo desfija (`set_default_provider_id(None)`). Persiste el **`.value`** (`:904`). No cambia qué proveedor se usa |
| 🆕 `reference_provider_id()` | `:923-931` — el pin, o el predeterminado del **registro** si no hay pin. Es contra esto, y no contra el predeterminado vivo del manager, contra lo que se mide una desviación |
| 🆕 `provider_for_saved_anime(record_provider_id) -> (id, hay_desviación)` | `:933-951` — **implementa el orden de prioridad** de [13 §8](13-selector-de-proveedor.md). Devuelve además si hay desviación, porque eso obliga a re-resolver el anime por título (2 peticiones más) |
| `__reload_recent_animes()` | guarda antidoble + incrementa la **generación** y lanza el hilo |
| `__reload_recent_animes_worker(gen)` | **hilo daemon**: red + pósters; devuelve al hilo de UI con `after(0, …)` |
| `__on_recent_animes_reloaded(animes, gen)` | **hilo de UI**: descarta resultados de una generación caducada |
| `change_appearance_mode_event(mode)` | |
| `__open_libraries()` 🆕 | *(0.7.0)* tapa la ventana con `Theme.BG` y lee la biblioteca en un **hilo daemon**, sin red ([03 §1](03-flujos-de-ejecucion.md)) |
| `__on_libraries_open(hub, cover)` 🆕 | **hilo de UI**: coloca la barra y enseña «Inicio» |
| `__request_home()` · `retry_connection()` 🆕 | piden la portada del medio en uso, la primera vez y al reintentar |
| `__preload_recent_animes_info(gen)` | **hilo daemon**; aborta si la generación cambió (si no, escribiría el anime equivocado en el índice equivocado tras un cambio de proveedor) |
| `load_animes()` | lee de la BD las cuatro listas |

**Efectos**: red, disco, BD (`DB_Animes.db` y `DB_user.db`), widgets Tk, 🆕 `user32` por `ctypes` (geometría del monitor).

> ⚠️ Las filas 9-12 del `sidebar_frame` están ocupadas por los dos selectores (9 etiqueta de
> proveedor, 10 desplegable **+ pin**, 11 etiqueta de apariencia, 12 tema). La fila **8** tiene
> `weight=1` y es el espaciador que los empuja al fondo: no metas nada en ella. El pin va **dentro
> del frame de la fila 10**, no en una fila propia, para no desplazar las de abajo.

---

## `src/gui/anime_window.py`

**Responsabilidad**: `AnimeWindowViewer` — la ficha de detalle. **No es una ventana**: reemplaza el
contenido de `content_frame`.

**Constantes de módulo**: 🆕 `DUPLICATE_TITLE_THRESHOLD = 0.9` (`:76`), `STATUS_SECTION_NAMES`
(cómo se llama cada estado de cara al usuario), 🆕 `FOCUS_DELAY_MS = 50` /
`FOCUS_SCROLL_MARGIN = 24` (`:134` y `:134`, la apertura por un episodio) y 🆕 *(0.5.0)* las claves
de pestaña `TAB_EPISODES` / `TAB_RELATIONS` / `TAB_RECOMMENDATIONS` (`:156-158`) y
`RECOMMENDATIONS_SHOWN = 4`, `RECOMMENDATION_GENRES = 2`, `RECOMMENDATION_POSTER` (216 × 324)
.

Versión **0.26**. **2 952 líneas**: sigue siendo el módulo más grande, aunque la 0.6.0 le sacó nueve piezas —cabecera,
carátula, textos, géneros, estados, barra de vistos, «Te puede interesar», historial y reparto— a `gui/components/` y
`gui/sheet_history.py`, que comparte con la ficha de manga.

**Funciones de módulo** (públicas, las importan las 6 vistas):

| Función | Línea | Nota |
|---|---|---|
| `show_anime_info_error(anime_id)` | `:1771` | `print` + `messagebox.showerror`. Se llama cuando `get_anime_info` devuelve `None`; sin ella, el clic no hacía nada (regla R2) |
| 🆕 `open_found_anime(…)` | — | *(0.6.0)* abre la ficha de un anime que ha dado un proveedor; la usa el puente al volver de un manga |
| 🆕 `find_saved_duplicate(records, title, exclude_anime_id=None)` | `:207-236` | el mismo anime guardado con otro slug, con `title_similarity()` ≥ 0.9. Pone también el sello de «Buscar», que abre la ficha **con esa fila**: por eso dos temporadas no pueden cruzarse ([regla R19](10-invariantes-y-trampas.md)). **No** detecta títulos completamente distintos («Solo Leveling» / «Ore dake Level Up na Ken»): eso necesitaría red y esto corre en el hilo de la UI |
| 🆕 `_related_poster(url, disk_id, size)` | `:262` | *(0.5.0)* el póster de un relacionado: disco → memoria de sesión acotada a 120 PIL (por tamaño + URL) → red. **Solo desde un hilo** |
| 🆕 `library_status(anime_record)` | `:300-314` | *(0.5.0)* el estado que enseña un sello: el excluyente, o Favorito si no hay. Es la regla de **todos** los sellos: desde el 2026-10-29 (C13) también la usa «Buscar», que tenía su copia |
| 🆕 `open_saved_anime(main_window, anime_id, focus_episode=None, force_ascending=False, history=None)` | `:316-` | **punto de entrada único de las 4 vistas de estado** y, desde la 0.5.0, de abrir un relacionado guardado. Elige el proveedor con `provider_for_saved_anime()`, re-resuelve por título si hay desviación, y saca la petición del hilo de Tkinter. 🆕 Los dos últimos parámetros (2026-09-01) dejan la ficha abierta **por un episodio** ([03 §12](03-flujos-de-ejecucion.md)); solo los usan «Viendo» y «Pendientes» |

### 🆕 El reproductor acoplado *(2026-09-24 a 2026-10-20)*

Bloque «Reproductor acoplado» más tres piezas anteriores que el plan tocó.
Comportamiento en [03 §8 y §13](03-flujos-de-ejecucion.md) y [06 §12](06-gui-y-vistas.md).

| Método | Línea | Nota |
|---|---|---|
| `__toggle_servers_frame(ep, scroll_into_view=False)` | `:2158` | **Ya no sale a la red en el hilo de Tk**: abre el hueco y lanza `_fetch` |
| `__open_servers_frame(ep)` / `__fetch_servers(ep, provider_id)` / `__show_servers(…)` | `:2190`, `:2219`, `:2240` | Hueco con «Buscando servidores…» y número de despliegue / petición con `strict=True` (**solo desde un hilo**) / pintado, que descarta respuestas viejas |
| `__server_url_map(servers)` | `:2313` | Numera los repetidos: «Desu», «Desu 2» ([regla R14](10-invariantes-y-trampas.md)) |
| `__server_text(label, url)` | `:2331` | Añade ↗ si `registry.has_resolver()` dice que no |
| `__play_video(ep, servers, label)` | `:2352` | Monta el panel si hace falta (`__open_player`), enseña «Cargando» y resuelve en un hilo. **Si el panel no se puede montar, `webbrowser.open()`** |
| `__load_player_library(request, title, subtitle)` / `__show_episode_loading(…)` | — | 🆕 2026-10-30. Desde el hilo de `__play_video` y de `__play_episode`: `load_mpv()` y, al acabar, de «Cargando las librerías del reproductor» a la tarjeta del episodio, si la petición sigue siendo la última ([regla R24](10-invariantes-y-trampas.md)) |
| `__on_media_resolved(request, source)` | `:2412` | `None` → navegador; si no, `VideoPlayer.play()` |
| `__play_adjacent(step)` / `__play_episode(ep)` / `__on_episode_resolved(…)` | `:2421`, `:2435`, `:2500` | Anterior / siguiente: una sola petición de servidores para la fila y para el reproductor; prefiere el mismo servidor |
| `__adjacent_episode(id, step)` | `:2538` | Por **número**, entre **todos** los episodios del proveedor, no los 25 pintados |
| `__on_player_ended()` / `__mark_finished_episode(id)` | `:2555`, `:2587` | Tarjeta de fin y marcado como visto: **solo si hay fila**, con la identidad de persistencia |
| `__on_player_error(reason)` / `__fall_back_to_browser()` | `:2606`, `:2610` | Navegador + tarjeta con «Ver aquí con X» si queda otro servidor sin intentar |
| `__open_player()` / `close_player()` / `relayout_player()` | `:2649`, `:2677`, `:2693` | Los dos últimos son el contrato que el hub espera de un dueño |
| `__set_player_fullscreen(bool)` | `:2697` | Esconde la columna, estira el vídeo y delega en el hub y en `VideoPlayer` |
| `__build_player_info()` / `__refresh_player_info()` / `__build_player_servers()` / `__refresh_player_navigation()` | `:2719`, `:2834`, `:2846`, `:2802` | La columna de 330 px |

**Estado nuevo** (todo privado): `__servers_requests`, `__servers_states`, `__servers_request_seq`
(despliegues); `__player`, `__player_info`, `__playing_episode`, `__playing_servers`,
`__playing_label`, `__playing_status`, `__play_request_seq`, `__failed_servers` (reproductor).
Constantes: `PLAYER_STATUS_LABELS` (`:143`) y las medidas `PLAYER_BLOCK_GAP` / `PLAYER_CHIP_H` /
`PLAYER_CHIP_GAP` / `PLAYER_NEXT_H`.

### `EpisodeRow` — la fila de la lista de episodios

📖 `gui/components/episode_row.py`. Un `PaintedFrame` sin hijos: `set_watched()` y `set_state_text()` solo repintan si cambian;
`toggle()` mueve el interruptor y avisa, como al pulsarlo; `set_expanded()` y `set_current()` la resaltan.

### `AnimeWindowViewer`, por dentro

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
| `__init__(main_window, anime_info, provider_id=None, anime_record=None)` | `:662-809` | **contrato**: `anime_info=None` → `ValueError`. 🆕 `anime_record` es de donde sale la identidad de persistencia cuando los slugs difieren |
| `__with_episodes(anime_info)` *(static)* | `:774-783` | normaliza `episodes=None` sobre una **copia** |
| `__persistence_anime_info()` | `:785-797` | copia de la ficha con `id`/`poster`/`provider_id` de persistencia. **Lo que hay que pasar a la BD y a los helpers de póster** |
| `display_anime_info()` | `:802-809` | punto de entrada |
| `__load_anime_status()` | `:811-832` | estados + episodios vistos. 🆕 **autorrellena `provider_id`** si la fila lo tenía a `NULL` (`:811-832`) |
| `__display_anime_info()` | `:834-843` | póster + título + sinopsis + géneros. Filas **1-3** (la 0 es la del proveedor) |
| `__build_provider_block()` / `__refresh_library_label()` | — | el proveedor, **en una línea**; la segunda solo sale si tu fila es de otro sitio. Detalle en [06 §8](06-gui-y-vistas.md) |
| 🆕 `__has_split_identity()` | `:982-995` | si la fila guardada y lo que se ve no son la misma cosa |
| 🆕 `__repair_target_provider_id()` | `:997-1014` | a qué proveedor se ofrece migrar, o `None` |
| 🆕 `__repair_to_target_provider()` | `:1016-1062` | el `command` del botón. Si el destino ya sirve la ficha, 0 peticiones; si no, hilo + cursor `watch` |
| 🆕 `__confirm_and_migrate(anime_info, target)` | `:1114-1193` | diálogo enumerando cambios y episodios conservados → `migrate_anime_identity` + pósters, en hilo. Al terminar **reconstruye la ficha entera** en vez de mutar atributos que el resto de la clase da por inmutables |
| 🆕 `__move_posters(...)` | `:1147-1171` | renombra el póster en cada categoría activa, o lo baja. Un fallo aquí **no revierte** la migración: el peor caso es un recuadro gris |
| `__toggle_status(status)` / `__after_status_change()` | — | lo que hace `StatusButtons` al pulsar, y repintar después de saber si se guardó |
| 🆕 `__confirm_save(status)` | `:1208-1248` | guarda de duplicado antes de los 4 `add_to_*` |
| `add_to_*` / `remove_from_*` | — | BD + póster + refresco. **Siempre con la identidad de persistencia** |
| `__display_episodes(episodes_to_show=None)` | `:1846` | **`[:25]`**; frame en la fila **5** |
| `__toggle_sort_order` | `:2049-2056` | ordena `anime_info.episodes` **in place** |
| `__search_episodes` | `:2058-2069` | filtra por número exacto |
| `__previous_episode` / `__next_episode` | `:2079-2085` | |
| `__toggle_episode_switch(episode_id)` | `:2087-2101` | marcado **acumulativo**; desmarcado unitario. Sin ningún estado (sin fila o los cuatro a 0), `add_to_watching()` antes de marcar (2026-11-08, [03 §4](03-flujos-de-ejecucion.md)) |
| `__toggle_servers_frame(...)` | `:2158-2188` | `provider_id=self.provider_id, strict=True`. ⚠️ **HTTP en el hilo de Tkinter** ([07 C5](07-concurrencia-e-hilos.md)) |
| 🆕 `__focus_on_episode()` | `:1974-1999` | deja la ficha abierta **por el episodio** con el que se entró. Se dispara con `after(FOCUS_DELAY_MS)` tras pintar; **consume** `__focus_episode`. Si el episodio cae fuera de los 25, lo enseña solo con sus botones de navegación y escribe el número en «Ir al episodio…» |
| 🆕 `__scroll_to_episode(episode_id)` | `:2015-2047` | desplaza el `content_frame` **solo si la fila y sus servidores no caben** en lo que se ve. 🔴 Usa `content_frame._parent_canvas`: `CTkScrollableFrame` no expone el desplazamiento en customtkinter 5.2.2 |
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
| `searchAnimes.py` | `SearchButton` | `search` | — |

🆕 **Desde la 0.6.0 las seis reciben una fuente** (`LibrarySource` o `CatalogSource`) y no saben si pintan anime o
manga. Cinco sirven a los dos medios, cada una con dos instancias; la portada de manga es `MangaHomeView`, en
`gui/manga/`. Los ficheros y las clases se siguen llamando `…Anime…`.

- Abrir una ficha es `source.open(...)`. En el anime acaba en `open_saved_anime()` (las cuatro de estado) o en
  `AnimeCatalogSource.open()`, que arrastra el `provider_id` del resultado porque su `id` es el *slug* de **ese** sitio.
- El buscador de las de estado es `SavedSearch`: local y, encima, la web.
- El refresco es `source.refresh()` y `source.subscribe()`: por debajo, `EpisodeRefresher` o `ChapterRefresher`. La
  escritura la hace el servicio, nunca la vista ([03 §11](03-flujos-de-ejecucion.md)).

🆕 **Desde el 2026-10-28 (B13) las seis construyen en su página, no en `content_frame`**: leen lo de
siempre, calculan su firma (la tupla de sus `LibraryItem`) y llaman a
`main_window.show_view(self, firma)`; si devuelve `None`, la página conservada ya está a la vista y
no se construye nada.
Flujo y firmas en [03 §18](03-flujos-de-ejecucion.md).

> ⚠️ **Las 4 vistas de estado no son intercambiables con las otras dos**: trabajan con lo guardado, las otras con el
> catálogo.
