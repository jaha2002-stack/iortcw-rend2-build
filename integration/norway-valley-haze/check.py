"""Check isolated Norway Wolf-fog permutations and protection of the stock paths."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(sys.argv[1]) / 'SP/code/rend2'
backend = (root/'tr_backend.c').read_text()
bsp = (root/'tr_bsp.c').read_text()
shade = (root/'tr_shade.c').read_text()
init = (root/'tr_init.c').read_text()
assert 'Cvar_Get("r_dwNorwayHaze", "0", CVAR_TEMP)' in init
assert 'Q_stricmp(world->baseName, "norway")' in bsp
assert 'R_LoadNorwayHazeLiquids(world, brushes, sides)' in bsp
guard = backend.split('static qboolean RB_NorwayFogActive(void)', 1)[1].split('const void', 1)[0]
assert 'Q_stricmp(tr.world->baseName, "norway")' in guard and '!r_wolffog->integer' in guard
assert 'RDF_SKYBOXPORTAL' in guard and 'backEnd.viewParms.targetFbo' in guard
assert 'RB_NorwayHazeInLiquid(tr.world, backEnd.viewParms.or.origin)' in guard
assert 'RB_NorwayHaze(' not in backend
assert 'sp = norwayFog ? &tr.norwayFogShader[' in shade
assert 'r_dwNorwayRailingFogFix->integer' in shade

vert = (root/'glsl/fogpass_vp.glsl').read_text()
frag = (root/'glsl/norwayfog_fp.glsl').read_text()
assert 'vec4(u_Color.rgb, norwayFogOpacity' in frag
assert 'sampler' not in frag

with TemporaryDirectory() as tmp:
    vp, fp = (Path(tmp)/f'norway.{suffix}' for suffix in ('vert','frag'))
    for version in (120,130,150):
        for mode in ('LINEAR','EXPONENTIAL'):
            header = f'#version {version}\n#define DW_NORWAY_FOG\n#define USE_WOLF_FOG_{mode}\n'
            vp.write_text(header + ('#define attribute in\n#define varying out\n' if version >= 130 else '') + vert)
            fp.write_text(header + ('#define varying in\nout vec4 out_Color;\n#define gl_FragColor out_Color\n' if version >= 130 else '') + frag)
            subprocess.run(['glslangValidator','-l',vp,fp], check=True)
print('Norway integrated fog: both fog modes link on GLSL 1.20, 1.30 and 1.50. Main view and off-path guards verified.')
