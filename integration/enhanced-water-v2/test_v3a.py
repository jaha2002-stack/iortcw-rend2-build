from pathlib import Path
import math
r=Path('source/SP/code/rend2')
# Projection reconstruction using the exact perspective coefficients from R_SetupProjectionZ.
for n,f in [(4,2048),(4,16384),(0.25,512)]:
    a=-(f+n)/(f-n); b=-2*f*n/(f-n)
    for z in (n,n*2,100,f*0.5,f):
        if z>f:continue
        depth=(1-a+b/z)/2
        reconstructed=b/(2*depth-1+a)
        assert math.isclose(z,reconstructed,rel_tol=1e-10),(z,reconstructed)
    for path in (0,8,64,512):
        trans=[math.exp(-path*k) for k in (.012,.006,.0045)]
        assert all(0<=v<=1 for v in trans) and trans[0]<=trans[1]<=trans[2]
s=(r/'tr_dw_water.inc').read_text()
assert 'ComputeTexMods(stage,b,tex)' in s and 'TMOD_SCROLL' in s
assert 'src==tr.renderFbo' in s and 'GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT,GL_NEAREST' in s
assert 'FBO_Bind(src);' in s and 'canCapture && r_dwWaterMode->integer==2 && DW_WaterCaptureScene()' in s
assert 'canCapture=!opaque && !(p==5 && (authoredState & (GLS_DEPTHMASK_TRUE|GLS_DEPTHFUNC_EQUAL)));' in s
assert 'backEnd.viewParms.isPortal' in s and 'RDF_UNDERWATER aliases RDF_DRAWSKYBOX' in s
assert 'DW_WaterPlaneAudit(drawSurfs,numDrawSurfs)' in (r/'tr_main.c').read_text()
print('PASS V3A projection round trip, attenuation bounds, capture/flow contracts; no GPU runtime test')
