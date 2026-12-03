"""Patch only verified Run 46877252512 exact source, fail on every anchor mismatch."""
from pathlib import Path
import hashlib, math
root=Path('source')
r=root/'SP/code/rend2'
def replace(file, old, new):
    p=r/file
    b=p.read_bytes()
    old,new=old.encode('ascii'),new.encode('ascii')
    assert b.count(old)==1, (file,old)
    p.write_bytes(b.replace(old,new,1))

assert hashlib.sha256((root/'SOURCE_SHA256SUMS.txt').read_bytes()).hexdigest()=='5c020ecb450bfed88aa8bdb85b6e004fc228b432ee5a4a4c670718b1cacccd6c'
replace('tr_init.c','cvar_t *r_dwMaterialFidelity;', 'cvar_t *r_dwMaterialFidelity;\ncvar_t *r_dwEdgeSpecularFix;')
replace('tr_init.c','r_dwMaterialFidelity = ri.Cvar_Get("r_dwMaterialFidelity", "1", CVAR_ARCHIVE | CVAR_LATCH);',
    'r_dwMaterialFidelity = ri.Cvar_Get("r_dwMaterialFidelity", "1", CVAR_ARCHIVE | CVAR_LATCH);\n\tr_dwEdgeSpecularFix = ri.Cvar_Get("r_dwEdgeSpecularFix", "1", CVAR_LATCH);\n\tri.Cvar_CheckRange(r_dwEdgeSpecularFix, 0, 2, qtrue);')
replace('tr_local.h','extern cvar_t *r_dwMaterialFidelity;', 'extern cvar_t *r_dwMaterialFidelity;\nextern cvar_t *r_dwEdgeSpecularFix;')
replace('tr_glsl.c','Q_strcat(extradefines, 1024, "#define USE_CUBEMAP\\n");',
    '''Q_strcat(extradefines, 1024, "#define USE_CUBEMAP\\n");
                if (r_dwEdgeSpecularFix->integer == 2)
                    Q_strcat(extradefines, 1024, "#define DW_EDGE_SPECULAR_CUBE_DIAG_OFF\\n");
                else if (r_dwEdgeSpecularFix->integer == 1 && !r_pbr->integer)
                    Q_strcat(extradefines, 1024, "#define DW_EDGE_SPECULAR_FIX\\n");''')
replace('tr_shade.c','? R_Ref1ReflectionScale(pStage) : 0.0f;', '''? R_Ref1ReflectionScale(pStage) : 0.0f;

                // DW_EDGE_SPECULAR_V1: only unscaled, inferred matte legacy materials.
                // z is otherwise a boolean spec-map presence in normal LightAll rendering.
                // Negative values encode an edge-only class scale; debug modes are untouched.
                // Already accepted REF-1 classes, explicit responses, dynamic lights and
                // animated/skinned objects are deliberately excluded from this experiment.
                if (r_dwEdgeSpecularFix->integer == 1 && !r_pbr->integer &&
                    r_materialAwareReflections->integer && !r_materialDebug->integer &&
                    !r_lightmap->integer && light && !fastLight &&
                    enableTextures[3] > 0.0f && enableTextures[2] == 0.0f &&
                    !pStage->bundle[TB_SPECULARMAP].image[0] &&
                    pStage->materialSpecularSource == MATDBG_SPEC_FALLBACK &&
                    !pStage->materialExplicitResponse &&
                    pStage->materialHeuristicClass <= MATDBG_CLASS_CERAMIC &&
                    pStage->materialHeuristicClass != MATDBG_CLASS_METAL &&
                    pStage->materialHeuristicClass != MATDBG_CLASS_GLASS &&
                    pStage->materialHeuristicClass != MATDBG_CLASS_CERAMIC &&
                    !R_Ref1ReflectionEligible(pStage) &&
                    !backEnd.projection2D && !renderToCubemap &&
                    !glState.vertexAnimation && !glState.boneAnimation &&
                    input->shader->sort == SS_OPAQUE &&
                    !(input->shader->contentFlags & (CONTENTS_WATER | CONTENTS_SLIME | CONTENTS_LAVA)) &&
                    !(pStage->stateBits & (GLS_SRCBLEND_BITS | GLS_DSTBLEND_BITS | GLS_ATEST_BITS | GLS_DEPTHTEST_DISABLE)) &&
                    (!backEnd.currentEntity || !(backEnd.currentEntity->e.renderfx & (RF_FIRST_PERSON | RF_DEPTHHACK))))
                {
                    float edgeScale = CLAMP(R_Ref1ClassReflectionScale(pStage->materialHeuristicClass), 0.0f, 1.0f);
                    float edgeMax = CLAMP(r_materialReflectionMax->value, 0.0f, 1.0f);
                    enableTextures[2] = -1.0f - (edgeScale < edgeMax ? edgeScale : edgeMax);
                }''')
replace('glsl/lightall_fp.glsl','gl_FragColor.rgb += cubeLightColor * reflectance;', '''// DW_EDGE_SPECULAR_V1: retain the established frontal response and reduce
    // unscaled fallback cubemap glare only when both macro and shading normals
    // indicate a grazing view. No extra texture fetch or lighting pass.
  #if defined(DW_EDGE_SPECULAR_FIX) && !defined(USE_PBR) && !defined(USE_PBR2)
    if (u_EnableTextures.z < -0.5)
    {
        float macroNE = abs(dot(surfNormal, E)) * inversesqrt(max(dot(surfNormal, surfNormal), EPSILON));
        float edgeScale = clamp(-u_EnableTextures.z - 1.0, 0.0, 1.0);
        reflectance *= mix(edgeScale, 1.0, smoothstep(0.04, 0.32, max(NE, macroNE)));
    }
  #endif
  #if !defined(DW_EDGE_SPECULAR_CUBE_DIAG_OFF)
    gl_FragColor.rgb += cubeLightColor * reflectance;
  #endif''')

# Source-level and numerical policy checks. Runtime causality still requires owner A/B.
def factor(edge, n):
    t=max(0.,min(1.,(n-.04)/(.32-.04)))
    return edge+(1-edge)*t*t*(3-2*t)
for edge in (0.,.03,.05,.08,.1,.2,.75,1.):
    ys=[factor(edge,i/1000) for i in range(1001)]
    assert all(math.isfinite(x) and edge-1e-12<=x<=1.+1e-12 for x in ys)
    assert all(a<=b+1e-12 for a,b in zip(ys,ys[1:]))
    assert abs(ys[0]-edge)<1e-12 and abs(ys[320]-1.)<1e-12
print('PASS: exact patch anchors and 7007 bounded monotonic grazing policy samples')
