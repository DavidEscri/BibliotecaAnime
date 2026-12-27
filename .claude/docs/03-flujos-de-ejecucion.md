# 03 — Flujos de ejecución

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código |
| **Cubre** | `main_window.py`, `anime_window.py`, `franchise_service.py`, `tab_bar.py`, `franchise_cards.py`, `recentAnimes.py`, `resume_card.py`, `searchAnimes.py`, las 4 vistas de estado, `animeProviderMgr.py`, `animesPersistence.py`, `utils.py`, `video_player.py`, `APIs/resolvers/`, `anime_source.py`, `start_view.py`, `recommendations_tab.py` |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.
**Convención de hilos**: 🖥️ = hilo de Tkinter (UI) · 🧵 = hilo daemon · ⚙️ = worker del `ThreadPoolExecutor` · 🎞️ = hilo de eventos de mpv (`MPVEventHandlerThread`).

---

## 1. Arranque: lo guardado primero y la red después *(reescrito el 2026-12-25, versión 0.7.0)*

✅ Verificado. «Inicio» se pinta con lo guardado; hasta la 0.6.0 se esperaba a los estrenos detrás de una pantalla de carga.

```mermaid
sequenceDiagram
    participant MW as 🖥️ MainWindow
    participant T as 🧵 __open_libraries
    participant SV as 🖥️ StartView
    participant NET as el sitio de la portada

    MW->>MW: __init__: proveedores, UserPersistence y su pin, fuentes, vistas y barra (sin colocar)
    MW->>MW: __open_libraries(): tapa la ventana con Theme.BG
    MW->>T: start_thread(_open)
    Note over MW: si tarda más de 0,4 s, «Abriendo tu biblioteca…»
    T->>T: load_animes() (DB_Animes.db)
    opt se arranca en manga, o has_mangas()
        T->>T: __open_manga(): importa gui.manga y abre DB_Mangas.db
    end
    T->>MW: after(0, __on_libraries_open) — insiste hasta STARTUP_ATTEMPTS veces
    MW->>MW: destroy() de lo que tapa, coloca la barra y navigate_to(START)
    MW->>SV: show_frame(): pinta lo guardado
    MW->>MW: a los 60 ms, ya dibujado, __request_home()
    MW->>NET: la portada del medio en uso, en un hilo
    NET-->>SV: set_connection(None, o por qué no contesta)
    opt han contestado
        SV->>SV: check_news() de cada biblioteca: §11 y [14 §4.8]
    end
```

**Notas**

- 🔴 **Quien no tiene ningún manga guardado no carga nada de ese modo**: `has_mangas()` mira la BD en modo de solo lectura.
- Se arranca en el último medio que se usó (`last_media_mode`), con la misma vista en los dos.
- 🔴 `__request_home()` va **después** del primer dibujado: Tk atiende lo que llega de un hilo antes que a dibujar.
- Lo que tapa la ventana lleva `fg_color=Theme.BG` ([regla R7](10-invariantes-y-trampas.md)) y se destruye, no se esconde.
- `__registry_default_provider_id` se captura **antes** de aplicar la preferencia guardada: es la referencia contra la que
  se mide si el desplegable está desviado ([13 §8](13-selector-de-proveedor.md)).
- La portada del anime ya no enseña la barra ni se pinta en el arranque: se ve al ir a ella, y si no ha llegado dice
  «Pidiendo los estrenos…». Su precarga (§2) la lanza `__on_recent_animes_reloaded()`.
- Todo lo de «Inicio», con sus medidas: [14 §7](14-manga.md).

---

## 2. Precarga de la info de los recientes

```mermaid
sequenceDiagram
    participant T as 🧵 daemon (__preload_recent_animes_info)
    participant MGR as AnimeProviderManager
    participant NET as animeav1.com
    participant ST as MainWindow.recent_animes

    loop por cada anime de recent_animes 
        T->>ST: ¿synopsis/genres/episodes ya rellenos?
        alt ya precargado
            T->>T: continue
        else
            T->>MGR: get_anime_info(anime.id)
            MGR->>NET: GET /media/{slug}  (3 intentos, timeout 5)
            NET-->>MGR: HTML con payload SvelteKit
            MGR-->>T: AnimeInfo completo
            T->>ST: recent_animes[index] = anime_info
        end
    end
```

📖 `main_window.py`. El código justifica la ausencia de `Lock`: asignar un
elemento de lista es atómico en CPython. ✅ Con AnimeAV1, los 20 recientes en serie tardan ~3 s (2,95 medidos el
2026-10-27, con la conexión reutilizada: [07 §1c](07-concurrencia-e-hilos.md)).

---

## 3. Clic en un anime → ficha de detalle

Hay **tres** caminos, según la vista. Desde el 2026-08-16 los tres son **asíncronos** y los tres
vuelven al hilo de Tkinter con `after(0, …)`; lo que cambia es **cómo se decide el proveedor**.

| Vista | Proveedor | Por qué |
|---|---|---|
| **3a** Recientes | el que trajo la portada (el `provider_id` del estreno) | el slug es suyo |
| **3b** Las 4 de estado | `provider_for_saved_anime()` — puede re-resolver por título | el slug es del proveedor que **guardó la fila** |
| **3c** Buscador | el que sirvió el resultado | el slug es de **ese** sitio |

**Y desde el 2026-09-01, con qué episodio se abre.** `open_saved_anime()` acepta `focus_episode=`
y `force_ascending=`, que solo usa **3b**: las tres acciones que prometen un episodio en su texto
dejan la ficha abierta por él. Eso es el [§12](#12-abrir-la-ficha-por-un-episodio-2026-09-01); aquí
no cambia nada más — sin esos parámetros el flujo es exactamente el de antes.

### 3a. Desde «Nuevos lanzamientos»

📖 `AnimeCatalogSource.open()` → `__open_recent()` (`gui/anime_source.py`). Si la precarga ya había completado el
estreno (sinopsis, géneros y episodios), la ficha se pinta **en el acto**. Si no, `__load_and_show()`: cursor de
espera, un hilo con `get_anime_info_with_provider(id, provider_id=el del estreno)` y vuelta con `after(0, …)`. Si todos
fallan, `show_anime_info_error()`, y **no** se abre con lo que había: su falta de datos es justo lo que trajo hasta aquí.

*(0.8.1)* Al volver se **reclama** con `main_window.claim_sheet()`: si entretanto se ha ido a otra vista, a otra ficha o al
manga, ni se pinta ni se avisa ([regla R32](10-invariantes-y-trampas.md)). Vale para las tres entradas de esta sección.

### 3b. Desde favoritos / finalizados / viendo / pendientes

📖 `open_saved_anime()` (`anime_window.py`). Las cuatro vistas se limitan a llamarlo.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant V as 🖥️ vista de estado
    participant MW as MainWindow
    participant T as 🧵 daemon (_load_and_show)
    participant MGR as AnimeProviderManager
    participant AW as AnimeWindowViewer

    U->>V: clic en el póster
    V->>MW: open_saved_anime(main_window, anime_id)
    MW->>MW: número = await_sheet(clave)#59; cursor="watch"
    MW->>MW: anime_record = get_anime_by_anime_id(anime_id)
    MW->>MW: provider_id, hay_desviación = provider_for_saved_anime(record.provider_id)
    Note over MW: sin desviación y con la ficha recién traída por el refresco<br/>(cached_info(), §11), se abre con ella y no se pide nada
    MW->>MW: update_idletasks()
    MW->>T: start_thread(_load_and_show)
    alt hay desviación (el desplegable difiere de la referencia)
        T->>MGR: resolve_anime_in_provider(referencia, provider_id)
        Note over T,MGR: 2 peticiones: buscar por título + traer la ficha
        alt resuelto
            MGR-->>T: AnimeInfo del proveedor elegido (OTRO slug)
        else no lo tiene
            T->>T: print y sigue por la vía normal
        end
    end
    opt no se resolvió
        T->>MGR: get_anime_info_with_provider(anime_id, provider_id=…)
    end
    T->>MW: after(0, _show, anime_info, served_by)
    alt claim_sheet(número)
        MW->>AW: AnimeWindowViewer(mw, anime_info, served_by, anime_record=anime_record)
    else el usuario ha ido a otro sitio
        MW->>MW: nada: ni ficha ni aviso
    end
```

🔴 **El `anime_record=` del último paso no es opcional.** Con el desplegable desviado, `anime_info.id`
es el slug de **otro** sitio; sin la fila, la ficha congelaría la identidad de persistencia sobre ese
slug ajeno, se mostraría como no guardada y el primer botón de estado insertaría una **fila
duplicada**. Es la [trampa 13](10-invariantes-y-trampas.md), y ocurrió de verdad durante la fase 4.

⚠️ Cuando el proveedor elegido **no tiene** el anime no se bloquea al usuario: se sigue por la vía
normal y la ficha muestra quién lo ha servido de verdad.

### 3c. Desde el buscador

📖 `AnimeCatalogSource.open()` → `__open_found()`. Igual que 3a en estructura, pero **arrastrando el `provider_id` del
resultado**, porque su `id` es el *slug* de **ese** sitio: sin eso se le pediría al predeterminado uno que puede no ser
suyo, y habría que esperar sus reintentos antes de que entrase el *fallback*.

🔴 Si el resultado está en la biblioteca —por *slug*, o por título con `find_saved_duplicate()`— se pasa también **su
fila** (`anime_record=`), que es lo que evita duplicarla ([trampa 13](10-invariantes-y-trampas.md)).

### 3d. Qué hace la ficha al mostrarse

```mermaid
sequenceDiagram
    participant AW as 🖥️ AnimeWindowViewer
    participant P as AnimesPersistence
    participant DB as DB_Animes.db
    participant FS as resources/images/*
    participant NET as red

    AW->>AW: display_anime_info()
    AW->>AW: main_window.clear_frame()
    AW->>P: get_anime_by_anime_id(persistence_anime_id)
    P->>DB: SELECT * FROM ANIMES WHERE anime_id = ?
    DB-->>P: fila | ninguna
    alt existe en BD
        AW->>AW: __is_saved = True#59; __saved_provider_id = record.provider_id
        opt la fila no declara proveedor
            AW->>P: update_anime_provider_id(id, persistence_provider_id)
            P->>DB: UPDATE ANIMES SET provider_id = ?
        end
        AW->>P: si la sirve el proveedor de la fila, trae episodios y len(episodes) difiere → update_anime_episodes()
        AW->>AW: episode_news.mark_seen(): lo que hay hoy deja de ser nuevo
        AW->>P: get_watched_episodes(id)
        AW->>AW: watched_status[ep.id] = ep.id in watched
    end
    AW->>AW: __display_anime_info()
    AW->>FS: __build_poster() → find_cached_poster_path(persistence_anime_id)
    alt póster en alguna de las 6 carpetas de estado/caché
        FS-->>AW: cover_or_placeholder() a 248 × 372
    else no está en ninguna
        AW->>AW: relleno con el icono del medio, y la ficha sigue pintándose
        AW->>NET: SheetPoster, en un hilo daemon: download_poster(persistence_poster_url), timeout 10
        NET-->>AW: after(0) → la carátula aparece con fade_label() si la etiqueta sigue viva
    end
    AW->>AW: __build_provider_block() → una línea, o dos si tu fila es de otro sitio
    AW->>AW: StatusButtons sobre la carátula · __build_seen_bar() · __build_tabs()
```

**El autorrelleno del proveedor ocurre aquí**, y **solo si la columna estaba a `NULL`**: si la fila
ya declara proveedor, cambiarlo es una decisión explícita del usuario (el botón «Actualizar a …»), no
algo que deba pasar por el hecho de abrir la ficha. Ver [04 §8](04-modelo-de-datos.md).

⚠️ El póster se pide con `__persistence_anime_info()`, no con `anime_info`: así sigue encontrando el
`{anime_id}.jpg` ya cacheado aunque se esté mostrando la ficha de otro proveedor.

**Desde el 2026-10-28 la lista de episodios vive en una pestaña** (`__build_tabs`), y lo que pinta
la ficha al mostrarse no sale a la red: la línea de temporadas de la cabecera y las pestañas
«Temporadas y relacionados» y «Te puede interesar» se montan con lo que ya trae `anime_info`. Lo que
piden a la red lo piden **al abrirse** ([§16](#16-la-pestaña-temporadas-y-relacionados-y-abrir-un-relacionado-2026-10-28)
y [§17](#17-te-puede-interesar-2026-10-28-por-género-2026-12-25)). *(0.6.0)* Lo mismo el panel «El manga» de la
derecha: abrir la ficha no pregunta nada, se busca al pulsar ([14 §6](14-manga.md)).

---

## 4. Marcar / desmarcar un episodio

📖 `anime_window.py`: `__toggle_episode_switch()` y `__set_episode_watched()`. Es el flujo más
delicado del proyecto. Todo en el hilo de Tk: es SQLite local. Reescrito el 2026-11-08 (trampa 5).

```mermaid
flowchart TD
    A["Usuario mueve el interruptor<br/>(CTkSwitch ya se ha movido solo)<br/>__toggle_episode_switch(ep_id)"] --> C{"marking_as_watched<br/>= not watched_status[ep_id]"}
    C -->|marcar| R{"¿tiene algún estado?<br/>library_status(fila de<br/>persistence_anime_id)"}
    R -->|"no: sin fila o<br/>los cuatro a 0"| W["add_to_watching()<br/>__confirm_save → update_anime_to_watching<br/>(identidad de persistencia, provider_id)<br/>→ pósters, listas del hub, contadores"]
    W -->|cancelado o falla| X["__refresh_episode_states()<br/>el interruptor vuelve a apagarse"]
    W -->|guardado| S
    R -->|sí| S
    C -->|desmarcar| S["__set_episode_watched(ep_id, marcar)"]

    S --> B{"¿ep_id en anime_info.episodes?"}
    B -->|no| B2["print error + return False"]
    B -->|sí| F["bd_watched = get_watched_episodes(id)"]
    F --> G{"marking_as_watched?"}
    G -->|sí| H["episodes_up_to = todos los eps ≤ ep_id<br/>en orden ASCENDENTE real<br/>episodes_after = vistos en BD > ep_id<br/><b>merged = unión</b>"]
    G -->|no| I["<b>merged = bd_watched - {ep_id}</b>"]
    H --> J["update_watched_episodes(id, merged)"]
    I --> J
    J -->|True| M["watched_status en memoria"]
    J -->|False: sin fila| N["memoria intacta"]
    M --> P["__refresh_episode_states() + __refresh_seen_bar()<br/>siempre: también deshace el interruptor si no se guardó"]
    N --> P
    P --> Q["si guardó y es marcar:<br/>push_last_watched_id() → banda «Retomar»"]
```

**Reglas que hay que respetar** (✅ verificado en la GUI sobre copia el 2026-11-08):

1. **Marcar es acumulativo**: marca todos los episodios **anteriores en orden real ascendente**, no
   los anteriores en pantalla. Es correcto tanto si la lista está ascendente como descendente.
2. **Los episodios posteriores ya vistos se conservan**.
3. **Desmarcar es unitario**: solo se quita ese episodio. Nunca crea fila.
4. **Marcar en un anime sin ningún estado lo pone antes en «Viendo»**: sin fila, o con fila y los
   cuatro estados a 0, que es lo que deja quitarlo de su última sección. Va por el mismo camino que el
   botón: aviso de duplicado por título (`__confirm_save()`, que no salta si la fila ya existe) e
   identidad de persistencia, nunca `anime_info.id` a secas (trampa 13). Si se cancela el aviso, no se
   guarda nada. Un favorito sin estado excluyente no se mueve. El usuario no recibe ningún aviso de que
   ha pasado a «Viendo»: lo dice el propio botón, encendido (decisión del 2026-11-08).
5. **La ficha cambia después de saber si se guardó**: `update_watched_episodes()` sigue devolviendo
   `False` sin fila (trampa 5).
6. **El reproductor no pasa por el interruptor**: el fin de episodio y «siguiente» llaman a
   `__mark_finished_episode()`, que comprueba la fila y **no la crea** (trampas 24 y 25).

---

## 5. Cambios de estado

📖 `anime_window.py` + `animesPersistence.py`. ✅ Máquina de estados verificada
completa sobre una copia de la BD.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant AW as 🖥️ AnimeWindowViewer
    participant P as AnimesPersistence
    participant DB as DB_Animes.db
    participant FS as resources/images/{estado}/

    U->>AW: el corazón, o una sección de la lista del pie (StatusButtons) → __toggle_status(WATCHING)
    AW->>AW: __confirm_save(WATCHING)
    AW->>P: update_anime_to_watching(__persistence_anime_info())
    P->>P: _set_status(info, WATCHING, True)
    P->>DB: SELECT * WHERE anime_id = ?
    alt no existe → INSERT
        Note over DB: episodes se guarda INVERTIDO (to_db_dict)
    else ya existe → UPDATE
        Note over P,DB: si provider_id estaba a NULL, se anota de paso
        Note over DB: is_watching=?, is_finished=0, is_pending=0
    end
    AW->>AW: flags locales + __after_status_change()
    AW-)FS: sync_saved_posters_async(persistence, info) — hilo daemon
    Note over FS: relee la fila; copia o descarga a las carpetas<br/>de sus estados activos y borra de las demás
```

**Tabla de transiciones** ✅ verificada (`animesPersistence.py`):

| Acción | `fav` | `watch` | `fin` | `pend` |
|---|---|---|---|---|
| `update_anime_to_favourite` | **1** | = | = | = |
| `update_anime_to_not_favourite` | **0** | = | = | = |
| `update_anime_to_watching` | = | **1** | **0** | **0** |
| `update_anime_to_not_watching` | = | **0** | = | `is_pending` previo |
| `update_anime_to_finished` | = | **0** | **1** | **0** |
| `update_anime_to_not_finished` | = | `is_watching` previo | **0** | **1** |
| `update_anime_to_pending` | = | **0** | **0** | **1** |
| `update_anime_to_not_pending` | = | = | = | **0** |

⚠️ **`remove_from_*` no crea el anime**. Si no está en BD, `…_not_watching` y `…_not_finished` devuelven `False`, y
`…_not_favourite` y `…_not_pending`, que son un `UPDATE` puro (`_update_flag`), ✅ devuelven `True` sin haber tocado
nada. `add_to_*` sí lo insertan (`_set_status`).

✅ **El póster sigue a la fila, no al botón** (desde el 2026-10-27, cierra B7). Tras cualquier
`add_to_*` / `remove_from_*`, `sync_saved_posters_async()` relee la fila en un hilo daemon y deja
el póster en las carpetas de los estados que **la BD** dejó activos, que no siempre son el del botón:
`remove_from_finished` lo pasa a *pendiente*, y la tabla de arriba tiene más casos así. Completa
antes de borrar, así que la imagen nunca desaparece. «Empezar» de «Pendientes» usa el mismo camino.
Ver [12 §4](12-deuda-tecnica-y-roadmap.md).

---

## 6. Buscar: por texto o por géneros

📖 `searchAnimes.py` (la vista, común a los dos medios) y `AnimeCatalogSource.search()`. El texto y los géneros no se
combinan: si hay texto, manda el texto.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant V as 🖥️ SearchButton
    participant C as AnimeCatalogSource
    participant T as 🧵 daemon
    participant MGR as AnimeProviderManager
    participant FS as resources/images/search

    U->>V: Entrar, una ficha de género, el orden o una página
    V->>V: __launch_search(página): generación + 1, vuelve arriba, vacía la rejilla
    V->>C: search(SearchRequest, on_page)
    C->>T: start_thread(_search)
    alt hay texto
        T->>MGR: search_animes_by_query(texto, página)
    else géneros
        T->>MGR: search_animes_by_genres_and_order(géneros, orden, página)
    end
    MGR-->>T: (List[AnimeInfo], última página)
    T->>FS: download_animes_poster() — ⚙️ 8 workers, y purga lo que ya no está en la lista
    T->>V: after(0, on_page, SearchPage)
    V->>V: descarta si la generación es vieja o la rejilla ya no existe
    V->>C: with_library(items) → el sello de lo que ya es tuyo
    V->>V: PosterGrid.extend() + Pager.set_pages()
```

- En el manga, `on_page` puede llegar **varias veces**, una por sitio, y la rejilla solo añade ([14 §4.6](14-manga.md)).
- **Toda búsqueda y todo cambio de página vuelven arriba** (2026-12-24): el paginador está al final, y la página
  nueva empezaría a verse por donde acababa la otra.
- La última búsqueda se conserva en `main_window.last_search_instance`.
- ✅ `last_page` real observado: 50 en AnimeAV1. Con dos géneros, AnimeAV1 los combina con **O**.

⚠️ Cuando todos los proveedores fallan, el wrapper devuelve `([], 1)` (`animeProviderMgr.py`): ese `1` es **una
constante**, no la última página real.

---

## 7. *(fundido con el §6 en la 0.6.0)*

---

## 8. Obtención de servidores de un episodio

✅ **Fuera del hilo de Tkinter desde el 2026-09-24** (fase 2 del reproductor): era la **deuda nº 1**
del roadmap y el último sitio de la GUI que salía a la red desde el hilo de la interfaz. Lo dispara el
usuario al pulsar la fila, abrir la ficha por un episodio
([§12](#12-abrir-la-ficha-por-un-episodio-2026-09-01)) y cambiar de episodio desde el reproductor
([§13](#13-reproducir-un-episodio-dentro-de-la-aplicación-2026-10-20)).

📖 `anime_window.py`.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant AW as 🖥️ AnimeWindowViewer
    participant T as 🧵 daemon (_fetch)
    participant MGR as AnimeProviderManager
    participant P as Proveedor de la ficha

    U->>AW: clic en la fila del episodio (EpisodeRow)
    AW->>AW: __toggle_servers_frame(ep)
    alt el hueco ya estaba abierto
        AW->>AW: destroy() + quitar su número de petición → plegado, sin red
    else
        AW->>AW: __open_servers_frame(ep)
        Note over AW: hueco con «Buscando servidores…», fila con la misma línea<br/>y un número de despliegue (__servers_request_seq)
        AW->>T: start_thread(_fetch)
        Note over AW: el bucle de eventos sigue libre: hueco máximo de 0,03 s ✅
        T->>MGR: get_anime_episode_servers(ep.anime, ep.id, provider_id=…, strict=True)
        MGR->>P: GET de la página del episodio
        P-->>MGR: [ServerInfo(server, url)]
        MGR-->>T: List[ServerInfo] (o [] si falla: el gestor no distingue)
        T->>AW: after(0, __show_servers, ep, número, servers)
        alt el número ya no coincide (plegado, redesplegado o lista repintada)
            AW->>AW: se descarta la respuesta
        else hay servidores
            AW->>AW: __server_url_map() numera repetidos («Desu 2») — regla R14
            AW->>AW: CTkSegmentedButton; los que no tienen resolutor llevan ↗
        else lista vacía
            AW->>AW: «Sin servidores» en la fila y «X no ha devuelto servidores…» en el hueco
        end
    end
    U->>AW: elige servidor → __play_video(ep, servidores, etiqueta) → §13
```

**Por qué `strict=True` y el `provider_id` de la ficha**: `ep.anime` es el *slug* del proveedor que
sirvió la ficha, así que pedirle los servidores a otro sitio con ese slug no devuelve nada útil
([trampa 13](10-invariantes-y-trampas.md)).

**Por qué un número y no un candado**: se pueden tener varios episodios desplegados a la vez, como
siempre. Cada despliegue lleva su número en `__servers_requests[episodio]`; plegar, redesplegar o
repintar la lista lo cambia o lo quita, y `__show_servers` descarta la respuesta cuyo número no
coincide. Así una respuesta lenta del episodio 3 nunca se pinta bajo el 5. ✅ Verificado con una
respuesta tardía forzada de 3 s.

⚠️ `server_button.set(None)` va **antes** de asignar el `command`, así que no
dispara la reproducción al construirse.

Desaparecieron con la fase 2 el `cursor="watch"` y el `messagebox` de «Sin servidores disponibles».
Abrir la ficha **entera** sigue parando el bucle **0,45-0,68 s**, pero eso es construir sus widgets en
el hilo de Tk, no red ([07](07-concurrencia-e-hilos.md)).

---

## 9. Descarga y purga de pósters

✅ Verificado end-to-end.

```mermaid
flowchart TD
    A["download_animes_poster(path, animes)<br/>utils.py"] --> B["os.makedirs si falta"]
    B --> C["current = set(os.listdir(path))"]
    C --> D["to_download = animes cuyo {id}.jpg NO está"]
    D --> E{"¿hay algo que bajar?"}
    E -->|sí| F["⚙️ ThreadPoolExecutor(max_workers=8)<br/>GET anime.poster (timeout 10)<br/>PIL.resize((248,372)) → {id}.jpg"]
    E -->|no| G
    F --> G["anime_ids = {id}.jpg de la lista ACTUAL"]
    G --> H["por cada fichero de current que NO esté en anime_ids:<br/>os.remove"]
    H --> I["errores → print 'No se pudo borrar…' + continue"]
```

**Hechos verificados**

| Hecho | Resultado |
|---|---|
| Tamaño en disco | **248×372 JPEG** (`POSTER_CACHE_SIZE`) 📖 |
| Segunda llamada con los mismos animes | **0,00 s**, `mtime` intacto — no se re-descarga |
| Llamada con la lista reducida | los pósters sobrantes **se borran** |

⚠️ **La purga es agresiva**: `download_animes_poster` se usa también para `resources/images/search`
(`AnimeCatalogSource.search()`, en `anime_source.py`), así que **cada búsqueda borra los pósters de la búsqueda anterior**.

⚠️ **La purga puede fallar en Windows** si algo tiene el fichero abierto (`PermissionError`). Está capturado, así que
solo imprime. Además ✅ en la caché real del usuario hay un huérfano `Chi.` (0 bytes) que `os.listdir` lista pero
`os.remove` no puede borrar (`WinError 2`) → **aviso en cada purga de esa carpeta**:

```
No se pudo borrar la imagen Chi.: [WinError 2] El sistema no puede encontrar el archivo
especificado: '…\resources\images\recent_animes\Chi.'
```

⚠️ El origen de ese fichero (un `anime.id` terminado en punto, que Windows no puede resolver) **no
está verificado**.

---

## 10. Migrar un anime guardado a otro proveedor *(2026-08-16)*

📖 `anime_window.py`. Es el **único flujo que reescribe la identidad de una fila** de la
biblioteca, y por eso es el que más comprobaciones lleva.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant AW as 🖥️ AnimeWindowViewer
    participant T as 🧵 daemon
    participant MGR as AnimeProviderManager
    participant P as AnimesPersistence
    participant FS as resources/images/*

    U->>AW: clic en «Actualizar a X»
    AW->>AW: target = __repair_target_provider_id()
    alt X ya sirve esta ficha
        AW->>AW: __confirm_and_migrate(self.anime_info, target)
        Note over AW: 0 peticiones: los datos ya están en pantalla
    else X es el seleccionado en la sidebar
        AW->>AW: await_sheet(clave)#59; cursor="watch"
        AW->>T: start_thread(_resolve)
        T->>MGR: resolve_anime_in_provider(referencia, target)
        MGR-->>T: AnimeInfo | None
        T->>AW: after(0, _resolved, …)
        alt None
            AW->>U: showinfo «X no tiene este anime»
            Note over AW: el anime sigue guardado como estaba
        else resuelto
            AW->>AW: __confirm_and_migrate(resuelto, target)
        end
    end

    AW->>P: get_anime_by_anime_id(persistence_anime_id)
    alt la fila ya no existe
        AW->>U: showinfo «ya no está guardado» y return
    end
    alt el anime_id destino ya lo ocupa otra fila
        AW->>U: showwarning «no se puede actualizar» y return
        Note over AW,P: sin UNIQUE, el UPDATE dejaría DOS filas del mismo anime<br/>(trampa 15)
    end
    AW->>U: askyesno con los cambios + «se conservan N episodios vistos»
    U-->>AW: sí
    AW->>T: start_thread(_migrate)
    T->>P: migrate_anime_identity(old_id, anime_info, target)
    P->>P: comprueba OTRA VEZ el destino ocupado
    P-->>T: True | False
    opt migrada
        T->>FS: __move_posters(...) → renombrar, o descargar si no había
    end
    T->>AW: after(0, _done, migrated)
    alt no se pudo
        AW->>U: showerror «No se pudo actualizar», aunque se haya ido de la ficha
    else sigue en la ficha: claim_sheet(número)
        AW->>AW: AnimeWindowViewer(mw, anime_info, target).display_anime_info()
    else ha ido a otro sitio
        AW->>AW: reload_shown_view(): la vista puede enseñar la fila vieja
    end
```

**Tres decisiones que se ven en el diagrama y conviene no revertir**:

1. **La comprobación del destino ocupado está en las dos capas.** En la GUI para poder **explicarla**;
   en persistencia porque `migrate_anime_identity` es pública y no puede fiarse de quien la llame.
2. **Al terminar se construye una ficha nueva**, no se retocan atributos. La identidad de persistencia
   se congela en el constructor y el resto de la clase la da por inmutable; mutarla a mano sería
   pedir la [trampa 13](10-invariantes-y-trampas.md) otra vez.
3. **Un fallo moviendo pósters no revierte la migración.** El peor caso es un recuadro gris hasta la
   próxima descarga; revertir una escritura de BD correcta por una imagen sería peor.

---

## 11. Refrescar los episodios guardados *(2026-09-01, ampliado el 2026-10-27)*

📖 `gui/episode_refresher.py` (`EpisodeRefresher`), sobre la cola de `gui/provider_queue.py`; las vistas lo piden con
`source.refresh()`. El del manga es `ChapterRefresher`, con la misma cola ([14 §4.8](14-manga.md)). Es el **único flujo que escribe en la biblioteca
sin que el usuario haya pedido nada**, y por eso es el más conservador de todos: solo toca una
columna, solo si el recuento cambia, y sin *fallback*.

**El problema que resuelve**: la columna `episodes` de una fila solo se reescribía al abrir su ficha
(`anime_window.py`). Un anime **en emisión** mentía hasta que entrabas en él: el capítulo que
salió el domingo no existía todavía para la biblioteca, así que la tarjeta decía «Lo has visto entero»
estando a uno de distancia ([regla R9](10-invariantes-y-trampas.md)). Hasta el 2026-10-27 solo lo
arreglaba la banda «Retomar», con su propio hilo (`__refresh_resume_episodes`, ya retirado).

**Quién lo pide**:

| Quién | Cuándo | Qué filas | Prioridad |
|---|---|---|---|
| `StartView.set_connection()`, por `check_news()` | al contestar la primera portada, sea del medio que sea, y después cada vez que se entra en «Inicio» (`show_frame()`) | «Viendo» + «Pendientes» | normal |
| `RecentAnimeButton` | al entrar | las ≤3 de la banda | `urgent=True` |
| `WatchingAnimeButton` | al entrar | todo «Viendo» | `urgent=True` |
| `PendingAnimeButton` | al entrar | todo «Pendientes», en el orden de pantalla | `urgent=True` |

```mermaid
sequenceDiagram
    participant V as 🖥️ Vista
    participant R as EpisodeRefresher
    participant T as 🧵 hilo del proveedor X
    participant MGR as AnimeProviderManager
    participant P as AnimesPersistence

    V->>V: pinta YA con lo guardado
    V->>R: refresh(filas, urgent=True)
    Note over R: con el Lock: se salta lo comprobado hace < 30 min,<br/>lo que está en curso, lo que no tiene provider_id<br/>y lo de un proveedor dado por caído.<br/>Lo urgente va delante de la cola de su proveedor
    opt el proveedor X no tenía hilo
        R->>T: start_thread(__work, X)
    end
    R-->>V: vuelve en ~1 ms

    loop mientras quede cola de X
        T->>MGR: get_anime_info_with_provider(id, provider_id=X, strict=True)
        MGR-->>T: (AnimeInfo | None, X)
        alt sin respuesta o sin episodios
            Note over T: no se escribe nada.<br/>2 fallos seguidos → X caído 30 min, se vacía su cola
        else con episodios
            T->>T: guarda la ficha para cached_info()
            T->>R: after(0, __apply, tarea, ficha)
        end
    end
    Note over T: cola vacía → el hilo termina

    R->>P: get_anime_by_anime_id(id) — ya en 🖥️
    alt la fila ya no está, es de otro proveedor o tiene el mismo recuento
        Note over R: no se escribe nada
    else difiere
        R->>P: update_anime_episodes(id, episodes)
        Note over P: SOLO la columna episodes.<br/>watched_episodes, estados y rating intactos
        R->>P: get_anime_by_anime_id(id)
        R->>V: cada suscriptor(fila releída)
        V->>V: si sigue en pantalla: update_item() en el sitio
    end
```

**Decisiones que conviene no revertir**:

1. **Ninguna vista espera a la red.** Pintan con lo guardado y se corrigen solas; `refresh()` solo
   encola. ✅ Entrar en «Viendo» cuesta lo mismo que en `develop` (414-511 ms frente a 414-471).
2. **El primer refresco va cuando ya ha contestado una portada, no en el arranque.** Así no retrasa nada, y cuando el
   usuario entra en «Viendo» lo normal es que el dato ya esté al día y no haya nada que corregir
   delante de él. Lo que sí hay que evitar es meterlo en `MainWindow.__init__` o en el hilo de carga.
3. **Un hilo por proveedor, no un hilo por lote.** Dentro de un sitio, de una en una; entre sitios,
   en paralelo. ✅ Medido el 2026-10-26: una fila de AnimeAV1 o JKAnime tarda 0,2-0,35 s, y una de
   AnimeFLV, **9,2 s en fallar**. En lote, una fila de AnimeFLV retrasaba todas las demás.
4. **Cada resultado se aplica en cuanto llega**, no al terminar la cola.
5. 🔴 **`strict=True`, al revés que `open_saved_anime()`** (§3b). Aquí se escribe en la biblioteca sin
   que el usuario lo pida, y con *fallback* el mismo *slug* puede existir en otro sitio con otra cuenta
   de episodios ([trampa 14](10-invariantes-y-trampas.md)): quedarse con el dato viejo es recuperable,
   guardar el de otro anime no.
6. **Se relee la fila antes de escribir.** Entre la petición y la respuesta, la fila pudo borrarse o
   reapuntarse con «Actualizar a X»; el dato solo vale para el proveedor al que se le pidió.
7. **Se compara el recuento, no las listas.** Basta para «ha salido un capítulo».
8. **Se repinta, no se recrea**, y se busca por `anime_id`, no por posición. `ResumeCard`, `AnimeRow`
   y `SidePanel` tienen `update_item()`; `AnimeRow` crea la barra o la píldora si la fila no las
   tenía. Recrear releería el póster del disco y haría parpadear la lista (y costaría lo de B13).
9. **«Pendientes» no se reordena mientras la miras.** La fila se moverá en la siguiente visita.

**La ficha cacheada.** El refresco hace exactamente la petición que hará `open_saved_anime()` al
pulsar la fila, así que guarda la ficha y la ofrece con `cached_info(anime_id, provider_id)` mientras
siga fresca y sea del mismo proveedor. Devuelve una **copia** (5 ms con 1 180 episodios), porque
`AnimeWindowViewer` reordena `anime_info.episodes` en el sitio. No se usa con el desplegable
desviado: ahí hay que re-localizar por título. ✅ One Piece abre en 772 ms en vez de ~1 060; el resto
es construir la ficha.

⚠️ **La escritura sobrevive a que la vista se vaya.** Si el usuario cambia de vista mientras se piden
los datos, `__apply()` **igualmente persiste**, y cada suscriptor comprueba `winfo_exists()` antes de
repintar: la próxima visita leerá el dato bueno.

*(0.7.0)* **Antes de escribir se anota hasta qué episodio se conocía** (`EpisodeNews.note_known()`): si no, todo lo de un anime
del que no se sabía nada saldría como nuevo ([14 §7.4](14-manga.md)). Y «Reintentar» perdona a los sitios dados por caídos
(`ProviderQueue.forget_failures()`).

⚠️ **No se refresca «Finalizados»**, a propósito: lo terminado casi nunca crece, y serían 24
peticiones más por arranque.

---

## 12. Abrir la ficha **por un episodio** *(2026-09-01)*

📖 `anime_window.py`: `__focus_on_episode()` y `__scroll_to_episode()`.
No es un flujo nuevo de red: es el **§3 con un parámetro más**. Lo que cambia es lo que pasa
*después* de pintar la ficha.

**El problema que resuelve**: tres botones prometían un episodio concreto en su propio texto
—«Episodio N →» y «Seguir por el N» en «Viendo», «Empezar» en «Pendientes»— y los tres llevaban al
**anime**. El usuario aterrizaba arriba del todo y tenía que bajar, encontrar la fila y pulsarla para
que aparecieran los servidores.

**Quién lo pide y con qué**:

| Acción | `focus_episode` | `force_ascending` |
|---|---|---|
| «Episodio N →» (`watchingAnimes.py`) | `resume_progress()` | no |
| «Seguir por el N» (`watchingAnimes.py`) | idem — **mismo callback** | no |
| «Empezar» (`pendingAnimes.py`) | `resume_progress()` | **sí** |

🔴 **«Viendo» no fuerza el orden y «Empezar» sí, y no es un descuido.** El corte de 25 episodios
(trampa 6) se aplica **sobre la lista tal y como llega**: con One Piece por el 1164 de 1176, servido
de mayor a menor el episodio entra en los 25 que se pintan, y forzarlo a ascendente lo dejaría fuera.
En «Empezar» el episodio es el primero, así que ascendente es justo lo que hace falta para que detrás
vayan el 2 y el 3.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant V as 🖥️ Vista (Viendo / Pendientes)
    participant T as 🧵 daemon
    participant W as 🖥️ AnimeWindowViewer
    participant MGR as AnimeProviderManager

    U->>V: pulsa la píldora
    Note over V: resume_progress(record) → el mismo número que dice el botón
    V->>T: open_saved_anime(anime_id, focus_episode=N, force_ascending=?)
    T->>MGR: get_anime_info_with_provider(...)
    MGR-->>T: AnimeInfo
    T->>W: after(0, _show) → AnimeWindowViewer(..., focus_episode=N)
    opt force_ascending y la lista llega descendente
        Note over W: replace(anime_info, episodes=sorted(...))<br/>sobre una COPIA: el AnimeInfo puede ser el cacheado del hub
    end
    W->>U: ficha pintada entera
    W->>W: after(FOCUS_DELAY_MS=50, __focus_on_episode)

    Note over W: los 50 ms dan un turno al bucle para que la ficha se pinte<br/>entera antes de medir dónde cae la fila (los servidores ya van en 🧵, §8)

    alt el proveedor no lista ese episodio
        Note over W: se anota por consola y la ficha se queda como está
    else está entre los 25 que se pintan
        W->>W: __toggle_servers_frame(episodio) → §8
    else está FUERA del corte de 25
        W->>W: __display_episodes([episodio]) + botones anterior/siguiente
        Note over W: y el número se escribe en «Ir al episodio…»:<br/>es el mismo estado al que se llega buscándolo a mano
        W->>W: __toggle_servers_frame(episodio) → §8
    end
    W->>W: __scroll_to_episode() — otra vez al llegar los servidores, porque el hueco crece
    opt la fila y sus servidores NO caben en lo que se ve
        W->>U: content_frame desplazado hasta la fila
    end
```

**Los dos finales que no son el bueno**, y los dos son silenciosos a propósito:

- **La ficha ya no está**: entre el `after` y su disparo caben 50 ms, y cambiar de pestaña destruye el
  cuerpo de la lista. Se comprueba `winfo_exists()` y se abandona.
- **El proveedor no lista ese episodio**: la biblioteca puede ir por delante de lo publicado. No es un
  error — la ficha se abre normal y queda la línea por consola.

⚠️ **`__focus_episode` se consume**: `__focus_on_episode()` lo pone a `None` en su primera línea. Es
una **acción de apertura**, no un estado de la ficha; sin eso, cualquier repintado futuro volvería a
desplegar servidores por su cuenta.

⚠️ **El desplazamiento solo ocurre si hace falta.** Se compara la fila —y el marco de servidores que
le acaba de nacer debajo— contra lo que se está viendo, y si cabe entero no se toca nada. Desplazar
siempre tiraba fuera el póster y la sinopsis en el caso de «Empezar», donde el episodio 1 ya se veía.
🔴 `CTkScrollableFrame` **no expone el desplazamiento** en customtkinter 5.2.2: hay que ir a su
`_parent_canvas` ([regla R10](10-invariantes-y-trampas.md) para el resto de sorpresas de medir un
widget de esta librería).

⚠️ **Para que esto llegue a ejecutarse hubo que arreglar antes `AnimeRow`**: su píldora nunca había
ejecutado su propio `command` ([regla R11](10-invariantes-y-trampas.md)). Dos de los tres botones de
la tabla pasan por ahí.

---

## 13. Reproducir un episodio dentro de la aplicación *(2026-10-20)*

📖 `anime_window.py` (bloque «Reproductor acoplado»), `video_player.py` entero,
`main_window.py` y `APIs/resolvers/`. ✅ Recorrido en pantalla en las fases 3, 4 y 5 del
plan del reproductor: AnimeAV1 por `HLS` (zilla) y MP4Upload, JKAnime
por Desu y Magi, también desde el `.exe`.

Aquí aparece un **cuarto hilo**: 🎞️ = **`MPVEventHandlerThread`**, el hilo propio de `python-mpv`
donde llegan sus eventos ([trampa 23](10-invariantes-y-trampas.md)).

**Lo que no se negocia**: si algo falla —no hay resolutor, el resolutor no puede, mpv no carga o el
medio da error—, **el episodio se abre en el navegador**, que es lo que hacía la aplicación antes de
este flujo.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant AW as 🖥️ AnimeWindowViewer
    participant MW as 🖥️ MainWindow
    participant T as 🧵 daemon (_resolve)
    participant R as registry
    participant VP as 🖥️ VideoPlayer
    participant M as 🎞️ mpv
    participant BR as Navegador

    U->>AW: pulsa un servidor (lista de la ficha o columna del panel)
    AW->>AW: __play_video(ep, servidores, etiqueta)
    opt primer servidor de esta ficha
        AW->>MW: show_player_frame(self)
        Note over MW: player_frame a la fila 0, content_frame a la fila 1:<br/>la ficha se queda debajo y encoge
        AW->>VP: VideoPlayer(on_error, on_started, on_end, …) — sin mpv todavía
        Note over AW: si no se puede montar → webbrowser.open(url) y fin
    end
    AW->>VP: stop_media() + show_loading(«Cargando las librerías del reproductor» si libmpv no se ha cargado, si no «Cargando el episodio N»)
    AW->>T: start_thread(_resolve) con número de petición
    opt libmpv sin cargar (mpv_load_finished() es False)
        T->>T: load_mpv() — segundos con una copia nueva de la DLL (regla R24), con el cerrojo de la carga
        T->>AW: after(0, __show_episode_loading) → «Cargando el episodio N», si la petición sigue siendo la última
    end
    T->>R: registry.resolve(url_del_embed)
    R-->>T: MediaSource(url, headers, kind, expires_at) o None
    T->>AW: after(0, __on_media_resolved, número, source)
    alt número viejo (se pidió otra cosa entretanto)
        AW->>AW: se descarta
    else source es None
        AW->>BR: __fall_back_to_browser() → webbrowser.open + tarjeta
    else
        AW->>VP: play(source)
        VP->>VP: __ensure_mpv(): MPV(wid=superficie) la primera vez (load_mpv() ya está hecho y vuelve al instante)
        VP->>M: user_agent, http_header_fields, play(url)
        M-->>VP: start-file · playback-restart · time-pos (a una cola o a atributos)
        loop cada POLL_MS = 100 ms
            VP->>VP: __poll() recoge la cola en 🖥️ y repinta la barra
        end
        VP->>AW: on_started → «REPRODUCIENDO» en la columna y en la fila
    end
    alt llega al final (eof-reached, o end-file con reason 0)
        VP->>VP: __reach_end(): ¿faltan más de 15 s? → es un corte → on_error
        VP->>AW: on_end → __on_player_ended()
        AW->>AW: __mark_finished_episode(): solo si el anime tiene fila
        AW->>VP: show_message("Has terminado el episodio N", ✓ franja, ✕, botones)
    else error (end-file con reason 4)
        VP->>AW: on_error → __fall_back_to_browser() → navegador + tarjeta
    end
```

**Cuatro cosas que el diagrama no dice**:

- 🔴 **`load_mpv()` no se llama nunca en el hilo de Tk** (desde el 2026-10-30). La primera carga de
  una copia nueva de `libmpv-2.dll` —un `.exe` recién compilado o descomprimido— la revisa el
  antivirus entera: ✅ **5-13 s** medidos, y en el hilo de Tk dejaban la ventana **congelada 8,1 s**
  con la tarjeta de «Cargando» sin girar. Ahora la hace el hilo del resolutor antes de resolver, y el
  mayor hueco del bucle de Tk es **0,26 s** (0,39 en el `.exe`), lo que ya costaba montar el panel.
  Con la DLL ya revisada, «Cargando las librerías» se ve ~0,3 s la primera vez de cada sesión
  ([regla R24](10-invariantes-y-trampas.md)).
- **Marcar como visto escribe en la biblioteca real**, y es una decisión del usuario (2026-10-20,
  punto 1 del plan). Solo si el anime **ya tiene fila** —nunca crea una—, con la **identidad de la
  fila guardada** (`persistence_anime_id`, [trampa 13](10-invariantes-y-trampas.md)) y la semántica
  acumulativa de siempre ([trampa 7](10-invariantes-y-trampas.md)). Si ya estaba visto, no se
  reescribe, pero la franja «Marcado como visto · N de M» sale igual.
- **La tarjeta del navegador ofrece otro servidor**: «Ver aquí con X», con el primero de los que
  tienen resolutor y **no** se han intentado ya (`__failed_servers`). «Seguir en el navegador» cierra
  el panel.
- **La ✕ de la tarjeta de fin** retira solo el aviso y deja a la vista el último fotograma, gracias a
  `keep-open=yes` ([trampa 24](10-invariantes-y-trampas.md)). Play pasa a «repetir», que recarga el
  medio.

### 13b. Episodio anterior y siguiente

Lo disparan los dos botones de la barra, «Siguiente episodio» de la columna y «Ver el episodio N+1»
de la tarjeta de fin. Todos acaban en `__play_episode()`. **Avanzar** —los dos «siguiente», el de
la barra y el de la columna— marca antes como visto el episodio que se deja, con la misma regla
que al terminarlo (`__mark_finished_episode()`: solo si el anime tiene fila, y acumulativo).
«Ver el episodio N+1» no lo necesita: el fin ya lo marcó.

```mermaid
sequenceDiagram
    participant AW as 🖥️ AnimeWindowViewer
    participant T as 🧵 daemon (_load)
    participant MGR as AnimeProviderManager
    participant R as registry

    AW->>AW: __adjacent_episode(id, ±1) — por número real, entre TODOS los episodios
    AW->>AW: pliega la fila del que sonaba, despliega la del nuevo (se pinta sola si está fuera del corte de 25)
    AW->>T: start_thread(_load) con número de petición
    opt libmpv sin cargar (lo normal es que §13 ya lo hiciera)
        T->>T: load_mpv() y después la tarjeta del episodio, como en §13
    end
    T->>MGR: get_anime_episode_servers(..., strict=True)
    T->>AW: after(0, __show_servers, …) — la MISMA respuesta rellena el hueco de la fila
    loop el mismo nombre de servidor primero, luego los demás con resolutor
        T->>R: resolve(url) — una petición por servidor, sin reintentos
    end
    T->>AW: after(0, __on_episode_resolved, …)
    alt no hay servidores
        AW->>AW: tarjeta «No hay servidores para el episodio N» con «Volver a la ficha»
    else ninguno se resolvió
        AW->>AW: navegador con el preferido; los intentados no se ofrecen como alternativa
    else
        AW->>AW: play(source) — como en §13
    end
```

«Anterior» y «siguiente» van por **orden real de número** (el mayor menor / el menor mayor), no por
posición en la lista, así que el orden ascendente o descendente del proveedor no los afecta. Navegan
**en cualquier estado**: cargando, reproduciendo, en la tarjeta del navegador o con el episodio
terminado.

### 13c. Pantalla completa y cierre

- **Entrar** (botón de la barra): la ficha llama a `MainWindow.enter_player_fullscreen()`, que
  **no** usa `-fullscreen` y conserva el botón de la barra de tareas
  ([trampa 28](10-invariantes-y-trampas.md)), y a
  `VideoPlayer.set_fullscreen(True)`, que cambia la barra fija por la **flotante**: un `Toplevel` sin
  marco que se oculta a los 5 s junto con el cursor ([trampa 29](10-invariantes-y-trampas.md)).
  `Esc`, Espacio, ← y → van con `bind_all` y solo mientras dura; el clic sobre el vídeo pausa o
  reanuda ([trampa 27](10-invariantes-y-trampas.md)).
- **Cerrar el reproductor** pasa siempre por `MainWindow.close_panel()` (`close_player()` es lo mismo), que llama al
  `close_player()` del dueño. Lo disparan «← Volver a la ficha», «Seguir en el navegador», **cambiar
  de vista** (`clear_frame()` lo llama primero) y **cerrar la ventana** (`WM_DELETE_WINDOW`). Así mpv
  nunca se queda sonando debajo de otra vista. ✅ Tras cerrar solo queda `MainThread`.

---

## 14. Flujos documentados en otro sitio

- **Cambio de tema claro/oscuro** (`main_window.py`) → [06 §9](06-gui-y-vistas.md).
- **Semántica interna del fallback entre proveedores** → [05 §5](05-proveedores-y-scraping.md).
- **Serialización de `episodes` y `watched_episodes`** → [04 §4](04-modelo-de-datos.md).
- **Buscar dentro de la biblioteca** (`SavedSearch`) → [06 §7](06-gui-y-vistas.md).
- Los flujos de la 0.5.0 van **después** de esta sección (§15-§18), para no renumerar.

---

## 15. Recorrer la franquicia y completar formatos *(2026-10-28, versión 0.5.0)*

📖 `gui/franchise_service.py` (`FranchiseService`, en `MainWindow.franchise_service`). Sin interfaz:
lo usa la pestaña «Temporadas y relacionados» (§16). Los sitios solo dan relaciones **de un salto**
(la S1 de Kusuriya ve la S2, no la S3), así que la línea principal entera cuesta una petición por
temporada.

```mermaid
sequenceDiagram
    participant AW as 🖥️ Ficha (pestaña)
    participant FS as FranchiseService
    participant T as 🧵 hilo de la llamada
    participant L as lock del proveedor X
    participant MGR as AnimeProviderManager

    AW->>FS: request_franchise(anime_info, X, callback)
    FS->>T: start_thread(__walk_and_deliver)
    FS-->>AW: vuelve en el acto
    T->>T: walk_franchise(): mete la ficha de partida en la caché
    loop hacia atrás por PREQUEL, luego hacia delante por SEQUEL
        T->>T: closest_related(): con varias, la de año más cercano
        alt página en caché (proveedor, slug)
            Note over T: 0 peticiones
        else falló hace < 2 min
            Note over T: no se repite: la línea se corta, interrupted=True
        else
            T->>L: adquiere; espera hasta 0,5 s desde la anterior a X
            T->>MGR: get_anime_relations(slug, X) — strict=True
            MGR-->>T: ficha ligera | None
            T->>L: suelta
        end
        Note over T: ciclo → corta (visitados) · 25 entradas → truncated=True
    end
    T->>AW: after(0, callback, FranchiseLine) si la ventana existe
    AW->>AW: descarta si ya no está en pantalla
```

**`request_formats(anime_info, X, callback)`** hace lo mismo para los relacionados que no son la
línea, en su propio hilo y **en paralelo** al recorrido. Por cada uno, en este orden: el formato que
trae la relación → el de su página si está en la caché → **deducido del título**
(`deduce_format_from_title`: Película > OVA > ONA > Especial > Serie, por palabras; sale con
`deduced=True` y se pinta con borde discontinuo) → y, para lo que siga sin formato, **una sola**
petición a un proveedor con `RELATIONS_CARRY_FORMAT` (hoy JKAnime) con **el mismo slug**. Esa página
se descarta si allí es otro anime (`title_similarity` < 0,75, [05 §5b](05-proveedores-y-scraping.md)),
y sus relacionados se emparejan por slug o por título. Lo que aporte lleva las siglas de ese proveedor.

| Qué | Dónde | Valor |
|---|---|---|
| Tope de la línea, contando el anime pedido | `MAX_LINE_LENGTH` | 25 |
| Separación entre peticiones al mismo proveedor | `REQUEST_SPACING_S` | 0,5 s |
| Una página que falló no se repite durante | `RETRY_FAILED_AFTER_S` | 2 min |
| Caché de páginas | `(proveedor, slug)`, toda la sesión | sin tope |

✅ Medido el 2026-10-28 (scratchpad `live_franchise.py`): Kusuriya desde S1, **2 GET** (0,95 s); desde
S2 y S3 después, **0**; SnK (7 temporadas) **6 GET**, 3,6 s; los formatos de SnK, **1 GET** a JKAnime;
sin red, 3,03 s (los reintentos de AnimeAV1, [trampa 30](10-invariantes-y-trampas.md)) y una línea
`interrupted`. Ningún 403.

⚠️ **El servicio no numera peticiones**: la ficha descarta lo que llegue tarde con
`__is_on_screen()`. Y las versiones **síncronas** (`walk_franchise`, `find_formats`) son para scripts:
la GUI no debe llamarlas desde el hilo de Tk.

`known_franchise_ids(anime_info, X)` es la tercera pieza, **sin red**: los slugs de la franquicia que
ya se conocen —los relacionados directos y, de cada uno cuya página esté en la caché, los suyos—. La
usa «Te puede interesar» (§17) para quitar la franquicia.

---

## 16. La pestaña «Temporadas y relacionados», y abrir un relacionado *(2026-10-28)*

📖 `anime_window.py`: `__build_tabs`, `__build_season_links`,
`__build_relations_tab`, `__open_related`, `BackLink` (`gui/sheet_history.py`).

**Al abrir la ficha no sale nada a la red** (✅ medido: 0 peticiones en las cuatro fichas de
referencia). Con lo que ya trae `anime_info.related`, la ficha pinta:

- la **línea de temporadas** en la cabecera («◀ Temporada anterior» / «Temporada siguiente ▶», con la
  píldora del estado de tu fila), solo si hay precuela o secuela;
- la **barra de pestañas** con «Episodios» construida, y «Temporadas y relacionados» **solo añadida**
  si `related` no está vacío. `TabBar` construye el cuerpo de una pestaña **la primera vez que se
  abre** (`builder(body, tools)`).

```mermaid
sequenceDiagram
    participant U as Usuario
    participant AW as 🖥️ Ficha
    participant FS as FranchiseService (§15)
    participant T as 🧵 hilo de pósters

    U->>AW: abre «Temporadas y relacionados»
    AW->>AW: __build_relations_tab(): carrusel con lo conocido (anterior · actual · siguiente)<br/>+ grupos de «otros» con el formato instantáneo
    AW->>FS: request_formats(...) — si hay «otros»
    AW->>FS: request_franchise(...) — si hay precuela o secuela
    AW->>T: __load_posters(): disco → memoria de sesión (120 PIL) → red
    FS-->>AW: after(0) → __on_franchise_line(): el carrusel entero
    FS-->>AW: after(0) → formatos y siglas
    T-->>AW: after(0) → set_poster() de cada tarjeta viva
```

**Abrir un relacionado** (tarjeta, carrusel o enlace de la cabecera) — `__open_related(slug, título)`:

1. Construye el historial: `history + [SheetVisit(title, reopen)]`: el título y **cómo volver a abrirla**, por su pestaña.
2. Busca la fila: por `anime_id` y, si no, `find_saved_duplicate(get_all_animes(), título)` (regla R19).
3. **Guardado** → `after(0, open_saved_anime(..., history=history))`: se abre **su fila**, como desde
   «Viendo» (trampa 13).
4. **No guardado** → hilo daemon con `get_anime_info_with_provider(slug, provider_id, strict=True)`
   —el slug es de este proveedor—; la respuesta se descarta si el usuario ha ido a otro sitio (R32).

La ficha nueva abre **siempre en «Episodios»** (P2) con «← Volver a <título>» arriba. **Volver**
reconstruye la anterior llamando al `reopen` de su `SheetVisit`, que lleva dentro su `AnimeInfo` y su fila: **0 peticiones**, también en «Episodios». Cambiar de vista por la barra lateral crea
una ficha sin historial: la cadena desaparece sola, sin estado en el hub.

**Tarjeta de fin** (§13): al terminar el **último** episodio de una temporada con secuela, ofrece
«Empezar <secuela>», que cierra el reproductor y la abre con `__open_related(..., focus_episode=1,
force_ascending=True)`.

---

## 17. «Te puede interesar» *(2026-10-28; por género, 2026-12-25)*

📖 `RecommendationsTab` (`gui/components/recommendations_tab.py`), que usan las dos fichas y no sabe de proveedores ni de AniList.
Los géneros que se proponen los prepara `gui/genre_offers.py` con las reglas de `APIs/metadata/genre_rules.py`; qué se aparta lo
decide cada ficha (`__judge_recommendations()`).

**Al construir la ficha, sin red**: si ningún género de la obra se puede filtrar en el sitio, **no hay pestaña**.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant T as 🖥️ RecommendationsTab
    participant H as 🧵 hilos
    participant AL as AniList
    participant S as Sitio

    U->>T: abre la pestaña
    T->>T: 3 fichas y 4 carátulas vacías
    T->>H: find_offer()
    H->>AL: por id, o por título si no lo hay
    alt contesta en 2,5 s y es la obra sin duda
        AL-->>T: géneros ordenados y hasta 3 propuestas
    else falla, tarda, no la conoce o duda
        T->>T: los del sitio, en su orden
    end
    T->>T: coloca las fichas, una sola vez
    T->>H: search(géneros, 1), con número de petición
    H->>S: una página
    S-->>T: after(0, __on_found): descarta si no es la última petición
    opt la propuesta da menos de 8 y no hay más páginas
        T->>H: la siguiente; si ninguna llega, la que más dio
    end
    T->>T: 4 carátulas con sello
    U->>T: pulsa una ficha
    T->>T: la enciende y vacía las carátulas ya
    T->>H: 300 ms después, search(los nuevos, 1)
```

**Qué caracteriza a una obra** (`rank_genres()`): nota × rareza × 0,85 si su sitio no le pone ese género.

- AniList puntúa las **etiquetas** (`Super Power` 90), pero no los **géneros** (`Sports`, sí o no). Un género toma la nota de su etiqueta
  más fuerte: Deportes, la de `Athletics`; Misterio, la de `Detective`. Sin ninguna, 60.
- **La rareza** baja Drama y Acción, que tiene la mitad de las obras y no distinguen nada. Es la parte de las 300 más conocidas que
  tiene cada género, por medio. 🔴 Se cuenta **con** las etiquetas de spoiler: sin ellas, Tragedia parecía rarísima y ganaba siempre.
- 🔴 **Una etiqueta que destripa nunca descubre un género**: solo cuenta si el sitio ya lo enseña en la ficha. No basta con quitarlas:
  `Super Power` es spoiler en Dandadan. Ecchi, Yaoi y Yuri tampoco se descubren.
- Uno que el sitio no pone entra desde 70.

**Quién es la obra**: el manga, por el id guardado o por `pick_manga()`; el anime, por el `malId` de AnimeAV1 o por
`pick_certain_anime()`, que ante dos iguales **no elige** (`pick_anime()`, la del puente, se queda con la más popular).

- **Qué se cruza** lo dice `can_combine()`: ManhwaWeb y MangaDex, todos los que quieras y como mucho una demografía; LeerCapitulo, género + tema + demografía; JKAnime, género +
  demografía; AnimeAV1 y AnimeBBG, uno. Al pulsar uno que no cabe se va lo que estorba, no todo.
- **Peticiones**: una a AniList, y ninguna si ya se sabe; una búsqueda, dos si tras apartar no llegan a cuatro, y hasta tres si la pareja
  da muy poco. Cinco clics seguidos son una. Volver a algo ya buscado, ninguna.
- **Vacío no es fallo**: `None` ha fallado y `[]` no hay. El gestor de anime no los distingue: de un género siempre hay algo, así que vacío es
  un fallo; de dos, se mira si el sitio contesta por el primero.
- **Lo que se quita**: lo **finalizado** (P4), la propia obra y su franquicia conocida. Lo guardado se busca por slug y luego por título
  (`find_saved_duplicate`), y lo demás lleva su sello, como en «Buscar» (`library_status()`).
- **Abrir una recomendación** es el mismo `__open_related()` de §16: fila guardada si la hay.
- **Cambiar el desplegable** es `restart()`: otra búsqueda por los mismos géneros.

⚠️ 2026-12-25, cuántas de las ocho primeras recomiendan también los lectores de AniList, antes → ahora: ManhwaWeb 9 → 20 con «Manga» y 0 → 5 con
«Todos», en 18 obras; JKAnime 4 → 12 y AnimeAV1 1 → 21, en 10. Pocas obras y un solo día: vale para comparar una regla con otra, no
como tasa de acierto. ✅ Con red, de abrir la pestaña a ver las carátulas, 0,3-0,5 s. Se prueba con `gui_generos.py`.

---

## 18. Cambiar de vista con la página conservada *(2026-10-28, cierra B13)*

📖 `main_window.py`: `ViewPage`, `show_view()`, `clear_frame()`. Hasta el 2026-10-28 cada cambio de
vista destruía y rehacía todos sus widgets (226-466 ms).

```mermaid
sequenceDiagram
    participant U as Usuario
    participant V as 🖥️ Vista
    participant MW as MainWindow
    participant P as AnimesPersistence

    U->>V: pulsa su destino en la barra
    V->>P: lee lo de siempre (filas, estrenos…)
    V->>V: calcula su firma con lo leído
    V->>MW: show_view(self, firma)
    MW->>MW: clear_frame(): cierra el reproductor, esconde las páginas (grid_remove), destruye la ficha
    alt la página existe y la firma coincide
        MW->>MW: la vuelve a colocar, yview_moveto(0)
        MW-->>V: None
        V->>V: solo refresh(urgent=True) de EpisodeRefresher si le toca
    else
        MW->>MW: vacía la página (o la crea, width=1, height=1) y guarda deepcopy(firma)
        MW->>MW: update_idletasks() si aún mide 1 px (trampa 35)
        MW-->>V: la página
        V->>V: construye en ella, como antes en content_frame
    end
```

**La invalidación es la firma, no un aviso.** Ningún camino de escritura tiene que acordarse de
invalidar: si cambió algo, la BD ya no coincide con lo pintado y la vista se reconstruye.

| Lo que cambia | Qué se reconstruye al volver |
|---|---|
| Un estado desde la ficha | las vistas cuyo contenido cambia (✅ a Pendiente: Favoritos, Pendientes, Finalizados y Buscar; Viendo se reutiliza) |
| «Empezar» en Pendientes | Viendo y Pendientes |
| Fin de episodio en el reproductor | Viendo y la banda de Nuevos lanzamientos |
| Refresco de episodios (`EpisodeRefresher`) | la fila se repinta **en el sitio**, también con la vista oculta; la entrada siguiente reconstruye |
| «Actualizar a X» (`migrate_anime_identity`) | las vistas donde está la fila |
| Calificar en Favoritos, cambiar el orden, buscar | nada: lo hace la propia vista, y no entra en la firma |

| Vista | Firma |
|---|---|
| Nuevos lanzamientos | los estrenos y su subtítulo (`HomeState`) + los `LibraryItem` de «Retomar» |
| Favoritos · Finalizados · Pendientes | la tupla de sus `LibraryItem` (llevan la ruta del póster) |
| Viendo | lo anterior + últimos vistos (deciden el panel lateral) + avisos (`LibraryNotice`, solo en el manga) |
| Inicio | lo **pintado**, no lo leído: lo que llega de la red cambia textos en su sitio ([14 §7.5](14-manga.md)) |
| Buscar | `(anime_id, título, proveedor, 4 estados)` de toda la biblioteca (deciden los sellos) |

**Se conserva** al volver el texto del buscador local y su filtro, y la página del paginador; el
desplazamiento **no** (siempre arriba, como antes). ✅ Medido: 37-136 ms al volver, frente a 226-466
([12 §4](12-deuda-tecnica-y-roadmap.md), B13).

---

## 19. Pasar del anime al manga, y al revés *(2026-12-23, versión 0.6.0)*

📖 `MainWindow.set_mode()`, `__open_manga()` y `enter_media()`.

1. **La primera vez**, la barra cambia en el acto, la página dice «Abriendo tu biblioteca de manga…» y un hilo importa
   `gui.manga.manga_hub`, abre `DB_Mangas.db` y registra los sitios. De vuelta en Tk, `MangaHub.build_context()` crea
   las vistas y se enseña la que se haya pulsado entretanto. ✅ Lo tuyo, a la vista en 454 ms.
2. **Después**, `set_mode()` cierra el panel abierto, cambia el `MediaContext` de la barra y enseña la portada de ese
   medio, que estaba conservada. ✅ 109-148 ms.
3. `enter_media()` cambia de medio **para abrir una ficha**: sin enseñar ninguna vista y sin pedir la portada. En la barra solo
   queda marcada la vista desde la que se abre, si la hay también en ese medio ([14 §6.6](14-manga.md)).

El medio se guarda en `last_media_mode` y es en el que se arranca. 🔴 Quien pinte algo que llega de un hilo mira antes
`main_window.current_media`.
