"""Replace the launcher and guide in the verified diagnostics package."""
import json
import os
from pathlib import Path
import sys

DOCS = Path(__file__).resolve().parent
sys.path.insert(0, str(DOCS.parent / 'localvol-production'))
from prepare import checksum_index, digest, unpack, write_zip

INPUT = 'DarkWolf_Rend2_Unified_Performance_Test_Win64.zip'
INPUT_SHA256 = '6bd5e6d220cc76201db75401e07141310a1df4831cff7d1ab7091d8b714a57e7'
BINARY_RUN = 48708729178
BINARY_COMMIT = 'ab0b00b2cf75074574ba55acf79cb23488cbaa37'
OUTPUT = 'DarkWolf_Rend2_Unified_Performance_No_Admin_Win64'

source = Path('incoming') / INPUT
assert digest(source.read_bytes()) == INPUT_SHA256
files = unpack(source)
assert files.pop('SHA256SUMS.txt') == checksum_index(files)
manifest = json.loads(files['PERFORMANCE_TEST_MANIFEST.json'])
assert (manifest['test_run'], manifest['test_commit']) == (BINARY_RUN, BINARY_COMMIT)
assert manifest['base_run'] == 48706968991
for name, field in (
    ('renderer_sp_rend2_x64.dll', 'renderer_sha256'),
    ('ioWolfSP_Diagnostics.x64.exe', 'diagnostic_exe_sha256'),
    ('tools/PresentMon-2.6.1-x64.exe', 'presentmon_sha256'),
):
    assert digest(files[name]) == manifest[field]

unchanged_names = set(files) - {'README_RU.md', 'DarkWolf_Performance.ps1', 'PERFORMANCE_TEST_MANIFEST.json'}
unchanged_checksums = {n: digest(files[n]) for n in unchanged_names}
script = (DOCS / 'DarkWolf_Performance.ps1').read_bytes()
for marker in (b'RunAs', b'restart_as_admin', b'WindowsPrincipal'):
    assert marker.lower() not in script.lower()
for marker in (b'presentmon_privilege', b'present_csv_has_samples', b'Compress-Archive',
               b"['DARKWOLF_PERF_GPU'] = '0'"):
    assert marker in script
files['DarkWolf_Performance.ps1'] = script
files['README_RU.md'] = (DOCS / 'README_RU.md').read_bytes()
manifest.update({
    'status': 'UNIFIED_PERFORMANCE_NO_ADMIN_TEST',
    'test_run': int(os.environ['GITHUB_RUN_ID']),
    'test_commit': os.environ['GITHUB_SHA'],
    'diagnostic_binary_run': BINARY_RUN,
    'diagnostic_binary_commit': BINARY_COMMIT,
    'repacked_test_zip_sha256': INPUT_SHA256,
    'presentmon_privilege': 'current_user',
    'etw_required_for_local_capture': False,
})
files['PERFORMANCE_TEST_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
assert {n: digest(files[n]) for n in unchanged_names} == unchanged_checksums
files['SHA256SUMS.txt'] = checksum_index(files)
dist = Path('dist')
dist.mkdir()
out = dist / f'{OUTPUT}.zip'
write_zip(out, files, root=OUTPUT)
(dist / 'SHA256SUMS.txt').write_bytes(checksum_index({out.name: out.read_bytes()}))
print('Verified repack with the same diagnostic and PresentMon binaries and a non-elevating launcher.')
