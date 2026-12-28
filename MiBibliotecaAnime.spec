# -*- mode: python ; coding: utf-8 -*-

APP_VERSION = "0.8.3"

block_cipher = None

import os

# libmpv no está en el repositorio (pesa ~120 MB): se descarga aparte, como explica el README. Sin ella el .exe
# compilaría y abriría todo en el navegador, así que se para aquí en vez de distribuir un reproductor mudo.
_LIBMPV_DLL = 'vendor/libmpv-2.dll'
if not os.path.isfile(os.path.join(SPECPATH, _LIBMPV_DLL)):
    raise SystemExit(f'Falta {_LIBMPV_DLL}: descárgala como indica el README (paso 4).')

# Los avisos de licencia y el paso 4 del README describen una DLL concreta. Si
# se cambia la DLL sin pasar tools/actualizar_libmpv.py, el .exe saldría con
# avisos de otra compilación: se comprueba que el sha256 coincide.
import hashlib
import re

with open(os.path.join(SPECPATH, _LIBMPV_DLL), 'rb') as _dll:
    _dll_sha = hashlib.sha256(_dll.read()).hexdigest()
for _doc, _begin, _end, _pattern in (
        ('THIRD-PARTY-NOTICES.txt', '#### INICIO libmpv', '#### FIN libmpv', r'SHA-256: ([0-9a-f]{64})'),
        ('README.md', '<!-- libmpv:inicio', '<!-- libmpv:fin', r'`([0-9a-f]{64})`')):
    with open(os.path.join(SPECPATH, _doc), encoding='utf-8-sig') as _file:
        _text = _file.read()
    _section = _text[_text.find(_begin):_text.find(_end)] if _begin in _text and _end in _text else ''
    _found = re.search(_pattern, _section)
    if _found is None or _found.group(1) != _dll_sha:
        _problem = (f'describe la libmpv {_found.group(1)[:12]}… y {_LIBMPV_DLL} es la {_dll_sha[:12]}…'
                    if _found else 'no tiene la sección de libmpv generada')
        raise SystemExit(f'{_doc} {_problem}: pasa '
                         f'"python tools/actualizar_libmpv.py --tag <etiqueta> --apply" antes de compilar.')

a = Analysis(
    ['src/app.py'],
    pathex=['src'],
    # Destino 'vendor', no '.': load_mpv() la busca en get_resource_path("vendor"), que en el .exe es _internal/vendor.
    binaries=[
        (_LIBMPV_DLL, 'vendor')
    ],
    datas=[
        ('resources/images/utils', 'resources/images/utils')
    ],
    hiddenimports=[
        'APIs.anime.animeflv.animeflv',
        'APIs.anime.animeav1.animeav1',
        'APIs.anime.jkanime.jkanime',
        'APIs.common.animeProviderMgr',
        'APIs.common.manga_models',
        'APIs.common.manga_provider_mgr',
        'APIs.common.manga_rules',
        'APIs.common.models',
        'APIs.common.provider_base',
        'APIs.manga.animebbg.animebbg',
        'APIs.manga.heavenmanga.heavenmanga',
        'APIs.manga.inmanga.inmanga',
        'APIs.manga.leercapitulo.leercapitulo',
        'APIs.manga.mangadex.mangadex',
        'APIs.manga.manhwaweb.manhwaweb',
        'APIs.metadata.adult_rules',
        'APIs.metadata.anilist',
        'APIs.metadata.bridge_rules',
        'APIs.metadata.genre_rules',
        'APIs.metadata.identity_rules',
        'APIs.resolvers.base',
        'APIs.resolvers.jkplayer',
        'APIs.resolvers.mp4upload',
        'APIs.resolvers.registry',
        'APIs.resolvers.zilla',
        'dataPersistence.animesPersistence',
        'dataPersistence.chapter_set',
        'dataPersistence.library_status',
        'dataPersistence.manga_records',
        'dataPersistence.mangasPersistence',
        'dataPersistence.userPersistence',
        'gui.sidebarButtons.favouriteAnimes.favouriteAnimes',
        'gui.sidebarButtons.finishedAnimes.finishedAnimes',
        'gui.sidebarButtons.pendingAnimes.pendingAnimes',
        'gui.sidebarButtons.recentAnimes.recentAnimes',
        'gui.sidebarButtons.searchAnimes.searchAnimes',
        'gui.sidebarButtons.watchingAnimes.watchingAnimes',
        'gui.animation',
        'gui.theme',
        'gui.components.adult_sign',
        'gui.components.anime_row',
        'gui.components.chapter_list',
        'gui.components.continue_panel',
        'gui.components.counterpart_panel',
        'gui.components.empty_state',
        'gui.components.episode_row',
        'gui.components.franchise_cards',
        'gui.components.genre_chips',
        'gui.components.blurred_popup',
        'gui.components.canvas_board',
        'gui.components.chapter_end',
        'gui.components.cover_motion',
        'gui.components.manga_reader',
        'gui.components.notice_card',
        'gui.components.reader_controls',
        'gui.components.reader_help',
        'gui.components.media_icons',
        'gui.components.order_menu',
        'gui.components.page_pipeline',
        'gui.components.pager',
        'gui.components.painted_frame',
        'gui.components.pick_popup',
        'gui.components.poster_cell',
        'gui.components.poster_grid',
        'gui.components.rating_stars',
        'gui.components.recommendations_tab',
        'gui.components.release_section',
        'gui.components.resume_card',
        'gui.components.row_cascade',
        'gui.components.seen_bar',
        'gui.components.settings_popup',
        'gui.components.sheet_flow',
        'gui.components.sheet_header',
        'gui.components.sheet_poster',
        'gui.components.sheet_text',
        'gui.components.side_panel',
        'gui.components.sidebar',
        'gui.components.sidebar_foot',
        'gui.components.status_buttons',
        'gui.components.status_pill',
        'gui.components.start_boards',
        'gui.components.tab_bar',
        'gui.components.text_line',
        'gui.components.toast',
        'gui.components.video_player',
        'gui.components.view_header',
        'gui.components.window_cover',
        'gui.anime_source',
        'gui.anime_window',
        'gui.episode_news',
        'gui.episode_refresher',
        'gui.franchise_service',
        'gui.genre_offers',
        'gui.library_item',
        'gui.main_window',
        'gui.manga.adult_filter',
        'gui.manga.bridge_sides',
        'gui.manga.chapter_refresher',
        'gui.manga.manga_catalog',
        'gui.manga.manga_home',
        'gui.manga.manga_hub',
        'gui.manga.manga_source',
        'gui.manga.manga_texts',
        'gui.manga.manga_window',
        'gui.manga.media_bridge',
        'gui.manga.reader_host',
        'gui.manga.reading',
        'gui.manga.site_list',
        'gui.manga.work',
        'gui.manga.work_index',
        'gui.media_mode',
        'gui.media_source',
        'gui.provider_queue',
        'gui.sheet_history',
        'gui.start_view',
        'utils.buttons.utilsButtons',
        'utils.covers',
        'utils.db.sqlite',
        'utils.http_session',
        'utils.site_client',
        'utils.threads',
        'utils.utils',
        # El binding de libmpv: video_player lo importa dentro de load_mpv(), después de poner la DLL en la ruta, y el análisis estático no lo ve.
        'mpv'
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=f'MiBibliotecaAnime_v{APP_VERSION}',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon='resources/images/utils/app_icon.ico'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=f'MiBibliotecaAnime_v{APP_VERSION}'
)

# --- Ficheros legales, al lado del .exe ---------------------------------------
# Se copian aquí, tras COLLECT, para que queden en el primer nivel de la
# carpeta distribuida, junto al ejecutable.
#
# La GPL-3.0 obliga a conservar los avisos de licencia al
# distribuir binarios y a indicar cómo obtener el código fuente
# correspondiente, y las licencias MIT/BSD/Apache/MPL de las dependencias
# exigen reproducir sus avisos de copyright en cualquier redistribución.
import shutil

_dist_dir = os.path.join(DISTPATH, f'MiBibliotecaAnime_v{APP_VERSION}')
for _legal_file in ('LICENSE', 'LEEME.txt', 'THIRD-PARTY-NOTICES.txt'):
    shutil.copy(_legal_file, _dist_dir)
    print(f'Copiado junto al ejecutable: {_legal_file}')
