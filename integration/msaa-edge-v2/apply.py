"""Apply a compile-time centroid interpolation diagnostic only to verified production."""
from pathlib import Path
import hashlib
root=Path('source')
r=root/'SP/code/rend2'
def replace(file, old, new):
    p=r/file
    b=p.read_bytes()
    old,new=old.encode('ascii'),new.encode('ascii')
    assert b.count(old)==1,(file,old)
    p.write_bytes(b.replace(old,new,1))

assert hashlib.sha256((root/'SOURCE_SHA256SUMS.txt').read_bytes()).hexdigest()=='5c020ecb450bfed88aa8bdb85b6e004fc228b432ee5a4a4c670718b1cacccd6c'
replace('tr_init.c','cvar_t  *r_msaaSelectiveSampleShading;', 'cvar_t  *r_msaaSelectiveSampleShading;\ncvar_t  *r_dwMsaaEdgeFix;')
replace('tr_init.c','ri.Cvar_CheckRange( r_msaaSelectiveSampleShading, 0, 1, qtrue );',
    'ri.Cvar_CheckRange( r_msaaSelectiveSampleShading, 0, 1, qtrue );\n\tr_dwMsaaEdgeFix = ri.Cvar_Get("r_dwMsaaEdgeFix", "0", CVAR_LATCH);\n\tri.Cvar_CheckRange(r_dwMsaaEdgeFix, 0, 3, qtrue);')
replace('tr_local.h','extern cvar_t  *r_msaaSelectiveSampleShading;', 'extern cvar_t  *r_dwMsaaEdgeFix;\nextern cvar_t  *r_msaaSelectiveSampleShading;')
# Header macro is scoped to explicit shader-family marker; both stage interfaces match.
# Existing GLSL 120 fallback and all other shader families remain untouched.
for direction in ('out','in'):
    old='Q_strcat(dest, size, "#define varying '+direction+'\\n");'
    new=('Q_strcat(dest, size, (extra && strstr(extra, "#define DW_MSAA_CENTROID\\n"))\n'
         '\t\t\t\t? "#define varying centroid '+direction+'\\n" : "#define varying '+direction+'\\n");')
    replace('tr_glsl.c',old,new)
replace('tr_glsl.c','int numGenShaders = 0, numLightShaders = 0, numEtcShaders = 0;', '''int numGenShaders = 0, numLightShaders = 0, numEtcShaders = 0;
    // V2 TEST: request centroid only when the actual main MSAA FBO exists
    // and the GLSL profile supports matching interpolation qualifiers.
    const int dwMsaaCentroid = (r_dwMsaaEdgeFix && tr.renderFbo && tr.msaaResolveFbo &&
        r_ext_framebuffer_multisample && r_ext_framebuffer_multisample->integer >= 2 &&
        (glRefConfig.glslMajorVersion > 1 ||
         (glRefConfig.glslMajorVersion == 1 && glRefConfig.glslMinorVersion >= 30)))
        ? r_dwMsaaEdgeFix->integer : 0;''')
replace('tr_glsl.c','startTime = ri.Milliseconds();\n\tDW_InitWaterShaders();','''startTime = ri.Milliseconds();
    ri.Printf(PRINT_ALL, "DW_MSAA_EDGE_V2 requested=%d effective=%d samples=%d lightall=%d generic=%d\\n",
        r_dwMsaaEdgeFix->integer, dwMsaaCentroid, r_ext_framebuffer_multisample->integer,
        !!(dwMsaaCentroid & 1), !!(dwMsaaCentroid & 2));
\tDW_InitWaterShaders();''')
for family,mask in [('generic',2),('lightall',1)]:
    anchor='if (!GLSL_InitGPUShader(&tr.'+family+'Shader[i], "'+family+'"'
    replace('tr_glsl.c',anchor,'if (dwMsaaCentroid & '+str(mask)+')\n\t\t\tQ_strcat(extradefines, 1024, "#define DW_MSAA_CENTROID\\n");\n\n\t\t'+anchor)
print('PASS: exact baseline anchors; opt-in centroid only for selected shader families')
