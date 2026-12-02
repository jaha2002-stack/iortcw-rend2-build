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
