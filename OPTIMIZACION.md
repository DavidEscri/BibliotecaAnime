# Optimización

Rama `feature/optimizacion`, desde `develop` (`dfeac45`, 0.8.1). Empezada el 2026-12-26 a las 15:50; tope, 18:50.
Si la sesión se corta, se sigue desde la tabla de tareas.

## Cómo se mide

- Equipo: i5-11400, la aplicación en un disco mecánico (`D:`), limitada a 4 núcleos. Con la red grabada: la de verdad no entra.
- Siempre sobre una copia de la biblioteca. Tres pasadas de cada versión, alternadas y sin nada más en marcha; vale la del medio.
- Que se vea igual: capturas píxel a píxel en los dos temas, al 100 % y al 125 %.
- Los scripts están en `.claude/plan-optimizacion/` y `.claude/plan-manga/arnes/`, que no van en el repositorio.

## La causa

Tk tarda en proporción al **número de ventanas**, y cada widget de CustomTkinter son de dos a cuatro. Una fila de episodio eran unas 15;
una de «Viendo», unas 30. Python, la base de datos y las imágenes casi no cuentan. La lista de capítulos del manga ya lo resolvía: 1 280 filas
en un lienzo, 65 ms; en la ficha de anime, 24 filas eran 300.

**La mejora**: dibujar cada fila en el lienzo que un `CTkFrame` ya lleva dentro (`gui/components/painted_frame.py`), con las mismas piezas.

## La lista

Milisegundos con la ventana parada. «Veces»: cada cuánto pasa en un rato de uso normal.

| # | Qué | Hoy | Veces | Estado |
|---|---|---|---|---|
| 1 | Abrir la ficha de un anime | 644 | muchas | ✅ 337, solo con las filas de episodio. Sigue en la 5 |
| 2 | Marcar un episodio | 262 | muchas | ✅ 128. Quedan ~100 de espera al disco: tarea 11 |
| 3 | Entrar en «Viendo» y «Pendientes»: primera vez · volver | 424 · 318, 180 · 130 | muchas | pendiente |
| 4 | Lo mismo con 46 obras: primera vez · volver | 1 779 · 1 454, 739 · 550 | siempre, con biblioteca grande | pendiente |
| 4b | Y con 200 | 7 194 · 11 566, y luego **la aplicación se rompe**: agota las ventanas que da Windows | ídem | pendiente |
| 5 | Lo que queda de la ficha: cabecera, botones y panel | ~330 | muchas | pendiente |
| 6 | Favoritos, Finalizados y Nuevos: primera vez · volver | 562 · 393, 182 · 125 · 106 | muchas | pendiente |
| 7 | Abrir la ficha de un manga | 362, One Piece 531 | a menudo | pendiente |
| 8 | Arrastrar el borde de la ventana, por paso | 155-261 | a veces | baja sola con las anteriores |
| 9 | Arranque: importar · hasta ver «Inicio» | 580 · 757 | una por sesión | pendiente: barra lateral, ~190 |
| 10 | Sondeo del reproductor, repinta sin cambios | ~20 ms por segundo (informe de noviembre) | mientras se ve un vídeo | pendiente |
| 11 | Guardar en `DB_Animes.db` | 130 por escritura en disco mecánico | cada gesto que guarda | **necesita permiso**: modo WAL, 42 sin perder seguridad |
| 12 | Cambiar de tema, con todo abierto | 411 | casi nunca | baja sola con las anteriores |

Fuera, porque no depende de la aplicación o ya está decidido: la primera carga de `libmpv` tras instalar (4,5-13 s, el antivirus), las filas de
AnimeFLV (B23) y la espera de 0,5 s entre peticiones a un mismo sitio, que es a propósito.

## Lo que se ha descartado

| Qué | Por qué |
|---|---|
| Quitar el `update_idletasks()` de la barra de desplazamiento | 105 → 99 y 175 → 177 ms: nada |
| Congelar el pintado de Windows mientras se recoloca | 175 → 133 ms, con riesgo de dejar la ventana sin pintar. Menos ventanas gana más |
| `journal_mode` `TRUNCATE` o `PERSIST` | 130 → 138 ms |
| Leer menos de la base de datos | Las cuatro listas: 2,4 ms |

## Resultados

| Tarea | Antes | Después | Commit |
|---|---|---|---|
| 1. Filas de episodio, al abrir una ficha de 24 | 644 | 337 | el de `episode_row.py` |
| 2. Marcar un episodio · sin contar el disco | 262 · 171 | 128 · 26 | ídem |
