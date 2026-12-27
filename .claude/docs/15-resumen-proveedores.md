# 15 — Resumen de proveedores y resolutores

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código. Salió de `.claude/CLAUDE.md` para que no se cargue en cada sesión |
| **Cubre** | `src/APIs/`, salvo lo del manga ([14](14-manga.md)) |

Es el **resumen** de la capa; el detalle está en los documentos que enlaza. Lo general —protocolo, manga, concurrencia,
convenciones— sigue en [`.claude/CLAUDE.md`](../CLAUDE.md).

---

## 1. Capa de proveedores (`src/APIs/`) — la abstracción central

El código de la GUI **nunca** habla con un sitio concreto. Todo pasa por estas piezas:

| Fichero | Rol |
|---|---|
| `APIs/common/models.py` | **Única fuente de verdad** de los tipos de dominio: `AnimeInfo`, `EpisodeInfo`, `ServerInfo`, `ProviderInfo`, `RelatedAnime` (dataclasses) y `AnimeProviderId`, `AnimeGenreFilter`, `AnimeOrderFilter`, `AnimeFormat`, `AnimeRelationType` y, comunes con el manga, `MediaType` y `PublicationStatus` (enums). Ningún proveedor redefine estos tipos. |
| `APIs/common/animeProviderMgr.py` | `AnimeProvider` (ABC con el contrato) + `AnimeProviderManager` (registro, selección y *fallback*). |
| `APIs/common/provider_base.py` | `ProviderBase` y `ProviderRegistry`: identidad, registro y parecido de títulos, **comunes con el manga** (0.6.0). |
| `APIs/anime/<sitio>/` | Las implementaciones: `animeav1`, `jkanime` y `animeflv`. |

**Contrato de `AnimeProvider`** — cinco métodos abstractos: `get_recent_animes`, `get_anime_info`,
`search_animes_by_query`, `search_animes_by_genres_and_order`, `get_anime_episode_servers`. Toda subclase concreta debe
definir `PROVIDER_ID`, `PROVIDER_NAME`, **`PROVIDER_SHORT_NAME`** (siglas, desde la 0.5.0) y `BASE_URL`;
`__init_subclass__` lanza `NotImplementedError` al importar si falta alguno **o si `PROVIDER_ID` no es un miembro de
`AnimeProviderId`** ([trampa 8](10-invariantes-y-trampas.md)). Las búsquedas devuelven siempre
`Tuple[List[AnimeInfo], int]` (resultados, última página). `provider_info()` ya viene implementado: construye un
`ProviderInfo` desde esos cuatro atributos, y es lo que puebla el desplegable de la sidebar.

**Relaciones y formato** (0.5.0). La ficha de AnimeAV1 y JKAnime trae `AnimeInfo.format` y
`AnimeInfo.related` (`List[RelatedAnime]`, con `AnimeRelationType` y `AnimeFormat` en `models.py`): **`[]` = no
tiene relacionados, `None` = el proveedor no sabe** (AnimeFLV, la ficha nueva de JKAnime y todos los listados). Solo hay **cuatro** tipos
—precuela, secuela, versión alternativa y `OTHER`—, y cada proveedor traduce el resto; «Historia principal» y
«Predecesor» **no** son precuelas ([`docs/05 §3`](05-proveedores-y-scraping.md)). 🔴 **No se persisten**. Tres
métodos **no abstractos**: `get_anime_relations()` (por defecto, `get_anime_info`; JKAnime lo sobrescribe sin el
POST de episodios), `genre_filters()` (sin red, de vuelta al catálogo común; gancho `_genre_from_slug`) y `can_combine()`
(sin red: si sabe buscar por esos géneros a la vez; por defecto, solo de uno en uno). El wrapper
del manager `get_anime_relations(anime_id, provider_id)` es **siempre `strict=True`**. Detalle en
[`docs/05 §1, §3 y §3b`](05-proveedores-y-scraping.md) y [`docs/04 §1c`](04-modelo-de-datos.md).

⚠️ **`PROVIDER_ID` es un enum desde el 2026-08-16**, no una cadena: su `value` es lo que se persiste en
`ANIMES.provider_id` y en `USER_SETTINGS`, así que **elegirlo es una decisión permanente**. Añadir un proveedor
empieza por añadir su miembro a `AnimeProviderId` ([`docs/11 §3`](11-playbooks.md)).

Si un sitio usa slugs de género distintos a `AnimeGenreFilter`, **el proveedor los traduce internamente**: quien llama
siempre pasa el enum común.

**`AnimeProviderManager`** expone, para los cinco métodos abstractos, wrappers con la misma firma más `provider_id=` y `strict=`.
`call_with_fallback()` prueba el proveedor pedido (o el por defecto) y, si lanza excepción **o devuelve resultado
vacío**, va probando el resto en orden de registro. `strict=True` desactiva el fallback. Nunca propaga excepciones: los
wrappers devuelven `[]`, `None` o `([], 1)`.

Registro actual (en `MainWindow.__init__`): **AnimeAV1 es el proveedor por defecto**. El **orden de
registro es el orden del fallback**, y desde el 2026-08-06 hay tres:

```python
self.anime_provider_mgr.register(AnimeAV1Singleton(), default=True)
self.anime_provider_mgr.register(JKAnimeSingleton())    # 2026-08-06
self.anime_provider_mgr.register(AnimeFLVSingleton())
```

**JKAnime va en medio a propósito**: hasta entonces el fallback tenía una sola parada y estaba en
desuso, así que en la práctica no existía.

Ese predeterminado **lo puede cambiar el usuario**, y desde el 2026-08-06 son **dos gestos distintos**
en la sidebar:

- **el desplegable** cambia el proveedor **solo para esta sesión** — no escribe en BD, y conserva el
  **fallback**;
- **el pin** que hay a su lado fija (o desfija) el seleccionado como predeterminado en `DB_user.db`.
  `MainWindow.__init__` lo aplica con `set_default()` antes de la primera petición. Azul = lo que usas
  es tu predeterminado (en el manga, su acento); gris = desviación temporal.

La ficha de detalle **ya no permite cambiar de proveedor**: muestra quién sirvió realmente esos datos
—lo que hace visible el fallback— y, si el anime está guardado, **de quién es tu fila**.

**Desde el 2026-08-16 cada fila de `ANIMES` recuerda su proveedor** (`provider_id`), y eso cambia cómo se
abre un anime guardado. `MainWindow.provider_for_saved_anime()` aplica este orden:

1. **la selección del desplegable**, si difiere de la referencia (pin, o predeterminado del registro) —
   desviarse es deliberado y manda;
2. **el `provider_id` de la fila**;
3. la referencia.

El caso 1 obliga a **re-localizar el anime por título** en el proveedor elegido, porque el slug guardado es de
otro sitio: ahí es donde vuelve a usarse `resolve_anime_in_provider()`. Y cuando lo que ves no lo sirve el
proveedor de tu fila, la ficha lo marca con **⚠ en ámbar** y ofrece **«Actualizar a X»**, que reapunta la fila
conservando los episodios vistos. Detalle y decisiones: [`docs/13 §8 y §14`](13-selector-de-proveedor.md).

**Añadir un proveedor nuevo**: heredar de `AnimeProvider` en `APIs/anime/<sitio>/`, implementar los 5 métodos devolviendo
tipos de `APIs.common.models`, crear su `...Singleton` y registrarlo en `MainWindow`. El recorrido completo, con el
caso real de JKAnime, en [`docs/11 §3`](11-playbooks.md).

**Cómo se parsea cada sitio** — no hay una sola respuesta, y equivocarse cuesta horas mirando el DOM que no es:

| Proveedor | Técnica |
|---|---|
| AnimeFLV | selectores CSS clásicos |
| **AnimeAV1** | **SvelteKit**: `animeav1.py` extrae con regex el payload de hidratación del `<script>` que contiene `kit.start(app, element, {`, y el DOM es solo el *fallback*, salvo para el póster y los géneros, que salen siempre de él |
| **JKAnime** | **las dos a la vez**, según la superficie: CSS en portada, búsqueda y ficha; **payload JS incrustado** en el directorio; **JSON con CSRF** en los episodios |

Si AnimeAV1 empieza a devolver campos vacíos, el sospechoso es ese payload, no los selectores. En JKAnime la regla
depende de qué falle: ver la tabla de [`docs/05 §3b`](05-proveedores-y-scraping.md).

⚠️ Tres de las trampas propias de JKAnime, con síntoma silencioso: el `<img>` de la portada lleva **dos** imágenes
(`data-animepic` es el póster; `src`, un fotograma), las rejillas vacías del directorio **no** significan que haga
falta renderizar JS, y el *slug* y el **id numérico interno** no son intercambiables. Están, con las demás, en
[`docs/05 §3b`](05-proveedores-y-scraping.md).

## 1b. Capa de resolución (`src/APIs/resolvers/`) — de la URL del servidor al vídeo *(2026-09-24)*

`ServerInfo.url` es la URL del **reproductor incrustado** (*embed*) de un **hoster** (zilla, MP4Upload,
playmudos…), no la del vídeo. Pasar de una a otra es **resolver**, y lo hace esta capa:

| Pieza | Qué es |
|---|---|
| `MediaSource(url, headers, kind, expires_at)` (`base.py`) | El medio ya resuelto. `headers` van en **cada** petición del medio, segmentos HLS incluidos; `kind` es `"hls"` o `"mp4"`; `expires_at`, un *epoch* o `None` si la URL **no lo declara** (que no es «no caduca») |
| `Resolver` (`base.py`) | ABC: `matches(url)` **sin red** y `resolve(url)`, que **nunca lanza** y devuelve `None` |
| `registry.has_resolver(url)` / `registry.resolve(url)` | El único punto de entrada. **Sin caché a propósito** |
| `zilla.py`, `jkplayer.py`, `mp4upload.py` | Los tres resolutores: «HLS» de AnimeAV1 (sintáctico, sin red), «Desu»/«Magi»/«Desuka» de JKAnime y MP4Upload |

🔴 **Por qué no es un sexto método de `AnimeProvider`**: un hoster no es de un proveedor —MP4Upload lo
embeben varios sitios—, así que la capa se indexa por **dominio del hoster**. El *fallback* del manager
**no interviene**: si no se resuelve, la salida es **el navegador**, no otro proveedor. Y `ServerInfo`
no cambia: se resuelve **al pulsar**, nunca al listar, porque hay URLs que caducan en ~3 h o van atadas
a la IP del cliente. La capa **solo importa stdlib, `requests` y a sí misma**; la llaman la ficha y el
reproductor, nadie más. Detalle, qué entrega cada hoster y cómo se diagnostica uno que dejó de
resolver: [`docs/05 §9`](05-proveedores-y-scraping.md).

⚠️ **Las cabeceras son de cada hoster, y lo que uno exige otro lo rechaza**: zilla da 403 en los
segmentos sin `Sec-Fetch-Site: same-origin`, MP4Upload exige **su propio** `Referer`, y `jkplayers.com`
da **410** con cualquier `Referer`. Nada de cabeceras «por si acaso»
([`docs/05 §9`](05-proveedores-y-scraping.md) y [trampa 22](10-invariantes-y-trampas.md)).

Hoy **siguen abriendo el navegador** (llevan ↗): UPNShare, Voe, Mega, YourUpload, DoodStream, Netu,
VidHide, StreamTape y Okru (deuda **B14**). Añadir uno: [`docs/11 §9`](11-playbooks.md).
