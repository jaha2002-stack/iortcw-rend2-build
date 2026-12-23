from pathlib import Path
import os,hashlib,json,zipfile,subprocess,re
sha=lambda data: hashlib.sha256(data).hexdigest()
base=Path('incoming'); out=Path('dist'); dll='renderer_sp_rend2_x64.dll'
m=json.loads((base/'PRODUCTION_MANIFEST.json').read_bytes())
assert m['promotion_run']==51284705017 and m['promotion_commit']=='3c06d2f7cbd06f8dab0e361cdaf6c2622c7f09f0'
assert m['tested_build_run']==51272000084 and m['new_defaults']==dict(r_dwFluidFire=2,r_dwFlameStream=1,r_dwHeatHaze=1,r_dwFluidFireDebug=0)
assert m['changed_runtime_files']==[dll]
def read(p):
    with zipfile.ZipFile(p) as z:
        d={n.split('/',1)[1]:z.read(n) for n in z.namelist() if not n.endswith('/')}
        assert len(d)==sum(not n.endswith('/') for n in z.namelist())
        return d
old=read(next(base.glob('*Win64.zip')))
runtime=m['runtime_files_sha256']
assert len(runtime)==32 and all(sha(old[n])==h for n,h in runtime.items())
assert {n:sha(b) for n,b in old.items() if n.lower().endswith('.pk3')}=={'Main/zzzzzzz_dw_muzzle_flash_v2.pk3':'9469370921e894cdc9241bd29e1febd38a983256a15d08b336213bba2ccef147'}
new=Path('source/SP/build/release-mingw32-x86_64')/dll
prior=base/dll; prior.write_bytes(old[dll])
def imports(p):
    s=subprocess.check_output(['x86_64-w64-mingw32-objdump','-p',p]).decode(errors='replace')
    assert 'pei-x86-64' in s and 'GetRefAPI' in s
    return sorted(re.findall(r'DLL Name: (\S+)',s))
assert imports(prior)==imports(new)
assert all(x in new.read_bytes() for x in [b'r_dwUnifiedShadows',b'DW_S01',b'centreDepth'])
zipname=out/'DarkWolf_S01_Test_Win64.zip'
with zipfile.ZipFile(zipname,'w',zipfile.ZIP_DEFLATED) as z:
    for n in sorted(runtime): z.writestr('DarkWolf_S01_Test_Win64/'+n,new.read_bytes() if n==dll else old[n])
check=read(zipname)
assert check.keys()==runtime.keys() and [n for n in check if check[n]!=old[n]]==[dll] and check[dll]==new.read_bytes()
report=dict(commit=os.environ['GITHUB_SHA'],run=os.environ['GITHUB_RUN_ID'],base_publication=51286639437,base=m['promotion_commit'],defaults=m['new_defaults'],changed=[dll],runtime={n:sha(b) for n,b in check.items()},imports=imports(new))
(out/'S01.json').write_text(json.dumps(report,indent=2))
print('32 files verified; only renderer differs:',sha(check[dll]))
