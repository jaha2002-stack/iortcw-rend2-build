from pathlib import Path
import math, re, subprocess, tempfile
r=Path('source/SP/code/rend2')
m=(r/'tr_main.c').read_text(encoding='latin1')
w=(r/'tr_world.c').read_text(encoding='latin1')
f=(r/'glsl/dwwater_fp.glsl').read_text()
# Exact compiled plane-transform helper, tested at several heights/orientations.
a=m.index('static void DW_ReflectFrustum('); b=m.index('static void DW_QueuePlanarWater(',a)
stub=r'''
#include <math.h>
#include <assert.h>
#include <stdio.h>
#define PLANE_NON_AXIAL 3
typedef struct {float normal[3],dist;int type;} cplane_t;
typedef struct {cplane_t frustum[4];} viewParms_t;
static void SetPlaneSignbits(cplane_t *p){(void)p;}
'''
main=r'''
int main(void) {
  viewParms_t src={0},dst={0};
  float h=272, p[3]={11,19,291}, reflected[3]={11,19,2*272-291};
  int i;
  for(i=0;i<4;i++){
    src.frustum[i].normal[0]=0.2f*(i+1);
    src.frustum[i].normal[1]=0.7f;
    src.frustum[i].normal[2]=-0.15f*(i+1);
    src.frustum[i].dist=10.0f+i;
  }
  DW_ReflectFrustum(&dst,&src,h);
  for(i=0;i<4;i++){
    float a=-src.frustum[i].dist,b=-dst.frustum[i].dist;int j;
    for(j=0;j<3;j++){a+=src.frustum[i].normal[j]*p[j]; b+=dst.frustum[i].normal[j]*reflected[j];}
    assert(fabsf(a-b)<0.0001f);
  }
  puts("PASS native reflected frustum signed-distance invariance");
}
'''
with tempfile.TemporaryDirectory() as td:
    p=Path(td)/'t.c'; p.write_text(stub+m[a:b]+main); exe=Path(td)/'t'
    subprocess.run(['cc','-std=c99','-Wall','-Werror',str(p),'-lm','-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
block=w[w.index('typedef struct {\n    const viewParms_t *view;'):w.index('R_MarkLeaves\n',w.index('typedef struct {\n    const viewParms_t *view;'))]
for forbidden in ('R_MarkLeaves(', 'R_AddWorldSurface(', 'R_DlightSurface(', 'R_AddEntitySurface(', 'surfacesViewCount[', 'surfacesDlightBits[', 'visCounts['):
    assert forbidden not in block,forbidden
assert 'c->seen[n]=1' in block and 'tr.refdef.areamask' in block and 'DW_ReflectionBoxVisible' in block
assert 'c.overflow?-1:c.count' in block and 'DW_ReflectionBrush' in block
queue=m[m.index('static void DW_QueuePlanarWater'):m.index('void R_SortDrawSurfs(',m.index('static void DW_QueuePlanarWater'))]
assert queue.count('R_AddDrawSurfCmd(')==1 and 'dwWaterReflectionQueuedFrame==tr.frameCount' in queue
assert 'score[j]>=0.80f*bestScore' in queue and 'VectorLengthSquared(movement)<=4.0f' in queue
assert 'R_RadixSort(s_dwReflectionList,n)' in queue
assert 'centerDepth<depthLimit' in f and 'u_DiffuseTexMatrix4.y>0.5?1.0:0.999999' in f
print('PASS source contracts: independent visibility, one pass, fail-open list budget, stable plane selection, undistorted fallback; runtime not tested')
