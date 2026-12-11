"""Package the audited Sun Volumetric renderer over Clean Production Run 48758140919."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_zip

BASE_RUN = 48758140919
BASE_COMMIT = '87782fc32d7d660f07ebbb39e5338ec5560e8b61'
BASE_ZIP = 'cd60eae077fb47cb1d5eff50e4926fd50acfc25a1a65b216b2a960634d86ecec'
BASE_INDEX = 'b8abd1e664aa85cfbdf7f3ebfa2adc5cf50e98e7af18560669e14771bfe82208'
RENDERER = 'renderer_sp_rend2_x64.dll'
NAME = 'DarkWolf_Rend2_SunVol_Cascade_Coverage_Test_Win64'
SCOPE = {
    'SP/code/rend2/glsl/volumetricsun_fp.glsl',
    'SP/code/rend2/tr_backend.c',
    'SP/code/rend2/tr_init.c',
    'SP/code/rend2/tr_local.h',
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

    runtime = {n: data for n, data in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30 and {n: digest(data) for n, data in runtime.items()} == production['runtime_files_sha256']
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
        'base_source_index_sha256': BASE_INDEX,
        'test_run': int(os.environ['GITHUB_RUN_ID']),
        'test_commit': os.environ['GITHUB_SHA'],
        'source_paths_changed': sorted(changed),
        'patch_sha256': digest((HERE / 'renderer.patch').read_bytes()),
        'renderer_sha256': digest(runtime[RENDERER]),
        'binary_and_import_audit': audit,
        'production_runtime_files_unchanged': sorted(runtime.keys() - {RENDERER}),
        'new_default': {'r_dwSunVolCascadeCoverage': 1},
    }
    files = {**base, **runtime}
    files['docs/BASE_SUN_SHADOW_RECEIVER_AA_PRODUCTION_MANIFEST.json'] = files.pop('PRODUCTION_MANIFEST.json')
    files['docs/BASE_SUN_SHADOW_RECEIVER_AA_REPORT_RU.md'] = files.pop('PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md')
    files['docs/BASE_SUN_SHADOW_RECEIVER_AA_README_RU.md'] = files.pop('README_RU.md')
    name = 'SUNVOL_CASCADE_COVERAGE_TEST_MANIFEST.json'
    files[name] = (json.dumps(manifest, indent=2) + '\n').encode()
    files['README_RU.md'] = (HERE / 'README_RU.md').read_bytes()
    assert not any(Path(n).suffix.lower() in {'.pk3', '.pk4', '.bsp', '.ps1', '.tsv', '.log'} for n in files)
    files['SHA256SUMS.txt'] = checksum_index(files)
    out = Path('dist')
    out.mkdir()
    write_zip(out / f'{NAME}.zip', files, root=NAME)
    (out / name).write_bytes(files[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified exact baseline, renderer ABI, ZIP contents and 29 identical runtime files.')


if __name__ == '__main__':
    main()
