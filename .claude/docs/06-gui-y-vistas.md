# 06 — GUI y vistas

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código |
| **Cubre** | `src/gui/theme.py`, `src/gui/components/**` (incluido `video_player.py`), `src/gui/main_window.py`, `src/gui/anime_window.py`, `src/gui/start_view.py`, `src/gui/sidebarButtons/**`, `src/utils/buttons/utilsButtons.py` |

Procedencia: ✅ verificado en ejecución (arranque real de la GUI) · 📖 leído en código · ⚠️ sin verificar.

> Los tokens y las medidas mandan en `gui/theme.py`. Los diseños que aprobó el usuario y el porqué de cada decisión
> siguen en el historial de git: `git show bdf82ae^:.claude/plan-rediseno/DISENO.md` (y `ESTADO.md`) y, del reproductor,
> `git show bdf82ae^:.claude/plan-reproductor/DISENO-VISUAL.html` (y `ESTADO.md`).

---

## 0. El mapa, de un vistazo

```
gui/
├── theme.py                 Theme (colores + tipografía) y Metrics (medidas). NADIE define un color fuera
├── animation.py             animator — las animaciones cortas (R35)
├── components/              piezas compartidas; una vista no dibuja nada que ya esté aquí
│   ├── sidebar.py           Sidebar + _NavItem — la barra entera, plegable
│   ├── view_header.py       ViewHeader — título + subtítulo + zona de controles, alto fijo 80
│   ├── poster_grid.py       PosterGrid + PosterItem — rejilla que ajusta sus columnas al ancho
│   ├── pager.py             Pager — dos modos: trocear una lista, o paginar al proveedor
│   ├── anime_row.py         AnimeRow + RowAction — fila en cascada, con acción en hover
│   ├── side_panel.py        SidePanel — los 290 px de la derecha en «Viendo»
│   ├── resume_card.py       ResumeBand — «Retomar donde lo dejaste»
│   ├── rating_stars.py      RatingStars — las cinco estrellas con medios puntos
│   ├── status_pill.py       StatusPill — texto, colores y glifo de cada estado
│   ├── genre_chips.py       GenreChips — fichas de género seleccionables
│   ├── empty_state.py       EmptyState — icono, frase y acción cuando no hay nada que enseñar
│   ├── order_menu.py        OrderMenu — el desplegable de orden de tres vistas y el de tipo de obra del manga
│   ├── tab_bar.py           TabBar — pestañas de la ficha, con cuerpo perezoso (0.5.0)
│   ├── franchise_cards.py   SeasonLink, SeasonCarousel, RelatedCard… — la franquicia en la ficha (0.5.0)
│   ├── painted_frame.py     PaintedFrame — la base de lo que se dibuja en un lienzo (R33)
│   ├── episode_row.py, poster_cell.py, text_line.py
│   │                        la fila de un episodio, la celda de PosterGrid y una línea de texto: dibujadas (0.8.2)
│   ├── row_cascade.py       RowCascade — la lista de AnimeRow, con solo las que se ven (0.8.2)
│   ├── cover_motion.py      cómo crece y cómo aparece una carátula (2026-12-26)
│   ├── canvas_board.py, start_boards.py
│   │                        un lienzo con tarjetas, y los tres bloques de «Inicio» (0.7.0)
│   ├── video_player.py      VideoPlayer + PlayerControls — mpv incrustado, tarjetas de estado y barra (§12)
│   ├── sheet_*.py, status_buttons.py, seen_bar.py, recommendations_tab.py, counterpart_panel.py
│   │                        las piezas de una ficha: las usan la del anime y la del manga (0.6.0, §8)
│   ├── media_icons.py, notice_card.py, blurred_popup.py, pick_popup.py       comunes (0.6.0)
│   ├── sidebar_foot.py, settings_popup.py, window_cover.py                   el pie de la barra, los ajustes y el fundido del tema
│   └── continue_panel, release_section, chapter_list, page_pipeline, manga_reader, reader_*, chapter_end
│                            solo del manga ([14](14-manga.md))
├── library_item.py          LibraryItem — una obra guardada, lista para pintar (0.6.0)
├── media_source.py          LibrarySource, CatalogSource — lo que una vista pide a su medio (0.6.0)
├── anime_source.py          las dos, para el anime; y resume_progress() (0.6.0)
├── media_mode.py            el interruptor, DestinationKey y MediaContext (0.6.0)
├── provider_queue.py        la cola de los dos refrescos (0.6.0)
├── sheet_history.py         SheetVisit y «← Volver a …» (0.6.0)
├── manga/                   el modo manga entero; no se importa hasta que se entra (0.6.0)
├── episode_refresher.py     EpisodeRefresher — refresca episodios guardados, sin interfaz
├── franchise_service.py     FranchiseService — recorre la franquicia y completa formatos, sin interfaz (0.5.0)
├── main_window.py           el hub
├── genre_offers.py          los géneros que propone «Te puede interesar» (0.8.0)
├── episode_news.py          EpisodeNews — hasta qué episodio conocías cada anime (0.7.0)
├── start_view.py            StartView — «Inicio», la misma en los dos medios (0.7.0)
├── anime_window.py          AnimeWindowViewer + open_saved_anime()
└── sidebarButtons/<vista>/  las otras 6 vistas, comunes a los dos medios salvo la portada
```

**La regla que sostiene todo lo demás**: una vista **compone**, no dibuja. Si necesita una variante
de un componente, se le añade un parámetro; **no se bifurca el fichero**. Se ha cumplido: `AnimeRow`
la comparten «Viendo» y «Pendientes» con dos parámetros de diferencia, y `PosterGrid` sirve a las
tres rejillas y, desde la 0.5.0, a «Te puede interesar» de la ficha (con `max_columns=4`).

**Y desde la 0.6.0, una vista tampoco sabe de qué medio es** ([01 I13](01-arquitectura.md)). Recibe una fuente,
que le da `LibraryItem` y las frases hechas; ningún componente importa la biblioteca (`sidebar.py` sí lee las preferencias). Lo que cambia entre anime y
manga llega por parámetro: `accent=`, `media=`, `texts`.

---

## 1. `gui/theme.py` — la única fuente de color y medida

Dos clases sin estado:

- **`Theme`** — los tokens de color, cada uno una tupla `(claro, oscuro)`, más los roles
  tipográficos. Pasar la tupla a CustomTkinter es lo que hace que **el cambio de tema no requiera
  recorrer widgets**: lo resuelve la librería.
- **`Metrics`** — las medidas: anchos de barra, tamaños de póster, altos de fila,
  radios.

Cuatro cosas que no son obvias:

| | |
|---|---|
| `Theme.font(size, bold, mono, heavy, underline)` | Las fuentes **no** son constantes de módulo: un `CTkFont` necesita que ya exista la raíz de Tk, así que a nivel de módulo el import reventaría. Se cachean por esos cinco valores |
| `Theme.ellipsize(texto, fuente, ancho, líneas)` | 🔴 `wraplength` **no** limita a dos líneas, y un `CTkLabel` **no** se recorta a su `height`: envuelve todo lo que haga falta y crece. Todo título de ancho fijo pasa por aquí ([trampa 17](10-invariantes-y-trampas.md)). Con Windows escalado mide con la fuente que se va a pintar, que se redondea a píxeles enteros |
| `Metrics.to_logical(widget, píxeles)` | 🔴 `winfo_width()` y `event.width` dan píxeles **físicos**, y todo lo de `Metrics` es **lógico**. Quien mida algo para compararlo con una medida o para usarlo de `wraplength` lo convierte aquí. Al 100 % no hace nada ([regla R25](10-invariantes-y-trampas.md)) |
| `Metrics.POSTER_CACHE_SIZE` | Está **duplicado a mano** en `utils/utils.py`, con un comentario que nombra a su pareja. `utils/` no puede importar de `gui/` ([01 §2](01-arquitectura.md)) |

✅ Verificado el 2026-08-21 y de nuevo al cerrar cada fase del reproductor (último, 2026-10-20):
`git grep -nE "#[0-9A-Fa-f]{6}" -- src/` devuelve **solo** `src/gui/theme.py`. Ni un color literal en
el resto del árbol.

**`TXT_3` se aclara a `("#5F6875", "#8A93A1")`** (2026-12-23, decisión del usuario; era
`("#7C8593", "#6F7885")`). El texto terciario pasa de 3,1-4,2:1 a **4,7-6,1:1** sobre `BG`, `PANEL`,
`CARD` y `CARD_HOVER`, por encima del 4,5:1 recomendado. ⚠️ A cambio queda más cerca de `TXT_2` (1,24:1
entre los dos en claro, 1,39:1 en oscuro): se distinguen porque `TXT_3` va además en otro tamaño o en
mayúsculas. **Ningún estado puede depender solo de la diferencia entre esos dos grises.**

**Los del manga** (0.6.0): `MANGA_ACCENT`, `MANGA_ACCENT_SOFT` y `MANGA_ACCENT_INK` —tinta sobre papel: el manga va
en blanco y negro—, y `NAV_*` para la barra. Los tres colores de un medio viajan juntos en un `Accent`. Medidas nuevas:
`MEDIA_*`, `HERO_*`, `RELEASE_*`, `READER_*` y `SHEET_*`. `Metrics.strut()` da ancho a una columna con un marco
invisible, porque `minsize` no lo escala CustomTkinter.

**`VIDEO_BG = ("#000000", "#000000")`** (2026-09-24) es el único token que pidió el reproductor:
el fondo de la superficie y de sus tarjetas, **igual en los dos temas**, porque las bandas negras las
pinta mpv y no cambian con la apariencia. Lo demás son medidas en `Metrics` (`PLAYER_INFO_W` = 330,
`PLAYER_VIDEO_H` = 453, `PLAYER_BAR_H` = 56, `PLAYER_FLOAT_BAR_H` = 64, `PLAYER_BUTTON` = 38,
`PLAYER_CARD_W` = 450, y los márgenes `PLAYER_GAP` / `PLAYER_PAD_TOP` / `PLAYER_PAD_BOTTOM`).

---

## 2. `MainWindow` como hub

Sigue sin haber router ni gestor de vistas: `MainWindow` (CTk) es un objeto compartido que cada
vista muta directamente.

**Qué mantiene**:

| Atributo | Qué es |
|---|---|
| `content_frame` | Un **único** `CTkScrollableFrame`. *(0.5.0)* Dentro vive **una página por vista** (§5) y la ficha. `clear_frame()` **esconde** las páginas, **destruye** la ficha y antes cierra el reproductor, si lo hay |
| `player_frame` | El panel del reproductor: **hermano** de `content_frame`, no hijo. Nace oculto; con él a la vista ocupa la fila 0 y `content_frame` baja a la fila 1 (§12) |
| el panel del lector *(0.6.0)*, privado: se abre con `show_reader_frame()` | El panel del lector de manga: **tapa** la vista entera, que se esconde sin destruirse |
| `current_media` *(0.6.0)* | El medio que se enseña. 🔴 Quien pinte algo que llega de un hilo lo mira antes |
| `await_sheet()` · `claim_sheet()` · `note_navigation()` *(0.8.1)* | La ficha que está por llegar: se pide, se reclama y se deja de querer con el siguiente gesto ([regla R32](10-invariantes-y-trampas.md)) |
| `sidebar_frame` | La instancia de `Sidebar`. `None` hasta `load_sidebar_buttons()` |
| `recent_animes`, `favourite_animes`, `watching_animes`, `pending_animes`, `finished_animes` | Listas cacheadas. **Solo se llenan al arrancar**; quien cambie un estado tiene que releerlas antes de `refresh_sidebar_counts()` ([trampa 18](10-invariantes-y-trampas.md)) |
| `animes_persistence`, `user_persistence`, `anime_provider_mgr` | Los tres singletons |
| `start_view` · `episode_news` *(0.7.0)* | «Inicio», **la misma vista en los dos medios**, y hasta qué episodio se conocía cada anime ([14 §7](14-manga.md)) |
| `episode_refresher`, `franchise_service` | Los dos servicios sin interfaz: refresco de episodios guardados y recorrido de la franquicia ([03 §11 y §15](03-flujos-de-ejecucion.md)) |
| `last_search_instance` | La última búsqueda, para que volver a «Buscar» la encuentre igual |

**API pública que usan las vistas** (además de la que ya había):

| Método | Para qué |
|---|---|
| `show_view(vista, firma)` *(0.5.0)* | Enseña la página de la vista; `None` si la reutiliza, o la página vacía donde construir (§5) |
| `navigate_to(DestinationKey)` | Abre otra vista **del medio en uso** y deja la barra marcándola. Por clave y no por etiqueta: «Favoritos» existe en los dos medios. Es lo que usan los botones de los estados vacíos |
| `set_mode(media)` · `enter_media(media, …)` | Cambiar de medio por su portada (no por «Inicio»), o para abrir una ficha ([03 §19](03-flujos-de-ejecucion.md)) |
| `is_view_shown(vista)` · `keep_view_signature(vista, firma)` | Si esa página es la que se ve; anotar que se ha repintado sola, para que siga valiendo al volver |
| `retry_recent_animes()` | Vuelve a pedir los estrenos. Lo llama el botón «Reintentar» de la portada |
| `refresh_sidebar_counts()` | Repinta los contadores desde las listas cacheadas |
| `set_active_sidebar_destination(destino)` | Marca el activo cuando la navegación no viene de un clic |
| `provider_for_saved_anime(provider_id)` | El orden de prioridad de [13 §8](13-selector-de-proveedor.md) |
| `show_player_frame(dueño)` / `show_reader_frame(dueño)` / `close_panel()` / `close_player()` | Montan y retiran un panel: el del vídeo va **encima** de la ficha y el del lector la **tapa**. El dueño (la ficha) tiene que tener `close_player()` y `relayout_player()`; `close_player()` del hub llama al suyo y luego retira el panel (§12) |
| `enter_panel_fullscreen()` / `exit_panel_fullscreen()`, y las tres `…_player_fullscreen()` | Pantalla completa **manual**, en el monitor de la ventana ([trampa 28](10-invariantes-y-trampas.md)) |

### Arranque

**La ventana nace a 1440 × 910 centrada, o maximizada si no cabe** (2026-12-23).
`__config_main_window()` compara ese tamaño, ya escalado, con el área de trabajo de la pantalla
principal menos la barra de título. En un 1920 × 1080 cabe al 100 % y no al 125 % (serían
1800 × 1137). Si no cabe, deja como tamaño «restaurado» el mayor que sí quepa, y `deiconify()` la
maximiza la primera vez que se muestra, de modo que se pinta una sola vez
([regla R26](10-invariantes-y-trampas.md)).

*(0.7.0)* **Sin pantalla de carga ni GIF.** Se ve «Inicio», pintado con lo guardado, y la red se pide después:

1. `__init__` registra los proveedores y abre `UserPersistence` **de forma síncrona**: el desplegable tiene que nacer con el
   valor guardado y el pin aplicado antes de la primera petición.
2. `__open_libraries()` tapa la ventana con `Theme.BG` y lee la biblioteca en un hilo; también la de manga, si hay alguna
   obra o se arranca en ese modo. Si tarda más de 0,4 s, dice «Abriendo tu biblioteca…».
3. `__on_libraries_open()` retira lo que tapaba, coloca la barra y navega a `DestinationKey.START`.
4. `__request_home()` pide la portada del medio en uso con «Inicio» ya dibujado.

✅ 0,9 s hasta verlo, frente a 1,6. El diagrama, en [03 §1](03-flujos-de-ejecucion.md); la vista, en [14 §7](14-manga.md).

🔴 Lo que tapa la ventana lleva `fg_color=Theme.BG`, igual que la raíz de Tk: sin él, el arranque enseñó tres fondos a la vez
hasta el 2026-08-31 ([regla R7](10-invariantes-y-trampas.md)). Y se **destruye** en todas las salidas: un arranque sin red
llegó a dejar la pantalla de carga puesta para siempre.

---

## 3. `Sidebar` — la barra lateral

Sustituye a los seis `CTkButton` que se pintaban solos. Contiene cabecera con el botón de plegado,
los siete destinos —«Inicio» y las seis vistas—, el bloque de proveedor (desplegable + pin) y el pie (`SidebarFoot`): «Ajustes» y el sol o la
luna, en fila con la barra desplegada y en columna con ella plegada. Entre los dos, la señal «+18», solo mientras se ve ese
contenido ([14 §1.12](14-manga.md)).

**Dos anchos**: 224 px desplegada, 84 px plegada (`Metrics.SIDEBAR_W` /
`SIDEBAR_COLLAPSED_W`). El estado se **persiste** en `DB_user.db` (`sidebar_collapsed`, ver
[13 §4](13-selector-de-proveedor.md)).

Cada destino es un `_NavItem`, un `PaintedFrame` **sin hijos** ([regla R33](10-invariantes-y-trampas.md)): dibuja en su
lienzo la barra de acento de 2 px, el icono, la etiqueta y el contador, así que el hover y el clic son de una sola pieza.
`show_at(fila, plegado)` lo dibuja desplegado o plegado.

🔴 **Tres trampas de layout que costaron caro** y valen para cualquier componente nuevo:

1. **Un `CTkFrame` sin hijos conserva 200 × 200 como tamaño pedido** y estira su fila. La barrita de
   acento inflaba la fila a 200 y el icono caía en `y=86`, fuera de lo visible: la barra salía **con
   los seis destinos en blanco y sin ningún error**. Todo marco decorativo o todavía vacío necesita
   `height=` explícito ([trampa 16](10-invariantes-y-trampas.md)).
2. **El alto de fila se fija con `minsize` en la fila, no con `height=` + `grid_propagate(False)`**:
   esa combinación deja el marco al alto pedido por fuera, pero su rejilla interna sigue centrando
   los hijos como si midiera 200.
3. **El ancho fijo necesita `grid_propagate(False)` *y* `minsize` en la columna 0 del padre.** Solo
   con el primero, la rejilla de `MainWindow` le roba píxeles cuando el contenido pide más ancho del
   que cabe (medido: 219 en vez de 224).

**El orden de los destinos es el de `DestinationKey`**: Inicio, que es común a los dos medios · Nuevos · Favoritos · Viendo · Pendientes · Finalizados · Buscar.
**Las etiquetas las da la fuente** de cada medio (`MediaTexts`): en el manga, «Viendo» es «Leyendo».

**El selector de medio está en el título** (0.6.0): el medio en uso en grande y el otro debajo, para pulsarlo.
`Sidebar.set_context(MediaContext)` cambia destinos, contadores, proveedores y acento **sin rehacer la barra**; cada
ítem guarda sus iconos por medio. `set_active(None)` no marca ninguno: es lo que se ve al abrir una ficha del otro
medio.

---

## 4. `SidebarButton` no es un widget

📖 `utils/buttons/utilsButtons.py`. Es una **clase llana** que solo describe un
destino:

```python
class SidebarButton:
    self.sidebar_text: str        # etiqueta que enseña la barra
    self.sidebar_command: Callable # qué se ejecuta al pulsarlo
    def sidebar_icon(size) -> CTkImage
    def show_frame()               # lo implementa cada vista
```

El constructor es `SidebarButton(text, command, icon)`.

⚠️ **Si necesitas el destino como widget, no existe.** Lo que hay es el `_NavItem` de la barra.

### Qué queda en `utilsButtons.py`

Dos piezas, y ninguna es un botón pese al nombre del fichero: `filter_items_by_title()` y `SavedSearch` (el buscador
**local** de las cuatro vistas de estado, en los dos medios), más `SidebarButton`. `match_animes_from_search()` está en
`gui/anime_source.py`.

---

## 5. Ciclo de vida de una vista

**Las vistas se conservan: no se rehacen en cada visita** (desde el 2026-10-28, B13).

```
sidebar → _NavItem.__handle_click → Sidebar.__on_item_click
   → main_window.note_navigation() → set_active(destino) → destino.sidebar_command()
        → leer lo de siempre (BD, estrenos…) y calcular la firma
        → page = main_window.show_view(self, firma)
             # clear_frame(): esconde las páginas, destruye la ficha, cierra el reproductor
        → page is None  → nada más: la página conservada ya está a la vista
        → page          → construir ViewHeader + componentes EN LA PÁGINA, no en content_frame
```

- **La página** es un `CTkFrame` transparente (`width=1, height=1`), hijo de `content_frame`, en la
  fila 0, columna 0, `sticky="nsew"`, con su columna 0 de peso. Vive toda la sesión.
- **La firma** es lo que la vista pinta, sacado de lo que **ya** lee al entrar: la tupla de sus `LibraryItem`, que llevan
  textos y ruta del póster. Si coincide con la de la última construcción, se reutiliza; si no, la
  página se vacía y se construye como antes. **Ningún camino de escritura avisa a nadie**: si algo
  cambió, la BD ya no coincide (la lección de la [trampa 18](10-invariantes-y-trampas.md)). Tabla de
  firmas y de qué reconstruye cada cambio en [03 §18](03-flujos-de-ejecucion.md).
- **Fuera de la firma a propósito**: el orden de Favoritos/Pendientes, la calificación y la última
  búsqueda. Solo los cambia la propia vista, así que la página ya los enseña.
- **Se conserva** el buscador local con su filtro y la página del paginador; **no** el desplazamiento
  (`show_view()` vuelve siempre arriba).
- **Ocultas siguen vivas**: sus suscripciones a `EpisodeRefresher` repintan aunque no se vean, y el
  tamaño y el tema se les aplican al volver (`<Configure>` al recolocarlas). La primera construcción
  mide la página antes (`update_idletasks()`, [trampa 35](10-invariantes-y-trampas.md)).
- **La ficha no es una página**: sigue componiendo en `content_frame` y se destruye al salir.
- ✅ Medido el 2026-10-28: volver a una vista cuesta **37-136 ms** (antes 226-466). Lo que queda es Tk
  repintando los lienzos de la página ([trampa 34](10-invariantes-y-trampas.md)). Conservar las seis
  cuesta ~30 MB y ~1 100 ventanas de Tk, **una vez**.

1. 🔴 **`clear_frame()` no deshace la configuración de rejilla del `content_frame`.** Los pesos de
   filas y columnas **sobreviven**, y una columna con peso y sin widgets también recibe el espacio
   sobrante: la ficha repartía peso entre cuatro columnas y la vista siguiente pintaba en una columna
   0 estrecha. **Toda vista que reparta peso tiene que deshacerlo.** Hoy no lo hace ninguna: las páginas y las dos fichas usan
   solo la columna 0, y `SheetHeader` pone a cero las demás al entrar, por si acaso
   ([trampa 19](10-invariantes-y-trampas.md)).
2. **No hace falta ningún `time.sleep()` tras `clear_frame()`, y no lo pongas**: `show_view()` mide la página recién creada
   y `PosterGrid` recalcula al cambiar de ancho ([regla R12](10-invariantes-y-trampas.md)).

---

## 6. Los componentes, uno a uno

### `ViewHeader`
Título (`T_VIEW`) + subtítulo (`T_SUB`, `TXT_3`) a la izquierda; `controls_frame` a la derecha, donde
cada vista mete lo suyo. Alto fijo 80 con `minsize`. `controls_frame` nace con `height=1` por la
trampa 16.
**No repite contadores**: viven en la barra lateral.
**«Buscar» es la única vista sin `ViewHeader`**: su campo de 620 px *es* la cabecera.

### `PosterGrid` / `PosterItem`
Rejilla que **ajusta sus columnas al ancho disponible**. Una celda es un **`PosterCell`, un `PaintedFrame` que ocupa
UNA fila** de la rejilla y dibuja en su lienzo el póster, el sello, el título (a dos líneas, vía `ellipsize`), un pie opcional y
un hueco libre opcional (`extra_builder`). Así añadir o quitar una línea no toca ningún índice.

**Cómo decide cuántas columnas** (2026-09-02): `columns_that_fit()` divide su ancho —medido y
pasado a escala 1 con `Metrics.to_logical()`— entre `póster + GRID_GAP_X`. El parámetro `columns` no fija el número: es la **referencia
del diseño**, que se usa mientras la rejilla todavía no se puede medir, y de ella sale el tamaño de página
inicial de la vista.

🔴 **La vista tiene que colocarla con `sticky="ew"`.** No es cosmético: con `sticky="w"` el widget se
queda con el ancho de su contenido, así que la cuenta de columnas se mediría a sí misma y nunca
cambiaría de valor ([regla R12](10-invariantes-y-trampas.md)).

- **El sobrante se reparte, no se acumula**: `weight=1` y un mismo grupo `uniform` en las columnas en
  uso, y la celda con `sticky="n"` para que quede centrada en la suya. A 1440 eso deja el primer
  póster exactamente en los 28 px de margen del diseño. ⚠️ Al encoger hay que **quitar** el peso a las
  columnas que sobran ([trampa 19](10-invariantes-y-trampas.md)).
- **`on_columns_changed` es un contrato, no un aviso.** Quien lo pasa **se compromete a repintar** y
  la rejilla no vuelve a pintar por su cuenta; quien no lo pasa deja que se recoloque sola con los
  últimos ítems que recibió. Existe porque en las vistas paginadas el ancho no cambia solo cómo se
  coloca la página: cambia **qué animes entran en ella**, y pintar en los dos sitios sería pintar dos
  veces.
- ⚠️ **Repintar va en el hilo de la interfaz**, y cada celda abre su JPG y lo reescala con PIL: ~350 ms para 16,
  medidos cuando la celda aún eran widgets sueltos. Por eso `<Configure>` descarta todo lo que no cambie el número de columnas —el
  reparto del sobrante lo hace Tk gratis— y lo que queda pasa por `RELAYOUT_DELAY_MS`, que junta un
  arrastre del borde en un solo repintado. Entrar en una vista pinta de inmediato.
- El `<Configure>` va con **`add="+"`** ([regla R11](10-invariantes-y-trampas.md)), y `clear()` es
  seguro porque `winfo_children()` de un `CTkFrame` **no** incluye su canvas interno —CustomTkinter lo
  filtra—, que es donde vive esa atadura.

- **Sello superpuesto** (`badge` + `badge_status`; la rejilla pone el glifo, la vista solo dice el estado), dibujado arriba a la izquierda de la carátula. Es
  **siempre** el del diseño: `BADGE_BG` opaco y `BADGE_INK`, con el color del estado solo en el
  glifo. No se puede elegir otro par — va sobre la carátula, no sobre el fondo de la app, y los pares
  pastel de `StatusPill` no se leen sobre un póster claro.
- El widget que devuelve `extra_builder` **no hereda el clic de la celda** (los eventos de Tk no
  burbujean), que es justo lo que hace que pulsar una estrella no abra la ficha.
- Los pósters se cargan con `cover_or_placeholder()` (`media_icons.py`), que da el relleno si no hay fichero: **CustomTkinter no redondea la `image` de un
  widget** por mucho `corner_radius` que tenga; el recorte hay que traerlo hecho desde PIL.
- *(0.5.0)* **`max_columns`**: tope de columnas aunque quepan más, con el sobrante repartido. «Te
  puede interesar» usa 4 de 216 × 324. **`set_poster(key, imagen)`**: un póster que llega después
  (de un hilo), guardado en PIL para que sobreviva al repintado por cambio de columnas.

### La señal «+18» sobre una carátula *(2026-12-27)*
Quien pinta una carátula recibe `is_adult`, igual que recibe un título: cuándo es True lo decide el manga ([14 §1.12](14-manga.md)), y en el
anime no lo es nunca. El dibujo es el de la barra (`adult_sign.py`), 🔴 **siempre en su versión clara**: detrás tiene la carátula y no la aplicación,
como `BADGE_BG`.

- **Tamaño y esquina** los da `sign_place(ancho)`: 32 px a 8 de la esquina en las normales, 24 a 4 en las de menos de 80, 22 a 2 en las de menos
  de 40, y 44 a 10 en la de la ficha y en la del panel lateral. Va arriba a la izquierda, que en la ficha es la esquina que deja libre el corazón.
- **En `PosterCell`, si hay sello, va dentro de él**: 28 px, asomando 4 por la izquierda y con el sello por debajo.
- **En lo pendiente de «Inicio» va a la derecha**: a la izquierda está «MANGA» (`has_badge`).
- **En un lienzo** es un elemento más, encima de la carátula: `cover_sign()` en un `PaintedFrame` y `_draw_adult_sign()` en un `CanvasBoard`. No
  crece al ampliarse la carátula.
- **En una etiqueta** hay que componerla con la imagen, porque Tk no pone una encima de otra con transparencia: `marked_cover()`, y `stamp_cover()`
  en cada paso de `zoom_label()`.
- 🔴 Se dibuja a píxeles de pantalla y no a escala 1: reescalada al 125 %, el número se emborrona.

### `Pager`
Dos modos, sin subclase:

| Modo | Cuándo | Qué dice |
|---|---|---|
| `set_total(n, page)` | La lista está entera en memoria | «Mostrando 13-24 de 58». **Es dueño del corte** (`slice_bounds()`), para que el texto y lo que se ve no discrepen |
| `set_pages(última, actual)` | Quien trocea es el sitio web | «Página 2 de 50». El total **no se sabe**: el contrato devuelve la última página, no cuántos hay |

Se esconde solo si no hay nada que paginar.

**`set_page_size(n)`** (2026-09-02): el tamaño de página dejó de ser una constante porque depende
de cuántas columnas quepan. Conserva **el primer elemento que se estaba viendo**, no el número de
página — al pasar de 12 a 16 por página, la 2 se convierte legítimamente en la 1, y el anime que
abría la página sigue en pantalla. En el modo del proveedor guarda el valor y no toca la página: allí
`page_size` no corta nada.

### `AnimeRow` / `RowAction`
Fila en cascada: póster + título + géneros + (opcional) progreso + columna derecha. Parámetros:
`item` (`LibraryItem`), `poster_size`, `show_progress`, `action`, `on_click`, `meta_text`, `meta_width`, `text_width`,
`show_separator` y `accent`. «Pendientes» la usa **sin tocar el fichero**.

🔴 **Un `<Leave>` no significa que el ratón se haya ido**: Tk lo manda también al pasar del marco a
un hijo, así que apagar el hover ahí hace parpadear la fila y la píldora se escapa justo al ir a
pulsarla. `__pointer_inside()` compara `winfo_pointerxy()` con el rectángulo real antes de apagar
nada ([trampa 20](10-invariantes-y-trampas.md)).
**El hueco de la acción se reserva siempre**, con tamaño fijo y `grid_propagate(False)`: si la
píldora se creara al entrar el ratón, la fila cambiaría de ancho bajo el cursor.

⚠️ **`AnimeRow` no sufre la [regla R8](10-invariantes-y-trampas.md) por cómo está montada, no por
suerte**: el cuerpo que se resalta (`_RowBody`) es un solo lienzo, el separador lo dibuja la fila, **fuera** de él, y lo
único que lleva encima, la píldora, ata también el **hover**, en su marco y en el botón. No queda ningún
hijo sin atar dentro del rectángulo que se comprueba. Si algún día se mete un widget dentro de
`__body` sin atarlo, vuelve el fallo.

🔴 **El clic, en cambio, es solo del cuerpo: a la píldora no se le ata nada más que el hover** (`anime_row.py`). Cuando la
fila eran widgets, su recorrido saltaba solo el botón, no sus hijos, y como `bind()` **sustituye** en vez de sumar les
pisaba el `_clicked` de CustomTkinter: **la píldora nunca ejecutó su propio `command`**, y «Empezar» no movía nada a
«Viendo» ([regla R11](10-invariantes-y-trampas.md)). Dos reglas de ahí en adelante:

- para excluir un widget de un recorrido recursivo, **exclúyele el subárbol**, no el widget;
- lo que se ate encima de un widget de CustomTkinter va con **`add="+"`** — por eso el hover sí llega
  a la píldora sin borrarle el suyo, que también estaba pisado y por eso nunca se coloreó.

### `SidePanel` y `ResumeBand`
Los 290 px de la derecha en «Viendo» y la banda «Retomar donde lo dejaste» de la portada.
Los 290 son **248 + 21 × 2**: 248 es el ancho al que se guarda el póster, así que se pinta a tamaño
natural, y **toda línea de la tarjeta se mide contra 248**.
`resume_progress(record)`, en `gui/anime_source.py`, es el **único** sitio donde se calcula por dónde ibas en un anime; ordena los episodios
antes de mirar nada, porque `AnimeRecord.episodes` **viene invertido** de la BD ([trampa 3](10-invariantes-y-trampas.md)).
La banda **no se pinta si no hay nada que retomar**: ni etiqueta ni hueco.

**La banda se puede refrescar en caliente** (2026-09-01). `ResumeCard.update_item(item)` vuelca
una fila recién leída en el pie y en la barra —no recrea la tarjeta, que solo serviría para releer el
póster del disco y hacer parpadear la banda entera—, y `ResumeBand.update_item(item)` busca a
quién le toca **por su clave**, no por posición, porque entre que se piden los datos y llegan la
banda pudo repintarse con otro reparto. Devuelve `False` si ese anime ya no está en la banda.
Quien lo usa es la portada: [03 §11](03-flujos-de-ejecucion.md).

### `RatingStars`
Cinco estrellas con medios puntos, **dibujadas con PIL** en tiempo de ejecución. Escala entera 0-10
(dos puntos por estrella); `NULL` **no es 0**. Volver a pulsar la misma calificación la quita.
🔴 **Calificar no reordena la rejilla**: si la lista se recolocara bajo el cursor, la segunda
estrella se pulsaría sobre otro anime.

### `StatusPill`
Texto, colores y **glifo** de los cuatro estados, en un solo sitio. Se usa como widget o sin él
(`text()`, `colors()`, `icon()`).
`other_status(statuses)` responde «aparte de favorita, **¿qué más es** esta obra?»: el estado excluyente que tenga, o `None`.
`icon(status, size, color, gap, media)`:
- **sin `color`**, se tiñe con la variante **oscura** del estado en los dos temas — es lo que necesita
  un sello, que va sobre `BADGE_BG`;
- **con `color`**, se dibuja dos veces, una por tema;
- **`gap=0`** lo deja cuadrado, para cuando va solo y centrado (los estados vacíos). Por defecto
  reserva 5 px transparentes a su derecha, porque Tk pega imagen y texto con `compound="left"` y
  `CTkLabel` no expone su padding interno.

### `GenreChips`
Fichas de género seleccionables; las activas van primeras, con `ACCENT_SOFT` + borde `ACCENT` + ✕.
Siete visibles y «Más géneros (33)» para el resto.
🔴 **Se colocan con `place()`, no con `grid()`**: las columnas de una rejilla son comunes a todas las
filas, así que envolver texto con `grid` hace que la tercera ficha de cada fila comparta el ancho de
la más larga y la fila se abra en huecos. Con `place()` el marco no pide alto, así que `show()` se lo
fija.
El texto sale de `refactor_genre_text(genre.name)`, **no de `.value`**: los `value` son slugs sin
tildes (`ciencia-ficcion`).

🔴 **Colocar con `place()` obliga a llevar la cuenta del ancho, y esa cuenta no es la del diseño.**
`__chip_width()` no puede sumar «texto medido + `CHIP_PAD_X`»: un `CTkButton` **no respeta el `width`
que se le pide** —su rejilla interna propaga tamaño y gana el ancho que ella necesita—, y `place()`
sin ancho explícito pinta el widget a su ancho *pedido*. Hay que sumarle además los 14 px por lado que
reserva el radio de la píldora, el borde de la etiqueta del texto y, con icono, el hueco interno más
el borde de la etiqueta de la imagen. Contar de menos **no encoge la ficha**: la deja pintándose
encima de la siguiente, que es como se destapó — **al seleccionar un género, la ficha de al lado le
tapaba la ✕**. La aritmética, con los números medidos, en la
[regla R10](10-invariantes-y-trampas.md).

⚠️ **Regla general, no anécdota de este componente**: en CustomTkinter `width` y `height` son una
**petición**, no un contrato. Es la misma raíz de las trampas **16** (un `CTkFrame` no mide cero) y
**17** (un `CTkLabel` no se recorta a su `height`). Quien coloque con `place()` y calcule medidas a
mano tiene que comprobarlas leyendo `winfo_reqwidth()` del widget ya colocado
([09 §6d](09-verificacion-y-pruebas.md)), no fiarse de `cget("width")`.

### `EmptyState`
Icono, frase, pista opcional y un botón de acción. Sustituye al `CTkLabel` suelto de cada vista.

🔴 **Un estado vacío no puede mentir sobre su causa ni prometer una salida que no existe.** Dos
reglas que salieron de aquí:

- La portada vacía **no** es «no tienes nada»: el catálogo no es del usuario. Si sale vacía es que
  ningún proveedor respondió, así que el texto habla de la red y la acción es **reintentar**.
- En «Buscar» **no se puede ofrecer «prueba con otro proveedor»**: `call_with_fallback()` ya los ha
  probado todos cuando el elegido devuelve vacío. Se ofrece borrar la búsqueda o quitar los filtros,
  que es lo único que cambia el resultado.

Recibe el icono **ya construido**: las cuatro vistas de biblioteca pasan el glifo de su propio estado
(`StatusPill.icon(..., gap=0)`), y el módulo solo dibuja los dos que no existían —nube tachada y
lupa— con PIL. **Cero PNG nuevos**, así que la deuda **B11** no crece.

### `TabBar` *(2026-10-28)*

Las pestañas de la ficha. `add_tab(key, texto, builder, count=None, before=None)` registra una pestaña; su cuerpo
**no se construye** hasta la primera vez que se abre, cuando `TabBar` llama a `builder(body, tools)`:
`body` es el cuerpo de la pestaña y `tools`, la zona de la derecha de la barra que solo se ve con ella
activa (allí van el orden y el buscador de Episodios). `select(key)`, `selected` (propiedad), `has_tab(key)`,
`set_count(key, count)` y `on_change(key)`. Se coloca con `sticky="ew"`.

- La fila de pestañas es **un solo lienzo** (`_Bar`, un `PaintedFrame`); las herramientas son widgets, en su columna 1. La
  raya se dibuja de **2 px, medio fuera**, para verse de 1: con 1 px no pinta ([trampa 31](10-invariantes-y-trampas.md)).
  La de la pestaña activa se desliza de una a otra ([regla R35](10-invariantes-y-trampas.md)).
- Sin contenedor de cuerpos ni marcos intermedios: cada widget cuesta ~3,5 ms al abrir la ficha
  ([trampa 32](10-invariantes-y-trampas.md)).
- Tipografía `Theme.T_TAB` (14, negrita), el único token que añadió la 0.5.0. Sin colores nuevos.

### `franchise_cards` *(2026-10-28)*

Las piezas de la franquicia, separadas de `TabBar` porque no saben de pestañas. **No piden nada a la
red**: los pósters los entrega la ficha con `set_poster()`.

| Pieza | Qué es |
|---|---|
| `SeasonLink` | Enlace de temporada de la cabecera: flecha, título recortado y píldora de estado. Sin marco interior |
| `SeasonCarousel` + `CarouselItem` | La línea principal: 5 tarjetas de 176 × 264 (`GRID6_POSTER`), flechas, contador y la actual marcada. `show(items, current_index, hint=None, note=None, browsable=True)` acepta `None` como hueco |
| `RelatedCard` + `RelatedGrid` | Tarjeta de un «otro» (póster de 48 × 72 o solo texto) y la rejilla que las reparte por el ancho, 300 px mínimo |
| `format_chip(parent, texto, style, text_color)` | La ficha de formato. `style` es `solid`, `dashed` o `dotted`, y el borde es una **imagen PIL** supermuestreada: CustomTkinter no dibuja bordes discontinuos |
| `ClickableCard` | Base de las tarjetas pulsables: `bind_card()` ata clic y hover a **todo el subárbol** con `tkinter.Misc.bind(…, "+")`, no con el `bind` de CTk, que ataría dos veces ([trampa 33](10-invariantes-y-trampas.md)) |

⚠️ El discontinuo y el punteado van en `TXT_3`, no en `LINE`: con `LINE` no se distinguían en el tema
oscuro. Las etiquetas de póster llevan `font=` aunque no tengan texto ([regla R20](10-invariantes-y-trampas.md)).

---

## 7. Las 6 vistas

«Inicio» (`StartView`) es la séptima, y va aparte: [14 §7](14-manga.md). Todas heredan de `SidebarButton`, se instancian en `load_sidebar_buttons()` y componen. Lo que las
distingue:

| Vista | Disposición | Paginador | Buscador | Estrena |
|---|---|---|---|---|
| **Nuevos lanzamientos** | `ResumeBand` + rejilla de **6 a 1440** (176 × 264) | sí, **columnas × 2** | — | la banda «Retomar», y su **refresco** al entrar |
| **Favoritos** | rejilla de **5 a 1440** (216 × 324) + estrellas | sí, **columnas × 2** | local | la calificación y su orden persistido |
| **Viendo** | cascada de `AnimeRow` (póster 70 × 100) + `SidePanel` | no | local | el panel de retomar |
| **Pendientes** | cascada de `AnimeRow` (póster 56 × 80) | no | local | orden por duración, persistido, + «Empezar» |
| **Finalizados** | rejilla de **6 a 1440** | sí, **columnas × 2** | local | el sello «vistos / totales» |
| **Buscar** | campo de 620 px + `GenreChips` + rejilla de **6 a 1440** | sí, **del proveedor** | — | el sello «ya lo tienes» |

**Rejilla donde se mira, cascada donde se decide.**

**Las columnas no son un número fijo: salen del ancho** (2026-09-02). Los 6 y 5 de la tabla son
lo que da la cuenta a 1440, que es el tamaño con el que se diseñó; maximizado a 1920 son **8 y 7**, y
con Windows al 125 %, donde esa pantalla mide 1536, **6 y 5** (con la barra plegada, 7 y 6).
Y con ellas se mueve el tamaño de página, porque la regla del diseño —«dos filas llenas, nunca una
llena y otra coja»— solo se cumple si el número de página **acompaña** al de columnas: cada vista
declara `ROWS_PER_PAGE = 2` y el resto lo calcula `PosterGrid`. A 1440 salen los 12 y 10 de siempre.

⚠️ **«Buscar» queda fuera de esa regla**, y es correcto: allí trocea el proveedor, así que su última
fila puede quedar coja y no hay nada que repaginar. Por eso es la única que **no** pasa
`on_columns_changed` y deja que la rejilla se recoloque sola.

**La portada, «Viendo» y «Pendientes» refrescan sus episodios guardados sin esperar a nadie**
(2026-10-27; hasta entonces, solo la banda de la portada). Las tres piden a
`main_window.episode_refresher` que compruebe sus filas al entrar (`refresh(..., urgent=True)`) y se
suscriben en su `__init__` (`subscribe()`), siempre a través de su fuente: cuando una fila cambia en la BD, el aviso llega en el hilo
de Tk y cada vista repinta **en el sitio** lo suyo —`ResumeBand.update_item()`,
`AnimeRow.update_item(item, action, meta_text)`, `SidePanel.update_item()` y
`ViewHeader.set_subtitle()`—. Para eso cada vista guarda sus filas en pantalla **por `anime_id`**.
`AnimeRow` crea la barra o la píldora si la fila no las tenía, y «Pendientes» **no reordena** hasta la
siguiente visita. El servicio va con `strict=True` —**sin fallback**— precisamente porque escribe sin
que el usuario lo haya pedido ([03 §11](03-flujos-de-ejecucion.md), [regla R9](10-invariantes-y-trampas.md)).

⚠️ **El `on_action` del `SidePanel` de «Viendo» lee la fila del panel, no la que capturó al
construirse**: tras un refresco, la fila capturada tendría el recuento viejo y «Seguir por el N»
abriría el episodio equivocado.

**«Viendo» y «Pendientes» no llevan al anime, llevan al episodio** (2026-09-01). Sus tres
acciones dicen un episodio concreto en su propio texto —«Episodio N →», «Seguir por el N» y
«Empezar»— y lo cumplen: la ficha se abre con esa fila desplegada y sus servidores a la vista.
El número sale del mismo `resume_progress()` que escribió el texto. **«Empezar» además fuerza el
orden ascendente**, y «Viendo» **no**: con un anime largo servido de mayor a menor, forzarlo dejaría
el episodio fuera de los 25 que se pintan ([03 §12](03-flujos-de-ejecucion.md)).

⚠️ En el `SidePanel` son **dos gestos distintos**: el **botón** lleva al episodio, el **póster y el
título** siguen abriendo la ficha a secas. Es el mismo reparto que ya tenía `AnimeRow`, y el motivo de
que el panel fuera el único de los tres que funcionó a la primera: deja el botón fuera de sus
ataduras a mano, así que nunca le pisó el `command` ([regla R11](10-invariantes-y-trampas.md)).

Tres cosas comunes a las **cuatro vistas de biblioteca**:

- Su clic delega en `source.open()`, que en el anime es **`open_saved_anime()`**, que elige el proveedor, saca la petición del hilo de
  Tkinter y —desde el 2026-09-01— acepta `focus_episode=` y `force_ascending=`.
- Su buscador es **local** (`SavedSearch`): compara títulos guardados, funciona sin conexión, y
  la búsqueda web se **suma** encima sin quitar resultados nunca ([regla R6](10-invariantes-y-trampas.md)).
- **Enseñan siempre el proveedor de la fila**, porque puede no ser el seleccionado.

⚠️ **Las cuatro no tienen filtro por género, a propósito**: filtrar seis animes que ya son tuyos no aporta. Si algún día hace
falta, el sitio es `GenreChips`.

⚠️ **En «Buscar», texto y géneros son dos búsquedas distintas y no se combinan: manda el último
gesto.** `search_animes_by_query()` y `search_animes_by_genres_and_order()` son métodos distintos del
contrato y ninguno acepta lo del otro, así que buscar por texto **vacía las fichas** y tocar una
ficha **vacía el texto**. Las peticiones no se solapan porque cada una lleva su número de generación
y **solo pinta la última**.

---

## 8. `AnimeWindowViewer` — sigue sin ser una ventana

📖 `gui/anime_window.py`. Reemplaza el contenido de `content_frame`. Desde la 0.6.0 **compone piezas**
de `gui/components/`, las mismas que la ficha de manga (`gui/manga/manga_window.py`).

**Disposición**: «← Volver a …» si se viene de otra ficha; la carátula de 248 × 372 con los estados encima; título,
proveedor, sinopsis y géneros **alrededor de ella**; la línea de temporadas y la barra de vistos; el panel **«El manga»**
a la derecha, o debajo si no cabe; y las **pestañas**, la primera de las cuales es la lista de episodios.

### Los estados, sobre la carátula *(2026-12-24)*

📖 `StatusButtons` (`gui/components/status_buttons.py`), en las dos fichas. Un corazón de 40 × 40 en la esquina y, al pie,
la sección en la que está, mitad sobre la carátula y mitad por debajo. Al pulsar el pie se abre hacia arriba la lista de
secciones, con «Quitar de …» si está en alguna. Los dos acaban en `__toggle_status()`, que mira cómo está la fila; **la
ficha cambia después de saber si se guardó**.

- El alto que cuenta para el reparto es `Metrics.SHEET_ART_H` (392), no el de la carátula: si no, la sinopsis se mete
  debajo del pie.
- **El corazón se dibuja con PIL sobre el trozo de carátula que tapa** (`SheetPoster.corner()`), porque un widget de Tk no
  deja ver la foto por sus esquinas. Si la carátula llega después, `SheetPoster.on_image` lo repinta.
- **La lista es un solo lienzo con `grab_set()`**: mientras está abierta, el ratón de la ventana es suyo, y pulsar fuera
  solo la cierra. Se suelta al destruirla, sin ningún `bind_all()`.
- Teclado: Tab llega, las flechas pasan del pie al corazón o recorren la lista, Espacio o Entrar pulsan y Esc cierra. Al
  cerrarla, el teclado vuelve a quien lo tenía.

### La información rodea la carátula *(2026-12-24)*

📖 `SheetFlow` (`gui/components/sheet_flow.py`), en las dos fichas. Lo que cabe va a su derecha; desde donde ella acaba, lo
demás ocupa todo el ancho, y la sinopsis se parte en dos si hace falta. Las dos temporadas van una debajo de otra solo si
no caben en una línea.

- **Si sobra sitio a su lado, queda en medio**: de los géneros para abajo todo baja hasta acabar con el pie
  (`flow.sink()`, que llama `SheetText`).
- `info` ocupa también el sitio de la carátula, y `SheetFlow` le da a cada pieza la sangría que la saca de debajo, o se la
  quita. Las piezas se ponen en su fila con `grid()`, como siempre.
- 🔴 **Quien esconda o enseñe una pieza llama a `flow.layout()`, y no la vuelve a colocar si ya está puesta**: un
  `grid(pady=…)` de más le quita su sitio, y queda tapada por la carátula.
- Una pieza que cambie de alto con el ancho lo declara con `flow.shape()`: los altos se **calculan**, para no pintar dos
  veces al cambiar el tamaño de la ventana. Tienen que ser exactos, o lo de abajo no llega al pie: una etiqueta mide sus
  líneas justas, y 28 como poco.
- 🔴 El ancho se lee **después** de `update_idletasks()` ([trampa 39](10-invariantes-y-trampas.md)).

### El panel «El manga» *(2026-12-24)*

📖 `CounterpartPanel`, relleno por `MainWindow.fill_manga_panel()`. **Abrir la ficha no pregunta nada**: se busca al
pulsar, una vez, y se recuerda. Con menos de 990 px de ficha (`Metrics.SHEET_SIDE_MIN_W`) pasa debajo, tumbado. Todo lo
demás, en [14 §6](14-manga.md).

### La lista de episodios

**`EpisodeRow`** dice solo «Episodio N», sin repetir el título, y reparte el resto entre una línea de estado y el
interruptor «Visto».
**Las filas van en las posiciones PARES de la rejilla y los servidores en la impar de debajo**:
desplegarlos no empuja nada, y la fila impar mide cero mientras está vacía.

La fila está en `gui/components/episode_row.py` y es un `PaintedFrame`: **no tiene hijos**, dibuja sus textos y su
interruptor en un lienzo ([regla R33](10-invariantes-y-trampas.md)). El clic se reparte por coordenadas: la pista y «Visto»
marcan, el hueco entre los dos no hace nada y el resto despliega los servidores. `EpisodeRow.__hovered` —atributo **de clase**—
guarda la fila resaltada, y la que se enciende apaga a la anterior.

**La ficha se puede abrir por un episodio** (2026-09-01). `focus_episode=N` la deja con esa fila
desplegada, sus servidores a la vista y la ventana desplazada hasta ella; `force_ascending=True`
ordena la lista de menor a mayor pase lo que pase. Lo usan las tres acciones que prometen un episodio
en su texto — «Episodio N →», «Seguir por el N» y «Empezar» — y **solo ellas**: sin esos parámetros la
ficha se abre exactamente como antes. Recorrido completo y los dos finales silenciosos en
[03 §12](03-flujos-de-ejecucion.md).

Tres decisiones que no se ven leyendo la firma:

- **Se hace con `after(50 ms)` detrás del pintado**, no durante, para medir la fila con la ficha ya
  colocada. Los servidores ya **no** se piden en el hilo de Tkinter (2026-09-24,
  [03 §8](03-flujos-de-ejecucion.md)): la fila dice «Buscando servidores…» mientras llegan, y la ficha
  se vuelve a desplazar al llegar, porque el hueco crece.
- **Si el episodio cae fuera del corte de 25, se enseña él solo** con sus botones de anterior y
  siguiente, y el número se escribe en «Ir al episodio…»: es el mismo estado al que se llega
  buscándolo a mano. Con AnimeAV1 —que sirve ascendente— es lo que pasa con One Piece por el 1164.
- **El desplazamiento solo ocurre si hace falta.** Se mide la fila y el marco de servidores contra lo
  que se está viendo; si caben, no se toca nada. Desplazar siempre tiraba fuera el póster en el caso
  de «Empezar», donde el episodio 1 ya se veía. 🔴 `CTkScrollableFrame` no expone el desplazamiento en
  customtkinter 5.2.2: se usa su `_parent_canvas`.

**La lista enseña 25 episodios como mucho, y lo dice** («Se muestran 25 de
1 174 episodios · usa "Ir al episodio…"»), que es lo que convierte el buscador de al lado en la
salida evidente. **La lista no se reordena al abrir** ([trampa 6](10-invariantes-y-trampas.md)), y el
botón de orden dice **el orden que llega del proveedor**: no es el mismo en todos.

### Pestañas, temporadas y «Te puede interesar» *(2026-10-28, versión 0.5.0)*

Diseño aprobado por el usuario; flujos con su hilo
en [03 §16 y §17](03-flujos-de-ejecucion.md).

🔴 **Abrir una ficha no sale más a la red que antes.** Todo lo nuevo que pide algo lo pide **al
abrir su pestaña**. La ficha abre **siempre en «Episodios»**, idéntica a la de antes salvo por la
barra y, si la hay, la línea de temporadas. ✅ Medido contra `develop` alternando: ±3 % (trampa 32).

**La línea de temporadas** (`__build_season_links`, `SeasonLink`): «◀ Temporada anterior» y
«Temporada siguiente ▶» con el título y la píldora del estado de **tu** fila. Solo cuentan precuela y
secuela; con varias, la más cercana por año (`closest_related()`). Sin ninguna, no se pinta.

**La barra de pestañas** (`TabBar`) se pinta **siempre**, aunque solo haya «Episodios»: hace de
encabezado de la lista, con su contador y, a la derecha, el orden y el buscador «Ir al episodio…».
Las otras dos se **añaden** solo si tienen algo que enseñar, y su cuerpo se construye la primera vez
que se abren:

| Pestaña | Aparece si | Al abrirla |
|---|---|---|
| Episodios | siempre | ya construida |
| Temporadas y relacionados | `anime_info.related` no está vacío | carrusel de la línea principal + «otros» agrupados por formato; pide la franquicia, los formatos y los pósters |
| Te puede interesar | algún género del anime traduce al catálogo común (`genre_filters()`) y su sitio sabe filtrar por él (`can_combine()`) | una pregunta a AniList y una búsqueda por los géneros que más lo caracterizan, `strict=True` |

**«Temporadas y relacionados»**:

- **Carrusel** (`SeasonCarousel`): 5 a la vista, la actual lo más centrada posible, flechas que avanzan
  **de una en una** con contador «3–7 de 7» y que se apagan en su extremo; si la franquicia cabe, sin
  flechas. Mientras se recorre, enseña lo conocido y **un hueco más allá de cada vecino**, con
  «recorriendo la franquicia…»: el servicio no da el total.
- **Otros**, en tarjetas de 300 px mínimo (`RelatedGrid`), agrupados en Películas · Series y ONA ·
  OVAs y especiales · Versiones alternativas · Sin formato. Una segunda secuela o precuela sale
  aquí con su tipo.
- **Formato** (`format_chip()`, dibujado con PIL): borde continuo si lo dice un proveedor, discontinuo
  si se dedujo del título, punteado («…») mientras se pide; «¿?» si no se supo. Las **siglas** del
  proveedor solo si no es el que sirve la ficha.
- **Sellos** de estado en cada tarjeta, buscados en las **listas del hub** (sin leer la BD) con
  `library_status()`, la regla de «Buscar».
- **Pósters**: AnimeAV1 los da en la relación; JKAnime no, así que sus «otros» van **sin póster** y los
  de la línea salen de las páginas que recorre el servicio. Un hilo por tanda: disco → memoria de
  sesión (120 PIL, ~17 MB como mucho) → red.

**«Te puede interesar»** (`RecommendationsTab`, también en el manga), rehecha el 2026-12-25 sobre una maqueta que
eligió el usuario:

- **«Porque te gusta»** y los géneros de la obra como fichas (`GenreChips` con `can_combine=`), los más característicos delante:
  seis, menos si no caben en una fila, y «Más (N)». A la derecha, **debajo de la raya**, el desplegable: tipo de obra en el
  manga; «Más populares» o «Más recientes» en el anime. Los dos valen para las demás fichas hasta cerrar la aplicación; los
  géneros, no: cada obra empieza por los suyos.
- **Las fichas no se mueven ni cambian de ancho.** La ✕ sale si pulsar quita y el + si añade; si el sitio solo admite uno no hay
  ninguno de los dos y pulsar otro sustituye. La última encendida no se puede quitar.
- **Pulsar se ve en el acto**: la ficha cambia y las carátulas se vacían; la búsqueda sale 300 ms después, por si se pulsa otra.
- `PosterGrid` de 4 (216 × 324) con sello y «Ver otros 4» / «← Ver los primeros»; a la izquierda, lo que se ha quitado.
- **Sin resultados**: «No hay mangas que sean a la vez de A y B», con «Quitar B», o «Probar con C» si solo quedaba uno. **Fallo**:
  «Reintentar», a mano. El aviso ocupa el sitio de las carátulas: la página no cambia de largo ni se desplaza sola.
- 🔴 Al llegar una respuesta no se mueve nada. Mientras AniList contesta hay tres fichas vacías; si tarda más de 2,5 s se empieza con
  los géneros del sitio, y lo que llegue después sirve para la próxima vez.

**Toda ficha se abre arriba del todo**, venga de donde venga ([regla R27](10-invariantes-y-trampas.md)).

**Abrir un relacionado o una recomendación** reemplaza la ficha y deja **«← Volver a <título>»** arriba.
Si está guardado, se abre **su fila** con `open_saved_anime(..., history=…)` (trampa 13); si no,
se pide en un hilo con `strict=True`. Volver reconstruye la anterior desde su `SheetVisit`, **sin red** y por su
pestaña; vale también para volver al otro medio.

**Tarjeta de fin** (§12): al terminar el **último** episodio de una temporada con secuela, «Era el
último episodio. Sigue con «X».» y el botón «Empezar X», que abre la secuela por el episodio 1.

**Lo que no se hizo como en la maqueta**: sin teclado en las
pestañas (un `CTkFrame` no toma el foco), pestañas no fijas al desplazar (no se puede dentro del
`CTkScrollableFrame`), tarjetas de 300 px en vez de 260 (el texto no cabía) y «Cargando» sin el aro
animado.

🔴 `__scroll_to_episode()` no hace nada con otra pestaña delante ([trampa 36](10-invariantes-y-trampas.md)).

### El bloque de proveedor
**Una línea** desde el 2026-12-24: quién sirvió lo que ves, y «· En tu biblioteca» si lo está. La segunda —«⚠ En tu
biblioteca: Y», en ámbar, con el botón «Actualizar a Z»— solo sale si tu fila es de **otro** sitio: identidad partida. Detalle en [13 §8 y §14](13-selector-de-proveedor.md).

### Las dos identidades
🔴 Sigue siendo la [trampa 13](10-invariantes-y-trampas.md), intacta tras el rediseño:
`anime_info` / `provider_id` son del proveedor que sirvió la ficha;
`persistence_anime_id` / `persistence_poster_url` / `persistence_provider_id` salen de la **fila
guardada** y **no cambian mientras la ficha está en pantalla**. Toda operación de BD y de póster usa
las segundas, vía `__persistence_anime_info()`. ⚠️ La URL del póster es la excepción: hoy sale de la ficha, no de la fila (**C17**, [12 §4](12-deuda-tecnica-y-roadmap.md)).

🔴 **Quien abra una ficha de algo que puede estar en la biblioteca tiene que pasar `anime_record=`.**
Omitirlo hace que un solo clic en un estado cree una fila duplicada.

### Ancho y envuelto
Lo hace `SheetText` (`gui/components/sheet_text.py`) cuando `SheetFlow` le da un ancho nuevo, que es al cambiar el de la
columna: de ahí salen el envuelto del título, el de la sinopsis y el reparto de los géneros. Ya no hay ningún
número calculado a mano sobre el ancho del `content_frame`.
**La sinopsis usa todo el ancho de la columna** (2026-09-02). Tenía tope de 74 caracteres
(`.syn`: `max-width:74ch`), que se quitó porque a pantalla completa dejaba media ficha vacía.

🔴 **Y recalcular el `wraplength` no basta**: si el texto trae un `\n`, Tk lo respeta pase lo que
pase. La sinopsis de AnimeAV1 los trae —van escapados en su payload y `animeav1.py` los convierte
en saltos de verdad—, así que se quedaba con los renglones del proveedor por ancha que fuera la
ventana, **mientras el título de al lado sí se reajustaba**. Lo arregla `wrap_synopsis()` al construir
la etiqueta: los saltos sueltos pasan a espacio y **los dobles se conservan**, porque son párrafos que
escribió alguien ([regla R13](10-invariantes-y-trampas.md)).

**La petición de servidores va en un hilo daemon**: la fila y su hueco dicen «Buscando servidores…» mientras llega, y un
número de despliegue descarta las respuestas viejas ([03 §8](03-flujos-de-ejecucion.md)). Lo que pasa al **pulsar** un
servidor está en §12.

---

## 9. Temas claro/oscuro

**Cómo se cambia** (2026-12-27): con el sol o la luna del pie de la barra, que pasa del claro al oscuro, o en «Ajustes», que
además tiene «Sistema». Lo elegido se guarda (`appearance`) y se pone **antes de crear la ventana**, así que no nace con otro.
Sin nada guardado, el de Windows, y si Windows cambia con la aplicación abierta, ella también.

**El fundido**: `change_appearance_mode_event()` tapa la ventana con su propia foto (`WindowCover`), cambia el tema debajo y
desvanece la tapa. Va en una ventana aparte porque Tk solo da transparencia a una entera. ✅ Con todas las vistas de los dos
medios abiertas, unos 300 ms del clic al primer fotograma —la foto y los ~360 widgets— y después 60 por segundo.

- 🔴 **`MainWindow` sustituye `_windows_set_titlebar_color()`** de CustomTkinter, que esconde la ventana y la vuelve a enseñar
  para que cambie la barra de título: con eso no hay fundido. En Windows 11 basta con cambiar el atributo ✅. En Windows 10 se
  deja el suyo, y parpadea como siempre ⚠️ (sin probar: no hay equipo).
- 🔴 `BlurredPopup` lleva de fondo una foto y no sigue al tema: con «Ajustes» abiertos hay que **volver a abrirlos**, y antes
  pedir a Windows que repinte ([trampa 47](10-invariantes-y-trampas.md)). Lo hace `__refresh_settings()`.

Que CustomTkinter lo repinte todo solo depende de estas reglas:

1. **Ningún color literal fuera de `theme.py`.** Si hace falta uno que no está, se añade el token.
2. **Texto sobre `ACCENT` va con `ACCENT_INK`** (blanco en claro, casi negro en oscuro); texto sobre
   `ACCENT_SOFT`, con `ACCENT`. ✅ Auditado el 2026-08-21: los **8** sitios con `fg_color=ACCENT` y
   los **4** con `ACCENT_SOFT` lo cumplen.
3. **Lo que se pinta sobre `BADGE_BG` se tiñe con la variante oscura del color en los dos temas.** El
   sello es una superficie oscura siempre —va sobre la carátula—, así que `FIN_TXT[0]`, que es un
   verde oscuro, desaparecería justo en tema claro.
4. Un `CTkImage` con `light_image` y `dark_image` distintos resuelve el tema solo. `load_dual_image()`
   lo construye.

⚠️ **Los iconos de la barra lateral son de origen desconocido** y
probablemente incompatibles con la GPL: es la deuda **B11** ([12 §4](12-deuda-tecnica-y-roadmap.md)).
Todo lo dibujado por el rediseño —el pin, las estrellas, los glifos de estado, los dos iconos de
estado vacío— **es nuestro**, hecho con PIL en tiempo de ejecución.

⚠️ **`viendo_light/dark.png` y `pendientes_light/dark.png` existen en `resources/images/utils/` y NO
se usan.** No son un par claro/oscuro: **los dos dibujos de cada par son de tinta negra**, así que en
tema oscuro el suyo sería invisible. El icono único funciona porque es bicolor. El paso 9.4 retiró el
código comentado que los invocaba; si se quieren pares de verdad, hay que **redibujarlos**.

---

## 10. Concurrencia

**Ningún** sitio de la GUI sale a la red desde el hilo de Tkinter, y hay un hilo que no es nuestro:
el de **eventos de mpv**. Desde él **ni siquiera `after()`** es seguro; el reproductor lo resuelve
con una cola y un sondeo ([trampa 23](10-invariantes-y-trampas.md), §12).

⚠️ **Todo lo que abra una ficha va en hilo daemon y repinta con `after(0, …)`.** Hacerlo desde el
hilo secundario revienta con `invalid command name ...!ctkcanvas` al destruir una vista que tenía un
`<Configure>` encolado.

Antes de tocar un widget desde un callback diferido, comprobar `widget.winfo_exists()`.

🔴 **CustomTkinter no ata `bind()` al widget que crees**: `CTkFrame.bind()` va a su `_canvas`;
`CTkLabel.bind()`, al `_label` **y** al canvas; `CTkEntry.bind()`, al `_entry`. Con el ratón real da
igual, pero **`widget.event_generate()` sobre el objeto CTk no dispara nada**: cualquier prueba de
hover o de clic tiene que emitir sobre el hijo interno, o invocar el `command`
([trampa 21](10-invariantes-y-trampas.md)).

🔴 **Y con el ratón real tampoco da igual del todo.** Ese `_canvas` es **hermano** de los demás hijos
del marco, **no su ancestro**, y Tk manda los *leaves* virtuales solo a los ancestros: si el puntero
abandona el marco **desde un hijo sin `bind`**, el canvas no recibe ningún `<Leave>` y el hover se
queda encendido para siempre ([regla R8](10-invariantes-y-trampas.md)). La regla que sale de ahí:
**el hover se ata a todos los hijos**, aunque el clic no.

**Y desde la 0.5.0, dos más** (2026-10-28): la ficha lanza hilos al abrir sus pestañas (el
recorrido de la franquicia, los formatos, los pósters, la búsqueda de «Te puede interesar» y la
apertura de un relacionado no guardado), todos con `after(0, …)` y descartando lo que llegue con la
ficha ya fuera de pantalla. Desde la 0.5.3, todo hilo que se lance desde el de Tk va con `start_thread()`
([regla R28](10-invariantes-y-trampas.md)). Y **un widget de CustomTkinter sin `font=` puede congelar la aplicación**
al destruirse justo antes de lanzar un hilo ([regla R20](10-invariantes-y-trampas.md)): todo widget
nuevo lleva `font=`, aunque no tenga texto.

Detalle completo en [07-concurrencia-e-hilos.md](07-concurrencia-e-hilos.md).

---

## 11. Añadir una vista nueva

1. Crear `gui/sidebarButtons/<vista>/<vista>.py` con la cabecera obligatoria.
2. Darle su miembro en `DestinationKey`, su nombre en `MANGA_TITLES` y su icono en `_NAV` (`media_icons.py`), y sus textos e icono en
   la fuente de cada medio que la tenga.
3. Heredar de `utilsButtons.SidebarButton` e implementar `show_frame()`: leer de su **fuente** → calcular su **firma** → `page =
   main_window.show_view(self, firma)` → si `page` es `None`, terminar; si no, `ViewHeader` y los
   componentes **en `page`**, nunca en `content_frame` (§5, desde la 0.5.0). **No dibujes nada que ya
   esté en `gui/components/`.**
4. Registrarla en el `MediaContext` de cada medio (`MainWindow.load_sidebar_buttons()` y `MangaHub.build_context()`), con
   su contador si lo lleva.
5. **Declararla en `hiddenimports` del `.spec`**, o el `.exe` no arrancará.

Receta detallada en [11 §1](11-playbooks.md).

---

## 12. El reproductor acoplado *(2026-10-20)*

📖 `gui/components/video_player.py`, el bloque «Reproductor acoplado» de
`anime_window.py` y `main_window.py`. ✅ Recorrido en pantalla. El aspecto lo fijó la maqueta que aprobó el
usuario (cómo verla, en la cabecera de este documento); el flujo, con el hilo de cada paso, está en
[03 §13](03-flujos-de-ejecucion.md).

### La disposición: encima de la ficha, no en su lugar

Pulsar un servidor **no cambia de vista**. `MainWindow.show_player_frame()` pone `player_frame` en la
**fila 0** de la columna de contenido y baja `content_frame` a la **fila 1**: la ficha se queda
debajo, encogida y desplazada hasta el episodio que suena. «← Volver a la ficha» lo deshace con
`close_panel()`.

- `player_frame` es **hermano** de `content_frame`, no hijo: una superficie nativa dentro del
  `CTkScrollableFrame` se iría con el scroll ([trampa 26](10-invariantes-y-trampas.md)).
- Nace con **alto explícito** (`PLAYER_VIDEO_H + PLAYER_BAR_H`) porque un `CTkFrame` vacío pide
  200 × 200 y estiraría la fila ([trampa 16](10-invariantes-y-trampas.md)).
- Al retirarlo, la fila 0 **recupera su peso a mano**: la configuración de rejilla sobrevive a quitar
  sus widgets ([trampa 19](10-invariantes-y-trampas.md)).
- **Cambiar de vista y cerrar la ventana cierran el reproductor**: `clear_frame()` llama primero a
  `close_panel()` y `WM_DELETE_WINDOW` también. Sin eso, mpv seguiría sonando debajo de otra vista.

Dentro de `player_frame`, columna 0 = **columna de información** (`minsize` 330) y columna 1 =
`VideoPlayer`, a 24 px.

### La columna de información (`AnimeWindowViewer.__build_player_info`)

De arriba abajo: «← Volver a la ficha» · el estado en versalitas (`PLAYER_STATUS_LABELS`: CARGANDO,
REPRODUCIENDO, EN EL NAVEGADOR, TERMINADO, SIN SERVIDORES) · el título, recortado con
`Theme.ellipsize` · «**Episodio N** de M · servidor X» · el proveedor («AnimeAV1 · en tu biblioteca»
o «… · tu fila es de Y» si la identidad está partida, [13 §8](13-selector-de-proveedor.md)) ·
**SERVIDOR**, con una ficha por servidor —la activa en `ACCENT_SOFT`; las que abren el navegador, con
↗— · **TU PROGRESO** (la misma barra de vistos de la ficha) · y **«Siguiente episodio»** abajo del
todo.

- Las etiquetas de servidor son las numeradas de `__server_url_map()` («Desu 2»,
  [regla R14](10-invariantes-y-trampas.md)).
- **«Siguiente episodio» no es un botón**: es un `CTkFrame` con dos etiquetas, porque el número va a
  la derecha. El clic va atado **a los tres** con `add="+"` ([regla R11](10-invariantes-y-trampas.md)).
  Encendido: `ACCENT` / `ACCENT_INK` y `cursor="hand2"`; apagado: `LINE` / `TXT_3`, sin número.
- La fila del episodio en la lista de debajo lo acompaña: «▮ Reproduciendo · Desu», «↗ Abierto en el
  navegador», «Terminado» (`__playing_row_text`).

### `VideoPlayer`

```python
VideoPlayer(parent, on_error, on_started=None, on_end=None,
            on_fullscreen_request=None, on_previous=None, on_next=None)
```

**Es solo el reproductor**: qué suena, de qué servidor y qué hacer si falla lo decide el dueño a
través de los callbacks, que llegan siempre en el hilo de Tk. Todo fallo de mpv —DLL ausente, núcleo
que no se crea, medio que no se abre— acaba en `on_error`, que es donde la ficha cae al navegador.

**Estructura**: `__stage` (fondo `VIDEO_BG`, alto fijo, `grid_propagate(False)`) contiene, **en la
misma celda**, `__surface` —el frame cuyo `winfo_id()` recibe mpv— y `__card_frame`, su **hermano**,
para las tarjetas ([trampa 26](10-invariantes-y-trampas.md)). Debajo, la barra (`PlayerControls`).

| Método | Qué hace |
|---|---|
| `play(source)` | Carga un `MediaSource`. Crea el núcleo de mpv la primera vez (`__ensure_mpv`), con la superficie ya mapeada. La tarjeta que haya sigue encima **hasta que empieza a verse**. 🔴 Llama a `load_mpv()` en el hilo de Tk, así que **el dueño tiene que haberla hecho antes en un hilo**: la primera carga de una copia nueva de la DLL tarda segundos ([07 §1f](07-concurrencia-e-hilos.md)) |
| `stop_media()` / `close()` | Para el medio / para y **destruye** el núcleo (`terminate()`). Tras `close()` no se reutiliza |
| `toggle_pause()`, `seek_relative(s)`, `seek_fraction(f)` | Con el episodio terminado, play **repite** (recarga el medio). `seek_relative` va con `relative+exact`: sin `exact`, «+10 s» cae en el fotograma clave y salta de +12 a +14,7 s |
| `set_volume(v)`, `toggle_mute()` | Se recuerdan **entre episodios, en la sesión** (atributos de clase), no en BD |
| `set_navigation(prev, next)`, `go_previous()`, `go_next()` | Encienden y disparan anterior / siguiente en **las dos** barras |
| `show_loading(título, subtítulo)` | Tarjeta de «Cargando» con el aro girando, **encima** de la superficie. La ficha la pone dos veces la primera vez de cada sesión: **«Cargando las librerías del reproductor»** mientras su hilo hace `load_mpv()`, y después **«Cargando el episodio N»** (`PLAYER_LIBRARY_LOADING` en `anime_window.py`, [regla R24](10-invariantes-y-trampas.md)) |
| `show_message(título, cuerpo, botones, icon=, subtitle=, check_note=, closable=)` | Tarjeta en caja (`CARD`, 450 px) **en lugar** de la superficie. `check_note` es la franja «✓ Marcado como visto · N de M»; `closable` pone la ✕ que retira solo la tarjeta |
| `hide_card()`, `is_card_visible()` | |
| `relayout()` | Alto del vídeo = **16:9 del ancho, sin pasar de media ventana** (mínimo 180). A 1440 × 910 da los 806 × 453 del diseño. Lo llama su `<Configure>` y el hub vía `relayout_player()`, porque un cambio solo de alto no le llega. El del hub va atado **a la raíz** con un filtro en Tcl que solo deja pasar los `<Configure>` de la propia ventana (`__bind_window_configure`, 2026-10-27, B17); **no lo ates a otro widget**, o se pierde justo ese caso |
| `set_fullscreen(bool)`, `is_fullscreen()` | Cambia la barra fija por la flotante, o al revés. **La disposición la cambia antes el dueño** |

**Opciones de mpv** (`__ensure_mpv`), cada una por algo:

| Opción | Por qué |
|---|---|
| `wid=str(__surface.winfo_id())` | Incrustado en la ventana, no en una aparte |
| `osc=False`, `input_default_bindings=False`, `input_vo_keyboard=False` | Sin barra ni atajos de mpv: la barra y las teclas son de Tk ([trampa 27](10-invariantes-y-trampas.md)) |
| `cursor_autohide="no"` | mpv no ve el ratón; el cursor lo oculta Tk |
| `force_window="yes"`, `idle=True` | La ventana de mpv se crea una vez y sobrevive a parar y a cambiar de servidor. Con `no`, cada `stop` la destruía y la volvía a crear **desde otro hilo** |
| `keep_open="yes"` | Al final se queda en pausa en el último fotograma: es lo que enseña la ✕ de la tarjeta de fin ([trampa 24](10-invariantes-y-trampas.md)) |
| `hwdec="auto-safe"` | `d3d11va` con H.264; el AV1 sin hardware cae solo a software y **escribe errores en el log que no son fallos**: el fallo es `end-file` con `reason=4` |
| `network_timeout=15` | Un servidor muerto cae al navegador a los ~20 s. Bajarlo arriesga falsos fallos en hosters lentos |
| `ytdl=False` | Nada de `youtube-dl`: las URLs ya vienen resueltas |

**Eventos**: los callbacks de mpv **no tocan Tk**. Dejan el dato en atributos o en una cola, y
`__poll()` lo recoge cada 100 ms en el hilo de la interfaz ([trampa 23](10-invariantes-y-trampas.md)).
Empezar = el primer `playback-restart` tras su `start-file`; terminar = `eof-reached` (o `end-file`
con `reason 0`), y antes `__reach_end()` comprueba que no sea un corte
([trampas 24 y 25](10-invariantes-y-trampas.md)).

### `PlayerControls` y la pantalla completa

```python
PlayerControls(parent, player, floating=False)
```

La barra, en el orden del diseño: **anterior · −10 · play/pausa · +10 · siguiente · progreso ·
tiempo · volumen · pantalla completa**, sin ✕ (se cierra con «← Volver a la ficha»). Play/pausa es
del mismo tamaño que los demás y se distingue por el fondo `ACCENT`. Los glifos los dibuja
`player_icon(nombre, tamaño, color)` con PIL —supermuestreo 8x, LANCZOS, variante clara y oscura,
cacheados—, igual que el resto de glifos del proyecto ([11 §5](11-playbooks.md)).

**La misma clase sirve a las dos barras**: un widget no cambia de padre, así que la barra fija y la
flotante son **dos instancias** que pintan el mismo `PlaybackState` con `refresh(state)`. La flotante
(`floating=True`) mide 64 px y lleva la píldora «Esc».

**El volumen** es un icono —clic = silenciar— que al pasar el ratón abre un deslizador **vertical**
de 160 px con el porcentaje encima, en su propio `Toplevel` (`_VolumePopup`).

**Pantalla completa**, en tres actores:

1. La ficha (`__set_player_fullscreen`) esconde la columna de información y estira el reproductor.
2. El hub (`enter_player_fullscreen`) quita el marco y ocupa **el monitor donde está la ventana**,
   sin `-fullscreen`, y sin perder el botón de la barra de tareas ni quedarse «siempre encima»
   ([trampa 28](10-invariantes-y-trampas.md)): tapada o minimizada, se vuelve a ella como a
   cualquier ventana.
3. `VideoPlayer.set_fullscreen(True)` quita la barra fija y crea la **flotante**: un `Toplevel` sin
   marco y `-topmost` pegado al borde inferior. Aparece al mover el ratón y **se oculta a los 5 s**
   junto con el cursor, salvo si el puntero está encima, hay una tarjeta o el volumen está abierto.
   Los atajos van con `bind_all` solo mientras dura: `Esc` sale, **Espacio** pausa o reanuda y
   **← / →** saltan 10 s (`SEEK_STEP`, lo mismo que −10 y +10). **Un clic sobre el vídeo** pausa o
   reanuda, salvo si hay una tarjeta. Los tres gestos enseñan la barra un momento
   ([trampa 27](10-invariantes-y-trampas.md)). Las tres guardas de una ventana flotante están en la
   [trampa 29](10-invariantes-y-trampas.md).

**La tarjeta de fin a pantalla completa** sale centrada y **saca la barra** —es la salida del
aviso—, que no se oculta mientras la tarjeta esté. `Esc` sale y la tarjeta **vuelve al recuadro
acoplado**, sin moverla a mano: es el mismo frame.

### Lo que no se pudo hacer como estaba dibujado

- **Esquinas rectas** en el vídeo y en la barra. La superficie es una ventana nativa y no se
  redondea, y una barra con radio abajo y recta arriba no existe en CustomTkinter.
- **Botones de 40 × 38**, no 38 × 38: un `CTkButton` de solo icono no baja de 40 de ancho, se pruebe
  el `width` o el `border_spacing` que se pruebe ([regla R10](10-invariantes-y-trampas.md)).
