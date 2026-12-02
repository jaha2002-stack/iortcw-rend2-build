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
allowed={'SP/Makefile','SP/code/rend2/tr_local.h','SP/code/rend2/tr_init.c','SP/code/rend2/tr_glsl.c','SP/code/rend2/tr_shade.c','SP/code/rend2/tr_image.c','SP/code/rend2/tr_fbo.c','SP/code/rend2/tr_main.c','SP/code/rend2/tr_dw_water.inc','SP/code/rend2/tr_dw_water_policy.inc','SP/code/rend2/glsl/dwwater_vp.glsl','SP/code/rend2/glsl/dwwater_fp.glsl'}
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
assert all(s in runtime[module] for s in (b'r_dwWaterMode',b'r_dwWaterFlow',b'r_dwWaterOptics',b'DW Water V3A',b'r_flareGpuVisibility',b'flare_batch_dispatches'))
for shader in VOLUMETRIC_SHADERS:
    n=f'SP/code/rend2/glsl/{shader}.glsl'
    assert digest(sources[n])==prior[n]==m['embedded_shader_source_sha256'][n]
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Advanced_Water_V3A_Test_Win64'
source_name='DarkWolf_Rend2_Advanced_Water_V3A_Exact_Source'
source_file=out/(source_name+'.tar.gz')
new_index=checksum_index(sources)
extra={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/enhanced-water-v2').glob('*.py'):
    extra['integration/enhanced-water-v2/'+p.name]=p.read_bytes()
write_source_archive(source_file,{**sources,**extra,'SOURCE_SHA256SUMS.txt':new_index},root=source_name)
report="""# DarkWolf Rend2 Advanced Water V3A TEST — first milestone, not full Variant C
Protected Run 46628727827; V2.2 reference Run 46713225653. Only renderer DLL changes, remaining runtime and protected shader hashes verified. Flow 1 uses affine authored scrolling stage coordinates (two if available), Flow 0 preserves V2.2. WaterMode 0 original, 1 normals, 2 cubemap/optics, 3 magenta plus plane diagnostics. WaterOptics 0 default preserves old composition; 1 enables isolated color/depth screen-space refraction for eligible full-viewport transparent main-view water; 2 shows approximate optical path. One same-size color/depth blit before first eligible water batch, may contain earlier translucent stages. Opaque water remains original V2.2 depth path; Norway explicitly recognized but runtime state may still reject. Plane inventory is diagnostic only. No reflected scene/planar reflection, opaque refraction, or adaptive reflection scheduling yet. Visual and FPS tests pending. No promotion.
"""
manifest={'status':'ADVANCED_WATER_V3A_TEST','base_run':46628727827,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'changed_runtime_sha256':{module:digest(runtime[module])},'binary_and_import_audit':audit,'milestone':'V3A','planar_reflection':'NOT_IMPLEMENTED','screen_space_refraction':'EXPERIMENTAL_OPT_IN_TRANSPARENT_ONLY','reference_run':46713225653,'visual_acceptance':'PENDING','performance':'NOT_RUN','source_index_sha256':digest(new_index),'source_archive_sha256':digest(source_file.read_bytes())}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/WATER_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['WATER_V3A_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'WATER_V3A_TEST_MANIFEST.json').write_bytes(clean['WATER_V3A_TEST_MANIFEST.json'])
(out/'WATER_V3A_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: only Rend2 DLL changed; protected runtime and shaders preserved.')
