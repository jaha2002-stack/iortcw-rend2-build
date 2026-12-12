"""Promote the approved Norway Win64 runtime without rebuilding it."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_source_archive, write_zip

BASE_RUN = 48931786141
BASE_COMMIT = '8c859c310e601d3897fe3bfa6fb5b17e463a95f1'
BASE_TAG = 'darkwolf-sunvol-transition-aa-clean-production-20261211'
BASE_ZIP = 'd48c8d55260e06f89f06d37cbe7b4c201798c455ce91bbc5694e7b7f192ac67a'
BASE_INDEX = '60f639922256611d898eafd6fd69daf03c56608d1c62db85d54319cd62d04935'
TEST_RUN = 48966761637
TEST_COMMIT = '65f6aca38b6d56ac3c4feb66c485cdd7fa889e9a'
TEST_TAG = 'dw-norway-railing-fog-test-20261212'
TEST_ZIP = 'c5a9fc36a2cbadf3d6e83169685b7d66390b93b65a62168169bef17302b43e71'
RENDERER_SHA = '3f524825ba65db75fa0f4ddd70e9c586633cb6d0c5902f52abdfe33a076efda7'
PATCH_SHA = 'b632e65870695a33404d31707f7513cc155858de242ff692a8d3985953f434de'
PATCH = 'integration/norway-railing-fog/renderer.patch'
TAG = 'darkwolf-norway-railing-fog-clean-production-20261212'
RENDERER = 'renderer_sp_rend2_x64.dll'
ZIP_ROOT = 'DarkWolf_Rend2_Norway_Railing_Fog_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Norway_Railing_Fog_Exact_Source'
TEST_MANIFEST = 'NORWAY_RAILING_FOG_TEST_MANIFEST.json'
REPORT = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
NEW_DEFAULT = {'r_dwNorwayRailingFogFix': 1}
MATERIAL = {'map': 'norway', 'shader': 'textures/alpha/chateau_c08'}
SHADERS = {'SP/code/rend2/glsl/generic_fp.glsl', 'SP/code/rend2/glsl/generic_vp.glsl'}
SOURCE_SCOPE = SHADERS | {'SP/code/rend2/tr_init.c', 'SP/code/rend2/tr_local.h', 'SP/code/rend2/tr_shade.c'}


def checked_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert files.pop('SHA256SUMS.txt') == checksum_index(files)
    return files


def main():
    base = checked_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = checked_zip(Path('incoming/test.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test[TEST_MANIFEST])
    assert (prior['promotion_run'], prior['promotion_commit'], prior['source_index_sha256']) == (BASE_RUN, BASE_COMMIT, BASE_INDEX)
    assert test['docs/BASE_SUNVOL_TRANSITION_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']
    assert (tested['test_run'], tested['test_commit']) == (TEST_RUN, TEST_COMMIT)
    assert (tested['base_run'], tested['base_commit'], tested['base_zip_sha256']) == (BASE_RUN, BASE_COMMIT, BASE_ZIP)
    assert tested['base_source_index_sha256'] == BASE_INDEX
    assert set(tested['source_paths_changed']) == SOURCE_SCOPE
    assert tested['patch_sha256'] == PATCH_SHA
    assert tested['new_default'] == NEW_DEFAULT and tested['material_scope'] == MATERIAL

    base_runtime = {name: data for name, data in base.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    runtime = {name: data for name, data in test.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30 and runtime.keys() == base_runtime.keys()
    assert {name: digest(data) for name, data in base_runtime.items()} == prior['runtime_files_sha256']
    assert {name for name in runtime if runtime[name] != base_runtime[name]} == {RENDERER}
    assert runtime.keys() - {RENDERER} == set(tested['production_runtime_files_unchanged'])
    renderer = runtime[RENDERER]
    assert digest(renderer) == tested['renderer_sha256'] == RENDERER_SHA
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': tested['binary_and_import_audit']})

    source = Path('source')
    original_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(original_index) == BASE_INDEX
    original = {name: sha for sha, name in (line.split('  ', 1) for line in original_index.decode().splitlines())}
    sources = {path.relative_to(source).as_posix(): path.read_bytes()
               for path in (source / 'SP').rglob('*') if path.is_file()}
    hashes = {name: digest(data) for name, data in sources.items()}
    assert hashes.keys() == original.keys()
    assert {name for name, sha in hashes.items() if sha != original[name]} == SOURCE_SCOPE
    protected = {**prior['embedded_shader_source_sha256'], **prior['water_shader_source_sha256']}
    assert all(hashes[name] == sha for name, sha in protected.items())
    for name in protected.keys() | SHADERS:
        # The build's stringify.c strips trailing line whitespace.
        embedded = b''.join(line.rstrip() + b'\n' for line in sources[name].splitlines())
        assert embedded + b'\x00' in renderer, name
    extras = {path.relative_to(source).as_posix(): path.read_bytes()
              for path in (source / 'integration').rglob('*') if path.is_file()}
    patch = (HERE.parent.parent / PATCH).read_bytes()
    assert digest(patch) == PATCH_SHA
    extras[PATCH] = patch

    index = checksum_index(sources)
    out = Path('dist')
    out.mkdir()
    archive = out / f'{SOURCE_ROOT}.tar.gz'
    write_source_archive(archive, {
        **sources, **extras, 'SOURCE_SHA256SUMS.txt': index,
        'README_SOURCE_RU.md': (
            '# Точный исходник Rend2 Clean Production\n\n'
            f'Рендерер собран в Run {TEST_RUN}, коммит {TEST_COMMIT}.\n'
            f'Дерево SP из выпуска {BASE_RUN} содержит проверенную правку для Norway.\n'
            'Копия патча находится в integration/norway-railing-fog/renderer.patch.\n'
        ).encode(),
    }, root=SOURCE_ROOT)
    archive_sha = digest(archive.read_bytes())

    manifest = copy.deepcopy(prior)
    manifest.update({
        'status': 'NORWAY_RAILING_FOG_CLEAN_PRODUCTION',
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
        'owner_acceptance': 'The owner verified in Windows on Norway that mode 1 makes railing bars fade smoothly with distance and look as before up close.',
        'accepted_rendering_fixes': [
            *prior['accepted_rendering_fixes'],
            'Preserve the Norway railing cutout mask before applying distance fog opacity in the main color pass.',
        ],
        'material_scope': MATERIAL,
        'enabled_renderer_defaults': {**prior['enabled_renderer_defaults'], **NEW_DEFAULT},
        'renderer_byte_identical_to_test': True,
        'runtime_files_byte_identical_to_accepted_test': True,
        'runtime_recompiled': False,
        'runtime_files_sha256': {name: digest(data) for name, data in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': [RENDERER],
        'changed_source_paths_vs_previous_production': sorted(SOURCE_SCOPE),
        'renderer_patch_sha256': {**prior['renderer_patch_sha256'], 'norway-railing-fog': PATCH_SHA},
        'embedded_shader_source_sha256': {**prior['embedded_shader_source_sha256'],
                                         **{name: hashes[name] for name in sorted(SHADERS)}},
        'source_index_sha256': digest(index),
        'exact_renderer_source_asset': archive.name,
        'exact_renderer_source_sha256': archive_sha,
        'exact_source_archive_sha256': archive_sha,
        'new_windows_performance_measurements': False,
    })

    report = (HERE / 'README_RU.md').read_bytes()
    clean = {**base, **runtime}
    clean['docs/BASE_SUNVOL_TRANSITION_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_SUNVOL_TRANSITION_REPORT_RU.md'] = clean.pop(REPORT)
    clean[f'docs/{TEST_MANIFEST}'] = test[TEST_MANIFEST]
    clean['README_RU.md'] = clean[REPORT] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    clean['SHA256SUMS.txt'] = checksum_index(clean)
    assert {name for name in clean if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert not any(Path(name).suffix.lower() in {'.ps1', '.pk3', '.pk4', '.bsp', '.tsv', '.log'} for name in clean)
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', REPORT):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({path.name: path.read_bytes() for path in out.iterdir()}))
    print('Verified 30 byte-identical accepted runtime files, the renderer ABI and the exact source archive.')


if __name__ == '__main__':
    main()
