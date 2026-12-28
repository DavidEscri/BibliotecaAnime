# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Protocolo de recepción de tareas

**Aplica a toda petición, sin excepción y sin que el usuario lo pida.** Antes de actuar, reformula
internamente lo pedido usando [`.claude/COMO-PEDIR-TAREAS.md`](COMO-PEDIR-TAREAS.md) y
[`.claude/docs/`](docs/README.md). Resuelve estos siete puntos:

1. **Tipo de tarea** — refactor · funcionalidad · bug · investigación · documentación · release.
   Determina el resto del encuadre.
2. **¿Persiste algo?** Si roza `AnimeField`, `AnimeRecord`, las tablas de manga o la serialización: las migraciones son
   automáticas desde el 2026-07-30 (`validate_db_integrity()`, `docs/11 §2`), pero la BD del usuario
   tiene datos reales — hay que declarar el esquema bien y probar sobre una **copia**. Sigue siendo lo
   primero que hay que aclarar, y lo que más cambia el tamaño del trabajo.
3. **Ficheros exactos y frontera de alcance.** Las 4 vistas de estado siguen el mismo patrón
   y comparten componentes: decide si la tarea afecta a una o a las cuatro. Y **¿anime, manga o los dos?**: las vistas y
   las piezas de la ficha son las mismas.
4. **¿Es una trampa conocida?** Coteja con `docs/10-invariantes-y-trampas.md` (trampas y reglas, con su
   síntoma) **antes** de investigar desde cero; si lo que falla es un sitio o un hoster, también con
   `docs/05` (o `docs/14`, si es de manga), y si es un script de verificación o una medición, con `docs/09 §6m`.
5. **Nivel de verificación** — ejecutar la GUI · script en el scratchpad · solo lectura. No hay
   tests: si no se ejecuta, se entrega marcado como no verificado.
6. **Diagnosticar vs. arreglar.** Ante un bug, por defecto ambas cosas; parar y consultar si el
   arreglo resulta grande o arriesgado.
7. **¿Desincroniza `.claude/docs/`?** Si sí, decirlo al entregar e indicar qué documentos.

### Cuánto de esto se muestra

| Situación | Qué hacer |
|---|---|
| Petición clara y de bajo riesgo | **Normalizar en silencio** y ejecutar. No mostrar el análisis |
| Ambigua, amplia o de riesgo medio | Abrir con un bloque **«Entiendo que»** de ≤6 líneas (qué · dónde · alcance · verificación · supuestos) y **continuar sin esperar respuesta** |
| Escribe en la BD existente, borra datos, toca git, o el alcance cambia por completo según la respuesta | Presentar el encuadre y **esperar confirmación** |

**Nunca convertir esto en un interrogatorio.** Ante una duda: asumir la opción razonable y
**declarar el supuesto**. Una pregunta bloqueante solo si proceder a ciegas sería inseguro o dejaría
el trabajo inservible. El protocolo existe para acertar a la primera, no para pedir permiso.

---

## Descripción

**BibliotecaAnime** es una aplicación de escritorio para Windows (Python 3.10+, `customtkinter`) que gestiona una
biblioteca personal de anime **y de manga**. Obtiene los datos por *web scraping* de varios sitios, los persiste en SQLite y
cachea los pósters en disco. Todo el estado es local; no hay backend propio.

Desde el 2026-10-20 **reproduce los episodios dentro de la propia ventana**, con mpv incrustado
(`python-mpv` + `libmpv-2.dll`), para los servidores cuyo hoster sabe resolver. Los demás —y cualquier
fallo— **siguen abriendo el navegador**, que es lo que hacía antes.

Desde la **0.5.0** (2026-10-28) la ficha sabe de la **franquicia**: temporada anterior y siguiente en
la cabecera, y pestañas —Episodios · Temporadas y relacionados · Te puede interesar— que **no salen a
la red hasta que se abren**. Y cambiar de vista **conserva** la vista en vez de rehacerla (B13).

Desde la **0.6.0** (2026-12-24) **se lee manga dentro de la aplicación**: se cambia de medio en el título de la barra
lateral. Está resumido en *Manga*, más abajo; todo lo demás de este fichero es del anime o común.

Desde la **0.7.0** (2026-12-25) **se abre en «Inicio»** (`gui/start_view.py`): lo que está a medias, lo que ha salido nuevo de lo
que sigues y lo pendiente, de los dos medios. Se pinta con lo guardado, sin esperar a la red.

Desde la **0.8.0** (2026-12-25) **«Te puede interesar» busca por los géneros que más caracterizan a la obra**, según AniList, que
salen como fichas y se cambian con un clic. En el manga se elige además el tipo de obra, y «Buscar» en AnimeAV1 ordena de verdad
por calificación y por título.

Desde la **0.8.3** (2026-12-28) hay **«Ajustes»** en el pie de la barra: el tema, que se recuerda, y si se enseña el contenido
para adultos del manga, oculto por defecto. La interfaz lleva animaciones cortas y el manga se prepara solo al arrancar.

---

## Comandos

```bash
pip install -r requirements.txt      # dependencias
python src/app.py                    # ejecutar (desde la raíz del repo)
# reproductor: vendor/libmpv-2.dll (120 MB, fuera del repo) → paso 4 del README.md, o bien:
python tools/actualizar_libmpv.py --tag 20260923 --apply   # baja, prueba e instala la DLL y regenera sus avisos
pyinstaller MiBibliotecaAnime.spec   # generar dist/MiBibliotecaAnime_v<APP_VERSION>/
```

- `src/` usa **imports absolutos con raíz en `src`** (`from gui.main_window import ...`), por lo que hay que lanzar
  `app.py` como script (esto pone `src` en `sys.path`); `python -m src.app` **no** funciona.
- El directorio de trabajo es irrelevante: `get_resource_path()` calcula la raíz del proyecto desde
  `src/utils/utils.py`, no desde el cwd.
- **No hay suite de tests, linter ni formateador configurados.** `TESTS/` está en `.gitignore` y contiene ejemplos de
  terceros y scripts sueltos de scraping, no tests del proyecto. No inventes comandos de test.
- `.vscode/launch.json` y `tasks.json` lanzan la app con el intérprete de `biblio_anime_env/`.
- **`vendor/libmpv-2.dll` no está en el repositorio** (supera el límite de 100 MB de GitHub; `vendor/`
  está en `.gitignore`). Sin ella la app arranca y funciona, pero **todo servidor se abre en el
  navegador**; y el `.spec` **se niega a compilar**. URL, nombre del `.7z` y sha256: paso 4 del
  `README.md`.
- 🆕 **`tools/actualizar_libmpv.py`** (2026-10-21) es la forma de poner o **actualizar** la DLL: la
  baja de la release de shinchiro, la prueba con python-mpv, reconstruye la versión de cada
  biblioteca que lleva y regenera la sección de libmpv de `THIRD-PARTY-NOTICES.txt` y el paso 4 del
  `README.md` **entre sus marcas** (no edites a mano lo que hay entre ellas). Sin `--apply` va en
  seco. Vive fuera de `src/`, así que no va en el `.exe` ni en `hiddenimports`. 🔴 **Cambiar la DLL sin
  pasarla deja los avisos de licencia mintiendo.**

---

## Arquitectura

### Dónde está el detalle de cada capa

**Antes de tocar una de estas carpetas, abre su documento**: no se carga solo.

| Vas a tocar | Lee antes |
|---|---|
| `src/APIs/` — proveedores de anime, *fallback*, resolutores de vídeo | [docs/15-resumen-proveedores.md](docs/15-resumen-proveedores.md) |
| `src/dataPersistence/` y `src/utils/db/` — `ANIMES`, `AnimeRecord`, estados, migraciones | [docs/16-resumen-persistencia.md](docs/16-resumen-persistencia.md) |
| `src/gui/` y los pósters de `src/utils/utils.py` — vistas, componentes, ficha, reproductor | [docs/17-resumen-gui.md](docs/17-resumen-gui.md) |

### Lo que no se puede romper, toques lo que toques

- 🔴 La GUI **nunca** habla con un sitio concreto: todo pasa por `AnimeProviderManager`. Los tipos de dominio solo se
  definen en `APIs/common/models.py`, y el `value` de `AnimeProviderId` **se persiste**: elegirlo es permanente.
- 🔴 `DB_Animes.db` y `DB_Mangas.db` son **irrecuperables**: se prueba sobre una **copia**. `watched_episodes` va en
  rangos comprimidos y **nunca se escribe a mano**. La migración es automática; actualizar `AnimeRecord`, no.
- 🔴 **Un anime tiene dos identidades** en la ficha, la del proveedor que la sirve y la de la fila guardada. BD y pósters
  usan la segunda, y quien abra una ficha de algo que puede estar guardado pasa `anime_record=`
  ([trampa 13](docs/10-invariantes-y-trampas.md)).
- 🔴 **Dos temporadas no son el mismo anime**: toda identidad por título pasa por
  `AnimeProviderManager.title_similarity()` ([regla R19](docs/10-invariantes-y-trampas.md)).
- 🔴 Lo que escribe en la biblioteca sin que el usuario lo pida va con **`strict=True`**, y nunca con una respuesta vacía.
- 🔴 **Ningún color literal** fuera de `gui/theme.py`, y ningún marco sin `fg_color`
  ([regla R7](docs/10-invariantes-y-trampas.md)). **Una vista compone, no dibuja**: una variante es un parámetro, no una
  copia, y una vista no sabe si pinta anime o manga.
- 🔴 Todo widget de CustomTkinter lleva **`font=`** ([R20](docs/10-invariantes-y-trampas.md)); nada que viva toda la sesión
  apunta a un widget que se destruye ([R16-R18](docs/10-invariantes-y-trampas.md)); `bind()` lleva **`add="+"`**
  ([R11](docs/10-invariantes-y-trampas.md)); lo que se repite se dibuja y todo marco transparente lleva `corner_radius=0`
  ([R33 y R34](docs/10-invariantes-y-trampas.md)); lo que se enciende, se desliza o crece pasa por **`animator`**
  ([R35](docs/10-invariantes-y-trampas.md)).
- 🔴 `load_mpv()` no se llama en el hilo de Tk ([R24](docs/10-invariantes-y-trampas.md)), y **ningún cambio puede dejar la
  reproducción peor que abrir el navegador**. Cada hoster lleva **sus** cabeceras, ninguna «por si acaso».

### 3b. Manga (`src/gui/manga/`, `src/APIs/manga/`, `src/APIs/metadata/`) *(2026-12-24, versión 0.6.0)*

Todo lo propio del manga está en [`docs/14`](docs/14-manga.md), que empieza por una tabla «Si quieres…». Lo que hay que
saber antes de tocar nada:

- 🔴 **El manga no estorba al arranque**: se prepara solo, en segundo plano, 5 s después de verse «Inicio», también para quien no
  entre nunca (decidido el 2026-12-27; antes no pagaba nada). La puerta es `MainWindow.__open_manga()`; el `import` va dentro de una función. `BIBLIOTECA_MANGA=0` apaga el
  modo entero, para comprobar que el anime no nota nada.
- **Seis sitios, y sin *fallback***: LeerCapitulo, ManhwaWeb, HeavenManga, MangaDex, InManga y AnimeBBG, en ese orden de
  preferencia. Una obra se busca **en todos y se junta**; `MangaProviderManager.ask()` pregunta a uno y distingue «no hay»
  de «ha fallado». El desplegable solo manda en la portada y en «Te puede interesar».
- 🔴 **La obra es nuestra; cada sitio es un vínculo.** El progreso cuelga de `MANGAS.id` y del **número de capítulo**, nunca
  del id de un sitio. Lo leído se dice en un solo sitio: `read_chapters`.
- 🔴 **Identidad**: dentro del manga, `same_work()`, y lo dudoso se pregunta. **Entre un anime y su manga, nunca
  `title_similarity()`**, que da 0 a toda segunda temporada: se va por el id de MyAnimeList y las relaciones de AniList
  (`bridge_rules.py`).
- 🔴 **Las obras para adultos están ocultas por defecto** y se enseñan desde «Ajustes», solo de LeerCapitulo y MangaDex.
  **Las que sexualizan a menores no se enseñan nunca**, y un sitio que no permita distinguirlas no da nada para adultos.
  Lo que LeerCapitulo o MangaDex ponen ahí se quita en los seis. Qué
  cuenta como +18 y quién lo decide, en [`docs/14 §1.11 y §1.12`](docs/14-manga.md).
- 🔴 **Nada de saltarse protecciones**: un sitio que ponga un reto se retira. Un 403 o un 429 lo deja en pausa 30 minutos.
- **La ficha** (`manga_window.py`) usa las piezas de la del anime; quién es la obra y qué se escribe lo decide `Work`
  (`work.py`, sin Tk). La lista de capítulos es **un lienzo**: One Piece tiene 1 280 filas.
- **El lector** es `MangaReader` + `PagePipeline` (el motor, que no sabe de sitios) y `ReaderHost`, que decide. Tira, página
  y doble; **→ avanza en los tres**, y en doble la primera página va a la derecha. Leído es haber visto el 80 % de las
  páginas, no llegar al final. Si un sitio no da el capítulo se prueba el siguiente; si ninguno, se **ofrece** el navegador.
- **`DB_Mangas.db` va en modo WAL**, con una conexión abierta: con la aplicación en marcha son tres ficheros.
- 🔴 **Las carátulas no pasan por `utils.py`**: `one-piece.jpg` ya es del anime. Van con `CoverStore`, por
  `MangaRecord.cover_name` y **nunca por el número de la obra solo**: otra biblioteca vuelve a contar desde el 1
  ([regla R30](docs/10-invariantes-y-trampas.md)).
- 🔴 **Lo que llega de un hilo no se pinta en el otro medio**: se mira `main_window.current_media`
  ([regla R29](docs/10-invariantes-y-trampas.md)).
- **Qué sale de la máquina**: a AniList, el título o el id de una obra —también de un anime, al abrir «Te puede interesar»— y las sospechosas que no se han abierto, aunque no se entre en el manga; a MangaDex, cómo fue la descarga de cada página que
  sirva su red, porque lo piden sus condiciones. Está contado en `LEEME.txt`: si cambia, se cambia allí.

Añadir un sitio, diagnosticar uno roto y qué pasa si un capítulo no abre: [`docs/14 §1.10, §1.7 y §2b.6`](docs/14-manga.md).

### 4. Concurrencia

- Toda petición HTTP va en un hilo daemon; nunca en el hilo de Tkinter. ✅ **Sin excepciones desde el
  2026-10-27**: la última —los cuatro `add_to_*` de la ficha, que bajaban el póster en el hilo de
  Tk— salió con B7; la anterior —el póster de la ficha cuando no estaba en disco— con la auditoría
  de rendimiento del 2026-10-21, que dio el hilo por limpio sin serlo. 🆕 Y **toda petición lleva timeout**: las búsquedas de AnimeAV1 (`_fetch`) y
  tres de AnimeFLV no lo tenían, y un servidor colgado dejaba «Buscar» cargando para siempre.
- 🔴 **Los eventos de mpv llegan en su propio hilo (`MPVEventHandlerThread`), y desde él no se llama a
  Tk ni con `after()`**: `after()` desde otro hilo espera a que Tk lo atienda, y `terminate()` desde Tk
  espera a ese hilo. Los callbacks solo dejan el dato en atributos o en una cola, y `VideoPlayer` lo
  recoge con un sondeo de 100 ms ([trampa 23](docs/10-invariantes-y-trampas.md),
  [`docs/07 §1b`](docs/07-concurrencia-e-hilos.md)).
- Una respuesta que puede llegar tarde lleva **número de petición** y se descarta si ya no es la última
  (servidores, resolución y cambio de episodio en la ficha).
- 🆕 `EpisodeRefresher` (2026-10-27) lanza **como mucho un hilo daemon por proveedor**, que muere al
  vaciar su cola; su estado compartido va bajo un `Lock`, y escribir en la BD y avisar a las vistas
  vuelve al hilo de Tk con `after(0, …)`.
- 🆕 `FranchiseService` (0.5.0) lanza **un hilo por llamada**; su caché va bajo un `Lock` y las
  peticiones a un mismo proveedor, bajo **otro lock por proveedor** que las turna y espacia. La ficha
  suma tres hilos más: pósters de las pestañas, abrir un relacionado no guardado y «Te puede
  interesar». El inventario, en [`docs/07 §1`](docs/07-concurrencia-e-hilos.md); los del manga, en `docs/14`.
- 🆕 Las vistas **ocultas siguen vivas**: sus suscripciones a `EpisodeRefresher` las repintan aunque
  no se vean. La ficha no: sus hilos comprueban que sigue en pantalla además del número de petición.
- 🆕 **Una `requests.Session` por hilo, nunca compartida** (2026-10-27, B16). AnimeAV1 (`_fetch`) y
  las descargas de pósters piden con `thread_session()` (`utils/http_session.py`): la sesión vive en
  un `threading.local`, muere con su hilo y **no guarda cookies**, así que solo se reutiliza la
  conexión. Gana quien pide varias cosas seguidas —precarga, refresco, el pool de pósters—; un hilo
  de una sola petición abre la suya como antes. ⚠️ **Donde hagan falta cookies no sirve**: la ficha
  de JKAnime sigue con su `Session` propia para el CSRF ([`docs/07 §1c`](docs/07-concurrencia-e-hilos.md)).
- 🔴 **El recolector de basura solo actúa en el hilo de Tk** (`collect_only_on_tk()`, `utils/threads.py`, 2026-12-28): si
  suelta la imagen de un widget destruido en otro hilo al que Tk esté esperando, **la aplicación se congela**. No se activa
  `gc` ni se llama a `gc.collect()` desde un hilo, y los hilos se lanzan con `start_thread()` ([regla R28](docs/10-invariantes-y-trampas.md)).
- Para reprogramar trabajo en el hilo de UI, usar `self.after(delay, callback)`.
- ⚠️ **El `time.sleep(0.1)` tras `clear_frame()` desapareció de las seis vistas.** Solo estaba para que
  `winfo_width()` no valiera 1 al calcular columnas; con rejillas de número fijo no se mide nada. **No
  lo reintroduzcas**, ni añadas ningún `sleep` en el hilo de UI.
- Antes de tocar un widget desde un callback diferido, comprobar `widget.winfo_exists()` — el frame puede haberse
  destruido.

---

## Convenciones

- **Idioma**: identificadores en inglés; comentarios, `print` de log y textos de UI en **español** (con tildes).
- **Cabecera de módulo obligatoria**: todo `.py` empieza con `__author__`, `__subsystem__`, `__module__`,
  `__version__` e `__info__`.
- **Singletons**: son 14 —los nueve proveedores, los dos gestores y las tres persistencias— y la lista está en
  [`docs/08 §4`](docs/08-convenciones-y-estilo.md). Los del manga los pide `MangaHub`. Son clases envoltorio cuyo `__new__` devuelve la instancia real (no la envoltura),
  por lo que se anotan con el tipo real: `mgr: AnimeProviderManager = AnimeProviderManagerSingleton()`.
- **Métodos privados**: prefijo `__` (name mangling).
- **Type hints**: se mezcla `typing` (`List`, `Optional`, `Union`) con sintaxis 3.10 (`AnimeInfo | None`). El proyecto
  requiere **Python 3.10+**.
- No hay logging estructurado: se usa `print`.

---

## Notas de mantenimiento

- **`MiBibliotecaAnime.spec`**: `hiddenimports` lleva todos los módulos de `src/` y
  `mpv` —que `video_player.py` importa **dentro** de `load_mpv()` y el análisis estático no ve—. ✅ Auditado con AST en las
  dos direcciones: todos resuelven a ficheros reales y **ningún módulo queda sin declarar** salvo `app.py`, que es el script
  de entrada. 🔴 **Todo módulo nuevo bajo `src/` hay que declararlo aquí**, o el `.exe` compila y revienta: al arrancar o,
  si es del manga, al entrar en ese modo.
- **`binaries`** lleva `('vendor/libmpv-2.dll', 'vendor')` —destino **`vendor`**, no `'.'`—, porque
  `load_mpv()` la busca en `get_resource_path("vendor")`, que en el `.exe` es `_internal/vendor`; y
  `python-mpv` solo la encuentra si su carpeta está en `%PATH%`, que es lo que `load_mpv()` arregla
  antes del `import` ([trampa 12e](docs/10-invariantes-y-trampas.md)). Sin la DLL, el `.spec` para
  con `SystemExit`. ✅ **Verificado compilando el 2026-10-20**: el `.exe`, lanzado **fuera del repo y sin
  la DLL en `%PATH%`**, reproduce AnimeAV1 por `HLS` y JKAnime por Desu, y carga la DLL de
  `_internal\vendor`. `dist/` pasa de **38 a 153 MB**.
  🆕 **Y desde el 2026-10-21 se para también si la DLL no es la que describen los avisos**: compara
  su sha256 con el de la sección generada de `THIRD-PARTY-NOTICES.txt` y la del paso 4 del
  `README.md`. Se arregla pasando `tools/actualizar_libmpv.py`, nunca editando el sha a mano. No
  comprueba si hay una DLL más reciente, a propósito: actualizar es una decisión.
  ✅ **0.2.2 compilada y probada por el usuario el 2026-10-21** (`HLS`, Desu y navegador).
- La versión de la app vive en `APP_VERSION` dentro del `.spec`, **y** en el `USER_AGENT` de `mangadex.py` y de `anilist.py`.
- `resources/DB/` y las carpetas de pósters están en `.gitignore`: se generan en tiempo de ejecución.
- Hay **2** `# TODO:` en el código, los dos en `jkanime.py`: uno dentro de `search_animes_by_query` (con texto vacío,
  buscar en el directorio en vez de en `SEARCH_URL`) y otro dentro de `get_recent_animes` (acotar lo que recoge de la
  portada). Se citan **por su texto, no por su línea**. El de alternar entre manga y anime se cerró con la 0.6.0.
  ⚠️ **Este apartado se ha equivocado tres veces**: inventaríalos con `git grep -n "TODO" -- src/` **después de cada cambio
  en `src/`**, no de memoria, y **mira lo que devuelve** (detalle en [`docs/12 §2`](docs/12-deuda-tecnica-y-roadmap.md)).
- ✅ **`datas` del `.spec` ya no lleva datos de usuario** (2026-08-17). Hasta entonces empaquetaba `resources/DB` y
  las 6 carpetas de pósters, así que el `.exe` distribuía la biblioteca **y las preferencias** del desarrollador.
  Hoy contiene **solo `resources/images/utils`**: la app crea el resto en el primer arranque. **No las vuelvas a
  añadir.** Dos trampas asociadas, ambas silenciosas: PyInstaller **ignora las carpetas vacías** (por eso parecían
  obligatorias) y los destinos de `datas` caen **dentro de `_internal/`**, no junto al `.exe` — por eso los ficheros
  legales se copian en un bloque posterior a `COLLECT`.
  Ver [`docs/10 § trampas 12c y 12d`](docs/10-invariantes-y-trampas.md) y [`docs/12 §7`](docs/12-deuda-tecnica-y-roadmap.md).
- **Licencia: GPL-3.0-or-later** desde el 2026-08-17. `LICENSE` (texto íntegro), aviso de copyright en el `README.md`,
  y `LEEME.txt` + `THIRD-PARTY-NOTICES.txt` que se copian junto al `.exe` al empaquetar — no son opcionales: cubren
  la §6 de la GPL y los avisos MIT/BSD/Apache/MPL de las dependencias. ⚠️ **`THIRD-PARTY-NOTICES.txt` caduca al tocar
  `requirements.txt`**; regenéralo ([`docs/11 §6`](docs/11-playbooks.md)). Estado completo en
  [`docs/12 §7`](docs/12-deuda-tecnica-y-roadmap.md).
  🆕 **El reproductor (2026-10-20)**: `python-mpv` es **GPL-2.0+ o LGPL-2.1+** y **`libmpv-2.dll` es
  GPL-3.0+ en conjunto** (mpv sin `-Dgpl=false`, FFmpeg con `--enable-gpl --enable-version3`, sin
  `nonfree`): compatibles con el proyecto. Los avisos pasan de 14 a **20** componentes —cuatro ya
  viajaban en el `.exe` sin aviso— y, por la §6, dan la versión exacta y los enlaces al fuente de mpv,
  FFmpeg y la receta de compilación, **más una oferta de facilitar el fuente** si caen.
  ⚠️ **Esa oferta compromete al autor**, y el usuario decidió mantenerla (2026-10-21).
  ✅ **L10 y L11 cerrados el 2026-10-21**: la DLL lleva **89** bibliotecas (más submódulos y 71 crates
  de Rust), y sus avisos van íntegros —el fichero pasa de 2 460 a 16 810 líneas—; la licencia de
  FFmpeg se comprobó en la etiqueta exacta. ⚠️ **La receta no anota qué versión de cada biblioteca
  compila**: las de los avisos son **reconstruidas** (último commit antes de compilar), y así lo dicen;
  el método acierta el hash real de mpv y de FFmpeg en las dos releases probadas (L12).
- ⚠️ **Los iconos `viendo_light/dark.png` y `pendientes_light/dark.png` existen en
  `resources/images/utils/` pero NO se usan, y activarlos no funcionaría**: ✅ comprobado, **los dos
  dibujos de cada par son de tinta negra**, así que como par (claro, oscuro) el del tema oscuro sería
  invisible. El icono único vale porque es bicolor. El código comentado que los invocaba se retiró el
  2026-08-21; si se quieren pares de verdad, hay que **redibujarlos**
  ([`docs/11 §5`](docs/11-playbooks.md)). Los cuatro PNG siguen **sin trackear**.
- **Todo lo gráfico que ha dibujado el proyecto se hace con PIL en tiempo de ejecución**, no como PNG
  en `resources/`: el pin del proveedor (2026-08-06), las estrellas de la calificación, los cuatro
  glifos de estado (`StatusPill.icon()`), los dos iconos de estado vacío (`empty_state.glyph()`) y,
  desde el 2026-09-24, los **15 glifos del reproductor** y su aro de «Cargando» (`player_icon()`).
  Todos se supermuestrean a 8x y se reducen con LANCZOS —sin eso un trazo diagonal sale dentado— y se
  cachean como `CTkImage` con variante clara y oscura. Receta en
  [`docs/11 §5`](docs/11-playbooks.md). ⚠️ El pin se distingue por **color** (azul/gris; en el manga, su acento/gris), no por
  relleno vs. contorno: la silueta contorneada es ilegible a los 20×20 a los que se pinta.
- ⚠️ **Los ~7 iconos de la sidebar son de origen desconocido** y
  probablemente incompatibles con la GPL del proyecto. Sus metadatos (512×512, `Software:
  www.inkscape.org`, DPI distintos entre sí) apuntan a descargas de **Flaticon**, cuya licencia
  gratuita **no permite sublicenciar**. Los dos GIF de carga, que tampoco se sabía de dónde eran, se borraron el 2026-12-25.
  La salida más probable es **redibujarlos con PIL**, como ya se hizo con el pin. Es la deuda **B11**:
  evidencia y alternativas en [`docs/12 §4`](docs/12-deuda-tecnica-y-roadmap.md).

---

## Roadmap

**El orden lo fija el usuario y no se reinterpreta.** La historia de lo hecho, con sus decisiones, en
[`docs/12 §6`](docs/12-deuda-tecnica-y-roadmap.md).

**No hay nada más ordenado por el usuario.** Ideas abiertas, sin orden:

- **P5**: aviso de «nueva temporada» en «Finalizados», aparcado con su regla: **no avisar si esa temporada ya está en la
  biblioteca**, en cualquier estado. `FranchiseService` ya sabe recorrer la línea; falta decidir cuándo se pide.
- **Capítulo ↔ episodio**, lo que mejor continúa el manga: falta un dato, en qué capítulo acaba cada temporada ([`docs/14 §6.9`](docs/14-manga.md)).
- Más proveedores de anime (MonosChinos2, TioAnime): **AnimeFLV ha cerrado** (**B23**) y quedan dos.

**Decidido que no**: leer sin conexión, un modo «Ambos», un botón para no volver a ver una obra, elegir a mano de qué sitio se lee, persistir las relaciones del
anime, recordar el minuto de un vídeo y descargar episodios.

**Deuda abierta**, por orden de lo que más molesta ([`docs/12 §4`](docs/12-deuda-tecnica-y-roadmap.md)):

1. **B23**: las filas de AnimeFLV esperan sus fallos. El usuario decidió no tocarlo de momento.
2. **B14**: hosters sin resolutor, que siguen abriendo el navegador.
3. **B11**: los iconos de la barra lateral son de origen desconocido.
4. **C12**: la DLL de libmpv no está en el repo; un clon limpio no compila el `.exe` sin el paso 4 del README.

---

## Documentación detallada — `.claude/docs/`

Este fichero es el **resumen de entrada**. La documentación profunda, verificada contra el código y
contra los sitios reales, vive en [`.claude/docs/`](docs/README.md).

Guía de colaboración (cómo plantear una tarea en este repo, qué asumo por defecto y qué palancas
cambian mi comportamiento): [`.claude/COMO-PEDIR-TAREAS.md`](COMO-PEDIR-TAREAS.md).

🔴 **En `.claude/` solo son permanentes, y van en git, este fichero, `COMO-PEDIR-TAREAS.md` y `docs/`.** Lo demás —planes, informes,
medidas— es temporal y se borra al cerrarse: lo que haya que recordar se pasa antes a `docs/`, que no puede apoyarse en ello. La
excepción es el arnés de pruebas, `plan-manga/arnes/`, con los datos que lee ([`docs/09 §6n`](docs/09-verificacion-y-pruebas.md)).

**Antes de tocar cualquier cosa, lee [`docs/10-invariantes-y-trampas.md`](docs/10-invariantes-y-trampas.md)**
— las trampas, con su síntoma observable, y las reglas que sostienen arreglos. Lo que no es
del código vive en su documento: el comportamiento de los sitios y los hosters, en
[`docs/05`](docs/05-proveedores-y-scraping.md); lo que engaña a un script de verificación o a una
medición, en [`docs/09 §6m`](docs/09-verificacion-y-pruebas.md).

| Documento | Qué responde |
|---|---|
| [docs/README.md](docs/README.md) | Índice, mapa de lectura «si tocas X, lee Y», cómo mantenerlo vivo |
| [docs/01-arquitectura.md](docs/01-arquitectura.md) | Capas, dependencias permitidas/prohibidas, invariantes de diseño |
| [docs/02-mapa-de-modulos.md](docs/02-mapa-de-modulos.md) | Ficha por módulo: API pública, dependencias, efectos secundarios |
| [docs/03-flujos-de-ejecucion.md](docs/03-flujos-de-ejecucion.md) | Los **17** flujos en diagramas de secuencia, con el hilo de cada paso |
| [docs/04-modelo-de-datos.md](docs/04-modelo-de-datos.md) | `AnimeInfo` vs `AnimeRecord`, esquema real de `ANIMES`, rangos, estados |
| [docs/05-proveedores-y-scraping.md](docs/05-proveedores-y-scraping.md) | Contrato, payload de AnimeAV1, selectores de AnimeFLV, fallback, diagnóstico, **las trampas de cada sitio y los hosters de vídeo con sus cabeceras (§9)** |
| [docs/06-gui-y-vistas.md](docs/06-gui-y-vistas.md) | `MainWindow` como hub, ciclo de vida de una vista, layout, temas |
| [docs/07-concurrencia-e-hilos.md](docs/07-concurrencia-e-hilos.md) | Qué corre en qué hilo, reglas y carreras conocidas |
| [docs/08-convenciones-y-estilo.md](docs/08-convenciones-y-estilo.md) | Cabecera obligatoria, singletons, **plantillas copiables** |
| [docs/09-verificacion-y-pruebas.md](docs/09-verificacion-y-pruebas.md) | Cómo probar cada capa sin GUI; scripts listos; **lo que engaña a un script (§6m)**; checklist manual |
| [docs/10-invariantes-y-trampas.md](docs/10-invariantes-y-trampas.md) | **Empieza por aquí.** Trampas con síntoma observable y reglas |
| [docs/11-playbooks.md](docs/11-playbooks.md) | Recetas: añadir vista, columna, proveedor, campo, **resolutor**; empaquetar |
| [docs/12-deuda-tecnica-y-roadmap.md](docs/12-deuda-tecnica-y-roadmap.md) | TODOs, discrepancias, riesgos, roadmap técnico **y licencia/cumplimiento de la distribución (§7)** |
| [docs/13-selector-de-proveedor.md](docs/13-selector-de-proveedor.md) | Selector de proveedor, `DB_user.db` **y la columna `provider_id`** (§14). **Léelo antes de tocar `animeProviderMgr.py`, `main_window.py` o `anime_window.py`** |
| [docs/14-manga.md](docs/14-manga.md) | **Todo lo propio del manga**: los seis sitios, el lector, `DB_Mangas.db`, el modo manga, la ficha y el cruce con el anime. **Léelo antes de tocar nada con «manga» en el nombre** |
| [docs/15-resumen-proveedores.md](docs/15-resumen-proveedores.md) | Resumen de `src/APIs/`: contrato, *fallback*, qué proveedor manda, resolutores |
| [docs/16-resumen-persistencia.md](docs/16-resumen-persistencia.md) | Resumen de la persistencia: las tres bases, `AnimeRecord`, estados, migraciones |
| [docs/17-resumen-gui.md](docs/17-resumen-gui.md) | Resumen de la GUI: componentes, vistas, ficha, pósters y reproductor |

> Los documentos marcan la procedencia de cada afirmación: ✅ verificado en ejecución ·
> 📖 leído en código · ⚠️ sin verificar.
