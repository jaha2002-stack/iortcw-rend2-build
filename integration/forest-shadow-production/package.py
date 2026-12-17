"""Package the accepted Win64 renderer with opt-in Forest configuration files."""
import copy
import json
import os
from pathlib import Path, PurePosixPath
from shutil import copyfile
from tarfile import open as open_tar
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_zip)

BASE_RUN = 49753711727
BASE_COMMIT = 'e026d29271ccd94cd56fc80d7ab9d80812f41eac'
BASE_TAG = 'darkwolf-muzzle-flash-v2-clean-production-20261216'
BASE_ZIP = '37aa830f47cb2a937726e152ea7911eec4f58174957f077e67cd81a8d9f2ce9b'
BASE_SOURCE = 'f1c448c7f7a5d82b5acd5a8079cc3b5e8d3ced5231e666f6ce04f22922fd5f48'
BASE_INDEX = '1c602c42dfe3969db0b506e9ce88d1c0affdb76ad9511078a9eecac784750f23'
TEST_RUN = 50011927209
TEST_COMMIT = '300daefc189bd5726087884f07d5a46a6c9fa630'
TEST_TAG = 'dw-forest-shadow-footprint-v2-test-20261217'
TEST_ZIP = '8fc960767c67200a01aec16c8bce76df05c3a0dcc1942f3a2dda8115c2d32ecd'
TEST_SOURCE = 'b07e91a66652c22e8b2b6bb57fd23add59ef12a792d6e0e9395ab68be486ac1e'
TEST_INDEX = '6ecf29210f50e5606f4867c7e49d35cb1d98d9bf98dd81858b340a4b093d4410'
TAG = 'darkwolf-forest-shadow-clean-production-20261217'
ZIP_ROOT = 'DarkWolf_Rend2_Forest_Shadow_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Forest_Shadow_Footprint_V2_Exact_Source'
REPORT = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
RENDERER = 'renderer_sp_rend2_x64.dll'
PATCH = 'integration/forest-shadow-footprint-v2/renderer.patch'
ON = 'Main/DW_FOREST_SHADOW_FIX_ON.cfg'
OFF = 'Main/DW_FOREST_SHADOW_FIX_OFF.cfg'
SETTINGS = {'r_dwForestShadowTransition': 1, 'r_dwForestShadowStableGrid': 1,
            'r_dwForestShadowFixedFootprint': 2}
SOURCE_SCOPE = {f'SP/code/rend2/{path}' for path in (
    'glsl/shadowmask_fp.glsl', 'tr_backend.c', 'tr_forest_shadow_grid.inc',
    'tr_forest_shadow_trace.inc', 'tr_init.c', 'tr_local.h', 'tr_main.c', 'tr_scene.c',
)}


def checked_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert files.pop('SHA256SUMS.txt') == checksum_index(files)
    return files


def checked_source(path, root, expected_tar, expected_index, *, code_only_index=False):
    assert digest(path.read_bytes()) == expected_tar
    with open_tar(path, 'r:gz') as archive:
        members = archive.getmembers()
        assert all(m.isfile() and m.name.startswith(root + '/') and
                   '..' not in PurePosixPath(m.name).parts for m in members)
        files = {m.name.removeprefix(root + '/'): archive.extractfile(m).read() for m in members}
        assert len(files) == len(members)
    index = files.pop('SOURCE_SHA256SUMS.txt')
    indexed = {name: data for name, data in files.items() if not code_only_index or name.startswith('SP/')}
    assert digest(index) == expected_index and index == checksum_index(indexed)
    return files


def main():
    base = checked_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = checked_zip(Path('incoming/accepted.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test['TEST_MANIFEST.json'])
    assert (prior['promotion_run'], prior['promotion_commit'], prior['source_index_sha256']) == (
        BASE_RUN, BASE_COMMIT, BASE_INDEX)
    assert test['docs/BASE_MUZZLE_FLASH_V2_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']
    assert (tested['test_run'], tested['test_commit'], tested['exact_source_sha256'],
            tested['source_index_sha256']) == (TEST_RUN, TEST_COMMIT, TEST_SOURCE, TEST_INDEX)
    assert tested['changed_runtime_files'] == [RENDERER]
    assert tested['forest_fixed_footprint_modes'] == {'0': [], '1': [1, 2], '2': [0, 1, 2]}
    assert all(tested[name] == 0 for name in ('forest_cascade_transition_default',
                                              'forest_world_grid_default', 'forest_fixed_footprint_default'))

    old_source = checked_source(Path('incoming/base-source.tar.gz'), 'DarkWolf_Rend2_Muzzle_Flash_V2_Exact_Source',
                                BASE_SOURCE, BASE_INDEX, code_only_index=True)
    test_tar = Path('incoming/accepted-source.tar.gz')
    new_source = checked_source(test_tar, SOURCE_ROOT, TEST_SOURCE, TEST_INDEX)
    changed_source = {name for name in (old_source.keys() | new_source.keys())
                      if name.startswith('SP/') and old_source.get(name) != new_source.get(name)}
    assert changed_source == SOURCE_SCOPE
    assert new_source[PATCH] == (HERE.parent.parent / PATCH).read_bytes()
    assert digest(new_source[PATCH]) == tested['patch_sha256']
    prior_shaders = {**prior['embedded_shader_source_sha256'], **prior['water_shader_source_sha256']}
    assert all(digest(new_source[name]) == sha for name, sha in prior_shaders.items())

    runtime = {name: test[name] for name in tested['runtime_files_sha256']}
    assert {name for name in base if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert {name for name in test if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert {name: digest(base[name]) for name in runtime} == prior['runtime_files_sha256']
    assert {name: digest(data) for name, data in runtime.items()} == tested['runtime_files_sha256']
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    pk3 = {name: digest(data) for name, data in base.items() if Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp'}}
    assert pk3 == tested['unchanged_pk3'] == prior['accepted_test_pk3_sha256']
    assert all(test[name] == base[name] for name in pk3)
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': tested['binary_and_import_audit']})

    presets = {name: ''.join(f'set {cvar} {value if enabled else 0}\n' for cvar, value in SETTINGS.items()).encode()
               for name, enabled in ((ON, True), (OFF, False))}
    assert presets.keys().isdisjoint(base)
    index = copy.deepcopy(prior)
    index.update({
        'status': 'FOREST_SHADOW_CLEAN_PRODUCTION',
        'development_status': 'OWNER_ACCEPTED_LOCAL_FOREST_FIX',
        'production_tag': TAG,
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': BASE_RUN,
        'previous_production_tag': BASE_TAG,
        'tested_build_run': TEST_RUN,
        'tested_build_commit': TEST_COMMIT,
        'accepted_test_tag': TEST_TAG,
        'owner_acceptance': 'The moving ground boundary stopped in mode 2 on the Forest approach to the slope.',
        'tested_zip_sha256': TEST_ZIP,
        'exact_renderer_source_asset': f'{SOURCE_ROOT}.tar.gz',
        'exact_renderer_source_sha256': TEST_SOURCE,
        'exact_source_archive_sha256': TEST_SOURCE,
        'source_index_sha256': TEST_INDEX,
        'runtime_recompiled': False,
        'renderer_byte_identical_to_test': True,
        'runtime_binaries_byte_identical_to_accepted_test': True,
        'runtime_files_byte_identical_to_accepted_test': False,
        'existing_runtime_files_byte_identical_to_accepted_test': True,
        'runtime_launcher_paths_updated': [],
        'additional_opt_in_config_sha256': {name: digest(data) for name, data in presets.items()},
        'forest_shadow': {'map': 'forest', 'coverage': 'local activation position', 'activation': ON,
                          'deactivation': OFF, 'enabled_settings': SETTINGS, 'capture': tested['capture']},
        'accepted_rendering_fixes': [*prior['accepted_rendering_fixes'],
                                     'Opt-in Forest Shadow Footprint V2 for the moving boundary on the slope approach.'],
        'runtime_files_sha256': {name: digest(data) for name, data in (runtime | presets).items()},
        'changed_runtime_files_vs_previous_production': sorted({RENDERER, *presets}),
        'changed_source_paths_vs_previous_production': sorted(changed_source),
        'binary_and_import_audit': audit,
        'new_windows_performance_measurements': False,
    })

    report = (HERE / 'README_RU.md').read_bytes()
    clean = base | runtime | presets
    clean['docs/BASE_MUZZLE_FLASH_V2_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_MUZZLE_FLASH_V2_PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'] = clean.pop(REPORT)
    clean['docs/FOREST_SHADOW_FOOTPRINT_V2_ACCEPTED_TEST_MANIFEST.json'] = test['TEST_MANIFEST.json']
    clean['README_RU.md'] = clean[REPORT] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(index, indent=2, ensure_ascii=False) + '\n').encode()
    assert {name for name in clean if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys() | presets.keys()
    assert {name for name in clean if Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp'}} == pk3.keys()
    assert not any(Path(name).suffix.lower() in {'.ps1', '.log', '.tsv'} for name in clean)
    clean['SHA256SUMS.txt'] = checksum_index(clean)

    out = Path('dist')
    out.mkdir()
    copyfile(test_tar, out / f'{SOURCE_ROOT}.tar.gz')
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', REPORT):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({path.name: path.read_bytes() for path in out.iterdir()}))
    print('Verified accepted renderer, preserved Win64 payload and PK3, exact source, and two opt-in profiles.')


if __name__ == '__main__':
    main()
