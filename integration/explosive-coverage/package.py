"""Package EXP V1, preserving all production runtime files other than two game DLLs."""
import json,os,sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES,VOLUMETRIC_SHADERS
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['promotion_run']==46607367037 and m['promotion_commit']=='83d581ba3c0aa25698e7f33a342e23b7e1660d70'
index=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in index.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
assert prior.keys()==sources.keys()
changed={n for n,d in sources.items() if digest(d)!=prior[n]}
assert changed=={'SP/code/game/g_mover.c','SP/code/cgame/cg_event.c'},changed
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert len(runtime)==30 and {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
build=src/'SP/build/release-mingw32-x86_64'
modules={'Main/cgame_sp_x64.dll','Main/qagame_sp_x64.dll'}
for n in modules:
    candidates=list(build.rglob(Path(n).name))
    assert len(candidates)==1,(n,candidates)
    runtime[n]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}==modules
accepted=unpack(Path('incoming/accepted-v1.zip'))
assert accepted['SHA256SUMS.txt']==checksum_index({n:d for n,d in accepted.items() if n!='SHA256SUMS.txt'})
am=json.loads(accepted['EXPLOSIVE_COVERAGE_TEST_MANIFEST.json'])
assert am['build_run']==46613124244 and am['build_commit']=='af64b1306e1208e7e0b666f03a298847988b50f8'
assert {n for n in runtime if runtime[n]!=accepted[n]}==modules
inspect_configs(runtime)
expected=m['binary_and_import_audit']
for n in modules: expected[n]['sha256']=digest(runtime[n])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
renderer=runtime['renderer_sp_rend2_x64.dll']
assert b'r_flareGpuVisibility' in renderer and b'flare_batch_dispatches' in renderer
for shader in VOLUMETRIC_SHADERS:
    n=f'SP/code/rend2/glsl/{shader}.glsl'
    assert digest(sources[n])==prior[n]==m['embedded_shader_source_sha256'][n]
out=Path('dist');out.mkdir(exist_ok=True)
name='DarkWolf_Rend2_Explosive_Dynamic_Light_Coverage_V1_1_Test_Win64'
source_name='DarkWolf_Rend2_Explosive_Dynamic_Light_Coverage_V1_1_Exact_Source'
source_file=out/(source_name+'.tar.gz')
new_index=checksum_index(sources)
extra={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/explosive-coverage').glob('*.py'):
    extra['integration/explosive-coverage/'+p.name]=p.read_bytes()
extra['integration/explosive-coverage/test-explosive-coverage.c']=Path('test-explosive-coverage.c').read_bytes()
write_source_archive(source_file,{**sources,**extra,'SOURCE_SHA256SUMS.txt':new_index},root=source_name)
report="""# DarkWolf Rend2 — Explosive Dynamic Light Coverage V1.1 (TEST)
Protected Clean Production Run 46607367037; owner-tested V1 Run 46613124244: all 16 acceptance criteria PASS, including performance, with two requested corrections. Remove only the added Crypt1 t456 light; retain original sound/particles/gameplay. Baseout t528: use one shared light for simultaneously authored t527/t528, centered at (-2112,-576,108), existing DAMAGE profile 520 units/950 ms, instead of SCRIPT_FIRE 420/800 at original t528. No global profile changes; no second light. All other 44 identities, including Dam ventilation and SWF exception, unchanged. Total 29 direct and 16 scripted identities. Exact source delta against accepted V1 verified. 28 runtime files byte-identical to protected production. Visual visibility, absence of duplicate light and FPS for these two corrected scenes still require focused owner retest. No promotion. Previous production and V1 retained.
"""
manifest={'status':'EXPLOSIVE_DLIGHT_COVERAGE_V1_1_TEST','base_run':46607367037,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed),'changed_runtime_files':sorted(modules),'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n not in modules},'changed_runtime_sha256':{n:digest(runtime[n]) for n in modules},'binary_and_import_audit':audit,'direct_identities':29,'primary_scripted_identities':16,'owner_tested_run':46613124244,'owner_tested_acceptance':'16/16 PASS; Crypt1 exclusion and Baseout visibility correction requested','policy_tests':'PASS','visual_acceptance':'PENDING','performance':'NOT_RUN','source_index_sha256':digest(new_index),'source_archive_sha256':digest(source_file.read_bytes())}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/EXP_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['docs/EXP_BASE_PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md']=base['PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['EXPLOSIVE_COVERAGE_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'EXPLOSIVE_COVERAGE_TEST_MANIFEST.json').write_bytes(clean['EXPLOSIVE_COVERAGE_TEST_MANIFEST.json'])
(out/'EXPLOSIVE_COVERAGE_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: 2 changed gameplay DLLs; 28 unchanged runtime files; exact source archived.')
