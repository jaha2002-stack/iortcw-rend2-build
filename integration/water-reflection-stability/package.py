import json,os,sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES,VOLUMETRIC_SHADERS
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['promotion_run']==47048141368 and m['promotion_commit']=='d77343fe1f6a9b1d761fe19e76c2cc524bf132db'
index=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in index.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
allowed={'SP/code/rend2/'+n for n in ('tr_main.c','tr_world.c','tr_local.h','tr_init.c','tr_dw_water.inc','glsl/dwwater_fp.glsl')}
assert prior.keys()==sources.keys()
changed={n for n,d in sources.items() if digest(d)!=prior[n]}
assert changed==allowed,changed
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert len(runtime)==30 and {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
inspect_configs(runtime)
expected=m['binary_and_import_audit']; expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
assert all(s in runtime[module] for s in (b'r_dwWaterReflectStable',b'DW Water Reflection Stability V1',b'r_dwMsaaEdgeFix',b'DW_MSAA_EDGE_V2',b'r_dwWaterColor_%s',b'r_flareGpuVisibility'))
for shader in VOLUMETRIC_SHADERS:
    n=f'SP/code/rend2/glsl/{shader}.glsl'
    assert digest(sources[n])==prior[n]==m['embedded_shader_source_sha256'][n]
for n in ('tr_glsl.c','glsl/lightall_vp.glsl','glsl/lightall_fp.glsl','glsl/generic_vp.glsl','glsl/generic_fp.glsl','glsl/dwwaterlegacy_fp.glsl','glsl/dwwaterlegacy_vp.glsl'):
    key='SP/code/rend2/'+n
    assert digest(sources[key])==prior[key]
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Water_Reflection_Stability_V1_Test_Win64'
source_name='DarkWolf_Rend2_Water_Reflection_Stability_V1_Exact_Source'
source_file=out/(source_name+'.tar.gz')
new_index=checksum_index(sources)
extra={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/water-reflection-stability').glob('*.py'):
    extra['integration/water-reflection-stability/'+p.name]=p.read_bytes()
write_source_archive(source_file,{**sources,**extra,'SOURCE_SHA256SUMS.txt':new_index},root=source_name)
report="""# Water Reflection Stability V1 TEST
Protected Run 47048141368. SWF video shows angle-dependent loss of reflections; console shows water planes 256 and 272. Confirmed source limitations: main-camera draw list used for mirror, angle-dependent plane score and hard empty-depth rejection. New mode r_dwWaterReflectStable 1 (default) uses read-only reflected BSP frustum, real-eye PVS/area mask, independently culled submitted brush models, stable plane selection and undistorted fallback if distortion hits empty depth. 0 restores previous reflection selection/list/depth rule. One pass per frame, one plane, no new FBO or texture units; geometry count and GPU cost may change. Non-brush models still main-list only; PVS limits, sky and simultaneous multiple planes remain limitations. Existing map colors, Legacy shader, MSAA Edge V2 LightAll code and all protected shaders unchanged. No promotion; game acceptance and performance pending.
"""
manifest={'status':'WATER_REFLECTION_STABILITY_V1_TEST','base_run':47048141368,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'changed_runtime_sha256':{module:digest(runtime[module])},'binary_and_import_audit':audit,'source_index_sha256':digest(new_index),'source_archive_sha256':digest(source_file.read_bytes()),'visual_acceptance':'PENDING','performance':'NOT_RUN'}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/REFLECTION_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['README_RU.md']=report.encode();clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['WATER_REFLECTION_STABILITY_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'WATER_REFLECTION_STABILITY_TEST_MANIFEST.json').write_bytes(clean['WATER_REFLECTION_STABILITY_TEST_MANIFEST.json'])
(out/'WATER_REFLECTION_STABILITY_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS only Rend2 DLL changed; 29 runtime files, MSAA Edge V2 and protected shader sources verified.')
