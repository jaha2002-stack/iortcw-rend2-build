"""Production overlay after f061.py; retain the accepted renderer except two literals."""
import json, os, re, subprocess, sys, tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
import package as p
from forest_pk3 import verified, check_zip
from prepare import digest, checksum_index, inspect_configs, inspect_binaries, unpack, write_source_archive, write_zip

settings = {'r_dwFluidFire': 2, 'r_dwFlameStream': 1, 'r_dwHeatHaze': 1, 'r_dwFluidFireDebug': 0}
root = Path('source')
init = root / 'SP/code/rend2/tr_init.c'
patch = p.HERE / 'renderer.patch'
report = 'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md'
name = 'DarkWolf_Rend2_Fluid_Fire_F06.1_Clean_Production'


def defaults():
    original = init.read_bytes()
    text = original.decode()
    for key, value in settings.items():
        pattern = rf'(ri\.Cvar_Get\(\s*"{key}"\s*,\s*")(\d+)(")'
        match, = list(re.finditer(pattern, text))
        assert int(match[2]) == int(key == 'r_dwFlameStream')
        text = text[:match.start(2)] + str(value) + text[match.end(2):]
        assert re.search(pattern, text)[2] == str(value)
    assert sum(a != b for a,b in zip(original,text.encode())) == 2 and len(original)==len(text.encode())
    init.write_bytes(text.encode())
    patch.write_bytes(subprocess.check_output(['git','-C','source','diff','--no-ext-diff','--','SP/code/rend2']))
    print('PASS only two factory literals changed vs F06.1:', settings)


def package():
    base = unpack(Path('incoming/base.zip'))
    assert base.pop('SHA256SUMS.txt') == checksum_index(base)
    prior = json.loads(base['PRODUCTION_MANIFEST.json'])
    assert prior['promotion_run']==p.BASE_RUN and prior['promotion_commit']==p.BASE_COMMIT
    index = (root/'SOURCE_SHA256SUMS.txt').read_bytes()
    assert digest(index)==prior['source_index_sha256']==p.BASE_INDEX
    old = {n:h for h,n in (s.split('  ',1) for s in index.decode().splitlines())}
    exact = {n:(root/n).read_bytes() for n in old}
    assert len(old)==1726 and {n for n in old if digest(exact[n])!=old[n]}==p.CHANGED
    notes = (p.HERE/'PRODUCTION_RU.md').read_bytes()
    exact['integration/fluid-fire/renderer.patch'] = patch.read_bytes()
    exact['integration/fluid-fire/PRODUCTION_RU.md'] = notes
    exact['SOURCE_SHA256SUMS.txt'] = checksum_index(exact)
    hashes = prior['runtime_files_sha256']
    runtime = {n:base[n] for n in hashes}
    assert len(runtime)==32 and {n:digest(b) for n,b in runtime.items()}==hashes
    dll = p.RENDERER
    runtime[dll] = (root/'SP/build/release-mingw32-x86_64'/dll).read_bytes()
    assert {n for n in runtime if runtime[n]!=base[n]}=={dll}
    for key in [*settings,'r_dwForestShadowFixedFootprint']:
        assert key.encode() in runtime[dll]
    for shader in ('generic_fp','generic_vp','shadowmask_fp','shadowmask_vp','volumetricsun_fp','norwayfog_fp'):
        data = exact[f'SP/code/rend2/glsl/{shader}.glsl']
        assert b''.join(line.rstrip()+b'\n' for line in data.splitlines()) in runtime[dll]
    inspect_configs({n:b for n,b in runtime.items() if not n.startswith('Main/DW_FOREST_SHADOW_FIX_')})
    for n,b in runtime.items():
        if n.lower().endswith(('.cfg','.bat','.cmd','.ini')):
            assert not any(k.lower().encode() in b.lower() for k in settings), n
    expected = prior['binary_and_import_audit']
    expected[dll]['sha256'] = digest(runtime[dll])
    with TemporaryDirectory() as tmp:
        audit = inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
    assets = verified(base, prior)
    assert assets.keys().isdisjoint(runtime)
    pk3 = {n:digest(b) for n,b in assets.items()}
    out = Path('dist'); out.mkdir()
    src = name+'_Exact_Source'
    archive = out/(src+'.tar.gz')
    write_source_archive(archive,exact,root=src)
    with tarfile.open(archive) as tar:
        assert len(tar.getmembers())==len(exact)
        for n,b in exact.items():
            assert tar.extractfile(src+'/'+n).read()==b
    manifest = dict(status='CLEAN_PRODUCTION',production_tag=os.environ['TAG'],promotion_commit=os.environ['GITHUB_SHA'],promotion_run=int(os.environ['GITHUB_RUN_ID']),tested_build_run=51272000084,tested_build_commit=os.environ['ACCEPTED'],base_run=p.BASE_RUN,base_commit=p.BASE_COMMIT,base_zip_sha256=p.BASE_ZIP,runtime_recompiled=True,changed_runtime_files=[dll],runtime_files_sha256={n:digest(b) for n,b in runtime.items()},binary_and_import_audit=audit,unchanged_pk3=pk3,new_defaults=settings,source_paths_changed=sorted(p.CHANGED),patch_sha256=digest(patch.read_bytes()),source_index_sha256=digest(exact['SOURCE_SHA256SUMS.txt']),exact_source_sha256=digest(archive.read_bytes()),exact_source_asset=archive.name)
    files = {**runtime, **assets}
    files['README_RU.md'] = files[report] = notes
    files['PRODUCTION_MANIFEST.json'] = (json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
    files['SHA256SUMS.txt'] = checksum_index(files)
    target = out/(name+'_Win64.zip')
    write_zip(target,files,root=target.stem)
    check_zip(target,target.stem,assets)
    assert unpack(target)==files
    for n in (report,'PRODUCTION_MANIFEST.json'):
        (out/n).write_bytes(files[n])
    (out/'SHA256SUMS.txt').write_bytes(checksum_index({f.name:f.read_bytes() for f in out.iterdir()}))
    print('PASS Win64 imports, embedded shaders, 31 unchanged runtime files, no config overrides, clean ZIP, Exact Source, PK3:',pk3)


if __name__=='__main__':
    {'defaults':defaults,'package':package}[sys.argv[1]]()
