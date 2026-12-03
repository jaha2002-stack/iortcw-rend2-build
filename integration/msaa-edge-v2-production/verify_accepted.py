"""Compare final source with exact owner-accepted test. Only expected cleanup is allowed."""
from pathlib import Path
import hashlib
src=Path('source')
accepted=Path('accepted-source')
def collect(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in (root/'SP').rglob('*') if p.is_file()}
a,b=collect(accepted),collect(src)
assert a.keys()==b.keys()
allowed={'SP/code/rend2/tr_init.c','SP/code/rend2/tr_glsl.c'}
assert {n for n in a if a[n]!=b[n]}==allowed
def once(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new,1)
i='SP/code/rend2/tr_init.c'
s=once(a[i],b'r_dwMsaaEdgeFix", "0", CVAR_LATCH',b'r_dwMsaaEdgeFix", "1", CVAR_LATCH')
s=once(s,b'r_dwMsaaEdgeFix, 0, 3, qtrue',b'r_dwMsaaEdgeFix, 0, 1, qtrue')
assert s==b[i]
i='SP/code/rend2/tr_glsl.c'
s=once(a[i],b'V2 TEST: request',b'V2 PRODUCTION: request')
s=once(s,b'!!(dwMsaaCentroid & 2)',b'0')
s=once(s,b'if (dwMsaaCentroid & 2)\n\t\t\tQ_strcat(extradefines, 1024, "#define DW_MSAA_CENTROID\\n");\n\n\t\t',b'')
assert s==b[i]
assert b'DW_MSAA_CENTROID' in s
print('PASS: exact accepted source comparison; only default/range, Generic marker and diagnostic log/comment changed')
