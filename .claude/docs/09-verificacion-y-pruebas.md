# 09 — Verificación y pruebas

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código |
| **Cubre** | procedimiento; scripts ejecutados el 2026-07-28 contra el código de `src/` |

Procedencia: ✅ verificado en ejecución · 📖 leído en código · ⚠️ sin verificar.

> **No hay suite de tests, ni linter, ni formateador.** `TESTS/` está en `.gitignore` y contiene
> ejemplos de terceros y scripts sueltos de scraping — **no es del proyecto**. No inventes comandos de
> test ni tomes `TESTS/` como referencia.

---

## 0. Reglas inquebrantables

1. 🔴 **`DB_Animes.db` y `DB_Mangas.db`, en `resources/DB/`, son las bibliotecas reales del usuario.** Nunca escribas en
   ellas desde un script. Cópiala al scratchpad y **parchea `get_resource_path`** (§3).
2. 🔴 **Los scripts desechables van al scratchpad**, nunca al repositorio.
3. 🟡 **Sé educado con los sitios scrapeados**: 1-2 llamadas por método, en serie, con `sleep(2)`.
   Es verificación, no benchmarking.

---

## 1. Arrancar la app

```powershell
cd "D:\Proyectos Python\BibliotecaAnime"
biblio_anime_env\Scripts\python.exe src/app.py
```

🔴 **Esto abre las bibliotecas reales, y el arranque escribe en ellas**: el refresco actualiza la columna `episodes`
([§6](#6-prueba-de-humo-con-gui)). Para una prueba, la copia de [§6j](#6j-medir-fugas-de-memoria-widgets-e-imágenes-2026-10-21).

📖 Debe lanzarse **como script**: eso pone `src` en `sys.path` y hace funcionar los imports absolutos.
`python -m src.app` **no** funciona. El cwd es irrelevante (`get_resource_path`), pero los ejemplos de
este documento asumen la raíz del repo.

`.vscode/launch.json` y `tasks.json` ya lo lanzan con el intérprete de `biblio_anime_env/`.

✅ **Resultado esperado** (2026-12-25): en ~1 s, la ventana «**Mi Biblioteca**» con la barra lateral e «Inicio» pintado con lo
guardado. Los estrenos y las novedades llegan después. En consola puede salir:

```
No se pudo borrar la imagen Chi.: [WinError 2] El sistema no puede encontrar el archivo
especificado: '…\resources\images\recent_animes\Chi.'
```

⚠️ Ese aviso es un fichero huérfano preexistente en la caché ([03 §9](03-flujos-de-ejecucion.md)); no
indica un fallo del arranque.

---

## 2. Probar los proveedores sin GUI

Guarda como `<scratchpad>\v1_providers.py`:

```python
# Verificacion: proveedores contra el sitio real. Peticiones en serie, con pausas.
import sys, time
sys.path.insert(0, r"D:\Proyectos Python\BibliotecaAnime\src")

from APIs.anime.jkanime.jkanime import JKAnimeSingleton
from APIs.anime.animeav1.animeav1 import AnimeAV1Singleton
from APIs.common.models import AnimeGenreFilter, AnimeOrderFilter

def show(label, obj, n=3):
    print(f"\n=== {label} ===")
    if isinstance(obj, tuple):
        lst, last = obj; print(f"  last_page={last}"); obj = lst
    print(f"  len={len(obj)}")
    for x in obj[:n]: print("   ", x)

for name, prov in (("AnimeAV1", AnimeAV1Singleton()), ("JKAnime", JKAnimeSingleton())):
    print(f"\n############ {name} ({prov.BASE_URL}) ############")
    probe = "one-piece"
    try:
        show("get_recent_animes", prov.get_recent_animes())
    except Exception as e: print("  EXC:", type(e).__name__, e)
    time.sleep(2)

    info = prov.get_anime_info(probe)
    print(f"\n=== get_anime_info({probe}) ===")
    if info:
        print("   title   =", repr(info.title))
        print("   poster  =", repr(info.poster))
        print("   synopsis=", repr((info.synopsis or "")[:100]))
        print("   genres  =", info.genres)
        print("   n_eps   =", len(info.episodes or []))
        print("   ORDEN   :", [e.id for e in (info.episodes or [])[:3]], "…",
                              [e.id for e in (info.episodes or [])[-3:]])
    time.sleep(2)

    show("search_animes_by_query('naruto',1)", prov.search_animes_by_query("naruto", 1))
    time.sleep(2)
    show("search_by_genres_and_order", prov.search_animes_by_genres_and_order(
        [AnimeGenreFilter.ACCIÓN, AnimeGenreFilter.AVENTURA],
        AnimeOrderFilter.ALFABÉTICAMENTE.value, 1))
    time.sleep(2)
    show(f"get_anime_episode_servers({probe}, 1)", prov.get_anime_episode_servers(probe, 1), n=8)
    time.sleep(2)
```

```powershell
$env:PYTHONIOENCODING="utf-8"
biblio_anime_env\Scripts\python.exe <scratchpad>\v1_providers.py
```

✅ **Línea base** (AnimeAV1, del 2026-07-28; JKAnime, del 2026-08-06, [05 §2](05-proveedores-y-scraping.md)). AnimeFLV ha
cerrado y no se prueba:

| Método | AnimeAV1 | JKAnime |
|---|---|---|
| `get_recent_animes` | 20 | 49 |
| `get_anime_info` | 1171 eps, **ascendentes** | 1172 eps, **ascendentes** |
| `search_animes_by_query("naruto")` | 19, `last_page=1` | sin medir; `last_page=1` y 30 como mucho |
| `search_by_genres_and_order` | 20, `last_page=50` | 30, `last_page=58`: de dos géneros usa solo el primero |
| `get_anime_episode_servers` | **5** | **3**, varía por episodio |

`PYTHONIOENCODING=utf-8` es necesario o la consola de Windows peta con los títulos y tildes.

---

## 3. Probar la persistencia — **sobre una copia**

El truco clave: **parchear `get_resource_path` antes de importar la persistencia**, y verificar con
un `assert` que la ruta apunta al sandbox.

```python
import os, shutil, sqlite3, sys

REPO    = r"D:\Proyectos Python\BibliotecaAnime"
SCRATCH = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(SCRATCH, "sandbox")
os.makedirs(os.path.join(SANDBOX, "resources", "DB"), exist_ok=True)

REAL_DB = os.path.join(REPO, "resources", "DB", "DB_Animes.db")
COPY_DB = os.path.join(SANDBOX, "resources", "DB", "DB_Animes.db")
if os.path.exists(REAL_DB):
    shutil.copy2(REAL_DB, COPY_DB)          # ← COPIA, nunca la original

sys.path.insert(0, os.path.join(REPO, "src"))

# --- Redirigir get_resource_path ANTES de importar la persistencia ---
import utils.utils as u
u.get_resource_path = lambda rel: os.path.normpath(os.path.join(SANDBOX, rel))
import dataPersistence.animesPersistence as dp
dp.get_resource_path = u.get_resource_path          # ← el import 'from' ya copió el símbolo

from dataPersistence.animesPersistence import AnimesPersistence, AnimeRecord, AnimeStatus
from APIs.common.models import AnimeInfo, EpisodeInfo

p = AnimesPersistence()
assert SANDBOX in p.path_db, "ABORTADO: apuntaría a la BD real"   # ← red de seguridad
p.start()

# Esquema real
con = sqlite3.connect(p.path_db)
print([c[1] for c in con.execute("PRAGMA table_info(ANIMES)")] == AnimesPersistence.FIELDS)
con.close()

TEST_ID = "__test-anime-doc__"
info = AnimeInfo(id=TEST_ID, title="Prueba", poster="http://x/p.jpg", synopsis="s",
                 genres=["accion"], episodes=[EpisodeInfo(id=i, anime=TEST_ID) for i in range(1, 11)])

# 1. Alta + exclusión mutua
p.update_anime_to_watching(info)
def flags(t):
    r = p.get_anime_by_anime_id(TEST_ID)
    print(f"{t:<28} fav={int(r.is_favourite)} w={int(r.is_watching)} "
          f"f={int(r.is_finished)} p={int(r.is_pending)}")
flags("watching"); p.update_anime_to_finished(info); flags("finished")
p.update_anime_to_pending(info);  flags("pending")
p.update_anime_to_not_finished(TEST_ID); flags("not_finished")

# 2. Round-trip de watched_episodes discontinuos
p.update_watched_episodes(TEST_ID, {1, 2, 3, 5, 9})
con = sqlite3.connect(p.path_db)
print("RAW:", con.execute("SELECT watched_episodes, last_watched_episode FROM ANIMES "
                          "WHERE anime_id=?", (TEST_ID,)).fetchone())
con.close()
print("leído:", sorted(p.get_watched_episodes(TEST_ID)))

# 3. Round-trip de episodes: ¿mismo orden?
r = p.get_anime_by_anime_id(TEST_ID)
print("entrada:", [e.id for e in info.episodes], "→ leído:", r.episodes)
```

✅ **Resultados del 2026-07-28** — la línea base a comparar:

| Comprobación | Resultado |
|---|---|
| Orden de columnas == `FIELDS` | **`True`** |
| Exclusión mutua watching/finished/pending | **respetada en las 8 transiciones** |
| `FAVOURITE` independiente | **sí** |
| `{1,2,3,5,9}` → BD | **`[[1, 3], [5, 5], [9, 9]]`**, `last_watched = 9` |
| `set()` → BD | `[]`, `last_watched = 0` |
| `episodes` entrada `[1..10]` → leído | **`[10..1]`** — ⚠️ **NO conserva el orden** |
| `update_watched_episodes` sobre inexistente | `False` |
| `update_anime_episodes` sobre inexistente | ⚠️ **`True`** (no mira `rowcount`) |

---

## 3b. Probar una migración de esquema

🔴 **Sobre una copia de la BD real, nunca sobre `resources/DB/DB_Animes.db`.** El patrón es
independiente de la GUI: se instancia `AnimesPersistence` sin pasar por `__init__` y se le inyecta la
ruta de la copia.

```python
import os, shutil, sqlite3, sys
sys.path.insert(0, r"D:\Proyectos Python\BibliotecaAnime\src")
from dataPersistence.animesPersistence import AnimesPersistence, AnimeField
from utils.db.sqlite import SqlUtils, TableSchema

shutil.copy(r"D:\Proyectos Python\BibliotecaAnime\resources\DB\DB_Animes.db", "copia.db")

p = AnimesPersistence.__new__(AnimesPersistence)   # sin __init__: no toca get_resource_path
p.path_db, p._db = "copia.db", SqlUtils("copia.db")

# Simular el esquema futuro sin tocar AnimeField
p.SCHEMA = [TableSchema("ANIMES",
                        [(f.column, f.sql_type) for f in AnimeField] + [("user_rating", "INTEGER")],
                        f"{AnimeField.ID.column} AUTOINCREMENT",
                        defaults={"user_rating": 0})]

print(p.diff_table(p.SCHEMA[0]))       # qué va a hacer, antes de hacerlo
print(p.validate_db_integrity())       # aplicarlo
print([c[1] for c in sqlite3.connect("copia.db").execute("PRAGMA table_info(ANIMES)")])
print(p.diff_table(p.SCHEMA[0])["needs_migration"])   # False → idempotente
```

**Qué comprobar siempre**:

- `diff_table()` **antes** de migrar: `missing` / `extra` / `retyped` / `reordered` dicen qué ruta se
  tomará (`ADD COLUMN` si solo hay `missing` en el sufijo; reconstrucción en cualquier otro caso).
- El **número de filas** no cambia y una fila conocida conserva sus valores campo a campo (una
  reconstrucción mal hecha desplaza columnas sin lanzar error — trampa 1).
- El orden físico coincide con `FIELDS`.
- Segunda pasada → `needs_migration == False` y **ninguna copia de seguridad nueva**.
- Existe la copia en `<dir de la BD>/backups/`.

✅ **Resultados del 2026-07-30** (`scratchpad/test_migraciones.py`, 57 comprobaciones, 0 fallos):
retipado de `anime_id` sobre la BD real con 24 filas (datos idénticos, `sqlite_sequence` conservado),
columna al final por `ADD COLUMN`, columna en medio por reconstrucción, desorden de columnas, tabla
nueva `CONFIG`, BD desde cero, idempotencia y rollback ante SQL inválido.

---

## 3c. Cómo se verificó la columna `provider_id` *(2026-08-16)*

**351 comprobaciones en 8 scripts, 0 fallos.** Todos en el scratchpad de la sesión —**no en el
repo**—, todos sobre una **copia** de la BD real. Lo que se reaprovecha son las técnicas de abajo, no los ficheros.

| Script | Comprobaciones | Qué cubre |
|---|---:|---|
| `test_fase1.py` | 31 | `AnimeProviderId` / `ProviderInfo`, `provider_info()`, validación de `__init_subclass__`, los 3 proveedores registrando bien |
| `test_fase2.py` | 50 | la columna: esquema, migración sobre copia, serialización, `update_anime_provider_id` |
| `test_fase3.py` | 20 | estampado (`__stamp_provider`) en las 3 formas de resultado + autorrelleno |
| `test_fase4.py` | 44 | `provider_for_saved_anime()` y los 4 casos del orden de prioridad |
| `test_fase5.py` | 26 | el proveedor visible en las vistas y en la ficha |
| `test_buscador.py` | 49 | `filter_animes_by_title`, `match_animes_from_search`, `SavedAnimeSearch` |
| `test_fase6.py` | 105 | migración de identidad, aviso de duplicado, movimiento de pósters |
| `test_fase6_gui.py` | 26 | **CTk real** (`withdraw()`): los 4 estados del bloque de proveedor, su posición en el grid y el `wraplength` |

### Las cinco técnicas que hicieron falta

1. **Dobles de las dependencias que no se pueden ejercitar sin usuario.** `MessageBoxFalso` registra
   qué diálogo se abriría y devuelve la respuesta programada; `HiloFalso` ejecuta el `target` en el
   acto, así que un flujo con hilo + `after()` se prueba de forma **síncrona y determinista**.
2. **CTk real, pero con la ventana oculta.** `root.withdraw()` + `get_anime_image` parcheada (⚠️ desde el 2026-10-21 se llama `download_poster` y solo la usa la ficha) permite
   comprobar el layout de verdad —a qué `row`/`column` fue cada widget— sin abrir una ventana.
   ⚠️ En una ventana oculta `winfo_width()` no vale: hay que **capturar el ancho en el momento de
   pintar**, no leerlo después.
3. **`check(nombre, condición, detalle)` en vez de `assert`.** Una comprobación rota no puede ocultar
   las 40 siguientes. ⚠️ Y el `print` del detalle debe pasar por
   `.encode("ascii", "replace").decode("ascii")`: la consola de Windows es **cp1252** y no puede
   imprimir `⚠`, así que un fallo con ese carácter revienta el propio informe y **enmascara el fallo
   real**. Pasó de verdad.
4. **Guardas que comprueban la premisa, no solo el resultado.** Una comprobación de «el póster se ha
   renombrado» sobre un anime que no está en ninguna categoría **pasa siempre**, porque no hay nada
   que renombrar. Un `check` previo de «la fila de prueba está en alguna categoría» es lo que destapó
   dos comprobaciones vacías.
5. **Demostrar el bug antes de arreglarlo.** La sección 6b de `test_fase6.py` construye el viewer
   **como estaba** y comprueba que un solo clic crea la fila duplicada. Sin eso, «lo arreglé» es una
   afirmación sin respaldo.

> ⚠️ **Estos scripts no están en el repo y no son una suite.** No hay `TESTS/` del proyecto y esto no
> lo cambia: son verificaciones de una sesión. Si el siguiente cambio los necesita, se reescriben.

---

## 3d. Verificar un proveedor nuevo contra el sitio real *(2026-08-06)*

Un proveedor no toca la BD, así que aquí **sí se ejecuta contra la red**. Sé educado: peticiones en
serie y `time.sleep(1.5)` entre ellas (regla de oro 4 del [README](README.md)).

El patrón que se usó para JKAnime — un `check(nombre, condición, detalle)` que cuenta aciertos y
acumula fallos, en vez de `assert`, para que una comprobación rota no oculte las 40 siguientes:

```python
import sys, time
sys.path.insert(0, r"D:\Proyectos Python\BibliotecaAnime\src")
from APIs.common.models import AnimeGenreFilter, AnimeInfo, AnimeOrderFilter
from APIs.anime.jkanime.jkanime import JKAnimeSingleton

ok, fallos = 0, []
def check(nombre, condicion, detalle=""):
    global ok
    if condicion: ok += 1;            print(f"  OK   {nombre} {detalle}")
    else:         fallos.append(nombre); print(f"  FALLO {nombre} {detalle}")

p = JKAnimeSingleton()
check("no quedan metodos abstractos", not getattr(type(p), "__abstractmethods__", None))
info = p.get_anime_info("hunter-x-hunter-2011")
check("episodios", len(info.episodes or []) == 148, f"({len(info.episodes or [])})")
```

**Qué comprobar siempre**, más allá de «devuelve algo»:

| Comprobación | Por qué |
|---|---|
| Los 40 `AnimeGenreFilter` traducen a un slug **que existe en el sitio** | Una traducción inventada devuelve listas vacías en silencio |
| `AnimeInfo.id` es un slug, **sin `/` ni `http`** | Si se cuela una URL entera, se duplican filas en la biblioteca |
| El póster es el del **anime**, no una miniatura de episodio | Ver [05 §3b](05-proveedores-y-scraping.md) |
| **Orden** de `episodes` y numeración 1…N | Afecta al corte `[:25]` y a lo que se guarda en BD |
| Página 2 ≠ página 1 (comparando ids, no longitudes) | Un paginador roto suele devolver la misma página |
| Anime y episodio **inexistentes** → `None` / `[]` | El manager trata la excepción como «probar el siguiente» |
| Los ids reservados (`directorio`, `buscar`, `top`…) no aparecen como animes | Los sitios enlazan sus propias secciones desde las rejillas |

⚠️ **Cuidado con las aserciones de orden alfabético.** Los sitios ordenan con la colación de su base
de datos, no con la de Python: exigir `titulos == sorted(titulos, key=str.lower)` dio un **falso
fallo** con JKAnime porque coloca la puntuación inicial en otro sitio. Comprobar la propiedad que
importa (que sea ascendente), no la igualdad exacta.

✅ **Resultados del 2026-08-06** (`scratchpad/jkanime/`): **50/50** en `verificar_proveedor.py`
(contrato, géneros, los 5 métodos y casos límite) y **12/12** en `verificar_registro.py` (registro
de los 3 proveedores, orden del fallback, `set_default` y datos reales a través del manager).

Encontró un fallo real: `filtro=nombre` ordenaba de la Z a la A por faltarle `orden=asc`.

---

## 4. Probar el fallback de proveedores (sin red)

Proveedores falsos: uno que explota, uno que devuelve vacío y uno que devuelve datos.

```python
import sys
from abc import ABC
sys.path.insert(0, r"D:\Proyectos Python\BibliotecaAnime\src")
from APIs.common.animeProviderMgr import AnimeProvider, AnimeProviderManager
from APIs.common.models import AnimeInfo, AnimeProviderId

class FakeBase(AnimeProvider, ABC):      # con ABC no se le exigen los atributos (trampa 8)
    PROVIDER_SHORT_NAME = "X"; BASE_URL = "http://fake.invalid"
    def search_animes_by_genres_and_order(self, g, o=None, p=None): return self._r("genres")
    def search_animes_by_query(self, q=None, p=None): return self._r("query")
    def get_anime_episode_servers(self, a, e): return self._r("servers")
    def get_recent_animes(self): return self._r("recent")
    def get_anime_info(self, a): return self._r("info")
    def is_available(self, timeout=5.0): return True

class Boom(FakeBase):
    PROVIDER_ID = AnimeProviderId.ANIMEAV1; PROVIDER_NAME = "Boom"      # tiene que ser del enum
    def _r(self, what): raise RuntimeError(f"explota en {what}")

class Empty(FakeBase):
    PROVIDER_ID = AnimeProviderId.JKANIME; PROVIDER_NAME = "Empty"
    def _r(self, what):
        return ([], 7) if what in ("query", "genres") else (None if what == "info" else [])

class Good(FakeBase):
    PROVIDER_ID = AnimeProviderId.ANIMEFLV; PROVIDER_NAME = "Good"
    def _r(self, what):
        a = AnimeInfo(id="x", title="X", poster="p")
        if what in ("query", "genres"): return ([a], 3)
        if what == "info": return a
        return [a]

m = AnimeProviderManager()
m.register(Boom(), default=True); m.register(Empty()); m.register(Good())
print(m.call_with_fallback("get_recent_animes"))          # → ([AnimeInfo…], AnimeProviderId.ANIMEFLV)
print(m.get_recent_animes(strict=True))                   # → []
print(m.search_animes_by_query("q", 1, strict=True))      # → ([], 1)
print(m.get_anime_info("x", strict=True))                 # → None
print(m.get_recent_animes(provider_id="no-existe", strict=True))  # → [] (usa el 1º registrado)
```

✅ Todos los casos verificados. Semántica completa en [05 §5](05-proveedores-y-scraping.md).

---

## 5. Probar la caché de pósters

```python
import os, sys, time
from PIL import Image
REPO = r"D:\Proyectos Python\BibliotecaAnime"
SANDBOX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sandbox")
sys.path.insert(0, os.path.join(REPO, "src"))
import utils.utils as u
u.get_resource_path = lambda rel: os.path.normpath(os.path.join(SANDBOX, rel))
from APIs.common.models import AnimeInfo

d = os.path.join(SANDBOX, "resources", "images", "recent_animes")
animes = [AnimeInfo(id="one-piece", title="One Piece", poster="https://cdn.animeav1.com/covers/197.jpg"),
          AnimeInfo(id="naruto",    title="Naruto",    poster="https://cdn.animeav1.com/covers/190.jpg")]

t = time.time(); u.download_animes_poster(d, animes); print(f"1ª descarga: {time.time()-t:.1f}s")
for f in sorted(os.listdir(d)):
    print(f, os.path.getsize(os.path.join(d, f)), Image.open(os.path.join(d, f)).size)

t = time.time(); u.download_animes_poster(d, animes); print(f"2ª (cacheado): {time.time()-t:.2f}s")
u.download_animes_poster(d, animes[:1]); print("tras purga:", sorted(os.listdir(d)))
```

✅ **Resultados**:

| Comprobación | Resultado |
|---|---|
| Tamaño en disco | **248×372 JPEG** (`POSTER_CACHE_SIZE`) 📖 |
| Segunda llamada (ya cacheado) | **0,00 s**, `mtime` intacto |
| Llamada con lista reducida | el póster sobrante **se borra** |

---

## 6. Prueba de humo con GUI

```powershell
cd "D:\Proyectos Python\BibliotecaAnime"
biblio_anime_env\Scripts\python.exe -u src/app.py *> <scratchpad>\gui_smoke.log
# en otra consola, tras ~20 s:
Get-Process python | Select-Object Id, MainWindowTitle
Stop-Process -Id <id>
```

✅ **Verificado el 2026-07-28**: la ventana abre con título «Mi Biblioteca de Anime» —hoy «Mi
Biblioteca»—, el arranque
completa y no hay traceback.

🔴 **Así se lanza sobre las bibliotecas reales, y el arranque ya no se limita a leer**: desde la 0.7.0, en cuanto contesta
una portada se refrescan «Viendo» y «Pendientes», y a la fila que tenga capítulos nuevos se le escribe la columna `episodes`
([03 §11](03-flujos-de-ejecucion.md)). Para una prueba que no pueda tocarlas, la copia de [§6j](#6j-medir-fugas-de-memoria-widgets-e-imágenes-2026-10-21).

---

## 6b. Recorrer el hover con el puntero *(2026-09-01)*

Los fallos de hover **no se ven a ojo ni se reproducen con la mano**: dependen de por qué píxel
cruzas y de a qué velocidad. La única forma honesta de comprobarlos es mover el puntero por programa
y **contar** lo que queda encendido.

La receta, que es la que encontró la [regla R8](10-invariantes-y-trampas.md):

1. Montar una ventana suelta en el scratchpad con **el componente real** —importado de `src`, no una
   copia— repetido unas cuantas veces. No hace falta ni BD ni red: `EpisodeRow` solo necesita un
   `EpisodeInfo` y dos *callbacks* vacíos.
2. Mover el puntero con `ctypes.windll.user32.SetCursorPos(x, y)` y, tras cada paso, llamar a
   `app.update()` unas cuantas veces con una pausa mínima, para que Tk procese los cruces.
3. Después de cada paso, contar las filas con `fila.cget("fg_color") != Theme.TRANSPARENT`.
   **Tiene que valer 1 dentro de la pila y 0 fuera.**
4. Al terminar, **devolver el puntero donde estaba** (`GetCursorPos` antes, `SetCursorPos` después).

Cuatro cosas que hacen la diferencia entre encontrar el fallo y darlo por bueno:

- 🔴 **El paso tiene que ser de 1 px.** Con 2 px el recorrido se salta el separador de 1 px que hay
  entre filas y **todo parece correcto**. La regla R8 es invisible con pasos de 2.
- **Salir de la pila también a pasos.** Teletransportar el puntero fuera de la ventana de un solo
  `SetCursorPos` no genera cruce: la última fila se queda encendida y parece un fallo que no existe.
  Un ratón de verdad no puede teletransportarse; la sonda sí.
- **Recorrer varias columnas**: la del número, la del centro y la del interruptor. Un hijo sin `bind`
  solo estorba en la banda que ocupa.
- `app.winfo_containing(x, y)` dice **qué widget hay debajo del puntero**, con su ruta de Tk
  (`.!ctkframe.!episoderow4.!ctkswitch.!ctkcanvas`). Es lo que enseña de un vistazo que los hijos de
  un widget de CustomTkinter son nietos y hermanos, no lo que parece desde el código.

⚠️ Hoy `EpisodeRow` es un `PaintedFrame` sin hijos, y el resaltado se funde en `HOVER_MS` (140 ms): hay que esperar a que acabe
antes de contar. La receta sigue valiendo tal cual para lo que sí lleva widgets encima, como la píldora de `AnimeRow`.

✅ **Ejecutada el 2026-09-01** sobre `EpisodeRow`: recorridos de 1 px por tres columnas, saltos de 52,
26 y 7 px, una diagonal de ~300 pasos, salidas por los dos laterales y entrada directa sobre el
interruptor. Antes del arreglo: **5 filas encendidas de 5**, y seguían encendidas fuera de la pila.
Después: **1 siempre, 0 al salir**. Ocho casos más de desplegar y plegar servidores con el puntero
dentro y fuera, todos correctos.

---

## 6c. Comprobar un refresco que sale a la red **y** escribe en la biblioteca *(2026-09-01)*

El refresco de la banda «Retomar» ([03 §11](03-flujos-de-ejecucion.md)) es de lo más incómodo de
verificar que hay en el proyecto: encadena **red real**, una **escritura en la biblioteca del usuario**
y un **repintado de widget**. Ninguna de las tres se puede probar con las otras dos delante.

La receta que se usó, en **tres scripts separados**, ninguno de los cuales toca `DB_Animes.db`:

**1) El camino de red, en solo lectura.** Se abren las dos BD con `sqlite3.connect("file:…?mode=ro",
uri=True)` —así una escritura accidental **lanza** en vez de pasar desapercibida—, se leen los ids de
`last_watched_anime_ids` y, por cada uno, se repite **la llamada exacta** del código:
`get_anime_info_with_provider(anime_id, provider_id=<el de la fila>, strict=True)`. Se imprime
`guardados vs. servidos` y lo que **haría** el código, sin hacerlo.
✅ Los tres animes de la banda, servidos por `animeav1`: 1176 / 10 / 1, iguales a la fila.

**2) La escritura, sobre copia.** `shutil.copy2` del `.db` al scratchpad y
`animesPersistence.get_resource_path = lambda rel: <sandbox>/rel` **antes** de construir la
persistencia —parchear el nombre en el módulo, no en `utils`, que ya está importado—. Sobre la copia
se puede simular el domingo: quitarle a la fila su último episodio, comprobar qué dice la tarjeta, y
correr la lógica de `_apply()`.
✅ «Mushoku Tensei III» con 9 episodios y 9 vistos → **«Lo has visto entero · 9 episodios»**, barra
al 100 %; tras el refresco, **«Siguiente: episodio 10 de 10»** y barra al 90 %. Y lo que **no** debe
cambiar sigue igual: `watched_episodes` (1163 rangos expandidos en One Piece), `last_watched_episode`,
los cuatro estados, título y póster.

**3) El repintado, con la raíz de Tk oculta.** `root = ctk.CTk(); root.withdraw()`, se construye la
`ResumeBand` **real** con filas leídas en modo `ro`, y se lee el resultado del widget en vez de
mirarlo: `band.grid_slaves(row=1, column=i)[0]` da la tarjeta, y dentro, el pie y la barra.
✅ `update_item()` —entonces `update_record()`— con una fila de un episodio más → el pie pasa de «… de 10» a «… de 11» y la barra
de 0,90 a 0,8182; con un `anime_id` que no está en la banda devuelve `False` y **no toca ninguna
tarjeta**. ⚠️ Hoy la tarjeta es un `PaintedFrame` sin hijos ([regla R33](10-invariantes-y-trampas.md)): el pie y la barra ya
no son widgets, y se leen de `tarjeta.item.progress` o de los ítems de su lienzo.

Cuatro detalles que costaron un intento cada uno:

- ⚠️ **`USER_SETTINGS` no tiene columnas `key` / `value`**, sino `setting_key` / `setting_value`.
- ⚠️ **`EpisodeInfo` es `(id, anime)`**, no `(id, anime_id)`.
- ⚠️ **`AnimeRecord.watched_episodes` es un `Set[int]`**, así que compararlo con una `list` da `False`
  aunque el contenido sea idéntico. Un falso positivo de «se ha corrompido el campo» que asusta.
- ⚠️ **No dobles la inversión.** `update_anime_episodes()` invierte lo que le des
  ([trampa 3](10-invariantes-y-trampas.md)): hay que pasarle los episodios **en el orden del
  proveedor** (ascendente en AnimeAV1), no ya invertidos, o la copia queda al revés y parece un fallo
  del código.

---

## 6d. Comprobar una medida de layout leyendo el widget *(2026-09-01)*

Un problema de anchos **no se comprueba mirando la ventana**: a ojo no se distingue «se solapan 8 px»
de «el hueco es más pequeño de lo que debería», y menos aún se ve que una ficha sin seleccionar
también sobre 6 px. Lo que hay que hacer es **preguntarle a Tk dónde ha puesto cada cosa**.

La receta, que es la que encontró la [regla R10](10-invariantes-y-trampas.md):

1. `root = ctk.CTk(); root.withdraw()` y el **componente real** importado de `src` dentro de un marco
   con el ancho que se quiera simular. Ocultar la raíz no impide medir: Tk calcula la geometría igual.
2. **`root.update_idletasks()`**. Sin esto no hay nada que leer: el ancho pedido de un widget con
   hijos en `grid` se recalcula en el *idle*, y hasta entonces `winfo_reqwidth()` devuelve el que se
   pasó al constructor — justo el número equivocado que se quiere desmentir.
3. Recuperar las fichas ya colocadas con `contenedor.place_slaves()` y quedarse con las del tipo que
   interese (`isinstance(w, ctk.CTkButton)`).
4. Comparar, por cada una, **lo contado con lo pintado**: `w.cget("width")` contra
   `w.winfo_reqwidth()`. Cualquier diferencia es el fallo.
5. Reconstruir las cajas —`(winfo_y(), winfo_x(), winfo_reqwidth())`—, ordenarlas y comprobar dos
   cosas sobre las contiguas de la **misma fila**: que no se pisan (`x₁ + ancho₁ ≤ x₂`) y que el hueco
   es **exactamente** el que dice la constante del componente.

Y tres comprobaciones que salen casi gratis una vez montado:

- que ninguna caja **desborda** por la derecha (`x + ancho > available`);
- que el **alto pedido** por el marco (`cget("height")`) coincide con el real
  (`max(y) + alto de la ficha`), que es lo que evita que la fila se coma lo que tiene debajo
  ([trampa 16](10-invariantes-y-trampas.md));
- repetir todo con **varios anchos** y **varios estados**, que es donde aparecen los casos raros.

✅ **Ejecutada el 2026-09-01** sobre `GenreChips`. Antes del arreglo, con la fila colocada:

```
texto              contado  pintado  delta
Acción (activa)         73       89    +16
Más géneros (33)       125      141    +16
Comedia                 69       75     +6
```

Después: **0 descuadres y 0 solapes** en 4 estados de selección (ninguna · una · tres · nombres
largos) y con los **41 chips desplegados** en 4 anchos (1188 / 700 / 400 / 260), hueco siempre
`CHIP_GAP` = 8, ningún desborde, y alto pedido = alto real en los cuatro (103, 140, 214, 362, 584).

⚠️ **`place()` de CustomTkinter no acepta `width`**: `CTkBaseClass.place()` lanza `ValueError` si se
lo pasas. No hay atajo para forzar el ancho desde fuera, así que **la única salida es que la cuenta
esté bien**, y esta receta es la que lo demuestra.

---

## 6e. Pulsar de verdad un botón que vive dentro de otro widget *(2026-09-01)*

Leer el código **no vale** para saber quién responde a un clic. `AnimeRow` excluía su píldora del
clic de la fila con un `if widget is self.__action_button: continue` que se lee correctísimo, y aun
así la píldora llevaba diez días sin ejecutar su `command` ([regla R11](10-invariantes-y-trampas.md)).
Lo que hay que hacer es **pulsarla y contar cuál de los dos manejadores ha corrido**.

La receta, en dos mitades. La primera es estática y encuentra el fallo en un segundo:

1. Montar el componente real con **dos espías distintos**, uno para `on_click` y otro para la acción.
   Basta un `lambda x: lista.append(x)` cada uno; lo que importa es poder distinguirlos.
2. Recorrer los descendientes y **leer la atadura como texto**: `w.bind("<Button-1>")` devuelve el
   script de Tcl, y ahí se ve el nombre del manejador. Tres comprobaciones que caben en una línea:
   - ningún widget **dentro** del botón debe llevar el manejador de la fila;
   - todos ellos **sí** deben conservar el de la librería (`_clicked` para el clic, `_on_enter` /
     `_on_leave` para el hover);
   - y el de la fila debe estar además, no en lugar de aquél → es lo que da `add="+"`.

La segunda mitad ejercita el gesto, y tiene **dos requisitos que no son negociables**:

3. 🔴 **La raíz no puede estar retirada.** Con `root.withdraw()` no hay ningún widget mapeado y Tk
   **no entrega** un `<Button-1>` sintético: la prueba pasa sin ejecutar nada. Se deja la ventana
   visible y se aparta de la vista con `root.geometry("...+3000+3000")`. *(Al revés que §6d, donde
   solo se mide y ocultar la raíz no estorba.)*
4. 🔴 **Se pulsa el hijo interno, no el widget de CustomTkinter** — es la [trampa 21](10-invariantes-y-trampas.md).
   La píldora es un `CTkButton`: hay que buscar dentro su `!label`, que es donde cae el ratón de
   verdad porque tapa el marco entero. El título de la fila va dibujado: se pulsa el lienzo de su cuerpo
   (`_canvas` de `_RowBody`).
5. Si el widget solo existe en hover —la píldora no se crea hasta entonces—, **encenderlo primero**
   (`row._AnimeRow__handle_enter()`) y `update()` antes de pulsar.
6. Comprobar las dos direcciones: clic en el botón → **solo** su acción; clic en el título → **solo**
   `on_click`. Un fallo de este tipo se manifiesta como *las dos cosas* o como *la que no era*.

Y una tercera mitad, si el botón cambia datos: **encadenarlo con la vista real**. Se instancian
`WatchingAnimeButton` y `PendingAnimeButton` de verdad, con `open_saved_anime` sustituido por un espía
y la persistencia doblada, y se pulsa la píldora de **cada fila real** de la biblioteca. Es lo que
demuestra que «Empezar» mueve el anime *y* abre por el episodio 1, y no solo una de las dos.

⚠️ **Una sola raíz de Tk para todo el script.** `Theme.font()` cachea los `CTkFont`, y un `CTkFont`
muere con la raíz que lo creó: crear una segunda raíz revienta con
`can't invoke "font" command: application has been destroyed` en la primera medida de texto.

✅ **Ejecutada el 2026-09-01** sobre `AnimeRow` en sus dos formas (con y sin barra de progreso) y sobre
las dos vistas enteras con las filas reales de la biblioteca. Antes del arreglo: clic en la píldora →
`on_click` y **la acción no corría**. Después: 8 comprobaciones de ataduras + clic en píldora y en
título correctos en las dos formas, los 2 animes de «Viendo» pidiendo sus episodios 1164 y 10, y los 5
de «Pendientes» moviéndose *y* pidiendo el 1 con `force_ascending`. `DB_Animes.db` intacta (mismo
hash antes y después).

---

## 6f. Comprobar que una rejilla se adapta al ancho *(2026-09-02)*

Es el caso peor de «a ojo no se ve»: una rejilla que no se adapta y una que sí **se ven igual al
tamaño con el que se diseñó**. La diferencia solo aparece al cambiar el tamaño de la ventana, y ahí
la trampa es la contraria: se ve *algo* moverse y se da por bueno. Hay que **medir**.

La receta, que es la que encontró y cerró la [regla R12](10-invariantes-y-trampas.md):

1. Reproducir la jerarquía **entera**, no solo el componente: raíz con `grid_columnconfigure(1,
   weight=1)`, un marco de `Metrics.SIDEBAR_W` en la columna 0 y un **`CTkScrollableFrame`** en la 1.
   El ancho útil sale de ahí y de ningún otro sitio; medir el componente suelto da otro número.
2. 🔴 **La raíz no puede estar retirada**, igual que en §6e: `root.state("zoomed")` no hace nada sobre
   una ventana sin mapear. Se deja visible.
3. Encadenar los tamaños con **`root.after()`, no en línea recta**. Un cambio de geometría no llega
   como una llamada: llega como un `<Configure>` por el bucle de eventos, y encima `PosterGrid` lo
   pasa por su espera de `RELAYOUT_DELAY_MS`. Cada paso tiene que esperar **más** que esa espera;
   800 ms van sobrados. Un `update_idletasks()` seguido de un `assert` no ve nada todavía.
4. En cada tamaño, leer los números que importan y no la pantalla:
   `content.winfo_width()`, `grid.winfo_width()`, `grid.columns`, `pager.page_size`,
   `pager.page()` y las celdas agrupadas por su `grid_info()["row"]`.
5. Afirmar sobre esos números:
   - las columnas son **las esperadas** para ese ancho;
   - `page_size == columnas * ROWS_PER_PAGE`, y **todas las filas de la página están llenas**;
   - la última celda **no desborda**: `grid.winfo_x() + celda.winfo_x() + celda.winfo_width() ≤
     content.winfo_width()`;
   - el ítem que se estaba viendo **sigue en pantalla** tras el cambio. Ojo: lo que se conserva es el
     **primer índice visible**, no el número de página — al pasar de 12 a 16 por página, la página 2
     se convierte legítimamente en la 1.

🔴 **Los tres tamaños no son tres: son cuatro.** Hay que **volver** al ancho grande después del
estrecho, porque es ahí y solo ahí donde se ve si quedaron pesos de columna huérfanos
([trampa 19](10-invariantes-y-trampas.md)).

⚠️ **`root.geometry()` no des-maximiza una ventana.** Después de un `state("zoomed")` hay que hacer
`state("normal")` **antes** de pedir un tamaño concreto, o se mide otra vez el maximizado y las
comprobaciones pasan sin haber probado nada.

⚠️ **Y hay que probar la variante sin el aviso.** «Buscar» no pasa `on_columns_changed`, así que
recorre el camino contrario —se recoloca sola con los ítems que ya tenía— y ese camino no lo toca
ninguna de las otras tres vistas.

✅ **Ejecutada el 2026-09-02**, 14/14: 6 columnas a 1440 (idéntico al diseño, sin un solo repintado),
8 maximizado con `page_size` 16, 3 a 1000 px sin pesos huérfanos, vuelta a 8, y «Buscar» pasando de 3
a 8 columnas sola con sus 24 resultados intactos.

**Y después, la aplicación de verdad.** Lo anterior demuestra el componente; que las cuatro vistas lo
usan bien se comprueba lanzando `src/app.py` en segundo plano y manejándola desde PowerShell: se
localiza la ventana por su título (`Get-Process | Where MainWindowTitle -eq "Mi Biblioteca"`) y con
`user32.dll` vía `Add-Type` se tiene todo — `ShowWindow(h,3)` maximiza, `ShowWindow(h,9)` restaura,
`MoveWindow` fija un tamaño, `SetCursorPos` + `mouse_event` pulsan en la barra lateral, `SendKeys`
escribe en el buscador y `GetWindowRect` + `Graphics.CopyFromScreen` guardan un PNG que luego se
mira. ⚠️ La ventana maximizada queda en `(-8,-8)`: la Y de un clic es la que se ve en la captura
**+8**.

---

## 6g. Comprobar la normalización de la sinopsis *(2026-09-02)*

`wrap_synopsis()` (`gui/components/sheet_text.py`) es texto puro: se importa y se prueba sin GUI, con
`sys.path.insert(0, "src")` y `from gui.components.sheet_text import wrap_synopsis`. Importar el módulo trae
CustomTkinter, pero no crea ninguna raíz de Tk, así que no hace falta pantalla.

Dos mitades, y hacen falta las dos:

1. **Una tabla de casos construidos**, con el resultado esperado escrito a mano. Los que hay que
   cubrir sí o sí: sin saltos · salto suelto · salto suelto con sangría · párrafo (`\n\n`) · párrafo
   con un espacio en medio (`\n \n`) · tres saltos seguidos · **CRLF suelto y CRLF de párrafo** ·
   CR clásico · espacios en los bordes · cadena vacía · `None`.
   ⚠️ El CRLF **encontró un fallo real**: `\r\n\r\n` no lo reconocía ninguno de los dos patrones y
   dejaba `Uno.\r \r Dos.`. Sin ese caso en la tabla habría entrado en el repositorio.
2. **Las 35 sinopsis reales de `DB_Animes.db`**, en modo solo lectura, afirmando invariantes en vez de
   resultados concretos:
   - 🔴 **`salida.split() == entrada.split()`** — la normalización no puede perder ni inventar una
     sola palabra. Es la comprobación que de verdad protege el texto del usuario;
   - no queda ningún salto suelto (el propio `_SOFT_BREAK` no debe encontrar nada);
   - no queda ningún `\r`;
   - **cada párrafo es una sola línea lógica**: `"\n" not in parrafo` para todo
     `salida.split("\n\n")`.

✅ **Ejecutada el 2026-09-02**: 12/12 casos y las 35 sinopsis, de las que **5** cambian y ninguna
pierde palabras.

---

## 6h. Probar la capa de resolución sin GUI *(2026-10-20)*

`APIs/resolvers/` no importa nada de la GUI ni de los proveedores, así que se prueba con Python a
secas. **Dos pasadas, en este orden**, y la segunda solo si la primera sale limpia.

**1) Sin red** — lo que tiene que funcionar aunque no haya conexión. `has_resolver()` no puede hacer
ni una petición (es lo que pinta la ↗ al listar servidores), zilla resuelve sin red, y los otros dos
devuelven `None` **sin lanzar**:

```python
# <scratchpad>/check_resolvers_offline.py
# biblio_anime_env\Scripts\python.exe -I <scratchpad>\check_resolvers_offline.py
import sys
sys.path.insert(0, r"D:\Proyectos Python\BibliotecaAnime\src")
import requests

PETICIONES = []
def _sin_red(*args, **kwargs):
    PETICIONES.append(args[:1])
    raise requests.ConnectionError("red bloqueada por la prueba")
requests.get = _sin_red                       # los resolutores llaman a requests.get

from APIs.resolvers import registry

ZILLA = "https://player.zilla-networks.com/play/" + "0123456789abcdef" * 2
casos = {
    ZILLA: True,
    "https://player.zilla-networks.com/play/corto": True,      # el dominio casa; resolve() dirá None
    "https://www.mp4upload.com/embed-abc123.html": True,
    "https://mp4upload.com/embed-abc123.html": True,           # sin www.
    "https://jkanime.net/jkplayer/um?e=x&t=y": True,
    "https://jkanime.net/jkplayer/umv?e=x&t=y": True,
    "https://jkanime.net/jkplayer/jk?u=x": True,
    "https://jkanime.net/jkokru.php?u=x": False,               # Okru: navegador
    "https://mega.nz/embed/x": False,
    "": False,
    "esto no es una url": False,
}
for url, esperado in casos.items():
    assert registry.has_resolver(url) is esperado, (url, esperado)
assert not PETICIONES, "has_resolver() ha salido a la red"

source = registry.resolve(ZILLA)
assert source.kind == "hls" and source.url.endswith("/m3u8/" + "0123456789abcdef" * 2)
assert source.headers == {"Sec-Fetch-Site": "same-origin"}
assert registry.resolve("https://player.zilla-networks.com/play/corto") is None
assert registry.resolve("https://www.mp4upload.com/embed-abc123.html") is None   # sin red: None, no excepción
assert registry.resolve("https://jkanime.net/jkplayer/um?e=x") is None
assert registry.resolve("https://mega.nz/embed/x") is None
print("OK sin red:", len(casos), "casos de has_resolver, 0 peticiones")
```

✅ Ejecutado el 2026-10-20 (fase 6): pasa entero. La fase 1 hizo lo mismo con 12 casos el
2026-09-24.

**2) Con red, una vez por hoster** — 🔴 **sin bucles**: peticiones espaciadas 2-3 s, sin reintentos,
y al primer 403 **se para** (la IP ya quedó bloqueada por Cloudflare el 2026-08-23). Lo que se
comprueba en cada uno:

| Hoster | Cómo se consigue una URL de *embed* | Qué tiene que salir |
|---|---|---|
| zilla (AnimeAV1 «HLS») | `get_anime_episode_servers(slug, n, provider_id=ANIMEAV1, strict=True)` | playlist 200 con `#EXTM3U` y `EXT-X-MAP`; un segmento **200 con** `Sec-Fetch-Site` y **403 sin** ella ([05 §9](05-proveedores-y-scraping.md)) |
| MP4Upload | idem, el servidor «MP4Upload» | `GET` del medio con `Range: bytes=0-15` → **206** y `ftyp` en los bytes 4-8; con el `Referer` de AnimeAV1 → **403** |
| Desu / Magi (JKAnime) | idem con `provider_id=JKANIME` | 206/200 y `#EXTM3U`; `expires_at` unas 3 h por delante |
| Desuka (JKAnime) | idem, el servidor «Desuka» | 206 y `ftyp` **sin** cabeceras; **410** con cualquier `Referer` ([05 §9](05-proveedores-y-scraping.md)) |

La pasada de zilla del 2026-10-20 fue un script de 30 líneas: `registry.resolve(play)` → `GET` del
playlist con `source.headers` → primer segmento con y sin la cabecera, con `time.sleep(2-3)` entre
cada paso.

🔴 **Esto prueba que llegan bytes, no que se vea el vídeo.** «Bytes descargados» no es «vídeo
reproducido»: para eso está §6i.

---

## 6i. Verificar el reproductor en la aplicación *(2026-10-20)*

Es lo que hicieron las fases 3, 4 y 5 del reproductor. La regla: **si no se ha visto en pantalla, no
está verificado**. Un `.m3u8` que responde 200 y un `ftyp` en los primeros bytes **no** dicen que mpv
lo pinte.

**El arnés**, en el scratchpad y nunca en el repo:

1. **Copia de las dos BD** en un *sandbox* y **`get_resource_path` desviado** a él **antes** de
   importar ningún módulo de la GUI: nueve módulos hacen `from utils.utils import get_resource_path`
   y se quedan con la función que hubiera al importarse. Así se lanza el `MainWindow` **del `src/`
   real**, no una copia, y abrir fichas o terminar episodios —que **escriben**— cae en la copia.
2. `webbrowser.open` **interceptado** (se apunta la URL), para comprobar la degradación sin abrir
   pestañas en el navegador del usuario.
3. `sha256` de la BD real **antes y después**.
4. **Clics de verdad** (`SetCursorPos` + `mouse_event`), pero **solo** si `WindowFromPoint` da una
   ventana de este proceso **y** `winfo_containing(x, y)` es el widget o uno de sus descendientes; si
   no, se anota como descartado. `Esc` solo si el primer plano es nuestro.
5. **Qué mirar en mpv** para dar por visto un episodio: que `time-pos` avance al ritmo del reloj, el
   códec y la resolución (`video-codec`, `width`/`height`), `hwdec-current`, y
   `frame-drop-count` a 0. Y una **captura** (`PrintWindow`, [§8](#capturar-la-ventana-de-la-app-sin-robar-el-foco)).

**Cuatro lecciones que costaron caro**:

- 🔴 **El primer intento mandó `Esc`, `q` y clics a la terminal del usuario** (fase 0, 2026-09-23):
  estaba maximizada encima de la ventana de prueba, y el `Esc` interrumpió la sesión. De ahí el punto
  4.
- 🔴 **Un `Alt` suelto con la ventana ya en primer plano la mete en el bucle modal de menú de
  Windows**, y el hilo de Tk se queda parado dentro de `mainloop` hasta el siguiente clic o tecla.
  **Parece un cuelgue de la app y no lo es.** El truco de «`Alt` + `SetForegroundWindow`» solo se usa
  si el primer plano **no** es nuestro.
- **Un `messagebox` modal deshabilita la ventana**, y con `-topmost` queda tapado: **los clics no llegan a nada**. El
  arnés lo suprime (`main_window.messagebox.showwarning`). Hoy no sale al arrancar, sino al cambiar de proveedor o pulsar
  «Reintentar» en la portada sin que conteste, o si no se puede abrir la biblioteca de manga.
- **`faulthandler.enable()` en Windows vuelca también excepciones ya manejadas**: `terminate()` de mpv
  lanza y captura excepciones de LuaJIT (`0xe24c4a02`) que parecen cuelgues sin serlo; el proceso
  sigue y sale con 0. Para diagnosticar un cuelgue de verdad, `faulthandler.dump_traceback_later()`,
  que vuelca aunque Python esté parado.

**Desde el `.exe`** (fase 5): compilar con `--distpath` y `--workpath` en el scratchpad —para no pisar
el `dist/` del repo—, comprobar que la DLL **no** está en `%PATH%`, lanzarlo desde fuera del repo y
mirar con `Get-Process -Module` que la `libmpv-2.dll` cargada es la de `_internal\vendor`
([trampa 12e](10-invariantes-y-trampas.md)). El `.exe` crea su propia BD en su `_internal/resources/DB`:
la del repo no se toca.

⚠️ **El audio no lo puede comprobar quien no oye.** Que `aac` se decodifique y avance con el vídeo es
todo lo que se puede medir; **oírlo** es cosa del usuario.

---

## 6j. Medir fugas de memoria, widgets e imágenes *(2026-10-21)*

Así se encontraron y se cerraron las [reglas R16-R18](10-invariantes-y-trampas.md). Una prueba de humo
**no** las ve: la app funciona igual, solo crecen la memoria y los handles.

**Montaje**: un script en el scratchpad que copia `resources/` a un sandbox, parchea
`utils.utils.get_resource_path` para todas las rutas `resources*` y **comprueba con `assert`** que las
dos BD apuntan al sandbox. Después construye `MainWindow` y la maneja con `after()`, sin teclas
sintéticas: `navigate_to()`, `open_saved_anime()`, `change_appearance_mode_event()`,
`state("zoomed")` y un `VideoPlayer` con `av://lavfi:testsrc2` a volumen 0.

**Qué medir en cada instantánea**, siempre tras `gc.collect()`:

| Medida | Cómo |
|---|---|
| Memoria privada, WS y pico | `K32GetProcessMemoryInfo` por `ctypes` |
| Handles GDI / USER | `GetGuiResources(proceso, 0 / 1)` |
| Ventanas de Tk | un `proc` Tcl recursivo sobre `winfo children` |
| Imágenes de Tk, `after` pendientes, comandos Tcl | `image names`, `after info`, `info commands` |
| **Widgets zombis** | `tkinter.Misc` con `winfo_exists() == 0` en `gc.get_objects()` |
| Callbacks por `CTkImage` | `len(img._configure_callback_list)`: más de 1 es un widget muerto retenido |
| Registro de escalado | `sum(len(v) for v in ScalingTracker.window_widgets_dict.values())` |

**Cómo leerlo**: lo que importa es que las cifras **no crezcan** entre la vuelta 1 y la 15, no su
valor absoluto. Un suelo constante de zombis es normal: cada vista guarda en atributos sus últimos
widgets. Para saber quién retiene un zombi, `gc.get_referrers()` sobre él, descartando su `__dict__`,
su `children` y los de otros zombis. ⚠️ Una sonda que haga `zombies[:400]` se encuentra a sí misma:
el slice es otra lista.

**Valores de referencia** (2026-10-21, 75 cambios de vista, tras el arreglo):

- memoria privada 57-59 MB, GDI 94, imágenes de Tk 20, 75 zombis, registro de escalado en 88, 2
  `after`;
- al final solo queda `MainThread`;
- abrir el reproductor la primera vez suma ~55 MB **una vez**, que es la DLL al cargarse.

Antes del arreglo: 49 → 239 MB y 6 893 zombis.

**Con las vistas conservadas** (2026-10-28, B13) cambia el punto de partida, no la regla: tras
visitar las seis vistas una vez hay ~1 100 ventanas de Tk más y ~30 MB más de memoria privada
(54 → 84 MB), **una sola vez**. Con una ficha abierta en cada vuelta, de la vuelta 2 a la 10 quedan
**iguales** las ventanas de Tk (1 469), las imágenes (213) y los comandos Tcl (4 413). Para medir,
vueltas con `navigate_to()` + `update()` y la firma registrada envolviendo `show_view`, para saber en
cada vuelta qué vista se reconstruyó.

⚠️ **Un hilo de póster retiene la ficha hasta que acaba su descarga** (§6m):
con filas cuyo póster sea de un sitio lento (AnimeFLV tarda 10 s en fallar), las imágenes «crecen» y
luego se estabilizan. Mide con pósters que no cuelguen, o espera a los hilos.

**`bind_all`**: 50 ciclos de `bind_all` + `unbind_all` + `deletecommand` → los comandos Tcl no se
mueven. Sin el `deletecommand`, +50.

**Probar lo que el arreglo cambió en el hilo de Tk**: sustituir `download_poster` por una versión que
duerma 2 s, para ver que la ficha se pinta antes y la descarga no corre en `MainThread`. Para la rama
sin estrenos, parchear `get_recent_animes` para que devuelva `[]`, y comprobar que «Inicio» dice «Sin conexión.» y que
`show_frame` corre en `MainThread`.

## 6k. Medir conexiones y el `<Configure>` de la raíz *(2026-10-27)*

Así se cerraron B16 y B17 ([12 §4](12-deuda-tecnica-y-roadmap.md)). Mismo montaje que §6j —copia de
`resources/`, `get_resource_path` parcheado y comprobado con `assert`, la GUI manejada con `after()`
y `navigate_to()`, sin teclas ni clics—, más esto, **antes de importar la GUI**:

| Qué | Cómo |
|---|---|
| Tiempo de cada petición, por sitio e hilo | envolver `requests.adapters.HTTPAdapter.send` |
| Handshakes TCP + TLS | envolver `urllib3.connection.HTTPSConnection.connect` y contar por `host` |
| Que todas lleven timeout | anotar `kw.get("timeout")` en el envoltorio de `send` |
| Precarga, pósters del arranque y refresco | envolver `MainWindow._MainWindow__preload_recent_animes_info`, `utils.utils.download_animes_poster` y `ProviderQueue._ProviderQueue__work` |
| Pasos a Python del `<Configure>` de la raíz | envolver `MainWindow._MainWindow__on_window_configure` y `ctk.CTk._update_dimensions_event` **en la clase**, antes de crear la ventana |

Para que el arranque **baje pósters de verdad**, vaciar `recent_animes/` en la copia. Esperar a que
termine la precarga y a que se vacíe la cola del refresco antes de medir la GUI.

**Cambio de vista**: `navigate_to()` + `update_idletasks()` cronometrado, y **después** `update()`,
porque los `<Configure>` encolados llegan al procesar eventos. Con `cProfile`, las llamadas a
`_substitute` y el tiempo acumulado de los dos manejadores de la raíz.

**El alto del reproductor**: un `VideoPlayer` con `av://lavfi:testsrc2` en `show_player_frame()`
**con la columna a `weight=1`** —si el vídeo es estrecho, lo limita el ancho y bajar el alto de la
ventana no lo cambia: la prueba sale verde sin probar nada—; `geometry(f"{w}x{h - 260}")` y leer
`winfo_height()` del vídeo. Y, como el filtro sustituye al de CTk, `state("zoomed")`, `"normal"` y
`geometry()` tienen que dejar `_current_width/_current_height` iguales al tamaño real.

**Valores de referencia** (2026-10-27, tres arranques por lado):

- `animeav1.com`: 28 peticiones, **3 handshakes** (eran 28), 146 ms de media (eran 181);
  `cdn.animeav1.com`: 20 pósters, **8 handshakes** (eran 20); precarga de 20 fichas 2,95 s (eran 3,77).
- `<Configure>` de la raíz por cambio de vista: **0** pasos a Python (eran 232 + 232).
- Reproductor con la ventana de 910 a 650 de alto: vídeo **511 → 381 px** y vuelta a 511.

## 6l. El arnés de la 0.5.0: ficha, pestañas y vistas sin castigar a los sitios *(2026-10-28)*

Con el que se verificaron las fases 3-5 de la 0.5.0. Resuelve tres problemas que la prueba
de humo de §6 no resuelve: un arranque normal hace **decenas de peticiones** ajenas a lo que se mide
(estrenos, precarga, `EpisodeRefresher`), el coste de abrir la ficha se mueve **15-30 ms** entre
arranques, y lo nuevo de la 0.5.0 tiene caminos que en vivo casi nunca salen (segunda página, fallo,
reintento).

1. **App sobre copia**, como §6j: `resources/` copiado al sandbox, `get_resource_path` desviado y
   `assert` de que **las dos** BD apuntan allí. Recuento y `sha256` de la real antes y después.
2. **Sin precarga ni refresco**: se sustituyen `__preload_recent_animes_info` y
   `EpisodeRefresher.refresh` por funciones vacías, y los estrenos salen de un *pickle* guardado en el
   primer arranque.
3. **Fichas bajadas una vez**: las de referencia (One Piece, Dandadan, Kusuriya S2, Tokyo Revengers
   de JKAnime) se piden con `strict=True` a un `infos.pkl` y se pintan con `display_anime_info()` +
   `update()`, sin red.
4. **Contar peticiones**: envolver `requests.Session.request` (método, URL, hilo) y normalizar el
   método con `.upper()` (§6m). Es así como se comprueba que
   abrir la ficha cuesta lo mismo que antes y que cada pestaña pide lo que dice.
5. **Medir contra `develop` en la misma tanda**: `git worktree add <scratchpad>/develop develop` y un
   `SRC_DIR` que elige qué `src/` importa el arnés. Alternar rama y `develop` dos veces, mediana de 5
   tras calentar. Entre arranques la línea base se mueve; en la misma tanda, no
   ([trampa 32](10-invariantes-y-trampas.md)).
6. **Clic**: `event_generate("<Button-1>")` sobre el widget de Tk atado (la etiqueta del póster, el
   marco de la tarjeta) e `invoke()` de los botones ([§6e](#6e-pulsar-de-verdad-un-botón-que-vive-dentro-de-otro-widget-2026-09-01)).
   ⚠️ El hover y el ratón real **no** se recorrieron (la terminal está en el otro monitor).
7. **Sin red, con dobles**: un gestor falso para el recorrido de la franquicia (ciclos, dos secuelas,
   fallo a mitad, tope) y una búsqueda falsa que **cuenta llamadas** para «Te puede interesar»
   (fallo → reintento, página 1 toda filtrada → pide la 2 y ninguna más). Con un `tk.Tk()` oculto, se
   espera con `mainloop()` + `quit()`, no con `update()` en bucle (§6m).
8. **Errores de callback**: sustituir `report_callback_exception` para que cualquier excepción de Tk
   quede registrada y haga fallar la tanda.
9. **Congelaciones**: `faulthandler.dump_traceback_later()` saca la pila de todos los hilos si la
   tanda no termina; así se encontró la [regla R20](10-invariantes-y-trampas.md).

**Vistas conservadas**: `navigate_to()` + `update()` cronometrado, seis vueltas a las seis vistas a
1440 × 910, mediana de las vueltas 2-6 (la 1.ª es la construcción). Para comprobar la invalidación,
cambiar un dato por el mismo camino que el usuario (ficha, píldora, `__mark_finished_episode`,
`EpisodeRefresher.__apply`, `migrate_anime_identity`) y anotar qué vistas reconstruyen en la vuelta
siguiente y cuáles no.

Peticiones de referencia en toda una fase: ~25-45 GET a los sitios, siempre espaciadas, ningún 403.

## 6n. El arnés del manga *(2026-12-21 a 2026-12-24)*

El de la 0.5.0, hecho para quedarse: está en `.claude/plan-manga/arnes/`, con un `README.md` que dice qué hace cada
script, **qué no mide** y si está validado. ⚠️ `.claude/plan-manga/` no va en el repositorio.

| Para… | Script |
|---|---|
| Comparar la aplicación de anime entera entre dos `src/`, sin red | `gui_anime.sh` y `gui_comparar.sh`: capturas píxel a píxel, y BD, contadores, pósters y peticiones tras 40 gestos |
| Solo la ficha de anime | `gui_ficha.sh` |
| El gestor de anime, sin red | `foto_anime.py` (sustituye al script de §4 para comparar dos versiones) |
| La aplicación en el modo manga, sin red | `gui_manga.py`, `gui_ficha_manga.py`, `gui_lector.py`, `gui_sitios.py`, `gui_puente.py`, `gui_estado.py`, `gui_paginas.py`, `gui_tipos.py` |
| «Te puede interesar» por género, en los dos medios, sin red | `gui_generos.py` |
| El orden de «Buscar» en AnimeAV1, **con red** | `gui_orden.py` |
| El `.exe`, manejado por dentro y **con red** | `en_exe.sh`: `anime`, `manga` y `vuelve` en carpeta limpia, e `interesa` y `arreglos` sobre una copia de la biblioteca |
| Las animaciones, sin red | `gui_animaciones.py`: `mueve` y `fugas`, a la vez; `tiempos`, solo. Si quedan bien, hay que mirarlo |
| «Inicio», el filtro +18 y las carátulas, sin red | `gui_inicio.sh`, `gui_filtro.py` y `gui_caratulas.py` |
| Fichas que llegan tarde, sin red | `gui_tarde.sh` (~70 s): retiene cada respuesta y la suelta cuando dice el guion |
| Todo el manga de una vez | `todo_manga.sh` (~6 min) |
| Lo mismo contra los sitios de verdad | el modo `real` de cada uno. **Es el que encontró los fallos de identidad** |
| Una caja de arena con 18 mangas de ejemplo, para usarla con las manos | `probar.py` |

Los de tiempos y los que mueven el ratón, **de uno en uno**. Los demás, de cuatro en cuatro: con ocho se estorban.

## 6m. Lo que engaña a un script o a una medición *(2026-11-08)*

Trampas que mienten a un **script de verificación** o a una **medición**, no a la aplicación: en la app no
pasan, o no son lo que parecen. Las cinco primeras son del plan de la 0.5.0; las de la tabla del final, del manga.

**`after()` desde un hilo sin `mainloop()` en el principal no avisa** ✅

Con un `tk.Tk()` oculto y `root.update()` en bucle, `after()` desde un hilo lanza
`RuntimeError: main thread is not in main loop`, y `FranchiseService` (como `EpisodeRefresher`) lo
traga como «la ventana se cerró».

- **Síntoma**: el script **se queda esperando el callback para siempre**, sin error.
- **Cómo evitarlo**: en los scripts, esperar con `root.mainloop()` y `root.quit()` en el callback. En la
  aplicación no pasa: Tk está en `mainloop()`.

**`requests.get()` llega a `Session.request` con el método en minúsculas** ✅

`requests.get()` pasa `'get'`; la `Session` de JKAnime y `thread_session()`, `'GET'`.

- **Síntoma**: un contador de peticiones que compare `== "GET"` da falsos «ha habido un POST».
- **Cómo evitarlo**: normalizar con `.upper()` al contar.

**Las listas del hub se reasignan al terminar la carga del arranque** ✅

`MainWindow.finished_animes` y compañía se **reasignan** (no se mutan) cuando acaba la carga.

- **Síntoma**: un script que guarda `app.finished_animes` justo tras crear la ventana se queda con la
  lista vacía de antes de cargar.
- **Cómo evitarlo**: leerlas en el momento de usarlas, nunca guardarlas al arrancar. Es la misma
  familia que la [trampa 18](10-invariantes-y-trampas.md): esas listas solo se llenan al arrancar.

**`CTkScrollbar._draw()` llama a `update_idletasks()` por dentro** ✅

- **Síntoma**: en `cProfile`, el repintado de toda una página aparece como **80 ms en
  `CTkScrollbar.set`**, y parece que lo caro es la barra de desplazamiento.
- **Cómo leerlo**: el `set` lo dispara el cambio de alto del contenido y **arrastra todo el repintado
  pendiente** de Tk. Lo que mide es el coste de Tk, no el de la barra.

**Un hilo de póster retiene la ficha entera hasta que termina su descarga** ✅

Guarda el método de entrega (`deliver`), y con él `self`: la ficha.

- **Síntoma**: en un bucle rápido de aperturas, las imágenes de Tk «crecen» de 35 a 67 y luego se
  estabilizan. Era una fila con póster de AnimeFLV, que tarda 10 s en fallar.
- **No es una fuga**: dura lo que el *timeout*. Para medir memoria (§6j), usar pósters que no dependan
  de un sitio lento, o esperar a los hilos. Con pósters que no cuelgan: **26 imágenes sin la pestaña
  y 32 con ella**, iguales en 25 vueltas.

**Las del manga** *(2026-12)* ✅

| Qué engaña | Síntoma | Cómo se evita |
|---|---|---|
| Un gesto lanzado **fuera** del bucle de Tk | Lo que mande un hilo mientras dura se pierde, de forma intermitente; y **un bloqueo de hilos no puede darse**: 150 fichas sin fallo que no probaban nada | El gesto va con `after(0, …)`, dentro del bucle |
| El primer `mainloop()` de CustomTkinter hace un `update()` antes de entrar | Un script con `after(ms, quit)` se cuelga para siempre: el `quit` se gasta ahí | Rearmarlo, y `faulthandler.dump_traceback_later()` |
| Una respuesta guardada no enseña que una imagen es de otra obra | Todo en verde con la carátula de *Shangri-La Frontier* en 13 fichas | Una pasada con red **mirando las capturas** |
| Una comprobación que se compara consigo misma, o que no puede fallar | «Ninguna para adultos» con cinco delante | Comprobar también el caso contrario |
| Una vista conservada sigue en el árbol de Tk | El script pulsa la rejilla de otra vista, escondida | Quedarse con lo que tenga `winfo_ismapped()` |
| Una ventana minimizada no pinta | Un paso de desplazamiento mide 0,1 ms y parece perfecto | Mirar `state()` durante la medida |
| Un clic antes de que el lienzo esté en pantalla, o la lectura justo después de mover el ratón | Parece que no funciona | 120 ms de bucle antes; hasta 40 ms después |
| Varias aplicaciones a la vez | Se quitan el foco (las teclas no llegan) y pintan hasta seis veces más despacio | De cuatro en cuatro, y `focus_force()` sobre quien lo tenía |
| El ratón de verdad encima de la ventana durante una captura | Una fila encendida que parece una regresión | Repetir la pasada de antes |
| Una caja de arena reutilizada | «Leído · 44 de 89» en vez de 41 | Borrarla al empezar |
| Una respuesta guardada envejece | Una portada sin «Ayer» | Ver si falla también sin el cambio |
| Esperar a «que haya panel» | Encuentra el de la ficha anterior | Esperar a que sea **otro** |
| Un comparador al que le faltan las dos carpetas | «0 distintos», y parece que todo está igual | Cero ficheros es un fallo |
| El equipo ocupado por otra cosa | Los tramos agotan su tope, también con el código de antes | `ALAVEZ=2 ARNES_TOPE=200`, y repetir con el código de antes |
| El arnés sale del bucle de Tk entre tramos, y `after()` desde un hilo se rinde al segundo | Una respuesta que a veces no llega: parece un fallo de la aplicación | `app_manga.py` insiste |
| La caja de arena copia la biblioteca **real** | Una prueba falla o pasa según lo que tenga guardado el usuario ese día | Comparar siempre con el código de antes, el mismo día |
| Medir en un disco que no es el de la aplicación | 5 ms en C:, 125 en D:, que es mecánico | Medir donde vive la aplicación |

## 7. Checklist de regresión manual por vista

Sin tests automáticos, esto es lo que hay. Marca lo que compruebes.

### 7.0 Las cuatro dimensiones

El recorrido completo es **8 vistas × 2 temas × 2 estados de barra**. No es tanto como parece: el
tema y el plegado no cambian de vista, así que se hacen dos pasadas de ocho.

| Dimensión | Valores |
|---|---|
| Vistas | Inicio · Nuevos lanzamientos · Favoritos · Viendo · Pendientes · Finalizados · Buscar · Ficha |
| Tema | `Light` · `Dark` · y **`System`**, que es el valor de fábrica |
| Barra | desplegada (224 px) · plegada (84 px) |
| Biblioteca | con datos · **vacía** (los estados vacíos solo se ven así) |

### 7.1 Arranque
- [ ] Se abre en **«Inicio»**, en ~1 s, con lo guardado y sin esperar a la red.
- [ ] Con la red en marcha, **nada cambia de sitio**: solo textos y sellos.
- [ ] Un clic en una tarjeta retoma: el episodio que toca, o el manga por su página.
- [ ] Sin ningún manga guardado: ni `DB_Mangas.db` ni una petición a esos sitios, y una invitación en su lugar.
- [ ] **El fondo es uno solo** mientras se abre ([regla R7](10-invariantes-y-trampas.md)). A ojo se falla: muestrear píxeles;
      `#14161A` en oscuro y `#F4F5F7` en claro.
- [ ] 🔴 **Sin conexión**: «Inicio» sale entero, dice que no la hay y deja reintentar.
- [ ] La barra recuerda si la dejaste plegada (`sidebar_collapsed` en `DB_user.db`).

### 7.2 Barra lateral
- [ ] «Inicio» y los seis destinos de siempre, en este orden: Inicio · Nuevos lanzamientos · Favoritos · Viendo · Pendientes ·
      Finalizados · Buscar. **Ninguno lleva la palabra «Anime»**.
- [ ] El activo tiene fondo `CARD` y la barrita de 2 px en `ACCENT` a la izquierda.
- [ ] 🔴 **Los siete se ven**. Si salen en blanco, es la [trampa 16](10-invariantes-y-trampas.md).
- [ ] Los contadores cuadran con lo que hay en cada pestaña.
- [ ] Marcar un estado desde la ficha **mueve el contador en el acto**
      ([trampa 18](10-invariantes-y-trampas.md)).
- [ ] Plegar (««»): la barra baja a 84 px, quedan los iconos a 48 × 48 y el contador pasa a globo
      arriba a la derecha. El pie pierde las etiquetas y el desplegable de apariencia.
- [ ] Desplegar la devuelve exactamente a como estaba.
- [ ] El **pin** sale azul si el proveedor que usas es tu predeterminado, gris si te has desviado.

### 7.3 Nuevos lanzamientos
- [ ] Rejilla de **6 columnas** a 1440, pósters de 176 × 264 con esquinas redondeadas.
- [ ] Paginador de **12** al pie: «Mostrando 1-12 de 20».
- [ ] **Maximizada son 8 columnas y «Mostrando 1-16 de 20»**, con las dos filas llenas y sin
      franja de fondo a la derecha. Al restaurar, vuelve a 6 y a 12.
- [ ] Banda «Retomar donde lo dejaste» arriba con hasta **3** tarjetas, cada una con «Siguiente:
      episodio N de M» y su barra de progreso.
- [ ] **La banda no se pinta si no hay nada que retomar**: ni etiqueta ni hueco.
- [ ] Clic en una tarjeta de «Retomar» abre la ficha **del anime guardado**, no la de un homónimo.
- [ ] Clic en la rejilla → cursor «watch» → ficha.
- [ ] **Un anime en emisión con capítulo nuevo se corrige solo**: con la fila desactualizada, al
      entrar en la vista la tarjeta pasa de «Lo has visto entero» a «Siguiente: episodio N de N» en
      un segundo o dos, **sin recargar la portada ni abrir la ficha**, y por consola sale
      «*X* pasa de N a M episodios» ([regla R9](10-invariantes-y-trampas.md)).
- [ ] **Sin conexión, la banda no se rompe ni se vacía**: las tarjetas siguen con el dato guardado
      y no se escribe nada en la BD.
- [ ] **Salir de la vista mientras se piden los datos no revienta nada**: entrar y cambiar de
      sección enseguida no debe dar `invalid command name …!ctkcanvas` por consola.
- [ ] *(2026-10-27)* **«Viendo» y «Pendientes» también se corrigen solos, y en el sitio**: con
      filas rebajadas en una **copia** de la BD, la barra, «N de M episodios», el subtítulo y la
      duración de «Pendientes» cambian sin reconstruir la lista; una fila sin episodios gana su barra
      y una vista entera gana su píldora «Episodio N →». «Pendientes» **no** se reordena hasta la
      siguiente visita. Volver a entrar antes de 30 min no lanza ninguna petición.
      ✅ Hecho con un arnés que frena 2,5 s las peticiones `strict=True` y navega con `navigate_to()`,
      sin teclas sintéticas; y el servicio aislado, con proveedor y persistencia falsos (21
      comprobaciones: `strict`, un hilo por proveedor, prioridad, proveedor caído, relectura de la
      fila, caducidad y copia de la ficha cacheada). Ver [03 §11](03-flujos-de-ejecucion.md).

### 7.4 Favoritos
- [ ] Rejilla de **5 columnas** a 1440, pósters de 216 × 324 — los más grandes de la aplicación.
- [ ] Paginador de **10**.
- [ ] **Maximizada son 7 columnas y paginador de 14**, con las estrellas y el proveedor alineados
      bajo cada título.
- [ ] Cinco estrellas bajo cada título, con **medios puntos**, y la cifra a su derecha.
- [ ] Pulsar la mitad izquierda de la tercera estrella pone 2,5; la derecha, 3,0.
- [ ] 🔴 **Calificar NO reordena la rejilla**: el anime se queda donde estaba aunque el orden sea por
      calificación. Si se recolocara, la segunda estrella caería sobre otro anime.
- [ ] Volver a pulsar la misma calificación la **quita** (vuelve a «sin calificar», que no es cero).
- [ ] El desplegable ofrece «Mi calificación» y «Título (A-Z)», y **la elección sobrevive al
      reinicio** (`favourites_order`).
- [ ] Ordenando por calificación, **lo no calificado va al final**, nunca primero.
- [ ] El sello sobre el póster dice qué **más** es el anime (Viendo / Pendiente / Finalizado), y
      **nunca «Favorito»**: sería el dato repetido que prohíbe el diseño.
- [ ] 🔴 **El sello se lee sobre una carátula blanca** (prueba con *Dragon Ball Daima*), en los dos
      temas. Fondo oscuro opaco, texto blanco, color del estado solo en el glifo.

### 7.5 Viendo
- [ ] Cascada de una fila por anime, póster de 70 × 100, fila de 132 px.
- [ ] **Sin paginador**: caben de una vez.
- [ ] Panel de 290 px a la derecha con «Lo último que veías» y su botón.
- [ ] El panel recorre los **tres** identificadores guardados: si el más reciente ya no está en
      esta pestaña, enseña el siguiente.
- [ ] Barra de progreso y «N / M vistos» en cada fila.
- [ ] **Hover**: la fila se resalta con `CARD_HOVER` y aparece la píldora «Episodio N →».
- [ ] 🔴 **La píldora no se apaga al ir a pulsarla**, y la fila **no cambia de ancho**
      ([trampa 20](10-invariantes-y-trampas.md)).
- [ ] **La píldora se colorea al pasar por encima** (`ACCENT_SOFT`), además de resaltarse la fila.
      Hasta el 2026-09-01 no lo hacía: la fila le pisaba su hover ([regla R11](10-invariantes-y-trampas.md)).
- [ ] **Pulsar «Episodio N →» abre la ficha con ese episodio desplegado**, no arriba del todo, y
      con sus servidores a la vista.
- [ ] **«Seguir por el N» del panel hace lo mismo**; pulsar el **póster o el título** del panel
      abre la ficha a secas.
- [ ] 🔴 Con un anime largo (One Piece, episodio 1164), la ficha enseña **ese episodio solo**, con los
      botones de anterior y siguiente y el número puesto en «Ir al episodio…»: cae fuera de los 25.
- [ ] El proveedor de cada fila aparece a la derecha.

### 7.6 Pendientes
- [ ] Cascada con póster de 56 × 80, fila de 113 px, **sin barra de progreso**.
- [ ] A la derecha, «N episodios · Proveedor».
- [ ] Desplegable de orden: **Más cortos primero** (por defecto) · Más largos primero · Título (A-Z).
- [ ] 🔴 **Lo que no tiene lista de episodios va al final en los dos sentidos**: «no se sabe cuánto
      dura» no es «dura poco».
- [ ] La elección **sobrevive al reinicio** (`pending_order`), como la de Favoritos.
- [ ] 🔴 **Hover** → píldora «Empezar»; pulsarla **mueve el anime a «Viendo»** y **mueve los
      contadores de la barra**. Hasta el 2026-09-01 **no movía nada**: su `command` no llegaba a
      ejecutarse ([regla R11](10-invariantes-y-trampas.md)). Compruébalo volviendo a «Pendientes»:
      el anime ya no tiene que estar.
- [ ] Y abre la ficha **por el primer episodio**, desplegado y con sus servidores; la lista sale
      **de menor a mayor** y el botón de orden dice «Menor a mayor ↑».
- [ ] Con el episodio 1 a la vista, la ficha **no se desplaza**: el póster y la sinopsis siguen
      arriba. Solo se desplaza cuando el episodio no cabría en pantalla.

### 7.7 Finalizados
- [ ] Rejilla de **6** y paginador de **12** a 1440; **8 y 16** maximizada.
- [ ] Sello «✓ N / M» sobre cada póster, arriba a la izquierda.
- [ ] Un finalizado **sin lista de episodios** dice «Finalizado», **no «0 / 0»**.
- [ ] Los números son los **reales y sin corregir**: un «3 / 12» significa que lo marcaste a mano.

### 7.8 Buscar
- [ ] **No tiene título de vista**: el campo de 620 px con la lupa dentro *es* la cabecera.
- [ ] Fila de fichas de género: 7 visibles + «Más géneros (33)».
- [ ] Las fichas dicen **«Acción» y «Ciencia ficción», con tildes** (salen de `.name`, no de `.value`).
- [ ] Tocar una ficha busca **en el acto**, sin botón de aplicar; la seleccionada pasa **primera**,
      con `ACCENT_SOFT`, borde `ACCENT` y una ✕.
- [ ] **La ficha seleccionada no se mete encima de la de al lado**: la ✕ se ve entera y el hueco
      hasta la siguiente es el mismo que entre dos fichas sin seleccionar. Probar con **varias**
      activas a la vez y con la fila desplegada («Más géneros»), que es cuando envuelve en varias
      líneas ([regla R10](10-invariantes-y-trampas.md)).
- [ ] **Plegar la barra lateral re-envuelve las fichas** sin solaparlas ni desbordar por la
      derecha, y sin meterse debajo del desplegable de orden.
- [ ] En AnimeAV1, «Orden: calificación» y «alfabético» son de todo el catálogo: la página 2 sigue donde acabó la 1.
- [ ] 🔴 **Texto y géneros no se combinan: manda el último gesto.** Buscar por texto apaga las fichas;
      tocar una ficha vacía el texto.
- [ ] Mientras busca, la línea de estado dice «Buscando animes…» y la rejilla se vacía. **No hay GIF.**
- [ ] La línea de resultados dice **quién respondió de verdad**: con una consulta que AnimeAV1 no
      tenga, debe salir «… en JKAnime» (el fallback), no el proveedor del desplegable.
- [ ] Sello «ya lo tienes» sobre los resultados guardados, **también cuando el slug no coincide** y
      el cruce es por título.
- [ ] 🔴 Abrir un resultado sellado y marcarle un estado **no crea una fila duplicada**
      ([trampa 13](10-invariantes-y-trampas.md)).
- [ ] Paginador: con un género («Acción») debe salir «Página 1 de 50» y los botones deben traer
      resultados distintos.
- [ ] Salir y volver: se restaura la última búsqueda sin repetir la petición.

### 7.9 Ficha del anime
- [ ] Póster de 248 × 372 redondeado, título a 30, sinopsis y fichas de género **con su contorno**.
- [ ] Sinopsis de AnimeAV1 **con tildes correctas** («título», no «tÃ­tulo»).
- [ ] **Los estados van sobre la carátula** (0.6.0): el corazón se enciende y se apaga; el pie dice la sección, o
      «Marcar como…», y abre la lista hacia arriba. Pulsar fuera o Esc la cierran sin cambiar nada.
- [ ] Elegir «Viendo» quita «Finalizado» y «Pendiente», y los contadores de la barra cambian.
- [ ] Con el teclado: Tab llega al pie, las flechas recorren la lista y Entrar elige.
- [ ] **La información rodea la carátula**: con sinopsis larga, sigue por debajo a todo el ancho; con una corta, géneros
      y barra de vistos acaban a la altura del pie. Al cambiar el ancho de la ventana, nada se monta.
- [ ] El panel **«El manga»** está a la derecha (debajo, en una ventana estrecha) y **no pide nada** hasta pulsarlo.
- [ ] Las filas de episodio dicen **«Episodio N»**, sin repetir el título del anime.
- [ ] Aparecen **25** como máximo, y **la lista lo dice** cuando hay más.
- [ ] El botón de orden dice **el orden que llega del proveedor**, no siempre «Mayor a menor».
- [ ] Marcar el episodio 10 marca del 1 al 10; desmarcar el 5 desmarca **solo** el 5.
- [ ] Clic en un episodio despliega los servidores debajo **sin empujar la lista**; volver a pulsar
      los repliega. Mientras carga, la fila y el hueco dicen «Buscando servidores…» y **la ventana
      se puede desplazar** (desde el 2026-09-24 la petición va en un hilo,
      [07 C5](07-concurrencia-e-hilos.md)). Plegar mientras carga no pinta nada al llegar la respuesta.
- [ ] 🔴 **Bajar el ratón despacio por toda la lista de episodios**: en cada momento hay **una
      sola** fila resaltada, y al sacar el ratón no queda ninguna. Si se quedan encendidas las que has
      recorrido, es la [regla R8](10-invariantes-y-trampas.md); recórrela de píxel en píxel
      ([§6b](#6b-recorrer-el-hover-con-el-puntero-2026-09-01)). El separador de 1 px que la provocaba
      se quitó en la 0.5.0, pero cualquier hijo nuevo de la fila sin atar la reabre.
- [ ] Al **plegar** los servidores con el ratón encima, la fila se queda en color de hover, no
      apagada bajo el cursor.
- [ ] Los servidores que **no** se pueden ver dentro llevan **↗**; elegir uno de ellos abre el
      navegador. Elegir uno sin ↗ abre el reproductor encima de la ficha (§7.13).
- [ ] Dos servidores con el mismo nombre salen como «Desu» y «Desu 2», y cada uno abre su URL
      ([regla R14](10-invariantes-y-trampas.md)).
- [ ] Con la red caída, el clic muestra un **diálogo de error** y no deja la app muda.
- [ ] **Identidad partida**: con JKAnime seleccionado, abrir un anime guardado desde AnimeAV1 debe
      sacar «⚠ En tu biblioteca: AnimeAV1» en ámbar y el botón «Actualizar a JKAnime».
- [ ] Migrar **conserva los episodios vistos y las cuatro categorías**, y **no duplica**.
- [ ] 🔴 **Salir de la ficha y entrar en otra vista**: la vista siguiente ocupa el ancho completo. Si
      sale apretada a la izquierda, es la [trampa 19](10-invariantes-y-trampas.md).

**Pestañas, temporadas y «Te puede interesar»** (0.5.0, 2026-10-28):

- [ ] 🔴 **Abrir la ficha hace las mismas peticiones que antes**: 1 GET en AnimeAV1, de una a
      tres en JKAnime ([05 §3b](05-proveedores-y-scraping.md)), y **ninguna** más; 0 si el refresco acaba de traerla. Se comprueba contando peticiones (§6l); a ojo no se ve.
- [ ] La ficha abre en **«Episodios»**, con la barra de pestañas encima de la lista (contador, orden y
      «Ir al episodio…» a la derecha). Con solo «Episodios» (sin relacionados, o AnimeFLV), la barra
      sigue estando.
- [ ] Con precuela o secuela, la cabecera enseña «◀ Temporada anterior» / «Temporada siguiente ▶» con
      la píldora del estado de **tu** fila; sin ninguna, no hay línea.
- [ ] «Temporadas y relacionados» aparece **solo** si hay relacionados. Abrirla: Kusuriya S2 → 2 GET;
      SnK → 6 GET de recorrido + 1 a JKAnime para formatos. Volver a abrirla en la sesión → **0**.
- [ ] Carrusel: 5 a la vista, la actual centrada si se puede, flechas de una en una con «3–7 de 7» y
      apagadas en su extremo; sin flechas si cabe entera. Mientras recorre, «recorriendo la franquicia…».
- [ ] «Otros» agrupados por formato; borde continuo (del proveedor), discontinuo (deducido) o «…»
      punteado (pidiéndose); siglas solo si lo dio **otro** proveedor; sellos de lo guardado.
- [ ] 🔴 Abrir un relacionado **guardado** abre **su fila** (sus estados encendidos); marcar y
      desmarcar un estado no cambia el **recuento de filas** de la copia (trampa 13).
- [ ] Abrir uno **no guardado**: 1 GET `strict=True` al proveedor de la ficha y ninguna fila nueva.
- [ ] «← Volver a …» vuelve a la ficha anterior **sin red** y por la pestaña en la que estaba; dos niveles se deshacen
      en orden. Cambiar de vista por la barra borra la cadena.
- [ ] «Te puede interesar» aparece si algún género traduce. Empieza por lo que caracteriza al anime; pulsar otra ficha se ve en el
      acto y no mueve las demás. AnimeAV1 sustituye; JKAnime suma un género y una demografía. Abrirla = **1** búsqueda (3 como mucho);
      «Ver otros 4» = 0 si hay candidatos; nada finalizado, ni el propio anime, ni su franquicia; los
      sellos coinciden con los de «Buscar».
- [ ] Sin red: «No se han podido buscar…» + **«Reintentar»**, que pinta al volver la red, y **la app
      no se congela** al pulsarlo ([regla R20](10-invariantes-y-trampas.md)).
- [ ] Terminar el **último** episodio de una temporada con secuela: la tarjeta de fin ofrece «Empezar
      <secuela>», que abre la secuela por el episodio 1 con «← Volver a …».
- [ ] Cambiar de ficha **mientras** se recorre la franquicia: sin `Traceback` ni `invalid command name`.

### 7.10 Estados vacíos

Solo se ven con la biblioteca vacía o sin red. Para provocarlos sin tocar tus datos, la copia de
[§6j](#6j-medir-fugas-de-memoria-widgets-e-imágenes-2026-10-21), con **todas** las rutas `resources*` desviadas, y borrar en
ella los tres `.db` **antes** de construir `MainWindow`. 🔴 No basta con desviar la persistencia del anime y la de las
preferencias: `has_mangas()` busca `DB_Mangas.db` por su cuenta y el arranque abriría la biblioteca real de manga.

- [ ] Las **6** vistas tienen icono, frase y un botón que lleva a alguna parte.
- [ ] 🔴 **La portada no dice «no tienes nada»**: dice «No se han podido cargar los estrenos» y
      ofrece «Reintentar». El catálogo no es del usuario.
- [ ] «Buscar» **no ofrece «prueba con otro proveedor»**: el gestor ya los ha probado todos. Ofrece
      borrar la búsqueda o quitar los filtros.
- [ ] Los botones navegan de verdad y **la barra lateral marca el destino** al llegar.

### 7.11 Tema y plegado
- [ ] `Light`, `Dark` y `System` cambian el aspecto **sin reiniciar** y sin dejar textos negros sobre
      negro.
- [ ] El texto de la barra lateral nace correcto en los dos temas: los colores son tuplas
      `(claro, oscuro)` y los resuelve CustomTkinter. *(La deuda que había aquí murió con la fase 1.)*
- [ ] Texto sobre `ACCENT` legible en los dos temas (`ACCENT_INK`: blanco en claro, casi negro en
      oscuro).
- [ ] Con la barra **plegada**, las 8 vistas se ensanchan a 1 356 px y **nada se sale ni se recorta**.
- [ ] La sinopsis de la ficha **sí** se ensancha al plegar y al maximizar: usa todo el ancho de su
      columna. *(Tenía tope de 74 caracteres hasta el 2026-09-02; se quitó porque dejaba una franja
      vacía a la derecha.)*
- [ ] La sinopsis **envuelve al ancho de la ventana** y no conserva los renglones del proveedor,
      pero **sí conserva sus párrafos**: «One Piece Film: Red» se lee en tres bloques separados por
      una línea en blanco ([regla R13](10-invariantes-y-trampas.md)).

### 7.12 Regresión global

- [ ] *(0.5.0)* **Volver a una vista ya visitada es inmediato** (37-136 ms frente a 226-466) y
      enseña lo mismo que dejaste: el texto del buscador local y su filtro, y la página del paginador.
      El desplazamiento vuelve arriba.
- [ ] 🔴 **Ninguna vista enseña datos viejos**: cambiar un estado desde la ficha, «Empezar» en
      Pendientes, terminar un episodio o «Actualizar a X», y volver a cada vista afectada. Si alguna
      sigue igual, la firma no recoge ese dato ([03 §18](03-flujos-de-ejecucion.md)).
- [ ] Calificar en Favoritos y volver: el orden por calificación **se actualiza**
      ([trampa 37](10-invariantes-y-trampas.md)).
- [ ] Maximizar con una vista de rejilla **oculta**: al volver, sus columnas son las que caben.
- [ ] `SELECT COUNT(*) FROM ANIMES` antes y después de toda la sesión → el mismo número, salvo lo que
      hayas añadido a propósito.
- [ ] `SELECT COUNT(*) FROM ANIMES WHERE provider_id IS NULL` → cuenta que **solo baja**, nunca sube.
- [ ] `sha256` de `DB_Animes.db` idéntico si la sesión era de solo mirar **y no ha salido ningún capítulo**: el refresco escribe
      `episodes`, y lo dice por consola («*X* pasa de N a M episodios»).
- [ ] `git grep -nE "#[0-9A-Fa-f]{6}" -- src/` devuelve **solo** `src/gui/theme.py`.

### 7.13 Reproductor *(2026-10-20)*

Contra el diseño aprobado. **Siempre sobre copia de la BD**
si el anime está guardado: terminar un episodio escribe ([§6i](#6i-verificar-el-reproductor-en-la-aplicación-2026-10-20)).

**Abrir y ver**
- [ ] AnimeAV1: `HLS` (zilla) y `MP4Upload` **se ven** y **se oyen**. JKAnime: `Desu` y `Magi` igual.
- [ ] El panel sale **encima** de la ficha, que sigue debajo desplazada hasta el episodio; la fila
      dice «▮ Reproduciendo · <servidor>».
- [ ] La columna de la izquierda: «← Volver a la ficha», estado, título, «**Episodio N** de M ·
      servidor X», proveedor, fichas de servidor (la activa resaltada, las de fuera con ↗), progreso y
      «Siguiente episodio».
- [ ] La barra, en orden: anterior · −10 · play/pausa · +10 · siguiente · progreso · tiempo ·
      volumen · pantalla completa. Pausa congela la imagen; ±10 saltan **10 s exactos**; soltar la
      barra de progreso salta allí.
- [ ] Volumen: clic silencia; al pasar el ratón sale el deslizador vertical y **se puede llegar a él**
      sin que se cierre. El siguiente episodio suena al mismo volumen.

**Degradación — lo que no puede romperse nunca**
- [ ] 🔴 Un servidor con ↗ (UPNShare, Mega…) **abre el navegador** y el recuadro dice «X se abre en tu
      navegador», con «Ver aquí con Y» si hay otro que sí se ve.
- [ ] 🔴 Un servidor que no responde (zilla caído) cae al navegador a los **~20 s**. Uno que
      responde **lento** cae a los **30 s** (`LOAD_TIMEOUT_S`, [regla R15](10-invariantes-y-trampas.md)),
      y mientras tanto la columna sigue respondiendo y se puede pulsar otro servidor.
- [ ] 🔴 Sin `vendor/libmpv-2.dll`, la app arranca igual y **todo** servidor acaba en el navegador.

**Navegar y terminar**
- [ ] Anterior/siguiente cambian de episodio **por el mismo servidor** si lo tiene; en el primero,
      «anterior» está apagado, y en el último, «siguiente» y «Siguiente episodio».
- [ ] Al llegar al final: tarjeta «Has terminado el episodio N» con «Volver a la ficha» y «Ver el
      episodio N+1». Si el anime **está guardado**, franja «✓ Marcado como visto · N de M» y la fila
      marcada en la BD (acumulativo). Si **no** lo está, sin franja y **sin fila nueva**.
- [ ] La ✕ retira el aviso y deja el último fotograma; play pasa a «repetir».
- [ ] 🔴 «← Volver a la ficha» a mitad de episodio **no** saca la tarjeta de fin ni marca nada
      ([trampa 24](10-invariantes-y-trampas.md)).

**Pantalla completa**
- [ ] Ocupa **el monitor donde está la ventana**, también el secundario ([trampa 28](10-invariantes-y-trampas.md)).
- [ ] La barra flotante sale al mover el ratón y se va a los 5 s **con el cursor**; no se va con el
      ratón encima ni con el volumen abierto.
- [ ] `Alt+Tab` a otra aplicación: la barra **no** se queda flotando encima de ella.
- [ ] El fin de episodio a pantalla completa saca la tarjeta centrada **y la barra**; `Esc` sale y la
      tarjeta queda en el recuadro acoplado.
- [ ] `Esc` devuelve la ventana a su sitio y tamaño, con la barra lateral como estaba (también
      plegada).

**Salir**
- [ ] Cambiar de vista o cerrar la ventana con un episodio sonando: **deja de sonar**, y no quedan
      procesos ni hilos de mpv.
- [ ] La consola no tiene ni un `Traceback` ni un `invalid command name`.

### 7.14 Manga *(2026-12-24, versión 0.6.0)*

- [ ] 🔴 **Sin entrar en el modo manga, nada cambia**: ni una petición a sitios de manga, ni `DB_Mangas.db`.
- [ ] El otro medio, debajo del título de la barra, cambia de modo. Se vuelve a la portada de cada uno, y se arranca en
      el último. La primera vez de todas, la portada tarda unos 20 s ([14 §1.4](14-manga.md)).
- [ ] La portada: arriba, por dónde ibas; abajo, lo nuevo por días. «Seguir leyendo» abre **en la página**.
- [ ] «Buscar»: los sitios llegan de uno en uno y lo que se ve no se mueve. Lo que ya es tuyo lleva su sello.
- [ ] La ficha: se completa sola con los demás sitios; la lista entera se desplaza sin saltos; el interruptor marca
      **hasta ahí** y ofrece «Deshacer»; «En N sitios ›» dice dónde está.
- [ ] 🔴 Abrir la misma obra desde otro sitio **no crea otra fila** al marcar un estado.
- [ ] «Te puede interesar»: las fichas se suman; con demasiadas, «No hay…» y «Quitar». A la derecha, debajo de la raya, Todos ·
      Manga · Manhwa · Manhua: cada uno enseña solo los suyos, conserva los géneros y en la siguiente ficha sigue elegido.
- [ ] El lector: tira, página y doble; **→ avanza en los tres**, y en doble la primera va a la derecha; F, pantalla
      completa en el monitor de la ventana; H, la ayuda; Esc, salir. Al llegar al final leyendo se marca; saltando, no.
- [ ] Cerrar la aplicación a mitad de página y volver: «Retomar» abre en la misma.
- [ ] Sin red: la biblioteca, los contadores y el buscador local siguen; un capítulo dice por qué no abre y ofrece el
      navegador.
- [ ] El puente: «Buscar el manga» en la ficha de un anime, y «← Volver a …». Uno original dice que no tiene.

---

## 8. Limpieza

Al terminar cualquier verificación:

```powershell
git status    # debe mostrar SOLO lo que tenías antes de empezar
```

- Ningún script de prueba dentro del repo.
- `resources/DB/DB_Animes.db` y `DB_Mangas.db` con el `sha256` de antes, si no has lanzado la app sobre ellas.
- ⚠️ Si has ejecutado la app, `resources/images/recent_animes/` **habrá cambiado** (se re-cachean
  pósters). Está en `.gitignore`, así que no ensucia `git status`.
- 🔴 `resources/DB/DB_user.db` son las preferencias **del usuario**: ni se borra ni se vacía al limpiar. Con ella se van el
  proveedor fijado, los órdenes, «Retomar» y qué episodios son nuevos. Para probar sin preferencias, sobre una copia.
- ⚠️ Si has lanzado la app desde un script en segundo plano, **comprueba que no queda ningún proceso
  vivo**: `Get-Process python`. La app no termina sola y una instancia huérfana sigue sirviendo la
  ventana y bloqueando la BD.
- 🔴 **Antes de matar nada, mira de quién es cada proceso.** El usuario puede tener la app abierta, y
  `Get-Process` no distingue su instancia de la tuya. Cada lanzamiento deja **dos** procesos —el
  `python.exe` del entorno virtual reejecuta `D:\Python\python.exe`—, así que hay que mirar la línea
  de órdenes y la hora de creación antes de decidir:

  ```powershell
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
      Select-Object ProcessId, ParentProcessId, CreationDate, CommandLine | Format-List
  ```

  ⚠️ Y la captura por título (`MainWindowTitle -eq "Mi Biblioteca"`) coge **la primera que encuentre**:
  con dos instancias abiertas puedes estar mirando la del usuario, que además lleva el código de antes
  de tu cambio. Pasó el 2026-09-01.

### Capturar la ventana de la app sin robar el foco

Útil para verificar layout (un defecto de layout no lanza ningún error):

```powershell
# El objeto de Start-Process no publica MainWindowHandle con Tk: buscar por titulo.
$win = Get-Process | Where-Object { $_.MainWindowTitle -eq "Mi Biblioteca" }
# Capturar con PrintWindow(h, hdc, 2) -> PW_RENDERFULLCONTENT: funciona aunque
# la ventana este tapada y NO la trae al frente.
```

⚠️ **No** hagas una captura de pantalla completa para esto: recoge todo lo que el usuario tenga abierto.
