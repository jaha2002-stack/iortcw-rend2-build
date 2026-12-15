"""Promote the owner-validated Norway fog renderer using the existing Win64 build."""
import copy
import json
import os
from pathlib import Path
import re
import sys
from tarfile import open as open_tar
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_source_archive, write_zip)

BASE_RUN = 48968270482
BASE_COMMIT = '525801209a94196a1ff7051175147f4212f8acfe'
BASE_TAG = 'darkwolf-norway-railing-fog-clean-production-20261212'
BASE_ZIP = '4b782139915a8fbb786b3b2208528efa5a577720be12298181472c2016c95a05'
BASE_INDEX = '11c134465d573255dc4d370ab67fd75400ac5c51d01e6f41231ac2dcdd2ead9a'
TEST_RUN = 49529024541
TEST_COMMIT = '26e8781b0affb9ca076382c6ec3a29699d17c9d3'
TEST_TAG = 'dw-norway-valley-fog-v2-test-20261215'
TEST_ZIP = '68eb2934aae210e4bc566edced575f06e5d8d89a6a46f5643cb741dafe4237b4'
TEST_SOURCE = 'bac7af73dba853ff9d7a7189b792287df2ef4d7abbda8eb631f7d5457183ae6b'
TEST_INDEX = '4d8f2a330d4bbf9fdb01bfd74fee70a8bdfe5568df9f87cb392bc2f28c143791'
PATCH_SHA = 'df893080f1abfb4ca9f3d260a2c7ba317217eb4be5ff095eb4c0551e15f1b793'
RENDERER_SHA = 'f0d9681f0a6da1be182ea394c8b8b6004f1fb57d1816418f56b4b54821902d37'
TAG = 'darkwolf-norway-valley-fog-v2-clean-production-20261215'
ZIP_ROOT = 'DarkWolf_Rend2_Norway_Valley_Fog_V2_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Norway_Valley_Fog_V2_Exact_Source'
RENDERER = 'renderer_sp_rend2_x64.dll'
REPORT = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
SWITCH = 'r_dwNorwayHaze'
TEST_PATCH = 'integration/norway-valley-haze/renderer.patch'
LAUNCHERS = {
    'RUN_DARKWOLF_IFLC_CLEAN.bat',
    'RUN_DARKWOLF_SEPTEMBER_FOURWEEK.bat',
    'RUN_DARKWOLF_TEXTURE_MATERIAL_FINAL_CLEAN.bat',
}
SOURCE_SHADERS = {f'SP/code/rend2/glsl/{name}.glsl' for name in ('fogpass_vp', 'generic_vp', 'norwayfog_fp')}
SOURCE_ADDED = {'SP/code/rend2/glsl/norwayfog_fp.glsl'}
SOURCE_CHANGED = {'SP/Makefile'} | (SOURCE_SHADERS - SOURCE_ADDED) | {
    f'SP/code/rend2/{name}.c' for name in ('tr_backend', 'tr_bsp', 'tr_glsl', 'tr_init', 'tr_shade')
} | {'SP/code/rend2/tr_local.h'}


def checked_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert files.pop('SHA256SUMS.txt') == checksum_index(files)
    return files


def enable_in_launcher(data):
    assert SWITCH.encode() not in data
    pattern = rb'(?im)^("[^"\r\n]*\\ioWolfSP\.x64\.exe" [^\r\n]+)(?=\r?$)'
    result, count = re.subn(pattern, rb'\1 +set r_dwNorwayHaze 1', data)
    assert count == 1
    return result


def verified_source(renderer, protected):
    source = Path('source')
    base_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(base_index) == BASE_INDEX
    original = {name: sha for sha, name in (line.split('  ', 1) for line in base_index.decode().splitlines())}
    assert len(original) == 1711
    sources = {p.relative_to(source).as_posix(): p.read_bytes() for p in (source / 'SP').rglob('*') if p.is_file()}
    hashes = {name: digest(data) for name, data in sources.items()}
    assert hashes.keys() - original.keys() == SOURCE_ADDED
    assert original.keys() - hashes.keys() == set()
    assert {name for name, sha in original.items() if hashes[name] != sha} == SOURCE_CHANGED

    test_archive = Path('incoming/test-source.tar.gz')
    assert digest(test_archive.read_bytes()) == TEST_SOURCE
    with open_tar(test_archive, 'r:gz') as accepted:
        prefix = f'{SOURCE_ROOT}/'
        members = accepted.getmembers()
        assert all(member.isfile() and member.name.startswith(prefix) for member in members)
        tested = {m.name.removeprefix(prefix): accepted.extractfile(m).read() for m in members}
    test_index = tested.pop('SOURCE_SHA256SUMS.txt')
    assert len(tested) == 1716 and digest(test_index) == TEST_INDEX
    assert test_index == checksum_index(tested)
    assert sources == {name: data for name, data in tested.items() if name.startswith('SP/')}
    assert digest(tested[TEST_PATCH]) == PATCH_SHA
    assert all(hashes[name] == sha for name, sha in protected.items() if name not in SOURCE_SHADERS)
    for name in protected.keys() | SOURCE_SHADERS:
        # stringify.c strips trailing whitespace before embedding the shader.
        embedded = b''.join(line.rstrip() + b'\n' for line in sources[name].splitlines())
        assert embedded + b'\x00' in renderer, name

    extras = {p.relative_to(source).as_posix(): p.read_bytes()
              for p in (source / 'integration').rglob('*') if p.is_file()}
    new_extras = {name: data for name, data in tested.items() if name.startswith('integration/')}
    assert not (extras.keys() & new_extras.keys())
    return {**sources, **extras, **new_extras}, checksum_index(sources), {name: hashes[name] for name in sorted(SOURCE_SHADERS)}


def main():
    base = checked_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = checked_zip(Path('incoming/test.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test['TEST_MANIFEST.json'])
    assert (prior['promotion_run'], prior['promotion_commit'], prior['source_index_sha256']) == (
        BASE_RUN, BASE_COMMIT, BASE_INDEX)
    assert test['docs/BASE_NORWAY_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']
    assert (tested['base_run'], tested['base_commit'], tested['base_zip_sha256'], tested['base_source_index_sha256']) == (
        BASE_RUN, BASE_COMMIT, BASE_ZIP, BASE_INDEX)
    assert (tested['test_run'], tested['test_commit'], tested['patch_sha256']) == (TEST_RUN, TEST_COMMIT, PATCH_SHA)
    assert (tested['exact_source_sha256'], tested['source_index_sha256']) == (TEST_SOURCE, TEST_INDEX)
    assert set(tested['source_paths_changed']) == SOURCE_CHANGED and set(tested['source_paths_added']) == SOURCE_ADDED
    assert tested['new_defaults'] == {SWITCH: 0} and tested['pilot_scope']['map'] == 'norway'

    base_runtime = {name: data for name, data in base.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(base_runtime) == 30
    assert {name: digest(data) for name, data in base_runtime.items()} == prior['runtime_files_sha256']
    test_runtime = {name: test[name] for name in base_runtime}
    assert {name for name in base_runtime if base_runtime[name] != test_runtime[name]} == {RENDERER}
    assert test_runtime.keys() - {RENDERER} == set(tested['production_runtime_files_unchanged'])
    renderer = test_runtime[RENDERER]
    assert digest(renderer) == RENDERER_SHA == tested['renderer_sha256']
    assert b'DW_NORWAY_FOG_ACTIVE' in renderer and b'DW_NORWAY_HAZE_ACTIVE' not in renderer

    runtime = dict(test_runtime)
    for name in LAUNCHERS:
        runtime[name] = enable_in_launcher(runtime[name])
    assert {name for name in runtime if runtime[name] != test_runtime[name]} == LAUNCHERS
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': tested['binary_and_import_audit']})

    protected = {**prior['embedded_shader_source_sha256'], **prior['water_shader_source_sha256']}
    sources, index, embedded_shaders = verified_source(renderer, protected)
    out = Path('dist')
    out.mkdir()
    archive = out / f'{SOURCE_ROOT}.tar.gz'
    write_source_archive(archive, {
        **sources, 'SOURCE_SHA256SUMS.txt': index,
        'README_SOURCE_RU.md': (
            '# Точный исходник Rend2 Clean Production\n\n'
            f'Win64 Rend2 собран в Run {TEST_RUN}, коммит {TEST_COMMIT}.\n'
            'Все файлы SP побайтно сверены со снимком принятого теста.\n'
            f'Копия патча доступна в {TEST_PATCH}.\n'
        ).encode()
    }, root=SOURCE_ROOT)
    archive_sha = digest(archive.read_bytes())

    manifest = copy.deepcopy(prior)
    manifest.update({
        'status': 'NORWAY_VALLEY_FOG_V2_CLEAN_PRODUCTION',
        'development_status': 'ACCEPTED_RENDERER_PROMOTION',
        'production_tag': TAG,
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': BASE_RUN,
        'previous_production_tag': BASE_TAG,
        'tested_build_run': TEST_RUN,
        'tested_build_commit': TEST_COMMIT,
        'tested_zip_sha256': TEST_ZIP,
        'tested_source_archive_sha256': TEST_SOURCE,
        'tested_source_index_sha256': TEST_INDEX,
        'accepted_test_tag': TEST_TAG,
        'owner_acceptance': 'The owner accepted V2 in-game on Norway and reported that valley haze now matches the map fog.',
        'accepted_rendering_fixes': [
            *prior['accepted_rendering_fixes'],
            'Integrate Norway valley haze into the native fog pass and smooth the linear distance curve.',
        ],
        'norway_valley_fog': {'map': 'norway', 'requires': {'r_wolffog': 1}, 'engine_defaults': {SWITCH: 0}},
        'production_launcher_renderer_settings': {**prior['production_launcher_renderer_settings'], SWITCH: 1},
        'renderer_byte_identical_to_test': True,
        'runtime_files_byte_identical_to_accepted_test': False,
        'runtime_launcher_paths_updated': sorted(LAUNCHERS),
        'runtime_recompiled': False,
        'runtime_files_sha256': {name: digest(data) for name, data in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': sorted({RENDERER} | LAUNCHERS),
        'changed_source_paths_vs_previous_production': sorted(SOURCE_CHANGED | SOURCE_ADDED),
        'renderer_patch_sha256': {**prior['renderer_patch_sha256'], 'norway-valley-fog-v2': PATCH_SHA},
        'embedded_shader_source_sha256': {**prior['embedded_shader_source_sha256'], **embedded_shaders},
        'source_index_sha256': digest(index),
        'exact_renderer_source_asset': archive.name,
        'exact_renderer_source_sha256': archive_sha,
        'exact_source_archive_sha256': archive_sha,
        'new_windows_performance_measurements': False,
    })

    report = (HERE / 'README_RU.md').read_bytes()
    clean = {**base, **runtime}
    clean['docs/BASE_NORWAY_RAILING_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_NORWAY_RAILING_REPORT_RU.md'] = clean.pop(REPORT)
    clean['docs/NORWAY_VALLEY_FOG_V2_ACCEPTED_TEST_MANIFEST.json'] = test['TEST_MANIFEST.json']
    clean['README_RU.md'] = clean[REPORT] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    clean['SHA256SUMS.txt'] = checksum_index(clean)
    assert {name for name in clean if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert not any(Path(name).suffix.lower() in {'.ps1', '.pk3', '.pk4', '.bsp', '.tsv', '.log'} for name in clean)
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', REPORT):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified the accepted renderer and all Win64 binaries, launcher-only activation, and exact source.')


if __name__ == '__main__':
    main()
