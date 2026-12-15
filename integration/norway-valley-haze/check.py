"""Link embedded haze shaders and verify their integration guards."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

source = Path(sys.argv[1]) / 'SP/code/rend2'
backend = (source/'tr_backend.c').read_text()
bsp = (source/'tr_bsp.c').read_text()
init = (source/'tr_init.c').read_text()
assert 'Cvar_Get("r_dwNorwayHaze", "0", CVAR_TEMP)' in init
assert 'Q_stricmp(world->baseName, "norway")' in bsp
assert 'R_LoadNorwayHazeLiquids(world, brushes, sides)' in bsp
draw = backend.split('static void RB_NorwayHaze(', 1)[1].split('const void *RB_PostProcess', 1)[0]
assert 'RDF_SKYBOXPORTAL' in draw and 'backEnd.viewParms.targetFbo' in draw
assert 'RB_NorwayHazeInLiquid(tr.world, backEnd.viewParms.or.origin)' in draw
assert 'srcFbo == tr.msaaResolveFbo' in draw
assert 'FBO_Blit(srcFbo, srcBox, NULL, tr.volumetricFullresFbo' in draw
assert 'GL_COLOR_BUFFER_BIT, GL_NEAREST' in draw
post = backend.split('const void *RB_PostProcess', 1)[1]
assert post.index('RB_BloomV1Prepare(') < post.index('RB_NorwayHaze(srcFbo, srcBox)') < post.index('RB_VolumetricSun(srcFbo, srcBox)')

vertex = (source/'glsl/norwayhaze_vp.glsl').read_text()
fragment = (source/'glsl/norwayhaze_fp.glsl').read_text()
assert 'depth <= 0.30001 || depth >= 0.999999' in fragment
assert 'depth = min(depth, sampleDepth)' in fragment
assert 'vec4(mix(scene.rgb, u_Color.rgb, amount), scene.a)' in fragment

with TemporaryDirectory() as temp:
    vert, frag = (Path(temp)/f'haze.{suffix}' for suffix in ('vert', 'frag'))
    for version, defines in ((130, ''), (150, ''), (150, '#define DW_NORWAY_HAZE_MSAA\n')):
        vert.write_text(f'#version {version}\n#define attribute in\n#define varying out\n'+vertex)
        frag.write_text(f'#version {version}\n#define varying in\n#define texture2D texture\n'
                        'out vec4 out_Color;\n#define gl_FragColor out_Color\n'+defines+fragment)
        subprocess.run(['glslangValidator', '-l', vert, frag], check=True)
print('Norway haze: GLSL 130, GLSL 150 and MSAA depth variants linked. HDR placement and opt-in guards verified.')
