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
name='DarkWolf_Rend2_Universal_MSAA_Edge_V2_Test_Win64'
source_name='DarkWolf_Rend2_Universal_MSAA_Edge_V2_Exact_Source'
source_file=out/(source_name+'.tar.gz')
new_index=checksum_index(sources)
extra={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/msaa-edge-v2').glob('*'):
    if p.is_file(): extra['integration/msaa-edge-v2/'+p.name]=p.read_bytes()
write_source_archive(source_file,{**sources,**extra,'SOURCE_SHA256SUMS.txt':new_index},root=source_name)
report=Path('integration/msaa-edge-v2/README.md').read_text()
manifest={'status':'UNIVERSAL_MSAA_EDGE_V2_TEST','base_run':46877252512,'base_commit':m['promotion_commit'],'build_run':int(os.environ['GITHUB_RUN_ID']),'build_commit':os.environ['GITHUB_SHA'],'base_zip_sha256':digest(Path('incoming/base.zip').read_bytes()),'changed_source_paths':sorted(changed),'changed_runtime_files':[module],'unchanged_runtime_sha256':{n:digest(d) for n,d in runtime.items() if n!=module},'changed_runtime_sha256':{module:digest(runtime[module])},'binary_and_import_audit':audit,'visual_acceptance':'PENDING','performance':'NOT_RUN','root_cause':'Owner A/B isolates MSAA-dependent rendering; centroid mechanism is a candidate, not yet confirmed','source_index_sha256':digest(new_index),'source_archive_sha256':digest(source_file.read_bytes())}
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/EDGE_BASE_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['MSAA_EDGE_V2_TEST_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'MSAA_EDGE_V2_TEST_MANIFEST.json').write_bytes(clean['MSAA_EDGE_V2_TEST_MANIFEST.json'])
(out/'MSAA_EDGE_V2_REPORT.md').write_text(report)
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: only Rend2 DLL changed; all protected shaders and 29 other runtime files preserved.')
