# 14 — Manga

| | |
|---|---|
| **Qué cubre** | Todo lo propio del manga. Hoy, la capa de proveedores (§1) y el motor del lector (§2): **la interfaz no los usa todavía** y la aplicación no carga ninguno de estos módulos |
| **Última revisión** | 2026-12-23: §1 y §2 |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

---

## 1. Proveedores

### 1.1 · Las piezas

| Módulo | Qué es |
|---|---|
| `APIs/common/provider_base.py` | `ProviderBase` y `ProviderRegistry`: identidad, registro, orden y comparación de títulos. **Común con el anime** |
| `APIs/common/manga_models.py` | Los tipos: `MangaInfo`, `ChapterInfo`, `SearchPage`, `ChapterPages`, `MangaGenre`… `[]` es «no tiene» y `None`, «no lo sé» |
| `APIs/common/manga_rules.py` | Reglas puras: qué capítulo es cuál, qué obra es cuál y si ha acabado |
| `APIs/common/manga_provider_mgr.py` | El contrato `MangaProvider` y `MangaProviderManager.ask()` |
| `utils/site_client.py` | `SiteClient`: turno, espacio entre peticiones, `timeout` y fallos con nombre |
| `APIs/manga/leercapitulo/`, `APIs/manga/manhwaweb/` | Los dos proveedores |

**No hay *fallback***, al revés que en el anime. Una obra se busca en todos los sitios y se junta, así que `ask()` pregunta a uno y devuelve un `Answer`:

| `Outcome` | Cuándo |
|---|---|
| `OK` · `EMPTY` | Contestó: hay, o no hay. Un 404 y una obra para adultos son `EMPTY`, con su `detail` |
| `FAILED` | Sin red, error del servidor, o una respuesta que no se entiende |
| `BLOCKED` | 403, 429, reto o veto. **El sitio queda en pausa 30 minutos**: nadie lo vuelve a tocar |
| `UNSUPPORTED` | No sabe hacerlo: ese género, esa combinación, ese orden |
| `UNKNOWN_PROVIDER` | No está registrado. No pregunta a otro ([trampa 10](10-invariantes-y-trampas.md)) |

### 1.2 · Reglas de todo proveedor

1. 🔴 **Falla lanzando.** `[]` solo significa que el sitio contestó y no hay. Si el HTML no tiene la forma esperada, `SiteError("parse", …)`: es lo que evita la [trampa 9](10-invariantes-y-trampas.md).
2. 🔴 **Quita lo que es para adultos**, en listados y en ficha. 🔴 **Solo cuenta lo que el sitio marca como +18** (decisión del usuario, 2026-12-23): un género de `ADULT_GENRES` o un «+18» en el título. `mature`, `smut` o `ecchi` no cuentan.
3. 🔴 **Solo capítulos en español.**
4. Sin red al importar ni al construirse. Toda petición pasa por su `SiteClient`.
5. Cabeceras: las de ese sitio y ninguna más ([05 §9](05-proveedores-y-scraping.md)).
6. Traduce sus géneros a `MangaGenre`. Un género entra en el catálogo si al menos dos sitios saben filtrar por él.
7. Una clase intermedia tiene que listar `ABC` entre sus bases ([trampa 8](10-invariantes-y-trampas.md)).

### 1.3 · Los dos sitios

✅ Los dos, recorridos de punta a punta el 2026-12-23.

| | **LeerCapitulo** | **ManhwaWeb** |
|---|---|---|
| Id (lo que se guardará) | `leercapitulo` | `manhwaweb` |
| Técnica | HTML con clases `lc-*` | API JSON, `api.manhwaweb.com` |
| Id de obra | `código/slug` 🔴 ya cambiaron una vez | `real_id` |
| Id de capítulo | el número | `<real_id>-<número>_<versión>` |
| Portada | 90 obras, sin página 2, con antigüedad («2 weeks») en vez de fecha | 35 capítulos sueltos, que se agrupan; sin página 2 |
| Búsqueda | `/manga/?q=`, de 30 en 30. Devuelve ruido | `/manhwa/library?buscar=`, páginas desde 0 |
| Géneros | un género **más** un tema **más** una demografía. Dos géneros, no | varios, unidos con `a`: cumplen **todos**. Una demografía |
| Orden | A-Z | A-Z y popularidad |
| Ficha con todos sus capítulos | **1** petición | **1** |
| Páginas de un capítulo | **1** (2 si no lo tiene: redirige) | **1** (404 si no lo tiene) |
| Tomo, título de capítulo, ids externos | no | no |
| Grupo | no | casi solo en lo reciente |
| Fechas | reales solo en lo nuevo; lo demás es una carga masiva | igual |
| `Referer` en las imágenes | da igual | 🔴 obligatorio, también en las carátulas |
| Carátulas | 200 × 300 | hasta 579 × 900 |

✅ **Se completan**: en One Piece, Kusuriya no Hitorigoto, Frieren y Berserk, a LeerCapitulo le faltan capítulos y ManhwaWeb los tiene. Juntos no queda ningún hueco.

### 1.4 · Obras para adultos en LeerCapitulo

🔴 **Las tarjetas de sus listados no dicen si una obra es para adultos**: solo se sabe en su ficha. Preguntar por cada una serían 90 peticiones, así que `prepare()` recorre sus catálogos de adultos y guarda los ids.

- ✅ 369 obras en 15 peticiones (unos 18 s con 1 s entre ellas): `adult`, `hentai`, `lolicon` y `shotacon`. Vale 7 días.
- El primer listado espera a tenerla. Una vieja se sigue usando hasta que alguien llame a `prepare()`.
- `export_state()` y `restore_state()` sirven para conservarla entre sesiones. Sin eso, son 15 peticiones por sesión.
- Si sale vacía, **falla**: es preferible quedarse sin portada a enseñarlas.
- `mature` y `smut` no cuentan: el primero lo llevan Berserk y 20th Century Boys; el segundo, romances corrientes.
- Lo que el sitio no marca **se enseña**, aunque el título haga sospechar. Es a propósito.

### 1.5 · Reglas de identidad

| Función | Qué decide |
|---|---|
| `chapter_key()` | `"010"` → `10`, `"T2 cap. 1"` → `t2:1`, `"5.20"` → `5.20`, sin número → `x:…` |
| `counted_numbers()` | Lo que cuenta para el progreso: enteros desde el 1. El N vale aunque solo exista como N.5 |
| `same_work()` | `SAME`, `DOUBTFUL` u `OTHER`. Umbral de 0,97: con 0,9 entraban parodias. Lo dudoso nunca se junta solo |
| `merge_chapters()` | Una fila por capítulo. La primera versión es la del sitio de la ficha; las demás, el respaldo |
| `publication_verdict()` | Acabada, con dos votos y ninguno en contra. Un número mayor la reabre |

🔴 **Dos obras que comparten el título en japonés no son la misma**: *Jujutsu Kaisen Módulo* lleva también el de *Jujutsu Kaisen*. Por eso, si solo coincide ese, es `DOUBTFUL`.

🔴 **`title_similarity()` no vale entre un anime y su manga**: da 0 a cualquier segunda temporada ([regla R19](10-invariantes-y-trampas.md)).

⚠️ Al reabrir una obra solo valen los votos **posteriores a ese día** (`Verdict.reopened_at`): los sitios tardan en enterarse de que ha seguido.

### 1.6 · Trampas de estos sitios

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| LeerCapitulo contesta 200 a un capítulo que no tiene | Página sin imágenes: es la ficha, tras una redirección | `urls` vacío = `EMPTY`, no un fallo |
| Un capítulo puede venir en tiras pegadas | «Página» enseñaría media obra encogida | Mirar la forma de las imágenes, no el sitio |
| El script `challenge-platform/scripts/jsd` está en **todas** las páginas de LeerCapitulo | Buscar esa palabra para detectar un reto da por bloqueado un sitio sano | `SiteClient` mira la cabecera `cf-mitigated` y el `<title>` |
| LeerCapitulo repite obras en otro idioma | «One Piece (Català)» | Se quitan por el título |
| 🔴 Un anuncio de LeerCapitulo imita un «No soy un robot» | Sale al abrir el capítulo en un navegador, encima de la página | ⚠️ No es del sitio: el HTML trae las páginas y no lo menciona. A la aplicación no le afecta; a quien abra el navegador, sí |
| En ManhwaWeb, el enlace de un capítulo puede llevar otro id que la obra | *Solo Leveling*: `comic-el-chetado_…` | Se pide con el id de la obra, que contesta igual |
| ManhwaWeb tiene fichas sin capítulos | *Nana* | `chapters == []`: está, pero no se puede leer |
| ManhwaWeb mezcla novelas | Salen en la búsqueda con `_tipo` «novela» | Se quitan |
| ManhwaWeb disfraza títulos | «Solo L3vel1ng», «Torre de Di0s» | Los alternativos llevan el bueno, pero solo en la ficha |

### 1.7 · Si un sitio deja de funcionar

1. Mirar la consola: `[leercapitulo] Fallo en 'get_manga_info': …`. «No contesta» es la red; «no tiene la forma esperada» o «algo que no se entiende», un cambio en su web; «rechaza la petición», un veto: **no insistir**.
2. **Si ha cambiado de dominio**, está en un solo punto: `BASE_URL` (y `API_URL` en ManhwaWeb). LeerCapitulo lo ha hecho tres veces.
3. Si ha cambiado de forma, comparar una página de hoy con lo que busca su módulo.
4. 🔴 **Si pone un reto, se retira.** No se resuelve ni se suplanta a un navegador.

---

## 2. El lector

### 2.1 · Las dos piezas

| Módulo | Qué es |
|---|---|
| `gui/components/page_pipeline.py` | `PagePipeline`: baja las páginas, las decodifica y las entrega en mosaicos. **Sin `tkinter`** |
| `gui/components/manga_reader.py` | `MangaReader`: el lienzo, los tres modos, la rueda, las teclas y los avisos |

Ninguna sabe de sitios, de base de datos ni de fichas. `MangaReader` es a quien lo componga lo que `VideoPlayer` es a la ficha: enseña y avisa, no decide.

🔴 **Todo es una escena de rectángulos en píxeles de pantalla**, y solo existen los mosaicos cercanos a lo que se ve. Un `CTkImage` por página costaba 1 266 MB con 12 tiras.

```
want(mosaicos, páginas) ─► 3 hilos bajan a disco ─► 2 hilos decodifican y cortan ─► cola de 3 ─► take(): uno por vuelta del bucle de Tk
```

- **Lo que se quiere se sustituye entero** en cada movimiento: tras un salto no queda trabajo viejo.
- **El sitio es (página, fracción)**, nunca píxeles. Hasta que la página pedida se ve, manda la pedida (`__pinned`): con los altos supuestos, el lienzo puede ser más corto y recortarla.
- El bucle espera 1 ms con mosaicos por pintar, 8 con trabajo en marcha y 50 sin nada que hacer.
- Los bytes van a `%TEMP%\MiBiblioteca\lector\<pid>\<n>`; los borra el último hilo al cerrar. `remove_stale_caches()` limpia los de procesos muertos y **nadie la llama todavía**: lo hará el modo manga al entrar.

### 2.2 · Los modos

- **Tira** (`STRIP`), de fábrica: ancho de 420 a 1080, 660 al empezar. **Página** (`PAGED`) y **doble** (`DOUBLE`): ajuste al alto, al ancho u original, y zoom de 0,6 a 2,4.
- 🔴 **Se avanza con la flecha derecha en los tres modos**, pero en doble **la primera página de la pareja va a la derecha** y la siguiente a su izquierda, como en un tomo (usuario, 2026-12-23, al leer un capítulo).
- `build_spreads()` reparte la doble: la portada y las apaisadas van solas. `set_shifted()` corre las parejas una página.
- 🔴 **Un dibujo partido en dos páginas se enseña unido**: manda sobre el emparejamiento, para que sus dos mitades caigan siempre en el mismo pliego. `edges_match()` compara el borde izquierdo de una página con el derecho de la siguiente: parecido ≥ 0,55
  **y** contraste ≥ 30 en los dos bordes. ✅ 138 parejas de 9 capítulos: 8 de 8 partidas y ninguna de las otras 130. ⚠️ **Solo una venía partida del sitio** (One Piece 1199, 2-3); las otras siete son páginas apaisadas reales cortadas
  por la mitad. Sin el contraste, dos márgenes casi blancos dan 0,85.
- 🔴 **Tiras pegadas**: si la mediana de alto/ancho pasa de 2, `is_strips()` es `True`, solo se lee en tira y el avance se cuenta con `progress()`, no por páginas.

### 2.3 · Avisos

| Aviso | Cuándo |
|---|---|
| `on_ready()` | Lo pedido ya se ve. Antes no hay que guardar el sitio |
| `on_page(position)` | Cambia la página que se lee. Para el rótulo, `current_pages()`: `position()` es lo que hay en el borde de arriba, que es lo que se guarda |
| `on_end(summary)` | Se **llega** al final, una vez por capítulo. `summary.seen` son las páginas vistas medio segundo o más: distingue leer de saltar |
| `on_past_end()` | Se intenta **seguir** más allá del final. En tira, con la rueda hacen falta tres muescas |
| `on_start()` | Se intenta ir antes de la primera |
| `on_error(motivo)` | No se ve nada: fallan las dos primeras, o pasan 30 s. El lector **ya ha dejado de pedir** |
| `on_tap()` | Clic en el centro; en tira, en cualquier sitio |
| `on_layout()` | Ha cambiado el modo, el tamaño o la forma de las páginas |

### 2.4 · Descargas y fallos

- **Se baja lo que se ve, lo que se está preparando y tres páginas más**, no el capítulo entero.
- Las cabeceras son las de `ChapterPages` y ninguna más.
- Una página tiene **30 s** en total. Solo se repite lo que no llega o da un 5xx, hasta tres veces. Un 404, un 403 o algo que no es una imagen no se repite.
- Ante un 401, 403, 404, 410 o 429 llama a `renew()` si existe, como mucho una vez por página y una por minuto.
- Tras **tres rechazos seguidos** deja de pedir por su cuenta. «Reintentar» pide esa página y solo esa.
- `report()` va en un hilo aparte. El plazo de 3 s lo pone quien dé esa función.

### 2.5 · Hilos

| Hilo | Cuántos | Vuelve a Tk |
|---|---|---|
| `lector` · descarga | 3 por capítulo abierto | No llama a Tk: deja el resultado y el bucle lo recoge |
| `lector` · decodifica | 2 por capítulo abierto | Igual |
| Avisos al sitio | 1, solo si `ChapterPages.report` existe | No |

🔴 **Las `PhotoImage` se crean y se sueltan en el hilo de Tk.** `close()` las suelta a mano: si lo hiciera el recolector desde un hilo del canal, `__del__` llamaría a Tk desde fuera ([regla R20](10-invariantes-y-trampas.md), la misma familia).

### 2.6 · Medidas

✅ 2026-12-23, con el componente real, limitado a 4 núcleos y las páginas por HTTP local. «Tiras» son 80 de 800 × 4 000-12 000; «tomo», 45 páginas de 1400 × 2000.

| Medida | Objetivo | 100 % | 125 % |
|---|---|---|---|
| Paso a 6 pantallas/s, p95 (máx) | ≤ 16 ms | 6,0 (8,3) | 6,2 (15,0) |
| Mayor hueco del bucle | ≤ 50 ms | 25 | 25 |
| Huecos a la vista a esa velocidad | 0 | 0 de 763 | 0 de 752 |
| Primera página, bajándola | ≤ 150 ms | 121 | 113 |
| Página vecina, p95 | ≤ 50 ms | 6,9 | 8,8 (doble) |
| Memoria, pico | ≤ 130 MB | +107 | +116 · doble, +86 |
| Tras cerrar | ≤ +15 MB | +3 | +3 |
| 20 capítulos seguidos | no crece | — | +3 MB siempre; mismos objetos de Tk, 0 hilos |
| Nitidez: diferencia con el original reducido | — | 0,00-0,03 de 255 | 0,00 de 255 |

Al abrir un capítulo de 45 páginas y cerrarlo en la segunda se bajan 7-10.

⚠️ Un solo equipo; el 125 % es el factor de CustomTkinter, no un Windows a ese escalado; y fuera de la aplicación, que ya ocupa 108-131 MB.

### 2.7 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| `draft()` reduce el JPEG casi al tamaño final | Al 100 % el dibujo sale algo blando; al 125 %, perfecto | `DRAFT_MARGIN`: solo si sobra 1,5 veces |
| Un WebP grande con `load()` retiene dos lienzos y los bytes | +149 MB de pico en una tira de 800 × 12 000 | `__decode_webp()`, con atributos privados de Pillow. **Repasarlo al subir de versión** |
| Una imagen abierta guarda otra copia de sus píxeles | La página ocupa el doble | `image._new(image.im)` |
| Un mosaico entregado sigue en la lista de lo pedido | El otro hilo lo decodifica otra vez | `take()` lo quita |
| Un `<MouseWheel>` que sigue su camino | Movería también la ficha de debajo: `CTkScrollableFrame` lo ata a toda la aplicación | Los manejadores del lienzo devuelven `"break"` |
| `os.kill(pid, 0)` en Windows **mata** el proceso | — | Para saber si vive, `OpenProcess` |

### 2.8 · Probarlo sin la aplicación

`.claude/plan-manga/arnes/lector.py`: `leer` abre un capítulo real; `recorrido`, `veinte` y `paginar` miden; `conservar`, `fallos`, `canal`, `pliegos`, `tiras` y `nitidez` comprueban, contra un servidor local que falla a propósito.
