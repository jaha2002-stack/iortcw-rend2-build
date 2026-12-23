"""Compile the actual material predicate against synthetic stage combinations."""
from pathlib import Path
import subprocess
import sys
import tempfile

renderer = Path(sys.argv[1]) / 'SP/code/rend2'
code = (renderer / 'tr_shader.c').read_text()
predicate = code[code.index('static int DW_FlameClass'):code.index('static shader_t *GeneratePermanentShader( void ) {')]
test = r'''
#include <assert.h>
#include <stdio.h>
#include <strings.h>
#include <string.h>
#define ARRAY_LEN(a) (sizeof(a)/sizeof((a)[0]))
#define Q_stricmp strcasecmp
#define Q_stricmpn strncasecmp
enum { SS_BLEND0, CGEN_WAVEFORM, GF_INVERSE_SAWTOOTH, GF_SAWTOOTH, TCGEN_TEXTURE };
enum { GLS_SRCBLEND_SRC_ALPHA = 1, GLS_DSTBLEND_ONE = 2 };
typedef struct { char imgName[64]; } image_t;
typedef struct { int numImageAnimations, tcGen, numTexMods, imageAnimationSpeed; image_t *image[8]; } textureBundle_t;
typedef struct { int glslShaderGroup, rgbGen, stateBits; struct { int func; } rgbWave; textureBundle_t bundle[1]; } shaderStage_t;
typedef struct { const char *name; int sort, numUnfoggedPasses; shaderStage_t *stages[3]; } shader_t;
''' + predicate + r'''
int main(void)
{
    image_t images[8];
    shaderStage_t pair[2] = {0};
    shader_t mat = { "textures/sfx/xflame2_5000", SS_BLEND0, 3, {pair, pair+1} };
    for (int kind = 1; kind <= 2; ++kind) {
        int count = kind == 1 ? 8 : 6;
        for (int i = 0; i < 2; ++i) {
            pair[i].rgbGen = CGEN_WAVEFORM;
            pair[i].stateBits = 3;
            pair[i].rgbWave.func = i ? GF_INVERSE_SAWTOOTH : GF_SAWTOOTH;
            textureBundle_t *b = pair[i].bundle;
            b->tcGen = TCGEN_TEXTURE;
            b->numImageAnimations = b->imageAnimationSpeed = count;
            for (int j = 0; j < count; ++j) {
                sprintf(images[j].imgName, "textures/sfx/%sflame%d.tga", kind == 1 ? "" : "c_", j+1);
                b->image[j] = &images[j];
            }
        }
        mat.name = kind == 1 ? "textures/sfx/xflame2_5000" : "textures/sfx/c_flame_100";
        assert(DW_FlameClass(&mat) == kind);
        pair[1].stateBits |= 4;
        assert(!DW_FlameClass(&mat));
        pair[1].stateBits = 3;
        pair[0].glslShaderGroup = 1;
        assert(!DW_FlameClass(&mat));
        pair[0].glslShaderGroup = 0;
        const char *other[] = {"textures/sfx/xflame2_blue", "flamethrowerFire1", "entityOnFire1",
            "smokePuff", "grenadeExplosion", "muzzleFlash", "textures/sfx/c_flame_100_mod"};
        for (int i=0; i<ARRAY_LEN(other); ++i) {
            mat.name = other[i];
            assert(!DW_FlameClass(&mat));
        }
    }
}
'''
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'classify'
    subprocess.run(['cc', '-std=c99', '-x', 'c', '-', '-o', exe], input=test, text=True, check=True)
    subprocess.run([exe], check=True)

# Compile the exact stream selector separately from the static torch predicate.
stream = code[code.index('static qboolean DW_IsOrangeFlameSprite(const char *name) {'):code.index('static shader_t *FinishShader( void ) {')]
check = r'''
#include <stdio.h>
#include <assert.h>
#include <strings.h>
#define qboolean int
#define qfalse 0
#define qtrue 1
#define Q_stricmpn strncasecmp
''' + stream + r'''
int main(void) {
    char name[64];
    for (int i=0; i<=46; ++i) {
        snprintf(name,sizeof(name),"flamethrowerFire%d",i);
        assert(DW_IsOrangeFlameSprite(name)==(i>=1 && i<=45));
    }
    assert(!DW_IsOrangeFlameSprite("flamethrowerFireStream"));
    assert(!DW_IsOrangeFlameSprite("nozzleFlame1"));
    assert(!DW_IsOrangeFlameSprite("flamethrowerFire12blue"));
}
'''
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'stream'
    subprocess.run(['cc','-std=c99','-x','c','-','-o',exe],input=check,text=True,check=True)
    subprocess.run([exe],check=True)
