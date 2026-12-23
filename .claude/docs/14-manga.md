# 14 — Manga

| | |
|---|---|
| **Qué cubre** | Todo lo propio del manga. Hoy, solo la capa de proveedores: **la interfaz no la usa todavía** y la aplicación no carga ninguno de estos módulos |
| **Última revisión** | 2026-12-23: se crea, con §1 |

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
