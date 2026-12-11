"""Replace the renderer in the verified Run 48706968991 Win64 package."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_zip

BASE_RUN = 48706968991
BASE_COMMIT = '3ecc607fe44ce300fd63cf792cbf0ecfe7cd3a21'
BASE_ZIP = '7ecc92d538e15176dd1866c2e0bcd59b9f9b0c0dff2183794363b7808ab820c7'
BASE_SOURCE_INDEX = '6d4af3b56407899742906aae1de8b23a376d3b77f14414ac1d013bf2e1f20796'
RENDERER = 'renderer_sp_rend2_x64.dll'
NAME = 'DarkWolf_Rend2_Final_Edge_AA_Test_Win64'
SCOPE = {
    'SP/code/rend2/glsl/dwfinal_fp.glsl',
    'SP/code/rend2/tr_backend.c',
    'SP/code/rend2/tr_glsl.c',
    'SP/code/rend2/tr_image.c',
    'SP/code/rend2/tr_init.c',
    'SP/code/rend2/tr_local.h',
}


def main():
    path = Path('incoming/base.zip')
    assert digest(path.read_bytes()) == BASE_ZIP
    base = unpack(path)
    index = base.pop('SHA256SUMS.txt')
    assert index == checksum_index(base)
    production = json.loads(base['PRODUCTION_MANIFEST.json'])
    assert (production['promotion_run'], production['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    source = Path('source')
    original_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(original_index) == production['source_index_sha256'] == BASE_SOURCE_INDEX
    entries = (line.split('  ', 1) for line in original_index.decode().splitlines())
    changed = {name for expected, name in entries if digest((source / name).read_bytes()) != expected}
    assert changed == SCOPE, changed

    runtime = {n: data for n, data in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert {n: digest(data) for n, data in runtime.items()} == production['runtime_files_sha256']
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {n for n, data in runtime.items() if data != base[n]} == {RENDERER}
    inspect_configs(runtime)
    binaries = copy.deepcopy(production['binary_and_import_audit'])
    binaries[RENDERER]['sha256'] = digest(runtime[RENDERER])
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': binaries})

    manifest = {
        'status': 'WIN64_TEST_PRERELEASE',
        'base_run': BASE_RUN,
        'base_commit': BASE_COMMIT,
        'base_zip_sha256': BASE_ZIP,
        'base_source_index_sha256': BASE_SOURCE_INDEX,
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'source_paths_changed': sorted(changed),
        'patch_sha256': digest((HERE / 'renderer.patch').read_bytes()),
        'renderer_sha256': digest(runtime[RENDERER]),
        'binary_and_import_audit': audit,
        'production_runtime_files_unchanged': sorted(runtime.keys() - {RENDERER}),
        'new_default': {'r_dwFinalEdgeAA': 1},
    }
    files = {**base, **runtime}
    files['docs/BASE_FRAME_PACING_INTERIM_PRODUCTION_MANIFEST.json'] = files.pop('PRODUCTION_MANIFEST.json')
    files['docs/BASE_FRAME_PACING_README_RU.md'] = files.pop('README_RU.md')
    files['FINAL_EDGE_AA_TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    files['README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    assert not any(Path(n).suffix.lower() in {'.pk3', '.pk4', '.bsp', '.ps1', '.tsv', '.log'} for n in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    out = Path('dist')
    out.mkdir()
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    (out / 'FINAL_EDGE_AA_TEST_MANIFEST.json').write_bytes(files['FINAL_EDGE_AA_TEST_MANIFEST.json'])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified Win64 renderer ABI, ZIP contents, source scope and 29 identical runtime files.')


if __name__ == '__main__':
    main()
