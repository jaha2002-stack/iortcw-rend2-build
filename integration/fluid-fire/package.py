"""Pack the hybrid flame test over Forest Clean Production."""
import copy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_source_archive, write_zip

BASE_RUN = 50035831601
BASE_COMMIT = '2811c2b1c99c46a1907242c942e02c41a5054f48'
BASE_ZIP = 'd0bc8be6e22ac574b0dbd37b9d5eb5b0d43f0b2939f2125c944f591843269440'
BASE_INDEX = '6ecf29210f50e5606f4867c7e49d35cb1d98d9bf98dd81858b340a4b093d4410'
NAME = 'DarkWolf_Rend2_Fluid_Fire_F06_Test_Win64'
SOURCE_NAME = 'DarkWolf_Rend2_Fluid_Fire_F06_Exact_Source'
RENDERER = 'renderer_sp_rend2_x64.dll'
CHANGED = {f'SP/code/rend2/{name}' for name in (
    'tr_backend.c', 'tr_init.c', 'tr_local.h', 'tr_glsl.c', 'tr_shade.c', 'tr_shader.c', 'glsl/generic_fp.glsl', 'glsl/generic_vp.glsl',
)}


def main():
    archive = Path('incoming/base.zip')
    assert digest(archive.read_bytes()) == BASE_ZIP
    base = unpack(archive)
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    assert digest(base['PRODUCTION_MANIFEST.json']) == 'd716e6d764cc3a2098b56ecae9c08fe17810b274b3a8d6829f583d7628140b18'
    diagnostic = json.loads(base['PRODUCTION_MANIFEST.json'])
    assert (diagnostic['promotion_run'], diagnostic['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    source = Path('source')
    index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(index) == diagnostic['source_index_sha256'] == BASE_INDEX
    previous = {name: sha for sha, name in (line.split('  ', 1) for line in index.decode().splitlines())}
    assert len(previous) == 1726
    exact = {name: (source / name).read_bytes() for name in previous}
    assert {name for name, sha in previous.items() if digest(exact[name]) != sha} == CHANGED
    patch = (HERE / 'renderer.patch').read_bytes()
    exact['integration/fluid-fire/renderer.patch'] = patch
    exact['integration/fluid-fire/README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    exact['SOURCE_SHA256SUMS.txt'] = checksum_index(exact)

    prior_hashes = diagnostic['runtime_files_sha256']
    runtime = {name: base[name] for name in prior_hashes}
    assert len(runtime) == 32 and {name: digest(data) for name, data in runtime.items()} == prior_hashes
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    assert b'r_dwFluidFireDebug' in runtime[RENDERER] and b'r_dwForestShadowFixedFootprint' in runtime[RENDERER]
    for name in ('generic_fp', 'generic_vp', 'shadowmask_fp', 'shadowmask_vp', 'volumetricsun_fp', 'norwayfog_fp'):
        path = f'SP/code/rend2/glsl/{name}.glsl'
        shader = exact[path]
        if name not in ('generic_fp', 'generic_vp'):
            assert digest(shader) == previous[path]
        assert b''.join(line.rstrip() + b'\n' for line in shader.splitlines()) in runtime[RENDERER], name
    inspect_configs({n: data for n, data in runtime.items() if not n.startswith('Main/DW_FOREST_SHADOW_FIX_')})
    expected = copy.deepcopy(diagnostic['binary_and_import_audit'])
    expected[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

    out = Path('dist')
    out.mkdir()
    source_package = out / f'{SOURCE_NAME}.tar.gz'
    write_source_archive(source_package, exact, root=SOURCE_NAME)
    manifest = {
        'status': 'FLUID_FIRE_F06_TEST',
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
        'new_defaults': {'r_dwFluidFire': 0, 'r_dwFluidFireDebug': 0, 'r_dwHeatHaze': 0, 'r_dwFlameStream': 1},
        'hardware_status': 'WAITING_FOR_HARDWARE_VALIDATION',
        'patch_sha256': digest(patch),
        'source_index_sha256': digest(exact['SOURCE_SHA256SUMS.txt']),
        'exact_source_sha256': digest(source_package.read_bytes()),
    }
    files = {**base, **runtime}
    for name in ('PRODUCTION_MANIFEST.json', 'README_RU.md', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        files[f'docs/BASE_FOREST_PRODUCTION_{name}'] = files.pop(name)
    files['TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    files['README_RU.md'] = exact['integration/fluid-fire/README_RU.md']
    assert {name for name in files if name.endswith(('.pk3', '.pk4', '.bsp'))} == set(manifest['unchanged_pk3'])
    files['SHA256SUMS.txt'] = checksum_index(files)
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    for name in ('TEST_MANIFEST.json', 'README_RU.md'):
        (out / name).write_bytes(files[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({path.name: path.read_bytes() for path in out.iterdir()}))
    print('Verified one renderer DLL replacement, 31 unchanged runtime files, original PK3 and shader scope.')


if __name__ == '__main__':
    main()
