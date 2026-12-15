"""Build and verify the Norway fog test package against Clean Production."""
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
SCOPE = {'SP/Makefile'} | {f'SP/code/rend2/{name}' for name in (
    'tr_backend.c', 'tr_bsp.c', 'tr_glsl.c', 'tr_init.c', 'tr_local.h', 'tr_shade.c',
    'glsl/fogpass_vp.glsl', 'glsl/generic_vp.glsl',
)}
NEW_SHADERS = {'SP/code/rend2/glsl/norwayfog_fp.glsl'}
NAME = 'DarkWolf_Rend2_Norway_Valley_Fog_V2_Test_Win64'
SOURCE_NAME = 'DarkWolf_Rend2_Norway_Valley_Fog_V2_Exact_Source'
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

    for shader in NEW_SHADERS:
        assert shader not in exact
        exact[shader] = (source / shader).read_bytes()

    runtime = {name: data for name, data in base.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert {name: digest(data) for name, data in runtime.items()} == production['runtime_files_sha256']
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    assert all(marker in runtime[RENDERER] for marker in (b'r_dwNorwayHaze', b'DW_NORWAY_FOG_ACTIVE',
                                                        b'r_dwNorwayRailingFogFix'))
    inspect_configs(runtime)
    binaries = copy.deepcopy(production['binary_and_import_audit'])
    binaries[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': binaries})

    patch = (HERE / 'renderer.patch').read_bytes()
    for script in ('renderer.patch', 'check.py', 'test-transition.py'):
        exact[f'integration/norway-valley-haze/{script}'] = (HERE / script).read_bytes()
    exact['README_SOURCE_RU.md'] = (
        f'Norway Valley Fog V2 Test. Run {os.environ["GITHUB_RUN_ID"]}, '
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
        'source_paths_added': sorted(NEW_SHADERS),
        'patch_sha256': digest(patch),
        'exact_source_sha256': digest((out / f'{SOURCE_NAME}.tar.gz').read_bytes()),
        'source_index_sha256': digest(exact['SOURCE_SHA256SUMS.txt']),
        'renderer_sha256': digest(runtime[RENDERER]),
        'binary_and_import_audit': audit,
        'production_runtime_files_unchanged': sorted(runtime.keys() - {RENDERER}),
        'pilot_scope': {'map': 'norway', 'anchor_material': 'textures/alpha/chateau_c08'},
        'new_defaults': {'r_dwNorwayHaze': 0},
        'supersedes_test_run': 49523534393,
        'haze_transition': {
            'composition': 'existing Wolf fog pass',
            'near_density_ramp_world_units': [32, 288],
            'local_density_per_world_unit': 0.00030,
        },
        'activation': 'live 0 or 1 on Norway with r_wolffog 1 and active map fog',
        'norway_hardware_validation': 'PENDING',
        'windows_gpu_performance_status': 'NOT_RUN',
    }
    files = {**base, **runtime}
    for name in ('PRODUCTION_MANIFEST.json', 'README_RU.md', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        files[f'docs/BASE_NORWAY_{name}'] = files.pop(name)
    files['TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    files['README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    files['NORWAY_HAZE_REPORT_RU.md'] = (HERE / 'REPORT_RU.md').read_bytes()
    files['RUN_DARKWOLF_NORWAY_HAZE.bat'] = (HERE / 'RUN_DARKWOLF_NORWAY_HAZE.bat').read_bytes().replace(b'\n', b'\r\n')
    for mode in ('ON', 'OFF', 'LOG'):
        cfg = f'DW_NORWAY_HAZE_{mode}.cfg'
        files[f'Main/{cfg}'] = (HERE / cfg).read_bytes()
    assert not any(Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp'} for name in files)
    assert not any(Path(name).suffix.lower() in {'.ps1', '.log'} for name in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    (out / 'TEST_MANIFEST.json').write_bytes(files['TEST_MANIFEST.json'])
    (out / 'NORWAY_HAZE_REPORT_RU.md').write_bytes(files['NORWAY_HAZE_REPORT_RU.md'])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified baseline by SHA-256, 29 byte-identical runtime files, renderer imports and source scope.')


if __name__ == '__main__':
    main()
