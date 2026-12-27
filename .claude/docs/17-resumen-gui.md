# 17 — Resumen de la GUI

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código. Salió de `.claude/CLAUDE.md` para que no se cargue en cada sesión |
| **Cubre** | `src/gui/`, salvo lo del manga ([14](14-manga.md)), y los pósters de `src/utils/utils.py` |

Es el **resumen** de la capa; el detalle está en los documentos que enlaza. Lo general —protocolo, manga, concurrencia,
convenciones— sigue en [`.claude/CLAUDE.md`](../CLAUDE.md).

---

## 3. GUI (`src/gui/`)

**Rediseñada por completo entre el 2026-08-20 y el 2026-08-21** (9 fases). La GUI pasó de 1 800 a **6 800** líneas y ganó
dos piezas que antes no existían:

- **`gui/theme.py`** — `Theme` (los tokens de color en tuplas `(claro, oscuro)` + tipografía) y
  `Metrics` (medidas). 🔴 **Ningún color literal fuera de este módulo**; si hace falta uno que no
  está, se añade el token primero. Comprobable: `git grep -nE "#[0-9A-Fa-f]{6}" -- src/` solo debe
  devolver `theme.py`.
  ⚠️ **Ese grep no detecta el defecto contrario**: un marco **sin `fg_color`** no sale transparente
  ni hereda del padre — sale del gris por defecto de CustomTkinter, que no es de `Theme`. No hay
  literal que buscar, porque el problema es la **ausencia** de uno. Le pasaba a la pantalla de carga
  hasta el 2026-08-31 ([regla R7](10-invariantes-y-trampas.md)).
- **`gui/components/`** — **43** piezas compartidas (inventario en [`docs/02`](02-mapa-de-modulos.md)): `Sidebar`, `ViewHeader`, `PosterGrid`, `Pager`,
  `AnimeRow`, `SidePanel`, `ResumeBand`, `RatingStars`, `StatusPill`, `GenreChips`, `EmptyState`,
  desde el 2026-09-24 **`VideoPlayer`** (`video_player.py`, ver *El reproductor acoplado* más abajo),
  desde el 2026-10-21 **`OrderMenu`**, el desplegable de orden de tres vistas, y desde la 0.5.0
  **`TabBar`** (pestañas con cuerpo perezoso) y **`franchise_cards`** (carrusel, tarjetas de
  relacionado y la ficha de formato dibujada con PIL).
  🔴 **Lo que se repite se dibuja, no se llena de widgets** (2026-12-26). Lo que tarda una pantalla es proporcional a sus
  ventanas de Tk, y cada widget son de dos a cuatro: filas, celdas, estrellas, pestañas y destinos de la barra heredan de
  `PaintedFrame`. Y todo marco transparente lleva `corner_radius=0`, porque si no dibuja esquinas que no se ven
  ([reglas R33 y R34](10-invariantes-y-trampas.md)).
  **Lo que se enciende, se desliza o crece pasa por `animator`** (`gui/animation.py`): el dato cambia al momento y lo que tarda
  es el dibujo. El fondo de una pieza dibujada se cambia con `_fade_to()`, no con `configure()` ([regla R35](10-invariantes-y-trampas.md)).
  🔴 **Todo widget de CustomTkinter lleva `font=`, aunque no tenga texto** (2026-10-28). Sin ella crea
  su propio `CTkFont` en un ciclo de referencias, y si el recolector lo libera en un hilo recién creado
  por el de Tk, **la aplicación se congela** sin error ([regla R20](10-invariantes-y-trampas.md)).
  ✅ **Ninguno sin ella desde el 2026-10-29** (B18 cerrada); se comprueba recorriendo `src/` con `ast`
  en busca de `CTkLabel`, `CTkButton`… sin `font=`.
  🔴 **Nada que viva toda la sesión puede apuntar a un widget que se destruye** (2026-10-21). En
  CustomTkinter 5.2.2 hay tres formas silenciosas de hacerlo, y las tres hacían crecer la memoria
  con cada cambio de vista (49 → 239 MB en 75):
  - un `CTkImage` compartido, porque `CTkLabel`/`CTkButton` no se desapuntan de él al
    destruirse. Las cachés de iconos guardan **el dibujo PIL** y devuelven un `CTkImage` nuevo;
  - un `ctk.CTkOptionMenu` que se destruye, porque su menú se queda en el registro de escalado.
    Para eso está `OrderMenu`;
  - un `bind_all()` sin `deletecommand()`.
  Son las [reglas R16-R18](10-invariantes-y-trampas.md), y se miden como dice
  [`docs/09 §6j`](09-verificacion-y-pruebas.md).
  ⚠️ **En CustomTkinter `width` y `height` son una petición, no un contrato.** Un `CTkFrame` vacío no
  mide cero, un `CTkLabel` no se recorta a su `height` y un `CTkButton` se pinta al ancho que necesita
  su rejilla interna, no al que se le pidió. Quien coloque con `place()` y lleve él la cuenta —hoy
  `GenreChips`— tiene que sumar esa reserva y **comprobarla leyendo `winfo_reqwidth()`**, no
  `cget("width")` ([trampas 16 y 17 y regla R10](10-invariantes-y-trampas.md),
  [`docs/09 §6d`](09-verificacion-y-pruebas.md)).
  🔴 **Y atar un evento encima de uno de estos widgets tiene dos reglas.** `bind()` sin `add="+"`
  **sustituye** el manejador que ya hubiera, y CustomTkinter monta los suyos **dentro** (`_clicked`,
  su hover): excluir un botón de un recorrido recursivo **no excluye su canvas ni su etiqueta**, que
  es donde cae el ratón. Las dos juntas dejaron la píldora de `AnimeRow` **sin ejecutar nunca su
  `command`** —y «Empezar» sin mover nada a «Viendo»— durante diez días, en silencio
  ([regla R11](10-invariantes-y-trampas.md), [`docs/09 §6e`](09-verificacion-y-pruebas.md)).

🔴 **Una vista compone, no dibuja.** Si necesita una variante de un componente, **se le añade un
parámetro; no se bifurca el fichero**. Es lo que mantiene `AnimeRow` en un solo módulo para «Viendo»
y «Pendientes», y `PosterGrid` sirviendo a las tres rejillas.

🔴 **Y desde la 0.6.0, una vista no sabe si pinta anime o manga.** Recibe una **fuente** (`LibrarySource` o
`CatalogSource`, en `gui/media_source.py`) que le da `LibraryItem` con las frases ya hechas; ni las vistas ni los
componentes importan la persistencia o los proveedores. La del anime es `gui/anime_source.py`. Una diferencia entre
medios va en la fuente o en un parámetro (`accent=`, `media=`), nunca en una copia
([`docs/01 I13`](01-arquitectura.md)).

`MainWindow` (CTk) sigue siendo el **hub compartido**: mantiene `content_frame` (un
`CTkScrollableFrame` único que todas las vistas reutilizan), `player_frame` (el panel del reproductor,
**hermano** de `content_frame`), `sidebar_frame`, las listas cacheadas
(`recent_animes`, `favourite_animes`, …), `animes_persistence`, `user_persistence`,
`anime_provider_mgr` y `last_search_instance`. Cada vista recibe `main_window` y muta ese estado
directamente; no hay router ni gestor de vistas.

Añade `navigate_to(DestinationKey)` —abrir otra vista del medio en uso, que es lo que usan los botones
de los estados vacíos—, `set_mode(media)` y `retry_recent_animes()`.

Arranque:
0. `__init__` registra los proveedores y arranca `UserPersistence` **de forma síncrona** para aplicar el proveedor
   predeterminado del usuario antes de la primera petición y de construir el desplegable (es SQLite local, no red).
1. `__open_libraries()` tapa la ventana con `Theme.BG` y lee la biblioteca en un hilo, **sin red**. La de manga solo se abre
   si hay alguna obra guardada o se arranca en ese modo (~0,2 s). Si tarda más de 0,4 s, dice «Abriendo tu biblioteca…».
2. `__on_libraries_open()`, en el hilo de Tk, coloca la barra y enseña **«Inicio»** con lo guardado: ✅ 0,9 s, frente a los
   1,6 de cuando se esperaba a los estrenos detrás de un GIF (hasta la 0.6.0).
3. `__request_home()` pide la portada del medio en uso con «Inicio» **ya dibujado**. Cuando contesta,
   `StartView.set_connection()` hace que se mire si ha salido algo de lo que se sigue, en los dos medios.

🔴 **Lo que llega de la red cambia textos en su sitio: en «Inicio» no se mueve nada.** Cómo está hecho, en
[`docs/14 §7`](14-manga.md); el diagrama, en [`docs/03 §1`](03-flujos-de-ejecucion.md). Lo que tapa la ventana se
**destruye** en todas las salidas y lleva `fg_color=Theme.BG` ([regla R7](10-invariantes-y-trampas.md)).

**La barra lateral** la construye y la mantiene `gui/components/sidebar.py`. Se **pliega** (224 → 84 px)
y recuerda su estado en `DB_user.db`. Los destinos van en este orden: **Inicio**, que es la misma vista en los dos medios · Nuevos lanzamientos ·
Favoritos · Viendo · Pendientes · Finalizados · Buscar — **ninguno lleva ya la palabra «Anime»**.
El título es el **selector de medio** (0.6.0).

🔴 **`SidebarButton` ya no es un widget** (`utils/buttons/utilsButtons.py`): es una clase llana que
solo describe el destino (`sidebar_text`, `sidebar_command`, `sidebar_icon(size)`). Quien pinta es `Sidebar`; si necesitas
el destino como widget, **no existe**.

**Vistas** (`gui/sidebarButtons/<vista>/`): heredan de `utilsButtons.SidebarButton`, se instancian en
`MainWindow.load_sidebar_buttons()` y siguen todas el mismo patrón — `show_frame()` → leer sus datos y
calcular su **firma** → `page = main_window.show_view(self, firma)` → si `page` es `None`, nada más; si no,
componer **en `page`** → `source.open()` → la ficha.
🔴 **Desde la 0.5.0 (B13) las vistas se conservan.** Cada una tiene **su página** dentro de `content_frame`, que
`clear_frame()` **esconde** (la ficha sí se destruye), y `show_view()` la reutiliza si la firma —lo que la vista
pinta, sacado de lo que ya lee al entrar— coincide. **La invalidación es la firma, no un aviso**: ningún camino de
escritura tiene que acordarse de nada. Se conservan el buscador y la página del paginador; el desplazamiento vuelve
arriba. ✅ Volver a una vista cuesta **37-136 ms** (eran 226-466). La firma se guarda como **copia**
([trampa 37](10-invariantes-y-trampas.md)). Detalle en [`docs/06 §5`](06-gui-y-vistas.md) y
[`docs/03 §18`](03-flujos-de-ejecucion.md).
Para una vista nueva: heredar de `SidebarButton`, implementar `show_frame()` con su firma, darle su `DestinationKey`
(y su título en `MANGA_TITLES` y su icono en `_NAV`, o la barra revienta con `KeyError`), registrarla en `load_sidebar_buttons()` **y declararla en `hiddenimports` del `.spec`**
([`docs/11 §1`](11-playbooks.md)).

⚠️ **`clear_frame()` destruye los hijos, no la configuración de rejilla del `content_frame`.** Los
pesos de filas y columnas **sobreviven**, y una columna con peso y sin widgets también recibe el
espacio sobrante: toda vista que reparta peso tiene que deshacerlo al salir
([trampa 19](10-invariantes-y-trampas.md)).

**Las 4 vistas de biblioteca no son iguales que las otras dos**: trabajan con lo guardado, no con el
catálogo.

- Su clic delega en **`open_saved_anime()`** (`anime_window.py`), que elige el proveedor y saca la
  petición del hilo de Tkinter. Las otras dos abren la ficha con el proveedor que ya conocen.
- Su buscador es **local** (`SavedSearch`): compara títulos guardados, funciona sin conexión y no
  depende del proveedor seleccionado; la búsqueda web se **suma** encima y nunca quita resultados
  ([regla R6](10-invariantes-y-trampas.md)).
- **Enseñan siempre el proveedor de la fila**, porque puede no ser el seleccionado.
- El acordeón «Abrir filtro de animes» **desapareció de las cuatro**: no está en el diseño y filtrar
  por género lo que ya es tuyo no aporta. Si el filtrado vuelve, el sitio es `GenreChips`.

**Cómo se ve cada vista** — rejilla donde se mira, cascada donde se decide:

| Vista | Disposición | Paginador (a 1440 · maximizado) |
|---|---|---|
| Nuevos lanzamientos | banda «Retomar» (**se refresca al entrar**) + rejilla de **6 · 8** (176 × 264) | 12 · 16 |
| Favoritos | rejilla de **5 · 7** (216 × 324) + calificación en estrellas | 10 · 14 |
| Viendo | cascada de `AnimeRow` + panel lateral de 290 px | — |
| Pendientes | cascada de `AnimeRow`, orden por duración, «Empezar» en hover | — |
| Finalizados | rejilla de **6 · 8** con el sello «vistos / totales» | 12 · 16 |
| Buscar | campo de 620 px + `GenreChips` + rejilla de **6 · 8** | del proveedor |

🔴 **Las columnas salen del ancho, no de una constante** (2026-09-02). `PosterGrid.columns_that_fit()`
divide su ancho entre `póster + hueco`; el parámetro `columns` quedó como **referencia del diseño**,
para cuando todavía no hay nada que medir. Y con las columnas se mueve el tamaño de página: cada vista
declara `ROWS_PER_PAGE = 2` porque la regla del diseño es «dos filas llenas», y esa regla solo se
sostiene si el número de página acompaña al de columnas. A 1440 salen exactamente los 6, 5, 12 y 10 de
antes.
🔴 **Y la vista tiene que colocarla con `sticky="ew"`.** Con `sticky="w"` la rejilla mide **su propio
contenido**, así que la cuenta se mediría a sí misma y no cambiaría nunca: es exactamente lo que pasó
entre el rediseño y el 2026-09-02, con casi 500 px de fondo muerto a la derecha al maximizar
([regla R12](10-invariantes-y-trampas.md)). El sobrante del reparto entero se distribuye con
`weight=1` + `uniform` y la celda centrada; al encoger hay que **quitar** ese peso
([trampa 19](10-invariantes-y-trampas.md)).
⚠️ «Buscar» es la excepción y no pasa `on_columns_changed`: allí pagina el proveedor, así que su
última fila puede quedar coja y la rejilla se recoloca sola.

🔴 **«Viendo» y «Pendientes» abren la ficha por un episodio, no por el anime** (2026-09-01). Sus tres
acciones dicen un episodio en su texto —«Episodio N →», «Seguir por el N» y «Empezar»— y lo cumplen:
`open_saved_anime(..., focus_episode=N, force_ascending=…)` deja la ficha con esa fila desplegada, sus
servidores a la vista y la ventana desplazada **solo si la fila no cabía**. El número sale del mismo
`resume_progress()` que escribió el texto.
⚠️ **«Empezar» fuerza el orden ascendente y «Viendo» no**, y no es un descuido: el corte de 25
episodios se aplica sobre la lista **tal y como llega**, así que con One Piece por el 1164 forzarlo a
ascendente lo dejaría fuera. Cuando el episodio cae fuera del corte, se enseña **él solo** con sus
botones de navegación, como al buscarlo a mano ([`docs/03 §12`](03-flujos-de-ejecucion.md)).
✅ La petición de servidores que esto dispara al abrir la ficha **ya no va en el hilo de Tkinter**
(2026-09-24): la fila dice «Buscando servidores…» mientras llega. El `after(50 ms)` se queda, con otro
motivo: medir dónde cae la fila con la ficha ya pintada.

🔴 **Las fichas de `GenreChips` se colocan con `place()`, así que el componente lleva a mano la cuenta
del ancho** — y esa cuenta incluye lo que `CTkButton` reserva por dentro. Quedarse corto no encoge la
ficha: la deja pintándose **encima de la siguiente**, que es como se destapó (la ✕ del género
seleccionado tapada por la ficha de al lado, resuelto el 2026-09-01,
[regla R10](10-invariantes-y-trampas.md)).

🔴 **Los episodios guardados se refrescan solos, y ninguna vista espera por ello** (2026-10-27,
cierra B12). `ANIMES.episodes` es el recuento del día en que abriste la ficha, así que un anime **en
emisión** mentía en la banda «Retomar», en las barras de «Viendo» y en la duración de «Pendientes»
([regla R9](10-invariantes-y-trampas.md)). Lo arregla **`EpisodeRefresher`**
(`gui/episode_refresher.py`), un servicio sin interfaz que vive en `MainWindow.episode_refresher`:

- **Cuándo**: «Inicio» encola «Viendo» + «Pendientes» **cuando ha contestado la primera portada** y cada vez que se vuelve a ella,
  y la banda, «Viendo» y «Pendientes» piden las suyas **con prioridad** al entrar. Cada fila se
  comprueba **una vez cada 30 min** (`FRESH_FOR_S`), así que cambiar de vista no repite peticiones.
- **Cómo** (`gui/provider_queue.py`, compartido con el del manga): **un hilo por proveedor**, una petición detrás de otra dentro de cada sitio. Un
  proveedor con **2 fallos seguidos** se deja de pedir esa media hora: AnimeFLV tarda 9 s por fila
  en fallar, y AnimeAV1 no tiene por qué esperarlo.
- **Qué ve el usuario**: la vista pinta **con lo guardado** y se suscribe (`subscribe()`); lo que
  cambia se repinta **en el sitio** —`ResumeCard`/`AnimeRow`/`SidePanel.update_item()` y
  `ViewHeader.set_subtitle()`—, nunca reconstruyendo. **«Pendientes» no se reordena** mientras la
  miras. Entrar en «Viendo» cuesta lo mismo que antes (✅ 414-511 ms frente a 414-471 en `develop`).
- **De regalo**: `open_saved_anime()` aprovecha la ficha que trajo el refresco (`cached_info()`, una
  **copia**, porque la ficha reordena sus episodios en el sitio) y se ahorra la petición: ✅ One
  Piece abre en 772 ms en vez de ~1 060. Solo si el desplegable **no** está desviado.

⚠️ Va con **`strict=True`** —al proveedor de la fila y a ninguno más—, al revés que
`open_saved_anime()`. Aquí se **escribe en la biblioteca sin que el usuario lo pida**, y con
*fallback* el mismo slug puede existir en otro sitio con otra cuenta de episodios
([trampa 14](10-invariantes-y-trampas.md)). Tampoco escribe nunca si la respuesta viene vacía,
**relee la fila** antes de escribir —si entretanto cambió de proveedor, el dato ya no es suyo— y
**se salta las filas sin `provider_id`**. Detalle en [`docs/03 §11`](03-flujos-de-ejecucion.md).

**El segundo servicio sin interfaz es `FranchiseService`** (`gui/franchise_service.py`, 0.5.0), en
`MainWindow.franchise_service`. Los sitios solo dan relaciones **de un salto**, así que recorre la línea
principal (precuela ← anime → secuela) **una petición por temporada**, en un hilo por llamada y con una caché de
páginas para toda la sesión: Kusuriya desde la S1 son 2 GET, y desde la S3 después, 0. Las peticiones a un mismo
sitio se **turnan y espacian** 0,5 s con un lock por proveedor; tope de 25 temporadas; una página que falló no se
repite en 2 min. Completa el formato de los relacionados —relación → caché → título → **como mucho una** ficha al
otro proveedor con el mismo slug, descartada si allí es otro anime ([`docs/05 §5b`](05-proveedores-y-scraping.md))—.
⚠️ **No numera peticiones**: la ficha descarta lo que llega tarde. Detalle en
[`docs/03 §15`](03-flujos-de-ejecucion.md) y [`docs/07 §1d`](07-concurrencia-e-hilos.md).

⚠️ **Los contadores de la barra salen de las listas cacheadas del hub, y esas listas solo se llenan al
arrancar.** Quien cambie un estado tiene que **releerlas** antes de llamar a
`refresh_sidebar_counts()` ([trampa 18](10-invariantes-y-trampas.md)).

🔴 **Una ficha que llega tarde se descarta** (0.8.1): manda el último gesto. Quien pida una usa `main_window.await_sheet()` y, al
llegar, `claim_sheet()`; `note_navigation()` va en los gestos, nunca en `show_view()`, por donde pasan también los repintados solos
([regla R32](10-invariantes-y-trampas.md)).

⚠️ **Todo lo que abra una ficha va en hilo daemon y repinta con `after(0, …)`.** Hacerlo desde el hilo
secundario revienta con `invalid command name ...!ctkcanvas` al destruir una vista que tenía un
`<Configure>` encolado.

**`AnimeWindowViewer`** (`gui/anime_window.py`) no es una ventana: reemplaza el contenido
de `content_frame`. Desde la 0.6.0 **compone piezas** que comparte con la ficha de manga: la carátula de 248 × 372 con
**los estados encima** (`StatusButtons`: un corazón y, al pie, la sección, que abre su lista), el título, el proveedor, la
sinopsis y los géneros **alrededor de ella** (`SheetFlow`), la línea de temporadas, la barra de vistos, el panel **«El
manga»** y las **pestañas**, la primera de las cuales es la lista de episodios (**los 25 primeros**, `[:25]`). Cómo se
reparte y qué no hay que hacer, en [`docs/06 §8`](06-gui-y-vistas.md).

🔴 **Abrir una ficha no sale más a la red que antes de la 0.5.0** (1 GET en AnimeAV1; de una a tres peticiones en JKAnime, [`docs/05 §3b`](05-proveedores-y-scraping.md)). La
línea «◀ Temporada anterior · Temporada siguiente ▶» y las pestañas se montan con lo que ya trae `anime_info`, y
`TabBar` construye cada pestaña **la primera vez que se abre**:

- **Temporadas y relacionados** (solo si hay relacionados): carrusel de la línea principal —5 a la vista, flechas de
  una en una— y el resto agrupado por formato, con sellos de estado y las siglas del proveedor que aportó cada dato.
- **Te puede interesar** (`RecommendationsTab`, si algún género traduce): **una** búsqueda `strict=True` por los géneros que
  **más caracterizan** al anime según AniList, que salen como fichas y se cambian con un clic; quita lo finalizado, el
  propio anime y su franquicia; 4 pósters con sello y «Ver otros 4», que no pide nada si hay candidatos. A la derecha,
  «Más populares» o «Más recientes». 🔴 **Qué se puede sumar lo dice `can_combine()`**: AnimeAV1 va de uno en uno —combina
  con **O**—, y JKAnime cruza un género con una demografía ([`docs/03 §17`](03-flujos-de-ejecucion.md)).
  `MainWindow.anilist` es **el único cliente de AniList** de la aplicación, y no importa nada del manga.
- **Abrir un relacionado o una recomendación** pasa por `__open_related()`: si está guardado, **su fila** vía
  `open_saved_anime(..., history=…)` (trampa 13); si no, un hilo `strict=True`. La ficha nueva
  abre en Episodios con **«← Volver a …»**, que reconstruye la anterior desde su `SheetVisit` **sin red**, también si
  era del otro medio.
- Al terminar el **último** episodio de una temporada con secuela, la tarjeta de fin ofrece **«Empezar <secuela>»**.

Detalle en [`docs/06 §8`](06-gui-y-vistas.md) y [`docs/03 §16 y §17`](03-flujos-de-ejecucion.md).

🔴 **La sinopsis se normaliza al pintar, no al raspar** (2026-09-02). `wraplength` se recalcula cada
vez que la columna cambia de ancho, pero **no puede deshacer un `\n` que traiga el texto**: Tk lo
respeta siempre, así que la sinopsis conservaba los renglones del proveedor por ancha que fuera la
ventana —13 de las 35 filas de la biblioteca— mientras el título de al lado sí se reajustaba.
`wrap_synopsis()` convierte los saltos sueltos en espacio y **conserva los dobles**, que son párrafos
que escribió alguien ([regla R13](10-invariantes-y-trampas.md)). `AnimeInfo.synopsis` sigue
siendo el texto íntegro: cómo se reparte en renglones es cosa de la GUI, y así salen bien también las
filas ya guardadas sin migrar nada. De paso se quitó el tope de 74 caracteres de ancho, que a pantalla
completa dejaba media ficha vacía.
Marcar un episodio como visto es **acumulativo**: marca todos los anteriores hasta ése; desmarcar afecta solo a ese
episodio. Conserva en BD los episodios posteriores ya vistos.
🔴 **Marcar un episodio de un anime sin ningún estado lo pone en «Viendo»** (2026-11-08, trampa 5): sin
fila, o con fila y los cuatro estados a 0, que es lo que deja quitarlo de su última sección, porque
las filas no se borran. Pasa por `add_to_watching()` —aviso de duplicado e identidad de
persistencia—, y si se cancela el aviso el interruptor vuelve a apagarse. Un favorito sin estado
excluyente no se mueve. **La ficha cambia después de saber si se guardó**, no antes. El reproductor
sigue sin crear filas ni cambiar estados ([`docs/03 §4`](03-flujos-de-ejecucion.md)).

Lo que cambió con el rediseño: **`EpisodeRow` sustituye al botón de ancho completo** que repetía el
título del anime veinticinco veces; las filas van en las posiciones **pares** de la rejilla y los
servidores en la impar de debajo, así que desplegarlos no empuja nada; el corte de 25 **se anuncia en
pantalla**; y el botón de orden dice **el orden que llega del proveedor**, que no es el mismo en
todos. La ficha además **refresca los contadores** de la barra al cambiar un estado.

**Las filas se dibujan** (`gui/components/episode_row.py`): un lienzo por fila en vez de 15 ventanas de Tk. Qué se pulsa se
decide por coordenadas, y `EpisodeRow.__hovered` es un atributo **de clase**, así que no puede haber dos encendidas.

**El proveedor va en una línea**: quién sirve los datos que ves y, si lo está, «· En tu biblioteca». La segunda —**⚠ en
ámbar**, con «Actualizar a Z»— solo sale si tu fila es de otro sitio: hay identidad partida.

⚠️ Maneja **dos identidades del mismo anime** y confundirlas duplica filas en la biblioteca del usuario:
`anime_info` / `provider_id` son las del proveedor que sirvió la ficha, mientras que
`persistence_anime_id` / `persistence_poster_url` / `persistence_provider_id` salen de la **fila
guardada** y **no cambian mientras la ficha está en pantalla** (la URL del póster, hoy, sale de la ficha: **C17**). Toda
operación de BD y de póster usa las segundas, vía `__persistence_anime_info()`. Es la [trampa 13](10-invariantes-y-trampas.md).

🔴 **Quien abra una ficha de algo que puede estar en la biblioteca tiene que pasar `anime_record=`** al
constructor. Omitirlo reintrodujo el bug durante la fase 4 del 2026-08-16: con el desplegable desviado,
`anime_info.id` es el slug de otro sitio, la ficha se mostraba como no guardada y un solo clic en un
estado creaba una fila duplicada.

**Antes de guardar**, `__confirm_save()` busca en toda la biblioteca un anime con el **mismo título
normalizado** (umbral 0.9) y avisa nombrando la sección concreta, porque un mismo anime tiene slug
distinto en cada sitio y la comprobación por `anime_id` no lo detecta.

🔴 **Dos temporadas no son el mismo anime, aunque como texto lo parezcan** (2026-10-26). «Kusuriya no
Hitorigoto 3rd Season» y «… 2nd Season» se parecen **0,939**: con solo el umbral, la 3.ª heredaba en
«Buscar» el sello y **la fila** de la 2.ª, y marcarla «Pendiente» sacaba a la 2.ª de «Viendo». Toda
decisión de identidad por título —`find_saved_duplicate()`, `match_animes_from_search()`,
`resolve_anime_in_provider()`, `FranchiseService`…— pasa por **`AnimeProviderManager.title_similarity()`**, que da 0 si
los números del título no coinciden («2nd», «Season 2» y «II» cuentan igual). `filter_items_by_title()`
no la usa a propósito: buscar «kusuriya» tiene que devolver las tres
([regla R19](10-invariantes-y-trampas.md)).

**Imágenes** (`utils/utils.py`): los pósters se guardan como `{anime_id}.jpg` en `resources/images/<categoría>/`,
redimensionados a **`(248, 372)`** desde el rediseño —el mayor tamaño que pide cualquier vista— y cada
vista reduce con su propio `size=` al construir el `CTkImage`. ⚠️ Ese valor está **duplicado a mano**
en `utils/utils.py` y en `Metrics.POSTER_CACHE_SIZE`, porque `utils/` no puede importar de
`gui/`: si cambia uno, cambia el otro. La ficha de detalle los pinta a `Metrics.SHEET_POSTER` (248 × 372).
`find_cached_poster_path()` busca en las **6** carpetas de `POSTER_FOLDERS` (`favourite`, `watching`,
`finished`, `pending`, `recent_animes` y `search`); si no está en ninguna, la ficha pinta la carátula de relleno y
lo baja **en un hilo** con `download_poster()`, que no toca Tk (desde el 2026-10-21; antes se bajaba en el
hilo de la interfaz). Las descargas van en un
`ThreadPoolExecutor` de 8 workers y borran del disco lo que ya no está en la lista actual.
🔴 **Las cuatro carpetas de estado siguen a la fila, no al botón** (2026-10-27, cierra B7): tras
cambiar un estado, `sync_saved_posters_async()` relee la fila en un hilo y deja el póster en las
carpetas de sus estados activos y solo en ésas, porque la BD mueve estados por su cuenta (quitar de
«Finalizados» lo pasa a «Pendientes»). Quien cambie un estado desde otro sitio tiene que llamarla.

**El reproductor acoplado** (2026-09-24 a 2026-10-20):

- **Pulsar un servidor ya no es `webbrowser.open()`.** `__play_video()` monta el panel si hace falta,
  enseña «Cargando», resuelve en un hilo daemon y carga el medio en `VideoPlayer`. Si no hay
  resolutor, si no resuelve, si libmpv no carga o si el medio da error (`end-file` con `reason=4`),
  **abre el navegador** y lo dice en el recuadro del vídeo, ofreciendo otro servidor que sí se vea.
  🔴 **Ningún cambio puede dejar la reproducción peor que eso.** ⚠️ Con un hoster que responde
  **lento** tampoco hay error de mpv, así que `VideoPlayer` lleva un **tope propio de 30 s**
  (`LOAD_TIMEOUT_S`, desde `play()` hasta que empieza a verse) que para mpv y cae al navegador
  (zilla tardó ~70 s el 2026-10-20; [regla R15](10-invariantes-y-trampas.md), B15 cerrada el 2026-10-21).
- 🔴 **`load_mpv()` no se llama en el hilo de Tk** (2026-10-30). Cada compilación copia la DLL a
  `_internal/vendor`, y el antivirus revisa esa copia nueva al cargarla: **4,5-13 s**, durante los
  que además bloquea cualquier otra carga de DLL del proceso. En el hilo de Tk congelaba la ventana
  8,1 s al pulsar el primer servidor del `.exe`; como script no pasaba, porque `vendor/` ya estaba
  revisada. Ahora la cargan los hilos de `__play_video()` y `__play_episode()` antes de resolver, con
  la tarjeta **«Cargando las librerías del reproductor»** y después la del episodio. **No se precarga
  a propósito**: dentro del proceso solo cambia de sitio el congelado
  ([regla R24](10-invariantes-y-trampas.md), [`docs/07 §1f`](07-concurrencia-e-hilos.md)).
- **Va encima de la ficha, no en su lugar**: `MainWindow.show_player_frame()` pone `player_frame` en la
  fila 0 y baja `content_frame` a la fila 1, que **se queda** debajo, encogido y desplazado hasta el
  episodio. «← Volver a la ficha», cambiar de vista (`clear_frame()`) y cerrar la ventana
  (`WM_DELETE_WINDOW`) cierran mpv.
- **Columna de 330 px a la izquierda**: estado, título, «Episodio N de M · servidor X», proveedor,
  fichas de servidor (↗ en las que se abren fuera), progreso y «Siguiente episodio».
- **`VideoPlayer`** es solo el reproductor —qué suena y qué hacer si falla lo decide la ficha, por
  callbacks—: mpv incrustado vía `wid`, tarjetas de estado en el mismo recuadro y `PlayerControls`
  (anterior · −10 · play · +10 · siguiente · progreso · tiempo · volumen · pantalla completa). Su
  fondo es el token **`VIDEO_BG`**, negro en los dos temas, el único que pidió el reproductor.
- **Pantalla completa sin `-fullscreen`**, que con dos monitores lleva la ventana al principal: se
  quita el marco y se ocupa el monitor de la ventana, **conservando el botón de la barra de tareas y
  sin quedarse «siempre encima»**: `overrideredirect()` estropea las dos cosas, y
  `enter/exit_player_fullscreen()` las corrigen justo después. La barra pasa a una **ventana flotante**
  (`PlayerControls(floating=True)` en un `Toplevel` `-topmost`) que se oculta a los 5 s con el cursor
  y se retira si otra aplicación pasa delante ([trampas 28 y 29](10-invariantes-y-trampas.md)).
  **Atajos** (2026-11-08), solo a pantalla completa: Espacio o un clic sobre el vídeo pausan o
  reanudan, ← y → saltan 10 s y `Esc` sale ([trampa 27](10-invariantes-y-trampas.md)).
- **Al terminar**, tarjeta con «Volver a la ficha» y «Ver el episodio N+1», y **el episodio se marca
  como visto** —decisión del usuario del 2026-10-20— **solo si el anime ya tiene fila** (nunca la
  crea), con la identidad de la fila guardada y la semántica acumulativa de siempre. Un fin de fichero
  a más de 15 s del final es un **corte**, no un fin, y no marca nada. **Pulsar «siguiente»** —en la
  barra o en la columna— también da por visto el episodio que se deja, con la misma regla
  ([trampas 24 y 25](10-invariantes-y-trampas.md)).

🔴 **Encima del vídeo sí se ve un widget de Tk, si es hermano del frame de mpv y opaco**; uno **hijo**
queda tapado. Y **el ratón y el teclado sobre el vídeo llegan a Tk, no a mpv**: los atajos, el cursor y
la barra se resuelven en Tk ([trampas 26 y 27](10-invariantes-y-trampas.md)). Las dos corrigen
lo que daba por hecho la investigación previa. Detalle completo en
[`docs/06 §12`](06-gui-y-vistas.md) y el flujo, con el hilo de cada paso, en
[`docs/03 §13`](03-flujos-de-ejecucion.md).
