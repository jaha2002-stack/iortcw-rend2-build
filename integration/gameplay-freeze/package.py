"""Build the performance test ZIP using the verified Production runtime."""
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

BASE_RUN = 48264320995
BASE_COMMIT = '8b5228385edb8ceec4be75baec522c1c3d695ccb'
BASE_ZIP = '01d1a4395741a69c8d47536a934fec96200a06451e23cdb11536d0b43f3a3a05'
BASE_INDEX = '80e305d679bbc497b01010c543cd116b216fbf2516d7443787726a33722fdad4'
RENDERER = 'renderer_sp_rend2_x64.dll'
DIAGNOSTIC_EXE = 'ioWolfSP_Diagnostics.x64.exe'
CHANGED = {f'SP/code/rend2/{name}' for name in (
    'qgl.h', 'tr_backend.c', 'tr_dw_perf.inc', 'tr_extensions.c', 'tr_init.c',
    'tr_local.h', 'tr_postprocess.c', 'tr_flares.c', 'tr_gpu_flare.inc',
    'tr_gpu_flare_batch.inc', 'tr_vbo.c', 'tr_cmds.c', 'tr_dsa.c', 'tr_dsa.h', 'tr_fbo.c', 'tr_main.c',
)}
ZIP_NAME = 'DarkWolf_Rend2_Point_Shadow_Direct_Test_Win64'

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
    b'DARKWOLF_PERF_SHADOW_POOL', b'point_shadow_pool', b'front_glass', b'draw_water', b'fixture_bsp_hash',
    b'r_dwSunRaysGpuQuery', b'sun_query_poll', b'sun_gpu_pending_views', b'world_color',
    b'flare_gl_error_query', b'flare_gl_state_reads', b'flare_tess_orphan', b'flare_gl_end_check', b'flare_timestamp_poll', b'flare_cached_state_batches', b'flare_copy_bindings', b'r_dwFlareFrameErrors',
    b'r_dwWorldDirectCapture', b'world_shadow_attach', b'world_shadow_copied_faces',
    b'r_dwPointDirectCapture', b'point_shadow_direct_faces', b'swap_resolve', b'postfx_store',
    b'r_dwWorldCutoutAA', b'r_dwGlassPlanes', b'r_dwWaterReflectStable', b'r_flareGpuVisibility',
))
assert all(marker in engine for marker in (b'DARKWOLF_PERF_DIR', b'engine.tsv', b'command_exec_ms'))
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

results = dict(base)
results['docs/BASE_PERFORMANCE_INTERIM_PRODUCTION_MANIFEST.json'] = results.pop('PRODUCTION_MANIFEST.json')
results['docs/BASE_PERFORMANCE_INTERIM_PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'] = results.pop(
    'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md')
results['docs/BASE_PERFORMANCE_INTERIM_README_RU.md'] = results.pop('README_RU.md')
results.update(runtime)
results[DIAGNOSTIC_EXE] = engine
for name in ('README_RU.md', 'DarkWolf_Freeze.ps1',
             'RUN_DARKWOLF_POINT_SHADOW_DIRECT.bat', 'RUN_DARKWOLF_POINT_SHADOW_CONTROL.bat',):
    results[name] = (DOCS / name).read_bytes()
results['PERFORMANCE_TEST_MANIFEST.json'] = (json.dumps({
    'status': 'POINT_SHADOW_DIRECT_TEST',
    'base_run': BASE_RUN,
    'base_commit': BASE_COMMIT,
    'base_runtime_zip_sha256': BASE_ZIP,
    'base_source_index_sha256': BASE_INDEX,
    'test_run': int(os.environ['GITHUB_RUN_ID']),
    'test_commit': os.environ['GITHUB_SHA'],
    'previous_test_run': 48468339556,
    'gpu_timestamp_profiling': False,
    'diagnostic_settings': {'r_dwSunRaysGpuQuery': 1, 'r_flareGpuVisibility': 2, 'r_dwFlareFrameErrors': 4, 'r_dwWorldDirectCapture': 1},
    'r_dwPointDirectCapture_modes': {'control': 0, 'direct': 1},
    'patch_sha256': digest((DOCS / 'renderer.patch').read_bytes()),
    'source_paths_changed': sorted(CHANGED),
    'replaced_runtime_file': RENDERER,
    'added_diagnostic_executable': DIAGNOSTIC_EXE,
    'renderer_sha256': digest(renderer),
    'diagnostic_exe_sha256': digest(engine),
    'production_runtime_files_unchanged': sorted(n for n in runtime if n != RENDERER),
}, indent=2) + '\n').encode()
results.pop('SHA256SUMS.txt')
results['SHA256SUMS.txt'] = checksum_index(results)
out = Path('dist')
out.mkdir()
zip_path = out / f'{ZIP_NAME}.zip'
write_zip(zip_path, results, root=ZIP_NAME)
assert unpack(zip_path) == results
(out / 'SHA256SUMS.txt').write_bytes(checksum_index({zip_path.name: zip_path.read_bytes()}))
print('Verified 29 original runtime files, all unchanged GLSL files, two x64 PE modules and the complete ZIP.')
