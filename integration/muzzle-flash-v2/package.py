"""Make the Win64 A/B test from the accepted V1 build."""
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_source_archive, write_zip)

BASE_RUN = 49541274717
CLEAN_PRODUCTION_RUN = 49532760626
BASE_COMMIT = '5cea78fd3142a1b285e8247c2c57d5e614984e43'
BASE_ZIP = '38d2d11eec67f7aada5455903d4c04c8a76f5b8cd750adaebf9d19765c812df8'
BASE_INDEX = '60cd8afd2267da43c2517f842a6bbe4f4d1f3a22271302c4c1192bb8bb86f6a9'
SOURCE_SCOPE = {f'SP/code/cgame/{name}' for name in ('cg_local.h', 'cg_main.c', 'cg_snapshot.c', 'cg_weapons.c',
                                                     'cg_ents.c', 'cg_flamethrower.c', 'cg_localents.c')}
CGAME = 'Main/cgame_sp_x64.dll'
OLD_PK3 = 'Main/zzz_dw_muzzle_flash_v1.pk3'
PK3 = 'Main/zzzzzzz_dw_muzzle_flash_v2.pk3'
NAME = 'DarkWolf_Rend2_Muzzle_Flash_V2_Test_Win64'
SOURCE_NAME = 'DarkWolf_Rend2_Muzzle_Flash_V2_Exact_Source'
REPORT = 'MUZZLE_FLASH_V2_REPORT_RU.md'


def main():
    archive = Path('incoming/base.zip')
    assert digest(archive.read_bytes()) == BASE_ZIP
    base = unpack(archive)
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    production = json.loads(base['TEST_MANIFEST.json'])
    assert (production['test_run'], production['test_commit']) == (BASE_RUN, BASE_COMMIT)

    source = Path('source')
    original_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(original_index) == BASE_INDEX == production['source_index_sha256']
    entries = [line.split('  ', 1) for line in original_index.decode().splitlines()]
    exact = {name: (source / name).read_bytes() for _, name in entries}
    changed = {name for sha, name in entries if digest(exact[name]) != sha}
    assert len(entries) == 1712 and changed == SOURCE_SCOPE, changed

    runtime = {name: data for name, data in base.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert {name: digest(data) for name, data in runtime.items()} == production['runtime_files_sha256']
    candidates = list((source / 'SP/build/release-mingw32-x86_64').rglob(Path(CGAME).name))
    assert len(candidates) == 1, candidates
    runtime[CGAME] = candidates[0].read_bytes()
    assert {name for name in runtime if runtime[name] != base[name]} == {CGAME}
    assert all(marker in runtime[CGAME] for marker in (b'cg_dwMuzzleFlash', b'cg_dwMuzzleLight',
                                                        b'effects/dw_muzzle_v2/%s', b'models/dw_muzzle_v2/burst.md3'))
    exports = subprocess.check_output(['objdump', '-p', candidates[0]], text=True)
    assert all(re.search(r'\]\s+' + name + r'$', exports, re.M) for name in ('vmMain', 'dllEntry'))
    expected = copy.deepcopy(production['binary_and_import_audit'])
    expected[CGAME]['sha256'] = digest(runtime[CGAME])
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

    asset_tool = HERE / 'make-assets.py'
    with TemporaryDirectory() as temp:
        asset = Path(temp) / Path(PK3).name
        subprocess.run([sys.executable, '-B', asset_tool, asset], check=True)
        pk3_bytes = asset.read_bytes()
        subprocess.run([sys.executable, '-B', asset_tool, asset], check=True)
        assert pk3_bytes == asset.read_bytes()
        old_assets = base.pop(OLD_PK3)
        assert digest(old_assets) == production['new_content'][OLD_PK3]
        with ZipFile(BytesIO(old_assets)) as v1, ZipFile(BytesIO(pk3_bytes)) as v2:
            assert len(v2.namelist()) == 13
            for name in ('mp40', 'luger'):
                assert v1.read(f'effects/dw_muzzle_v1/{name}_core.tga') == v2.read(f'effects/dw_muzzle_v2/{name}_core.tga')

    patch = (HERE / 'cgame.patch').read_bytes()
    source_index = checksum_index(exact)
    for name in ('cgame.patch', 'make-assets.py', 'check.py'):
        path = f'integration/muzzle-flash-v1/{name}'
        exact[path] = (source / path).read_bytes()
    for name in ('cgame.patch', 'make-assets.py', 'check.py'):
        exact[f'integration/muzzle-flash-v2/{name}'] = (HERE / name).read_bytes()
    exact['SOURCE_SHA256SUMS.txt'] = source_index
    exact['README_SOURCE_RU.md'] = (
        f'Muzzle Flash V2 Test Run {os.environ["GITHUB_RUN_ID"]}, commit {os.environ["GITHUB_SHA"]}. '
        f'Accepted V1 Run {BASE_RUN}, commit {BASE_COMMIT}. Clean Production {CLEAN_PRODUCTION_RUN}.\n'
        'Точные исходники SP и генератор оригинальной геометрии, текстур и материалов тестового PK3.\n'
    ).encode()
    out = Path('dist')
    out.mkdir()
    source_archive = out / f'{SOURCE_NAME}.tar.gz'
    write_source_archive(source_archive, exact, root=SOURCE_NAME)

    manifest = {
        'status': 'WINDOWS_GAMEPLAY_VALIDATION_PENDING',
        'base_run': BASE_RUN,
        'clean_production_run': CLEAN_PRODUCTION_RUN,
        'base_commit': BASE_COMMIT,
        'base_zip_sha256': BASE_ZIP,
        'base_source_index_sha256': BASE_INDEX,
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'source_paths_changed': sorted(changed),
        'patch_sha256': digest(patch),
        'source_index_sha256': digest(source_index),
        'exact_source_sha256': digest(source_archive.read_bytes()),
        'binary_and_import_audit': audit,
        'runtime_files_sha256': {name: digest(data) for name, data in runtime.items()},
        'changed_runtime_files': [CGAME],
        'new_content': {PK3: digest(pk3_bytes)},
        'new_defaults': {'cg_dwMuzzleFlash': 0, 'cg_dwMuzzleLight': 0},
        'target_weapons': sorted(set(re.findall(
            r'\[(WP_\w+)\] = DWM_\w+', exact['SP/code/cgame/cg_weapons.c'].decode()))),
        'world_weapon_effects': ['mounted MG42', 'Flak', 'scripted mortar', 'ME109'],
        'profile': {'r_pbr': 0},
        'windows_fps_status': 'NOT_MEASURED',
    }
    files = {**base, **runtime, PK3: pk3_bytes}
    for name in ('TEST_MANIFEST.json', 'README_RU.md', 'MUZZLE_FLASH_V1_REPORT_RU.md'):
        files[f'docs/BASE_MUZZLE_FLASH_V1_{name}'] = files.pop(name)
    for mode in ('ON', 'OFF'):
        name = f'DW_MUZZLE_V2_{mode}.cfg'
        files[f'Main/{name}'] = (HERE / name).read_bytes()
    files['TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    report = (HERE / 'README_RU.md').read_bytes()
    files['README_RU.md'] = files[REPORT] = report
    assert {name for name in files if name.lower().endswith(('.pk3', '.pk4', '.bsp'))} == {PK3}
    assert not any(name.lower().endswith(('.ps1', '.log')) for name in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    for name in ('TEST_MANIFEST.json', REPORT):
        (out / name).write_bytes(files[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified the cgame Win64 exports, 29 byte-identical runtime files and the new authored PK3.')


if __name__ == '__main__':
    main()
