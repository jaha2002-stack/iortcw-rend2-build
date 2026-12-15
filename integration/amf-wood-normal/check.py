"""Exercise the exact CPU normal filter and check the pilot stage boundaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

source = Path(sys.argv[1]) / 'SP/code/rend2'
image = (source / 'tr_image.c').read_text()
shader = (source / 'tr_shader.c').read_text()
init = (source / 'tr_init.c').read_text()
assert '"r_dwAmfWoodNormals", "0", CVAR_TEMP | CVAR_LATCH' in init
assert 'Cvar_CheckRange(r_dwAmfWoodNormals, 0, 1, qtrue)' in init
assert 'R_AmfWoodLuminance(rgba' in image and 'MIN(512, largestDimension)' in image
function = shader.split('static void CollapseStagesToLightall', 1)[1].split('static ', 1)[0]
assert function.index('IMGTYPE_NORMALHEIGHT') < function.index('IMGTYPE_NORMAL, normalFlags')
assert function.index('IMGTYPE_NORMAL, normalFlags') < function.index('R_GenerateAmfWoodNormal')
assert 'lightmap && shader.lightmapIndex >= 0' in function
assert '!normalImg && tr.amfWoodNormalWorld && !r_pbr->integer' in function
assert 'textures/castle_wood/cwood_c10' in function
assert 'IMGTYPE_NORMAL, flags, GL_RGBA8' in image
assert 'R_IFLC_Hash(rgba, sourceWidth * sourceHeight * 4) == checksum' in image
kernel = image[image.index('static int R_AmfSampleCoordinate'):image.index('image_t *R_GenerateAmfWoodNormal')]
prefix = r'''
#include <assert.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
typedef unsigned char byte;
typedef int qboolean;
typedef float vec3_t[3];
#define DotProduct(a,b) ((a)[0]*(b)[0]+(a)[1]*(b)[1]+(a)[2]*(b)[2])
#define VectorScale(in,s,out) do { (out)[0]=(in)[0]*(s); (out)[1]=(in)[1]*(s); (out)[2]=(in)[2]*(s); } while (0)
#define CLAMP(x, a, b) ((x) < (a) ? (a) : ((x) > (b) ? (b) : (x)))
static void VectorNormalize(vec3_t n) {
    float len = sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]);
    for (int i=0; i<3; i++) n[i] /= len;
}
static byte FloatToOffsetByte(float n) { return (byte)(128.0f + 127.0f*n); }
'''
tests = r'''
#define WIDTH 37
#define HEIGHT 23
#define PIXELS (WIDTH * HEIGHT)
int main(void) {
    float field[PIXELS], flipped[PIXELS], immutable[PIXELS];
    byte result[4 * PIXELS], mirror[4 * PIXELS];
    for (int i = 0; i < PIXELS; i++) field[i] = .25f;
    for (int clamp = 0; clamp <= 1; clamp++) {
        R_AmfWoodNormalPixels(field, result, WIDTH, HEIGHT, clamp);
        for (int i = 0; i < PIXELS; i++) {
            assert(result[i*4] == 128 && result[i*4+1] == 128);
            assert(result[i*4+2] == 255 && result[i*4+3] == 255);
        }
    }
    for (int y = 0; y < HEIGHT; y++)
        for (int x = 0; x < WIDTH; x++) field[y * WIDTH + x] = (float)x / (WIDTH - 1);
    R_AmfWoodNormalPixels(field, result, WIDTH, HEIGHT, 1);
    assert(result[(WIDTH * (HEIGHT/2) + WIDTH/2)*4] >= 127);
    assert(result[(WIDTH * (HEIGHT/2) + WIDTH/2)*4] <= 128);
    for (int y = 0; y < HEIGHT; y++)
        for (int x = 0; x < WIDTH; x++) {
            field[y * WIDTH + x] = ((x + y) % 9 > 4) ? .75f : .25f;
            flipped[y * WIDTH + WIDTH - 1 - x] = field[y * WIDTH + x];
        }
    memcpy(immutable, field, sizeof(field));
    R_AmfWoodNormalPixels(field, result, WIDTH, HEIGHT, 0);
    R_AmfWoodNormalPixels(flipped, mirror, WIDTH, HEIGHT, 0);
    assert(!memcmp(field, immutable, sizeof(field)));
    int detail = 0;
    for (int y = 0; y < HEIGHT; y++)
        for (int x = 0; x < WIDTH; x++) {
            const byte *a = result + 4 * (y * WIDTH + x);
            const byte *b = mirror + 4 * (y * WIDTH + WIDTH - x - 1);
            assert(a[0] + b[0] >= 255 && a[0] + b[0] <= 256);
            assert(a[1] == b[1] && a[2] == b[2] && a[3] == 255);
            assert(a[0] >= 84 && a[0] <= 172 && a[1] >= 84 && a[1] <= 172);
            detail += a[0] < 125 || a[0] > 130;
        }
    assert(detail > 0);
    byte source[4 * 8 * 8], unchanged[4 * 8 * 8];
    float averaged[4 * 4], expected;
    for (int i=0; i<64; i++) {
        source[i*4] = source[i*4+1] = source[i*4+2] = i % 2 ? 64 : 192;
        source[i*4+3] = (byte)i;
    }
    memcpy(unchanged, source, sizeof(source));
    R_AmfWoodLuminance(source, 8, 8, averaged, 4, 4);
    expected = (128.0f / 255.0f) * (0.78f + 0.22f * (128.0f / 255.0f));
    for (int i=0; i<16; i++) assert(fabsf(averaged[i]-expected) < 0.00001f);
    assert(memcmp(source, unchanged, sizeof(source)) == 0);
    return 0;
}
'''
with TemporaryDirectory() as directory:
    file = Path(directory) / 'filter.c'
    output = file.with_suffix('')
    file.write_text(prefix + kernel + tests)
    subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', file, '-lm', '-o', output], check=True)
    subprocess.run([output], check=True)
print('AMF: default OFF, author priority, flat normals, broad ramp, bounded slopes, repeat, mirrored NPOT UV, full-footprint luma sampling and immutable RGBA.')
