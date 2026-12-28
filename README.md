<div align="center">

# BibliotecaAnime

**Tu biblioteca de anime y manga: tu colección vive solo en tu equipo; el catálogo llega de proveedores web públicos.**

[![Versión](https://img.shields.io/badge/Versi%C3%B3n-0.8.3-informational.svg?style=flat-square)](#)
[![Python Version](https://img.shields.io/badge/Python-3.10+-blue.svg?style=flat-square&logo=python)](https://www.python.org/)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-yellow.svg?style=flat-square)](LICENSE)
[![OS: Windows](https://img.shields.io/badge/OS-Windows-lightgrey.svg?style=flat-square)](#)
[![Status: En Desarrollo](https://img.shields.io/badge/Status-Activo-success.svg?style=flat-square)](#)

[Características](#características-principales) • [Instalación](#instalación-y-despliegue) • [Estructura](#estructura-del-proyecto) • [Próximos pasos](#próximos-pasos) • [Origen del contenido](#origen-del-contenido) • [Licencia](#licencia)

</div>

---

## Sobre el Proyecto

**BibliotecaAnime** es una aplicación de escritorio nativa desarrollada en Python diseñada para gestionar tu catálogo de animes y mangas: lo que has visto o leído, lo que sigues y lo que tienes pendiente.
A diferencia de plataformas como MyAnimeList o Anilist, este proyecto nace con una filosofía clara: **Privacidad, velocidad y control local**.

## Características Principales

- **Tu colección, solo en tu equipo:** La base de datos y las portadas se almacenan en local. Sin cuenta, sin registro y sin telemetría: la aplicación no tiene backend propio y tu biblioteca no sale de tu equipo ([qué sale](#origen-del-contenido)).
- **«Inicio», lo tuyo de un vistazo:** Al abrir la aplicación ves lo que tienes a medias, lo que ha salido nuevo de lo que sigues y lo que tienes pendiente, del anime y del manga a la vez. Un clic retoma el episodio que toca, o el manga por su página.
- **Catálogo de varios proveedores:** Los datos de los animes (fichas, episodios y enlaces) se obtienen por *web scraping* de sitios públicos de anime, con selección de proveedor y sistema de reserva si uno falla. **Esta parte sí requiere conexión a internet.**
- **Rendimiento Nativo:** Una vez guardado un anime, navegar por tu biblioteca y buscar en ella es instantáneo y funciona sin conexión.
- **Reproductor integrado:** Los episodios se ven dentro de la propia ventana, con pantalla completa, salto al episodio siguiente y marcado automático como visto al terminar. Los servidores que todavía no se pueden reproducir dentro se abren en el navegador.
- **Manga, sin salir de la aplicación:** Cambia de anime a manga desde el título de la barra lateral. Lee en tira, por páginas o a doble página, en la ventana o a pantalla completa, y retoma por la página exacta donde lo dejaste. Cada obra reúne los capítulos en español de **seis sitios**: si uno no tiene un capítulo o no responde, se lee de otro.
- **Del anime a su manga, y vuelta:** La ficha de un anime encuentra su manga, y la de un manga, su anime.
- **Temporadas y relacionados:** Cada ficha te lleva a la temporada anterior y a la siguiente, y reúne en una pestaña toda la franquicia —temporadas, películas, OVAs y especiales— con el estado de cada una en tu biblioteca.
- **Te puede interesar:** Otra pestaña de la ficha te sugiere obras que aún no has terminado, por los géneros que más caracterizan a la que estás viendo. Los cambias con un clic; en el anime eliges entre lo más popular y lo más reciente y, en el manga, entre manga, manhwa y manhua.
- **Gestión Integral (CRUD):** Añade animes y mangas, marca lo visto o leído y organízalo por estados (*Favoritos, Viendo o Leyendo, Finalizados, Pendientes*). Retoma lo que tenías a medias desde la portada y puntúa tus favoritos.
- **Portable:** Posibilidad de compilar la aplicación en una carpeta autocontenida con su ejecutable (`.exe`) para llevar tu librería en un pendrive a cualquier parte.

---

## Capturas de Pantalla

|                       Nuevos lanzamientos                       |                       Ficha del anime                       |
|:---------------------------------------------------------------:|:-----------------------------------------------------------:|
| ![Nuevos lanzamientos](resources/images/utils/MainWindows.PNG)  | ![Ficha del anime](resources/images/utils/AnimeWindow.PNG)  |
|                           **Buscar**                            |                   **Reproductor integrado**                   |
| ![Buscar](resources/images/utils/SearchWindow.PNG)              | ![Reproductor integrado](resources/images/utils/PlayerWindow.PNG) |

---

## Tecnologías Utilizadas

- **Lenguaje:** [Python 3](https://www.python.org/)
- **Interfaz Gráfica:** *CustomTkinter*.
- **Base de Datos:** SQLite3 (Nativo en Python).
- **Manejo de Imágenes:** [Pillow (PIL)](https://python-pillow.org/)
- **Reproductor:** [mpv](https://mpv.io/) (`libmpv`) mediante [python-mpv](https://github.com/jaseg/python-mpv)
- **Empaquetado:** [PyInstaller](https://pyinstaller.org/)

---

## Instalación y Despliegue

### 1. Clonar el repositorio
```bash
git clone https://github.com/DavidEscri/BibliotecaAnime.git
```
```bash
cd BibliotecaAnime
```
### 2. Crear un Entorno Virtual (Ejemplo en Windows)
```bash
python -m venv venv
venv\Scripts\activate
```
### 3. Instalar Dependencias
```bash
pip install -r requirements.txt
```

### 4. Descargar libmpv (reproductor integrado)
Los episodios se reproducen dentro de la aplicación con [mpv](https://mpv.io/), que necesita la
biblioteca `libmpv-2.dll`. Pesa unos 120 MB, más de lo que GitHub admite en un fichero, así que
**no está en el repositorio** y hay que descargarla aparte:

<!-- libmpv:inicio · generado por tools/actualizar_libmpv.py -->
1. Descarga `mpv-dev-x86_64-20260923-git-6fd80b2003.7z` de
   [shinchiro/mpv-winbuild-cmake, versión 20260923](https://github.com/shinchiro/mpv-winbuild-cmake/releases/tag/20260923)
   (el build `x86_64` básico; el `-v3` exige un procesador con AVX2).
2. Extrae `libmpv-2.dll` en la carpeta `vendor/` de la raíz del proyecto (`vendor/libmpv-2.dll`).
3. Comprueba que es la versión validada: su SHA-256 debe ser
   `751131f81b5ce485d046ff08d1a44a93c5455be5135d53c0ab19c56780925ff0`.

O hazlo todo de una vez con `python tools/actualizar_libmpv.py --tag 20260923 --apply`,
que además la prueba y regenera sus avisos de licencia.
<!-- libmpv:fin -->

Sin la DLL la aplicación funciona igual, pero los episodios se abren en el navegador.

### 5. Ejecutar en modo desarrollo
```bash
python src/app.py
```

## Compilar el Ejecutable (.exe)
El proyecto incluye un archivo de configuración .spec (MiBibliotecaAnime.spec) preparado para generar un ejecutable independiente para Windows.
Antes de compilar, `vendor/libmpv-2.dll` tiene que estar en su sitio (paso 4): el ejecutable la
lleva dentro y la compilación se detiene si falta.
Para compilar la aplicación y no depender de la consola de Python, ejecuta:
```bash
pyinstaller MiBibliotecaAnime.spec
```
*El archivo ejecutable final se generará automáticamente dentro de la carpeta dist/MiBibliotecaAnime_v<VERSION>/*

## Estructura del Proyecto
```
MiBibliotecaAnime/
├── src/
│   ├── app.py                          # Punto de entrada principal
│   ├── APIs/
│   │   ├── common/
│   │   │   ├── provider_base.py        # Lo común a los proveedores de los dos medios
│   │   │   ├── models.py               # Estructuras de datos de los proveedores de anime
│   │   │   ├── animeProviderMgr.py     # Gestor de proveedores de anime
│   │   │   ├── manga_models.py         # Estructuras de datos de los proveedores de manga
│   │   │   ├── manga_provider_mgr.py   # Gestor de proveedores de manga
│   │   │   └── manga_rules.py          # Qué capítulo es cuál, qué obra es cuál y si ha acabado
│   │   ├── anime/                      # Un cliente de web scraping por sitio: AnimeAV1, JKAnime y AnimeFLV
│   │   ├── manga/                      # LeerCapitulo, ManhwaWeb, HeavenManga, MangaDex, InManga y AnimeBBG
│   │   ├── metadata/                   # AniList: qué anime y qué manga son la misma historia, qué géneros los caracterizan y qué obras no enseñar
│   │   └── resolvers/                  # Del servidor del episodio al vídeo reproducible
│   │       ├── base.py                 # Contrato común de los resolutores
│   │       ├── registry.py             # Punto de entrada: elige el resolutor por dominio
│   │       └── zilla.py · jkplayer.py · mp4upload.py   # Un resolutor por hoster
│   ├── dataPersistence/
│   │   ├── animesPersistence.py        # Capa de acceso a datos de animes persistidos (SQLite)
│   │   ├── mangasPersistence.py        # La biblioteca de manga y por dónde vas (SQLite)
│   │   └── userPersistence.py          # Capa de acceso a datos del usuario persistidos (SQLite)
│   ├── gui/
│   │   ├── main_window.py              # Ventana principal (CTk)
│   │   ├── start_view.py               # «Inicio»: lo tuyo de los dos medios
│   │   ├── anime_window.py             # Vista de detalle de un anime
│   │   ├── media_source.py             # Lo que una vista pide a su medio, sea anime o manga
│   │   ├── theme.py                    # Colores, tipografía y medidas de la interfaz
│   │   ├── components/                 # Piezas compartidas por las vistas
│   │   │   ├── sidebar.py              # Barra lateral plegable
│   │   │   ├── poster_grid.py          # Rejilla de pósters
│   │   │   ├── anime_row.py            # Fila de la cascada de «Viendo» y «Pendientes»
│   │   │   ├── video_player.py         # Reproductor integrado (mpv) y sus controles
│   │   │   ├── manga_reader.py         # Lector de manga
│   │   │   └── ...                     # Piezas de la ficha, paginador, estrellas, géneros…
│   │   ├── manga/                      # El modo manga: portada, ficha, lector y puente con el anime
│   │   └── sidebarButtons/
│   │       ├── recentAnimes/           
│   │       │   └── recentAnimes.py     # Botón y vista: nuevos lanzamientos
│   │       ├── favouriteAnimes/        
│   │       │   └── favouriteAnimes.py  # Botón y vista: favoritos
│   │       ├── finishedAnimes/         
│   │       │   └── finishedAnimes.py   # Botón y vista: finalizados
│   │       ├── watchingAnimes/         
│   │       │   └── watchingAnimes.py   # Botón y vista: viendo
│   │       ├── pendingAnimes/          
│   │       │   └── pendingAnimes.py    # Botón y vista: pendientes
│   │       └── searchAnimes/           
│   │           └── searchAnimes.py     # Botón y vista: buscador
│   └── utils/
│       ├── utils.py                    # Helpers generales (imágenes, rutas, descarga)
│       ├── buttons/
│       │   └── utilsButtons.py         # Componentes de botones reutilizables
│       └── db/
│           └── sqlite.py               # Abstracción sobre sqlite3
├── resources/
│   ├── DB/
│   │   ├── DB_Animes.db                # Base de datos SQLite de Animes (generada en tiempo de ejecución)
│   │   ├── DB_Mangas.db                # Base de datos SQLite de Mangas (se crea al entrar en el modo manga)
│   │   └── DB_user.db                  # Base de datos SQLite de configuración del usuario (generada en tiempo de ejecución)
│   └── images/
│       ├── manga/                      # Carátulas de manga
│       ├── utils/                      # Iconos de la app (app_icon.ico, buscar.png, etc.)
│       ├── recent_animes/              # Posters en caché de animes recientes
│       ├── favourite/                  # Posters de animes favoritos
│       ├── finished/                   # Posters de animes finalizados
│       ├── watching/                   # Posters de animes en curso
│       ├── pending/                    # Posters de animes pendientes
│       └── search/                     # Posters temporales del buscador
├── tools/
│   └── actualizar_libmpv.py            # Descarga, prueba e instala libmpv y regenera sus avisos
├── vendor/
│   └── libmpv-2.dll                    # Biblioteca del reproductor (no está en el repositorio: paso 4)
├── MiBibliotecaAnime.spec              # Configuración de PyInstaller
├── requirements.txt                    # Librerías externas de python requeridas
├── LICENSE                             # Licencia del proyecto (GNU GPL v3)
├── LEEME.txt                           # Aviso de licencia y oferta de código fuente (se copia junto al .exe)
├── THIRD-PARTY-NOTICES.txt             # Avisos de licencia de las librerías de terceros (se copia junto al .exe)
└── README.md                           # Documentación del proyecto
```

## Próximos Pasos
 - Integración con mas servicios de streaming online de anime como MonosChinos2 o TioAnime.
 - Identificar el capítulo del manga por el que continuar tras terminar un anime.
 - Avisar de las temporadas nuevas de los animes que ya has terminado.
 - Reproducir dentro de la aplicación los servidores que hoy se abren en el navegador.

## Contribuciones
Siendo un proyecto personal, las sugerencias y mejoras son siempre bienvenidas. El proyecto sigue
Gitflow: `main` solo contiene versiones publicadas y el desarrollo se integra en `develop`. Si
deseas contribuir:
 1. Haz un Fork del proyecto.
 2. Crea una rama para tu función a partir de `develop` (git checkout -b feature/NuevaFuncion develop).
 3. Haz commit de tus cambios (git commit -m 'Añade NuevaFuncion').
 4. Haz push a la rama (git push origin feature/NuevaFuncion).
 5. Abre un Pull Request contra `develop`.

## Origen del contenido

BibliotecaAnime es un visor: **no aloja, ni sube, ni distribuye anime ni manga**. Todo lo que enseña está publicado en
sitios web de terceros, a los que accede cuando tú se lo pides. Las obras, sus portadas y sus páginas pertenecen a sus
autores y editoriales; el proyecto no está afiliado a ellos ni a esos sitios, no controla lo que publican y no responde de
su contenido. Comprueba que el uso que le das es legal donde vives y, si una obra tiene edición oficial en tu país, apóyala.

- **Manga**: LeerCapitulo, ManhwaWeb, HeavenManga, [MangaDex](https://mangadex.org), InManga y AnimeBBG. Las traducciones
  son obra de sus grupos de *scanlation*; la aplicación enseña siempre el sitio y, cuando este lo dice, el grupo.
- **Correspondencia entre anime y manga, y géneros que caracterizan a una obra**: [AniList](https://anilist.co).

**Qué sale de tu equipo.** Las visitas a esos sitios, como con cualquier navegador. AniList recibe el título o el
identificador de una obra, de anime o de manga, al abrir su pestaña «Te puede interesar» y al buscar su manga o su anime; los de los
mangas que guardas; y, en segundo plano, los de unas 3000 obras que LeerCapitulo insinúa que son para adultos, para ocultar las que lo son,
que solo se ven si lo eliges en «Ajustes». La parte del manga se prepara sola al poco de abrir la aplicación, aunque no entres en ella:
la portada y las listas de obras para adultos de LeerCapitulo, y las de ManhwaWeb y MangaDex. Con la variable de entorno `BIBLIOTECA_MANGA=0`
no se hace nada de eso. Si lees manga, MangaDex recibe además cómo ha ido la descarga de cada página que sirve su red, porque lo piden sus
condiciones. Nunca tu biblioteca ni lo que has visto o leído.

## Licencia

Copyright © 2024-2026 Jose David Escribano Orts

Este programa es software libre: puedes redistribuirlo y/o modificarlo bajo los términos de la
**GNU General Public License** publicada por la Free Software Foundation, ya sea la versión 3 de la
licencia o (a tu elección) cualquier versión posterior.

Este programa se distribuye con la esperanza de que sea útil, pero **SIN NINGUNA GARANTÍA**; ni
siquiera la garantía implícita de COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR. Consulta
la GNU General Public License para más detalles.

Junto con este programa deberías haber recibido una copia de la GNU General Public License. Si no es
así, consulta [LICENSE](LICENSE) o <https://www.gnu.org/licenses/>.
