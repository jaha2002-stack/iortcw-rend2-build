"""Promote the accepted Assault renderer and reconstruct its audited source."""
import copy
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'localvol-production'))
from prepare import (RUNTIME_SUFFIXES, checksum_index, digest, inspect_binaries,
                     inspect_configs, unpack, write_source_archive, write_zip)

BASE_RUN = 48706968991
BASE_COMMIT = '3ecc607fe44ce300fd63cf792cbf0ecfe7cd3a21'
BASE_TAG = 'darkwolf-frame-pacing-interim-clean-production-20261211'
BASE_ZIP = '7ecc92d538e15176dd1866c2e0bcd59b9f9b0c0dff2183794363b7808ab820c7'
BASE_INDEX = '6d4af3b56407899742906aae1de8b23a376d3b77f14414ac1d013bf2e1f20796'
EDGE_RUN = 48745798914
EDGE_COMMIT = 'e6b38d1ea932f75ac80e96e43f75ff15ce95d5e9'
EDGE_ZIP = 'd5dbbaa89f584c18cc24fb1ae12ab390429bb3c9cc3515ef19f8b37d39e6067b'
EDGE_INDEX = 'a4e4d5644f7f3067134f93977727a8e07e0ff22c191619238d586f4db9ddfe30'
TEST_RUN = 48749724324
TEST_COMMIT = 'b1d48f0c3dd43036829e705bbf32a74c26f1ddaa'
TEST_TAG = 'dw-sun-shadow-receiver-aa-test-20261211'
TEST_ZIP = '3bb677abbfc4e135e5dee741b825435929b45af4ad47b025d0646872fbc6c604'
RENDERER_SHA = '0208c1bf6f261239cafe11f34df550671a349d113c5b77dd3d1fb62dd1ed5fac'
PATCHES = {
    'final-edge-aa': '6010bf57949df80dc00130082120238140a25da645c7df130ed993f2beb38f3d',
    'sun-shadow-edge-aa': 'b6a8f45374da8bfbe3c031dafada57379720e73cce16384ba7cc9955901299c4',
    'sun-shadow-receiver-aa': '72129d270ddf5ba5721fc689682b27072fd7ac8b9991abec7662c088ee2d55eb',
}
TAG = 'darkwolf-sun-shadow-receiver-aa-clean-production-20261211'
RENDERER = 'renderer_sp_rend2_x64.dll'
ZIP_ROOT = 'DarkWolf_Rend2_Sun_Shadow_Receiver_AA_Clean_Production_Win64'
SOURCE_ROOT = 'DarkWolf_Rend2_Sun_Shadow_Receiver_AA_Exact_Source'
TEST_MANIFEST = 'SUN_SHADOW_RECEIVER_AA_TEST_MANIFEST.json'
REPORT = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
DEFAULTS = {'r_dwFinalEdgeAA': 1, 'r_dwSunShadowEdgeAA': 1, 'r_dwSunShadowReceiverAA': 1}
SOURCE_PATHS = {
    'SP/code/rend2/glsl/dwfinal_fp.glsl',
    'SP/code/rend2/glsl/lightall_fp.glsl',
    'SP/code/rend2/glsl/shadowmask_fp.glsl',
    'SP/code/rend2/tr_backend.c',
    'SP/code/rend2/tr_fbo.c',
    'SP/code/rend2/tr_fbo.h',
    'SP/code/rend2/tr_glsl.c',
    'SP/code/rend2/tr_image.c',
    'SP/code/rend2/tr_init.c',
    'SP/code/rend2/tr_local.h',
    'SP/code/rend2/tr_shade.c',
}


def verified_zip(path, expected_hash):
    assert digest(path.read_bytes()) == expected_hash
    entries = unpack(path)
    assert entries.pop('SHA256SUMS.txt') == checksum_index(entries)
    return entries


def source_hashes(index):
    return {name: sha for sha, name in (line.split('  ', 1) for line in index.decode().splitlines())}


def main():
    base = verified_zip(Path('incoming/base.zip'), BASE_ZIP)
    test = verified_zip(Path('incoming/test.zip'), TEST_ZIP)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    tested = json.loads(test[TEST_MANIFEST])
    edge = json.loads(test['docs/SUN_SHADOW_EDGE_AA_TEST_MANIFEST.json'])
    final = json.loads(test['docs/FINAL_EDGE_AA_TEST_MANIFEST.json'])
    assert (prior['promotion_run'], prior['promotion_commit']) == (BASE_RUN, BASE_COMMIT)
    assert prior['source_index_sha256'] == BASE_INDEX
    assert test['docs/BASE_FRAME_PACING_INTERIM_PRODUCTION_MANIFEST.json'] == base['PRODUCTION_MANIFEST.json']
    assert (tested['test_run'], tested['test_commit']) == (TEST_RUN, TEST_COMMIT)
    assert (tested['production_run'], tested['base_run'], tested['base_commit']) == (BASE_RUN, EDGE_RUN, EDGE_COMMIT)
    assert (tested['base_zip_sha256'], tested['base_source_index_sha256']) == (EDGE_ZIP, EDGE_INDEX)
    assert (edge['test_run'], edge['test_commit']) == (EDGE_RUN, EDGE_COMMIT)
    assert (final['test_run'], final['base_run'], final['base_zip_sha256']) == (48722097975, BASE_RUN, BASE_ZIP)
    assert (final['patch_sha256'], edge['patch_sha256'], tested['patch_sha256']) == tuple(PATCHES.values())
    assert {**final['new_default'], **edge['new_default'], **tested['new_default']} == DEFAULTS

    base_runtime = {n: b for n, b in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    runtime = {n: b for n, b in test.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
    assert len(runtime) == 30 and runtime.keys() == base_runtime.keys()
    assert {n: digest(b) for n, b in base_runtime.items()} == prior['runtime_files_sha256']
    assert {n for n in runtime if runtime[n] != base_runtime[n]} == {RENDERER}
    assert runtime.keys() - {RENDERER} == set(tested['production_runtime_files_unchanged'])
    assert digest(runtime[RENDERER]) == tested['renderer_sha256'] == RENDERER_SHA
    inspect_configs(runtime)
    with TemporaryDirectory() as temp:
        audit = inspect_binaries(Path(temp), runtime, {'architecture_and_imports': tested['binary_and_import_audit']})

    source = Path('source')
    baseline_index = (source / 'SOURCE_SHA256SUMS.txt').read_bytes()
    edge_index = Path('incoming/pre-receiver.sha256').read_bytes()
    assert (digest(baseline_index), digest(edge_index)) == (BASE_INDEX, EDGE_INDEX)
    original, previous = source_hashes(baseline_index), source_hashes(edge_index)
    sources = {p.relative_to(source).as_posix(): p.read_bytes()
               for p in (source / 'SP').rglob('*') if p.is_file()}
    hashes = {n: digest(b) for n, b in sources.items()}
    assert hashes.keys() == original.keys() == previous.keys()
    assert {n for n, sha in hashes.items() if sha != original[n]} == SOURCE_PATHS
    assert {n for n, sha in hashes.items() if sha != previous[n]} == set(tested['source_paths_changed'])
    assert all(hashes[n] == sha for n, sha in prior['embedded_shader_source_sha256'].items())
    assert all(hashes[n] == sha for n, sha in prior['water_shader_source_sha256'].items())
    extras = {p.relative_to(source).as_posix(): p.read_bytes()
              for p in (source / 'integration').rglob('*') if p.is_file()}
    for directory, expected in PATCHES.items():
        relative = f'integration/{directory}/renderer.patch'
        patch = (HERE.parent.parent / relative).read_bytes()
        assert digest(patch) == expected
        extras[relative] = patch

    source_index = checksum_index(sources)
    out = Path('dist')
    out.mkdir()
    source_archive = out / f'{SOURCE_ROOT}.tar.gz'
    write_source_archive(source_archive, {
        **sources, **extras, 'SOURCE_SHA256SUMS.txt': source_index,
        'README_SOURCE_RU.md': (
            '# Точный исходник рендерера Clean Production\n\n'
            f'Рендерер собран в Run {TEST_RUN}, коммит {TEST_COMMIT}.\n'
            f'Пакет выпуска использует проверенный DLL из этого запуска. База исходника — Run {BASE_RUN}.\n'
            'Каталог integration содержит историю применённых патчей. Дерево SP уже включает эти правки.\n'
        ).encode(),
    }, root=SOURCE_ROOT)
    source_sha = digest(source_archive.read_bytes())

    manifest = copy.deepcopy(prior)
    previous_performance = manifest.pop('performance')
    manifest.update({
        'status': 'SUN_SHADOW_RECEIVER_AA_CLEAN_PRODUCTION',
        'development_status': 'EXACT_ACCEPTED_RUNTIME_PROMOTION',
        'production_tag': TAG,
        'promotion_run': int(os.environ['GITHUB_RUN_ID']),
        'promotion_commit': os.environ['GITHUB_SHA'],
        'previous_production_run': BASE_RUN,
        'previous_production_tag': BASE_TAG,
        'tested_build_run': TEST_RUN,
        'tested_build_commit': TEST_COMMIT,
        'tested_zip_sha256': TEST_ZIP,
        'accepted_test_tag': TEST_TAG,
        'owner_acceptance': 'In Assault the owner confirmed that stairs on the concrete edge disappeared during camera movement and that the gate shadows were preserved.',
        'accepted_rendering_fixes': [
            'Directional final edge AA for remaining scene-edge aliasing.',
            'Bilinear depth comparison for the direct sunlight mask.',
            'Per-receiver selection of direct sunlight visibility across MSAA depth discontinuities.',
        ],
        'enabled_renderer_defaults': DEFAULTS,
        'renderer_byte_identical_to_test': True,
        'runtime_files_byte_identical_to_accepted_test': True,
        'runtime_recompiled': False,
        'runtime_files_sha256': {n: digest(b) for n, b in runtime.items()},
        'binary_and_import_audit': audit,
        'changed_runtime_files_vs_previous_production': [RENDERER],
        'changed_source_paths_vs_previous_production': sorted(SOURCE_PATHS),
        'renderer_patch_sha256': PATCHES,
        'source_index_sha256': digest(source_index),
        'exact_renderer_source_asset': source_archive.name,
        'exact_renderer_source_sha256': source_sha,
        'exact_source_archive_sha256': source_sha,
        'prior_production_performance': {'run': BASE_RUN, **previous_performance},
        'new_windows_performance_measurements': False,
        'known_limitations': [*prior['known_limitations'],
                              'Per-receiver mask uses MSAA depth when available and the stock mask with shadow blur.'],
    })
    report = (HERE / 'README_RU.md').read_bytes()
    clean = {**base, **runtime}
    clean['docs/BASE_FRAME_PACING_INTERIM_PRODUCTION_MANIFEST.json'] = clean.pop('PRODUCTION_MANIFEST.json')
    clean['docs/BASE_FRAME_PACING_INTERIM_FINALIZATION_REPORT_RU.md'] = clean.pop(REPORT)
    for path in ('docs/FINAL_EDGE_AA_TEST_MANIFEST.json', 'docs/SUN_SHADOW_EDGE_AA_TEST_MANIFEST.json'):
        clean[path] = test[path]
    clean[f'docs/{TEST_MANIFEST}'] = test[TEST_MANIFEST]
    clean['README_RU.md'] = report
    clean[REPORT] = report
    clean['CHANGELOG_RU.md'] = report + b'\n\n' + base['CHANGELOG_RU.md']
    clean['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    clean['SHA256SUMS.txt'] = checksum_index(clean)
    assert {n for n in clean if Path(n).suffix.lower() in RUNTIME_SUFFIXES} == runtime.keys()
    assert not any(Path(n).suffix.lower() in {'.ps1', '.pk3', '.pk4', '.bsp', '.tsv', '.log'} for n in clean)
    write_zip(out / f'{ZIP_ROOT}.zip', clean, root=ZIP_ROOT)
    for name in ('PRODUCTION_MANIFEST.json', REPORT):
        (out / name).write_bytes(clean[name])
    (out / 'SHA256SUMS.txt').write_bytes(checksum_index({p.name: p.read_bytes() for p in out.iterdir()}))
    print('Verified 30 byte-identical runtime files from the accepted build, exact source, and clean ZIP.')


if __name__ == '__main__':
    main()
