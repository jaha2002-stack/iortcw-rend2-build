import copy,json,os,sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['promotion_run']==46877252512 and m['promotion_commit']=='7acdc980c362fa99b469ee01d1be9f11f239ec32'
index=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in index.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
allowed={'SP/code/rend2/tr_init.c','SP/code/rend2/tr_local.h','SP/code/rend2/tr_glsl.c'}
assert set(prior)==set(sources)
changed={n for n,d in sources.items() if digest(d)!=prior[n]}
assert changed==allowed,changed
assert all(digest(d)==prior[n] for n,d in sources.items() if n.endswith('.glsl'))
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert len(runtime)==30 and {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1,candidates
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
assert b'r_dwMsaaEdgeFix' in runtime[module]
inspect_configs(runtime)
expected=copy.deepcopy(m['binary_and_import_audit'])
expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
for n,h in {**m['embedded_shader_source_sha256'],**m['water_shader_source_sha256']}.items():
    assert digest(sources[n])==prior[n]==h
    assert b''.join(line.rstrip()+b'\n' for line in sources[n].splitlines()) in runtime[module],n
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Universal_MSAA_Edge_V2_Clean_Production_Win64'
source_name='DarkWolf_Rend2_Universal_MSAA_Edge_V2_Clean_Production_Exact_Source'
source_file=out/(source_name+'.tar.gz')
new_index=checksum_index(sources)
extra={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/msaa-edge-v2-production').glob('*'):
    if p.is_file(): extra['integration/msaa-edge-v2-production/'+p.name]=p.read_bytes()
write_source_archive(source_file,{**sources,**extra,'SOURCE_SHA256SUMS.txt':new_index},root=source_name)
report=Path('integration/msaa-edge-v2-production/README.md').read_text()
accepted=unpack(Path('accepted/DarkWolf_Rend2_Universal_MSAA_Edge_V2_Test_Win64.zip'))
assert accepted['SHA256SUMS.txt']==checksum_index({n:d for n,d in accepted.items() if n!='SHA256SUMS.txt'})
am=json.loads(accepted['MSAA_EDGE_V2_TEST_MANIFEST.json'])
assert am['build_run']==47044299877 and am['build_commit']=='1daae9387b3581937b8efa5b8a7511c9c90d1d5c'
assert am['base_run']==46877252512 and am['base_commit']==m['promotion_commit']
assert am['base_zip_sha256']==digest(Path('incoming/base.zip').read_bytes())
assert all(accepted[n]==d for n,d in runtime.items() if n!=module)
assert digest(accepted[module])==am['changed_runtime_sha256'][module]
assert digest((Path('accepted-source')/'SOURCE_SHA256SUMS.txt').read_bytes())==am['source_index_sha256']
assert digest(Path('accepted/DarkWolf_Rend2_Universal_MSAA_Edge_V2_Exact_Source.tar.gz').read_bytes())==am['source_archive_sha256']
assert accepted['MSAA_EDGE_V2_TEST_MANIFEST.json']==Path('accepted/MSAA_EDGE_V2_TEST_MANIFEST.json').read_bytes()
manifest=copy.deepcopy(m)
manifest.update({
 'status':'UNIVERSAL_MSAA_EDGE_V2_CLEAN_PRODUCTION',
 'promotion_run':int(os.environ['GITHUB_RUN_ID']),
 'promotion_commit':os.environ['GITHUB_SHA'],
 'previous_production_run':46877252512,
 'previous_production_tag':'darkwolf-advanced-water-v3b2-clean-production-20261202',
 'tested_build_run':47044299877,
 'tested_build_commit':am['build_commit'],
 'tested_zip_sha256':digest(Path('accepted/DarkWolf_Rend2_Universal_MSAA_Edge_V2_Test_Win64.zip').read_bytes()),
 'accepted_test_tag':'dw-universal-msaa-edge-v2-test-47044299877',
 'promoted_visual_fix':'Universal MSAA Edge Stability V2 / LightAll centroid',
 'approval':['Owner reported modes 1 and 3 eliminate glare','Owner Final Acceptance V2: all 12 criteria PASS'],
 'owner_acceptance':'12/12 PASS for test Run 47044299877; final recompiled binary smoke test pending',
 'performance':'Owner reports no slowdown or stutters in accepted test; independent quantitative benchmark and final binary smoke pending',
 'runtime_recompiled':True,
 'runtime_files_byte_identical_to_accepted_v3b2':False,
 'runtime_files_sha256':{n:digest(d) for n,d in runtime.items()},
 'changed_runtime_files_vs_previous_production':[module],
 'changed_source_paths_vs_previous_production':sorted(changed),
 'changed_source_paths_vs_accepted_test':['SP/code/rend2/tr_init.c','SP/code/rend2/tr_glsl.c'],
 'binary_and_import_audit':audit,
 'source_index_sha256':digest(new_index),
 'exact_renderer_source_sha256':digest(source_file.read_bytes()),
 'exact_renderer_source_asset':source_file.name,
 'exact_source_archive_sha256':digest(source_file.read_bytes()),
 'msaa_edge_fix_default':1,'msaa_edge_fix_range':[0,1],
 'development_status':'FINALIZED_PENDING_FINAL_BINARY_SMOKE'
})
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/MSAA_EDGE_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['docs/MSAA_EDGE_V2_ACCEPTED_TEST_MANIFEST.json']=accepted['MSAA_EDGE_V2_TEST_MANIFEST.json']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md']=report.encode()
clean['PRODUCTION_MANIFEST.json']=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'PRODUCTION_MANIFEST.json').write_bytes(clean['PRODUCTION_MANIFEST.json'])
(out/'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md').write_bytes(report.encode())
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: production package; 29 unchanged runtime files; exact source and protected GLSL verified; owner acceptance documented; final binary smoke pending.')
