import json, os, sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES,VOLUMETRIC_SHADERS
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['promotion_run']==46628727827 and m['promotion_commit']=='6623a647b9bbdca2fb0efbf5b14529aa30f16098'
index=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in index.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
allowed={'SP/Makefile','SP/code/rend2/tr_local.h','SP/code/rend2/tr_init.c','SP/code/rend2/tr_glsl.c','SP/code/rend2/tr_shade.c','SP/code/rend2/tr_image.c','SP/code/rend2/tr_fbo.c','SP/code/rend2/tr_main.c','SP/code/rend2/tr_backend.c','SP/code/rend2/tr_dw_planar_math.inc','SP/code/rend2/tr_dw_water.inc','SP/code/rend2/tr_dw_water_policy.inc','SP/code/rend2/glsl/dwwater_vp.glsl','SP/code/rend2/glsl/dwwater_fp.glsl'}
assert not (prior.keys()-sources.keys())
changed={n for n,d in sources.items() if digest(d)!=prior.get(n)}
assert changed==allowed,changed
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert len(runtime)==30 and {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1,candidates
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
inspect_configs(runtime)
expected=m['binary_and_import_audit']
expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
assert all(s in runtime[module] for s in (b'r_dwWaterMode',b'r_dwWaterFlow',b'r_dwWaterOptics',b'DW Water V3B',b'r_dwWaterPlanar',b'r_dwWaterPlanarQuality',b'r_dwWaterDamRipple',b'r_flareGpuVisibility',b'flare_batch_dispatches'))
for shader in VOLUMETRIC_SHADERS:
    n=f'SP/code/rend2/glsl/{shader}.glsl'
    assert digest(sources[n])==prior[n]==m['embedded_shader_source_sha256'][n]
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Advanced_Water_V3B_Test_Win64'
source_name='DarkWolf_Rend2_Advanced_Water_V3B_Exact_Source'
source_file=out/(source_name+'.tar.gz')
new_index=checksum_index(sources)
extra={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/enhanced-water-v2').glob('*.py'):
    extra['integration/enhanced-water-v2/'+p.name]=p.read_bytes()
write_source_archive(source_file,{**sources,**extra,'SOURCE_SHA256SUMS.txt':new_index},root=source_name)
report="""# DarkWolf Rend2 Advanced Water V3B TEST — isolated planar geometry prototype
Protected Run 46628727827; V3A.1 reference Run 46813510551. True mirrored camera and oblique clip into independent single-sample HDR/D24 FBO. One selected horizontal plane per frame. Reuses main visible draw list only: geometry outside that list, sky, water, sprites, translucent effects and extra dynamic-light/shadow passes are not reflected. Cubemap fallback for empty depth and other planes. WaterPlanar 0 default (off), 1 Fresnel composition, 2 raw reflection debug (magenta = unavailable/empty/other plane). WaterPlanarQuality 1/2/3 quarter/half/full linear dimensions, vid_restart. WaterEdgeFix 0 exact V3A.1 edge behavior, 1 reject discontinuous refraction/invalid depth. Existing transparent optics, authored flow and Dam ripple preserved. No opaque refraction. Runtime correctness, coverage, frame pacing and regression acceptance pending. No promotion.
"""
manifest={'status':'ADVANCED_WATER_V3B_1_TEST','base_run':46628727827,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'changed_runtime_sha256':{module:digest(runtime[module])},'binary_and_import_audit':audit,'milestone':'V3B','planar_reflection':'EXPERIMENTAL_VISIBLE_LIST_SINGLE_PLANE_OPT_IN','screen_space_refraction':'EXPERIMENTAL_OPT_IN_TRANSPARENT_ONLY','reference_run':46813510551,'visual_acceptance':'PENDING','performance':'NOT_RUN','source_index_sha256':digest(new_index),'source_archive_sha256':digest(source_file.read_bytes())}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/WATER_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['WATER_V3B_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'WATER_V3B_TEST_MANIFEST.json').write_bytes(clean['WATER_V3B_TEST_MANIFEST.json'])
(out/'WATER_V3B_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: only Rend2 DLL changed; protected runtime and shaders preserved.')
