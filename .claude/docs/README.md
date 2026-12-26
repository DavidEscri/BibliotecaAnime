# Documentación técnica de BibliotecaAnime

| | |
|---|---|
| **Fecha** | 2026-12-26 |
| **Commit** | rama **`release/0.8.2`**, desde `develop` en `fa9aff9` |
| **Última revisión** | 2026-12-26 — **versión 0.8.2**: reglas R33 y R34 en [10](10-invariantes-y-trampas.md), las piezas nuevas en [02](02-mapa-de-modulos.md) y la deuda **B26**. 2026-12-25 — **versión 0.8.1**: `title` y `synopsis` de AnimeAV1 en [05 §3](05-proveedores-y-scraping.md); la ficha que llega tarde en [03 §3](03-flujos-de-ejecucion.md) y la regla R32; la deuda en [12 §4](12-deuda-tecnica-y-roadmap.md); recuentos. Antes, el mismo día, **0.8.0**: «Te puede interesar» en [03 §17](03-flujos-de-ejecucion.md), [06 §8](06-gui-y-vistas.md) y [14 §5.4](14-manga.md); los órdenes de AnimeAV1 en [05 §3](05-proveedores-y-scraping.md); recuentos. Antes, el mismo día, **0.7.0**: el arranque y «Inicio» en [03 §1](03-flujos-de-ejecucion.md), [06 §2](06-gui-y-vistas.md) y [14 §7](14-manga.md); el filtro +18 en [14 §1.11](14-manga.md); recuentos. La revisión completa anterior, 2026-12-24 (0.6.0) |
| **Último cambio** | ✅ 2026-12-26 — la interfaz, de 2 a 4 veces más rápida ([reglas R33 y R34](10-invariantes-y-trampas.md)). Antes, 2026-12-25 — cuatro correcciones, **B21, B22, B24 y B25**: sinopsis enteras, pósters que no se guardaban, fichas lentas que tapaban otra vista y una carátula ajena ([12 §4](12-deuda-tecnica-y-roadmap.md)). Antes, el mismo día, «Buscar» en AnimeAV1 ordena todo el catálogo por calificación o por título ([05 §3](05-proveedores-y-scraping.md)). Antes, el mismo día, «Te puede interesar» busca por los géneros que caracterizan a la obra, y se cambian con un clic, en las dos fichas ([03 §17](03-flujos-de-ejecucion.md)); y, en la 0.7.0, la aplicación **se abre en «Inicio»**, con lo guardado de los dos medios y sin esperar a la red. LeerCapitulo deja de colar obras explícitas en los listados, y una obra ya no hereda la carátula de otra biblioteca |
| **Siguiente tarea** | Ninguna ordenada por el usuario. Abiertas: la correspondencia capítulo ↔ episodio, el aviso de nueva temporada (**P5**), **B14** y **B11** — [12 §4 y §6](12-deuda-tecnica-y-roadmap.md) |
| **Cubre** | los **148** ficheros `.py` de `src/`: **118** con contenido (39 184 líneas en 116, sin los dos de las animaciones) + 30 `__init__.py`, ✅ **todos vacíos** |

`.claude/CLAUDE.md` es el **resumen de entrada** (qué es el proyecto, comandos, prohibiciones
y, por capas, qué documento leer). Esta carpeta es la **profundidad**: lo que hay que saber antes de tocar algo frágil.
No se duplica contenido; se enlaza.

---

## Marcas de procedencia

Toda afirmación de comportamiento va marcada:

| Marca | Significado |
|---|---|
| ✅ | **Verificado en ejecución** en esta máquina (scripts en [09-verificacion-y-pruebas.md](09-verificacion-y-pruebas.md)). Las tandas fueron el **2026-07-28** (base), **2026-07-30** (migraciones, encoding, pósters), **2026-08-06** (JKAnime, 50/50), **2026-08-07** (auditoría) y **2026-08-16** (`provider_id`, 351/351). Cada afirmación lleva su fecha donde importa |
| 📖 | **Leído en el código**, con ancla `fichero.py` → método, función o clase, **sin número de línea**, pero no ejecutado |
| ⚠️ | **Sin verificar / suposición** — trátalo como hipótesis |

---

## Índice

| Documento | Qué responde |
|---|---|
| [01-arquitectura.md](01-arquitectura.md) | Capas, quién puede importar a quién, invariantes de diseño |
| [02-mapa-de-modulos.md](02-mapa-de-modulos.md) | Ficha por módulo: API pública, dependencias, efectos secundarios |
| [03-flujos-de-ejecucion.md](03-flujos-de-ejecucion.md) | Diagramas de secuencia de los **18** flujos, con el hilo de cada paso |
| [04-modelo-de-datos.md](04-modelo-de-datos.md) | Las tres bases de datos, `AnimeInfo` vs `AnimeRecord`, esquema real de `ANIMES`, rangos, estados |
| [05-proveedores-y-scraping.md](05-proveedores-y-scraping.md) | Contrato, parseo de cada sitio **con sus trampas**, fallback, diagnóstico de roturas **y los hosters de vídeo y sus cabeceras (§9)** |
| [06-gui-y-vistas.md](06-gui-y-vistas.md) | `MainWindow` como hub, ciclo de vida de una vista, layout, temas |
| [07-concurrencia-e-hilos.md](07-concurrencia-e-hilos.md) | Qué corre en qué hilo, reglas y carreras conocidas |
| [08-convenciones-y-estilo.md](08-convenciones-y-estilo.md) | Cabecera obligatoria, idioma, singletons + **plantillas copiables** |
| [09-verificacion-y-pruebas.md](09-verificacion-y-pruebas.md) | Cómo arrancar y probar; scripts listos para pegar; **lo que engaña a un script o a una medición (§6m)**; checklist manual |
| [10-invariantes-y-trampas.md](10-invariantes-y-trampas.md) | **Lee esto siempre.** **46** trampas con síntoma observable y **35** reglas que sostienen arreglos. Las de los sitios están en [05](05-proveedores-y-scraping.md); las que engañan a un script, en [09 §6m](09-verificacion-y-pruebas.md) |
| [11-playbooks.md](11-playbooks.md) | Recetas paso a paso con ficheros exactos y checklist |
| [12-deuda-tecnica-y-roadmap.md](12-deuda-tecnica-y-roadmap.md) | TODOs con `fichero:línea`, discrepancias, riesgos, roadmap técnico **y §7: licencia GPL-3.0 y cumplimiento de la distribución** |
| [13-selector-de-proveedor.md](13-selector-de-proveedor.md) | Selector de proveedor, `DB_user.db` **y la columna `provider_id`** (§14): decisiones de diseño, qué quedó fuera y **qué está verificado y qué no** |
| [14-manga.md](14-manga.md) 🆕 | **Todo lo propio del manga**: los seis sitios, el lector, `DB_Mangas.db`, el modo manga, la ficha y el puente con el anime. Empieza por su tabla «Si quieres…» |
| [15-resumen-proveedores.md](15-resumen-proveedores.md) 🆕 | Resumen de `src/APIs/`. Salió de `.claude/CLAUDE.md`; el detalle, en [05](05-proveedores-y-scraping.md) y [13](13-selector-de-proveedor.md) |
| [16-resumen-persistencia.md](16-resumen-persistencia.md) 🆕 | Resumen de la persistencia. Salió de `.claude/CLAUDE.md`; el detalle, en [04](04-modelo-de-datos.md) |
| [17-resumen-gui.md](17-resumen-gui.md) 🆕 | Resumen de la GUI. Salió de `.claude/CLAUDE.md`; el detalle, en [06](06-gui-y-vistas.md) y [03](03-flujos-de-ejecucion.md) |

---

## Mapa de lectura — «si vas a tocar X, lee Y»

| Vas a tocar… | Lee, en este orden |
|---|---|
| **Cualquier cosa** | [10-invariantes-y-trampas.md](10-invariantes-y-trampas.md) — 10 minutos que te ahorran un día |
| **Cualquier cosa de la interfaz** | [06](06-gui-y-vistas.md) → trampas **16-21, 31-35 y 38-46** y reglas **R7, R8, R10-R13 y R20** (todas de CustomTkinter y de layout) → [11 §1 y §1b](11-playbooks.md) |
| **Un componente compartido, o crear uno** | [06 §6](06-gui-y-vistas.md) → [11 §1b](11-playbooks.md) → [02](02-mapa-de-modulos.md) |
| **Colores, medidas o tipografía** | [06 §1](06-gui-y-vistas.md) → `gui/theme.py`, que es donde mandan |
| **Colocar widgets a mano (`place()`), calcular anchos** | trampas **16 y 17** y regla **R10** → [06 §6](06-gui-y-vistas.md) → [09 §6d](09-verificacion-y-pruebas.md) |
| **Que algo se adapte al ancho de la ventana** | trampa **19** y regla **R12** → [06 §6](06-gui-y-vistas.md) (`PosterGrid`) → [09 §6f](09-verificacion-y-pruebas.md) |
| **Pintar texto que viene de un proveedor** | regla **R13** → [06 §8](06-gui-y-vistas.md) → [09 §6g](09-verificacion-y-pruebas.md) |
| **Atar un clic o un hover encima de un widget de CustomTkinter** | trampas **21 y 20** y reglas **R11 y R8** → [06 §6](06-gui-y-vistas.md) → [09 §6b y §6e](09-verificacion-y-pruebas.md) |
| 🆕 **«Inicio» o el arranque** | [14 §7](14-manga.md) → [03 §1](03-flujos-de-ejecucion.md) → [06 §2](06-gui-y-vistas.md) |
| 🆕 **Qué obras de manga no se enseñan** | [14 §1.4 y §1.11](14-manga.md) |
| 🆕 **Cualquier cosa del manga** | [14](14-manga.md), por su tabla de entrada → trampas **38-46** y reglas **R28-R32** |
| 🆕 **Una vista, un componente o una pieza de la ficha** | Sirven a **dos medios**: [01 I13](01-arquitectura.md) → [06 §0 y §8](06-gui-y-vistas.md). Compruébalo en los dos |
| 🆕 **Temporadas, relacionados o franquicia** (`franchise_service.py`, `franchise_cards.py`) | [03 §15 y §16](03-flujos-de-ejecucion.md) → [05 §3, §3b y §5b](05-proveedores-y-scraping.md) → trampa **30** → [04 §1c](04-modelo-de-datos.md) → [07 §1d](07-concurrencia-e-hilos.md) |
| 🆕 **Las pestañas de la ficha o «Te puede interesar»** | [06 §8](06-gui-y-vistas.md) → [03 §17](03-flujos-de-ejecucion.md) → trampas **32 y 36** y regla **R20** |
| 🆕 **Cómo se construye o se conserva una vista** (`show_view`, firmas) | [06 §5](06-gui-y-vistas.md) → [03 §18](03-flujos-de-ejecucion.md) → trampas **34, 35, 37, 18 y 19** |
| 🆕 **Crear widgets de CustomTkinter junto a hilos** | reglas **R20** y **R28** → [07 §1e](07-concurrencia-e-hilos.md) → **B18** ([12 §4](12-deuda-tecnica-y-roadmap.md)) |
| **Abrir la ficha por un episodio concreto** | [03 §12](03-flujos-de-ejecucion.md) → [06 §8](06-gui-y-vistas.md) → trampas **6 y 13** y regla **R11** |
| **El reproductor (`video_player.py`, el panel, la pantalla completa)** | [06 §12](06-gui-y-vistas.md) → [03 §13](03-flujos-de-ejecucion.md) → trampas **23-29** y reglas **R15, R18 y R24** → [07 §1b](07-concurrencia-e-hilos.md) |
| **Un hoster que dejó de verse dentro, o añadir uno** | [05 §9](05-proveedores-y-scraping.md) → trampa **22** → [11 §9](11-playbooks.md) → [09 §6h](09-verificacion-y-pruebas.md) |
| **Que terminar un episodio marque algo en la biblioteca** | [03 §13](03-flujos-de-ejecucion.md) → trampas **24, 25, 7 y 13** |
| **Abrir un anime guardado, o el proveedor de una fila** | [13 §8 y §14](13-selector-de-proveedor.md) → [04 §8](04-modelo-de-datos.md) → trampas **13, 14 y 15** y regla **R6** |
| Elegir a qué sitio pedir datos | [05 §2](05-proveedores-y-scraping.md) (tabla comparativa de los 3) → [05 §5](05-proveedores-y-scraping.md) |
| Un proveedor de anime (`APIs/anime/`) | [05](05-proveedores-y-scraping.md) → [01](01-arquitectura.md) → trampas 8-10 y regla R3 |
| **JKAnime en concreto** | [05 §3b](05-proveedores-y-scraping.md), con sus trampas → [02](02-mapa-de-modulos.md) |
| Añadir un proveedor nuevo | [11 §3](11-playbooks.md) → [05 §3b](05-proveedores-y-scraping.md) (el ejemplo trabajado) → [08](08-convenciones-y-estilo.md) → [09 §3d](09-verificacion-y-pruebas.md) |
| **Elegir/cambiar de proveedor, preferencias de usuario** | [13](13-selector-de-proveedor.md) → [05](05-proveedores-y-scraping.md) → [04 §3](04-modelo-de-datos.md) |
| La base de datos / un campo nuevo | [04](04-modelo-de-datos.md) → [11 §2 y §4](11-playbooks.md) → trampas 1-4 y regla R1 |
| Episodios vistos / estados | [04](04-modelo-de-datos.md) → [03 §4 y §5](03-flujos-de-ejecucion.md) → trampas 2-5 y regla **R9** |
| Una vista de la sidebar | [06](06-gui-y-vistas.md) → [11 §1](11-playbooks.md) → [07](07-concurrencia-e-hilos.md) |
| La ficha de detalle (`anime_window.py`) | [06 §4 y §6](06-gui-y-vistas.md) → [03 §3](03-flujos-de-ejecucion.md) → trampa **13**, luego 5-7 y regla R2 |
| El buscador **de la biblioteca** (las 4 vistas de estado) | [06 §7](06-gui-y-vistas.md) → **regla R6** |
| Hilos, `after`, congelaciones | [07](07-concurrencia-e-hilos.md) → [03](03-flujos-de-ejecucion.md) |
| **Un script de verificación o una medición** | [09](09-verificacion-y-pruebas.md) → [09 §6m](09-verificacion-y-pruebas.md), lo que engaña a un script → [09 §6l](09-verificacion-y-pruebas.md), el arnés |
| **Refrescar datos guardados contra el proveedor** | **regla R9** → [03 §11](03-flujos-de-ejecucion.md) (`EpisodeRefresher`) → [02 `gui/episode_refresher.py`](02-mapa-de-modulos.md) → trampa **14** |
| Pósters / imágenes / caché | [02 §utils.py](02-mapa-de-modulos.md) → [03 §9](03-flujos-de-ejecucion.md) → trampa 11 y reglas R4 y R5 |
| **Empaquetar con PyInstaller o distribuir el `.exe`** | [11 §6](11-playbooks.md) → trampa 12 (**a-e**; la **e** es la DLL de libmpv) → [12 §7](12-deuda-tecnica-y-roadmap.md) |
| **Licencia, avisos legales, dependencias nuevas** | [12 §7](12-deuda-tecnica-y-roadmap.md) → [11 §6](11-playbooks.md) |
| Iconos, tema claro/oscuro | [06 §5](06-gui-y-vistas.md) → [11 §5](11-playbooks.md) → **B11** ([12 §4](12-deuda-tecnica-y-roadmap.md)) |

---

## Reglas de oro para trabajar en este repo

1. **`DB_Animes.db` y `DB_Mangas.db`, en `resources/DB/`, son las bibliotecas reales del usuario.** Nunca escribas en
   ellas desde un script. Copia al scratchpad y parchea `get_resource_path`. Receta en
   [09-verificacion-y-pruebas.md](09-verificacion-y-pruebas.md). `DB_user.db` (preferencias) sí es
   desechable: se puede borrar y se regenera ([13 §4](13-selector-de-proveedor.md)).
2. **No hay tests, ni linter, ni formateador.** `TESTS/` está en `.gitignore` y contiene material de
   terceros: no es del proyecto. No inventes comandos de test.
3. **Se lanza como script**, no como módulo: `python src/app.py` desde la raíz. `python -m src.app`
   **no** funciona (los imports son absolutos con raíz en `src`).
4. **Sé educado con los sitios scrapeados**: pocas peticiones, en serie, con pausas.
5. Los `print` **son** el sistema de logging. No introduzcas `logging` sin acordarlo.
6. 🆕 **Reproducir nunca puede quedar peor que abrir el navegador.** Si un hoster no resuelve, libmpv
   no carga o el medio falla, el episodio se abre fuera ([01 I11](01-arquitectura.md)). Y «llegan
   bytes» no es «se ve»: un cambio en el reproductor no está verificado hasta verlo en pantalla
   ([09 §6i](09-verificacion-y-pruebas.md)).

---

## Cómo mantener esto vivo

Se escribe solo lo que una sesión futura necesita para no equivocarse; ante la duda, no se añade.

Esta documentación caduca. Puntos de mantenimiento concretos:

| Cuándo | Qué actualizar |
|---|---|
| Añades/quitas un módulo en `src/` | Ficha en [02](02-mapa-de-modulos.md) + diagrama en [01](01-arquitectura.md) + `hiddenimports` del `.spec` |
| Añades un miembro a `AnimeField` | Tabla de esquema en [04](04-modelo-de-datos.md) + trampa 1 + playbook [11 §2](11-playbooks.md). La migración la aplica `validate_db_integrity()`; verifícala sobre copia ([09 §3b](09-verificacion-y-pruebas.md)) |
| Añades una tabla a `AnimesPersistence.SCHEMA` | Playbook [11 §2b](11-playbooks.md) + [04 §3](04-modelo-de-datos.md) + ficha de `animesPersistence.py` en [02](02-mapa-de-modulos.md) |
| Añades una preferencia de usuario | Tabla de claves de [13 §4](13-selector-de-proveedor.md) — es una fila nueva en `USER_SETTINGS`, **no** una migración de esquema |
| Añades un proveedor de manga | [14 §1.3 y §1.10](14-manga.md) + `hiddenimports`. Su `value` de `MangaProviderId` también es **permanente** |
| Añades un proveedor de anime | **Miembro nuevo en `AnimeProviderId`** ([04 §1b](04-modelo-de-datos.md)) + tabla comparativa en [05](05-proveedores-y-scraping.md) + registro en [01](01-arquitectura.md). El `value` es **permanente**: se persiste en la biblioteca |
| Un sitio cambia su HTML | Selectores en [05](05-proveedores-y-scraping.md) + sección de diagnóstico + las trampas de ese sitio, que viven en el mismo apartado |
| Descubres una trampa nueva | Si es del código, a [10](10-invariantes-y-trampas.md), con su síntoma; si es comportamiento de un sitio o de un hoster, a su apartado de [05](05-proveedores-y-scraping.md); si solo engaña a un script o a una medición, a [09 §6m](09-verificacion-y-pruebas.md) |
| 🆕 Añades o arreglas un resolutor | Tabla de hosters en [05 §9](05-proveedores-y-scraping.md) + **B14** en [12 §4](12-deuda-tecnica-y-roadmap.md) + `hiddenimports`. Receta: [11 §9](11-playbooks.md) |
| Cambias hilos o `after` | [07](07-concurrencia-e-hilos.md) + el flujo afectado en [03](03-flujos-de-ejecucion.md) |
| Cierras un TODO | Quítalo de [12](12-deuda-tecnica-y-roadmap.md) (tiene `fichero:línea`, se desincroniza rápido) |
| **Arreglas un bug listado en [12 §4](12-deuda-tecnica-y-roadmap.md)** | Muévelo a «✅ Resuelto» **sin reutilizar su identificador**, y en [10](10-invariantes-y-trampas.md) **borra** su trampa si ya no puede darse o pásala a **regla** si su causa sigue viva —renumerando y poniendo al día las citas de `.claude/`, no las de los planes—, y actualiza el checklist de [09](09-verificacion-y-pruebas.md) para que compruebe la **no regresión** |
| **Insertas o borras líneas en un módulo muy citado** | Quedan unas 350 citas con número, casi todas en [02](02-mapa-de-modulos.md). **No añadas más**: cita por nombre. Las que haya, reubícalas comparando el **contenido** de cada línea entre la versión vieja y la nueva, no sumando un desplazamiento a ojo: no es uniforme, y las citas cortas se escapan de cualquier búsqueda por nombre de fichero |

**Al revisar**: relee las cabeceras de metadatos. Si el commit que citan es muy anterior al `HEAD`
actual, asume que las líneas citadas se han desplazado y reverifica antes de fiarte de un número
de línea concreto.

**Regla de oro de esta carpeta**: si no lo has leído o ejecutado, va con ⚠️. Un documento sin
ningún ⚠️ es sospechoso — significa que quien lo escribió no miró sus propios límites.
