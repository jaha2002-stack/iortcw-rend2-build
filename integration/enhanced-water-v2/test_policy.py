"""Native test of exact production water classifier and render-state guard."""
import re, subprocess, tempfile
from pathlib import Path
r=Path('source/SP/code/rend2')
h=(r/'tr_local.h').read_text()
sf=(r.parent/'qcommon/surfaceflags.h').read_text()
defs='\n'.join(line for line in (h+'\n'+sf).splitlines() if re.match(r'#define\s+(?:GLS_[A-Z0-9_]+|CONTENTS_[A-Z0-9_]+|SURF_[A-Z0-9_]+)\s+',line))
sort=re.search(r'typedef enum\s*\{\s*SS_BAD,[\s\S]*?\}\s*shaderSort_t;',h).group()
source=r'''
#include <assert.h>
#include <strings.h>
#include <stdio.h>
typedef int qboolean;
#define qtrue 1
#define qfalse 0
#define Q_stricmp strcasecmp
typedef struct {char *name; int defaultShader,isSky,isPortal,polygonOffset,surfaceFlags,contentFlags;} shader_t;
'''+defs+'\n'+sort+'\n'+(r/'tr_dw_water_policy.inc').read_text()+r'''
int main(void) {
    shader_t s={0};
    s.name="textures/liquids/lake_m01"; s.contentFlags=CONTENTS_WATER;
    assert(DW_WaterMaterial(&s,0)==1);
    s.name="textures/liquids/river_m01"; assert(DW_WaterMaterial(&s,0)==2);
    s.name="textures/liquids/water_dam"; assert(DW_WaterMaterial(&s,0)==3);
    s.name="textures/liquids/water_calm2"; assert(DW_WaterMaterial(&s,1)==4 && !DW_WaterMaterial(&s,0));
    s.name="textures/liquids/water_norway"; s.contentFlags=0; assert(DW_WaterMaterial(&s,1)==5 && DW_WaterMaterial(&s,0)==5); s.contentFlags=CONTENTS_WATER;
    s.name="textures/custom/pond"; assert(DW_WaterMaterial(&s,1)==4 && !DW_WaterMaterial(&s,0));
    s.name="textures/custom/water_decal"; s.contentFlags=0; assert(!DW_WaterMaterial(&s,1));
    s.contentFlags=CONTENTS_WATER|CONTENTS_LAVA; assert(!DW_WaterMaterial(&s,1));
    s.contentFlags=CONTENTS_WATER|CONTENTS_SLIME; assert(!DW_WaterMaterial(&s,1));
    s.contentFlags=CONTENTS_WATER|CONTENTS_FOG; assert(!DW_WaterMaterial(&s,1));
    s.contentFlags=CONTENTS_WATER; s.isPortal=1; assert(!DW_WaterMaterial(&s,1));
    s.isPortal=0; s.surfaceFlags=SURF_NODRAW; assert(!DW_WaterMaterial(&s,1));
    s.surfaceFlags=0; s.isSky=1; assert(!DW_WaterMaterial(&s,1));
    s.isSky=0; s.defaultShader=1; assert(!DW_WaterMaterial(&s,1));
    assert(DW_WaterSortSafe(SS_OPAQUE,GLS_DEPTHMASK_TRUE,0));
    assert(!DW_WaterSortSafe(SS_OPAQUE,GLS_DEPTHMASK_TRUE,1));
    assert(!DW_WaterSortSafe(SS_OPAQUE,0,0));
    assert(!DW_WaterSortSafe(SS_OPAQUE,GLS_DEPTHMASK_TRUE|GLS_SRCBLEND_ONE,0));
    assert(!DW_WaterSortSafe(SS_OPAQUE,GLS_DEPTHMASK_TRUE|GLS_ATEST_GT_0,0));
    assert(DW_WaterSortSafe(SS_BLEND0,GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA,0));
    assert(!DW_WaterSortSafe(SS_BLEND0,GLS_DEPTHMASK_TRUE,0));
    assert(!DW_WaterSortSafe(SS_PORTAL,0,0));
    assert(!DW_WaterSortSafe(SS_FOG,0,0));
    assert(DW_WaterSortSafe(SS_UNDERWATER,GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA,0));
    assert(!DW_WaterSortSafe(SS_UNDERWATER,0,0));
    assert(!DW_WaterSortSafe(SS_BLEND0,GLS_DEPTHTEST_DISABLE,0));
    assert(DW_NorwaySortSafe(SS_BLEND0,GLS_DEPTHMASK_TRUE|GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA));
    assert(DW_NorwaySortSafe(SS_OPAQUE,GLS_DEPTHMASK_TRUE));
    assert(!DW_NorwaySortSafe(SS_BLEND0,GLS_ATEST_GT_0|GLS_DEPTHMASK_TRUE));
    assert(!DW_NorwaySortSafe(SS_FOG,GLS_DEPTHMASK_TRUE));
    assert(!DW_NorwaySortSafe(SS_PORTAL,GLS_DEPTHMASK_TRUE));
    assert(!DW_NorwaySortSafe(SS_BLEND0,GLS_DEPTHTEST_DISABLE|GLS_DEPTHMASK_TRUE));
    puts("PASS water policy: exact Forest/Dam, semantic water, exclusions, opaque/transparent depth guards");
}
'''
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'test.c'; f.write_text(source)
    exe=Path(d)/'test'
    subprocess.run(['cc','-std=c99','-Wall','-Werror',str(f),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
