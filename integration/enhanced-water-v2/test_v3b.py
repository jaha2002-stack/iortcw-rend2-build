from pathlib import Path
import subprocess,tempfile
r=Path('source/SP/code/rend2')
c='#include <assert.h>\n#include <math.h>\n#include <stdio.h>\n'+(r/'tr_dw_planar_math.inc').read_text()+r'''
int main(void) {
    const float o[3]={4,8,30}, axes[3][3]={{1,0,0},{0,1,0},{0,0,1}};
    float m[3], ma[3][3], back[3], ba[3][3], point[3]={11,15,10};
    int i,j;
    DW_ReflectCamera(10,o,axes,m,ma);
    assert(m[2]==-10 && ma[2][2]==-1);
    for(i=0;i<3;i++){
        float a=0,b=0;
        for(j=0;j<3;j++){a+=(point[j]-o[j])*axes[i][j];b+=(point[j]-m[j])*ma[i][j];}
        assert(fabsf(a-b)<1e-6f);
    }
    DW_ReflectCamera(10,m,ma,back,ba);
    for(i=0;i<3;i++){assert(back[i]==o[i]);for(j=0;j<3;j++)assert(ba[i][j]==axes[i][j]);}
    puts("PASS V3B mirror involution and projected plane coordinate invariance");
}
'''
with tempfile.TemporaryDirectory() as td:
    p=Path(td)/'test.c';p.write_text(c);exe=Path(td)/'test'
    subprocess.run(['cc','-std=c99','-Wall','-Werror',str(p),'-lm','-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
m=(r/'tr_main.c').read_text(); b=(r/'tr_backend.c').read_text(); w=(r/'tr_dw_water.inc').read_text()
s=m[m.index('static void DW_QueuePlanarWater'):m.index('void R_SortDrawSurfs(')]
assert 'R_RenderView(' not in s and 'R_AddDrawSurfCmd(drawSurfs,count)' in s
assert 'dwWaterReflectionQueuedFrame==tr.frameCount' in s and 'R_SetupProjectionZ' in s
s=b[b.index('static void DW_RenderPlanarView'):b.index('const void\t*RB_DrawSurfs(')]
assert 'RB_RenderDrawSurfList' in s and 'FBO_Bind(previous)' in s
assert 'qglGetFloatv(' not in s and 'qglClearColor(' not in s
assert not any(x in s for x in ['RB_RenderFlares','RB_DrawSun','FBO_FastBlit','RB_BeginDrawingView','glFinish','glReadPixels'])
assert 'dwWaterReflectionFrame==backEnd.viewParms.frameCount' in w
assert 'dwWaterReflectionScene==backEnd.viewParms.frameSceneNum' in w
assert 'DW_PlanarDrawEligible(drawSurf)' in b
print('PASS V3B isolation, frame/scene identity and single-pass source contracts; GPU runtime NOT tested')

# Exact current FBO_Init source budget. Overestimate by counting all branches
# simultaneously; correct the explicit loops, but do not assume runtime flags.
import re
h=(r/'tr_local.h').read_text()
f=(r/'tr_fbo.c').read_text()
limit=int(re.search(r'#define\s+MAX_FBOS\s+(\d+)',h).group(1))
shadows=int(re.search(r'#define\s+MAX_DRAWN_PSHADOWS\s+(\d+)',h).group(1))
levels=int(re.search(r'#define\s+REND2_BLOOM_PYRAMID_LEVELS\s+(\d+)',h).group(1))
init=f[f.index('void FBO_Init(void)'):f.index('void FBO_Shutdown(void)')]
# Current exact implementation: 28 call sites, including two mutually
# exclusive _render allocations. Count both for a conservative bound.
calls=len(re.findall(r'\bFBO_Create\(',init))
assert calls==28, ('audit new FBO call sites before changing budget',calls)
upper=calls+(shadows-1)+(4-1)+(2-1)+(2-1)+2*(levels-1)
assert limit==96 and upper==68 and limit-upper>=16
assert 'fbos[MAX_FBOS]' in h
assert 'if(tr.numFBOs >= MAX_FBOS)' in f
assert init.index('FBO_Create("_volumetricLampHalf"')<init.index('FBO_Create("_dwWaterScene"')<init.index('FBO_Create("_dwWaterReflection"')
assert 'tr.dwWaterSceneDepth && tr.numFBOs < MAX_FBOS' in init
assert 'tr.dwWaterReflectionDepth && tr.numFBOs < MAX_FBOS' in init
assert 'FBO budget total=%d limit=%d scene=%d reflection=%d' in init
assert 'for(i = 0; i < tr.numFBOs; i++)' in f[f.index('void FBO_Shutdown(void)'):]
print('PASS V3B FBO registry: conservative upper=%d limit=%d headroom=%d; production first, guarded water allocation; actual OpenGL init pending'%(upper,limit,limit-upper))
