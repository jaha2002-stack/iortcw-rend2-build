"""Build and verify the AMF test package against the published Norway runtime."""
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

BASE_RUN = 48968270482
BASE_COMMIT = '525801209a94196a1ff7051175147f4212f8acfe'
BASE_ZIP = '4b782139915a8fbb786b3b2208528efa5a577720be12298181472c2016c95a05'
BASE_INDEX = '11c134465d573255dc4d370ab67fd75400ac5c51d01e6f41231ac2dcdd2ead9a'
SCOPE = {f'SP/code/rend2/{name}' for name in ('tr_bsp.c', 'tr_image.c', 'tr_init.c', 'tr_local.h', 'tr_shader.c')}
NAME = 'DarkWolf_Rend2_AMF_V2A_Lockers_Strength_Test_Win64'
SOURCE_NAME = 'DarkWolf_Rend2_AMF_V2A_Lockers_Strength_Exact_Source'
RENDERER = 'renderer_sp_rend2_x64.dll'


def main():
    archive = Path('incoming/base.zip')
    assert digest(archive.read_bytes()) == BASE_ZIP
    base = unpack(archive)
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    production = json.loads(base['PRODUCTION_MANIFEST.json'])
    assert (production['promotion_run'], production['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    source = Path('source')
    index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(index) == production['source_index_sha256'] == BASE_INDEX
    entries = [line.split('  ', 1) for line in index.decode().splitlines()]
    exact = {name: (source / name).read_bytes() for _, name in entries}
    changed = {name for sha, name in entries if digest(exact[name]) != sha}
    assert len(entries) == 1711 and changed == SCOPE, changed

    runtime = {name: data for name, data in base.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert {name: digest(data) for name, data in runtime.items()} == production['runtime_files_sha256']
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    assert all(marker in runtime[RENDERER] for marker in (b'r_dwAmfLockerNormals', b'DW_AMF_LOCKER_NORMAL',
                                                        b'r_dwNorwayRailingFogFix'))
    inspect_configs(runtime)
    binaries = copy.deepcopy(production['binary_and_import_audit'])
    binaries[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': binaries})

    patch = (HERE / 'renderer.patch').read_bytes()
    exact['integration/amf-locker-normal/renderer.patch'] = patch
    exact['README_SOURCE_RU.md'] = (
        f'AMF V2A Locker Strength Test. Run {os.environ["GITHUB_RUN_ID"]}, '
        f'commit {os.environ["GITHUB_SHA"]}. Base Run {BASE_RUN}, commit {BASE_COMMIT}.\n'
    ).encode()
    exact['SOURCE_SHA256SUMS.txt'] = checksum_index(exact)
    out = Path('dist')
    out.mkdir()
    write_source_archive(out / f'{SOURCE_NAME}.tar.gz', exact, root=SOURCE_NAME)

    manifest = {
        'status': 'WAITING_FOR_HARDWARE_VALIDATION',
        'base_run': BASE_RUN,
        'base_commit': BASE_COMMIT,
        'base_zip_sha256': BASE_ZIP,
        'base_source_index_sha256': BASE_INDEX,
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'source_paths_changed': sorted(changed),
        'patch_sha256': digest(patch),
        'exact_source_sha256': digest((out / f'{SOURCE_NAME}.tar.gz').read_bytes()),
        'source_index_sha256': digest(exact['SOURCE_SHA256SUMS.txt']),
        'renderer_sha256': digest(runtime[RENDERER]),
        'binary_and_import_audit': audit,
        'production_runtime_files_unchanged': sorted(runtime.keys() - {RENDERER}),
        'material_scope': {'map': 'escape1', 'shader': 'textures/props/lockers_c02', 'r_pbr': 0},
        'new_default': {'r_dwAmfLockerNormals': 0},
        'activation': 'latched, apply with vid_restart',
        'intensity_modes': {'0': 'disabled', '1': 'same profile as 49264775400', '2': 'stronger bounded slopes'},
        'windows_gpu_performance_status': 'NOT_RUN',
    }
    files = {**base, **runtime}
    for name in ('PRODUCTION_MANIFEST.json', 'README_RU.md', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        files[f'docs/BASE_NORWAY_{name}'] = files.pop(name)
    files['TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    files['README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    files['AMF_CHANGE_REPORT_RU.md'] = files['README_RU.md']
    files['RUN_DARKWOLF_AMF_LOCKERS.bat'] = (HERE / 'RUN_DARKWOLF_AMF_LOCKERS.bat').read_bytes().replace(b'\n', b'\r\n')
    for mode in ('ON', 'OFF', 'STRONG', 'LOG'):
        cfg = f'DW_AMF_LOCKERS_{mode}.cfg'
        files[f'Main/{cfg}'] = (HERE / cfg).read_bytes()
    assert not any(Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp', '.ps1', '.log'} for name in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    (out / 'TEST_MANIFEST.json').write_bytes(files['TEST_MANIFEST.json'])
    (out / 'AMF_CHANGE_REPORT_RU.md').write_bytes(files['AMF_CHANGE_REPORT_RU.md'])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified baseline by SHA-256, 29 byte-identical runtime files, renderer imports and source scope.')


if __name__ == '__main__':
    main()
