"""Promote the Assault-verified SunVol runtime without recompilation."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_source_archive, write_zip)

BASE_RUN = 48758140919
BASE_COMMIT = '87782fc32d7d660f07ebbb39e5338ec5560e8b61'
BASE_TAG = 'darkwolf-sun-shadow-receiver-aa-clean-production-20261211'
BASE_ZIP = 'cd60eae077fb47cb1d5eff50e4926fd50acfc25a1a65b216b2a960634d86ecec'
BASE_INDEX = 'b8abd1e664aa85cfbdf7f3ebfa2adc5cf50e98e7af18560669e14771bfe82208'
CASCADE_RUN = 48775163942
CASCADE_COMMIT = '9956f9277e3db576daf85a4f8d56e184e2d34cf9'
CASCADE_ZIP = '20987d10a8dd5eb3dd2c10816d8e225bb8b4466d8892d5c3ea5dbd641ce56630'
CASCADE_INDEX = '01de86b7a2796f1bf44202cc06ff3b4ffd65e360be67db32d29f3562930bf238'
TEST_RUN = 48789708455
TEST_COMMIT = 'bcec36505e71d638c10e2eb9681112d321157f63'
TEST_TAG = 'dw-sunvol-transition-aa-test-20261211'
TEST_ZIP = 'ab41bad9972a10367fe0152ebb93495c9fd0a8138ad57478299709c71c69bc96'
RENDERER_SHA = 'bdccaaddcfe21840b31ad592451f374df8150bed68b36bf03f153f2d201e1023'
PATCHES = {
    'sunvol-cascade-coverage': 'ecf2272a2cef92f5d71cb264a65f30ba1735a86bc7813e90b17f27e5839e4981',
    'sunvol-transition-aa': '6d46b40145331c1d477e80abf7b2f52ed971d3c163103267cc456db68972e438',
}
TAG = 'darkwolf-sunvol-transition-aa-clean-production-20261211'
RENDERER = 'renderer_sp_rend2_x64.dll'
ZIP_ROOT = 'DarkWolf_Rend2_SunVol_Transition_AA_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_SunVol_Transition_AA_Exact_Source'
TEST_MANIFEST = 'SUNVOL_TRANSITION_AA_TEST_MANIFEST.json'
CASCADE_MANIFEST = 'SUNVOL_CASCADE_COVERAGE_TEST_MANIFEST.json'
REPORT = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
SUN_SHADER = 'SP/code/rend2/glsl/volumetricsun_fp.glsl'
SOURCE_SCOPE = {SUN_SHADER, 'SP/code/rend2/tr_backend.c', 'SP/code/rend2/tr_init.c', 'SP/code/rend2/tr_local.h'}
NEW_DEFAULTS = {'r_dwSunVolCascadeCoverage': 1, 'r_dwSunVolTransitionAA': 1}


def checked_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert files.pop('SHA256SUMS.txt') == checksum_index(files)
    return files


def source_hashes(index):
    return {name: sha for sha, name in (line.split('  ', 1) for line in index.decode().splitlines())}


def main():
    base = checked_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = checked_zip(Path('incoming/test.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test[TEST_MANIFEST])
    cascade = json.loads(test[f'docs/{CASCADE_MANIFEST}'])
    assert (prior['promotion_run'], prior['promotion_commit'], prior['source_index_sha256']) == (BASE_RUN, BASE_COMMIT, BASE_INDEX)
    assert test['docs/BASE_SUN_SHADOW_RECEIVER_AA_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']
    assert (tested['test_run'], tested['test_commit'], tested['production_run']) == (TEST_RUN, TEST_COMMIT, BASE_RUN)
    assert (tested['base_run'], tested['base_commit'], tested['base_zip_sha256']) == (CASCADE_RUN, CASCADE_COMMIT, CASCADE_ZIP)
    assert tested['base_source_index_sha256'] == CASCADE_INDEX
    assert (cascade['test_run'], cascade['test_commit'], cascade['base_run']) == (CASCADE_RUN, CASCADE_COMMIT, BASE_RUN)
    assert (cascade['base_zip_sha256'], cascade['base_source_index_sha256']) == (BASE_ZIP, BASE_INDEX)
    assert (cascade['patch_sha256'], tested['patch_sha256']) == tuple(PATCHES.values())
    assert set(cascade['source_paths_changed']) == set(tested['source_paths_changed']) == SOURCE_SCOPE
    assert {**cascade['new_default'], **tested['new_default']} == NEW_DEFAULTS

    base_runtime = {n: b for n, b in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    runtime = {n: b for n, b in test.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30 and runtime.keys() == base_runtime.keys()
    assert {n: digest(b) for n, b in base_runtime.items()} == prior['runtime_files_sha256']
    assert {n for n in runtime if runtime[n] != base_runtime[n]} == {RENDERER}
    assert runtime.keys() - {RENDERER} == set(tested['production_runtime_files_unchanged'])
    assert digest(runtime[RENDERER]) == tested['renderer_sha256'] == RENDERER_SHA
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': tested['binary_and_import_audit']})

    source = Path('source')
    original_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    cascade_index = Path('incoming/pre-transition.sha256').read_bytes()
    assert (digest(original_index), digest(cascade_index)) == (BASE_INDEX, CASCADE_INDEX)
    original, intermediate = source_hashes(original_index), source_hashes(cascade_index)
    sources = {p.relative_to(source).as_posix(): p.read_bytes()
               for p in (source / 'SP').rglob('*') if p.is_file()}
    hashes = {n: digest(b) for n, b in sources.items()}
    assert hashes.keys() == original.keys() == intermediate.keys()
    assert {n for n, sha in hashes.items() if sha != original[n]} == SOURCE_SCOPE
    assert {n for n, sha in hashes.items() if sha != intermediate[n]} == SOURCE_SCOPE
    protected_shaders = {**prior['embedded_shader_source_sha256'], **prior['water_shader_source_sha256']}
    assert all(hashes[n] == sha for n, sha in protected_shaders.items() if n != SUN_SHADER)
    extras = {p.relative_to(source).as_posix(): p.read_bytes()
              for p in (source / 'integration').rglob('*') if p.is_file()}
    for directory, sha in PATCHES.items():
        relative = f'integration/{directory}/renderer.patch'
        patch = (HERE.parent.parent / relative).read_bytes()
        assert digest(patch) == sha
        extras[relative] = patch

    index = checksum_index(sources)
    out = Path('dist')
    out.mkdir()
    archive = out / f'{SOURCE_ROOT}.tar.gz'
    write_source_archive(archive, {
        **sources, **extras, 'SOURCE_SHA256SUMS.txt': index,
        'README_SOURCE_RU.md': (
            '# Точный исходник Rend2 Clean Production\n\n'
            f'Исполняемый рендерер собран в Run {TEST_RUN}, коммит {TEST_COMMIT}.\n'
            f'Точный исходник собран из выпуска {BASE_RUN} с патчами Run {CASCADE_RUN} и {TEST_RUN}.\n'
            'Дерево SP уже содержит правки. Копии патчей находятся в каталоге integration.\n'
        ).encode(),
    }, root=SOURCE_ROOT)
    archive_sha = digest(archive.read_bytes())
    manifest = copy.deepcopy(prior)
    manifest.update({
        'status': 'SUNVOL_TRANSITION_AA_CLEAN_PRODUCTION',
        'development_status': 'EXACT_ACCEPTED_RUNTIME_PROMOTION',
        'production_tag': TAG,
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': BASE_RUN,
        'previous_production_tag': BASE_TAG,
        'tested_build_run': TEST_RUN,
        'tested_build_commit': TEST_COMMIT,
        'tested_zip_sha256': TEST_ZIP,
        'accepted_test_tag': TEST_TAG,
        'owner_acceptance': 'The owner compared transition AA 0 and 1 in Assault and confirmed that the ripple disappeared in mode 1.',
        'accepted_rendering_fixes': [
            *prior['accepted_rendering_fixes'],
            'Farther cascade coverage for direct sunlight scattering.',
            'Adaptive transition sampling for Sun Volumetric, with up to six refinements per ray.',
        ],
        'enabled_renderer_defaults': {**prior['enabled_renderer_defaults'], **NEW_DEFAULTS},
        'renderer_byte_identical_to_test': True,
        'runtime_files_byte_identical_to_accepted_test': True,
        'runtime_recompiled': False,
        'runtime_files_sha256': {n: digest(b) for n, b in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': [RENDERER],
        'changed_source_paths_vs_previous_production': sorted(SOURCE_SCOPE),
        'renderer_patch_sha256': {**prior['renderer_patch_sha256'], **PATCHES},
        'embedded_shader_source_sha256': {**prior['embedded_shader_source_sha256'], SUN_SHADER: hashes[SUN_SHADER]},
        'source_index_sha256': digest(index),
        'exact_renderer_source_asset': archive.name,
        'exact_renderer_source_sha256': archive_sha,
        'exact_source_archive_sha256': archive_sha,
        'new_windows_performance_measurements': False,
    })

    report = (HERE / 'README_RU.md').read_bytes()
    clean = {**base, **runtime}
    clean['docs/BASE_SUN_SHADOW_RECEIVER_AA_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_SUN_SHADOW_RECEIVER_AA_REPORT_RU.md'] = clean.pop(REPORT)
    clean[f'docs/{CASCADE_MANIFEST}'] = test[f'docs/{CASCADE_MANIFEST}']
    clean[f'docs/{TEST_MANIFEST}'] = test[TEST_MANIFEST]
    clean['README_RU.md'] = clean[REPORT] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    clean['SHA256SUMS.txt'] = checksum_index(clean)
    assert {n for n in clean if Path(n).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert not any(Path(n).suffix.lower() in {'.ps1', '.pk3', '.pk4', '.bsp', '.tsv', '.log'} for n in clean)
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', REPORT):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified the accepted Win64 DLL, 30 byte-identical runtime files and the exact source archive.')


if __name__ == '__main__':
    main()
