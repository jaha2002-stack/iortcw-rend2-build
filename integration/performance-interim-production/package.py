"""Promote the verified Win64 renderer without recompiling it."""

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

BASE_RUN = 47313403325
BASE_COMMIT = 'dc19568bd666e34304e4e14ee0c4bb8c70d60111'
BASE_ZIP = 'ae669e3eda8f6a7a82767454a0b8972d6ea240b0b133813a48581be36dafbd3e'
BASE_SOURCE_INDEX = 'e3a45ca3ffe060eec71255054a4602814be0ac47861fe7588cd477d024a8fbb2'
TEST_RUN = 48261799259
TEST_COMMIT = 'b753e96956a971f58e05e44c355145f5eca721dd'
TEST_ZIP = '15b9a71b05641c19240104dd4c8d5e2360835d6b4e033c579e194cd1846e7acf'
TEST_RENDERER = '336814344f4842e5885ad5a5e005b34b20b04befee4cc0b32ca6849b9ebfa3c5'
PATCH = '5bddd9ba510e4f606c8b55bb5e905d499a0b7f72cbe360b046225168e27c4ada'
RENDERER = 'renderer_sp_rend2_x64.dll'
ZIP_ROOT = 'DarkWolf_Rend2_Performance_Interim_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Performance_Interim_Exact_Source'


def read_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert checksum_index({n: b for n, b in files.items() if n != 'SHA256SUMS.txt'}) == files['SHA256SUMS.txt']
    return files


def main():
    base = read_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = read_zip(Path('incoming/test.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    accepted = json.loads(test['PERFORMANCE_TEST_MANIFEST.json'])
    assert (prior['promotion_run'], prior['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    assert prior['source_index_sha256'] == BASE_SOURCE_INDEX
    assert (accepted['base_run'], accepted['base_commit']) == (BASE_RUN, BASE_COMMIT)
    assert (accepted['test_run'], accepted['test_commit']) == (TEST_RUN, TEST_COMMIT)
    assert accepted['base_runtime_zip_sha256'] == BASE_ZIP
    assert accepted['base_source_index_sha256'] == BASE_SOURCE_INDEX
    assert accepted['patch_sha256'] == PATCH
    assert accepted['renderer_sha256'] == TEST_RENDERER == digest(test[RENDERER])
    assert test['docs/BASE_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']

    runtime = {n: b for n, b in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert {n: digest(b) for n, b in runtime.items()} == prior['runtime_files_sha256']
    assert set(accepted['production_runtime_files_unchanged']) == runtime.keys() - {RENDERER}
    assert all(test[n] == b for n, b in runtime.items() if n != RENDERER)
    runtime[RENDERER] = test[RENDERER]
    inspect_configs(runtime)
    for name, data in runtime.items():
        if name.endswith('.bat'):
            assert b'DARKWOLF_PERF_DIR=' in data and b'DARKWOLF_PERF_GPU=' in data
            assert b'+set r_flareGpuVisibility 2' in data
    expected = copy.deepcopy(prior['binary_and_import_audit'])
    expected[RENDERER]['sha256'] = TEST_RENDERER
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

    source = Path('source')
    index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(index) == BASE_SOURCE_INDEX
    indexed = dict((n, h) for h, n in (line.split('  ', 1) for line in index.decode().splitlines()))
    sources = {p.relative_to(source).as_posix(): p.read_bytes() for p in (source / 'SP').rglob('*') if p.is_file()}
    assert sources.keys() == indexed.keys()
    changed = sorted(n for n, h in indexed.items() if digest(sources[n]) != h)
    assert changed == accepted['source_paths_changed']
    assert all('/glsl/' not in n for n in changed)
    patch = (HERE.parent / 'performance-december/renderer.patch').read_bytes()
    assert digest(patch) == PATCH
    extras = {p.relative_to(source).as_posix(): p.read_bytes()
              for p in (source / 'integration').rglob('*') if p.is_file()}
    extras['integration/performance-december/renderer.patch'] = patch
    final_index = checksum_index(sources)

    out = Path('dist')
    out.mkdir()
    source_archive = out / f'{SOURCE_ROOT}.tar.gz'
    write_source_archive(source_archive, {
        **sources, **extras, 'SOURCE_SHA256SUMS.txt': final_index,
        'README_SOURCE_RU.md': (
            'Точный исходный код Win64 Rend2 для промежуточного выпуска.\n'
            f'База {BASE_RUN}, проверенная сборка рендера {TEST_RUN} на коммите {TEST_COMMIT}.\n'
            'Штатный клиент и игровые DLL сохранены побайтово из базы.\n'
        ).encode(),
    }, root=SOURCE_ROOT)
    source_sha = digest(source_archive.read_bytes())

    manifest = copy.deepcopy(prior)
    for name in ('final_binary_visual_acceptance', 'owner_acceptance', 'approval', 'tested_zip_sha256',
                 'runtime_files_byte_identical_to_accepted_test', 'changed_source_paths_vs_accepted_test',
                 'promoted_visual_fix'):
        manifest.pop(name, None)
    manifest.update({
        'status': 'PERFORMANCE_INTERIM_CLEAN_PRODUCTION',
        'development_status': 'INTERIM_EXACT_PROMOTION',
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': BASE_RUN,
        'previous_production_tag': 'darkwolf-world-cutout-aa-v3-clean-production-20261204',
        'tested_build_run': TEST_RUN,
        'tested_build_commit': TEST_COMMIT,
        'tested_zip_sha256': TEST_ZIP,
        'accepted_test_tag': 'dw-light-registry-performance-test-20261209',
        'owner_acceptance': 'Owner confirmed lighting and shadows in Escape1 for Win64 test 48261799259.',
        'accepted_optimizations': [*prior['accepted_optimizations'],
                                   'Point shadow pool allocation', 'Shared BSP fingerprint', 'Static light registry indexing'],
        'renderer_byte_identical_to_test': True,
        'runtime_recompiled': False,
        'runtime_files_sha256': {n: digest(b) for n, b in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': [RENDERER],
        'changed_source_paths_vs_previous_production': changed,
        'source_index_sha256': digest(final_index),
        'exact_renderer_source_asset': source_archive.name,
        'exact_renderer_source_sha256': source_sha,
        'exact_source_archive_sha256': source_sha,
        'diagnostic_code_retained_in_renderer': True,
        'diagnostic_tools_included': False,
        'diagnostic_environment_cleared_by_launchers': True,
        'performance': {
            'capture_map': 'escape1',
            'gpu': 'NVIDIA GeForce RTX 3060 Ti',
            'cold_static_registry_ms_previous_bsp_test': 62.463,
            'cold_static_registry_ms_candidate': 15.458,
            'cold_architectural_shadow_faces': 186,
            'candidate_first_visible_frame_interval_ms': 109.620,
            'scope': 'Single cold-frame stage comparison, routes differ. No steady-state FPS claim.',
        },
    })
    report = (HERE / 'README_RU.md').read_bytes()
    clean = dict(base)
    clean['docs/BASE_WORLD_CUTOUT_AA_V3_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_WORLD_CUTOUT_AA_V3_FINALIZATION_REPORT_RU.md'] = clean.pop(
        'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md')
    clean['docs/LIGHT_REGISTRY_TEST_MANIFEST.json'] = test['PERFORMANCE_TEST_MANIFEST.json']
    clean.update(runtime)
    clean['README_RU.md'] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'] = report
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    clean.pop('SHA256SUMS.txt')
    clean['SHA256SUMS.txt'] = checksum_index(clean)
    assert {n for n in clean if Path(n).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert all(Path(n).suffix.lower() not in {'.ps1', '.pk3', '.pk4', '.bsp', '.tsv', '.log'} for n in clean)
    assert 'ioWolfSP_Diagnostics.x64.exe' not in clean and not any(n.startswith('RUN_DARKWOLF_PERF') for n in clean)
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified exact Win64 renderer, 29 original runtime files, 3 stock launchers, source and release checksums.')


if __name__ == '__main__':
    main()
