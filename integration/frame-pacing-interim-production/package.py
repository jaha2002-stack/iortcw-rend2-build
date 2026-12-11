"""Promote the accepted Win64 renderer without recompiling runtime binaries."""
import copy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_source_archive, write_zip)

BASE_RUN = 48264320995
BASE_COMMIT = '8b5228385edb8ceec4be75baec522c1c3d695ccb'
BASE_TAG = 'darkwolf-performance-interim-clean-production-20261209'
BASE_ZIP = '01d1a4395741a69c8d47536a934fec96200a06451e23cdb11536d0b43f3a3a05'
BASE_SOURCE_INDEX = '80e305d679bbc497b01010c543cd116b216fbf2516d7443787726a33722fdad4'
TEST_RUN = 48704498015
TEST_COMMIT = '53dcd935c368b92833ec8095d13415ad985db777'
TEST_TAG = 'dw-point-shadow-direct-test-20261211'
TEST_ZIP = '5b209418964c3b55684e44bcb4249354eae7861738624538d639eeb9952415c8'
TEST_RENDERER = '12720cc66656fe119d03848cd762225520401862c47edc59ffa7e30a850a6392'
PATCH_SHA = '1f4c2b85cbeffe315a216d6d978e611f84b12c04a494ce2cddc3b8bdbb084f54'
TAG = 'darkwolf-frame-pacing-interim-clean-production-20261211'
RENDERER = 'renderer_sp_rend2_x64.dll'
ZIP_ROOT = 'DarkWolf_Rend2_Frame_Pacing_Interim_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Frame_Pacing_Interim_Exact_Source'
TEST_SETTINGS = {'r_dwSunRaysGpuQuery': 1, 'r_flareGpuVisibility': 2,
                 'r_dwFlareFrameErrors': 4, 'r_dwWorldDirectCapture': 1}
RENDERER_SETTINGS = {**TEST_SETTINGS, 'r_dwPointDirectCapture': 1}
PROFILE_ENVIRONMENT = ('DARKWOLF_PERF_DIR', 'DARKWOLF_PERF_GPU',
                       'DARKWOLF_PERF_SHADOW_POOL', 'DARKWOLF_PERF_NVX')


def read_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert files['SHA256SUMS.txt'] == checksum_index({n: b for n, b in files.items() if n != 'SHA256SUMS.txt'})
    return files


def configure_launchers(runtime):
    existing = b'+set r_flareGpuVisibility 2'
    settings = ' '.join(f'+set {name} {value}' for name, value in RENDERER_SETTINGS.items()).encode()
    launchers = sorted(name for name in runtime if name.endswith('.bat'))
    assert len(launchers) == 3
    for name in launchers:
        launcher = runtime[name]
        assert b'setlocal' in launcher.lower() and launcher.count(existing) == 1
        newline = b'\r\n' if b'\r\n' in launcher else b'\n'
        marker = b'set "DARKWOLF_PERF_GPU="' + newline
        assert launcher.count(marker) == 1
        clears = b''.join(f'set "{var}="'.encode() + newline for var in PROFILE_ENVIRONMENT[2:])
        launcher = launcher.replace(marker, marker + clears).replace(existing, settings)
        assert all(f'set "{var}="'.encode() in launcher for var in PROFILE_ENVIRONMENT)
        assert settings in launcher and b'ioWolfSP_Diagnostics' not in launcher
        runtime[name] = launcher
    return launchers


def main():
    base = read_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = read_zip(Path('incoming/test.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test['PERFORMANCE_TEST_MANIFEST.json'])
    assert (prior['promotion_run'], prior['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    assert prior['source_index_sha256'] == BASE_SOURCE_INDEX
    assert (tested['base_run'], tested['base_commit']) == (BASE_RUN, BASE_COMMIT)
    assert (tested['test_run'], tested['test_commit']) == (TEST_RUN, TEST_COMMIT)
    assert tested['base_runtime_zip_sha256'] == BASE_ZIP
    assert tested['base_source_index_sha256'] == BASE_SOURCE_INDEX
    assert tested['patch_sha256'] == PATCH_SHA
    assert tested['renderer_sha256'] == TEST_RENDERER == digest(test[RENDERER])
    assert tested['diagnostic_settings'] == TEST_SETTINGS
    assert tested['r_dwPointDirectCapture_modes']['direct'] == RENDERER_SETTINGS['r_dwPointDirectCapture']
    assert tested['gpu_timestamp_profiling'] is False
    assert test['docs/BASE_PERFORMANCE_INTERIM_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']

    runtime = {n: b for n, b in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30 and {n: digest(b) for n, b in runtime.items()} == prior['runtime_files_sha256']
    assert set(tested['production_runtime_files_unchanged']) == runtime.keys() - {RENDERER}
    assert all(test[n] == b for n, b in runtime.items() if n != RENDERER)
    runtime[RENDERER] = test[RENDERER]
    launchers = configure_launchers(runtime)
    inspect_configs(runtime)
    changed_runtime = sorted(name for name, data in runtime.items() if data != base[name])
    assert changed_runtime == sorted([RENDERER, *launchers])
    expected = copy.deepcopy(prior['binary_and_import_audit'])
    expected[RENDERER]['sha256'] = TEST_RENDERER
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

    source = Path('source')
    original_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(original_index) == BASE_SOURCE_INDEX
    indexed = dict((n, h) for h, n in (line.split('  ', 1) for line in original_index.decode().splitlines()))
    sources = {p.relative_to(source).as_posix(): p.read_bytes() for p in (source / 'SP').rglob('*') if p.is_file()}
    assert sources.keys() == indexed.keys()
    changed_source = sorted(n for n, h in indexed.items() if digest(sources[n]) != h)
    assert changed_source == tested['source_paths_changed']
    assert all('/glsl/' not in n for n in changed_source)
    patch = (HERE.parent / 'gameplay-freeze/renderer.patch').read_bytes()
    assert digest(patch) == PATCH_SHA
    extras = {p.relative_to(source).as_posix(): p.read_bytes()
              for p in (source / 'integration').rglob('*') if p.is_file()}
    extras['integration/gameplay-freeze/renderer.patch'] = patch
    source_index = checksum_index(sources)
    out = Path('dist')
    out.mkdir()
    source_archive = out / f'{SOURCE_ROOT}.tar.gz'
    write_source_archive(source_archive, {
        **sources, **extras, 'SOURCE_SHA256SUMS.txt': source_index,
        'README_SOURCE_RU.md': (
            'Точный исходный код Rend2 для промежуточного Clean Production.\n'
            f'База {BASE_RUN}. Проверенный рендерер взят побайтово из Run {TEST_RUN}, коммит {TEST_COMMIT}.\n'
            'Штатный клиент и остальные бинарные модули сохранены из предыдущего выпуска.\n'
        ).encode(),
    }, root=SOURCE_ROOT)
    source_sha = digest(source_archive.read_bytes())

    manifest = copy.deepcopy(prior)
    for key in ('final_binary_visual_acceptance', 'approval', 'promoted_visual_fix',
                'runtime_files_byte_identical_to_accepted_test', 'changed_source_paths_vs_accepted_test'):
        manifest.pop(key, None)
    manifest.update({
        'status': 'FRAME_PACING_INTERIM_CLEAN_PRODUCTION',
        'development_status': 'INTERIM_EXACT_RENDERER_PROMOTION',
        'production_tag': TAG,
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': BASE_RUN,
        'previous_production_tag': BASE_TAG,
        'tested_build_run': TEST_RUN,
        'tested_build_commit': TEST_COMMIT,
        'tested_zip_sha256': TEST_ZIP,
        'accepted_test_tag': TEST_TAG,
        'owner_acceptance': 'Owner confirmed unchanged lighting and shadows and reported slightly smoother motion in Escape1.',
        'accepted_optimizations': [*prior['accepted_optimizations'],
                                   'Nonblocking Sun Rays visibility', 'Cached GPU flare bindings',
                                   'Direct architectural and point-shadow cubemap writes'],
        'renderer_byte_identical_to_test': True,
        'runtime_recompiled': False,
        'runtime_files_sha256': {n: digest(b) for n, b in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': changed_runtime,
        'changed_source_paths_vs_previous_production': changed_source,
        'source_index_sha256': digest(source_index),
        'exact_renderer_source_asset': source_archive.name,
        'exact_renderer_source_sha256': source_sha,
        'exact_source_archive_sha256': source_sha,
        'diagnostic_code_retained_in_renderer': True,
        'diagnostic_tools_included': False,
        'diagnostic_environment_cleared_by_launchers': True,
        'production_launcher_renderer_settings': RENDERER_SETTINGS,
        'performance': {
            'map': 'escape1',
            'gpu': 'NVIDIA GeForce RTX 3060 Ti',
            'resolution': [1280, 768],
            'measurement': 'Two CPU-only telemetry sessions. Excludes the first two seconds of rendered gameplay. Route sample sizes differ.',
            'control': {'frames': 5868, 'seconds': 65.26, 'average_fps': 89.92,
                        'p99_frame_ms': 16.187, 'frames_at_least_20_ms': 19,
                        'frames_at_least_20_ms_per_minute': 17.5, 'max_frame_ms': 31.480},
            'direct': {'frames': 4210, 'seconds': 45.21, 'average_fps': 93.13,
                       'p99_frame_ms': 15.442, 'frames_at_least_20_ms': 9,
                       'frames_at_least_20_ms_per_minute': 11.9, 'max_frame_ms': 28.384,
                       'point_shadow_direct_faces_entire_session': 84762,
                       'point_shadow_copied_faces_entire_session': 0},
        },
    })
    report = (HERE / 'README_RU.md').read_bytes()
    clean = dict(base)
    clean['docs/BASE_PERFORMANCE_INTERIM_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_PERFORMANCE_INTERIM_FINALIZATION_REPORT_RU.md'] = clean.pop(
        'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md')
    clean['docs/POINT_SHADOW_ACCEPTED_TEST_MANIFEST.json'] = test['PERFORMANCE_TEST_MANIFEST.json']
    clean.update(runtime)
    clean['README_RU.md'] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'] = report
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    clean.pop('SHA256SUMS.txt')
    clean['SHA256SUMS.txt'] = checksum_index(clean)
    assert {n for n in clean if Path(n).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert not any(Path(n).suffix.lower() in {'.ps1', '.pk3', '.pk4', '.bsp', '.tsv', '.log'} for n in clean)
    assert 'ioWolfSP_Diagnostics.x64.exe' not in clean and not any(n.startswith('RUN_DARKWOLF_POINT_SHADOW_') for n in clean)
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified exact renderer and source, stock client and DLLs, standard launchers and clean ZIP.')


if __name__ == '__main__':
    main()
