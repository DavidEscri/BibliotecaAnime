# 07 — Concurrencia e hilos

| | |
|---|---|
| **Fecha** | 2026-10-28 · rama `release/0.5.0` · último commit de código **`7bbbb3c`**. **§1 reanclada entera** contra ese árbol; §6 y §7 lo están contra `f3fc229` |
| **Última revisión** | 2026-12-24 (**hilos que congelan**): §1e y una regla en §3. Antes, 2026-11-08 (**citas a trampas**): las citas a [10](10-invariantes-y-trampas.md) siguen su renumeración (37 trampas), y las de las trampas que pasaron a [05](05-proveedores-y-scraping.md) o a [09 §6m](09-verificacion-y-pruebas.md) apuntan allí. Antes, 2026-10-30 (**el reproductor no congela la ventana**): **§1f nuevo** —`load_mpv()` sale del hilo de Tk a los hilos #13 y #14, bajo un cerrojo, y por qué no se precarga ([regla R24](10-invariantes-y-trampas.md))—, y una regla más en §3. Ningún hilo nuevo. Antes, 2026-10-28 (**versión 0.5.0**): **22 hilos** (eran 17): dos de `FranchiseService` (#18 y #19) y tres de la ficha (#20 pósters de las pestañas, #21 abrir un relacionado no guardado, #22 «Te puede interesar»); **§1d nuevo**, el estado compartido de `FranchiseService` (un `Lock` + uno **por proveedor** que turna y espacia las peticiones); **§1e nuevo**, la congelación por `Font.__del__` en otro hilo ([regla R20](10-invariantes-y-trampas.md)); §2 gana las vistas **ocultas** que siguen recibiendo repintados. Antes, 2026-10-27 (**conexiones por hilo**, B16): **§1c nuevo** — AnimeAV1 y los pósters piden con `thread_session()`, una `requests.Session` **por hilo** y sin cookies, que reutiliza la conexión dentro de cada hilo y **no comparte nada entre hilos**; reglas nuevas en §3. Ningún hilo nuevo. Antes, 2026-10-27 (**refresco de episodios**): los hilos del refresco de episodios pasan a `EpisodeRefresher`: **como mucho uno por proveedor**, que muere al vaciar su cola, con el estado bajo un `Lock` y la escritura de vuelta en Tk. Antes, 2026-10-21 (**auditoría de rendimiento**): **C1 resuelta en el arranque** —la portada, el aviso sin estrenos y la barra de progreso se pintan ya en el hilo de Tk; antes la portada se construía desde el hilo daemon y tardaba **860-1 000 ms** en vez de ~200—, y **sale del hilo de Tk el último acceso a la red**, que no estaba contado: el póster de la ficha cuando no está en disco (hilo **#17**). Antes, 2026-10-20 (**reproductor in-app**): **C5 resuelta** —la petición de servidores salió del hilo de Tk el 2026-09-24 y ya **ningún** sitio de la GUI sale a la red desde él—; **16 hilos** (eran 13: tres nuevos de la ficha, para servidores, resolución y cambio de episodio) **más el de eventos de mpv**, que no es nuestro y tiene su propia regla (§1b, [trampa 28](10-invariantes-y-trampas.md)); `after()` pasa de 11 a **28**; §7 gana `WM_DELETE_WINDOW`, que no existía. ⚠️ El commit `cbd2721` (comentarios, −400 líneas) había desplazado todas las anclas de §1 y §6. Antes, 2026-09-01 (**abrir la ficha por un episodio**): **C5 sube de gravedad** — la petición de servidores ya no la dispara solo el usuario, la dispara también abrir la ficha desde «Viendo» o «Pendientes»; el `after(50 ms)` que lo envuelve es una tirita, no el arreglo. Antes, 2026-09-01 (**refresco de la banda «Retomar»**): hilo nuevo en la portada, y **§1, §2 y §6 reancladas enteras contra el código real** — la mitad de las líneas que citaban se habían movido con el rediseño y tres hilos del inventario **ya no existían**. Antes, 2026-08-31 (**fondo de la pantalla de carga**): anclas de `main_window.py` reverificadas en §1, §2 y §4 (iban ~29 líneas desplazadas) y `place_forget()` corregido a `destroy()` en C1; las de #5 a #13 **siguen sin verificar**. Antes, 2026-08-16 (**columna `provider_id`**): hilos a **13** (eran 8) y `after()` a **10** (eran 4); **C2 resuelta** — los 4 puntos que abren una ficha pintan ya en el hilo de Tk. C5 sigue viva |
| **Cubre** | `src/gui/main_window.py`, `src/gui/anime_window.py`, `src/gui/franchise_service.py`, `src/gui/episode_refresher.py`, `src/gui/components/video_player.py`, `src/gui/sidebarButtons/**`, `src/utils/utils.py`, `src/utils/http_session.py` |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

> **Aviso de honestidad**: este documento describe **lo que hay**, no lo que debería haber. Varias de
> las prácticas listadas violan la regla «nada de Tk fuera del hilo de UI». Se documentan porque
> están en producción y funcionan en la práctica, no porque sean correctas. **No las repliques en
> código nuevo.**

---

## 1. Inventario de hilos

📖 Todos los `threading.Thread` del proyecto:

✅ **Reanclados de cero el 2026-10-20**, con `git grep -n "threading.Thread"` sobre `f3fc229`. Son
**16**: los 13 del 2026-09-01 —desplazados, ninguno desaparecido— más **tres de la ficha** que trajo
el reproductor (#12, #13 y #14). ⚠️ «Ninguno hace red en el hilo de Tk» era cierto de los hilos,
pero no de la ficha: si el póster no estaba en disco, lo bajaba **en el hilo de Tk** hasta el
2026-10-21, cuando pasó a ser el **#17**. Son **17**.
⚠️ **Y tampoco era cierto de los botones de estado**: los cuatro `add_to_*` bajaban el póster en el
hilo de Tk hasta el 2026-10-27, cuando pasó a hacerlo el **#16** (B7).
🆕 **Reanclados otra vez el 2026-10-28** sobre `7bbbb3c`: la 0.5.0 añade **cinco** (#18-#22). Son **22**.

| # | Dónde | Línea | Objetivo | Vuelve con `after`? |
|---|---|---|---|---|
| 1 | `main_window.__reload_recent_animes` | `:577` | `__reload_recent_animes_worker` — recarga al cambiar de proveedor | ✅ |
| 2 | `main_window.__on_recent_animes_reloaded` | `:619` | `__preload_recent_animes_info` tras la recarga | — |
| 3 | `main_window.show_loading_screen` | `:686` | `download_images_and_show_animes` — solo BD, red y disco; avisa del progreso con un callback | ✅ 🆕 (antes ❌, C1) |
| 4 | `main_window.__on_startup_loaded` 🆕 | `:731` | `__preload_recent_animes_info`, ya desde el hilo de Tk | — |
| 5 | `recentAnimes.__on_anime_click` | `:209` | `_load_and_show` (ficha) | ✅ |
| 6 | `EpisodeRefresher.refresh` 🆕 | `episode_refresher.py`, `refresh()` | `__work`: **uno por proveedor**, que termina al vaciar su cola. Lo piden la portada (al arrancar y al entrar), «Viendo» y «Pendientes» | ✅ |
| 7 | `searchAnimes.__launch_search` | `:351` | `_search` — busca **y baja las carátulas** en el mismo hilo | ✅ |
| 8 | `searchAnimes.__on_anime_click` | `:593` | abrir la ficha de un resultado | ✅ |
| 9 | `anime_window.open_saved_anime` | `:466` | abrir un anime **de la biblioteca** | ✅ |
| 10 | `anime_window.__repair_to_target_provider` | `:1293` | localizar el anime en el proveedor destino | ✅ |
| 11 | `anime_window.__confirm_and_migrate` | `:1376` | migrar la fila + mover/bajar pósters | ✅ |
| 12 | `anime_window.__toggle_servers_frame` | `:2574` | 🆕 `_fetch` — **servidores de un episodio** (cierra C5) | ✅ |
| 13 | `anime_window.__play_video` | `:2776` | 🆕 `_resolve` — `registry.resolve()` del servidor pulsado. 🆕 2026-10-30: antes, **`load_mpv()`** si libmpv no se ha cargado (§1f) | ✅ (dos `after` si carga libmpv) |
| 14 | `anime_window.__play_episode` | `:2854` | 🆕 `_load` — servidores del episodio de al lado **y** su resolución, en serie; antes, `load_mpv()` si hace falta (§1f) | ✅ (dos `after`; tres si carga libmpv) |
| 15 | `utilsButtons.SavedAnimeSearch.search` | `:149` | búsqueda web que completa a la local | ✅ |
| 16 | `anime_window.sync_saved_posters_async` 🆕 | `:327` | `_sync` — releer la fila y poner sus pósters en las carpetas de sus estados, **bajo `_POSTER_SYNC_LOCK`**. La llaman los ocho botones de estado de la ficha y «Empezar» de «Pendientes»; sustituye a `pendingAnimes.__cache_poster_async` (2026-10-27, B7) | — |
| 17 🆕 | `anime_window.__build_poster` | `:952` | `_download` — el póster de la ficha, **solo si no estaba en disco** | ✅ |
| 18 🆕 | `FranchiseService.request_franchise` | `franchise_service.py:170` | `__walk_and_deliver` — recorre la línea principal; **uno por llamada** (al abrir «Temporadas y relacionados») | ✅ (si la ventana existe) |
| 19 🆕 | `FranchiseService.request_formats` | `franchise_service.py:186` | `__formats_and_deliver` — formatos de los relacionados, como mucho **una** petición al otro proveedor; en paralelo al #18 | ✅ (si la ventana existe) |
| 20 🆕 | `anime_window.__load_posters` | `:1977` | `_work` — los pósters de una tanda de tarjetas (carrusel, «otros», recomendaciones), uno detrás de otro: disco → memoria de sesión (`_RELATED_POSTERS_LOCK`) → red | ✅ (una entrega por póster) |
| 21 🆕 | `anime_window.__open_related` | `:1674` | `_load` — la ficha de un relacionado **no guardado**, `strict=True` al proveedor de la ficha. Con número de petición y `__is_on_screen()` | ✅ |
| 22 🆕 | `anime_window.__request_recommendations` | `:2039` | `_search` — «Te puede interesar»: búsqueda por géneros `strict=True`. Con número de petición | ✅ |

> 🆕 **#12, #13, #14, #21 y #22 llevan número de petición.** ⚠️ **#18 y #19 no**: `FranchiseService`
> no numera, y quien lo llama (la ficha) descarta lo que llegue con ella ya fuera de pantalla.
> Cada uno compara, ya en el hilo de Tk, el número
> con el que salió contra el último pedido, y si no coincide **no pinta nada**: un despliegue plegado,
> un servidor cambiado o un episodio saltado antes de que llegue la respuesta
> ([03 §8 y §13](03-flujos-de-ejecucion.md)). Es la misma idea que la generación de la recarga de
> recientes (#1).

Más **dos `ThreadPoolExecutor(max_workers=8)`** para pósters:

| Dónde | Línea |
|---|---|
| `utils.download_animes_poster` | `:136` |
| `utils.download_images_progress` | `:196` |

### 1b. El hilo que no es nuestro: eventos de mpv 🆕 *(2026-10-20)*

`python-mpv` arranca su propio hilo, **`MPVEventHandlerThread`**, al crear el núcleo
(`VideoPlayer.__ensure_mpv`, `video_player.py:748`). Ahí llegan los observadores de propiedades
(`time-pos` a 13-24 por segundo, `duration`, `pause`, `eof-reached`) y los callbacks de evento
(`start-file`, `playback-restart`, `end-file`). ✅ Medido en la fase 0.

🔴 **Regla propia, más estricta que la del resto**: desde ese hilo **no se llama a Tk, ni con
`after()`**. Los callbacks solo **asignan atributos** o **meten en una `queue.Queue`**, y
`VideoPlayer.__poll()` (`:816`) los recoge cada `POLL_MS` = 100 ms en el hilo de la interfaz. El
motivo es el cierre: `after()` desde otro hilo espera a que Tk lo atienda, y `terminate()` desde Tk
espera a que acabe ese hilo ([trampa 23](10-invariantes-y-trampas.md)).

Al cerrar el reproductor (`close()` → `terminate()`, 0,01 s) **no queda ningún hilo de mpv vivo**. ✅
Comprobado en las fases 3 y 4: tras «← Volver a la ficha», cambiar de vista o cerrar la ventana, solo
queda `MainThread`.

### 1c. Conexiones HTTP: una sesión por hilo 🆕 *(2026-10-27, B16)*

`utils/http_session.py` expone **`thread_session()`**: la `requests.Session` del hilo que llama,
guardada en un `threading.local` y creada la primera vez. La usan `_fetch` de AnimeAV1 y las cuatro
descargas de pósters de `utils.py`; todas conservan su `timeout`.

- **Por qué por hilo**: requests no garantiza que una `Session` sea segura entre hilos, y piden a la
  vez la precarga, la ficha, la búsqueda, `EpisodeRefresher` y los 8 *workers* de pósters. Con una
  por hilo **no hay estado compartido nuevo**: ni cerrojos ni pool común.
- **Sin cookies** (`DefaultCookiePolicy(allowed_domains=[])`): la sesión las recibe pero no las
  guarda ni las reenvía, así que cada petición se comporta como el `requests.get` suelto de antes y
  lo único que se aprovecha es la conexión. ✅ Comprobado contra jkanime.net, que pone tres.
- **Muere con su hilo**: no hay que cerrarla. Los *workers* de un `ThreadPoolExecutor` viven lo que
  dura esa descarga, así que cada lote abre **una conexión por worker**, no una por póster.

**A quién le sirve**: a los hilos que piden **varias cosas seguidas al mismo sitio**. ✅ Medido el
2026-10-27 en la app real sobre una copia de `resources/`, tres arranques antes y tres después:

| | Antes | Después |
|---|---|---|
| Handshakes TCP + TLS a `animeav1.com` (28 peticiones) | 28 | **3** — uno por hilo: arranque, precarga y refresco |
| Media por petición a `animeav1.com` | 181 ms | **146 ms** (−19 %) |
| Precarga de las 20 fichas de la portada (#4) | 3 769 ms | **2 951 ms** (−22 %) |
| Refresco de las 7 filas de AnimeAV1 (#6) | 2 368 ms | **1 678 ms** |
| Handshakes a `cdn.animeav1.com` (20 pósters, pool de 8) | 20 | **8** |
| Media por póster · fase de pósters del arranque | 66 ms · 321 ms | **38 ms · 246 ms** |

⚠️ **A quién no**: un hilo que hace **una sola** petición —abrir una ficha (#5, #8, #9), pedir
servidores (#12), una búsqueda (#7)— abre su conexión igual que antes, porque su sesión nace y muere
con él. Compartir la conexión **entre** hilos exigiría un adaptador común, que es justo el estado
compartido que se evitó. Y los ~90 ms por petición que se estimaron el 2026-10-21 **no se
reprodujeron**: ahorrar el handshake vale ~35 ms con esta red.

**Fuera, a propósito**: la `Session` de la ficha de **JKAnime** —necesita guardar las cookies del
CSRF ([05 §3b](05-proveedores-y-scraping.md))—, el resto de JKAnime y la comprobación de
disponibilidad del manager —una petición por hilo, no ganan nada—, **AnimeFLV** —en desuso— y los
**resolutores**, que llevan cabeceras distintas por hoster y la capa no importa nada de `utils/`
([05 §9](05-proveedores-y-scraping.md) y [trampa 22](10-invariantes-y-trampas.md)).

> 🆕 **El hilo #6 es el primero que sale a la red por datos que ya están guardados.** Los otros doce
> traen algo que el usuario acaba de pedir; éste corrige una fila de la biblioteca por su cuenta al
> entrar en la portada ([03 §11](03-flujos-de-ejecucion.md)). De ahí sus dos precauciones propias:
> `strict=True` —sin *fallback*— y no escribir nunca si el proveedor devuelve una lista vacía.
>
> **Los #5 y #8 son antiguos que se arreglaron**, no nuevos: `recentAnimes` ya tenía hilo pero pintaba
> desde él, y `searchAnimes.__on_anime_click` **no tenía hilo** —hacía la petición en el hilo de
> Tkinter y la ventana se congelaba—. Los dos pasan ahora por `after(0, …)`.
>
> ⚠️ **El #13 no vuelve con `after`, y no le hace falta**: no toca ningún widget. Baja un JPEG y ya;
> mientras tanto `find_cached_poster_path()` sigue encontrando la imagen en `pending/`.

Todos los hilos son **daemon**: al cerrar la ventana mueren sin limpieza. ✅ Verificado: la app se
cierra sin colgarse.

---

### 1d. `FranchiseService`: el segundo estado compartido fuera del reproductor 🆕 *(2026-10-28)*

📖 `gui/franchise_service.py`. Después de `EpisodeRefresher`, es el segundo sitio de la GUI con estado
que tocan varios hilos a la vez: la caché de páginas `(proveedor, slug) → AnimeInfo`, los fallos
recientes y la hora de la última petición a cada proveedor.

- **`__lock`** (un `threading.Lock`) protege la caché y los fallos. Se suelta antes de salir a la red.
- **Un lock por proveedor** (`__provider_locks`, creado con `setdefault` bajo `__lock`) **turna** las
  peticiones a un mismo sitio y las **espacia** 0,5 s (`REQUEST_SPACING_S`), también entre recorridos
  distintos. Dentro del turno se vuelve a mirar la caché: si otro hilo acaba de bajar la misma página,
  no se pide dos veces. Dos proveedores distintos van **en paralelo**.
- **De vuelta al hilo de Tk** solo con `after(0, …)`, y solo si la ventana existe; un `RuntimeError`
  (la ventana se cerró) se traga. ⚠️ En un script sin `mainloop()` ese mismo `RuntimeError` hace que el
  callback no llegue nunca ([09 §6m](09-verificacion-y-pruebas.md)).
- **No numera peticiones.** Es la ficha la que descarta lo que llega tarde, con `__is_on_screen()`.
- Las llamadas síncronas (`walk_franchise`, `find_formats`) corren en el hilo que llama: **nunca desde
  el de Tk**.

### 1e. Lanzar un hilo justo después de destruir widgets puede congelar la aplicación 🔴 🆕 *(2026-10-28)*

✅ Reproducido y diagnosticado con `faulthandler` durante la fase 4 de la 0.5.0
([regla R20](10-invariantes-y-trampas.md)). Un widget de CustomTkinter **sin `font=`** crea un
`CTkFont` propio en un ciclo de referencias con él; al destruirlo, la fuente la libera el recolector
**en el hilo en el que toque**. Si es un hilo que el de Tk acaba de crear, su `Font.__del__` espera al
de Tk para llamar a Tcl, mientras el de Tk espera en `Thread.start()` a que ese hilo arranque. **Se
bloquean los dos**, sin error y con la CPU a 0.

**Regla**: `font=Theme.font(...)` en todo widget de CustomTkinter, aunque no tenga texto. ✅ Desde el
2026-10-29 (B18) no queda ninguno sin ella; uno nuevo sin `font=` reabre el riesgo.

🆕 *(2026-12-24, 0.5.3)* **Con las imágenes pasa lo mismo, y ahí no hay `font=` que valga**: el
`CTkImage` de un widget destruido suelta su `PhotoImage` donde actúe el recolector. Los **22** hilos de
§1 se lanzan ya con `start_thread()` y el de mpv se crea dentro de `collector_paused()`
([regla R28](10-invariantes-y-trampas.md)). ⚠️ Las tablas de §1 siguen citando `threading.Thread`.

### 1f. Cargar libmpv: fuera del hilo de Tk, y aun así no del todo aislado 🔴 🆕 *(2026-10-30)*

La primera carga de una copia nueva de `libmpv-2.dll` la revisa el antivirus: ✅ **4,5-13 s**. En el
hilo de Tk dejaba la ventana congelada 8,1 s al pulsar el primer servidor en un `.exe` recién
compilado ([regla R24](10-invariantes-y-trampas.md)). Ahora la hacen los hilos **#13** y **#14** antes
de resolver, y la ficha enseña «Cargando las librerías del reproductor» hasta que acaban.

- `load_mpv()` va bajo **`_mpv_load_lock`**: si dos peticiones llegan a la vez, la segunda espera a la
  primera **en su hilo**. `mpv_load_finished()` lee los dos globales **sin el cerrojo**, para que la
  ficha pueda preguntar desde el hilo de Tk sin esperar.
- `VideoPlayer.__ensure_mpv()` sigue llamando a `load_mpv()` desde el hilo de Tk, pero solo llega ahí
  después de que el hilo la haya hecho: vuelve al instante.
- ⚠️ **Mientras dura, el cargador de Windows bloquea cualquier otra carga de DLL del proceso.** Si el
  hilo de Tk cargara una DLL nueva en ese intervalo, se congelaría igual. ✅ Con la ficha real no pasa:
  el mayor hueco del bucle de Tk fue 0,26 s (0,39 en el `.exe`), lo que ya costaba montar el panel.
  **No precargues libmpv dentro del proceso**: solo cambias de sitio el riesgo. Si alguna vez hace
  falta, que sea un **proceso hijo**.

## 2. Qué corre en qué hilo

✅ Anclajes reverificados el 2026-09-01 contra `704e894`.

| Operación | Hilo | Anclaje |
|---|---|---|
| `mainloop()` y todos los callbacks de widget | 🖥️ UI | `app.py:14` |
| Animación del GIF (`after(100, …)`) | 🖥️ UI | `main_window.py:453-458` |
| Carga inicial de la BD (`load_animes`) | 🧵 daemon | `main_window.py:467` → `528-541` |
| `get_recent_animes()` | 🧵 daemon | `main_window.py:468` |
| Descarga de pósters de recientes | ⚙️ pool (8) | `utils.py:179` |
| Precarga de fichas de recientes | 🧵 daemon | `main_window.py:500-526` |
| Clic en anime **desde recientes** | 🧵 daemon → `after(0,…)` ✅ | `recentAnimes.py:223-250` |
| **Refresco de episodios guardados** | 🧵 daemon por proveedor → `after(0,…)` ✅ 🆕 | `episode_refresher.py` (`__work`) |
| Clic en anime **desde las 4 vistas de estado** | 🧵 daemon → `after(0,…)` ✅ | `open_saved_anime` (`anime_window.py:241-308`) |
| Clic en anime **desde el buscador** | 🧵 daemon → `after(0,…)` ✅ | `searchAnimes.py:605-613` |
| Búsquedas del buscador (**y sus carátulas**) | 🧵 daemon → `after(0,…)` ✅ | `searchAnimes.py:348-359` |
| Búsqueda dentro de las vistas de estado | 🖥️ UI (local) + 🧵 daemon (web) → `after(0,…)` ✅ | `utilsButtons.py:172-176` |
| **Servidores de un episodio** | 🧵 daemon → `after(0,…)` ✅ 🆕 *(2026-09-24)* | `anime_window.py:1739-1769` |
| **Resolver el medio** de un servidor | 🧵 daemon → `after(0,…)` ✅ 🆕 | `anime_window.py:1963-1971` |
| Eventos del reproductor (posición, fin, error) | 🎞️ mpv → cola → 🖥️ sondeo de 100 ms ✅ 🆕 | `video_player.py:779-830` |
| Marcar como visto **al terminar** un episodio | 🖥️ UI (en `on_end`) ✅ 🆕 | `anime_window.py:2106-2145` |
| Recarga de recientes al cambiar de proveedor | 🧵 daemon → `after(0,…)` ✅ | `main_window.py:355-400` |
| **Migrar una fila a otro proveedor** | 🧵 daemon → `after(0,…)` ✅ | `anime_window.py:1159-1174` |
| Todas las escrituras de estado en BD | 🖥️ UI (desde callbacks) | `anime_window.py:1356-1417` |
| Descarga/borrado de pósters por estado | 🖥️ UI ⚠️ | `anime_window.py:1357, 1315, 1325…` |
| **Mover/rebajar pósters al migrar** | 🧵 daemon ✅ | `anime_window.py:1176-1197` |
| **Escritura de `episodes` desde el refresco** | 🖥️ UI (dentro del `after`) ✅ 🆕 | `episode_refresher.py` (`__apply`) |

> 🆕 **La última fila es deliberada.** La petición va en el hilo, pero el `UPDATE` se hace **ya en el
> hilo de Tkinter**, dentro del `after(0, …)`: así la relectura de la fila, la escritura y el
> repintado de las vistas suscritas pasan en el mismo turno y no puede colarse nada entre medias
> ([03 §11](03-flujos-de-ejecucion.md)). Son tres consultas a SQLite local, no red.
>
> 🆕 **`EpisodeRefresher` es el único sitio con estado compartido entre hilos fuera del reproductor**
> (2026-10-27): colas por proveedor, filas en curso, marcas de «comprobado», fallos y fichas
> cacheadas, todo bajo un `threading.Lock`. Los hilos no tocan Tk ni la BD; si la ventana ya se
> cerró, el `after()` lanza `RuntimeError` y el hilo termina.
>
> 🆕 **El buscador ya no tiene hilos «malos»**: sus tres hilos con ❌ (C1) —los del frame de carga con
> GIF— desaparecieron con el rediseño. Hoy sus dos hilos vuelven los dos por `after(0, …)`, y el de la
> búsqueda **baja también las carátulas** antes de volver, para no dejar esa descarga en el hilo de UI.

> 🆕 **Las cuatro filas ⚠️ del 2026-08-07 están cerradas.** Tres se cerraron con la columna
> `provider_id` (los clics de las vistas de estado y del buscador, y la búsqueda dentro de las
> vistas), y la cuarta —**los servidores de vídeo**, C5— con la fase 2 del reproductor, el
> 2026-09-24. Lo que sigue en el hilo de Tk es SQLite local y la descarga de pósters por estado.

> 🆕 **Vistas ocultas** (2026-10-28, B13): desde que las vistas se conservan, una vista que no está a
> la vista **sigue viva**. Sus suscripciones a `EpisodeRefresher` la repintan oculta (los widgets
> existen, `winfo_exists()` da `True`), y la búsqueda web de `SavedAnimeSearch` que llegue con ella
> oculta pinta en ella. Es lo correcto: al volver, ya está al día. Lo que **no** sigue vivo es la
> ficha, que se destruye al salir; por eso sus hilos comprueban `__is_on_screen()` además del número
> de petición.

---

## 3. Reglas para código nuevo

### ✅ SÍ

1. **Toda petición HTTP va en un hilo daemon.** Patrón de referencia: `recentAnimes.py:223-250`.
2. **Para volver al hilo de UI, usa `self.after(delay, callback)`.** Es lo que hacen las animaciones
   de GIF (`main_window.py:453-458`).
3. **Comprueba `widget.winfo_exists()` antes de tocar un widget desde un callback diferido.**
   El frame puede haberse destruido. Ejemplo bueno: `EpisodeRefresher.__apply()` comprueba la
   ventana, y cada vista suscrita comprueba **sus** widgets —fila, panel, cabecera— por separado.

   ```python
   def _apply(fresh_episodes):          # ya en el hilo de Tkinter
       if not self.main_window.winfo_exists():
           return                        # la ventana se cerró: no hay nada que hacer
       for anime_id, episodes in fresh_episodes:
           ...                           # la escritura en BD SÍ se hace igualmente
           if not resume_band.winfo_exists():
               continue                  # la banda se fue: solo se salta el repintado
   ```

   ⚠️ El GIF de carga (`main_window.py:453-458`) es el otro ejemplo, pero **el del buscador ya no
   existe**: el rediseño se llevó su frame de carga.

4. **Guarda el `Thread`, no el resultado de `.start()`** (ver §4, carrera C4).
5. 🆕 **Si la respuesta puede llegar tarde y pintar donde ya no toca, numérala.** Un contador que
   sube con cada petición y una comparación al volver, como `__servers_request_seq` y
   `__play_request_seq` en la ficha (§1, #12-#14).
6. 🆕 **Con una biblioteca que llama desde su propio hilo (mpv), cola y sondeo**, no `after()`
   (§1b).
7. 🆕 **Para pedir a un sitio, `thread_session().get(...)` con `timeout`** (§1c). Pídela en cada
   llamada, no la guardes en un atributo: así nunca acaba usándola otro hilo.
8. 🆕 *(2026-10-28)* **`font=` en todo widget de CustomTkinter**, aunque no tenga texto (§1e,
   [regla R20](10-invariantes-y-trampas.md)).
9. 🆕 *(2026-10-28)* **Un servicio que reparte peticiones a un sitio, turnadas y espaciadas por
   proveedor**, como `FranchiseService` (§1d): un lock por proveedor, y la caché revisada otra vez
   dentro del turno.

10. 🆕 *(2026-12-24)* **`start_thread()` para lanzar cualquier hilo desde el de Tk** (§1e,
    [regla R28](10-invariantes-y-trampas.md)).

### ❌ NO

1. **No hagas HTTP en el hilo de Tkinter.** Congela la ventana entera. Desde el 2026-09-24 **no
   queda ningún sitio que lo haga**; que siga así.
2. **No añadas `time.sleep()` en el hilo de UI.** Ver §5.
3. **No crees ni configures widgets desde un hilo daemon** en código nuevo, aunque el código
   existente lo haga.
4. **No asumas que `winfo_width()` es correcto** justo después de crear un widget: devuelve `1`
   hasta el primer dibujado.
5. 🆕 **No compartas una `requests.Session` entre hilos**, y no uses `thread_session()` donde hagan
   falta cookies: no las guarda. Si un sitio las exige, una `Session` propia que viva lo que dura la
   operación, como la ficha de JKAnime (§1c).
6. 🆕 *(2026-10-30)* **No cargues una DLL pesada en el hilo de Tk**, ni la primera vez: el antivirus
   puede tardar segundos en revisarla. Tampoco la precargues en otro hilo del proceso esperando que no
   moleste (§1f).

---

## 4. Condiciones de carrera conocidas

### C1 — Widgets Tk manipulados desde hilos daemon 📖 ✅ *(resuelta 2026-10-21)*

> ✅ **Resuelta el 2026-10-21.** El arranque deja en el hilo daemon solo la BD, la red y el disco;
> el progreso llega por un callback que pinta la barra con `after(0, …)`, y retirar la pantalla de
> carga, el aviso y `show_frame()` van en `__on_startup_loaded()`, en el hilo de Tk. ✅ Medido: la
> portada pasa de **860-1 000 ms** construida desde el hilo a **~200 ms**, porque cada llamada a Tk
> desde otro hilo se serializa. `download_images_progress()` ya no recibe widgets. La fila del
> buscador estaba resuelta desde el rediseño (hilos #7 y #8). La tabla de abajo es la historia.

El caso más extendido. Ejemplos reales:

| Dónde | Qué hace desde un hilo daemon |
|---|---|
| `main_window.py:531-541` | `progress_bar.set()` y `progress_label.configure()` |
| `main_window.py:475-478` | **`messagebox.showwarning`** |
| `main_window.py:482-487` | `progress_bar.set(0.9)`, `loading_frame.destroy()` |
| `main_window.py:490` | `show_frame()` → construye **toda** la vista de recientes |
| `utils.py:146-147` | `progress_bar.set()` desde **8 workers** del pool |
| ~~`recentAnimes.py:102-105`~~ | ✅ **resuelto**: ahora vuelve con `after(0,…)` (C2) |
| `searchAnimes.py:227-232` | `__display_animes` → crea decenas de widgets |

Tkinter **no es thread-safe**. ✅ En la práctica el arranque completo funciona sin traceback, pero es
suerte estructural, no garantía. ⚠️ No se ha observado ningún cuelgue, pero tampoco se ha hecho
*stress test*.

**Mitigación en `utils.py:162-164`**: el contador de progreso sí está protegido con `threading.Lock`
— pero el `Lock` protege el **contador**, no la llamada a Tk que hace dentro.

### C2 — `AnimeWindowViewer` construido desde dos hilos ✅ *(resuelta 2026-08-16)*

**Antes**: `recentAnimes.py` construía la ficha desde un daemon; las otras vistas, desde UI. Si el
usuario cambiaba de vista con el hilo en vuelo, el `content_frame` ya se había vaciado y la ficha se
pintaba **encima de la vista nueva**.

**Ahora**: los **cuatro** puntos que abren una ficha construyen el viewer en el hilo de Tkinter, vía
`after(0, …)`, y **todos** comprueban `main_window.winfo_exists()` antes de tocar nada:

| Punto de entrada | Línea |
|---|---|
| `recentAnimes.__on_anime_click` | `:213-229` |
| `searchAnimes.__on_anime_click` | `:588-601` |
| `open_saved_anime` (las 4 vistas de estado) | `anime_window.py:270-306` |
| `__confirm_and_migrate._done` (reconstruye tras migrar) | `anime_window.py:1149-1164` |

✅ Líneas reancladas el 2026-09-01 contra `704e894`.

> 🔴 **No fue una mejora cosmética: era un crash reproducible.** Construir la ficha desde el hilo
> secundario revienta con `invalid command name ...!searchbutton.!ctkcanvas` en cuanto la vista que se
> está destruyendo tenía un evento `<Configure>` encolado —lo tienen las cuatro vistas de estado, por
> su barra de búsqueda—, porque ese evento se atiende cuando el canvas ya no existe. El síntoma es un
> traceback en consola y la ficha a medio pintar.
>
> Reproducido y verificado en `test_crash_tk.py` (scratchpad de la sesión).

### C3 — Escritura concurrente en `recent_animes` 📖

`__preload_recent_animes_info` (`main_window.py:500-526`) y `_load_and_show` (`recentAnimes.py:244-247`)
pueden escribir el mismo índice a la vez. El propio código lo justifica (`:504-511`): la asignación de
un elemento de lista es atómica bajo el GIL. **Es correcto** para este caso concreto.

> ✅ **Mitigado desde el 2026-08-06** por el contador de generación `__recent_animes_generation`
> (`main_window.py:74`). Al cambiar de proveedor, `self.recent_animes` pasa a ser **otra lista** y los
> índices de la precarga en vuelo dejan de significar nada; la precarga comprueba su generación antes
> de escribir (`:515`, `:523`) y aborta si ha caducado. Lo que sigue sin cubrirse es la carrera
> original entre precarga y clic **dentro de la misma generación**, que es la benigna.

### ~~C4 — El guard antidoble-búsqueda no funciona~~ ✅ **Desaparecida con el rediseño (2026-08-21)**

⚠️ **Ya no hay tal guard, ni los tres hilos que protegía.** El rediseño dejó el buscador con **dos**
hilos (`__launch_search` y `__on_anime_click`) y sustituyó el guard roto por un **contador de
generación** (`searchAnimes.py:107`, `:329-330`, `:361`): las peticiones ya no se estorban porque
pueden solaparse sin problema — **solo pinta la última**. Se conserva la entrada porque el error de
código que la causaba es fácil de reintroducir:

```python
# el patrón roto, hoy inexistente en src/
self.__current_search_thread = threading.Thread(...).start()   # ← .start() devuelve None
```

`Thread.start()` devuelve `None`, así que `__current_search_thread` **siempre vale `None`** y el
guard `if self.__current_search_thread and self.__current_search_thread.is_alive()`
(`:160-161`, `:166-167`, `:333-334`) **nunca bloquea nada**. Consecuencia: pulsar «Buscar» dos veces
seguidas lanza dos hilos que pintan sobre el mismo `content_frame`.

**Arreglo** (no aplicado — este trabajo es solo de documentación):

```python
t = threading.Thread(target=..., args=(...), daemon=True)
self.__current_search_thread = t
t.start()
```

### ~~C5 — HTTP en el hilo de UI al abrir servidores~~ ✅ **Resuelta (2026-09-24, fase 2 del reproductor)**

**Cómo quedó**: `__toggle_servers_frame()` abre el hueco con «Buscando servidores…» y pide la lista
en el hilo #12; la respuesta vuelve con `after(0, __show_servers, …)` y se descarta si su número de
despliegue ya no es el último ([03 §8](03-flujos-de-ejecucion.md)). ✅ Medido con un latido de 10 ms:
**0,03 s** de hueco máximo en el bucle durante la petición real, y **0,12 s** con una forzada de 3 s.
Abrir la ficha entera sigue parando el bucle **0,45-0,68 s**, pero eso es construir sus widgets, no
red. Se fueron también el `cursor="watch"` y el `messagebox` de «Sin servidores disponibles».

Lo que decía antes, para la historia:

`anime_window.py:1851-1920` llama a `get_anime_episode_servers` en el callback de la fila. ✅ Con
AnimeAV1 tarda ~0,2 s.

🆕 **Desde el 2026-09-01 esta llamada ya no la dispara solo el usuario.** Abrir la ficha por un
episodio ([03 §12](03-flujos-de-ejecucion.md)) entra por aquí sola, así que la congelación pasó de
«cuando pulso una fila» a «cada vez que entro desde “Viendo” o “Pendientes”». Se mitiga con un
`after(FOCUS_DELAY_MS = 50)` **detrás del pintado**: la ficha se ve entera y el cursor `watch` sale
después. Es una tirita —la petición sigue en 🖥️— y sube la prioridad de C5, que es el **último** sitio
de la GUI que sale a la red desde el hilo de la interfaz.

> ⚠️ **Corrección (2026-08-07).** La versión anterior decía que «si AnimeAV1 falla y entra el fallback
> a AnimeFLV, se suman los timeouts de ambos proveedores». **Es falso desde el 2026-07-30**: esa
> llamada pasa `strict=True` y `provider_id` explícito (`anime_window.py:1743-1745`), justo para que
> **no** haya fallback — el slug es del proveedor que sirvió la ficha y no significa nada en otro
> sitio. Con `strict=True`, `call_with_fallback` recorta a `providers_to_try[:1]`.
>
> La congelación sigue siendo real, pero acotada al timeout de **un solo** proveedor.

### C6 — La purga de imágenes compite con los widgets que las muestran ✅

⚠️ `load_image` **ya no existe** (2026-10-21); lo que queda, `load_rounded_image`, convierte la
imagen al abrirla y no se ha reverificado contra esto. Lo de abajo es la historia.

`load_image` (`utils.py:198-202`) hacía `Image.open(path)` **sin cerrar**; PIL carga de forma perezosa, así
que el descriptor queda abierto mientras viva el `CTkImage`. Verificado: `os.remove` sobre esa ruta
lanza `PermissionError` en Windows, y solo se libera tras `del` + `gc.collect()`.

La purga (`utils.py:99-105`) captura la excepción e imprime, así que **no rompe** — pero deja
huérfanos que reaparecen en el siguiente arranque.

---

## 5. El patrón heredado `time.sleep(0.1)`

✅ **Ya no está en `src/`** (2026-08-21, rediseño). `git grep -n "time.sleep" -- src/` solo devuelve las
dos esperas **entre reintentos de scraping**, que van en hilo daemon y son correctas
(`animeav1.py:241`, `animeflv.py:233`). En su lugar, las seis vistas dejaron un comentario donde
estaba la llamada, explicando por qué ya no hace falta (`recentAnimes.py:61-63` y equivalentes): las
rejillas son de un número **fijo** de columnas, así que no se mide ningún `winfo_width()`.

**La sección se conserva porque la regla sigue viva**: no metas `sleep` en el hilo de UI. Lo que
sigue es el estado **anterior** al rediseño, con sus líneas de entonces:

📖 Aparecía **6 veces**, siempre justo después de `clear_frame()` y **siempre en el hilo de UI**:

| Fichero | Línea |
|---|---|
| `anime_window.py` | `:65` |
| `recentAnimes.py` | `:38` |
| `favouriteAnimes.py` | `:37` |
| `finishedAnimes.py` | `:37` |
| `watchingAnimes.py` | `:39` |
| `pendingAnimes.py` | `:39` |
| `searchAnimes.py` | `:70` |

### Qué pretende

⚠️ *Reconstrucción, no confirmada por el autor*: dar tiempo a Tk a procesar los `destroy()` de
`clear_frame()` antes de leer `content_frame.winfo_width()` para calcular `num_columns`
(`recentAnimes.py:41`). Si `winfo_width()` devuelve `1`, la rejilla colapsa a una columna.

### Por qué NO replicarlo

1. **No hace lo que parece.** `time.sleep` en el hilo de UI **bloquea** el bucle de eventos: Tk no
   procesa nada durante esos 100 ms. No «deja que Tk respire» — le impide respirar.
2. **Congela la ventana** 100 ms en cada cambio de vista.
3. **No garantiza nada**: si el layout tarda más, el problema reaparece.

### Qué hacer en su lugar

```python
# En vez de:  self.main_window.clear_frame(); time.sleep(0.1); construir()
self.main_window.clear_frame()
self.main_window.content_frame.update_idletasks()   # procesa geometría pendiente, sin bloquear
construir()

# O, si de verdad hace falta ceder el turno al bucle de eventos:
self.main_window.after(100, construir)
```

⚠️ Ninguna de las dos alternativas se ha probado en este proyecto. **No refactorices las 6
ocurrencias a la vez**: cambia una, verifica que la rejilla mantiene sus columnas, y sigue.

---

## 6. `after()` — dónde se usa y dónde no

📖 Hay **28** usos de `.after(...)` en `src/`. ✅ Recontados y **reanclados de cero el 2026-10-20**
contra `f3fc229` (`git grep -nE "\.after\(" -- src/`). Eran 11; los nuevos son del reproductor y de
la ficha, más uno de `PosterGrid` que este documento no tenía.
⚠️ **El 2026-10-27 son 32**, y la tabla de abajo no está reanclada: se retiró el de la función
suelta `update_gif` de `utils.py` (C2 en [12 §4](12-deuda-tecnica-y-roadmap.md)), pero los que
llegaron después —`EpisodeRefresher` entre ellos— no se han añadido.

**Devolver trabajo de un hilo daemon al de Tk** (`after(0, …)`):

| Dónde | Para qué |
|---|---|
| `main_window.py:527` | resultado de la recarga de recientes — **el patrón de referencia** |
| `episode_refresher.py` (`__work`) | persistir los episodios nuevos y avisar a las vistas suscritas |
| `recentAnimes.py:232` | pintar la ficha tras la petición |
| `searchAnimes.py:342` | pintar una página de resultados (y sus carátulas ya bajadas) |
| `searchAnimes.py:584` | pintar la ficha de un resultado de búsqueda |
| `anime_window.py:308` | pintar la ficha de un anime guardado |
| `anime_window.py:1073` | abrir el diálogo tras localizar el anime en otro proveedor |
| `anime_window.py:1155` | repintar la ficha tras migrar la fila |
| `utilsButtons.py:149` | añadir a la rejilla lo que aporte la búsqueda web |
| 🆕 `anime_window.py:1766` | pintar los servidores de un episodio |
| 🆕 `anime_window.py:1969` | cargar en el reproductor el medio resuelto, o caer al navegador |
| 🆕 `anime_window.py:2029` | rellenar el hueco del episodio al que se navega |
| 🆕 `anime_window.py:2046` | cargar ese episodio, o decir por qué no se puede |

**Diferir dentro del propio hilo de Tk** (temporizadores):

| Dónde | Para qué |
|---|---|
| `main_window.py:601` | animar el GIF de carga |
| `anime_window.py:690` | `FOCUS_DELAY_MS`: desplegar el episodio por el que se abrió la ficha |
| 🆕 `anime_window.py:1961`, `:2022`, `:2258` | desplazar la ficha hasta el episodio que suena (al pulsar, al navegar y al salir de pantalla completa) |
| `poster_grid.py:216` | juntar los `<Configure>` de un arrastre en un solo repintado |
| 🆕 `video_player.py:813`, `:830` | el **sondeo** de 100 ms que recoge los eventos de mpv (§1b) |
| 🆕 `video_player.py:1087` | girar el aro de «Cargando» |
| 🆕 `video_player.py:558`, `:566` | margen de gracia del deslizador de volumen |
| 🆕 `video_player.py:1135`, `:1220` | guarda de primer plano a pantalla completa ([trampa 29](10-invariantes-y-trampas.md)) |
| 🆕 `video_player.py:1190` | ocultar la barra flotante y el cursor a los 5 s |

> 🆕 **Los temporizadores del reproductor se cancelan al cerrarlo** (`VideoPlayer.close()` pasa
> `after_cancel` a sus cuatro trabajos), y los que repintan comprueban `winfo_exists()` antes de tocar
> nada. Sin eso, un `after` encolado tocaría un widget ya destruido al cambiar de vista.

> ✅ **El patrón ha dejado de ser la excepción.** En 2026-08-07 había **un** sitio que devolvía trabajo
> al hilo de UI correctamente; hoy hay **nueve**. La regla operativa que los nueve comparten:
>
> ```python
> def _volver(resultado):          # ya en el hilo de Tkinter
>     if not main_window.winfo_exists():
>         return                    # la ventana pudo cerrarse mientras tanto
>     main_window.configure(cursor="")   # restaurar ANTES de cualquier salida
>     ...                           # aquí, y solo aquí, se tocan widgets
>
> def _trabajo():                   # hilo daemon: red y BD, cero widgets
>     main_window.after(0, _volver, peticion())
>
> threading.Thread(target=_trabajo, daemon=True).start()
> ```
>
> Dos detalles que se olvidan y hacen daño: **restaurar el cursor en todas las salidas**, incluida la
> de error, y usar **`update_idletasks()`** en vez de `update()` antes de lanzar el hilo — `update()`
> atiende eventos de usuario, así que un segundo clic puede reentrar y lanzar un segundo hilo.

~~La función suelta `update_gif` de `utils.py`~~ ✅ **retirada el 2026-10-27**: habría hecho
`root.after(100, update_gif, frame)`, pasando `frame` como primer argumento (`label`), y no tenía
llamantes. La pantalla de carga define su propia `update_gif` local, correcta, y esa sigue.

---

## 7. Ciclo de vida al cerrar

🆕 **Desde el 2026-09-24 sí hay `protocol("WM_DELETE_WINDOW", …)`** (`main_window.py:97`): cierra el
reproductor —`terminate()` de mpv— antes de destruir la ventana, para no dejar el núcleo vivo ni el
audio sonando. ✅ La app se cierra con un episodio sonando y sale con código 0, con solo
`MainThread`. Sigue sin haber `join()` de los hilos daemon. Al cerrar la ventana:

- Los hilos daemon mueren de golpe. Una descarga de póster a medias puede dejar un JPEG truncado
  en disco. ⚠️ No verificado.
- No hay `commit` pendiente que perder: `SqlUtils` hace `commit()` y `close()` en cada operación
  (`sqlite.py:16-46`).
- ✅ Verificado: arrancar la app y cerrarla **no modifica** `DB_Animes.db`.
