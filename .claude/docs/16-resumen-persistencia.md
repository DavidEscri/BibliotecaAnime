# 16 — Resumen de la persistencia

| | |
|---|---|
| **Fecha** | 2026-12-27 |
| **Última revisión** | 2026-12-27: contrastado con el código. Salió de `.claude/CLAUDE.md` para que no se cargue en cada sesión |
| **Cubre** | `src/dataPersistence/` y `src/utils/db/`, salvo lo del manga ([14](14-manga.md)) |

Es el **resumen** de la capa; el detalle está en los documentos que enlaza. Lo general —protocolo, manga, concurrencia,
convenciones— sigue en [`.claude/CLAUDE.md`](../CLAUDE.md).

---

## 2. Persistencia (`src/dataPersistence/animesPersistence.py` + `src/utils/db/sqlite.py`)

Tres bases de datos SQLite en `resources/DB/`, cada una con su clase derivada de `ServiceDB` y su propio
`SCHEMA` declarativo:

| BD | Clase | Contenido | Reemplazable |
|---|---|---|---|
| `DB_Animes.db` | `AnimesPersistence` | Tabla `ANIMES`: la **biblioteca real del usuario** | ❌ irrecuperable |
| `DB_Mangas.db` | `MangasPersistence` | Seis tablas: la **biblioteca de manga** ([`docs/14 §3`](14-manga.md)). No existe hasta entrar en el modo manga | ❌ irrecuperable |
| `DB_user.db` | `UserPersistence` | Tabla `USER_SETTINGS` (clave/valor): las preferencias de los dos medios | ✅ se regenera |

Detalle de `DB_user.db` y de por qué está separada: [`docs/13`](13-selector-de-proveedor.md).

Tabla única `ANIMES` en `resources/DB/DB_Animes.db`, creada en el primer arranque (`AnimesPersistence.start()`).

- **`AnimeField`** (enum) define columna + tipo SQLite de cada campo; `FIELDS`/`FIELD_TYPES` se derivan de él, así que
  **añadir una columna es añadir un miembro al enum**. `validate_db_integrity()` migra la BD existente
  en el siguiente arranque (ver más abajo). ✅ **Ejecutado de verdad el 2026-08-16** con `provider_id`,
  y por el camino caro —en la posición 2, con reconstrucción de tabla—: 25 filas antes y después, las
  otras 12 columnas idénticas.
- **`provider_id`** (columna 2, `VARCHAR(50)`) guarda el `value` de `AnimeProviderId`, o `NULL`.
  `NULL` y «un proveedor que ya no existe en el código» se tratan igual: se degradan a `None` al leer
  (`_provider_id_from_db`), **nunca lanzan**. Las filas antiguas se rellenan solas al abrir la ficha o
  al marcar un estado, y **solo si estaban a `NULL`**.
  ⚠️ La columna responde «**quién sirve este slug**», no «quién lo trajo»: cuando el mismo slug existe
  en varios sitios, queda anotado el que respondiera la primera vez ([trampa 14](10-invariantes-y-trampas.md)).
- **`AnimeRecord`** (dataclass) es la representación tipada de una fila. Conversión: `from_db_dict()` /
  `to_db_dict()` / `from_anime_info()`. La GUI trabaja con `AnimeRecord` para lo guardado y con `AnimeInfo` para lo que
  viene de la red — no son intercambiables (`anime_record.anime_id` vs `anime_info.id`, `poster_url` vs `poster`).
- Serialización no obvia:
  - `genres` y `episodes` → JSON. **`episodes` se guarda invertido** (`list(reversed(...))`) respecto al orden en que
    llega, que **depende del proveedor** ([trampa 3](10-invariantes-y-trampas.md)).
  - `watched_episodes` → JSON de **rangos comprimidos**: `{1,2,3,5}` se persiste como `[[1,3],[5,5]]`
    (`_episodes_to_ranges` / `_ranges_to_episodes`). Nunca escribas ese campo a mano.
- **Estados** (`AnimeStatus`): `FAVOURITE` es independiente; `WATCHING`, `FINISHED` y `PENDING` son mutuamente
  excluyentes — activar uno pone los otros dos a 0 (ver `_set_status`). `update_anime_to_not_finished` mueve el anime
  a *pendiente*.
- `_set_status` **inserta el anime si no existía**; los demás `update_*` no crean la fila. Si el anime no está, unos
  devuelven `False` y otros, `True` sin haber cambiado nada (`update_anime_episodes`, `…_not_favourite` y
  `…_not_pending`): la tabla, en la [trampa 4](10-invariantes-y-trampas.md).
- **`migrate_anime_identity()`** es la única operación que reescribe la identidad de una fila
  (`anime_id` + `provider_id`). Conserva `watched_episodes`, `last_watched_episode`, los cuatro
  estados y la calificación; sobrescribe título, póster, sinopsis, géneros y episodios. **Se niega a migrar si el
  `anime_id` destino ya lo ocupa otra fila**: no hay `UNIQUE` en la tabla, así que el `UPDATE` pasaría
  sin error y dejaría dos filas del mismo anime ([trampa 15](10-invariantes-y-trampas.md)).
- `sqlite.py` es una capa mínima: `SqlUtils` abre y cierra una conexión por operación (sin pool; `DB_Mangas.db` es la
  excepción, con una abierta y en modo WAL, [14 §3.5](14-manga.md)), captura las
  excepciones y devuelve `bool`. Los errores se imprimen, no se lanzan. `query_sql` recibe la lista de campos y
  devuelve `List[Dict]` mapeando posición → nombre de columna, así que **el orden de `FIELDS` debe coincidir con el
  orden de las columnas de la tabla**.

**Migraciones automáticas** (desde 2026-07-30). El esquema declarado es `AnimesPersistence.SCHEMA`, una lista de
`TableSchema` (`utils/db/sqlite.py`); la tabla `ANIMES` se deriva de `AnimeField`. `start()` llama a
**`validate_db_integrity()`**, que compara la BD física con `SCHEMA` y aplica la corrección mínima:

- tabla ausente → `CREATE TABLE`;
- solo faltan columnas al final → `ALTER TABLE ADD COLUMN` (sin mover datos);
- orden o afinidad de tipo distintos → reconstrucción en una transacción, copiando **por nombre de columna**.

Los tipos se comparan **por afinidad SQLite** (`sqlite_affinity()`), no por texto: `VARCHAR(100)` → `VARCHAR(200)` no
dispara nada. Antes de la primera modificación se copia el `.db` a `resources/DB/backups/`. Es idempotente. Las
columnas presentes en BD que no estén en `SCHEMA` **se descartan** al reconstruir (quedan en la copia).

Para añadir una columna o una tabla → `docs/11 §2` y `§2b`. **La migración es automática; actualizar `AnimeRecord`
(`to_db_dict` / `from_db_dict`) no lo es.**
