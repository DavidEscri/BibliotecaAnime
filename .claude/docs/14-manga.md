# 14 — Manga

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código |
| **Cubre** | `APIs/manga/`, `APIs/metadata/`, los `manga_*` de `APIs/common/`, `dataPersistence/` (los cuatro de manga), `gui/manga/` y sus componentes, `utils/site_client.py` y `utils/covers.py` |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

El manga es la aplicación de siempre con otra fuente de datos: comparte la barra, «Inicio», cinco de las otras seis vistas y las piezas de
la ficha ([01 I13](01-arquitectura.md)). Aquí está **solo lo que es suyo**.

| Si quieres… | Ve a |
|---|---|
| Añadir un sitio | §1.2 y §1.10 |
| Saber por qué un sitio ha dejado de funcionar | §1.7, y sus rarezas en §1.6 |
| Saber por qué una obra no sale, o por qué sale | §1.4 y §1.11 |
| Saber por qué un capítulo no abre | §2b.6; si es por las páginas, §2.4 |
| Tocar el lector | §2 (el motor) y §2b (dentro de la aplicación) |
| Tocar la biblioteca o el progreso | §3 |
| Una vista, la portada o «Buscar» | §4 |
| La ficha o la lista de capítulos | §5 |
| Pasar del anime al manga y al revés | §6 |
| «Inicio», o el arranque de la aplicación | §7 |

**Palabras**: una *obra* es un manga de la biblioteca, con su número nuestro; un *vínculo*, esa obra en un sitio; la *clave*
de un capítulo es su número normalizado (§1.5); una *tira*, un capítulo que se lee hacia abajo.

🔴 **Dos bibliotecas que no se tocan desde un script**: la de anime y `DB_Mangas.db`.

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
| `APIs/manga/<sitio>/` | Los seis proveedores, en su orden de preferencia: `leercapitulo`, `manhwaweb`, `heavenmanga`, `mangadex`, `inmanga` y `animebbg` |
| `utils/threads.py` | `start_thread()`, y el recolector de basura solo en el hilo de Tk, para que no se congelen los dos (§1.9) |

**No hay *fallback***, al revés que en el anime. Una obra se busca en todos los sitios y se junta, así que `ask()` pregunta a uno y devuelve un `Answer`:

| `Outcome` | Cuándo |
|---|---|
| `OK` · `EMPTY` | Contestó: hay, o no hay. Un 404, una obra para adultos y una novela son `EMPTY`, con su `detail` |
| `FAILED` | Sin red, error del servidor, o una respuesta que no se entiende |
| `BLOCKED` | 403, 429, reto o veto. **El sitio queda en pausa 30 minutos**: nadie lo vuelve a tocar |
| `UNSUPPORTED` | No sabe hacerlo: ese género, esa combinación, ese orden |
| `UNKNOWN_PROVIDER` | No está registrado. No pregunta a otro ([trampa 10](10-invariantes-y-trampas.md)) |

### 1.2 · Reglas de todo proveedor

1. 🔴 **Falla lanzando.** `[]` solo significa que el sitio contestó y no hay. Si el HTML no tiene la forma esperada, `SiteError("parse", …)`: es lo que evita la [trampa 9](10-invariantes-y-trampas.md).
2. 🔴 **Quita lo que es para adultos**, en listados y en ficha, salvo que `includes_adults` diga lo contrario: entonces lo da marcado con `is_adult` (§1.12). 🔴 **Solo cuenta lo que el sitio marca como +18** (decisión del usuario, 2026-12-23): un género de `ADULT_GENRES` o un «+18» en el título. `mature`, `smut` o `ecchi` no cuentan **por sí solos**: si además lo dice AniList, la aplicación la aparta de los listados (§1.11).
3. 🔴 **Solo capítulos en español.**
4. Sin red al importar ni al construirse. Toda petición pasa por su `SiteClient`.
5. Cabeceras: las de ese sitio y ninguna más ([05 §9](05-proveedores-y-scraping.md)).
6. Traduce sus géneros a `MangaGenre`. Un género entra en el catálogo si al menos dos sitios saben filtrar por él. `can_combine()` dice, sin red, si sabe buscar por varios a la vez.
7. Lo que el sitio tiene y la aplicación no enseña lanza `NotShownError` (`AdultContentError` es una de ellas); el texto sigue al nombre del sitio.
8. Una clase intermedia tiene que listar `ABC` entre sus bases ([trampa 8](10-invariantes-y-trampas.md)).

### 1.3 · Los seis sitios

✅ Todos, recorridos de punta a punta: los dos primeros, el 2026-12-23; los demás, el 2026-12-24. Ese día, también **desde el `.exe`**, con un capítulo leído en cada uno.

| | **LeerCapitulo** | **ManhwaWeb** | **HeavenManga** | **MangaDex** | **InManga** | **AnimeBBG** |
|---|---|---|---|---|---|---|
| Id (lo que se guarda) | `leercapitulo` | `manhwaweb` | `heavenmanga` | `mangadex` | `inmanga` | `animebbg` |
| Técnica | HTML, clases `lc-*` | API JSON | HTML; capítulos, JSON | API JSON pública | HTML; capítulos, JSON dentro de otro | HTML (XenForo) |
| Id de obra | `código/slug` 🔴 ya cambiaron | `real_id` | *slug* | UUID | UUID | `slug.número` |
| Id de capítulo | el número | `<real_id>-<n>_<v>` | número interno | UUID | UUID en minúsculas | número |
| Portada | 90 obras, con antigüedad | 35 capítulos | **no**: sin fechas ni carátulas | 100 capítulos, unas 50 obras: **2** peticiones | **no**: parada desde 2025 | 9 obras, con hora |
| Géneros | uno, un tema y una demografía | varios, todos a la vez | **no**: sus listados no dicen qué es para adultos | varios y una demografía | **no**: su filtro no filtra | uno |
| Tipo (`FORMATS`) | `type` | `tipo` | **no** | `originalLanguage[]`: no tiene tipos | **no** | `origins[]` |
| Orden | A-Z | A-Z, popularidad | — | A-Z, popularidad, reciente | — | A-Z, popularidad |
| Ficha y capítulos | **1** | **1** | 1 + 1 (hasta 12 s) | 1 + 1 cada 500 | 1 + 1 | 1 cada 100 |
| Grupo | no | a veces | sí | sí | no | casi nunca |
| Autores · ids externos | sí · no | sí · no | no · no | sí · **sí** | no · no | sí · no |
| Estado declarado | sí | sí | 🔴 «Ongoing» en todas | sí | 🔴 sin actualizar | sí |
| Fechas reales | no | no | no | **sí** | no | no |
| Cabeceras de imagen | da igual | 🔴 `Referer` | sin `Referer`: son servidores ajenos | `User-Agent` propio | `Referer` | `Referer` |
| Además | — | — | varias versiones por capítulo | tomo, relacionados, calidad reducida | — | tamaño de cada página, sin bajarla |

**Para qué está cada uno**: los dos primeros tienen casi todo; HeavenManga tapa huecos; MangaDex pone identidad, tomos y relacionados; InManga y AnimeBBG, cobertura. ✅ Juntos completan las 20 obras de la prueba **salvo Kingdom, del 679 al 711**: HeavenManga los anuncia, pero sus imágenes ya no existen.

### 1.4 · Obras para adultos en LeerCapitulo

🔴 **Las tarjetas de sus listados no dicen si una obra es para adultos**: solo se sabe en su ficha. Preguntar por cada una serían 90 peticiones, así que `prepare()` recorre sus catálogos de adultos y guarda los ids.

- ✅ 369 obras en 15 peticiones (unos 18 s con 1 s entre ellas): `adult`, `hentai`, `lolicon` y `shotacon`. Vale 7 días.
- El primer listado espera a tenerla. Una vieja se sigue usando mientras `keep_up()` la renueva.
- `export_state()` y `restore_state()` la conservan entre sesiones, en `PROVIDER_STATE` (§3.2).
- Si sale vacía, **falla**: es preferible quedarse sin portada a enseñarlas.
- **Dos métodos**: `prepare()` pide lo imprescindible antes de pintar, y `keep_up()`, lo que puede llegar después o se ha quedado viejo, por partes. `is_ready()` dice si falta lo primero.
- `keep_up()` pide además, detrás de la portada y también con lo +18 oculto, qué no se enseña nunca: así, enseñarlo solo cuesta volver a pedir la portada.
- **Si se enseña lo que es para adultos, lo imprescindible es otra cosa**: solo qué no se puede ver nunca. ✅ Son 6 peticiones y unos 6 s: los dos géneros, y `adult` y `hentai` cruzados con los dos temas, que el sitio sabe filtrar a la vez. Da las mismas 33 obras que recorrer los catálogos enteros (31 peticiones, 35 s). Cuáles de las demás son +18 solo hace falta para marcarlas, y llega con la portada ya pintada.
- `mature` y `smut` no cuentan: el primero lo llevan Berserk y 20th Century Boys; el segundo, romances corrientes.
- Lo que el sitio no marca **se enseña**, aunque el título haga sospechar, salvo lo que averigüe §1.11.
- 🔴 **`loli` no está en `ADULT_GENRES`, y no hay que añadirlo sin más.** ✅ En LeerCapitulo es un **tema** con 258 obras, y lo llevan *A Certain Magical Index*, *Bakemonogatari* o *Darwin's Game*: sus fichas dejarían de abrirse. *Immoral Guild* lo lleva junto a `adult`, y con eso ya se quita.

En los demás: ManhwaWeb y AnimeBBG los apartan ellos; HeavenManga lo dice en la búsqueda y en la ficha, con sus géneros; InManga no dice nada. 🔴 En **MangaDex** la marca es `pornographic`; `erotica` no lo es, porque la llevan obras como Berserk: se encuentran buscándolas por su nombre y **no salen en portada ni en listados**.

### 1.5 · Reglas de identidad

| Función | Qué decide |
|---|---|
| `chapter_key()` | `"010"` → `10`, `"T2 cap. 1"` → `t2:1`, `"5.20"` → `5.20`, sin número → `x:…` |
| `counted_numbers()` | Lo que cuenta para el progreso: enteros desde el 1. El N vale aunque solo exista como N.5 |
| `same_work()` | `SAME`, `DOUBTFUL` u `OTHER`. Umbral de 0,97: con 0,9 entraban parodias. Lo dudoso nunca se junta solo |
| `merge_chapters()` | Una fila por capítulo. La primera versión es la del sitio de la ficha; las demás, el respaldo |
| `publication_verdict()` | Acabada, con dos votos y ninguno en contra. Un número mayor la reabre |

🔴 **Dos obras que comparten el título en japonés no son la misma**: *Jujutsu Kaisen Módulo* lleva también el de *Jujutsu Kaisen*. Por eso, si solo coincide ese, es `DOUBTFUL`.

🔴 **Un título que mezcla alfabetos no se compara por sus letras latinas.** `normalize_title()` pierde las demás, y «ONE PIECE学園» (*One Piece Academy*) sería *One Piece*. ✅ 492 obras de cinco sitios cruzadas: 185 parejas, ninguna falsa a la vista, y 2 dudas.

🔴 **Si dos títulos solo se distinguen por sus admiraciones o interrogaciones, es `DOUBTFUL`** (`title_signs()`, 2026-12-27), salvo que coincidan los autores. ✅ De 2 301 parejas entre sitios pasa en el 2 %: casi todas son la misma, pero *100 DAYS* y *100 Days!!*, o *Bastard* y *Bastard!!*, no, y se juntaban solas: en «Buscar» y en la biblioteca, que enlazó una con la otra.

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
| ManhwaWeb pone un cartel de «SIN PORTADA» a las obras que no la tienen | *Yotsuba* lo enseñaba como si fuera su carátula | `sin_portada` en la dirección: cuenta como que no hay |
| ManhwaWeb mezcla novelas | Salen en la búsqueda con `_tipo` «novela» | Se quitan |
| 🔴 La ficha de LeerCapitulo lleva antes que la suya las carátulas de una lista de populares | Toda obra abierta sale con la carátula de otra (*Shangri-La Frontier* en Kusuriya) | `.lc-cover-lg`. Si no está, ninguna |
| LeerCapitulo sirve las páginas desde otro dominio | Un arnés que solo deja salir a los dos sitios cree que falla | Dejar salir todo lo que no sea de anime |
| ManhwaWeb disfraza títulos | «Solo L3vel1ng», «Torre de Di0s» | Los alternativos llevan el bueno, pero solo en la ficha |
| 🔴 HeavenManga mezcla novelas, y solo lo dice su ficha | *Los Diarios de la Boticaria* salía con 185 capítulos: era la novela | `NotShownError` si el tipo es «Novela» |
| HeavenManga enlaza imágenes de servidores que ya no existen | 7 de 19 capítulos, todos en tres dominios | `_DEAD_HOSTS`: contesta vacío y se pasa al siguiente sitio sin esperar |
| HeavenManga pone un aviso de edad delante de algunas fichas | Se leía «Verificación de edad» como título | El de `.post-title`. ✅ El aviso es fiable (0 de 18 corrientes, 7 de 10 marcadas), pero solo está en la ficha: no se usa. Su género «Adulto» no lo es: lleva 27 obras que ManhwaWeb da por corrientes |
| HeavenManga lista capítulos en inglés | `1202-en` | Se quitan. ✅ En One Piece no se pierde ningún número |
| La búsqueda de HeavenManga envuelve todos los resultados en el primero | El primero sale repetido | Saltar el bloque que contiene a otros |
| MangaDex anuncia en español obras a las que ha retirado los capítulos | Sale la ficha, sin ninguno | Es lo que hay: aporta ids, tomos y relacionados |
| MangaDex lista capítulos que solo están en la web oficial | One Piece: 46, y ninguno se lee | Llevan `external_url` y van siempre los últimos |
| El aviso a MangaDex@Home no contesta | «No se ha podido avisar del resultado…» en la consola, una vez por página | ⚠️ Nunca ha contestado en 3 s. Va en su hilo y no frena nada |
| InManga da los ids en mayúsculas y sus imágenes los quieren en minúsculas | 404 en todas | Se guardan en minúsculas |
| ⚠️ AnimeBBG pone un reto a veces | «pide una comprobación antirrobots», el 2026-12-24 tras menos de diez peticiones en diez minutos | Queda en pausa 30 minutos y responden los demás. **Si pasa a ser lo normal, se retira** (§1.7) |
| AnimeBBG cobra los adelantos con créditos | Enlaces que llevan a una página de pago | `data-abbg-unlock`: no se enseñan |

### 1.7 · Si un sitio deja de funcionar

1. Mirar la consola: `[leercapitulo] Fallo en 'get_manga_info': …`. «No contesta» es la red; «no tiene la forma esperada» o «algo que no se entiende», un cambio en su web; «rechaza la petición», un veto: **no insistir**.
2. **Si ha cambiado de dominio**, está en un solo punto: `BASE_URL` (y `API_URL` en ManhwaWeb y MangaDex). LeerCapitulo lo ha hecho tres veces.
3. Si ha cambiado de forma, comparar una página de hoy con lo que busca su módulo.
4. 🔴 **Si pone un reto, se retira.** No se resuelve ni se suplanta a un navegador.
5. **Si ha cambiado los ids**, no hay que hacer nada: §1.8.

### 1.8 · Un sitio que cambia los ids

Si dice que un id ya no existe, `MangaCatalog.refresh_in_site()` busca la obra por su título en ese mismo sitio y `ChapterRefresher.update_link()` cambia el id **del vínculo**. Lo hacen la ficha y el refresco. El progreso cuelga de la obra y del número: no se entera. Si tampoco aparece, se deja lo que había y no se le vuelve a preguntar en un día (`GONE_FRESH`).

### 1.9 · Lanzar hilos

🔴 Con `start_thread()`, nunca con `Thread().start()` ([regla R28](10-invariantes-y-trampas.md)). Se descubrió aquí: con seis
hilos por búsqueda, la aplicación se congelaba 2 de cada 5 veces tras cambiar de portada. Desde el 2026-12-28 lo evita que el
recolector solo actúe en el hilo de Tk.

### 1.10 · Añadir un sitio

1. Su miembro en `MangaProviderId`, en el puesto en que se prefiere. El `value` no se cambia nunca.
2. `APIs/manga/<sitio>/<sitio>.py`, con los tres métodos obligatorios y su `SiteClient`. `chapters` va en la ficha solo si llega en la misma petición; si no, `get_chapters()`.
3. `CAPABILITIES`: `LATEST` lo pone en el desplegable, `GENRES` en la búsqueda por género, `FORMATS` saca el desplegable de «Te puede interesar», `VOLUMES` y `PAGE_SIZES` son de §5.4 y §2b.6. Con `GENRES`, también `can_combine()`.
4. `SEPARATES_ADULTS`, **solo si distingue lo que no se enseña nunca** (§1.12). Lo que no sea de fiar: `DECLARES_STATUS`, `DATES_ARE_REAL`, `HOSTS_ITS_IMAGES`, `CLEAN_WEBSITE`, `LARGE_CATALOGUE`.
5. Una línea en `MangaHub.__init__` y otra en `hiddenimports`.
6. Probarlo con `arnes/proveedores2.py` (`guardado`, `fallos`, `pares` y `red`), y **mirar los títulos y las páginas**: los dos fallos de identidad que ha habido salieron así.

### 1.11 · Las explícitas que su sitio no marca

🔴 **LeerCapitulo tiene cientos de obras pornográficas marcadas solo como `ecchi` o `smut`**, las mismas etiquetas que llevan obras corrientes. La regla la aprobó el usuario el 2026-12-25 y acierta sus 23 veredictos:

> No se enseña lo que está en el catálogo `smut` o `ecchi` de LeerCapitulo si en AniList hay obras con **ese título exacto**, que no sean novela, y **todas** son `isAdult` y además **coreanas** o con el género **`Hentai`**. Antes que AniList mandan las marcas de ManhwaWeb y MangaDex (abajo). Si nadie la tiene, si no hay acuerdo o si aún no se ha preguntado, **se enseña**.

| Pieza | Qué hace |
|---|---|
| `LeerCapitulo.refresh_suspects()` · `suspects()` · `settle_suspect()` | Da las sospechosas y recuerda lo averiguado. Un catálogo por llamada, cada 7 días. ✅ 1896 obras en 75 peticiones: 743 manhwa (28) y 1153 manga (47). Los manhua no se miran |
| `APIs/metadata/adult_rules.py` | La regla, **pura**: `judge()` y `titles_to_ask()` |
| `AniListClient.ratings()` · `has_room()` | Pregunta por un título. 🔴 **El puente manda**: quien no tiene prisa espera mientras haya otra pregunta en marcha o queden 8 peticiones o menos en el minuto |
| `MangaDex.refresh_rated()` · `rated_boys_love()` | Los manhwa *boys' love* con su clasificación. ✅ 2 344 obras en 25 peticiones y 20 s, cada 7 días. Va antes que las sospechosas, o se preguntaría a AniList por ellas |
| `refresh_marked()` · `marked_adults()` | Los títulos de lo que marcan como para adultos ManhwaWeb (sin novelas) y MangaDex (lo que tiene en español). ✅ 1 237 y 836 obras, en 42 y 9 peticiones, cada 7 días |
| `gui/manga/adult_filter.py` | `AdultFilter`, sin interfaz: un hilo que va averiguando, y `hides()`, que no sale a la red |

- **Orden**: lo que no se enseña nunca (§1.12), lo que se tiene delante, los catálogos de uno en uno, y el resto. Si por el título del listado no aparece, se pide su ficha y se prueba con el original y con uno en letras latinas.
- **Empieza al llegar la portada del manga**, también la que se adelanta al arrancar (§4.3), o al buscar.
- ✅ **Lo que cuesta la primera vez**: lo coreano de la portada desaparece a los 40 s y lo japonés, a los 2 min. El resto va a unas 17 obras por minuto: ⚠️ calculado, unas 2 h con la aplicación abierta, que se reparten entre sesiones, y unas 900 fichas de LeerCapitulo.
- Se guarda en `PROVIDER_STATE` cada 10 respuestas y al cerrar, también el «no está». Eso solo se vuelve a preguntar a los 30 días, y si se tiene delante.
- 🔴 **Si ManhwaWeb o MangaDex la marcan como para adultos, se oculta**, diga lo que diga AniList y venga del sitio que venga, aunque LeerCapitulo no sospechara de ella (`marked_adults()`, 2026-12-27). De MangaDex cuenta solo `pornographic`. Hasta ese día mandaba AniList y de ManhwaWeb solo valían los manhwa, y el usuario encontró dos explícitas a la vista: *100 DAYS* y *El Alquimista de Fuego…*. ✅ No choca con ninguna de las que mandó dejar.
- Una obra que da el propio sitio que marca, sin marca, es otra que se llama igual: se enseña.
- 🔴 **«100 Days!!» no es «100 DAYS»** (§1.5). Para las copias y los demás sitios vale `same_work()`; a una sospechosa la confirman igual aunque falte un signo.
- Un título marcado de seis palabras o más se reconoce también dentro de otro más largo (`LONG_TITLE`): HeavenManga tiene el del alquimista otra vez, con un añadido delante y detrás.
- 🔴 **El *boys' love* coreano va aparte** (2026-12-27): LeerCapitulo no le pone ni `smut` ni `ecchi`, así que no se miraba. Son sospechosos sus 1 364 manhwa `boys-love`, más los `yaoi`, y **decide MangaDex antes que AniList, en los dos sentidos**: `erotica` y `pornographic` se quitan, `safe` y `suggestive` se enseñan. Si no lo tiene, o hay dos que se llaman igual y no coinciden, la regla de siempre. ✅ Cumple los 21 veredictos del usuario; AniList sola fallaba uno, *Ventham*. MangaDex decide unas 450; el resto espera a AniList, que conoce la mitad. ⚠️ Sin mirar: el *boys' love* que no es manhwa.
- 🔴 En lo demás `erotica` sigue sin contar: la llevan obras como Berserk (§1.4).
- Tres fallos seguidos lo paran 10 minutos. Mientras, todo se enseña.
- 🔴 **Estas se filtran al pintar, no en el proveedor ni en `MangaCatalog`**: `Feed` viene entera, porque el refresco de la biblioteca deduce de ella qué no ha cambiado, y `find_in_site()` tiene que encontrar una guardada que cambie de id. Por eso no lanza `AdultContentError`: **la que se guardó con ello oculto se abre, se refresca y se lee igual**, aunque no salga en la portada ni en «Buscar».
- **Las copias de LeerCapitulo también** (2026-12-27): repite obras con otro id, casi siempre sin `smut` ni `ecchi`, y se tapaba una y se veía la otra. Vale el título, con `same_work()`; una copia que también es sospechosa se queda con lo que se haya averiguado de ella y, mientras no se sepa, sigue a la otra. ✅ Buscadas las 464 confirmadas: 34 parejas, comparadas ficha a ficha, y ninguna falsa.
- **En los demás sitios** se quita la que `same_work()` da por la misma, y un resultado juntado de varios se quita entero. ⚠️ Una que allí se llame de otra manera se sigue viendo.
- Se comprueba con `arnes/gui_filtro.py` (sin red), `arnes/filtro_real.py` (con red; deja la lista de lo que quita) e `investigacion/adultos/comprobar_filtro.py` (la regla contra los veredictos).

### 1.12 · Enseñar el contenido para adultos *(2026-12-27)*

Está **oculto por defecto**. Se enseña en «Ajustes» —la primera vez pregunta la edad (`is_of_age`)— y mientras se ve hay una señal «+18» en el pie de la barra, que lo oculta con un clic. La elección se guarda (`shows_adults`).

- 🔴 **Lo que sexualiza a menores no se enseña nunca**, con ningún ajuste: los géneros `lolicon` y `shotacon` (`NEVER_GENRES`), y los temas `loli` y `shota` (`NEVER_THEMES`) en una obra para adultos o, en MangaDex, `erotica`. ✅ En LeerCapitulo son 33 de las 369. Esos temas **solos** no bastan: los llevan obras corrientes (§1.4).
- 🔴 **Lo que un sitio pone ahí no se enseña en ninguno**: los demás no lo distinguen, y hasta el 2026-12-27 se colaba por ellos, con el ajuste puesto y quitado. `barred()` da las de LeerCapitulo y las de MangaDex, y `AdultFilter` las reconoce por el título con `same_work()`, también en otra ficha del mismo sitio. ✅ De los catálogos recorridos ese día quita 28 obras en LeerCapitulo, 11 en InManga, 4 en ManhwaWeb y 2 en AnimeBBG.
- 🔴 **Sexo explícito con alumnos de instituto no se enseña nunca** (2026-12-27): son menores. Lo escolar que no es explícito se ve siempre, y lo explícito de universidad, al activarlo. Se mira en las confirmadas (§1.11) con el tema `school-life` de LeerCapitulo o, en el *boys' love*, el *School Life* de MangaDex. Esas etiquetas no distinguen instituto de universidad: lo dice AniList (`is_among_adults()`: `College` o `Primarily Adult Cast`, y nada de instituto ni de menores), una pregunta por obra. **Si no consta, no se enseña**. En MangaDex, las `pornographic` con *School Life* no salen: allí no hay cómo distinguirlas. ⚠️ No se aplica a lo que LeerCapitulo marca `adult` por su cuenta: 75 obras, muchas no explícitas.
- 🔴 **De las `erotica` de MangaDex decide AniList**: ✅ de 155 que conoce, 115 no son `isAdult`, y varias son muy conocidas. Mientras no conteste, o si no la tiene, **no se enseña**. Dentro de MangaDex no cambia nada: allí se quitan todas.
- 🔴 **Solo dan contenido para adultos los sitios que permiten distinguirlo**: LeerCapitulo y MangaDex (`SEPARATES_ADULTS`). ✅ Mirado el 2026-12-27: ManhwaWeb y AnimeBBG no tienen ninguna etiqueta para ello, HeavenManga tiene `loli` pero no la otra, e InManga no dice nada. Siguen cerrados.
- **Ocultarlo es inmediato y enseñarlo no.** Con ello oculto ni se pide ni se guarda en memoria; al enseñarlo se vuelve a pedir la portada. Al ocultarlo basta con volver a pintar: ✅ 140 ms con la red de verdad.

- **Que no se note la espera**: se adelanta al encender el interruptor, aunque no se haya entrado nunca en el manga (`MainWindow.set_shows_adults()`), y al abrir la aplicación si ya estaba encendido (`MangaCatalog.prepare_ahead()`). ✅ Con la red de verdad y sin nada aprendido, la portada está a los 9 s sin haber salido del anime, y todo lo demás, a los 57.
- 🔴 **Ocultarlo antes de saber cuáles son** quita la portada entera de ese sitio y vuelve a prepararla: `hides()` no da por bueno nada de un sitio que no esté listo.
- 🔴 Una sospechosa confirmada (§1.11) no se enseña hasta saber si se puede. Solo con ello **a la vista**: aplicarlo con ello oculto la quitaría de los listados del proveedor, y una guardada no se volvería a encontrar.

| Pieza | Qué hace |
|---|---|
| `MangaProviderManager.set_includes_adults()` | El único sitio que dice qué se pide. `__may_pass()` lo repasa **al llegar** la respuesta: una que venía de camino al ocultarlo no pasa |
| `MangaInfo.is_adult` · `by_name_only` | Para adultos · `erotica` de MangaDex: se encuentra por su nombre y no sale en listados |
| `refresh_barred()` · `barred()` · `settle_barred()` | La lista común, en `PROVIDER_STATE`. ✅ 14 peticiones y 16 s, una vez por semana: 6 a LeerCapitulo, 4 a MangaDex y 4 a AniList, de 50 en 50 obras |
| `AdultFilter.hides()` | La única puerta al pintar. Suma lo que marca el sitio, lo confirmado por AniList (§1.11) y lo guardado que está oculto |
| `MANGAS.is_adult` | 🔴 **Solo la lleva lo que se guardó estando a la vista.** Lo guardado con ello oculto no desaparece nunca |
| `MangaHub.library()` | No devuelve las ocultas: para las vistas, los contadores, «Inicio» y el refresco, no existen. No se borra nada |
| `MangaHub.set_shows_adults()` · `MainWindow.set_shows_adults()` | Lo cambian en todas partes. La ficha de una de ellas, su lector o una ficha con enlace para volver a ella llevan a «Inicio» |

- **La señal «+18» va sobre la carátula** (2026-12-27; hasta entonces era texto junto al formato o a los capítulos, y no se veía). El usuario eligió la misma señal de la barra, **dentro del sello de estado**; sin sello, sola, arriba a la izquierda.
  - **Sale en toda carátula de una obra para adultos**: portada, «Buscar», las cuatro vistas de la biblioteca, «Inicio», la ficha, «Relacionados», «Te puede interesar», el aviso de «ha vuelto», el panel «El manga» de un anime y su búsqueda a mano. Donde no hay carátula no se dice.
  - 🔴 **Solo con ello a la vista**: oculto no la lleva ninguna. Lo decide `MangaHub.is_marked_adult(infos, record)`; a los componentes les llega un `is_adult` que no sabe de medios.
  - De una guardada cuentan su `is_adult` **y los sitios en los que está**: la que se guardó con ello oculto también la lleva, aunque no desaparezca al volver a ocultarlo. ✅ 2 ms para 200 obras.
  - Cómo se dibuja, en [`docs/06 §6`](06-gui-y-vistas.md#la-señal-18-sobre-una-carátula-2026-12-27). Se comprueba con `arnes/gui_marca.py`: `datos`, `fotos` y `raton`.
- **«Buscar» no dice que haya algo oculto**, pero tampoco que ningún sitio lo tenga: «No ha aparecido…».
- 🔴 Quien guarde títulos de obras fuera de la biblioteca (un historial, un aviso) tiene que poder olvidarlos: `SheetVisit.is_adult` está por eso.
- Se comprueba con `arnes/gui_adultos.py`: `manga`, `otra` (con `ARNES_SIGUE=1` y la misma salida), `primera`, `prisa`, `nunca` y `anime`.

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
- 🔴 **`position()` cuenta por la línea que se lee, no por el borde de arriba**: en tira, esa línea baja por la pantalla con el avance, y al final del capítulo es la última. Así «página 12» es la misma en los controles, en la ficha y en la portada. Al cambiar de ancho, de escala o de ventana se conserva esa línea; cuando solo
  llegan páginas, el borde de arriba, que es lo que no da saltos.
- El bucle espera 1 ms con mosaicos por pintar, 8 con trabajo en marcha y 50 sin nada que hacer.
- Los bytes van a `%TEMP%\MiBiblioteca\lector\<pid>\<n>`; los borra el último hilo al cerrar. `remove_stale_caches()` limpia los de procesos muertos al entrar en el modo manga.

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
| `on_page(position)` | Cambia la página que se lee. `position()` es lo que se guarda; en doble, para rotular las dos, `current_pages()` |
| `on_end(summary)` | Se **llega** al final. Se repite si se vuelve atrás y se llega otra vez. `summary.seen` son las páginas vistas medio segundo o más: distingue leer de saltar |
| `on_past_end()` | Se intenta **seguir** más allá del final y de la tarjeta que haya detrás. La rueda, y una tecla que se deja pulsada, se paran antes |
| `on_start()` | Se intenta ir antes de la primera |
| `on_error(motivo)` | No se ve nada: fallan las dos primeras, o pasan 30 s. El lector **ya ha dejado de pedir** |
| `on_tap()` | Clic en el centro; en tira, en cualquier sitio |
| `on_layout()` | Ha cambiado el modo, el tamaño o la forma de las páginas |

**Detrás de la última página** puede ir un widget: `set_end(tarjeta, beside)`. En tira va a continuación y se desplaza con las páginas; por páginas es una más, sola en el centro o, con `beside`, en el sitio de la página que seguiría. Es hijo del lienzo (`end_parent`) y el lector se lo queda: lo destruye al cambiarlo y al cerrar.
**`prefetch(pages)`** baja las dos primeras páginas de otro capítulo; `open()` con las mismas `pages` las aprovecha. `add_key()` ata una tecla que solo existe con el teclado en las páginas, y `set_cursor_hiding()` esconde el puntero quieto.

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

---

## 2b. Leer en la aplicación

### 2b.1 · Las piezas

| Módulo | Qué es |
|---|---|
| `gui/manga/reader_host.py` | `ReaderHost`: el que decide. Uno por visita al lector, que vale para todos los capítulos que se lean seguidos |
| `gui/manga/reading.py` | Sin Tk: `ReadingLog` (cuándo se guarda y qué cuenta como leído) y `chapter_end()` (qué hay detrás de un capítulo) |
| `gui/manga/work.py` | `save_place()`, `finish()`, `following()`, `unread_before()`, `is_read_whole()`: lo que toca la biblioteca |
| `gui/components/reader_controls.py` | Los mandos en sus dos formas: `ReaderInfo` y `ReaderBar` dentro de la ventana; `ReaderMargins`, a pantalla completa. Pintan el mismo `ReaderView` y llaman a las mismas `ReaderActions` |
| `gui/components/chapter_end.py` | `ChapterEndCard`, con lo que diga un `EndContent` |
| `gui/components/blurred_popup.py`, `reader_help.py` | Una tarjeta que flota sobre la ventana difuminada, y la ayuda de las teclas, que va en ella |
| `gui/components/notice_card.py` | El aviso de «ha vuelto» en «Leyendo» |

### 2b.2 · Qué se guarda y cuándo

- **El sitio**, a los 2 s de parar, cada 10 s si no se para y siempre al salir: al cambiar de capítulo, de vista o de medio y al cerrar la ventana. ✅ Matando el proceso leyendo sin parar, menos de 10 s perdidos.
- 🔴 **Nada hasta que el usuario se mueve** (`MangaReader.moved`): abrir el 60 por curiosidad y cerrarlo no puede cambiar que ibas por el 49. Que lleguen páginas mueve un poco el sitio y no cuenta.
- 🔴 **Releer uno ya leído no guarda nada**: por dónde se sigue es por el que toca, no por el que se repasa.
- **La obra que no está en la biblioteca** gana su fila, sin estado, la primera vez que hay algo que guardar. Al acabar un capítulo pasa a «Leyendo». Una pendiente, también.
- Si hay una duda de identidad sin contestar, se pregunta **antes** de abrir el lector: de la respuesta depende en qué fila se guarda.
- El modo y el ancho valen para todas las obras (`reader_mode`, `reader_width`). Un capítulo en tiras se lee en tira sin cambiar el modo elegido. Se escriben en un hilo (`MangaHub.remember()`).
- `last_opened_media` apunta lo último abierto de los dos medios. En el anime va en la misma transacción que `last_watched_anime_ids`: sigue siendo una escritura.

### 2b.3 · Leído, y no saltado

🔴 **Llegar al final no basta.** Tienen que haberse visto (medio segundo) el 80 % de las páginas desde donde se abrió, o desde más atrás si se ha vuelto. Pasando las páginas más deprisa no se marca, y la tarjeta lo dice y ofrece marcarlo. Quien abre ya por la última página tampoco la marca sin bajar por ella: si hubiera llegado
leyendo, constaría.

El lector marca **solo ese capítulo**. Los anteriores sin marcar se ofrecen, y solo si el que va justo antes es uno de ellos: a quien empieza por el 86 se le pregunta una vez.

### 2b.4 · Lo que viene después

La tarjeta sale sola al terminar. **El capítulo siguiente no empieza solo**: la rueda se para en ella, y → la pasa.

| Final | Cuándo |
|---|---|
| Sigue el N+1 | Lo normal |
| «El siguiente que hay es el 712» | Faltan capítulos en medio, y se dice por qué |
| «Después viene el 139.1» | Una parte de un capítulo que existe entero: puede ser otra versión. Ofrece saltar al 140 |
| «Estás al día» | No hay más y la obra sigue, o no se sabe |
| «Has terminado …» | La obra ha acabado (§1.5) y está leída desde donde se empezó. **Pasa sola a «Finalizados»**, con «Deshacer» y «Puntuarla» |

- 🔴 Leer solo el último capítulo de una obra acabada no es terminarla (`is_read_whole()`).
- «Deshacer» se recuerda: no se vuelve a proponer hasta que salga un número nuevo.
- Si se sale del lector sin haber visto la tarjeta, lo cuenta la ficha.
- **Una obra que vuelve**: si la dio por terminada **la aplicación** y sale un capítulo, pasa a «Leyendo» y la vista lo cuenta hasta que se lea o se conteste (`returned_manga`). Se descubre gratis, en la portada ya descargada. Lo que terminó el usuario no se mueve nunca.
- Al 80 % del capítulo se piden las páginas del siguiente y se bajan dos: ✅ en los sitios reales, 114 ms de uno a otro.

### 2b.5 · Teclas

Solo existen con el teclado en las páginas: no hay ningún `bind_all`. La lista está en `reader_help.py`. → ← ↓ ↑ Inicio Fin + − 0 son del motor; N P F H Esc, del anfitrión.

**Se va al capítulo anterior y al siguiente** con P y N, y con dos botones: dentro de la ventana, juntos al pie de la columna; a pantalla completa, a los lados de la regla. Sin siguiente, el anterior ocupa toda la línea.

🔴 **La ayuda es una foto de la ventana, difuminada, con la tarjeta dibujada encima** (`BlurredPopup`): Tk no tiene transparencias. Se retrata con `PrintWindow`, que vale aunque otra ventana la tape. Los textos van en el lienzo y no en widgets: ✅ 100 ms a 1920 × 1080, frente a 450. Se cierra con H, `Esc`, la ✕ o pulsando fuera, y la quita también `close_reader()`: cuelga
de la ventana, no del panel.

A pantalla completa los mandos van en los márgenes y nunca tapan la página; un clic en el centro los quita. A doble página, la tarjeta del final ocupa el sitio de la página de la izquierda.

### 2b.6 · Si un capítulo no abre

1. El sitio no da las páginas, o no llegan las dos primeras: se prueba el siguiente que lo tenga y se dice.
2. Fallan tres o más a mitad: lo que ha llegado se sigue leyendo, cada hueco tiene su «Reintentar» y se **ofrece** seguir en otro sitio por la misma altura.
3. No queda ninguno: el motivo, «Reintentar» y el navegador, que abre en un sitio sin anuncios que engañen si puede (`CLEAN_WEBSITE`).

**Un capítulo en tiras pegadas** no se puede leer por páginas, pero puede que otro sitio lo tenga en páginas sueltas. Se mira solo, una vez por visita y preguntando únicamente a los que dicen cuánto mide cada página (`Capability.PAGE_SIZES`): una petición y ninguna imagen. Si lo hay, **«Página» y «Doble» se activan sin decir nada**, y al pulsarlas se sigue en ese sitio por la misma altura (decisión del
usuario, 2026-12-24). Quien ya lee por páginas pasa solo, y si ha leído antes allí (`Work.loose_site`) entra directo. En tira se lee siempre del sitio de la ficha. Si el otro falla, se queda en tira.

### 2b.7 · Medidas

✅ 2026-12-24, 4 núcleos, con la aplicación entera alrededor. «Tiras», las 80 de §2.6; «tomo», 45 páginas a doble.

| Medida | Objetivo | Tiras, 100 % | Tiras, 125 % | Tomo |
|---|---|---|---|---|
| Del clic a la primera página, sin red | — | 263 ms | 271 | 258 |
| Paso a 6 pantallas/s, p95 (máx) | ≤ 16 ms | 2,7 (11,5) | 6,6 (11,8) | 6,1 al pasar página |
| Mayor hueco del bucle leyendo · al abrir | ≤ 50 ms · — | 23 · 71 | 24 · 80 | 20 · 68 |
| Huecos a la vista | 0 | 0 de 964 | 0 de 946 | 0 |
| Memoria, pico · tras cerrar | ≤ 130 · ≤ +15 MB | +107 · 0 | +119 · +2 | +26 · +1 |

20 capítulos seguidos: 176-180 MB del quinto al vigésimo, con los dos medios y las doce vistas visitadas (148 MB antes de leer); al cerrar no queda ni un hilo ni una ventana de más.

### 2b.8 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| El destino de un desplazamiento se recalcula si llega el alto de una página | Con la máquina cargada, ← se queda unos píxeles por debajo del principio | Quien iba al 0 va al 0 (`__relayout()`) |

Las que muerden aquí y son de Tk: teclas repetidas ([trampa 44](10-invariantes-y-trampas.md)), `bind()` de un marco (21),
`winfo_children()` (R21), `minsize` (R25) y `deepcopy` de una firma (37).

### 2b.9 · Probarlo

`.claude/plan-manga/arnes/gui_lector.py`, sobre una caja de arena y sin red: `progreso`, `finales`, `acabadas`, `huecos`, `seguidos`, `teclas`, `fallos`, `retomar`, `monitor`, `matar` y `fotos` se pueden lanzar a la vez; `tiempos` y `raton`, solos. `real` sale a los dos sitios.

---

## 3. Datos

### 3.1 · Las piezas

| Módulo | Qué es |
|---|---|
| `dataPersistence/mangasPersistence.py` | `MangasPersistence`: lo que lee y escribe `resources/DB/DB_Mangas.db`. Ningún método lanza |
| `dataPersistence/manga_records.py` | Las columnas de cada tabla y sus registros: `MangaRecord`, `Link`, `ChapterProgress`, `MediaLink` |
| `dataPersistence/chapter_set.py` | `ChapterSet`: un conjunto de capítulos y sus cuentas (leídos, nuevos, por cuál seguir). Sin red ni disco |
| `dataPersistence/library_status.py` | `LibraryStatus`, el enum de los cuatro estados. **Común con el anime**, que lo sigue llamando `AnimeStatus` |

🔴 **`DB_Mangas.db` es la biblioteca del usuario**, tan irrecuperable como `DB_Animes.db`: ningún script escribe en la real. No existe hasta `start()`, que se llama al entrar en el modo manga.
`DB_Animes.db` no se abre para nada de manga.

### 3.2 · La obra es nuestra y cada sitio es un vínculo

| Tabla | Una fila por | Clave primaria |
|---|---|---|
| `MANGAS` | obra | `id` |
| `MANGA_LINKS` | obra en un sitio, con su lista de capítulos | `provider_id, manga_id` |
| `CHAPTER_PROGRESS` | capítulo que se ha abierto | `work_id, chapter_key` |
| `LATEST_SEEN` | obra vista en una portada; se olvida a los 3 días | `provider_id, manga_id` |
| `MEDIA_LINKS` | pareja anime-manga, o constancia de que no la hay (§6.4) | `anime_provider_id, anime_id, target` |
| `PROVIDER_STATE` | proveedor (§1.4 y §1.11) | `provider_id` |

🔴 **El progreso cuelga de `MANGAS.id` y del número de capítulo**, nunca del id de un sitio. Por eso `relocate_link()`, `save_link()` y `remove_link()` no lo tocan. ✅ Comprobado cambiando ids, sumando sitios y separando el principal.

Columnas de `MANGAS` que no se explican solas:

| Columna | Qué guarda | Quién la escribe |
|---|---|---|
| `chapter_ranges` | Los capítulos que existen entre todos los sitios: `{"n": [[1,1000],[1002,1202]], "x": ["1017.5"]}`. `n` son los enteros, en rangos; `x`, las demás claves | `save_union()` |
| `read_chapters` | Lo leído, con la misma forma. **Es el único sitio donde se dice qué está leído** | `finish_chapter()`, `set_read()` |
| `last_read_key`, `last_read_at` | El último capítulo **que se ha empezado a leer**, esté terminado o no | `save_position()`, `finish_chapter()` |
| `seen_until` | El último que había al mirar la ficha; de ahí sale «1 nuevo» | `mark_seen()` |
| `finished_by` | `"user"` o `"app"`: a lo que terminó el usuario no se le lleva la contraria | `set_status()` |
| `auto_finish_declined` | Con qué número se pulsó «Deshacer» | `undo_auto_finish()` |
| `publication_status`, `final_chapter`, `publication_reopened_at` | El veredicto de `publication_verdict()`. Lo que declara cada sitio está en su vínculo | `save_union()` |
| `not_found_in` | Dónde se buscó y no estaba, con la fecha | `mark_not_found()` |
| `rejected_links` | Lo que el usuario dijo que no es esta obra | `remove_link()`, `reject_link()` |
| `resume_hidden` | Quitada de «Retomar». Vuelve sola al leer | `set_resume_hidden()` |
| `volumes` | El tomo de cada capítulo: `{"10": [[48,49]]}`. Se pide una vez por obra, al abrir su ficha, si está en MangaDex. Es parcial | `save_volumes()` |
| `anilist_status`, `anilist_checked_at` | Si AniList la da por acabada: un voto más del veredicto. Se mira como mucho cada 7 días, al abrir su ficha | `save_anilist_status()` |
| `is_adult` | Si se guardó con el contenido para adultos a la vista y lo era: se oculta con él (§1.12). `LATEST_SEEN` tiene la misma | `create_work()` |

`[]` es «no tiene» y `NULL`, «no se sabe», como en §1. Un proveedor retirado del código o un JSON roto se ignoran con un aviso: la obra se sigue viendo.

### 3.3 · No hay dos filas de la misma obra

`create_work()` busca antes por vínculo y por id externo. Si ya está, devuelve esa y le suma los vínculos. 🔴 **No compara títulos**: `same_work()` contra la biblioteca es cosa de quien llama, y tiene que mirar `rejected_links`.

**Si aun así hay dos**, con títulos que no se parecen, lo descubren los ids de AniList (§6.5): la ficha dice «Es la misma obra que «X»» y ofrece juntarlas. `merge_works()` suma lo leído, los sitios y los cruces, y se queda con la sección y la nota de la que permanece.

`save_link()` devuelve `False` si el vínculo es de otra obra, si esa obra ya está en ese sitio con otro id (para eso, `relocate_link()`) o si el usuario la separó. Lo que llega vacío no borra lo guardado; una lista de
capítulos **más corta**, sí la sustituye: decidir si es de fiar es de quien llama.

### 3.4 · Por dónde vas

- `MangaRecord.next_chapter()`: el que se dejó a medias, con su página; si no, el primero sin leer **desde el último abierto**. No es la regla del anime, que coge el primero sin ver: quien empieza por el 86 no quiere oír «sigue por el 1».
- Va de número en número y se salta las partes: tras el 89 no propone el 89.2. Si un número solo existe en partes (One Piece 1017.5), sí.
- 🔴 **Lo anterior al 1 va entero.** Berserk empieza en el 0.01, 0.02… Con «el primer número desde el 1» se saltaría el principio.
- `read_count` y `total_count` cuentan números. `new_count`, los que hay por encima de `seen_until` y no se han leído.
- **Dos maneras de marcar**: `finish_chapter()`, solo ese capítulo, para el lector; `set_read()`, los que se le den, para la lista. `set_read()` devuelve los que han cambiado: llamarla otra vez con ellos y el valor contrario es «Deshacer».
- Los estados siguen la máquina del anime ([04 §5](04-modelo-de-datos.md)). ✅ Iguales en 42 cambios distintos, comparados con `AnimesPersistence`.

### 3.5 · Cuándo se escribe, y WAL

`save_position()` está hecha para llamarla **a los 2 s de parar, cada 10 s si no se para y siempre al salir**. ✅ Matando el proceso a ese ritmo, lo peor fueron 7,4 s perdidos; y en 25 muertes en plena escritura el fichero salió sano y con
todo lo confirmado.

🔴 **`DB_Mangas.db` va en modo WAL, con una conexión abierta entre `start()` y `close()`.** Las otras dos BD abren y cierran una por operación, y en un disco mecánico cada escritura espera al disco: 125 ms, un tirón al leer.

| ✅ 60 obras de 1 100 capítulos, en un disco mecánico | Como las otras BD | Con WAL |
|---|---|---|
| Guardar la posición (no espera al disco) | 125 ms | **4,6** (p95 5,1) |
| Terminar un capítulo (sí espera) | 167 | 33 (p95 75) |
| Listar las 60 con su progreso | 14 | 14 (p95 15) |

- **La posición aguanta que se mate la aplicación, no necesariamente un corte de luz**, que puede perder los últimos segundos. Lo leído y los estados sí esperan al disco.
- Mientras está abierta hay dos ficheros más, `-wal` y `-shm`. **Quien copie la BD con la aplicación abierta tiene que llevarse los tres.** `close()` los junta; si la aplicación muere, se recogen en el siguiente arranque.
- Se escribe desde el hilo de Tk: varios métodos leen antes de escribir. `start()` sí puede ir en otro.

Al actualizar la aplicación, vale lo de siempre: copiar `_internal/resources/` con la aplicación **cerrada**.

### 3.6 · Preferencias

En `USER_SETTINGS`, sin migrar: `default_manga_provider`, `last_media_mode`, `manga_favourites_order`, `manga_pending_order`, `reader_mode`, `reader_width`, `returned_manga` y `last_opened_media`, que mezcla los dos medios (`manga:12,anime:one-piece`, 12 como mucho).

### 3.7 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| `PRAGMA journal_mode = WAL` no basta para mantenerlo abierto | Cada escritura sigue costando 120 ms: al cerrarse la última conexión, SQLite lo vuelca todo | La conexión fija tiene que **leer algo** tras el `PRAGMA` |
| Una columna pesada delante de otras | Leer lo de detrás obliga a recorrerla entera | `chapters` va la última en `MANGA_LINKS` |
| Un sitio retira el capítulo entero que ya leíste y deja sus partes | «Sigue por el 16.2» | `next_unread()` mira también si el entero está leído |

### 3.8 · Probarlo

`.claude/plan-manga/arnes/biblioteca.py`, siempre sobre una caja de arena: `esquema`, `registro`, `estados`, `identidad`, `cuentas`, `progreso`, `puente`, `preferencias` y `averias` se pueden lanzar a la vez; `matar` y `ritmo` matan procesos de verdad; `tiempos`, solo y en el disco de la aplicación.

---

## 4. El modo manga y sus vistas

### 4.1 · El interruptor

Está encendido desde la 0.6.0. `MANGA_ENABLED`, en `gui/media_mode.py`, solo vale `False` con la variable de entorno
`BIBLIOTECA_MANGA=0`: la barra dice «Mi Biblioteca» y no hay ni un widget más. Sirve para comprobar que el anime no nota
nada.

```powershell
$env:BIBLIOTECA_MANGA = "0"; python src/app.py
```

### 4.2 · Las piezas

| Módulo | Qué es |
|---|---|
| `gui/manga/manga_hub.py` | `MangaHub`: **la puerta**. Importa, abre la BD, registra los sitios y crea las vistas. Es el único que nombra sitios concretos |
| `gui/manga/manga_home.py` | `MangaHomeView`: la portada. Es la única vista propia; las otras cinco son las del anime, con otra fuente |
| `gui/manga/manga_source.py` | `MangaLibrarySource` y `MangaCatalogSource`: traducen `MangaRecord` y `MangaInfo` a lo que pintan las vistas, y todas las frases |
| `gui/manga/manga_catalog.py` | `MangaCatalog`: la portada del sitio elegido, las búsquedas en todos, la ficha de una obra en cada uno (§5.3) y las páginas de un capítulo. Hilos y caché de sesión |
| `gui/manga/work_index.py` | `WorkIndex`: la biblioteca en memoria, para reconocer lo que llega de la red |
| `gui/manga/chapter_refresher.py` | `ChapterRefresher`: pone al día los capítulos guardados, con la misma `ProviderQueue` que el anime |
| `gui/manga/manga_texts.py` | Cómo se dicen capítulos, fechas y géneros. Sin Tk ni red |
| `utils/covers.py` | `CoverStore`: carátulas en disco |
| `gui/components/continue_panel.py`, `release_section.py`, `media_icons.py` | La obra grande y las de al lado; las novedades de un día en un lienzo; los iconos |

### 4.3 · Se prepara solo, se entre o no

🔴 **`MainWindow.__open_manga()` es el único `import` de `gui.manga` en todo el código**, y va en un hilo. Se llega a él al
arrancar si ya hay alguna obra guardada (§7.2), al entrar en el modo, al pulsar «Buscar el manga» en la ficha de un anime o, para todos,
**5 s después de ver «Inicio»** (`MANGA_AHEAD_DELAY_MS`).

Hasta el 2026-12-27 quien no entraba no pagaba nada. El usuario decidió cambiarlo para que entrar sea inmediato la primera vez. `MangaHub.prepare_ahead()`:

1. Lo imprescindible de LeerCapitulo, su portada y las seis primeras carátulas de cada día (`MangaHomeView.FIRST_COVERS`).
2. Lo que no se enseña nunca (§1.12) y, detrás, las sospechosas (§1.11): sigue mientras la aplicación esté abierta, y otro día por donde iba.

- ✅ **Con red y sin haberlo abierto nunca**: la portada está a los 25 s de arrancar y todo lo que no se enseña nunca, a los 44. Entrar entonces son 0,4 s, y no unos 20; enseñar lo +18, 1,6 s. Si se entra a medias, se espera solo lo que falte.
- ✅ El arranque no cambia (0,6 s hasta «Inicio») y el mayor hueco del bucle mientras se prepara es de 34 ms.
- 🔴 **Lo paga también quien solo ve anime**: ✅ 54 peticiones pequeñas en el primer minuto y 6 MB; ⚠️ calculado, el resto de las listas (147 a LeerCapitulo, 42 a ManhwaWeb y 34 a MangaDex) y unas 3 h de preguntas a AniList, repartidas entre sesiones. Está dicho en `LEEME.txt` y en el `README.md`.
- No cambia nada de lo que se ve, y sin conexión lo intenta una vez y lo deja.
- `BIBLIOTECA_MANGA=0` sigue sin cargar, crear ni pedir nada.
- Se comprueba con `arnes/gui_adelanto.py`: `nunca`, `mangas`, `apagado` y `sinred`, a la vez; `tiempos`, solo, y `real`, con red. 🔴 En las demás pruebas está apagado (`app_manga.montar(adelanta=…)`): se cruzaría con lo que miden.

Entrar antes de que esté: la barra cambia ya y la página dice «Abriendo tu biblioteca de manga…» → en un hilo, `MangaHub(main_window)` → de vuelta en Tk, `build_context()` y la vista que se haya pulsado entretanto → la portada pinta **lo tuyo** → se pide lo del sitio.

### 4.4 · Cambiar de medio

`MainWindow.set_mode()` cierra el panel abierto, cambia el `MediaContext` de la barra y enseña la portada de ese medio. El último se guarda en `last_media_mode`, en un hilo, y es en el que se arranca. Arrancando en manga no se piden los estrenos de anime: llegan la primera vez que se pasa a él (`HomeState.is_loading`). Los episodios de lo que se sigue sí se miran, desde «Inicio» (§7.6).

🔴 **Lo que llega tarde de un modo no se pinta en el otro**: quien vaya a abrir una ficha o a cambiar de vista desde un hilo mira antes `main_window.current_media`. Lo hace la recarga de estrenos; las fichas de anime lo llevan ya en la [regla R32](10-invariantes-y-trampas.md), que vale también para un cambio de vista. Lo que solo repinta su propia página conservada no hace falta que mire nada.

🔴 **Las páginas de los dos modos se conservan.** ✅ Medido con las doce vistas visitadas: 149 MB frente a los 118 de solo anime, sin crecer en 225 cambios. Soltarlas al cambiar dejaría 134, pero alternar pasaría de 249 a 422 ms y cada vista habría que rehacerla. Si algún día no caben, esa es la palanca.

### 4.5 · La portada

- **Arriba, lo tuyo**: la última obra leída con algo por leer, y hasta tres más. Sale de la biblioteca, con red o sin ella. Lo que está al día no sale.
- **Abajo, el sitio elegido**, por días. «Ayer» suma lo que la app vio y ya no sale (`LATEST_SEEN`): LeerCapitulo solo enseña unas 13 horas. Si un sitio enseña más atrás, va en «Antes».
- Cada día es **un lienzo** (`ReleaseSection`): doce tarjetas con widgets serían unas 350 ventanas de Tk, y son 90 en toda la portada. Lo que se pulsa se decide por coordenadas. Solo se bajan las carátulas de lo que se ve.
- La firma de la vista guarda **la fecha** de cada capítulo, no «hace 2 h»: si no, habría que rehacer la portada en cada visita. Al volver, `refresh_ages()` cambia solo esos textos.
- Una portada vale 30 minutos. Pasados, se renueva por detrás y lo nuevo se ve en la visita siguiente, sin mover lo que se está mirando.

### 4.6 · Buscar

- Se pregunta **a todos los sitios a la vez** y se pinta según llegan. Lo que se ve no cambia de sitio: `PosterGrid.extend()` solo añade. Una obra que está en dos sitios es una tarjeta (`same_work()`); si ya la tienes, también se juntan las que cada sitio llama de una forma.
- 🔴 **No se filtra por parecido con el texto**, solo se pone delante lo que coincide. ✅ Con búsquedas reales, filtrar escondía aciertos: «Tower of God» da *Torre de Dios*; «Oshi no Ko», *【My Star】*; y «kusuriya», *Los Diarios de la Boticaria*. El sitio conoce sus otros títulos, pero el listado no los trae.
- No se promete un total de páginas: `SearchPage.open_ended`. En la segunda solo se pregunta a los sitios que tenían más.
- Que un sitio no sepa (dos géneros en LeerCapitulo) o no conteste **se dice** junto al recuento. Si no contesta ninguno, no se dice «no lo tienen». Al que no filtra nunca por género no se le pregunta.
- **«¿Es la misma que «X»?»** sale bajo un resultado que se parece demasiado a otro de otro sitio (`FoundWork.doubt`). «Sí» los junta; lo contestado vale toda la sesión y manda también al abrir la ficha.
- La ficha la sirve el sitio **preferido** de los que la tienen, no el que contestó antes.

### 4.7 · Reconocer una obra

`WorkIndex.find(info)` busca por vínculo, por id externo y por título, con los títulos de la obra y los de todos sus vínculos, y respeta `rejected_links`. Para sellar listas basta el título exacto; 🔴 **antes de guardar hay que llamarla con `thorough=True`**, que compara con toda la biblioteca y también avisa de las dudas.

`find_any()` es la de un resultado juntado de varios sitios: si entre ellos está el que sirve la ficha guardada, manda él, porque un vínculo puede ser de otra obra. Una guardada que un sitio tiene dos veces, enlazadas las dos, sale una vez en «Buscar».

`MangaHub.library()` relee la BD y devuelve el índice: el mismo objeto si nada ha cambiado, y si ha cambiado repinta los contadores. `last_library` es la última lectura, sin volver a leer.

### 4.8 · El refresco de capítulos

Al entrar en la portada, «Leyendo» o «Pendientes», y desde «Inicio» (`check_news()`, §7.2). «Finalizados», no.

- Un vínculo por obra, **el más adelantado**, y como mucho 12 peticiones por pasada, empezando por lo que lleva más sin mirarse. Lo mirado hace menos de 30 minutos no se pide, tampoco tras reiniciar (`checked_at`).
- **Antes se mira la portada, que ya está pagada**: lo que no sale en ella y se miró después de su novedad más antigua sigue igual. A quien abre la app dos veces al día le ahorra casi todo.
- Una lista vacía o más corta que la guardada no toca nada. Si nada ha cambiado, `mark_checked()` anota la hora sin esperar al disco.
- `MangaHub.update_union()` rehace la unión y el veredicto con todos los vínculos.

### 4.9 · Carátulas

`resources/images/manga/library/<obra>_<cuándo se creó>.jpg` (`MangaRecord.cover_name`) y `catalog/<sitio>_<huella del id>.jpg`. 🔴 **Nunca con las funciones de `utils.py`**: `one-piece.jpg` es del anime, y sus purgas borran lo que no está en la lista. `library/` no se borra sola; `catalog/`, a los 14 días sin usarse.

🔴 **El número de la obra no basta para nombrarla**: si se borra o se cambia `DB_Mangas.db`, la nueva vuelve a contar desde el 1 y hereda las carátulas de la otra. ✅ Pasó el 2026-12-25: *Kanojo, Okarishimasu*, la obra 2, salía con la de *Callate dragona malvada…*. Las que dejó la 0.6.0, solo con el número, **ni se usan ni se borran**: hasta la 0.8.0 se aprovechaban si no eran anteriores a la obra, pero copiar `resources/` les estrena la fecha, y la ajena volvía (**B25**).

Se recortan a 2:3 y no se amplían: las de LeerCapitulo miden 200 × 300. Un 403 o un 429 deja de pedirlas a ese sitio 30 minutos. A una obra guardada sin carátula se le busca una al enseñarla, y se ve en la visita siguiente. Si su sitio no la da, vale la de cualquiera de los demás (`ChapterRefresher`), y en la ficha sale en cuanto llega.

### 4.10 · Hilos

| Hilo | Cuántos | Vuelve a Tk |
|---|---|---|
| Abrir el modo manga | 1, una vez | `after(0, __on_manga_ready)` |
| Portada | 1 por sitio, como mucho uno a la vez. Después de entregar, y nunca antes, `keep_up()`: el sitio atiende de una en una, y le quitaría el turno | `MangaHub.post()` |
| Búsqueda | 1 por sitio | Igual, dentro del cerrojo de la búsqueda, para que lleguen en orden |
| Carátulas | 1 que reparte entre 4 | Igual |
| Refresco | 1 por sitio (`ProviderQueue`) | `after(0, …)` |
| Qué no enseñar (§1.11 y §1.12) | 1, mientras quede algo que averiguar | `MangaHub.post()`, solo si hay que quitar algo que se tiene delante |
| Guardar una preferencia: el último modo (`MainWindow`) y las de `MangaHub.remember()` | 1 por escritura, **sin** `daemon` | No |

Escriben en la BD desde un hilo solo `save_latest()` y `save_provider_state()`, que no leen antes de escribir. Todo lo demás, desde Tk.

### 4.11 · Medidas

✅ 2026-12-23, 4 núcleos, biblioteca de 18 obras, sin red.

| Medida | Resultado |
|---|---|
| Entrar por primera vez: el clic · lo tuyo a la vista | 67 ms · 454 ms, con un hueco máximo del bucle de 192 ms |
| Alternar, ya abierto: a manga · a anime | 109 · 148 ms |
| Primera visita: Favoritos · Leyendo · Pendientes · Finalizados · Buscar | 317 · 392 · 275 · 144 · 187 ms |
| Volver: portada · Favoritos · Leyendo · Pendientes · Finalizados · Buscar | 69 · 120 · 177 · 109 · 55 · 44 ms |
| Portada: ventanas de Tk · peticiones | 90 · 1, y las 6-12 carátulas que se ven |
| Ver las 89 obras de un día | 314 ms |
| Buscar por género, 59 obras en dos tandas | 470 ms el mayor hueco (en el anime, 307 con menos celdas) |

### 4.12 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| Un marco que abarca una fila que no existe (`rowspan=2`) | Mueve un píxel la fila de al lado: la columna del proveedor de «Viendo» | Solo se abarca si hay algo en la segunda fila |
| Leer los PNG de la barra en cada cambio de contexto | 50 ms de los 100 que costaba | Cada ítem conserva sus iconos por medio: la barra no se destruye ([regla R16](10-invariantes-y-trampas.md)) |
| Las carátulas de ManhwaWeb están en otros dominios (`img1mw.xyz`) | Mirando solo el dominio del sitio, parece que no pide ninguna | Contar también esos |
| La portada de LeerCapitulo no dice si es manga o manhwa | La tarjeta sale sin formato si no está en tu biblioteca | Se deja en blanco |

### 4.13 · Probarlo

`.claude/plan-manga/arnes/gui_manga.py`, sobre una caja de arena que llena `sembrar.py` y contra las respuestas guardadas (`cinta_manga.py`): `fotos`, `pereza`, `tardias`, `datos`, `refresco`, `primera` y `varios` se pueden lanzar a la vez; `tiempos`, `huecos` y `d18`, solos. `real` es el único que sale a la red.

---

## 5. La ficha de manga

### 5.1 · Las piezas

| Módulo | Qué es |
|---|---|
| `gui/manga/work.py` | `Work`: la obra abierta. Quién es, en qué sitios está, sus capítulos y lo leído. **Sin Tk**. Es quien decide si ya está en la biblioteca |
| `gui/manga/manga_window.py` | `MangaSheet`: la ficha. Compone las piezas de `components/` y traduce clics |
| `gui/components/chapter_list.py` | `ChapterList`: la lista entera en un lienzo. No sabe de bibliotecas ni de sitios |
| `gui/manga/reader_host.py` | `ReaderHost`: el lector dentro de la ventana, y de qué sitio salen las páginas |

Se abre siempre por `MangaHub`:

| Entrada | Para qué |
|---|---|
| `open_work(work_id, chapter=, ascending=, history=, read=, tab=)` | Algo de la biblioteca. Pinta lo guardado en el acto, con red o sin ella |
| `open_found(infos, chapter=, read=, history=, tab=)` | Algo que ha dado un sitio. Si ya está guardado, abre **su fila** |

Con `read=True`, cualquiera de las dos abre además ese capítulo en el lector. Lo hacen los botones que dicen por dónde seguir («Seguir leyendo», «Capítulo 49 →», «Seguir por el 49», «Empezar») y los capítulos de la portada.

### 5.2 · La identidad

🔴 **La ficha trabaja con la fila de la biblioteca, venga de donde venga el clic** ([trampa 13](10-invariantes-y-trampas.md)). `Work` la busca dos veces: al abrir, con lo que da el listado, y al llegar la ficha completa, con `WorkIndex.find(thorough=True)`, que ya tiene todos los títulos y los autores. ✅ 37 comprobaciones: la misma obra
abierta desde la portada, desde el otro sitio, con otro nombre y con un id cambiado, y los ocho cambios de estado, sin una fila de más.

- **Abrir no crea nada.** La fila nace con el primer estado o el primer capítulo marcado, con todos los sitios que ya se conozcan.
- **Lo dudoso se pregunta en la ficha**: «¿Es la misma que «Jujutsu Kaisen», que tienes en Finalizados?». «No, es otra» se guarda en `rejected_links` (`reject_link()`) y no se vuelve a preguntar. Si se pulsa un estado sin contestar, pregunta un diálogo, y cancelar no guarda nada.
- **Una fila sin estados** es una obra empezada sin guardar. La ficha dice «Sin guardar» y por qué sale en la portada, con «Quitarla».
- Marcar un capítulo de una obra sin ningún estado la pone en «Leyendo», como en el anime ([trampa 5](10-invariantes-y-trampas.md)).

### 5.3 · Completarse sola

La primera ficha que contesta se pinta ya; las demás llegan detrás y solo añaden filas.

| Al abrir | Peticiones |
|---|---|
| Una que no conocíamos | 1 a su sitio (2 si da los capítulos aparte) y, en cada uno de los demás, una búsqueda y, si aparece, su ficha. ✅ Con los seis, entre 12 y 14 |
| Una guardada | 1 por sitio que lleve más de 30 minutos sin mirarse, y la búsqueda donde no se sepa si está. Donde no estaba no se repite en 7 días |
| Volver a abrirla, o «← Volver a …» | Ninguna: `MangaCatalog` recuerda las 12 últimas fichas durante 30 minutos |

- `MangaCatalog.find_in_site()` solo acepta lo que `same_work()` da por la misma, y lo comprueba otra vez con la ficha completa. Si la búsqueda da cinco resultados o menos y ninguno casa, mira la ficha del primero: el sitio puede conocerla por un título que en el listado no enseña.
- Un título disfrazado («Solo L3vel1ng») no se busca: se usa el primer alternativo que se pueda escribir.
- Lo que llega se guarda aunque la ficha ya se haya cerrado: la petición está hecha.
- `ChapterRefresher.update_link()` y `add_link()` son los únicos caminos por los que se escribe un vínculo desde la red. Avisan a las vistas y a la ficha abierta.

**«En 5 sitios ›»**, junto al proveedor, abre «Dónde está» (`site_list.py`): qué tiene cada sitio, cómo la llama y, si se ha confundido con otra, **«No es la misma»**. Separa ese vínculo, lo recuerda (`rejected_links`) y no toca lo leído; se puede volver a juntar. El que sirve la ficha no se separa. No sirve para elegir de dónde se lee.

**«Relacionados»** sale si MangaDex dice qué obras tienen que ver. Solo las que anuncia en español, sin las de aficionados. Abrir la ficha no cuesta nada más; la pestaña, una petición, por las carátulas. ⚠️ No se guardan: en una obra mirada hace menos de 30 minutos y tras reiniciar la aplicación, la pestaña no sale.

Si el sitio de la ficha no dice la sinopsis, los géneros o los autores, se ponen los de otro.

### 5.4 · La lista de capítulos

Una fila por capítulo, sin corte: nombre, estado e interruptor. El estado dice, por este orden, «Siguiente para ti · por el 42 %», por dónde se dejó uno a medias, «Nuevo · ayer» o «Sin leer»; detrás, el sitio si no es el de la ficha, el grupo y si solo está en la web oficial. Uno leído no dice nada: ya lo cuenta el interruptor.

- **Los huecos son una fila de aviso**: «Faltan 33 capítulos, del 679 al 711. No los tiene ningún sitio». Mientras se pregunta a los demás dice que se están buscando, y si alguno no ha contestado, que no los tiene ninguno de los que sí.
- **«Nuevo»** es lo posterior a lo último que viste o, entre los tres últimos, lo que salió hace menos de 14 días. Si ese día hay cinco o más con la misma fecha, no cuenta: es una carga masiva del sitio.
- **El interruptor marca hasta ahí**, por número, y ofrece «Deshacer»; apagarlo es solo ese capítulo. Uno sin número se marca solo.
- **Orden**: de mayor a menor, salvo que vayas por la primera mitad o entres por «Empezar».
- «Ir al capítulo…» entiende lo mismo que las claves: `1017,5`, `cap. 12`.
- Teclado: flechas, Entrar para leer, Espacio para marcar, RePág, AvPág, Inicio y Fin.

🔴 **El lienzo no mide lo que la lista.** One Piece son 66 000 px y una ventana de Windows no pasa de 32 767. Mide lo que cabe, y `_PageScroll` une su desplazamiento con el de la página: hacia abajo se mueve la página y, cuando no da más, la lista; la barra de la página mide las dos cosas. Para eso ocupa el
`yscrollcommand`, el `command` de la barra y la rueda de la ventana **mientras la pestaña está a la vista**, y los devuelve al irse. 🔴 Son comandos de Tcl registrados a mano y borrados a mano: `content_frame` vive toda la sesión, y con `configure(yscrollcommand=función)` retendría la lista para siempre ([regla R18](10-invariantes-y-trampas.md)).

⚠️ **`deactivate()` hay que llamarlo a mano al cambiar de pestaña**: esconder un marco no manda `<Unmap>` a sus hijos.

**El botón grande solo sale si la obra está empezada** («Continuar por el 49 · 42 %»). Sin empezar no hay ninguno: se entra por la lista (decisión del usuario, 2026-12-23).

**«Te puede interesar»** pregunta al sitio elegido si da para recomendar: filtra por algún género de la obra, ordena por popularidad y tiene catálogo (`LARGE_CATALOGUE`). Si no, al primero registrado que cumpla, y si no hay ninguno, al que al menos filtre. Hoy, con LeerCapitulo elegido recomienda ManhwaWeb: LeerCapitulo solo ordena de la A a la Z y daría siempre los
mismos títulos. **Por qué géneros** se empieza y cómo se cambian es común con el anime: [03 §17](03-flujos-de-ejecucion.md). Cuentan como «del sitio» los géneros que le ponga cualquiera de los que tienen la obra, no solo el principal.

**El tipo de obra** (Todos · Manga · Manhwa · Manhua) se elige a la derecha de los géneros, debajo de la raya, si el sitio tiene `Capability.FORMATS`. ✅ Hace falta porque ManhwaWeb ordena por popularidad y sus 30 primeras son 27 manhwa, 3 manhua y ningún manga.

- 🔴 **Filtra el sitio, no nosotros** (`search_by_genres_and_order(…, work_format)`): cribar lo que llega dejaría la vista vacía.
- Lo elegido vale para las demás fichas **hasta cerrar la aplicación** (`MangaHub.recommended_format`); no se guarda.
- Que no haya ninguna es una respuesta buena: MangaDex no tiene manhwa que sea drama y seinen. Por eso la búsqueda que recibe `RecommendationsTab` da `[]` si no hay y `None` si ha fallado, y solo lo segundo ofrece «Reintentar».
- ManhwaWeb lleva los *one-shot* aparte: salen con «Todos», no con «Manga».

### 5.5 · Leer

Pulsar una fila, «Continuar por el…» o un capítulo de la portada abre `MainWindow.show_reader_frame()`: el panel ocupa la columna y la ficha se esconde debajo, sin destruirse. Las páginas se piden **ahí**.

`ReaderHost` prueba las versiones del capítulo en orden, cada una una vez: la de la ficha y luego las demás. Pasa a la siguiente si el sitio no da las páginas o si sus dos primeras imágenes no llegan, y lo dice: «LeerCapitulo no responde. Seguimos en ManhwaWeb». Si no queda ninguna, una tarjeta explica por qué y ofrece el navegador; **no lo abre por su
cuenta**. Se abre por donde se dejó y, si el otro sitio lo reparte en otras páginas, a la misma altura.

Lo demás, en §2b.

### 5.6 · Hilos

| Hilo | Cuántos | Vuelve a Tk |
|---|---|---|
| Primera ficha de una obra nueva | 1 | `MangaHub.post()` |
| Completarla | 1 por sitio | Igual |
| Páginas de un capítulo | 1 | Igual, con número de petición |
| Si otro sitio lo tiene en páginas sueltas (§2b.6) | 1 por visita | `MangaHub.post()` |
| Los tomos (`get_volumes()`), las carátulas de «Relacionados» y volver a juntar un sitio | 1 cada uno | Igual |
| El puente (`MediaBridge`) y su búsqueda a mano | 1 por búsqueda | Igual |
| Los géneros de la obra, al abrir «Te puede interesar» (`MediaBridge.look_up()`) | 1 | `after(0, …)`; si tarda 2,5 s, no se espera |
| Carátula que no estaba en disco | 1 (`SheetPoster`) | `after(0, …)` |
| El lector | Los de §2.5 | — |

### 5.7 · Medidas

✅ 2026-12-23, 4 núcleos, sobre una copia y sin red. En los sitios reales, tres obras nuevas se abrieron y se completaron en 3-4 s, con 3 páginas pedidas cada una.

| Medida | Objetivo | 100 % | 125 % |
|---|---|---|---|
| Abrir la ficha guardada: Kusuriya · One Piece (1 280 filas) | — (en el anime, ~745 ms) | 388 · 428 ms. ✅ En cinco sitios (5 078 capítulos): 398 · 432 | 457 · 528 ms |
| De eso, la lista de One Piece | ≤ 150 ms | ~65 ms | — |
| Paso de dos filas: p95 (máx) | ≤ 16 ms | 6,5 (8,5) | 7,5 (14,1) |
| Saltar a cualquier capítulo (máx) | — | 8,6 (17) | 9,9 (18) |
| Marcar un capítulo de 1 202, con su escritura | — | 126 ms | 137 ms |
| Ventanas de Tk de la ficha | ~120 en el diseño | 145 | 145 |
| Tras 50 fichas y 10 lecturas: ventanas · MB | no crecen | 529 → 531 · 93,4 → 90,7 | 529 → 531 · 96,2 → 94,3 |

Las dos ventanas de más son el marco del lector, que se crea la primera vez y se queda.

### 5.8 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| Una barra de progreso indeterminada destruida en marcha | Su animación sigue llamando a un widget que no existe | `stop()` antes de destruirla |
| Pintar la barra de CustomTkinter llama a `update_idletasks()` | Cada `set()` obliga a colocar todo lo pendiente | Solo si el valor cambia |
| Al entrar en un lienzo, Tk manda `<Enter>` y no `<Motion>` | La fila por la que se entra no se enciende hasta mover otra vez el ratón | Los dos, al mismo manejador |
| Hay grupos con letras de adorno («𖤐 𝕯𝖆𝖗𝖐 𝕷𝖊𝖌𝖊𝖓𝖉𝖘 𖤐») | Cuadraditos | `group_name()`: las pasa a letras corrientes y quita lo que Windows no sabe pintar |

Y de Tk: `unbind()` ([trampa 42](10-invariantes-y-trampas.md)), los 32 767 px (43) y la rejilla vacía (45).

### 5.9 · Probarlo

`.claude/plan-manga/arnes/gui_ficha_manga.py`, sobre una caja de arena y sin red: `fotos`, `identidad`, `lista`, `leer` y `red` se pueden lanzar a la vez; `tiempos` y `raton`, solos: el segundo mueve el puntero de verdad. `real` sale a los dos sitios.

Los seis sitios juntos, en `gui_sitios.py`: `union`, `relocalizar`, `separar`, `buscar`, `generos`, `tiras`, `completa`, `apagado` y `fugas`, sin red; `real`, con ella.

---

## 6. El puente: del anime a su manga y vuelta

Un panel a la derecha de las dos fichas, «El manga» y «El anime». Abrir una ficha **no pregunta nada**: se busca al pulsar, una vez, y se recuerda.

### 6.1 · Las piezas

| Módulo | Qué es |
|---|---|
| `APIs/metadata/anilist.py` | `AniListClient` y `MediaNode`: lo único que sabe hablar con AniList. Lo crea `MainWindow` y vale para los dos medios ([regla R31](10-invariantes-y-trampas.md)); la obra que se pide trae sus géneros y etiquetas. Una petición cada 2,1 s; si pide esperar, se le hace caso. Lo preguntado no se repite en la sesión |
| `APIs/metadata/bridge_rules.py` | Las reglas, **puras**: qué manga es el de un anime, qué anime el de un manga, y reconocer un manga por su título. Un anime, en `identity_rules.py`, sin nada del manga |
| `gui/manga/media_bridge.py` | `MediaBridge`: hilos, sitios y biblioteca. Sin interfaz. Es de `MangaHub` |
| `gui/manga/bridge_sides.py` | `MangaSide` y `AnimeSide`: traducen lo que sabe el puente a lo que pinta el panel, y los clics |
| `gui/components/counterpart_panel.py` | `CounterpartPanel`: solo pinta. No importa nada del manga, porque va en la ficha del anime |
| `gui/components/pick_popup.py` | La tarjeta para elegir otra o buscarla a mano |

`MainWindow.fill_manga_panel()` conecta el de la ficha del anime. 🔴 **No carga nada del manga** hasta que se pulsa «Buscar el manga», o si ese anime ya se cruzó otro día: eso lo mira `is_manga_known()`, que abre `DB_Mangas.db` en modo de solo lectura.

### 6.2 · Cómo se encuentra

🔴 **Por identificador y relaciones, nunca por parecido entre un anime y un manga**: `title_similarity()` da 0 entre «X 2nd Season» y «X» ([regla R19](10-invariantes-y-trampas.md)).

**Del anime al manga**

1. El `malId` que AnimeAV1 ya trae en la ficha → AniList. Si no lo hay (JKAnime), por título, con el año para desempatar.
2. De lo que cuelga de él: `SOURCE`, si no `ALTERNATIVE`, si no `ADAPTATION`. Fuera novelas y derivados.
3. Si no cuelga ninguno, se sube a la temporada anterior, tres veces como mucho.
4. Con varios, el que se llama como el anime sin su temporada. Si no hay uno solo, elige el usuario.
5. Dónde se lee: primero en la biblioteca y luego sitio a sitio, en el orden de preferencia, **hasta que uno lo tenga**. La ficha se completa sola con los demás (§5.3).

**Del manga al anime**: la serie más antigua que se llame igual y esté estrenada. Las demás, en «Otra temporada». 🔴 Si otra tiene **vez y media más público** que la primera no es una continuación, sino otra versión, y se pregunta: a una segunda temporada siempre la sigue menos gente. ✅ Separa las dos *Fullmetal Alchemist*, *Hunter × Hunter* y *Fruits Basket*, y no *Overlord*, *Kimetsu* ni *Dragon Ball*. Un resultado solo vale si coincide su id de MyAnimeList; si falta alguno de los dos, si el año no se va en más de uno o no se sabe.

✅ 19 de 19 animes con el `malId` y 15 de 15 mangas al revés; por título, 16 de 19, y los otros tres dicen que no se sabe. **Ningún cruce equivocado.** ⚠️ La regla del público se escribió viendo esos casos.

### 6.3 · Cuatro finales

| Final | Qué dice | ¿Se guarda? |
|---|---|---|
| Encontrado | La obra, por dónde vas y «Seguir leyendo» / «Leer el manga» | Sí |
| Varios | «Hay tres. El que elijas será el de siempre» | Sí |
| No hay | «No tiene manga» · «No está en español» · «Aún no se ha estrenado» · «No está en los proveedores» | Sí. «No tiene», 30 días |
| No se ha podido saber | Quién no contesta, y «No significa que no haya manga» | 🔴 **No** |

La carátula y el título abren la ficha; el botón sigue donde ibas, en el lector o en el episodio. «← Volver a …» vuelve a la misma pestaña y sin red.

Con menos de 990 px de ficha (`Metrics.SHEET_SIDE_MIN_W`), el panel pasa **debajo, tumbado**.

Cómo se reparte la cabecera alrededor de la carátula, y los estados que van encima, es igual en las dos fichas:
[06 §8](06-gui-y-vistas.md).

### 6.4 · Qué se guarda y cómo se corrige

`MEDIA_LINKS`, una fila por pareja. Un manga se nombra `al:<id de AniList>`, `work:<fila>` o `at:<sitio>:<id>`; `none` es que no hay. Un anime conocido solo por AniList va sin proveedor y con `al:<id>` hasta que se sabe dónde se ve.

- **Hay dos «principales»**: `is_primary`, el manga que enseña la ficha de ese anime, e `is_main_anime`, el anime que enseña la de ese manga. Cada una solo se cambia desde su lado.
- 🔴 **Lo que elige el usuario (`origin = "user"`) no lo pisa nada.** «No es éste» deja además la pareja mala como `rejected`: ni se enseña ni vuelve sola.
- Al guardar un manga que ya estaba cruzado no hay que tocar nada: se reconoce por su sitio o por su id.

### 6.5 · La identidad de lo guardado

Al guardar una obra, o al abrir una guardada, `MediaBridge.identify()` la busca en AniList: por id si se sabe, y si no por título, con todos los que le dan sus sitios. **Una petición**, que vale 7 días; si no la reconoce, no se vuelve a buscar en 30. Se hace cuando ya han contestado los sitios, porque MangaDex da el id gratis. ✅ 18 de 18 obras.

### 6.6 · Pasar de un medio a otro

`MainWindow.enter_media()` cambia de medio **sin enseñar ninguna vista ni pedir la portada**; ninguna queda marcada en la barra, salvo «Inicio» si se abre desde allí. La portada de anime que falte se pide al ir a verla. Mientras llega la ficha, la página dice «Abriendo «X»…» y deja volver; si no se puede abrir, vuelve sola.

### 6.7 · Peticiones y medidas

| ✅ Gesto | Peticiones |
|---|---|
| Abrir una ficha de anime | Las de siempre |
| Cruzar un anime cuyo manga no tienes | **3**: AniList, una búsqueda y una ficha. Unos 2 s con red |
| …si ya lo tienes | 1 |
| Un manga cuyo anime no tienes | 3; 4 si solo se encuentra por el título inglés |
| Volver a abrir algo cruzado, también tras reiniciar | 0 |
| La primera vez de todas, si nunca se ha entrado en el modo manga | 15 más a LeerCapitulo (§1.4): lo dice el panel |
| ⚠️ Un manga que no tiene ningún sitio | Hasta 11, una vez |

Abrir la ficha de anime: 718 ms en `develop` y 729 con el panel. 31 idas y vueltas: ni una ventana de Tk de más.

### 6.8 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| En la ficha de AnimeAV1 hay varios `malId`: los de los géneros y el del formato | Todos los dramas enlazan con el mismo anime, sin un error | El que va detrás de su `slug` |
| AniList solo da `SOURCE` con `relationType(version: 2)` | La novela llega como `ADAPTATION` | Siempre la versión 2 |
| AnimeAV1 no encuentra *Fullmetal Alchemist* por su título japonés | «No está en los proveedores» | Segundo intento con el inglés |
| Casi nadie llama a un manhwa por su nombre romanizado | «Na Honjaman Level Up» no sale | Si el original es coreano, se busca el inglés |
| El mismo anime se cruza desde su ficha y desde la del manga | La 2.ª temporada, repetida en la lista. **Solo se vio con red** | `animes_of()` enseña cada uno una vez |

### 6.9 · La puerta: capítulo ↔ episodio

No está hecho. **Falta un dato**: en qué capítulo acaba cada temporada. Lo publica MangaUpdates en el campo `anime` de su ficha (`"end": "Vol 8, Chap 40 (S1) / Vol 17, Chap 85 (S2)"`), y su id ya se guarda en `MANGAS.mangaupdates_id` cuando lo da MangaDex. Lo demás está: `MEDIA_LINKS` dice qué anime es, `chapter_key("86")` da la clave y `open_work(chapter="86")` abre la ficha por ahí. ⚠️ Es texto libre, la numeración no siempre casa, y MangaUpdates pide un `User-Agent` con contacto.

### 6.10 · Probarlo

`.claude/plan-manga/arnes/`: `puente13.py informe`, las reglas contra las respuestas guardadas. `gui_puente.py`, la app: `cruces`, `ida`, `vuelta`, `corregir` (y otra vez con `--sigue`, tras reiniciar), `caida`, `identidad`, `pereza`, `reparto` y `fugas`, sin red y a la vez; `real`, con ella.

---

## 7. «Inicio»: lo tuyo de los dos medios

Lo primero que se ve al arrancar, para todos. Es **una vista para los dos medios** y no cambia el que está puesto: solo lo hace abrir algo del otro.

### 7.1 · Las piezas

| Módulo | Qué es |
|---|---|
| `gui/start_view.py` | `StartView`: junta lo de las bibliotecas que haya y lo pinta. **No importa nada del manga**: recibe su fuente con `add_library()` |
| `gui/components/start_boards.py` | `ResumeBoard`, `NewsBoard` y `PendingBoard`: las tres partes, en tres lienzos |
| `gui/components/canvas_board.py` | `CanvasBoard`: la base de los lienzos de tarjetas (escala, tema, resalte, clic). También la de `ReleaseSection` (§4.5) |
| `gui/episode_news.py` | `EpisodeNews`: hasta qué episodio conocías cada anime |
| `LibrarySource.start_content()` | Lo que pone cada biblioteca: `StartContent`, con las frases hechas. `check_news()` mira si ha salido algo de lo que se sigue |

### 7.2 · El arranque

🔴 **«Inicio» no espera a la red.** `MainWindow.__open_libraries()` lee lo guardado en un hilo → `__on_libraries_open()` coloca la barra y pinta → `__request_home()` pide la portada del medio en uso → su respuesta llega a `StartView.set_connection()` → si han contestado, `check_news()` de cada biblioteca.

- **El manga se abre antes de pintar solo si hay alguna obra** (`has_mangas()`, que mira la BD en modo de solo lectura) o si es el medio en uso. Cuesta ~0,2 s. A los demás se les prepara después (§4.3) y ven una invitación.
- Ya no hay pantalla de carga con GIF: si tarda más de 0,4 s, dice «Abriendo tu biblioteca…».
- La portada del anime se ve al ir a ella; si aún no ha llegado, «Pidiendo los estrenos…».

### 7.3 · Qué sale en cada parte

| Parte | Qué entra | Orden | El clic |
|---|---|---|---|
| Sigue donde lo dejaste (6) | Anime en «Viendo», o abierto hace poco y sin sección excluyente, con algo por ver. Manga abierto alguna vez, o en «Leyendo», con algo por leer | `last_opened_media`; detrás, lo demás, por turnos entre los dos medios | El episodio que toca · el lector, por su página |
| Ha salido algo nuevo (3 por medio) | Lo de «Viendo» / «Leyendo» y «Pendientes» | Lo que sigues delante | La ficha |
| Pendientes de empezar (las que quepan) | «Pendientes», sin lo que ya sale arriba | El de esa pestaña, por turnos | La ficha |

La ✕ sale en lo empezado **sin guardar**: `set_resume_hidden()`, que no borra por dónde ibas.

### 7.4 · «Nuevo» es nuevo para ti

- **Manga**: los números mayores que `seen_until` y sin leer.
- **Anime**: `seen_anime_episodes`, en `USER_SETTINGS`: el **último número de episodio** que había al abrir la ficha, por `anime_id`. `DB_Animes.db` no se toca.
- 🔴 De un anime del que no se sabe nada, lo que hay hoy **se da por conocido** (`note_known()`), y hay que anotarlo **antes** de refrescarlo. Por eso la primera vez no se anuncia nada, ni al mudar una fila a otro sitio.
- Lo que deja de seguirse se olvida. Abrir la ficha lo apaga (`mark_seen()`), pero los episodios de otro proveedor no cuentan.

### 7.5 · Nada se mueve

🔴 Lo que llega de la red cambia textos y sellos **en su sitio**: ni el alto de nada, ni qué tarjetas hay, ni su orden. Lo que no quepa así —una obra que estaba al día y vuelve a tener algo— se ve en la visita siguiente. El alto de las novedades se decide **al pintar** (`news_rows`: las filas que hagan falta, una como poco) y no cambia hasta la visita siguiente: si llegan más, sale «y 2 más». Solo mueven algo la franja de «Sin conexión» y lo que hace el usuario.

La firma de la vista es lo **pintado**, no lo leído: si no coinciden, al volver se rehace.

### 7.6 · Peticiones

| ✅ Quién | Al arrancar |
|---|---|
| Solo anime | Las de la 0.6.0 y, a los 5 s, las del manga (§4.3) |
| Los dos medios | Las de su medio y, detrás, lo que se sigue **del otro**, que antes se miraba al entrar en él: una por anime, o una portada y 12 obras como mucho |

Lo de siempre: 30 minutos sin repetir, y el manga lo recuerda entre sesiones (`checked_at`).

**Sin conexión**: lo dicen los tres sitios de anime, o el de la portada de manga si no contesta. Entonces no se pregunta a nadie más: dos fallos darían por caído a cada sitio media hora. «Reintentar» los perdona a todos (`forget_failures()`).

### 7.7 · Medidas

✅ 2026-12-25, 4 núcleos, sin red, alternando con la 0.6.0. Desde que se empieza a crear la ventana hasta ver la primera vista:

| | 0.6.0 | Con «Inicio» |
|---|---|---|
| Solo anime | 1,6 s | **0,9 s** |
| Los dos medios, en anime | 1,5-1,9 s | **0,9-1,2 s** |
| Los dos medios, en manga | 1,2 s | 1,0-1,2 s |
| Solo anime, con 400 ms por petición | 2,5 s | **0,8 s** |
| Ventanas de Tk | 356 (276 en manga) | 243 |
| Peticiones: solo anime · los dos, en anime · los dos, en manga | 41 · 41 · 27 | 41 · 51 · 46, sin imágenes en los dos últimos |

⚠️ El `.exe` y el disco en frío, sin medir. Con red, ✅ una vez: 45 páginas, ningún rechazo.

### 7.8 · Trampas

| Trampa | Síntoma | Qué se hace |
|---|---|---|
| `CTkFrame` ya tiene `_canvas` y `_draw` | Heredar de él con esos nombres pisa su fondo | En `CanvasBoard` son `_board` y `_paint` |
| Supermuestrear entero el fondo de una tarjeta | 25 ms cada tamaño | Solo las esquinas; lo de en medio se estira |
| Tk atiende lo que llega de un hilo antes que a dibujar | Con la red rápida, 35 respuestas delante de la primera pantalla | `HOME_REQUEST_DELAY_MS`: la red se pide con «Inicio» ya dibujado |
| Con el equipo muy cargado, el bucle de Tk empieza más de 1 s después que el hilo de arranque ([regla R26](10-invariantes-y-trampas.md)) | La ventana, tapada para siempre | El hilo insiste (`STARTUP_ATTEMPTS`) |
| Mirar lo que se sigue con cada portada que llega | Cambiar de proveedor pide de más | `set_connection()` solo lo hace al conectar |
| Reintentar y que falle igual: para la firma no ha cambiado nada | El botón se queda en «Probando…» | `set_connection()` rehace la franja aunque el motivo sea el mismo |

### 7.9 · Probarlo

`.claude/plan-manga/arnes/gui_inicio.sh`: `seguir`, `nuevo` (y su reinicio), `calma`, `mudanza`, `pereza`, `caida`, `navegar` y `fugas`, sin red y a la vez; `gui_inicio.py fotos`, las capturas. `arranque.py`, los tiempos, a solas.
