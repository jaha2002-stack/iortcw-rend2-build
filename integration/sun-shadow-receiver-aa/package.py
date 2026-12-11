"""Package the per-receiver shadow test over the published Sun Shadow Edge AA runtime."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_zip

BASE_RUN = 48745798914
BASE_COMMIT = 'e6b38d1ea932f75ac80e96e43f75ff15ce95d5e9'
BASE_ZIP = 'd5dbbaa89f584c18cc24fb1ae12ab390429bb3c9cc3515ef19f8b37d39e6067b'
RENDERER = 'renderer_sp_rend2_x64.dll'
NAME = 'DarkWolf_Rend2_Sun_Shadow_Receiver_AA_Test_Win64'
SCOPE = {
    'SP/code/rend2/glsl/lightall_fp.glsl',
    'SP/code/rend2/glsl/shadowmask_fp.glsl',
    'SP/code/rend2/tr_backend.c',
    'SP/code/rend2/tr_fbo.c',
    'SP/code/rend2/tr_glsl.c',
    'SP/code/rend2/tr_init.c',
    'SP/code/rend2/tr_local.h',
    'SP/code/rend2/tr_shade.c',
}


def main():
    path = Path('incoming/base.zip')
    assert digest(path.read_bytes()) == BASE_ZIP
    base = unpack(path)
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    manifest_name = 'SUN_SHADOW_EDGE_AA_TEST_MANIFEST.json'
    previous = json.loads(base[manifest_name])
    assert (previous['test_run'], previous['test_commit']) == (BASE_RUN, BASE_COMMIT)
    assert previous['production_run'] == 48706968991
    assert (previous['base_run'], previous['base_commit']) == (48722097975, '28b2341c6d6f836683792e554ea7008221c9f6cc')
    assert previous['patch_sha256'] == digest((HERE.parent / 'sun-shadow-edge-aa/renderer.patch').read_bytes())

    source = Path('source')
    index = Path('incoming/pre-shadow.sha256').read_bytes()
    entries = (line.split('  ', 1) for line in index.decode().splitlines())
    changed = {name for expected, name in entries if digest((source / name).read_bytes()) != expected}
    assert changed == SCOPE, changed

    runtime = {n: data for n, data in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert digest(runtime[RENDERER]) == previous['renderer_sha256']
    production = json.loads(base['docs/BASE_FRAME_PACING_INTERIM_PRODUCTION_MANIFEST.json'])
    hashes = {n: digest(data) for n, data in runtime.items() if n != RENDERER}
    assert hashes == {n: h for n, h in production['runtime_files_sha256'].items() if n != RENDERER}
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {n for n, data in runtime.items() if data != base[n]} == {RENDERER}
    inspect_configs(runtime)
    binaries = copy.deepcopy(previous['binary_and_import_audit'])
    binaries[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': binaries})

    manifest = {
        'status': 'WIN64_TEST_PRERELEASE',
        'base_run': BASE_RUN,
        'base_commit': BASE_COMMIT,
        'base_zip_sha256': BASE_ZIP,
        'base_source_index_sha256': digest(index),
        'production_run': previous['production_run'],
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'source_paths_changed': sorted(changed),
        'patch_sha256': digest((HERE / 'renderer.patch').read_bytes()),
        'renderer_sha256': digest(runtime[RENDERER]),
        'binary_and_import_audit': audit,
        'production_runtime_files_unchanged': sorted(hashes),
        'new_default': {'r_dwSunShadowReceiverAA': 1},
    }
    files = {**base, **runtime}
    files[f'docs/{manifest_name}'] = files.pop(manifest_name)
    files['docs/BASE_SUN_SHADOW_EDGE_AA_README_RU.md'] = files.pop('README_RU.md')
    new_manifest = 'SUN_SHADOW_RECEIVER_AA_TEST_MANIFEST.json'
    files[new_manifest] = (json.dumps(manifest, indent=2) + '\n').encode()
    files['README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    assert not any(Path(n).suffix.lower() in {'.pk3', '.pk4', '.bsp', '.ps1', '.tsv', '.log'} for n in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    out = Path('dist')
    out.mkdir()
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    (out / new_manifest).write_bytes(files[new_manifest])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified renderer ABI and sources, 29 identical runtime files and ZIP contents.')


if __name__ == '__main__':
    main()
