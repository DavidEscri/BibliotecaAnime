# 12 — Deuda técnica y roadmap

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Cubre** | `src/**`, `.claude/CLAUDE.md`, `README.md`, `requirements.txt`, `MiBibliotecaAnime.spec`, `LICENSE`, `LEEME.txt`, `THIRD-PARTY-NOTICES.txt` |
| **Última revisión** | 2026-12-27: contrastado con el código |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

---

## 1. Estado del árbol de trabajo

Se mira con `git status` y `git log`, no aquí: qué entró en cada versión está en los merges de `develop` y `main`. Lo
que git no cuenta:

- Los cuatro PNG `{viendo,pendientes}_{light,dark}.png` de `resources/images/utils/` y `.vscode/` están sin seguimiento
  a propósito. Los PNG **no se usan ni se activan**: hay que redibujarlos ([11 §5](11-playbooks.md)).
- `vendor/libmpv-2.dll` no aparece porque `vendor/` está en `.gitignore` (**C12**).
- ⚠️ Los tags `v0.1.0` y `v0.2.0` apuntaban a commits distintos en local y en GitHub el 2026-08-18, y `git fetch` no
  reescribe los que ya existen. Cuál manda lo decide **el usuario**.
- ✅ El 2026-07-30, 3 de las 25 filas tenían la sinopsis con mojibake de antes del arreglo de A5 y se volvieron a
  descargar.

---

## 2. TODOs reales en el código

✅ Inventario **rehecho con `git grep -n "TODO" -- src/` el 2026-12-27**, mirando la salida. Son **2**, los dos de
`jkanime.py`: el de alternar entre manga y anime lo cerró la 0.6.0.

| # | Ubicación | Contenido | Documento afectado |
|---|---|---|---|
| 3 | `APIs/anime/jkanime/jkanime.py` | Si el texto de búsqueda está vacío, buscar en `DIRECTORY_URL` en vez de en `SEARCH_URL` | [05 §3b](05-proveedores-y-scraping.md) |
| 4 | `APIs/anime/jkanime/jkanime.py` | Corregir `get_recent_animes` para no quedarse con todo lo que aparece en la portada | [05 §3b](05-proveedores-y-scraping.md) |

⚠️ Se inventarían con `git grep -n "TODO" -- src/` **después de cada cambio en `src/`**, nunca de memoria, y mirando la
salida: un comentario **sobre** una tarea cerrada también sale, y no es una tarea pendiente. Se citan por su texto, no
por su línea.

---

## 3. Discrepancias entre `CLAUDE.md` y el código

Ninguna abierta (2026-12-27). Donde el código contradiga a `CLAUDE.md`, **gana el código**, y la discrepancia se apunta
aquí hasta corregirla.

---

## 4. Deuda técnica, por gravedad

### 🔴 Alta

Ninguna abierta.

### 🟡 Media

| # | Problema | Dónde |
|---|---|---|
| B11 | **Los iconos de la sidebar son de origen desconocido** (los dos GIF de carga se borraron el 2026-12-25), y muy probablemente incompatibles con la GPL-3.0 del proyecto. ⚠️ **No crece**: el rediseño no añadió ni un PNG — sus diez glifos se dibujan con PIL | `resources/images/utils/` |
| **B14** | **Hosters que siguen abriendo el navegador.** El reproductor solo resuelve zilla («HLS»), MP4Upload, y Desu, Magi y Desuka de JKAnime. **Aplazados**: Voe, Byse, YourUpload, StreamTape, VidHide, UPNShare, DoodStream y Netu; **bloqueado de verdad**: Mega (cifrado de extremo a extremo); y Okru, que solo llega en JKAnime. Funcionan —abren el navegador—, pero llevan ↗. Cobertura medida el 2026-09-24: los resueltos cubren **7/7** episodios muestreados en cada proveedor | `APIs/resolvers/registry.py` · receta en [11 §9](11-playbooks.md), tabla en [05 §9](05-proveedores-y-scraping.md) |
| **B23** | **AnimeFLV ha cerrado**, según el usuario (2026-12-24). Sigue registrado: quien lo tenga en su fila espera sus fallos (unos 10 s) antes de que conteste otro. En la biblioteca del usuario hay 12 filas suyas. **Decidido no tocarlo de momento** | `main_window.py`, `animeflv.py` |
| **B26** | **Con más de unas 250 obras en «Viendo» o 290 en «Pendientes» (200 y 235 al 125 %), las últimas no se alcanzan desplazando**: solo con el buscador. Tk no coloca nada más allá de 32 768 píxeles. Ya pasaba, pero antes la aplicación se rompía primero ([regla R34](10-invariantes-y-trampas.md)). Arreglo: correr las filas dentro de la lista, como hace `ChapterList`, y encadenarse al desplazamiento de la página | `row_cascade.py` |
| **B28** | **Con el desplegable en otro proveedor, abrir un anime cuya fila ya es de ese proveedor lo busca de nuevo por título**: dos peticiones de más con un identificador que valía, y sin aprovechar lo que trajo el refresco. `provider_for_saved_anime()` da por desviación cualquier diferencia con el de referencia, sin mirar la fila. 📖 Sin reproducir | `main_window.py`, `anime_window.py` (`open_saved_anime`) |
| **B29** | **Con un vídeo abierto la aplicación ocupa 520-640 MB, con picos de 730-770** ✅ (medido el 2026-11-11). Unos 200 son el búfer por defecto de mpv, 150 + 50 MiB. Con `demuxer_max_bytes` y `demuxer_max_back_bytes` en 32 y 16 MiB, ⚠️ se estiman 360-490. A cambio, retroceder más de un minuto volvería a pedir datos, y hay que probarlo con un hoster lento ([regla R15](10-invariantes-y-trampas.md)) | `video_player.py` (`mpv.MPV(…)`) |

> **B11 — origen de los recursos gráficos** (abierto el 2026-08-17). El proyecto pasó a GPL-3.0 ese
> día (`bec0fbc` + sección «Licencia» del `README.md`), y eso convierte la procedencia de los recursos
> en un problema real: **el autor no recuerda de dónde salieron**.
>
> 📖 **Evidencia recogida de los metadatos PNG** (`PIL.Image.open(...).info`):
>
> | Fichero | Tamaño | `Software` | DPI |
> |---|---|---|---|
> | `buscar.png`, `favoritos.png`, `no_favoritos.png`, `finalizados.png`, `recientes.png`, `viendo.png`, `pendientes.png` (+ variantes `_light`/`_dark`) | 512×512 | `www.inkscape.org` | 95.99 / 96.01 / 89.99 / 94.26 / **768** — **distintos entre sí** |
> | `fijado_*.png`, `no_fijado_*.png` | 64×64 | *(ninguno)* | — |
>
> ⚠️ **Inferencia, no prueba.** El patrón 512×512 + exportado con Inkscape + DPI inconsistentes entre
> ficheros es la firma del *pipeline* de descarga de **Flaticon**: SVGs de origen distinto bajados en
> momentos distintos, no un set dibujado de una vez. El contraste lo refuerza: `fijado_*` y
> `no_fijado_*`, que **sí** se generaron con PIL en este proyecto (2026-08-06), no llevan tag
> `Software` — la ausencia de metadatos es la huella de «generado aquí».
>
> **Por qué no basta con un `ATTRIBUTIONS.md`.** La licencia gratuita de Flaticon no solo exige
> crédito: **no permite sublicenciar**. La GPL-3.0 obliga a que todo lo distribuido sea
> redistribuible bajo sus términos, y un icono de Flaticon empaquetado en el `.exe` no lo es. Un
> fichero de atribuciones documentaría el conflicto, no lo resolvería.
>
> **Soluciones posibles, en orden de probabilidad:**
>
> 1. 🎯 **Redibujarlos con PIL** — *la vía elegida como más probable*, y **cada vez menos hipótesis**:
>    el rediseño de interfaz (2026-08-20/21) dibujó así **diez glifos más** sin añadir un solo PNG —el
>    pin (2026-08-06), las estrellas de la calificación, los cuatro glifos de estado y los dos iconos
>    de estado vacío—, todos supermuestreados a 8x y reducidos con LANCZOS. La receta está probada, en
>    `gui/components/status_pill.py` y `gui/components/empty_state.py`, y recogida en
>    [11 §5](11-playbooks.md). Procedencia limpia por construcción, cero dependencias nuevas y control
>    total del par claro/oscuro. **Lo que queda son los ~7 glifos de la barra lateral**,
>    que es lo único gráfico del proyecto que sigue siendo de origen desconocido.
> 2. **Sustituirlos por un set con licencia compatible** — Lucide (ISC), Bootstrap Icons (MIT) o
>    Material Symbols (Apache-2.0). Las tres son compatibles con GPL-3.0 y no exigen crédito visible.
>    Más rápido que dibujar, a cambio de aceptar el estilo del set.
> 3. **Búsqueda inversa en Flaticon** para recuperar autor y atribuir en regla. Recupera los iconos
>    actuales, pero es tedioso para 8 ficheros y **no resuelve la incompatibilidad** de sublicencia:
>    solo sirve si el proyecto dejara de ser GPL.
>
> ✅ **Los dos GIF de carga, que eran el caso peor, se borraron el 2026-12-25** (0.7.0): ya no los usaba nada. Siguen en el
> historial de git, y viajaban en los `.exe` hasta la 0.6.0.

> **B14 — por qué no es urgente.** Con zilla **o** MP4Upload en AnimeAV1, y Desu **o** Magi en
> JKAnime, todo episodio muestreado se veía dentro. Lo que más valdría es un **segundo hoster por
> proveedor que no dependa del mismo origen**: zilla estuvo caído **tres días** en septiembre, y
> MP4Upload servía ese día a 110-260 KB/s, por debajo del bitrate de su propio AV1 1080p.

### 🟢 Baja

| # | Problema | Dónde |
|---|---|---|
| **C12** | **`libmpv-2.dll` no está en el repositorio** (120 MB, por encima del límite de GitHub; `vendor/` en `.gitignore`). Un clon limpio arranca —todo servidor abre el navegador— pero **no compila el `.exe`** sin el paso 4 del `README.md`. Si algún día pesa: Git LFS o un script de descarga que compruebe el sha256 | `.gitignore`, `MiBibliotecaAnime.spec`, [trampa 12e](10-invariantes-y-trampas.md) |
| **C14** | **Plegar y desplegar la barra deja el bloque «Proveedor» 16 px más arriba**: `__apply_collapsed_layout()` no repone su `pady` | `sidebar.py` |
| **C15** | **Los ficheros y las clases de las vistas se siguen llamando `…Anime…`**, aunque sirven para los dos medios | `gui/sidebarButtons/` |
| **C16** | **El `.exe` lleva 3,7 MB que no usa**: `datas` empaqueta entera `resources/images/utils`, con las cuatro capturas del `README.md` y los cuatro PNG `viendo_*` y `pendientes_*` | `MiBibliotecaAnime.spec` |
| **C17** | **Restos menores de identidad y código muerto**: `get_anime_by_genre_and_order()` no lo llama nadie; `from_anime_info()` guarda el id sin `str()`, cuando las consultas sí lo convierten; y `persistence_poster_url` sale de la ficha, no de la fila, aunque el docstring de la clase dice lo contrario | `animesPersistence.py`, `anime_window.py` |
| **C18** | **Nada limpia `resources/DB/backups/`**: crece una copia por migración. Tampoco los pósters huérfanos anteriores a B7 (eran 9 el 2026-10-30; sin volver a contar) | `sqlite.py` (`backup_db`), `utils.py` |
| **C19** | **La caché de páginas de `FranchiseService` no tiene tope** en toda la sesión: decenas de KB por ficha recorrida | `franchise_service.py` |

> **Ya medido, y no compensa** ✅ (2026-11-11): cambiar `html.parser` por `lxml` (parsear cuesta 7-25 ms, en un hilo), menos hilos para los
> pósters, dibujar los glifos a menos de 8x (55 ms una vez por sesión) y aplazar el trabajo de fondo del arranque, que no le quita tiempo a
> Tk. Los dos bucles de CustomTkinter que vigilan el tema y el DPI gastan un 0,7 % de un núcleo en reposo; tocarlos es tocar la librería.

### ✅ Resuelto

| # | Problema | Resuelto | Cómo |
|---|---|---|---|
| B27 | **La ficha guardaba en tu fila los episodios de otro proveedor** — al desviar el desplegable, o sin tocar nada si el tuyo fallaba y respondía otro. El recuento quedaba mal hasta volver a abrirla con el suyo, y se podía perder un aviso de episodio nuevo. Los vistos no se tocaban | 2026-12-26 | `__load_anime_status()` solo escribe si la sirve el proveedor de la fila ([trampa 13](10-invariantes-y-trampas.md)). ✅ En la app, sobre copia y sin red: 10 comprobaciones, de las que 4 fallan con el código de antes |
| B21 | **AnimeAV1 cortaba la sinopsis en la primera comilla escapada seguida de una coma**, y dejaba barras en los títulos con comillas | 2026-12-25 (0.8.1) | Las dos se leen con `_JS_STRING` y `_unescape_js()`, como los relacionados. ✅ 14 fichas reales: *Fool Night* pasa de 256 a 532 caracteres, *Shiguang Dailiren* de 241 a 1 021, *Given: Uragawa no Sonzai* de 57 a 357 y *Kimi wo Aisuru…* sale sin barras; las otras diez, idénticas. ⚠️ **Lo guardado no se corrige**: `ANIMES.synopsis` de esas dos filas sigue cortada, pero no se enseña en ningún sitio —la ficha pinta la del proveedor—, y se reescribe al mudar la fila |
| B22 | **Un póster con paleta o con transparencia no se guardaba** («cannot write mode P as JPEG»), y se volvía a pedir cada vez. ⚠️ Aquí ponía «las cuatro descargas»: guardan **dos**, `download_anime_poster_by_status()` y `download_animes_poster()`; `download_poster()` solo pinta, y la del manga (`covers.py`) ya convertía | 2026-12-25 (0.8.1) | `_flatten()` (`utils.py`) lo pasa a RGB **antes** de reducirlo, con lo transparente en blanco. También en `download_poster()`, donde salía negro. ✅ 14 imágenes (P, P con transparencia, RGBA, LA, L, CMYK, 1, GIF…): se guardan todas, sin halo, y las JPEG normales y en gris, iguales byte a byte |
| B24 | **Una ficha que tardaba se pintaba encima de la vista en la que estuvieras**, y si fallaba avisaba aunque te hubieras ido | 2026-12-25 (0.8.1) | [Regla R32](10-invariantes-y-trampas.md): `await_sheet()`, `claim_sheet()` y `note_navigation()` en `MainWindow`. Tenían el mismo hueco, y se arreglaron con ella, el catálogo (`anime_source.py`), `__open_related()` y «Actualizar a …»; las fichas de manga, no. ✅ `gui_tarde.sh`, seis partes: con la 0.8.0 fallan 33 comprobaciones; con el arreglo, ninguna |
| B25 | **Una obra de manga volvía a salir con la carátula de otra al copiar `resources/`** — las viejas, guardadas solo con el número, se aprovechaban si no eran anteriores a la obra, y la copia les estrena la fecha. Lo vio el usuario en unas ventanas de prueba | 2026-12-25 (0.8.1) | Se retira `CoverStore.rename_numbered()`: las que llevan solo el número ni se usan ni se borran, y se baja la suya ([regla R30](10-invariantes-y-trampas.md)). ✅ `gui_caratulas.py` y una copia de la biblioteca real |
| A1 | **Sin migraciones de BD** — `start()` (`animesPersistence.py`) solo creaba la tabla si el `.db` no existía. Cualquier columna nueva desalineaba silenciosamente las lecturas en instalaciones con datos previos (trampa 1 y regla R1). Bloqueaba el TODO #4 y medio roadmap | 2026-07-30 | Esquema declarativo `AnimesPersistence.SCHEMA` (lista de `TableSchema`) + `validate_db_integrity()`, llamado desde `start()`. Motor genérico en `utils/db/sqlite.py` (v1.1): `sqlite_affinity()`, `TableSchema`, `SqlUtils.execute_transaction/get_table_names/get_table_columns`, `ServiceDB.validate_schema/diff_table/apply_table_migration/backup_db`. Escala de `CREATE TABLE` → `ALTER TABLE ADD COLUMN` → reconstrucción transaccional copiando **por nombre de columna**. Copia de seguridad en `resources/DB/backups/` antes de la primera modificación. ✅ Verificado con 57 comprobaciones sobre copias de la BD real (24 filas): retipado, columna al final, columna en medio, desorden, tabla nueva, BD desde cero, idempotencia y rollback |
| A2 | **`attrs` no declarada** — `searchAnimes.py` hacía `from attr import dataclass` de un paquete ausente de `requirements.txt`, presente solo como transitiva de `selenium → trio → outcome → attrs`. Entorno limpio → `ModuleNotFoundError: No module named 'attr'` | 2026-07-28 | Sustituido por `from dataclasses import dataclass` (stdlib). Se elimina la dependencia en vez de declararla; `src/` ya no referencia `attrs` ni `selenium`. ✅ Verificado importando el módulo e instanciando `AnimeSearch` |
| A5 | **Mojibake de AnimeAV1** — el sitio responde sin `charset`, requests aplicaba el defecto de la RFC 2616 (ISO-8859-1) y el texto mal decodificado llegaba a `AnimeInfo.synopsis`, a la pantalla **y a la BD**. Afectaba también a `title` (extremo que la regla R3 daba por no comprobado) | 2026-07-30 `94b497e` | Helper `_fetch()` (`animeav1.py`) que fija UTF-8 **solo si el servidor no declara charset**; las 5 llamadas de scraping pasan por él. v0.2 → v0.3. ✅ Verificado contra el sitio real (ficha, portada y búsqueda: 0 marcadores). **Datos ya guardados**: 3 de 25 filas reparadas re-descargando la ficha, con copia previa en `resources/DB/backups/` |
| B5 | **`AnimeWindowViewer(mw, None)` petaba** — el constructor iteraba `.episodes` sin guarda y las 6 vistas pasaban directo el retorno de `get_anime_info`, que es `None` si fallan todos los proveedores. Tkinter se tragaba el `AttributeError`: el clic no hacía nada y la app parecía colgada | 2026-07-30 `1bfdf0f` | `show_anime_info_error()` (`anime_window.py`) con log y `messagebox`; guarda en los 6 puntos de clic; contrato en el constructor: `None` → `ValueError`, `episodes=None` → `dataclasses.replace` sobre **una copia**. Corregido además `recentAnimes.py`, que comprobaba el `None` pero caía de vuelta al objeto obsoleto con `.episodes` a `None`. ✅ Verificado simulando la caída total de proveedores |
| A4 | **Póster a 20×20 al descargar** — la rama de red de `get_anime_image` construía el `CTkImage` sin `size=`, y ese parámetro (no el tamaño del PIL) es lo que se pinta; su defecto es `(20, 20)`, así que el `.resize()` se hacía y se tiraba | 2026-07-30 `83a8448` | `ctk.CTkImage(Image.open(...), size=image_size)` sin `.resize()`, igual que `load_image()`. Se añadió `timeout=_REQUEST_TIMEOUT`: era la única petición del módulo sin timeout y corre en el hilo de UI. `utils.py` v0.1 → v0.2. ✅ Verificado contra un póster real: `(195, 275)` |
| B9 | **Stub muerto `WatchingAnimeButton`** — `watchingAnimes/__init__.py` definía una clase vacía con el mismo nombre que la real. `main_window.py` importa desde el **módulo**, así que nunca llegó a usarse, pero `from gui.sidebarButtons.watchingAnimes import WatchingAnimeButton` habría cogido el stub sin error de importación | 2026-08-07 `e6d1a73` | Fichero vaciado. ✅ Los **30** `__init__.py` de `src/` están hoy todos a 0 bytes |
| B2 | **La ordenación por géneros nunca se aplicaba** — `get_anime_by_genre_and_order` comparaba `order` contra el **enum**, y su único llamante (`AccordionFilterButton`) le pasaba el `str` del desplegable. El llamante **desapareció con el rediseño** (2026-08-21), así que el método quedó sin uso, pero la trampa seguía armada: la vista «Buscar» y los tres proveedores manejan el orden como `value` | 2026-10-21 | El método acepta las dos formas (`order in (POR_DEFECTO, POR_DEFECTO.value)`), que es lo que hace el resto del código; firma `AnimeOrderFilter \| str`. ✅ Verificado sobre **copia** de la BD en los cuatro estados (14, 4, 21 y 4 filas): enum y `str` dan el mismo orden, descendente por coincidencias; sha256 de la BD real intacto. |
| B1 | **`get_anime_image` no buscaba en `watching/`** — provocaba una descarga redundante y, combinado con A4, el póster diminuto en la ficha de un anime que solo estuviera en «viendo» | 2026-07-30 `83a8448` | `watching` añadido a `subfolders` (`utils.py`), ahora las 6 categorías. ✅ Verificado con `one-piece-gyojin-touhen` (solo en `watching/` en la BD real): resuelve desde disco aun pasándole una URL inválida |
| B30 | **La aplicación podía congelarse con un hilo de fondo trabajando** — el mismo cruce que B20, pero con un cerrojo en vez de con el arranque: el recolector soltaba una imagen en el hilo que tenía cogido el cerrojo que Tk esperaba. Visto en una sesión real, con el filtro +18 guardando | 2026-12-28 | `collect_only_on_tk()`: el recolector solo actúa en el hilo de Tk ([regla R28](10-invariantes-y-trampas.md)). Cubre también B20, así que `collector_paused()` desaparece. ✅ Provocado con la aplicación sobre una copia: antes, 2 de 2 congeladas; después, 0 de 2, con unos 2 000 guardados cruzados en cada una |
| B20 | **La aplicación podía congelarse al abrir una ficha** — la imagen de un widget destruido la soltaba el recolector en el hilo que el de Tk estaba arrancando, y los dos se esperaban para siempre. Como B18, pero con imágenes: `font=` no lo evita. Muy raro: 0 veces en 111 fichas sin provocarlo | 2026-12-24 (0.5.3) | `start_thread()` y `collector_paused()` (`utils/threads.py`) en los 22 hilos y en el de mpv ([regla R28](10-invariantes-y-trampas.md)). ✅ Provocando la coincidencia, la 0.5.2 se congela y la 0.5.3 no |
| B19 | **Con Windows al 125 % la interfaz no encajaba** (H01-H03 del análisis de bajos recursos) — se medía en píxeles físicos y se usaba como medida lógica: las rejillas contaban 8 y 6 columnas donde caben 6 y 5 y cortaban todas las carátulas, el título y la sinopsis de la ficha se salían por la derecha, y la ventana nacía a 1800 × 1137 en una pantalla de 1920 × 1080 | 2026-12-23 | `Metrics.to_logical()` en `PosterGrid` y la ficha, y arranque maximizado si no cabe ([reglas R25 y R26](10-invariantes-y-trampas.md)). De los tres sospechosos, fallaban dos: `GenreChips` cortaba las fichas al desplegar los géneros y `Theme.ellipsize` dejaba pasar una tercera línea en 5 de 55 títulos (la fuente de 19 px se pinta a 24, no a 23,75). El carrusel estaba bien, pero su vecina `RelatedGrid` metía 5 tarjetas cortadas donde caben 4. ✅ Al 125 % simulado, todo entero; al 100 %, capturas idénticas a `develop`. ✅ Y probado por el usuario con el `.exe` y la pantalla al 125 % |
| B18 | **17 widgets de CustomTkinter sin `font=`** — cada uno creaba su propio `CTkFont` en un ciclo de referencias, y si el recolector lo liberaba en un hilo recién creado por el de Tk, la aplicación se congelaba sin error ([regla R20](10-invariantes-y-trampas.md)). Se reprodujo con «Reintentar» de «Te puede interesar» | 2026-10-29 | `font=Theme.font(*Theme.T_UI)` —la fuente compartida de la caché— en los 17, aunque no lleven texto. ✅ Un recorrido de `src/` con `ast` no encuentra ninguno sin `font=`; tras abrir tres fichas, tres vistas y seis tarjetas del reproductor, el recolector libera **0** fuentes huérfanas (eran **24**); 2 555 widgets en 11 pantallas con la misma geometría y capturas idénticas píxel a píxel |
| C13 | **Dos funciones con la misma regla de sello** — `library_status()` de la ficha y `SearchButton.__saved_status()` de «Buscar» | 2026-10-29 | «Buscar» llama a `library_status()` y su copia desaparece. ✅ Las dos reglas daban lo mismo en las 55 filas de la biblioteca y en «no guardado» |
| B12 | **Solo se refrescaban los episodios de las ≤3 filas de la banda «Retomar»** — el resto de la biblioteca enseñaba el recuento del día que abriste su ficha, así que un anime en emisión mentía en las barras de «Viendo», en su subtítulo «M episodios pendientes» y en la duración de «Pendientes» ([regla R9](10-invariantes-y-trampas.md)). Al cerrarla había un caso vivo en la biblioteca real: «Dragon Ball Super: Beerus», 2 guardados y 3 servidos | 2026-10-27 | `EpisodeRefresher` (`gui/episode_refresher.py`): cola por proveedor con un hilo cada uno, comprobación válida 30 min, proveedor caído tras 2 fallos seguidos, `strict=True`, relectura de la fila antes de escribir. Lo piden la portada tras pintarse y la banda, «Viendo» y «Pendientes» al entrar, con prioridad; repintan en el sitio con `update_item()` (entonces `update_record()`). Y la ficha que trae la reaprovecha `open_saved_anime()`. ✅ 21/21 comprobaciones del servicio aislado; ✅ GUI sobre copia con 5 filas rebajadas: las 5 se corrigen en pantalla y en la BD solo cambia `episodes`; ✅ entrar en «Viendo» cuesta igual que en `develop`; ✅ One Piece abre en 772 ms en vez de ~1 060. ⚠️ «Finalizados» queda fuera a propósito |
| B7 | **El póster no seguía a los estados que la BD cambia por su cuenta** — la ficha solo bajaba o borraba el del botón pulsado, pero `_set_status` y `update_anime_to_not_finished` mueven otros. «Quitar de Finalizados» dejaba el anime en «Pendientes» sin póster en `pending/` (cuadro gris si no había copia en otra carpeta), y pasar entre «Viendo», «Pendientes» y «Finalizados» dejaba huérfanos. De paso, **los cuatro `add_to_*` bajaban el póster con `requests.get` en el hilo de Tk** —con un servidor lento, la ventana se congelaba hasta 10 s, y si fallaba la excepción cortaba el método a medias con la BD ya escrita— | 2026-10-27 | `sync_status_posters()` (`utils.py`, v0.5) deja el póster **en las carpetas de los estados activos y solo en ésas**: completa primero —copiando de cualquier carpeta antes que descargar— y borra después, así que nunca queda sin copia. `sync_saved_posters_async()` (`anime_window.py`, v0.12) **relee la fila** en un hilo daemon y la llama bajo un cerrojo, para que con dos clics seguidos el último en correr deje el disco como la BD. La llaman `__after_status_change()` —los ocho `add_to_*` / `remove_from_*`— y «Empezar» de «Pendientes» (v0.9, que sustituye a `__cache_poster_async`). `remove_anime_poster_by_status` se retira. ✅ 17/17 comprobaciones sobre una **copia** de `resources/`: quitar de Finalizados copia a `pending/` sin red, «Empezar» mueve de `pending/` a `watching/`, un huérfano se limpia al tocar su anime, sin copia descarga a 248 × 372, dos clics seguidos acaban como la BD, una descarga caída no lanza ni deja ficheros, y el `resources/` real queda intacto (sha256 del árbol). ⚠️ **Los huérfanos que ya había no se limpian solos**: solo al tocar ese anime. Medido el mismo día: **11** huérfanos (8 en `pending/`, 2 en `watching/`, 1 en `finished/`) y 1 que falta (One Piece en `favourite/`, cubierto por su copia en `watching/`). ✅ **Probado por el usuario en la GUI**, y medido en la app real sobre una copia de `resources/`, con una ficha abierta por `open_saved_anime()`: cada clic tarda **34-45 ms** con repintado incluido, igual con la sincronización que sin ella, y el bucle de Tk no pasa de 34 ms de hueco en los 3 s siguientes |
| B16 | **Las peticiones no reutilizaban conexión** — AnimeAV1 y las tres descargas de pósters usaban `requests.get` suelto, así que cada petición repetía TCP + TLS. No se había hecho por no compartir una `Session` entre los hilos de precarga, ficha, búsqueda, refresco y pósters, porque requests no garantiza que sea segura entre hilos | 2026-10-27 | `thread_session()` (`utils/http_session.py`, nuevo, v0.1): una `requests.Session` **por hilo** en un `threading.local`, **sin cookies** para que cada petición se comporte como antes. La usan `_fetch` (`animeav1.py` v0.6) y `utils.py` (v0.6), con su timeout. Fuera, a propósito: la `Session` de la ficha de JKAnime (necesita las cookies del CSRF), AnimeFLV y los resolutores. ✅ En la app real sobre una copia de `resources/`, tres arranques antes y tres después: a `animeav1.com`, **28 handshakes → 3** y **181 → 146 ms** por petición; precarga de 20 fichas **3 769 → 2 951 ms**; pósters, **20 → 8** handshakes y **66 → 38 ms** cada uno. ⚠️ **Lo que no gana**: un hilo de una sola petición —abrir una ficha, pedir servidores, buscar— abre su conexión como antes. Y los ~90 ms estimados el 2026-10-21 fueron **~35** con esta red ([07 §1c](07-concurrencia-e-hilos.md)) |
| B17 | **El `<Configure>` de la raíz pasaba a Python con el de cualquier widget** — por los *bindtags*, cada cambio de vista entraba **232 veces** en `__on_window_configure` para descartarlas todas con `event.widget is self`. ✅ Al medirlo salió que **CustomTkinter hace lo mismo**: `CTk` ata `_update_dimensions_event` a la raíz sin filtro, otras 232 veces, y cada una pregunta a Tk el ancho y el alto | 2026-10-27 | `MainWindow.__bind_window_configure()` (`main_window.py` v0.8) sustituye el `<Configure>` de la raíz por un script Tcl que compara `%W` con la raíz **antes** de llamar a Python, y dentro del filtro llama a los dos: al de CTk y al propio. Sigue atado a la raíz, así que el caso de cambiar solo el alto se conserva. ✅ En la app real: llamadas a Python por cambio de vista **464 → 0**; `_substitute` en «Favoritos» **947 → 151** llamadas; bajo `cProfile` eran **8-17 ms** por vista (1,5-1,9 %). ✅ Reproductor abierto y solo el alto de 910 a 650: el vídeo pasa de **511 a 381 px** y vuelve a 511, igual que antes; maximizar, restaurar y `geometry()` dejan las dimensiones de CTk iguales a las reales. ⚠️ **No se nota a ojo**: el tiempo de un cambio de vista queda dentro del ruido; lo que lo hace lento sigue siendo B13 |
| B13 | **Cambiar de vista bloqueaba la interfaz 226-466 ms** —crear de nuevo los widgets de CustomTkinter de la vista entera en cada visita (rediagnosticada el 2026-10-21: ~70 % era `_tkinter.call`)— | 2026-10-28 | **Las vistas se conservan** (`main_window.py` v0.9, fase 5 del plan de la 0.5.0): cada una tiene **su página** en `content_frame`, que `clear_frame()` esconde con `grid_remove()`, y `show_view(vista, firma)` la reutiliza si la **firma de datos** —lo que la vista pinta, sacado de lo que ya lee al entrar— coincide; si no, la vacía y se construye como antes. Ningún camino de escritura tiene que invalidar nada ([03 §18](03-flujos-de-ejecucion.md)). De paso, la barra lateral solo repinta los ítems que cambian (23 ms por cambio de vista). ✅ Medido sobre copia, mediana de las vueltas 2-6 a 1440 × 910 (antes → después): Nuevos 299 → **87** · Favoritos 466 → **136** · Viendo 428 → **107** · Pendientes 333 → **92** · Finalizados 351 → **93** · Buscar 226 → **37** ms. ⚠️ **El objetivo de < 50 ms solo lo cumple Buscar**: lo que queda son ~12 ms de Python y el resto, Tk repintando los ~1 100 lienzos de la página ([trampa 34](10-invariantes-y-trampas.md)). El siguiente escalón sería **menos widgets por vista**, que es otra tarea. Coste: ~30 MB y ~1 100 ventanas de Tk más, **una vez**; ventanas, imágenes y comandos iguales de la vuelta 2 a la 10. La primera visita no cambia |
| A3 | **`.spec` con `hiddenimports` incompletos y con `resources/DB` y los pósters en `datas`** — el `.exe` repartía la biblioteca del desarrollador, y cada actualización pisaba la del usuario | 2026-08-17 | Todo módulo de `src/` va en `hiddenimports` ([trampa 12a](10-invariantes-y-trampas.md); decisión del usuario, 2026-12-27), y `datas` lleva solo `resources/images/utils` (trampa 12c). ✅ Compilado y arrancado, sin un `.db` ni un `.jpg` dentro. ⚠️ Nunca se ha probado a compilar sin declarar un módulo |
| A6 | **Widgets de Tk desde hilos daemon** | 2026-10-21 | Todo lo que pinta vuelve con `after(0, …)`; lo último fue el arranque ([07 C1 y C2](07-concurrencia-e-hilos.md)) |
| B3 | **El guard contra búsquedas dobles no bloqueaba nada** — guardaba el resultado de `.start()`, que es `None` | 2026-08-21 | Un contador de generación: solo pinta la última ([07 C4](07-concurrencia-e-hilos.md)) |
| B4 | **HTTP en el hilo de Tk**, en los clics y en los servidores de un episodio | 2026-09-24 | Todo en hilos, con número de petición ([07 C5](07-concurrencia-e-hilos.md), [03 §8](03-flujos-de-ejecucion.md)) |
| B6 | **Las listas cacheadas de `MainWindow` parecían código muerto** | 2026-10-27 | No lo son: de ellas salen los contadores de la barra y los sellos de los relacionados ([trampa 18](10-invariantes-y-trampas.md)) |
| B8 | **`time.sleep(0.1)` en el hilo de Tk** | 2026-08-21 | Las esperas que hay van todas en hilos ([07 §5](07-concurrencia-e-hilos.md)) |
| B10 | **El buscador de las vistas de estado iba contra la red**, y perdía animes según el proveedor puesto | 2026-08-16 | Búsqueda local; la web solo suma ([regla R6](10-invariantes-y-trampas.md)) |
| B15 | **«Cargando» no tenía tope propio** — con un hoster lento, un minuto o más sin caer al navegador | 2026-10-21 | `LOAD_TIMEOUT_S = 30`, de `play()` al primer `playback-restart` ([regla R15](10-invariantes-y-trampas.md)). ✅ Con un servidor local lento, error a los 30,0 s |
| C1 · C2 · C3 | Errata en `__module__` · `update_gif` muerta · `removeprefix` propio, que daba `None` si los tipos diferían | 2026-10-27 | Corregida · retirada · `str.removeprefix` |
| C4 · C6 · C7 · C9 | `SearchButton` duplicado · `AccordionFilterButton` · un `fg_color="white"` fijo · un comentario que decía «24 primeros» | 2026-08-21 | Se fueron con el rediseño |
| C5 · C8 | Nombres `show_*` mezclados en las vistas · `-> (bool, list)` como anotación | 2026-10-27 | Privados y en inglés · `Tuple[bool, list]` |
| C10 · C11 | El `README.md` describía funciones y ficheros que no existían · la BD del desarrollador viajaba en el `.exe` | 2026-08-18 · 2026-08-17 | Contrastado con el código · con A3 |

> **B12 — hasta dónde llega el refresco.** Se descartaron refrescar solo la fila del `SidePanel`, que ya se salvaba casi
> siempre por estar en la banda, y refrescar toda la biblioteca en cada arranque (~36 peticiones, «Finalizados» incluido). Va
> en «Viendo» y «Pendientes», con **un servicio común**, y empieza con la portada ya pintada para no retrasar el arranque
> ([03 §11](03-flujos-de-ejecucion.md)).

> Los identificadores retirados —todos los `A`, y los `B` y `C` de esta tabla— **no se reutilizan**: otros documentos los
> citan.

---

## 5. Lo que queda de los tres riesgos

Los tres se cerraron como riesgo alto: **R1**, la falta de migraciones, el 2026-07-30; **R2**, depender de un único
proveedor sano, el 2026-08-16; **R3**, pintar desde hilos, el 2026-10-21. Lo que sigue vivo de cada uno:

- **R1** — al reconstruir una tabla se **descartan** las columnas de la BD que no estén en `SCHEMA`: quedan en la copia
  previa y se avisa por consola ([04 §3](04-modelo-de-datos.md)). Las copias no se purgan (**C18**).
- **R2** — un proveedor puede romperse devolviendo **datos malos pero plausibles**, y no lo detecta nadie:
  `__is_empty_result` mide presencia, no corrección. Ya pasó con el mojibake (A5), que llegó a la BD. AnimeAV1 y JKAnime se
  leen los dos, en parte, de JavaScript incrustado que cualquier cambio del sitio puede romper. La salida está en la
  interfaz: el desplegable, el pin y «Actualizar a …» ([13 §8 y §14](13-selector-de-proveedor.md)).
- **R3** — vuelve si alguien pinta desde un hilo: el síntoma y las reglas, en [07 §3 y §4](07-concurrencia-e-hilos.md). El
  hilo de eventos de mpv es más estricto, ni `after()` ([07 §1b](07-concurrencia-e-hilos.md)).

---

## 6. El roadmap traducido a impacto técnico

Roadmap declarado en `.claude/CLAUDE.md` y en el `README.md`. *(Revisada el 2026-12-24.)*

| Punto del roadmap | Módulos a tocar | Requisitos previos | Docs a actualizar |
|---|---|---|---|
| ~~**Renombrar «recientes» → «nuevos lanzamientos»**~~ | ✅ **Hecho el 2026-08-20**, fase 1 del rediseño | — | [06](06-gui-y-vistas.md) |
| ~~**Quitar «Anime» de los nombres de pestañas**~~ | ✅ **Hecho el 2026-08-20**, fase 1 del rediseño: ningún destino de la barra lateral lleva ya la palabra | — | [06](06-gui-y-vistas.md) |
| ~~**Selector de proveedor con preferencia persistida**~~ | ✅ **Hecho el 2026-07-30**: `userPersistence.py` (nuevo), `animeProviderMgr.py` v0.2, `main_window.py`, `anime_window.py` v0.2 y los 6 puntos de clic | — | **[13](13-selector-de-proveedor.md)** |
| ~~**Separar «usar ahora» de «fijar como predeterminado»**~~ | ✅ **Hecho el 2026-08-06** con un **pin** junto al desplegable: `main_window.py` v0.2, `anime_window.py` v0.3 (se retira el selector de la ficha), `userPersistence.py` v0.2, 4 iconos nuevos | — | **[13 §12](13-selector-de-proveedor.md)** |
| ~~**Columna `provider_id` en `ANIMES`**~~ | ✅ **Hecha el 2026-08-16**: `models.py` (`AnimeProviderId`, `ProviderInfo`), `animeProviderMgr.py` v0.3, `animesPersistence.py` v2.3, `main_window.py` v0.4, `anime_window.py` v0.6, `utilsButtons.py` v0.2, `utils.py` v0.3, los 3 proveedores y las 6 vistas | — | **[13 §14](13-selector-de-proveedor.md)**, [04 §8](04-modelo-de-datos.md) |
| ~~**Calificación personal en favoritos + ordenar por ella**~~ | ✅ **Hecho el 2026-08-20/21**, fase 5 del rediseño: columna `rating` (0-10) en `ANIMES`, `RatingStars` y orden «Mi calificación» / título persistido en `USER_SETTINGS` | — | [04 §3b](04-modelo-de-datos.md), [06](06-gui-y-vistas.md) |
| ~~**Paginar favoritos/viendo/pendientes/finalizados de 10 en 10**~~ | ✅ **Hecho con el rediseño (fases 2, 5 y 6)**, y no de 10 en 10: desde el 2026-09-02 la página es `columnas × ROWS_PER_PAGE` (2 filas llenas), con `PosterGrid` + `Pager`. «Viendo» y «Pendientes» son cascadas y no paginan | — | [06](06-gui-y-vistas.md) |
| ~~**«Viendo» en cascada con el último capítulo visto**~~ | ✅ **Hecho el 2026-08-20**, fase 3 del rediseño: `AnimeRow` + `SidePanel`; desde el 2026-09-01 su botón abre la ficha **por ese episodio** | — | [06](06-gui-y-vistas.md), [03 §12](03-flujos-de-ejecucion.md) |
| ~~**Rediseño completo de la interfaz**~~ | ✅ **Hecho entre el 2026-08-20 y el 2026-08-21**, en 9 fases. No estaba en la lista: se cruzó por delante y cerró las cinco filas anteriores | — | todos los de la GUI |
| ~~**Reproducir los episodios dentro de la aplicación**~~ | ✅ **Hecho entre el 2026-09-23 y el 2026-10-20**, en 7 fases. Deja **B14** y **C12** | — | [05 §9](05-proveedores-y-scraping.md), [06 §12](06-gui-y-vistas.md), [03 §13](03-flujos-de-ejecucion.md) |
| ~~**Bloque «Si te ha gustado X…» (4 animes del mismo género)**~~ | ✅ **Hecho el 2026-10-28** (0.5.0, fase 4): pestaña «Te puede interesar» de la ficha, una búsqueda por género **del proveedor** al abrirla, `PosterGrid` con sello. Sin recomendaciones de fuera (AniList, Jikan). Desde el 2026-12-25 AniList dice **por qué géneros** buscar, no qué recomendar | — | [03 §17](03-flujos-de-ejecucion.md), [06 §8](06-gui-y-vistas.md) |
| ~~**Temporadas y relacionados en la ficha**~~ | ✅ **Hecho el 2026-10-28** (0.5.0, fases 1-3): `RelatedAnime` y formato en los proveedores, `FranchiseService`, pestañas, carrusel, «← Volver a …» y la tarjeta de fin con la secuela. No estaba en la lista. Las relaciones **no se persisten** | — | [04 §1c](04-modelo-de-datos.md), [05 §3 y §3b](05-proveedores-y-scraping.md), [03 §15-§16](03-flujos-de-ejecucion.md), [06 §8](06-gui-y-vistas.md) |
| **Aviso de «nueva temporada» en lo finalizado** (P5, **aparcado**) | `FranchiseService` ya sabe recorrer la línea; faltaría lanzarlo para las filas de «Finalizados» (¿al entrar?, ¿con tope?) y pintar el aviso en la rejilla. 🔴 **Regla ya fijada por el usuario el 2026-10-28**: **no avisar si esa temporada ya está en la biblioteca**, en cualquier estado | decidir cuándo se pide (son peticiones que el usuario no ha pedido) | [03 §15](03-flujos-de-ejecucion.md), [06](06-gui-y-vistas.md) |
| ~~**Convivencia anime + manga**~~ | ✅ **Hecha el 2026-12-24** (0.6.0): tipos y gestor propios sobre una base común, `DB_Mangas.db`, las mismas vistas y piezas de ficha, un lector dentro de la aplicación y el cruce entre los dos medios | — | **[14](14-manga.md)** |
| ~~**Nuevos lanzamientos a dos columnas**~~ · ~~**Filtro Animes/Mangas/Ambos**~~ · ~~**Desplegable global en la esquina**~~ | ⏭️ **Descartados por el usuario el 2026-12-22**: se cambia de medio en el título de la barra, y lo de los dos juntos será la pantalla «Inicio» | — | [14 §4.4](14-manga.md) |
| ~~**Pantalla «Inicio»**~~ | ✅ **Hecha el 2026-12-25** (0.7.0) | — | [14 §7](14-manga.md), [03 §1](03-flujos-de-ejecucion.md) |
| ~~**Apartar lo explícito que LeerCapitulo no marca**~~ | ✅ **Hecho el 2026-12-25** (0.7.0), con la regla que aprobó el usuario | — | [14 §1.11](14-manga.md) |
| ~~**«Te puede interesar» que acierte**~~ | ✅ **Hecho el 2026-12-25** (0.8.0): por los géneros que más caracterizan a la obra, que se cambian con un clic; en el manga, además, por tipo. No estaba en la lista | — | [03 §17](03-flujos-de-ejecucion.md), [06 §8](06-gui-y-vistas.md), [14 §5.4](14-manga.md) |
| ~~**El orden de «Buscar» en AnimeAV1**~~ | ✅ **Hecho el 2026-12-25** (0.8.0): lo pone el sitio, y vale para todo el catálogo. No estaba en la lista | — | [05 §3](05-proveedores-y-scraping.md) |
| ~~**Integrar JKAnime**~~ | ✅ **Hecho el 2026-08-06**: `jkanime.py` (nuevo, v0.1), `main_window.py`, `MiBibliotecaAnime.spec` | — | **[05 §3b](05-proveedores-y-scraping.md)**, [02](02-mapa-de-modulos.md) |
| **Integrar MonosChinos2, TioAnime** | `APIs/anime/<sitio>/` nuevos, miembro nuevo en `AnimeProviderId`, registro en `main_window.py` y `hiddenimports` del `.spec`; si sus hosters no los cubre `APIs/resolvers/`, abrirán el navegador | ninguno — sigue mitigando R2 | [05](05-proveedores-y-scraping.md), [11 §3](11-playbooks.md) |
| ~~**Proveedores de manga**~~ | ✅ **Seis, el 2026-12-24** (0.6.0) | — | [14 §1](14-manga.md) |
| **Exportar e importar la biblioteca** *(idea, sin decidir)* | `AnimeRecord` ya se puede serializar. La biblioteca no tiene copia: `backups/` solo se llena al migrar | ninguno | [04](04-modelo-de-datos.md) |
| **Registro en un fichero en vez de `print`** *(idea, sin decidir)* | En el `.exe`, con `console=False`, se pierde todo diagnóstico | ninguno | [08](08-convenciones-y-estilo.md) |
| **Capítulo de manga por el que continuar tras el anime** | Falta **un dato**, en qué capítulo acaba cada temporada; lo publica MangaUpdates. Lo demás está | ninguno | [14 §6.9](14-manga.md) |

### Orden

El orden lo fija el usuario y no se reinterpreta. Todo lo que ordenó está hecho (la tabla de arriba) y hoy **no hay nada
más ordenado**. Fuera de alcance a propósito: recordar el minuto en que se dejó un vídeo, y elegir calidad o subtítulos,
que los playlists no ofrecen.

---

## 7. Licencia y cumplimiento de la distribución *(nueva, 2026-08-17)*

El proyecto pasó a ser formalmente **GPL-3.0-or-later** el 2026-08-17. Antes de esa fecha el
`README.md` lucía una *badge* de GPL **sin que existiera el fichero `LICENSE`**: es decir, no se
había concedido ninguna licencia y el código era, por defecto, «todos los derechos reservados».

### Qué se hizo

| # | Acción | Dónde | Por qué |
|---|---|---|---|
| L1 | `LICENSE` con el texto GPL-3.0 íntegro (674 líneas) | raíz, `bec0fbc` | Sin él la *badge* no respaldaba nada |
| L2 | Aviso de copyright a nombre del autor + sección «Licencia» | `README.md` | El `LICENSE` por sí solo no dice **de quién** es la obra; la §4 de la GPL obliga a conservar avisos, y no había ninguno que conservar |
| L3 | `LEEME.txt` junto al `.exe` | raíz → `dist/` | **§6**: toda distribución binaria debe indicar cómo obtener el código fuente correspondiente |
| L4 | `THIRD-PARTY-NOTICES.txt` (14 componentes; **20** desde el 2026-10-20) | raíz → `dist/` | MIT, BSD, Apache-2.0, HPND y MPL-2.0 **exigen** reproducir sus avisos en redistribuciones binarias |
| L5 | Reclamos falsos corregidos | `README.md` | Ver §3: «100 % offline» y «sin dependencias web» en una app que vive del scraping |
| L4b | **Seis componentes más** en `THIRD-PARTY-NOTICES.txt` (fase 5 del reproductor, 2026-10-20): `python-mpv` y libmpv, que son nuevos, y **cuatro que ya viajaban** en el `.exe` sin aviso —brotli 1.1.0 (MIT), PySocks 1.7.1 (BSD-3), pyparsing 3.1.4 (MIT) y el `pkg_resources` de setuptools 63.2.0 (MIT)—. Contrastado contra el `PYZ-00.toc` del build nuevo **y** del anterior: los cuatro ya faltaban antes | raíz → `dist/` | Se descubrieron al contrastar el binario, no `requirements.txt` |
| L4c | **La §6 de la GPL para `libmpv-2.dll`**: los avisos dan la versión exacta y los enlaces al fuente de mpv (`6fd80b2003`), FFmpeg (`7d14defcc`) y la receta de compilación (`mpv-winbuild-cmake`, etiqueta `20260923`), **más una oferta de facilitar el fuente** si esos enlaces caen, pidiéndolo en las *Issues* del repositorio. `LEEME.txt` remite ahí. ✅ **Corregido el 2026-10-21**: decía que la receta daba «la versión exacta de cada biblioteca», y **no la da** (L12). Ahora cada biblioteca lleva su origen y su versión, exacta o reconstruida | `THIRD-PARTY-NOTICES.txt`, `LEEME.txt` | La DLL es GPL y viaja en binario: la §6 obliga a dar acceso al fuente correspondiente. ⚠️ **La oferta compromete al autor**: el usuario decidió el 2026-10-21 **mantenerla** (en vez de alojar copias). Cumplirla es posible porque cada versión está identificada |
| L6 | Descargo de responsabilidad sobre el origen de los datos, con qué sale de la máquina y los créditos a los sitios y a los grupos de traducción (2026-12-24) | `LEEME.txt`, `README.md` | — |
| L10 | **Avisos íntegros de lo que va dentro de libmpv y de `pkg_resources`** (2026-10-21). La sección de libmpv la genera `tools/actualizar_libmpv.py` entre marcas: lista cada biblioteca con origen, versión y nota, y reproduce **144 textos propios** (avisos MIT/BSD/ISC/zlib…, deduplicados) y **una sola copia** de cada licencia estándar (GPL-2.0, LGPL-2.0/2.1/3.0, Apache-2.0, MPL-2.0; la GPL-3.0 es el `LICENSE`). Los 9 paquetes de `pkg_resources` (versiones de su `vendored.txt`) van en la sección de setuptools | `THIRD-PARTY-NOTICES.txt` | Son **89** fuentes, más 3 submódulos y 71 crates de Rust (las de `subrandr`), y no se reproducían |
| L11 | La receta de FFmpeg, leída en la etiqueta `20260923` (commit `05a60b3c`): `--enable-gpl --enable-version3`, sin `--enable-nonfree` (2026-10-21). La DLL lo confirma: lleva x264 y x265 y no lleva `fdk-aac` | `THIRD-PARTY-NOTICES.txt` | Se había leído de `master` |

### Compatibilidad de licencias ✅

Comprobado el 2026-08-17 leyendo los `LICENSE` reales de `biblio_anime_env/Lib/site-packages`, con
la lista de paquetes contrastada contra `build/MiBibliotecaAnime/Analysis-00.toc` — **lo que
PyInstaller mete de verdad en el binario**, no lo que declara `requirements.txt`:

| Componente | Licencia | ¿Compatible con GPL-3.0? |
|---|---|---|
| requests 2.32.3, packaging 24.1 | Apache-2.0 | ✅ (con GPLv3, no con GPLv2) |
| urllib3, charset-normalizer, beautifulsoup4, soupsieve, customtkinter | MIT | ✅ |
| idna, darkdetect | BSD-3-Clause | ✅ |
| Pillow 11.0.0 | MIT-CMU (HPND) | ✅ |
| typing_extensions | PSF-2.0 | ✅ |
| **certifi 2024.8.30** | **MPL-2.0** | ✅ vía cláusula 3.3 (*Secondary Licenses*) |
| CPython, Tcl/Tk | PSF-2.0 / BSD-style | ✅ |
| PyInstaller (bootloader) | GPL-2.0 **con excepción** | ✅ no contamina el `.exe` |
| brotli 1.1.0, pyparsing 3.1.4, setuptools 63.2.0 (`pkg_resources`) | MIT | ✅ |
| PySocks 1.7.1 | BSD-3-Clause | ✅ |
| **python-mpv 1.0.8** | **GPL-2.0-or-later o LGPL-2.1-or-later**, a elegir | ✅ (la ficha de la fase 5 lo daba por MIT: no lo es) |
| **libmpv-2.dll** (mpv `v0.41.0-1055-g6fd80b200` + FFmpeg `N-126773-g7d14defcc`) | **GPL-3.0-or-later en conjunto**: mpv compilado sin `-Dgpl=false` y FFmpeg con `--enable-gpl --enable-version3`, sin `nonfree` | ✅ misma licencia que el proyecto; obliga a la §6 (L4c) |

Dos apuntes que costaron una comprobación extra:

- **`customtkinter`**: sus metadatos declaran `CC0`, pero el fichero `LICENSE` real del paquete es
  **MIT © 2023 Tom Schimansky**. Manda el fichero → sí lleva atribución.
- ✅ **`selenium`, `pythonnet` y `shiboken2` están en el venv pero NO viajan en el `.exe`.** Se
  comprobó expresamente: `shiboken2` es GPL/LGPL/comercial y habría sido un conflicto real.

### Qué queda abierto

| # | Pendiente | Gravedad |
|---|---|---|
| **B11** | Origen desconocido de los iconos de la barra lateral → probable incompatibilidad con la GPL (§4 🟡) | 🟡 |
| L7 | Cabeceras `SPDX-License-Identifier` de una línea en los `.py` | 🟢 cosmético |
| L8 | Diálogo «Acerca de» con versión, copyright y licencia — lo sugiere el propio apéndice de la GPL para programas con GUI | 🟢 |
| L9 | El generador de `THIRD-PARTY-NOTICES.txt` vive en el scratchpad, no en el repo. La fase 5 usó otro, `notices_add.py`, que **añade** secciones en vez de regenerar desde cero: tampoco está en el repo. ✅ **La sección de libmpv sí tiene generador en el repo desde el 2026-10-21**: `tools/actualizar_libmpv.py` (ver L10). Lo de Python sigue a mano | 🟢 el fichero caduca al tocar `requirements.txt` |
| **L12** | **Las versiones de las bibliotecas de la DLL son reconstruidas, no certificadas.** La receta clona cada una en la punta de su rama al compilar y no lo anota (ni la release ni la compilación de CI lo publican). La herramienta toma el último commit de esa rama **anterior al arranque de la compilación**; ✅ **coincide con el hash real de mpv y de FFmpeg** en las dos releases probadas (`20260923` y `20261020`), que son los únicos que se pueden contrastar. Los avisos lo dicen así y mantienen la **oferta escrita** como respaldo. La única forma de tenerlas certificadas sería compilar la DLL con versiones fijas | 🟢 asumido y declarado |
| **L13** | **No se ha auditado la compatibilidad de cada biblioteca por separado**: la del conjunto (GPL-3.0) se apoya en que FFmpeg se configura con `--enable-version3` y en las licencias de los ficheros. Casos a mirar si algún día importa: `davs2` (GPL-2, sin comprobar si «o posterior») y los submódulos, que pueden ser solo de pruebas | 🟢 |

⚠️ **`THIRD-PARTY-NOTICES.txt` caduca**: hay que regenerarlo cada vez que cambie una dependencia.
El paso está en el playbook de empaquetado ([11 §6](11-playbooks.md)).
