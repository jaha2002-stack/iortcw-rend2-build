"""Test the actual point-shadow budget and texture allocation routines."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

rend2 = Path(sys.argv[1]) / 'SP/code/rend2'
image = (rend2 / 'tr_image.c').read_text(encoding='latin-1')
implementation = image[image.index('int R_DlightShadowBudget('):
                       image.index('// No red-prone atlas texture')]

prefix = r'''
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define MAX_DLIGHT_SHADOWS 8
#define PSHADOW_MAP_SIZE 512
#define IMGTYPE_COLORALPHA 9
#define IMGFLAG_NO_COMPRESSION 1
#define IMGFLAG_CLAMPTOEDGE 2
#define IMGFLAG_CUBEMAP 4
#define GL_RGBA8 100
#define GL_TEXTURE_CUBE_MAP 101
#define GL_TEXTURE_MIN_FILTER 102
#define GL_TEXTURE_MAG_FILTER 103
#define GL_TEXTURE_WRAP_R 104
#define GL_NEAREST 105
#define GL_CLAMP_TO_EDGE 106
#define DW_PERF_POINT_POOL_GROW 0
#define qfalse 0

typedef struct { int texnum; } image_t;
typedef struct { int integer; } cvar_t;
typedef int dwPerfScope_t;
static image_t gpu[MAX_DLIGHT_SHADOWS];
static int created, expectedSize = 2048, parameters, events;
static cvar_t limit = {3}, side = {2048};
static cvar_t *r_dlightShadowMaxLights = &limit, *r_dlightShadowMapSize = &side;
static struct {
    int numPointShadowImages;
    image_t *shadowCubemaps[MAX_DLIGHT_SHADOWS];
} tr;

static const char *va(const char *fmt, ...) {
    static char buf[40];
    va_list args;
    va_start(args, fmt);
    vsnprintf(buf, sizeof(buf), fmt, args);
    va_end(args);
    return buf;
}

static image_t *R_CreateImage(const char *name, const void *pixels, int width, int height,
                             int type, int flags, int format) {
    char expected[40];
    assert(created < MAX_DLIGHT_SHADOWS);
    snprintf(expected, sizeof(expected), "*shadowcubemap%d", created);
    assert(strcmp(name, expected) == 0 && !pixels);
    assert(width == expectedSize && height == width);
    assert(type == IMGTYPE_COLORALPHA && format == GL_RGBA8);
    assert(flags == (IMGFLAG_NO_COMPRESSION | IMGFLAG_CLAMPTOEDGE | IMGFLAG_CUBEMAP));
    gpu[created].texnum = created + 1;
    return &gpu[created++];
}

static void qglTextureParameterfEXT(int tex, int target, int property, float value) {
    assert(tex == created && target == GL_TEXTURE_CUBE_MAP);
    if (property == GL_TEXTURE_WRAP_R)
        assert(value == GL_CLAMP_TO_EDGE);
    else
        assert((property == GL_TEXTURE_MIN_FILTER || property == GL_TEXTURE_MAG_FILTER)
               && value == GL_NEAREST);
    ++parameters;
}

static dwPerfScope_t DwPerfBegin(int kind, int gpuTime) { return kind + gpuTime; }
static void DwPerfEnd(dwPerfScope_t scope) { assert(scope == 0); }
static void DwPerfPointShadowPool(void) { ++events; }
'''

harness = r'''
int main(void) {
    int persistent, total;
    for (int value = -3; value <= 12; ++value) {
        int legacyPersistent = MIN(MAX(value, 0), MAX_DLIGHT_SHADOWS);
        int legacyDynamic = MIN(2, MAX_DLIGHT_SHADOWS - legacyPersistent);
        limit.integer = value;
        total = R_DlightShadowBudget(&persistent);
        assert(total == legacyPersistent + legacyDynamic && persistent == legacyPersistent);
    }
    limit.integer = 3;
    R_EnsureDlightShadowImages(R_DlightShadowBudget(NULL));
    assert(created == 5 && tr.numPointShadowImages == 5 && parameters == 15 && events == 1);
    for (int i = 0; i < created; ++i)
        assert(tr.shadowCubemaps[i] == &gpu[i]);
    for (int i = created; i < MAX_DLIGHT_SHADOWS; ++i)
        assert(!tr.shadowCubemaps[i]);
    R_EnsureDlightShadowImages(R_DlightShadowBudget(NULL));
    assert(created == 5 && events == 1);
    limit.integer = 6;
    R_EnsureDlightShadowImages(R_DlightShadowBudget(NULL));
    assert(created == 8 && tr.numPointShadowImages == 8 && parameters == 24 && events == 2);
    for (int i = 0; i < created; ++i)
        assert(tr.shadowCubemaps[i] == &gpu[i]);
    limit.integer = 0;
    R_EnsureDlightShadowImages(R_DlightShadowBudget(NULL));
    assert(created == 8 && events == 2);
    return 0;
}
'''

with TemporaryDirectory() as directory:
    source = Path(directory) / 'shadow_pool.c'
    binary = source.with_suffix('')
    source.write_text(prefix + implementation + harness)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-g',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('Point shadow budget, original texture settings, live growth and retention passed.')
