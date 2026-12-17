"""Pack the fixed-footprint test over the verified Forest grid build."""
import copy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_source_archive, write_zip

BASE_RUN = 49986994093
BASE_COMMIT = 'c75fdec64b4141ad1c3ca7ce39c0ee17547cc9e9'
BASE_ZIP = 'f63e93baeb6668f8f55948ddee599f692963e8704ffcea47fa9ed769c8c244c2'
BASE_INDEX = '8cd2a8c719f5668875a691c3d4fdf3b3fd3a39cb14bafde3ca7550bcf04d0fb0'
NAME = 'DarkWolf_Rend2_Forest_Shadow_Footprint_V2_Test_Win64'
SOURCE_NAME = 'DarkWolf_Rend2_Forest_Shadow_Footprint_V2_Exact_Source'
RENDERER = 'renderer_sp_rend2_x64.dll'
CHANGED = {f'SP/code/rend2/{name}' for name in (
    'tr_init.c', 'tr_local.h', 'tr_forest_shadow_trace.inc', 'tr_main.c',
)}


def main():
    archive = Path('incoming/base.zip')
    assert digest(archive.read_bytes()) == BASE_ZIP
    base = unpack(archive)
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    diagnostic = json.loads(base['TEST_MANIFEST.json'])
    assert (diagnostic['test_run'], diagnostic['test_commit']) == (BASE_RUN, BASE_COMMIT)
    source = Path('source')
    index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(index) == diagnostic['source_index_sha256'] == BASE_INDEX
    previous = {name: sha for sha, name in (line.split('  ', 1) for line in index.decode().splitlines())}
    assert len(previous) == 1724
    exact = {name: (source / name).read_bytes() for name in previous}
    assert {name for name, sha in previous.items() if digest(exact[name]) != sha} == CHANGED
    patch = (HERE / 'renderer.patch').read_bytes()
    exact['integration/forest-shadow-footprint-v2/renderer.patch'] = patch
    exact['integration/forest-shadow-footprint-v2/README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    exact['SOURCE_SHA256SUMS.txt'] = checksum_index(exact)

    prior_hashes = diagnostic['runtime_files_sha256']
    runtime = {name: base[name] for name in prior_hashes}
    assert len(runtime) == 30 and {name: digest(data) for name, data in runtime.items()} == prior_hashes
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    assert b'DW_FOREST_SHADOW_V2' in runtime[RENDERER] and b'r_dwForestShadowFixedFootprint' in runtime[RENDERER]
    for name in ('shadowmask_fp', 'shadowmask_vp', 'volumetricsun_fp', 'norwayfog_fp'):
        path = f'SP/code/rend2/glsl/{name}.glsl'
        shader = exact[path]
        assert digest(shader) == previous[path]
        assert b''.join(line.rstrip() + b'\n' for line in shader.splitlines()) in runtime[RENDERER], name
    inspect_configs(runtime)
    expected = copy.deepcopy(diagnostic['binary_and_import_audit'])
    expected[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

    out = Path('dist')
    out.mkdir()
    source_package = out / f'{SOURCE_NAME}.tar.gz'
    write_source_archive(source_package, exact, root=SOURCE_NAME)
    manifest = {
        'status': 'FOREST_SHADOW_FOOTPRINT_V2_TEST',
        'base_run': BASE_RUN,
        'base_commit': BASE_COMMIT,
        'base_zip_sha256': BASE_ZIP,
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'changed_runtime_files': [RENDERER],
        'runtime_files_sha256': {name: digest(data) for name, data in runtime.items()},
        'binary_and_import_audit': audit,
        'unchanged_pk3': {name: digest(data) for name, data in base.items() if name.endswith('.pk3')},
        'source_paths_changed': sorted(CHANGED),
        'forest_cascade_transition_default': 0,
        'forest_world_grid_default': 0,
        'forest_fixed_footprint_default': 0,
        'forest_fixed_footprint_modes': {'0': [], '1': [1, 2], '2': [0, 1, 2]},
        'patch_sha256': digest(patch),
        'source_index_sha256': digest(exact['SOURCE_SHA256SUMS.txt']),
        'exact_source_sha256': digest(source_package.read_bytes()),
        'capture': {'default': 'off', 'map': 'forest', 'file': 'forest-shadow-*.log',
                    'max_seconds': 30, 'gpu_interval_ms': 50, 'edge_gpu_interval_ms': 100, 'network_upload': False},
    }
    files = {**base, **runtime}
    for name in ('TEST_MANIFEST.json', 'README_RU.md'):
        files[f'docs/BASE_FOREST_SHADOW_FOOTPRINT_V1_{name}'] = files.pop(name)
    files['TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    files['README_RU.md'] = exact['integration/forest-shadow-footprint-v2/README_RU.md']
    assert {name for name in files if name.endswith(('.pk3', '.pk4', '.bsp'))} == set(manifest['unchanged_pk3'])
    files['SHA256SUMS.txt'] = checksum_index(files)
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    for name in ('TEST_MANIFEST.json', 'README_RU.md'):
        (out / name).write_bytes(files[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({path.name: path.read_bytes() for path in out.iterdir()}))
    print('Verified one renderer DLL replacement, 29 unchanged runtime files, original PK3 and shader scope.')


if __name__ == '__main__':
    main()
