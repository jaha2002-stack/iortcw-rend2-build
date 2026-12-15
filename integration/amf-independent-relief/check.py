"""Link LightAll combinations from the exact sources used in the test DLL."""
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(sys.argv[1]) / 'SP/code/rend2'
defines = (root / 'tr_glsl.c').read_text()
image = (root / 'tr_image.c').read_text()
stage = (root / 'tr_shader.c').read_text()
draw = (root / 'tr_shade.c').read_text()
init = (root / 'tr_init.c').read_text()

assert '"r_dwAmfRelief", "0", CVAR_TEMP | CVAR_LATCH' in init
assert '"r_dwAmfReliefMaterial", "", CVAR_TEMP | CVAR_LATCH' in init
guard = defines.split('if (independentRelief &&', 1)[1].split('continue;', 1)[0]
assert 'r_pbr->integer' in guard and 'r_parallaxMapping' not in guard
assert 'glRefConfig.glslMinorVersion < 30' in guard
assert 'r_externalGLSL->integer' in guard
assert 'IMGTYPE_NORMALHEIGHT, flags, GL_RGBA8' in image
assert '_amf_v3a1_nh.tga' in image
assert '(flags & IMGFLAG_AMF_RELIEF) ? 0 : r_imageUpsample->integer' in image
assert '0.35f / MAX(slope, 1.0f)' in image
assert 'heightImage->amfReliefMaxOffset, 0.022f' in stage
fragment = (root / 'glsl/lightall_fp.glsl').read_text()
assert '#define DW_POM_MAX_OFFSET u_NormalScale.z' in fragment
assert 'traceLength > DW_POM_MAX_TRACE_PIXELS * uvArea' in fragment
collapse = stage.split('static void CollapseStagesToLightall', 1)[1].split('static ', 1)[0]
assert collapse.index('IMGTYPE_NORMAL, normalFlags') < collapse.index('R_FindAmfReliefImage')
assert 'shader.lightmapIndex >= 0' in collapse
assert draw.count('[RB_ResolveAmfReliefIndex(') == 2

COMMON = {
    'USE_LIGHT': '', 'USE_NORMALMAP': '', 'USE_SPECULARMAP': '', 'GLOSS_IS_SMOOTHNESS': '',
    'M_PI': '3.14159265358979323846', 'r_FBufScale': 'vec2(0.001)',
    'r_dlightFalloff': '0', 'r_dlightShadowFilter': '2',
    'DGEN_WAVE_SIN': '1', 'DGEN_WAVE_SQUARE': '2', 'DGEN_WAVE_TRIANGLE': '3',
    'DGEN_WAVE_SAWTOOTH': '4', 'DGEN_WAVE_INVERSE_SAWTOOTH': '5',
    'DGEN_BULGE': '6', 'DGEN_MOVE': '7', 'TCGEN_LIGHTMAP': '2',
    'TCGEN_TEXTURE': '3', 'TCGEN_ENVIRONMENT_MAPPED': '4', 'TCGEN_FOG': '5',
    'TCGEN_VECTOR': '6', 'CGEN_LIGHTING_DIFFUSE': '8', 'AGEN_LIGHTING_SPECULAR': '9',
    'AGEN_PORTAL': '8', 'AGEN_NORMALZFADE': '12', 'ROUGHNESS_MIPS': '5.0',
}
ROLES = (
    ('USE_LIGHTMAP', 'USE_DELUXEMAP'),
    ('USE_LIGHTMAP', 'USE_SHADOWMAP', 'SHADOWMAP_MODULATE', 'DW_SUN_RECEIVER_LAYERS'),
    ('USE_LIGHTMAP', 'USE_SHADOWMAP', 'USE_PRIMARY_LIGHT', 'DW_SUN_RECEIVER_LAYERS'),
    ('USE_LIGHT_VECTOR',),
    ('USE_LIGHT_VECTOR', 'USE_DLIGHT_SHADOWMAP'),
)
LEGACY = {
    'USE_PBR': '', 'USE_PBR2': '', 'USE_PARALLAXMAP': '', 'USE_RELIEFMAP': '',
    'USE_PBR_PHYSICAL_RELIEF_V32': '', 'USE_PARALLAXMAP_SHADOWS': '',
    'DW_POM_MIN_LAYERS': '20', 'DW_POM_MAX_LAYERS': '56', 'DW_POM_REFINE_STEPS': '5',
    'r_parallaxMapOffset': '0.0', 'DW_POM_MAX_OFFSET': '0.028', 'DW_POM_DEPTH_SCALE': '1.0',
    'DW_POM_GRAZING_FADE_START': '0.24', 'DW_POM_GRAZING_FADE_END': '0.62',
    'DW_POM_SHADOW_STRENGTH': '0.45',
}


def header(version, vertex, options):
    lines = [f'#version {version}']
    if version >= 130:
        qualifier = 'centroid ' if 'DW_MSAA_CENTROID' in options else ''
        lines.extend(('#define attribute in', f'#define varying {qualifier}out') if vertex else (
            f'#define varying {qualifier}in', 'out vec4 out_Color;',
            '#define gl_FragColor out_Color', '#define texture2D texture',
            '#define textureCubeLod textureLod', '#define shadow2D texture'))
    else:
        lines.append('#define shadow2D(a,b) shadow2D(a,b).r')
    lines.extend(f'#define {name} {value}' for name, value in (COMMON | options).items())
    return '\n'.join(lines) + '\n'


pair = [(root / 'glsl' / f'lightall_{kind}p.glsl').read_text() for kind in ('v', 'f')]
with TemporaryDirectory() as folder:
    files = [Path(folder) / f'lightall.{suffix}' for suffix in ('vert', 'frag')]

    def link(version, role, options, label):
        options = dict.fromkeys(role, '') | options
        for path, vertex, body in zip(files, (True, False), pair):
            path.write_text(header(version, vertex, options) + body)
        result = subprocess.run(['glslangValidator', '-l', *files], capture_output=True, text=True)
        if result.returncode:
            raise SystemExit(f'GLSL {version} {role} {label}\n{result.stdout}{result.stderr}')

    count = 0
    for version, role, swizzle, (minimum, maximum, refine) in product(
            (130, 150), ROLES, (False, True), ((8, 16, 2), (12, 24, 3))):
        params = {'USE_DW_INDEPENDENT_RELIEF': '', 'DW_MSAA_CENTROID': '',
                  'DW_POM_MIN_LAYERS': str(minimum), 'DW_POM_MAX_LAYERS': str(maximum),
                  'DW_POM_REFINE_STEPS': str(refine)}
        if swizzle:
            params['SWIZZLE_NORMALMAP'] = ''
        link(version, role, params, (minimum, maximum, refine, swizzle))
        count += 1
    for version, params in product((120, 130, 150), ({}, LEGACY)):
        link(version, ROLES[0], params, 'PBR3' if params else 'classic')
        count += 1
print(f'AMF V3A.1: linked {count} LightAll combinations, including classic and legacy PBR3.')
