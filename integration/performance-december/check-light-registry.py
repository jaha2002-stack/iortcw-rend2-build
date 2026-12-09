"""Compare indexed and full-scan light metadata using the engine tokenizer."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

code = (Path(sys.argv[1]) / 'SP/code').resolve()
scene = (code / 'rend2/tr_scene.c').read_text(encoding='latin-1')
typedefs = scene[scene.index('typedef struct staticPromoteExact8EntityMeta_s'):
                 scene.index('static qboolean R_StaticPromoteExact8SurfaceBounds(')]
normalize = scene[scene.index('static void R_StaticPromoteNormalizeColor('):
                  scene.index('static void R_StaticPromoteParseWorld(')]
lookup = scene[scene.index('static qboolean R_StaticPromoteExact8ReadEntityMeta('):
               scene.index('static qboolean R_StaticPromoteExact8TargetIsUniqueInfoNull(')]

prefix = r'''
#include "qcommon/q_shared.h"
#include "qcommon/qfiles.h"
#include <assert.h>

#define CLAMP(a, b, c) MIN(MAX((a), (b)), (c))

static struct { struct { char *entityString; } *world; } tr;

void QDECL Com_Error(int code, const char *message, ...)
{
    (void)code;
    fputs(message, stderr);
    abort();
}
'''

test = r'''
int main(void)
{
    staticPromoteEntityIndex_t indexed = {0}, legacy = {0};
    static char entities[(MAX_MAP_ENTITIES + 2) * 224];
    const int total = MAX_MAP_ENTITIES + 2;
    size_t used = 0;
    int i;
    for (i = 0; i < total; ++i) {
        char *start = entities + used;
        int length = snprintf(start, sizeof(entities) - used,
            " /* before %d */\n{\n\"classname\" \"%s\"\n\"origin\" \"%d 64 -32\"\n"
            "\"_light\" \"255 127 64 400\"\n\"fade\" \"1.25\"\n\"style\" \"%d\"\n"
            "\"targetname\" \"named %d\"\n}\n", i, i % 2 ? "light" : "lightJunior", i, i % 5, i);
        assert(length > 0 && (size_t)length < sizeof(entities) - used);
        used += length;
        if (i < MAX_MAP_ENTITIES)
            indexed.starts[indexed.count++] = start;
    }
    tr.world = malloc(sizeof(*tr.world));
    assert(tr.world);
    tr.world->entityString = entities;
    for (i = -1; i <= total + 1; ++i) {
        staticPromoteExact8EntityMeta_t a, b;
        qboolean expected = R_StaticPromoteExact8ReadEntityMeta(&legacy, i, &a);
        qboolean actual = R_StaticPromoteExact8ReadEntityMeta(&indexed, i, &b);
        assert(expected == actual);
        assert(actual == (i >= 0 && i < total));
        assert(memcmp(&a, &b, sizeof(a)) == 0);
        if (actual)
            assert(b.haveOrigin && b.origin[0] == i && b.haveFade && b.intensity == 400);
    }
    free(tr.world);
}
'''

with TemporaryDirectory() as temp:
    root = Path(temp)
    program = root / 'registry_lookup.c'
    program.write_text(prefix + typedefs + normalize + lookup + test)
    exe = root / 'registry_lookup'
    subprocess.run(['cc', '-std=c99', '-DARCH_STRING="x86_64"', '-O2', '-ffunction-sections', '-fdata-sections',
                    '-Wl,--gc-sections', '-I', str(code), str(program),
                    str(code / 'qcommon/q_shared.c'), '-lm', '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print('Indexed light metadata matches the legacy parser, including excess and missing entity ordinals.')
