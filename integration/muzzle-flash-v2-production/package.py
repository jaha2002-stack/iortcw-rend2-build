"""Promote the accepted Muzzle Flash V2 Win64 payload without rebuilding it."""
import copy
from io import BytesIO
import json
import os
from pathlib import Path
import re
from shutil import copyfile
import sys
from tarfile import open as open_tar
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_zip)

PRODUCTION_RUN = 49532760626
PRODUCTION_SHA = '7db1a9a74236990216091023a36b7c7ae0d9c622'
PRODUCTION_TAG = 'darkwolf-norway-valley-fog-v2-clean-production-20261215'
PRODUCTION_ZIP_SHA = '27a7ffd617ca1a823cbea33ce0dc4082361f0eae094295912328e253702698ec'
PRODUCTION_INDEX_SHA = 'ed18a9aa33bbeb91c5781100c95fd4afb26f1fc7e3205d81954e9daaffad7644'
V1_RUN = 49541274717
V1_SHA = '5cea78fd3142a1b285e8247c2c57d5e614984e43'
V1_INDEX_SHA = '60cd8afd2267da43c2517f842a6bbe4f4d1f3a22271302c4c1192bb8bb86f6a9'
RUN = 49720478037
COMMIT = '0d5e8353b1d7a1a120eb48c7751d578a1c23eca8'
TEST_TAG = 'dw-muzzle-flash-v2-test-20261216'
TEST_ZIP_SHA = 'c1859ae62a3dcc175e611654578bb86eea23ec356d86f8eb6e8ac6be9456bd15'
SOURCE_SHA = 'f1c448c7f7a5d82b5acd5a8079cc3b5e8d3ced5231e666f6ce04f22922fd5f48'
SOURCE_INDEX_SHA = '1c602c42dfe3969db0b506e9ce88d1c0affdb76ad9511078a9eecac784750f23'
PATCH_SHA = 'b5b7382cc5ad14fec1be902c74ea2404e861047cdc6e830dc431e8a5efe80de4'
PK3_SHA = '9469370921e894cdc9241bd29e1febd38a983256a15d08b336213bba2ccef147'
CGAME_SHA = '45fdbb7dc1538a20d9231414dc1829ae67b5626a53c62a3d33f63160210ea412'
TAG = 'darkwolf-muzzle-flash-v2-clean-production-20261216'
ZIP_ROOT = 'DarkWolf_Rend2_Muzzle_Flash_V2_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Muzzle_Flash_V2_Exact_Source'
REPORT = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
CGAME = 'Main/cgame_sp_x64.dll'
PK3 = 'Main/zzzzzzz_dw_muzzle_flash_v2.pk3'
PATCH = 'integration/muzzle-flash-v2/cgame.patch'
LAUNCH_SETTINGS = {'cg_dwMuzzleFlash': 1, 'cg_dwMuzzleLight': 1}
LAUNCHERS = {
    'RUN_DARKWOLF_IFLC_CLEAN.bat',
    'RUN_DARKWOLF_SEPTEMBER_FOURWEEK.bat',
    'RUN_DARKWOLF_TEXTURE_MATERIAL_FINAL_CLEAN.bat',
}
SOURCE_SCOPE = {f'SP/code/cgame/{name}' for name in (
    'cg_ents.c', 'cg_flamethrower.c', 'cg_local.h', 'cg_localents.c',
    'cg_main.c', 'cg_snapshot.c', 'cg_weapons.c',
)}


def checked_zip(path, expected):
    assert digest(path.read_bytes()) == expected
    files = unpack(path)
    assert files.pop('SHA256SUMS.txt') == checksum_index(files)
    return files


def read_hashes(index):
    return {name: sha for sha, name in (line.split('  ', 1) for line in index.decode().splitlines())}


def verify_source(test_tar, manifest):
    assert digest(test_tar.read_bytes()) == SOURCE_SHA == manifest['exact_source_sha256']
    with open_tar(test_tar, 'r:gz') as archive:
        prefix = f'{SOURCE_ROOT}/'
        entries = archive.getmembers()
        assert all(member.isfile() and member.name.startswith(prefix) for member in entries)
        files = {m.name.removeprefix(prefix): archive.extractfile(m).read() for m in entries}
        assert len(files) == len(entries)
    index = files.pop('SOURCE_SHA256SUMS.txt')
    assert digest(index) == SOURCE_INDEX_SHA == manifest['source_index_sha256']
    source = {name: data for name, data in files.items() if name.startswith('SP/')}
    assert len(source) == 1712 and index == checksum_index(source)
    assert digest(files[PATCH]) == PATCH_SHA == manifest['patch_sha256']
    assert files[PATCH] == (HERE.parent.parent / PATCH).read_bytes()

    prior_index = Path('previous/SOURCE_SHA256SUMS.txt').read_bytes()
    clean_index = Path('incoming/production-index.txt').read_bytes()
    assert digest(prior_index) == V1_INDEX_SHA and digest(clean_index) == PRODUCTION_INDEX_SHA
    assert digest(prior_index) == manifest['base_source_index_sha256']
    patched = {p.relative_to('previous').as_posix(): p.read_bytes()
               for p in Path('previous/SP').rglob('*') if p.is_file()}
    assert patched == source
    hashes = read_hashes(index)
    for original in (read_hashes(prior_index), read_hashes(clean_index)):
        assert original.keys() == hashes.keys()
        assert {name for name, sha in hashes.items() if sha != original[name]} == SOURCE_SCOPE
    return hashes


def enable_muzzle_in_launcher(data):
    assert not any(name.encode() in data for name in LAUNCH_SETTINGS)
    arguments = ''.join(f' +set {name} {value}' for name, value in LAUNCH_SETTINGS.items()).encode()
    pattern = rb'(?im)^("[^"\r\n]*\\ioWolfSP\.x64\.exe" [^\r\n]+)(?=\r?$)'
    enabled, count = re.subn(pattern, lambda match: match.group(1) + arguments, data)
    assert count == 1
    return enabled


def main():
    base = checked_zip(Path('incoming/base.zip'), PRODUCTION_ZIP_SHA)
    test = checked_zip(Path('incoming/accepted.zip'), TEST_ZIP_SHA)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test['TEST_MANIFEST.json'])
    assert (prior['promotion_run'], prior['promotion_commit'], prior['source_index_sha256']) == (
        PRODUCTION_RUN, PRODUCTION_SHA, PRODUCTION_INDEX_SHA)
    assert test['docs/BASE_NORWAY_VALLEY_FOG_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']
    assert (tested['test_run'], tested['test_commit'], tested['clean_production_run']) == (RUN, COMMIT, PRODUCTION_RUN)
    assert (tested['base_run'], tested['base_commit']) == (V1_RUN, V1_SHA)
    assert tested['changed_runtime_files'] == [CGAME] and set(tested['source_paths_changed']) == SOURCE_SCOPE
    assert tested['new_defaults'] == dict.fromkeys(LAUNCH_SETTINGS, 0)
    assert len(tested['target_weapons']) == 31 and len(tested['world_weapon_effects']) == 4
    test_tar = Path('incoming/accepted-source.tar.gz')
    hashes = verify_source(test_tar, tested)
    prior_shaders = {**prior['embedded_shader_source_sha256'], **prior['water_shader_source_sha256']}
    assert all(hashes[path] == sha for path, sha in prior_shaders.items())

    accepted_runtime = {name: test[name] for name in prior['runtime_files_sha256']}
    assert len(accepted_runtime) == 30
    assert {name for name in base if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == accepted_runtime.keys()
    assert {name: digest(base[name]) for name in accepted_runtime} == prior['runtime_files_sha256']
    assert {name: digest(data) for name, data in accepted_runtime.items()} == tested['runtime_files_sha256']
    assert {name for name in accepted_runtime if accepted_runtime[name] != base[name]} == {CGAME}
    assert digest(accepted_runtime[CGAME]) == CGAME_SHA
    assert tested['new_content'] == {PK3: PK3_SHA} and digest(test[PK3]) == PK3_SHA
    with ZipFile(BytesIO(test[PK3])) as pk3:
        assert len(pk3.namelist()) == 13 and pk3.testzip() is None
        assert {Path(path).suffix for path in pk3.namelist()} == {'.shader', '.tga', '.md3'}

    runtime = {**accepted_runtime, **{name: enable_muzzle_in_launcher(accepted_runtime[name]) for name in LAUNCHERS}}
    assert {name for name, data in runtime.items() if data != accepted_runtime[name]} == LAUNCHERS
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': tested['binary_and_import_audit']})

    index = copy.deepcopy(prior)
    index.update({
        'status': 'MUZZLE_FLASH_V2_CLEAN_PRODUCTION',
        'development_status': 'OWNER_ACCEPTED_RUNTIME_AND_ASSET_PROMOTION',
        'production_tag': TAG,
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': PRODUCTION_RUN,
        'previous_production_tag': PRODUCTION_TAG,
        'tested_build_run': RUN,
        'tested_build_commit': COMMIT,
        'accepted_test_tag': TEST_TAG,
        'owner_acceptance': 'The owner accepted the Windows build and selected Run 49720478037 for production.',
        'tested_zip_sha256': TEST_ZIP_SHA,
        'exact_renderer_source_asset': f'{SOURCE_ROOT}.tar.gz',
        'exact_renderer_source_sha256': SOURCE_SHA,
        'exact_source_archive_sha256': SOURCE_SHA,
        'source_index_sha256': SOURCE_INDEX_SHA,
        'runtime_recompiled': False,
        'renderer_byte_identical_to_test': True,
        'runtime_binaries_byte_identical_to_accepted_test': True,
        'runtime_files_byte_identical_to_accepted_test': False,
        'accepted_test_pk3_sha256': {PK3: PK3_SHA},
        'runtime_launcher_paths_updated': sorted(LAUNCHERS),
        'production_launcher_client_settings': LAUNCH_SETTINGS,
        'muzzle_flash_engine_defaults': tested['new_defaults'],
        'target_weapons': tested['target_weapons'],
        'world_weapon_effects': tested['world_weapon_effects'],
        'accepted_rendering_fixes': [
            *prior['accepted_rendering_fixes'],
            'Muzzle Flash V2 with event-synchronized shape and local light, including weapon-family profiles.',
        ],
        'runtime_files_sha256': {name: digest(data) for name, data in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': sorted(LAUNCHERS | {CGAME, PK3}),
        'changed_source_paths_vs_previous_production': sorted(SOURCE_SCOPE),
        'cgame_patch_sha256': PATCH_SHA,
        'new_windows_performance_measurements': False,
    })

    report = (HERE / 'README_RU.md').read_bytes()
    clean = {**base, **runtime, PK3: test[PK3]}
    clean['docs/BASE_NORWAY_VALLEY_FOG_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_NORWAY_VALLEY_FOG_REPORT_RU.md'] = clean.pop(REPORT)
    clean['docs/MUZZLE_FLASH_V2_ACCEPTED_TEST_MANIFEST.json'] = test['TEST_MANIFEST.json']
    clean['README_RU.md'] = clean[REPORT] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(index, indent=2, ensure_ascii=False) + '\n').encode()
    assert {name for name in clean if Path(name).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert {name for name in clean if Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp'}} == {PK3}
    assert not any(Path(name).suffix.lower() in {'.ps1', '.log', '.tsv'} for name in clean)
    clean['SHA256SUMS.txt'] = checksum_index(clean)

    out = Path('dist')
    out.mkdir()
    copyfile(test_tar, out / f'{SOURCE_ROOT}.tar.gz')
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', REPORT):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({path.name: path.read_bytes() for path in out.iterdir()}))
    print('Verified accepted Win64 binaries and PK3, 1,712 source hashes, and three launch settings.')


if __name__ == '__main__':
    main()
