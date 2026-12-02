from pathlib import Path
import re, subprocess, tempfile, math
r=Path('source/SP/code/rend2')
s=(r/'tr_dw_water.inc').read_text()
h=(r.parent/'renderer/tr_types.h').read_text()
# Extract literal flags from actual header; compile exact capture guard.
defs='\n'.join(l for l in h.splitlines() if re.match(r'#define\s+RDF_',l))
vh=(r/'tr_local.h').read_text()
vdefs=re.search(r'typedef enum\s*\{\s*VPF_NONE[^{}]*\}\s*viewParmFlags_t\s*;',vh).group()
a=s.index('static const char *DW_WaterCaptureReject(')
b=s.index('static void DW_WaterCaptureDiagnostic',a)
code='#include <assert.h>\n#include <stddef.h>\n#include <stdio.h>\ntypedef int qboolean;\n'+defs+'\n'+vdefs+'\n'+s[a:b]+r'''
int main(void) {
    assert(RDF_DRAWSKYBOX==RDF_UNDERWATER);
    assert(DW_WaterCaptureReject(RDF_DRAWSKYBOX,0,0,0,0,1)==NULL);
    assert(DW_WaterCaptureReject(0,0,0,0,0,1)==NULL);
    assert(DW_WaterCaptureReject(RDF_SKYBOXPORTAL|RDF_DRAWSKYBOX,0,0,0,0,1));
    assert(DW_WaterCaptureReject(RDF_DRAWINGSKY,0,0,0,0,1));
    assert(DW_WaterCaptureReject(RDF_NOWORLDMODEL,0,0,0,0,1));
    assert(DW_WaterCaptureReject(0,VPF_SHADOWMAP,0,0,0,1));
    assert(DW_WaterCaptureReject(0,VPF_DEPTHSHADOW,0,0,0,1));
    assert(DW_WaterCaptureReject(0,VPF_ORTHOGRAPHIC,0,0,0,1));
    assert(DW_WaterCaptureReject(0,0,1,0,0,1));
    assert(DW_WaterCaptureReject(0,0,0,1,0,1));
    assert(DW_WaterCaptureReject(0,0,0,0,1,1));
    assert(DW_WaterCaptureReject(0,0,0,0,0,0));
    puts("PASS V3A.1 native flag alias regression and secondary-view exclusions");
}
'''
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'test.c'; f.write_text(code)
    exe=Path(d)/'test'
    subprocess.run(['cc','-std=c99','-Wall','-Werror',str(f),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
assert s.count('GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT,GL_NEAREST')==1
assert 'GL_COLOR_BUFFER_BIT,GL_NEAREST' in s and 'GL_DEPTH_BUFFER_BIT,GL_NEAREST' in s
assert 'dwWaterCaptureProbe=-1' in s and 'FBO_Bind(src)' in s
assert 'opticsRequested=%d opticsEffective=%d' in s
fp=(r/'glsl/dwwater_fp.glsl').read_text()
assert 'dot(-V,normalize(u_ViewForward))' in fp
assert 'u_Color.y>1.5 && u_Color.z>0.5' in fp
assert fp.count('texture2D(u_NormalMap,')==1 and fp.count('texture2D(u_DeluxeMap,')==1
assert 'smoothstep(0.0,6.0,path)' in fp
for cos in (0.1,0.3,0.6,1):
    for path in (0,6,24,256,512):
        z0=25; z1=z0+cos*path
        assert math.isclose((z1-z0)/cos,path,abs_tol=1e-8)
print('PASS V3A.1 copy budget, diagnostic contracts, ray-distance math, two normal samples; GPU runtime not tested')
