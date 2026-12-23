#include <assert.h>
#include <ctype.h>
#include <string.h>
#define MAX_QPATH 128
#define Q_strncpyz(d,s,n) snprintf(d,n,"%s",s)
#include <stdio.h>
static void Q_strlwr(char *p){ for(;*p;++p)*p=tolower(*p); }
#define VectorSet4(v,a,b,c,d) ((v)[0]=(a),(v)[1]=(b),(v)[2]=(c),(v)[3]=(d))
enum {SS_OPAQUE=3, CT_TWO_SIDED=2, CONTENTS_TRANSLUCENT=1, CONTENTS_WATER=2, CONTENTS_FOG=4, CONTENTS_LAVA=8, CONTENTS_SLIME=16, LIGHTDEF_LIGHTTYPE_MASK=3,LIGHTDEF_USE_LIGHTMAP=1,LIGHTDEF_USE_PARALLAXMAP=4,TB_NORMALMAP=2,GLS_ATEST_BITS=1,GLS_SRCBLEND_BITS=2,GLS_DSTBLEND_BITS=4,GLS_DEPTHTEST_DISABLE=8,GLS_DEPTHFUNC_EQUAL=16,GLS_DEPTHMASK_TRUE=32,TCGEN_TEXTURE=1,IMGFLAG_MIPMAP=1,IMGFLAG_CLAMPTOEDGE=2,IMGFLAG_CUBEMAP=4};
typedef struct {int uploadWidth,uploadHeight,flags;const char *imgName;} image_t;
typedef struct {image_t *image[1];int tcGen,numTexMods,isVideoMap,numImageAnimations;} textureBundle_t;
typedef struct {textureBundle_t bundle[3];int active,glslShaderGroup,glslShaderIndex,stateBits;float normalScale[4];} shaderStage_t;
struct {int lightmapIndex,sort,isSky,isPortal,polygonOffset,numDeforms,cullType,contentFlags; const char *name;} shader={.sort=SS_OPAQUE,.name="textures/castle/brick"};
struct {int integer;} on={1},norm={1},*r_dwSurfaceRelief=&on,*r_normalMapping=&norm;
struct {int lightallShader;} tr={4};
#include "stage.h"
int main(void){
    image_t im={512,256,1,shader.name};
    shaderStage_t s={.active=1,.glslShaderGroup=4,.glslShaderIndex=1,.stateBits=32};
    s.bundle[0].image[0]=&im; s.bundle[0].tcGen=1;
    shaderStage_t before=s;
    DW_R01Stage(1,&s);
    assert(s.normalScale[2]==-.22f && s.normalScale[0]==1.f/512);
    assert(DW_R01Material("textures/WOOD")>DW_R01Material("textures/metal"));
    s=before;
#define SKIP(field,val) do { __typeof__(field) prev=field;field=val;shaderStage_t orig=s;DW_R01Stage(1,&s);assert(!memcmp(&s,&orig,sizeof(s)));field=prev;} while(0)
    SKIP(on.integer,0); SKIP(norm.integer,0); SKIP(shader.lightmapIndex,-1); SKIP(shader.isSky,1); SKIP(shader.isPortal,1);
    SKIP(shader.numDeforms,1); SKIP(shader.contentFlags,CONTENTS_WATER); SKIP(s.bundle[2].image[0],&im);
    SKIP(s.stateBits,33); SKIP(s.stateBits,34); SKIP(s.bundle[0].isVideoMap,1); SKIP(s.bundle[0].numTexMods,1);
    SKIP(s.bundle[0].numImageAnimations,3); SKIP(im.imgName,"gfx/brick"); SKIP(im.imgName,"textures/firewall");
    SKIP(im.imgName,"textures/glasswall"); SKIP(im.imgName,"textures/unknown"); SKIP(s.glslShaderIndex,5);
    DW_R01Stage(2,&s); assert(!memcmp(&s,&before,sizeof(s)));
    puts("R01 stage exclusions and off parity OK");
}
