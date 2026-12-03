import os,json,sys,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['REAL_GLASS_REFLECTION_TEST_MANIFEST.json'])
assert m['base_run']==47056528150 and m['base_commit']=='314efbba5e46b4d09e20278af8d176676bd30667'
assert m['build_run']==47107483524 and m['build_commit']=='efb859b79cd14771a78a9347ceb3f8fd3897dd66'
idx=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(idx)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in idx.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
prefix='SP/code/rend2/'
allowed={prefix+n for n in ('tr_main.c','tr_world.c','tr_local.h','tr_init.c','tr_dw_glass_view.inc','tr_dw_glass_glsl.inc')}
added=set()
assert prior.keys()<=sources.keys()
assert sources.keys()-prior.keys()==added
changed={n for n in prior if digest(sources[n])!=prior[n]}
assert changed==allowed,changed
assert all(digest(sources[n])==h for n,h in prior.items() if '/glsl/' in n or 'tr_dw_water' in n)
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert {n:digest(d) for n,d in runtime.items()}=={**m['unchanged_runtime_sha256'],'renderer_sp_rend2_x64.dll':m['renderer_sha256']}
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1,candidates
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
assert all(s in runtime[module] for s in (b'r_dwGlassReflection',b'r_dwGlassStrength',b'DW Glass V2',b'r_dwGlassEntityVisibility',b'r_dwGlassStable',b'r_dwWaterReflectStable',b'r_dwMsaaEdgeFix',b'r_flareGpuVisibility'))
inspect_configs(runtime)
expected=m['binary_and_import_audit'];expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Real_Glass_Reflection_V2_Test_Win64'
source_name='DarkWolf_Rend2_Real_Glass_Reflection_V2_Exact_Source'
new_idx=checksum_index(sources)
extras={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/real-glass-reflection-v2').glob('*'):
    if p.is_file(): extras['integration/real-glass-reflection-v2/'+p.name]=p.read_bytes()
source_file=out/(source_name+'.tar.gz')
write_source_archive(source_file,{**sources,**extras,'SOURCE_SHA256SUMS.txt':new_idx},root=source_name)
report="""# DarkWolf Rend2 - Real Glass Reflection V2 - Independent Entity Visibility & Stable Reflections TEST
Protected production Run 47056528150. Exact V1 test parent Run 47107483524. Only Rend2 DLL changed; no promotion.
Independent reflected submission of scene-provided MD3/MDS/MDR/IQM models, private entity snapshot and draw list, improved plane hysteresis, modest Fresnel increase. Existing water code and all original GLSL files unchanged.
r_dwGlassReflection 0/1/2; r_dwGlassEntityVisibility 0=V1 model list, 1=independent (default); r_dwGlassStable 0=V1 selection, 1=stronger hysteresis (default); r_dwGlassStrength 0..2.
Test Trainyard X=1894/1904: health_w.md3 wall medkits near (2160 224 -192) and (2160 176 -192), board and cabinet; move and turn, verify stable geometric visibility, collect item and check disappearance. Mode 2 logs healthSubmitted and healthDraws (frontend counts, not pixels). Compare A/B/A independent 0/1/0 in identical view.
One planar group per frame; models not submitted by cgame/server PVS, non-model effects and curved glass remain limitations. No guarantee of zero overhead. Visual/FPS acceptance pending. Check water, shadows, volumetrics, MSAA, flares, portals and destruction on relevant maps.
"""
manifest={'status':'REAL_GLASS_REFLECTION_V2_TEST','base_run':47056528150,'base_commit':m['base_commit'],'parent_test_run':47107483524,'parent_test_commit':m['build_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed|added),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'renderer_sha256':digest(runtime[module]),'binary_and_import_audit':audit,'source_index_sha256':digest(new_idx),'source_archive_sha256':digest(source_file.read_bytes()),'visual_acceptance':'PENDING','performance':'NOT_RUN'}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','REAL_GLASS_REFLECTION_TEST_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/GLASS_V1_TEST_MANIFEST.json']=base['REAL_GLASS_REFLECTION_TEST_MANIFEST.json']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['REAL_GLASS_REFLECTION_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'REAL_GLASS_REFLECTION_TEST_MANIFEST.json').write_bytes(clean['REAL_GLASS_REFLECTION_TEST_MANIFEST.json'])
(out/'REAL_GLASS_REFLECTION_TEST_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: only Rend2 DLL changed, all original shader files and 29 runtime files preserved.')
