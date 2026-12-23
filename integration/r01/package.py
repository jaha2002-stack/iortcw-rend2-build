from pathlib import Path
import os,hashlib,json,zipfile,subprocess,re
sha=lambda data: hashlib.sha256(data).hexdigest()
base=Path('incoming'); out=Path('dist'); dll='renderer_sp_rend2_x64.dll'
def read(p):
    with zipfile.ZipFile(p) as z:
        d={n.split('/',1)[1]:z.read(n) for n in z.namelist() if not n.endswith('/')}
        assert len(d)==sum(not n.endswith('/') for n in z.namelist())
        return d
old=read(base/'S01Win64.zip')
assert {n:sha(b) for n,b in old.items() if n.lower().endswith('.pk3')}=={'Main/zzzzzzz_dw_muzzle_flash_v2.pk3':'9469370921e894cdc9241bd29e1febd38a983256a15d08b336213bba2ccef147'}
new=Path('source/SP/build/release-mingw32-x86_64')/dll
prior=base/dll; prior.write_bytes(old[dll])
def imports(p):
    s=subprocess.check_output(['x86_64-w64-mingw32-objdump','-p',p]).decode(errors='replace')
    assert 'pei-x86-64' in s and 'GetRefAPI' in s
    return sorted(re.findall(r'DLL Name: (\S+)',s))
assert imports(prior)==imports(new)
assert all(x in new.read_bytes() for x in [b'r_dwUnifiedShadows',b'DW_S01',b'r_dwSurfaceRelief',b'dwRelief',b'r_dwFluidFire'])
zipname=out/'DarkWolf_R01_Test_Win64.zip'
with zipfile.ZipFile(zipname,'w',zipfile.ZIP_DEFLATED) as z:
    for n in sorted(old): z.writestr('DarkWolf_R01_Test_Win64/'+n,new.read_bytes() if n==dll else old[n])
check=read(zipname)
assert check.keys()==old.keys() and [n for n in check if check[n]!=old[n]]==[dll] and check[dll]==new.read_bytes()
report=dict(commit=os.environ['GITHUB_SHA'],run=os.environ['GITHUB_RUN_ID'],base_publication=51319452214,base='6a9631b285dd8d6c6ba8b23db1a6515b01bf310b',r_dwSurfaceRelief=1,changed=[dll],runtime={n:sha(b) for n,b in check.items()},imports=imports(new))
(out/'R01.json').write_text(json.dumps(report,indent=2))
print(len(old),'files verified; only renderer differs:',sha(check[dll]))
