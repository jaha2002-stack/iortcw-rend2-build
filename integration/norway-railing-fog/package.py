"""Replace only the Rend2 DLL in the verified Win64 Clean Production ZIP."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_zip

BASE_RUN = 48931786141
BASE_COMMIT = '8c859c310e601d3897fe3bfa6fb5b17e463a95f1'
BASE_ZIP = 'd48c8d55260e06f89f06d37cbe7b4c201798c455ce91bbc5694e7b7f192ac67a'
BASE_INDEX = '60f639922256611d898eafd6fd69daf03c56608d1c62db85d54319cd62d04935'
RENDERER = 'renderer_sp_rend2_x64.dll'
NAME = 'DarkWolf_Rend2_Norway_Railing_Fog_Test_Win64'
MANIFEST = 'NORWAY_RAILING_FOG_TEST_MANIFEST.json'
SCOPE = {
    'SP/code/rend2/glsl/generic_fp.glsl',
    'SP/code/rend2/glsl/generic_vp.glsl',
    'SP/code/rend2/tr_init.c',
    'SP/code/rend2/tr_local.h',
    'SP/code/rend2/tr_shade.c',
}


def main():
    path = Path('incoming/base.zip')
    assert digest(path.read_bytes()) == BASE_ZIP
    base = unpack(path)
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    production = json.loads(base['PRODUCTION_MANIFEST.json'])
    assert (production['promotion_run'], production['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    source = Path('source')
    index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(index) == production['source_index_sha256'] == BASE_INDEX
    entries = (line.split('  ', 1) for line in index.decode().splitlines())
    changed = {name for expected, name in entries if digest((source / name).read_bytes()) != expected}
    assert changed == SCOPE, changed

    runtime = {name: data for name, data in base.items() if Path(name).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30
    assert {name: digest(data) for name, data in runtime.items()} == production['runtime_files_sha256']
    runtime[RENDERER] = (source / 'SP/build/release-mingw32-x86_64' / RENDERER).read_bytes()
    assert {name for name, data in runtime.items() if data != base[name]} == {RENDERER}
    assert b'r_dwNorwayRailingFogFix' in runtime[RENDERER]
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
        'base_source_index_sha256': BASE_INDEX,
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'source_paths_changed': sorted(changed),
        'patch_sha256': digest((HERE / 'renderer.patch').read_bytes()),
        'renderer_sha256': digest(runtime[RENDERER]),
        'binary_and_import_audit': audit,
        'production_runtime_files_unchanged': sorted(runtime.keys() - {RENDERER}),
        'material_scope': {'map': 'norway', 'shader': 'textures/alpha/chateau_c08'},
        'new_default': {'r_dwNorwayRailingFogFix': 1},
    }
    files = {**base, **runtime}
    for name in ('PRODUCTION_MANIFEST.json', 'README_RU.md', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'):
        files[f'docs/BASE_SUNVOL_TRANSITION_{name}'] = files.pop(name)
    files[MANIFEST] = (json.dumps(manifest, indent=2) + '\n').encode()
    files['README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    assert not any(Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp', '.ps1', '.tsv', '.log'} for name in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    out = Path('dist')
    out.mkdir()
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    (out / MANIFEST).write_bytes(files[MANIFEST])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified exact Clean Production baseline, renderer ABI and 29 byte-identical runtime files.')


if __name__ == '__main__':
    main()
