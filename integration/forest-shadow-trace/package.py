"""Pack the diagnostic renderer with the verified Clean Production runtime."""
import copy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_source_archive, write_zip

BASE_RUN = 49753711727
BASE_COMMIT = 'e026d29271ccd94cd56fc80d7ab9d80812f41eac'
BASE_ZIP = '37aa830f47cb2a937726e152ea7911eec4f58174957f077e67cd81a8d9f2ce9b'
BASE_INDEX = '1c602c42dfe3969db0b506e9ce88d1c0affdb76ad9511078a9eecac784750f23'
NAME = 'DarkWolf_Rend2_Forest_Shadow_Trace_V1_Test_Win64'
SOURCE_NAME = 'DarkWolf_Rend2_Forest_Shadow_Trace_V1_Exact_Source'
RENDERER = 'renderer_sp_rend2_x64.dll'
CHANGED = {f'SP/code/rend2/{name}' for name in ('tr_backend.c', 'tr_init.c', 'tr_local.h')}
NEW = 'SP/code/rend2/tr_forest_shadow_trace.inc'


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
    previous = {name: sha for sha, name in (line.split('  ', 1) for line in index.decode().splitlines())}
    assert len(previous) == 1712 and NEW not in previous
    exact = {name: (source / name).read_bytes() for name in previous}
    assert {name for name, sha in previous.items() if digest(exact[name]) != sha} == CHANGED
    exact[NEW] = (source / NEW).read_bytes()
    patch = (HERE / 'renderer.patch').read_bytes()
    exact['integration/forest-shadow-trace/renderer.patch'] = patch
    exact['integration/forest-shadow-trace/README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    exact['SOURCE_SHA256SUMS.txt'] = checksum_index(exact)

    prior_hashes = production['runtime_files_sha256']
    runtime = {name: base[name] for name in prior_hashes}
    assert len(runtime) == 30 and {name: digest(data) for name, data in runtime.items()} == prior_hashes
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    assert b'DW_FOREST_SHADOW_V1' in runtime[RENDERER] and b'dw_forest_shadow' in runtime[RENDERER]
    protected = production['embedded_shader_source_sha256'].keys() | {
        'SP/code/rend2/glsl/shadowmask_fp.glsl', 'SP/code/rend2/glsl/shadowmask_vp.glsl',
    }
    for name in protected:
        shader = exact[name]
        assert digest(shader) == previous[name]
        assert b''.join(line.rstrip() + b'\n' for line in shader.splitlines()) in runtime[RENDERER], name
    inspect_configs(runtime)
    expected = copy.deepcopy(production['binary_and_import_audit'])
    expected[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

    out = Path('dist')
    out.mkdir()
    source_package = out / f'{SOURCE_NAME}.tar.gz'
    write_source_archive(source_package, exact, root=SOURCE_NAME)
    manifest = {
        'status': 'FOREST_SHADOW_DIAGNOSTIC_TEST',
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
        'source_paths_added': [NEW],
        'patch_sha256': digest(patch),
        'source_index_sha256': digest(exact['SOURCE_SHA256SUMS.txt']),
        'exact_source_sha256': digest(source_package.read_bytes()),
        'capture': {'default': 'off', 'map': 'forest', 'file': 'forest-shadow-*.log',
                    'max_seconds': 30, 'gpu_interval_ms': 50, 'network_upload': False},
    }
    files = {**base, **runtime}
    for name in ('PRODUCTION_MANIFEST.json', 'README_RU.md', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        files[f'docs/BASE_MUZZLE_FLASH_V2_{name}'] = files.pop(name)
    files['TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    files['README_RU.md'] = exact['integration/forest-shadow-trace/README_RU.md']
    assert {name for name in files if name.endswith(('.pk3', '.pk4', '.bsp'))} == set(manifest['unchanged_pk3'])
    files['SHA256SUMS.txt'] = checksum_index(files)
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    for name in ('TEST_MANIFEST.json', 'README_RU.md'):
        (out / name).write_bytes(files[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({path.name: path.read_bytes() for path in out.iterdir()}))
    print('Verified one diagnostic DLL replacement, 29 unchanged runtime files, original PK3 and protected shaders.')


if __name__ == '__main__':
    main()
