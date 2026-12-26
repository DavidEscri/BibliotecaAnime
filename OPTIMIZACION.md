# Optimización

Rama `feature/optimizacion`, desde `develop` (`dfeac45`, 0.8.1), del 2026-12-26. **Terminada**: lo que queda no se nota o se ha decidido no tocarlo.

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

## Resultados

Milisegundos hasta que está pintado, mediana de tres pasadas de cada versión, alternadas y con el equipo libre.

| Qué | 0.8.1 | Ahora | Veces | ¿Se nota? |
|---|---|---|---|---|
| **«Pendientes» con 200 obras**, al entrar | 11 348 ¹ | 253 | 45 | Sí. Además, antes la aplicación se rompía |
| **«Viendo» con 200 obras**, al entrar | 7 111 ¹ | 327 | 22 | Sí |
| «Viendo» · «Pendientes» con 46 obras, al entrar | 2 085 · 1 693 | 244 · 185 | 9 | Sí |
| Las mismas, al volver | 860 · 633 | 57 · 51 | 15 · 12 | Sí |
| Abrir la ficha de un anime | 724 | 163 | 4,4 | Sí |
| Maximizar la ventana | 544 | 92 | 5,9 | Sí |
| Marcar un episodio | 314 | 130 | 2,4 | Sí. Lo que queda es esperar al disco |
| Abrir la ficha de un manga · One Piece | 288 · 445 | 170 · 257 | 1,7 | A veces |
| Favoritos · Finalizados, al entrar | 592 · 404 | 251 · 184 | 2,3 | Sí |
| «Viendo» · «Pendientes» con 6 obras, al entrar | 432 · 328 | 166 · 135 | 2,5 | A veces |
| Volver a una vista | 116-194 | 37-50 | 3-4 | A veces |
| Arrastrar el borde de la ventana, por paso | 169-277 | 74-114 | 2-3 | Sí: va menos a tirones |
| Arrancar, hasta ver «Inicio» | 830 | 615 | 1,3 | Apenas |
| Cambiar de tema | 391 | 193 | 2 | No: casi nunca se hace |
| Plegar la barra | 311 | 230 | 1,4 | No. Lo que queda es el disco |
| Marcar un capítulo de manga | ~110 | ~90 | 1,2 | No |
| Buscar un título entre 744 animes ² | 897 | 146 | 6 | Solo con bibliotecas grandes |
| Barra del reproductor, por segundo de vídeo | 27 | 2 | 13 | No, salvo en la batería |

¹ Una sola pasada, y la aplicación se rompe antes de acabarla. ² Medido con otros agentes en marcha.

**Que hace lo mismo**: 44 gestos con la misma base de datos, los mismos contadores, carátulas, peticiones y textos; capturas iguales al 100 y al
125 % salvo bordes de letra sueltos (de 1 a 170 píxeles de casi dos millones), y al 150, 175 y 200 % en las vistas que cambian. Dos revisores que no
habían escrito nada encontraron cinco fallos pequeños, ya corregidos. El `.exe` compilado abre, enseña fichas y reproduce un vídeo de cada proveedor.

## Lo que cambia a propósito

- Filtrar «Viendo» o «Pendientes» estando muy abajo dejaba la página en blanco. Ahora sube arriba, y al quitar el filtro sigue arriba.
- El texto de una letra puede tener un píxel más por el borde: la etiqueta de antes lo recortaba.

## Pendiente

| Qué | Hoy | Por qué no está hecho |
|---|---|---|
| Guardar en `DB_Animes.db` y `DB_user.db` | 130 por escritura en un disco mecánico | **Decidido que no** (2026-12-26). En modo WAL, como ya va el manga, bajaría a 42 con la misma seguridad ante un corte de luz, pero cambia cómo se guarda la biblioteca real |
| Listas de más de unas 250 obras (170-235 con Windows a más del 100 %) | Las últimas solo se alcanzan con el buscador | Límite de 32 768 píxeles de Tk. Ya estaba: deuda B26 |
| Primera carga de `libmpv` tras instalar | 4,5-13 s | Es el antivirus revisando la DLL |
| Filas de AnimeFLV | ~10 s | B23: decidido no tocarlo |
| Memoria al reproducir | 520-640 MB en noviembre | Bajar el búfer cambia cuánto se puede retroceder sin volver a pedir |
| Importar `requests` y `customtkinter` al arrancar | ~350 | No hay forma de aplazarlo sin un tirón después |

## Lo que se ha descartado

| Qué | Por qué |
|---|---|
| Quitar el `update_idletasks()` de la barra de desplazamiento | 105 → 99 y 175 → 177 ms: nada |
| Congelar el pintado de Windows mientras se recoloca | 175 → 133 ms, con riesgo de dejar la ventana sin pintar. Menos ventanas gana más |
| `journal_mode` `TRUNCATE` o `PERSIST` | 130 → 138 ms |
| Leer menos de la base de datos | Las cuatro listas: 2,4 ms |
