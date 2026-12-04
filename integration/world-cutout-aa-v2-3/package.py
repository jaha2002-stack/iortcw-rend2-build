import os,json,sys,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['status']=='ALPHA_CUTOUT_EDGE_FIX_V1_1_CLEAN_PRODUCTION'
assert m['promotion_run']==47294708822 and m['promotion_commit']=='a55580eb2f88608e152e2d6fd905467ac893f00b'
idx=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(idx)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in idx.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
prefix='SP/code/rend2/'
allowed={prefix+n for n in ('tr_init.c','tr_local.h','tr_shade.c','tr_texture_ai_b2_v24.inc','tr_fbo.c','tr_fbo.h','glsl/lightall_fp.glsl','glsl/generic_fp.glsl')}
added=set()
assert prior.keys()<=sources.keys()
assert sources.keys()-prior.keys()==added
changed={n for n in prior if digest(sources[n])!=prior[n]}
assert changed==allowed,changed
# Preserve original dynamic-light pass exactly: no V1 mode 2 code.
shade=sources[prefix+'tr_shade.c']
assert b'DW_FoliageForwardAlpha' not in shade and b'DW_FoliageCutout' not in shade
assert b'r_dwAlphaCutoutEdgeFix' in shade and b'r_dwWorldCutoutAA' in shade
assert all(digest(sources[n])==h for n,h in prior.items() if n not in allowed and ('/glsl/' in n or 'tr_dw_water' in n or n.endswith('/tr_dw_glass_policy.inc')))
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1,candidates
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
assert all(s in runtime[module] for s in (b'r_dwGlassReflection',b'r_dwGlassStrength',b'DW Glass V2.2',b'r_dwAlphaCutoutEdgeFix',b'r_dwWorldCutoutAA',b'DW_WORLD_CUTOUT_AA_V2_3 DRAW',b'r_dwGlassPlanes',b'r_dwGlassQuality',b'r_dwGlassEntityVisibility',b'r_dwGlassStable',b'r_dwWaterReflectStable',b'r_dwMsaaEdgeFix',b'r_flareGpuVisibility'))
inspect_configs(runtime)
expected=m['binary_and_import_audit'];expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_World_Cutout_AA_V2_3_Test_Win64'
source_name='DarkWolf_Rend2_World_Cutout_AA_V2_3_Exact_Source'
new_idx=checksum_index(sources)
extras={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/world-cutout-aa-v2-3').glob('*'):
    if p.is_file(): extras['integration/world-cutout-aa-v2-3/'+p.name]=p.read_bytes()
source_file=out/(source_name+'.tar.gz')
write_source_archive(source_file,{**sources,**extras,'SOURCE_SHA256SUMS.txt':new_idx},root=source_name)
report="""# DarkWolf Rend2 - Universal World Alpha Cutout AA V2.3 TEST
Protected Run 47294708822. V2.2 owner test: modes 2/3 partially reduce jagged edges, not accepted. Preserve modes 0-3 and original model coverage. Mode 4 (GLSL alpha test 6): analytic square-pixel area from alpha derivatives, angle-sensitive footprint via the minor singular value of the UV Jacobian, and filtered-alpha coverage recovery in minification. Mode 5 (GLSL alpha test 7): four stratified alpha taps with explicit subpixel gradients; skips locally uniform magnified interiors. No extra lighting evaluations or render passes. GLSL <130 falls back to analytic coverage for mode 5; owner uses GLSL 150. Existing V2.2 mode 3 remains a costly diagnostic. Default remains 1 for compatibility; modes 4/5 opt-in. No global texture or mip-chain mutation: shader-side recovery approximates area, not actual alpha-coverage-preserving mip generation. The protected FBO path generates mips on GPU; a prior unsafe CPU binary-cutout chain was retired. True per-material mip-chain preservation deferred pending isolated texture-variant validation. No texture assets or game logic changed; original model mode 4 untouched. Only renderer DLL replaced. Compare modes 0/2/4/5 at identical views and in motion, near/far and oblique angles. Use /dw_tex_pick /dw_tex_info before toggles, close console after each, /condump XLabs_WorldCutoutAA_V2_3.txt. Check other cutout materials, foliage, chandeliers, water, glass, lights, shadows, volumetrics and comparative frame times. Visual/performance acceptance pending; no promotion.
"""
manifest={'status':'WORLD_CUTOUT_AA_V2_3_TEST','base_run':47294708822,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed|added),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'renderer_sha256':digest(runtime[module]),'binary_and_import_audit':audit,'source_index_sha256':digest(new_idx),'source_archive_sha256':digest(source_file.read_bytes()),'visual_acceptance':'PENDING','performance':'NOT_RUN'}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/ALPHA_CUTOUT_V1_1_PROTECTED_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['WORLD_CUTOUT_AA_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'WORLD_CUTOUT_AA_TEST_MANIFEST.json').write_bytes(clean['WORLD_CUTOUT_AA_TEST_MANIFEST.json'])
(out/'WORLD_CUTOUT_AA_TEST_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: only Rend2 DLL changed, only two explicitly authorized fragment shaders changed; other runtime files preserved.')
