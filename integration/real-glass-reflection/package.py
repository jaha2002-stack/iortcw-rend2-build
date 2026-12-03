import os,json,sys,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['promotion_run']==47056528150 and m['promotion_commit']=='314efbba5e46b4d09e20278af8d176676bd30667'
idx=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(idx)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in idx.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
prefix='SP/code/rend2/'
allowed={prefix+n for n in ('tr_main.c','tr_world.c','tr_local.h','tr_init.c','tr_image.c','tr_fbo.c','tr_glsl.c','tr_backend.c','tr_shade.c')}
added={prefix+'tr_dw_glass_'+n+'.inc' for n in ('policy','glsl','view','draw')}
assert prior.keys()<=sources.keys()
assert sources.keys()-prior.keys()==added
changed={n for n in prior if digest(sources[n])!=prior[n]}
assert changed==allowed,changed
assert all(digest(sources[n])==h for n,h in prior.items() if '/glsl/' in n or 'tr_dw_water' in n)
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1,candidates
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
assert all(s in runtime[module] for s in (b'r_dwGlassReflection',b'r_dwGlassStrength',b'DW Glass V1',b'r_dwWaterReflectStable',b'r_dwMsaaEdgeFix',b'r_flareGpuVisibility'))
inspect_configs(runtime)
expected=m['binary_and_import_audit'];expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Real_Glass_Reflection_V1_Test_Win64'
source_name='DarkWolf_Rend2_Real_Glass_Reflection_V1_Exact_Source'
new_idx=checksum_index(sources)
extras={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/real-glass-reflection').glob('*'):
    if p.is_file(): extras['integration/real-glass-reflection/'+p.name]=p.read_bytes()
source_file=out/(source_name+'.tar.gz')
write_source_archive(source_file,{**sources,**extras,'SOURCE_SHA256SUMS.txt':new_idx},root=source_name)
report="""# DarkWolf Rend2 - Real Glass Reflection V1 TEST (Win64)
Protected Run 47056528150; only Rend2 DLL replaced. No promotion.
Install in a separate copy of the game with your existing retail PK3 assets.
Use the original launcher and settings. r_dwGlassReflection 1 normal; 0 off; 2 diagnostic; r_dwGlassStrength 0..2.
If started with mode 0, enable and vid_restart to allocate glass FBO. Compare mode 0/1 on Trainyard, XLabs, Tram, Boss2, Assault, Chateau, Escape2 and SWF.
Check transparency, destruction, camera rotation, water reflection stability, MSAA edges, portals, shadows, volumetrics, fire, flares and frame times.
One selected planar group per frame; curved glass, non-BSP models, simultaneous different planes and full off-screen dynamic model coverage are not guaranteed.
Visual and performance acceptance PENDING. Original configurations and other runtime binaries byte-identical.
"""
manifest={'status':'REAL_GLASS_REFLECTION_V1_TEST','base_run':47056528150,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed|added),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'renderer_sha256':digest(runtime[module]),'binary_and_import_audit':audit,'source_index_sha256':digest(new_idx),'source_archive_sha256':digest(source_file.read_bytes()),'visual_acceptance':'PENDING','performance':'NOT_RUN'}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/PROTECTED_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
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
