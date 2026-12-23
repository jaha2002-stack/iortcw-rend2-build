from pathlib import Path
root=Path('source/SP/code/rend2')
here=Path(__file__).parent

def insert(file, line, token, code, after=False):
    p=root/file
    lines=p.read_bytes().splitlines(True)
    assert token.encode() in lines[line-1], (file,line,lines[line-1])
    lines.insert(line-1+after,(code+'\n').encode())
    p.write_bytes(b''.join(lines))

insert('tr_init.c',1823,'r_normalMapping','''    r_dwSurfaceRelief = ri.Cvar_Get("r_dwSurfaceRelief", "1", CVAR_ARCHIVE | CVAR_LATCH);
    ri.Cvar_CheckRange(r_dwSurfaceRelief, 0, 1, qtrue);''',True)
insert('tr_init.c',207,'r_normalMapping','cvar_t *r_dwSurfaceRelief;')
insert('tr_local.h',2424,'r_normalMapping','extern cvar_t *r_dwSurfaceRelief;')
insert('tr_shader.c',4175,'stage = CollapseStagesToGLSL();','    DW_R01Stage(stage, stages);',True)
p=root/'tr_shader.c'
s=p.read_bytes(); key=b'#include "tr_local.h"'
assert s.count(key)==1
# Fluid Fire compiles the entire selector-to-FinishShader span in isolation.
selector=b'static qboolean DW_IsOrangeFlameSprite(const char *name) {'
assert s.count(selector)==1
pos=s.index(selector)
assert pos < s.index(b'static shader_t *FinishShader( void ) {')
p.write_bytes(s[:pos]+(here/'stage.h').read_bytes()+b'\n'+s[pos:])
insert('tr_glsl.c',1478,'#define USE_LIGHT','''            if (r_dwSurfaceRelief->integer && r_normalMapping->integer)
                Q_strcat(extradefines, 1024, "#define DW_R01\\n");''',True)
f='glsl/lightall_fp.glsl'
def add(line,token,body):
    insert(f,line,token,'#if defined(DW_R01) && defined(USE_NORMALMAP)\n'+body+'\n#endif // R01',True)
add(1252,'NL2 = clamp(dot(N, L2)', '    if (u_NormalScale.z < 0.0) NL2 = clamp(dot(dwDirectN,L2),0.0,1.0);')
add(1005,'NL = clamp(dot(N, L)', '''    #if defined(USE_LIGHT_VECTOR)
    if (u_NormalScale.z < 0.0) NL = clamp(dot(dwDirectN,L),0.0,1.0);
    #elif defined(USE_DELUXEMAP)
    if (u_NormalScale.z < 0.0 && u_EnableTextures.y > 0.5) NL = clamp(dot(dwDirectN,L),0.0,1.0);
    #endif''')
add(929,'N = normalize(N);','''    vec3 dwDirectN = N;
    #if defined(USE_LIGHT_VECTOR) || defined(USE_DELUXEMAP) || defined(USE_SHADOWMAP)
    if (u_NormalScale.z < 0.0) {
        vec3 dwLocal = dwRelief(texCoords,u_NormalScale.xy,-u_NormalScale.z);
        dwDirectN = normalize(tangentToWorld * dwLocal);
    }
    #endif''')
add(922,'N.xy *= u_NormalScale.xy;', '    if (u_NormalScale.z < 0.0) N.xy = vec2(0.0);')
add(215,'u_NormalScale;', (here/'normal.glsl').read_text())
