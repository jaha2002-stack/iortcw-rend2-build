"""Build one diagnostic runtime from the verified Clean Production baseline."""
import copy
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

DOCS = Path(__file__).resolve().parent
sys.path.insert(0, str(DOCS.parent / 'localvol-production'))
from prepare import (BUNDLED_IMPORTS, SYSTEM_IMPORTS, RUNTIME_SUFFIXES,
                     checksum_index, digest, inspect_binaries, inspect_configs, unpack, write_zip)

BASE_RUN = 48706968991
BASE_COMMIT = '3ecc607fe44ce300fd63cf792cbf0ecfe7cd3a21'
BASE_ZIP = '7ecc92d538e15176dd1866c2e0bcd59b9f9b0c0dff2183794363b7808ab820c7'
BASE_INDEX = '6d4af3b56407899742906aae1de8b23a376d3b77f14414ac1d013bf2e1f20796'
PRESENTMON_SHA = '809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a'
PRESENTMON_LICENSE_SHA = '4c949341b1893c8c6ad82f7fb4eedf622cd1fd9c22a9af8f19b2dac19d1947b6'
RENDERER = 'renderer_sp_rend2_x64.dll'
DIAGNOSTIC_EXE = 'ioWolfSP_Diagnostics.x64.exe'
PRESENTMON = 'PresentMon-2.6.1-x64.exe'
ZIP_NAME = 'DarkWolf_Rend2_Unified_Performance_Test_Win64'
CHANGED = {f'SP/code/rend2/{name}' for name in
           ('tr_architecture.inc', 'tr_dw_perf.inc', 'tr_local.h', 'tr_main.c')}

base_zip = Path('incoming/base.zip')
assert digest(base_zip.read_bytes()) == BASE_ZIP
base = unpack(base_zip)
assert base['SHA256SUMS.txt'] == checksum_index({n: d for n, d in base.items() if n != 'SHA256SUMS.txt'})
production = json.loads(base['PRODUCTION_MANIFEST.json'])
assert (production['promotion_run'], production['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
assert production['source_index_sha256'] == BASE_INDEX

source = Path('source')
index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index) == BASE_INDEX
files = {p.relative_to(source).as_posix(): p for p in (source / 'SP').rglob('*')
         if p.is_file() and p.relative_to(source / 'SP').parts[0] != 'build'}
indexed = dict((n, h) for h, n in (line.split('  ', 1) for line in index.decode().splitlines()))
assert files.keys() == indexed.keys()
assert {n for n, h in indexed.items() if digest(files[n].read_bytes()) != h} == CHANGED

runtime = {n: d for n, d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert len(runtime) == 30 and {n: digest(d) for n, d in runtime.items()} == production['runtime_files_sha256']
inspect_configs(runtime)
build = source / 'SP/build/release-mingw32-x86_64'
renderer = (build / RENDERER).read_bytes()
exe = build / 'ioWolfSP.x64.exe'
engine = exe.read_bytes()
assert renderer != runtime[RENDERER]
assert all(marker in renderer for marker in (
    b'frame_start_counter', b'swap_start_counter', b'swap_end_counter', b'display_fullscreen',
    b'performance_frequency', b'world_shadow_build', b'world_shadow_submit', b'world_shadow_drain', b'arch_brush_key',
    b'r_dwPointDirectCapture', b'r_dwWorldDirectCapture', b'r_dwWorldCutoutAA', b'r_dwWaterReflectStable',
    b'r_flareGpuVisibility', b'local_vol', b'gpu_probe', b'cpu_only',
))
assert all(marker in engine for marker in (b'DARKWOLF_PERF_DIR', b'engine.tsv', b'command_exec_ms'))
assert 'faults.bin'.encode('utf-16-le') in engine
offset, = struct.unpack_from('<I', engine, 0x3c)
assert engine[:2] == b'MZ' and engine[offset:offset + 4] == b'PE\0\0'
assert struct.unpack_from('<H', engine, offset + 4) == (0x8664,)
assert struct.unpack_from('<H', engine, offset + 24) == (0x20b,)
imports = {name.lower() for name in re.findall(r'^\s*DLL Name:\s*(\S+)', subprocess.check_output(
    ['objdump', '-p', exe], text=True), re.M)}
assert imports <= SYSTEM_IMPORTS | BUNDLED_IMPORTS, imports
expected = copy.deepcopy(production['binary_and_import_audit'])
expected[RENDERER]['sha256'] = digest(renderer)
runtime[RENDERER] = renderer
with TemporaryDirectory() as temp:
    inspect_binaries(Path(temp), runtime, {'architecture_and_imports': expected})

presentmon = (Path('incoming') / PRESENTMON).read_bytes()
license_data = Path('incoming/PresentMon_LICENSE.txt').read_bytes()
assert digest(presentmon) == PRESENTMON_SHA and digest(license_data) == PRESENTMON_LICENSE_SHA
launcher = (DOCS / 'DarkWolf_Performance.ps1').read_bytes()
for name, value in production['production_launcher_renderer_settings'].items():
    assert f'+set {name} {value}'.encode() in launcher
assert b"['DARKWOLF_PERF_GPU'] = '0'" in launcher and b'--process_id' in launcher and b'--qpc_time' in launcher

for name in ('PRODUCTION_MANIFEST.json', 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md', 'README_RU.md'):
    base[f'docs/BASE_{name}'] = base.pop(name)
for name in (n for n in runtime if n.endswith('.bat')):
    del base[name]
base.update({n: d for n, d in runtime.items() if not n.endswith('.bat')})
base[DIAGNOSTIC_EXE] = engine
base[f'tools/{PRESENTMON}'] = presentmon
base['tools/PresentMon_LICENSE.txt'] = license_data
for name in ('README_RU.md', 'DarkWolf_Performance.ps1', 'Run_DarkWolf_Performance.bat'):
    base[name] = (DOCS / name).read_bytes()
assert [name for name in base if name.endswith('.bat')] == ['Run_DarkWolf_Performance.bat']
assert not any(Path(name).suffix.lower() in {'.pk3', '.pk4', '.bsp', '.log', '.tsv'} for name in base)
base['PERFORMANCE_TEST_MANIFEST.json'] = (json.dumps({
    'status': 'UNIFIED_PERFORMANCE_TEST',
    'base_run': BASE_RUN,
    'base_commit': BASE_COMMIT,
    'base_zip_sha256': BASE_ZIP,
    'base_source_index_sha256': BASE_INDEX,
    'test_run': int(os.environ['GITHUB_RUN_ID']),
    'test_commit': os.environ['GITHUB_SHA'],
    'source_paths_changed': sorted(CHANGED),
    'patch_sha256': digest((DOCS / 'renderer.patch').read_bytes()),
    'production_renderer_settings': production['production_launcher_renderer_settings'],
    'renderer_gpu_timestamp_profile': False,
    'renderer_sha256': digest(renderer),
    'diagnostic_exe_sha256': digest(engine),
    'presentmon_version': '2.6.1',
    'presentmon_sha256': PRESENTMON_SHA,
}, indent=2) + '\n').encode()
base.pop('SHA256SUMS.txt')
base['SHA256SUMS.txt'] = checksum_index(base)
out = Path('dist')
out.mkdir()
zip_path = out / f'{ZIP_NAME}.zip'
write_zip(zip_path, base, root=ZIP_NAME)
(out / 'SHA256SUMS.txt').write_bytes(checksum_index({zip_path.name: zip_path.read_bytes()}))
print('Verified the Production hashes, four diagnostic-only source files, PresentMon, and the single launch ZIP.')
