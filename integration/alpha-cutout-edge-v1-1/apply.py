"""Minimal V1.1: class-independent matching depth coverage; preserve original color A2C policy."""
from pathlib import Path
import hashlib
r=Path('source/SP/code/rend2')
def replace(file, old, new):
    p=r/file
    b=p.read_bytes()
    a=old.encode('ascii'); z=new.encode('ascii')
    assert b.count(a)==1,(file,old)
    p.write_bytes(b.replace(a,z,1))
expected={
 'tr_init.c':'848c45a7f11f88a8e44ce3fa19c90990bba174a148d8da48c12f91653fc5043c',
 'tr_local.h':'fdb9ae7148411a49ef967e6faeb7c57042634057a2f6d83c7df7dd19e7f819d5',
 'tr_shade.c':'7c50caf1f1894151e9f1abd1f1a17fd3c187b8fe2b7e196430fd33db5768c8ef'
}
for f,h in expected.items():
    assert hashlib.sha256((r/f).read_bytes()).hexdigest()==h,f
assert hashlib.sha256(Path('source/SOURCE_SHA256SUMS.txt').read_bytes()).hexdigest()=='5ceff4b3596cd0ae0d56b07824f5dd01aa9cd384b64109c44d6adbbf5876f805'
replace('tr_init.c','cvar_t *r_dwA2C;', 'cvar_t *r_dwA2C;\ncvar_t *r_dwAlphaCutoutEdgeFix;')
replace('tr_local.h','extern cvar_t *r_dwA2C;', 'extern cvar_t *r_dwA2C;\nextern cvar_t *r_dwAlphaCutoutEdgeFix;')
replace('tr_init.c','ri.Cvar_CheckRange(r_dwA2C, 0, 1, qtrue);',
        'ri.Cvar_CheckRange(r_dwA2C, 0, 1, qtrue);\n\tr_dwAlphaCutoutEdgeFix = ri.Cvar_Get("r_dwAlphaCutoutEdgeFix", "1", CVAR_ARCHIVE);\n\tri.Cvar_CheckRange(r_dwAlphaCutoutEdgeFix, 0, 1, qtrue);')
# All existing color-pass A2C eligibility checks remain byte-identical.
# Only admit depth-writing cutouts to that same coverage policy in the
# existing main depth prepass. No new material or asset name classifier.
replace('tr_shade.c','!backEnd.depthFill && !backEnd.ssgiEntityDepthFill &&\n\t\t\t!backEnd.projection2D && !fst13ForceGeneric &&',
        '''(!backEnd.depthFill || (r_dwAlphaCutoutEdgeFix && r_dwAlphaCutoutEdgeFix->integer &&
                (pStage->stateBits & GLS_DEPTHMASK_TRUE) &&
                !(backEnd.viewParms.flags & (VPF_SHADOWMAP | VPF_DEPTHSHADOW)))) &&
            !backEnd.ssgiEntityDepthFill &&
\t\t\t!backEnd.projection2D && !fst13ForceGeneric &&''')
replace('tr_shade.c','// main multisampled FBO. No shadow, depth-only, volumetric, smoke,',
        '// main multisampled FBO. V1.1 also matches coverage in its depth prepass. No shadow, volumetric, smoke,')
print('PASS: verified baseline anchors; class-independent depth coverage only; ForwardDlight unchanged')
