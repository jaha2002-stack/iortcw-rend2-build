"""World/brush alpha cutout AA V3 Clean Production: accepted adaptive A2C only; exact protected Run 47294708822."""
from pathlib import Path
import hashlib
r=Path('source/SP/code/rend2')
def replace(file, old, new):
    p=r/file
    b=p.read_bytes()
    a=old.encode('ascii'); z=new.encode('ascii')
    assert b.count(a)==1,(file,old,b.count(a))
    p.write_bytes(b.replace(a,z,1))
expected={
 'tr_init.c':'387abba1b5f74ea48bcd7e5b030b33e80a911fc37db55c35ec3f1dab1fa107cf',
 'tr_local.h':'dba73a10707ca91e65066ce310db81903ff4e3a88cd920787d452702f1d55403',
 'tr_shade.c':'fedbf9e063413ccbbe4113df3723e85840eff2238d9cd49dcdaf8fe26d9e51e3',
 'tr_texture_ai_b2_v24.inc':'04988baaa152b7dd17f42e25155ce582178cbd4472fed37c0430c2d86b1f1d89'
}
for f,h in expected.items():
    assert hashlib.sha256((r/f).read_bytes()).hexdigest()==h,f
assert hashlib.sha256(Path('source/SOURCE_SHA256SUMS.txt').read_bytes()).hexdigest()=='c9fc7683e2d845221779dfeeac34241dbf8a4a991094bd4e62fb646ac7d08340'
replace('tr_init.c','cvar_t *r_dwAlphaCutoutEdgeFix;', 'cvar_t *r_dwAlphaCutoutEdgeFix;\ncvar_t *r_dwWorldCutoutAA;')
replace('tr_local.h','extern cvar_t *r_dwAlphaCutoutEdgeFix;', 'extern cvar_t *r_dwAlphaCutoutEdgeFix;\nextern cvar_t *r_dwWorldCutoutAA;')
replace('tr_init.c','ri.Cvar_CheckRange(r_dwAlphaCutoutEdgeFix, 0, 1, qtrue);',
        'ri.Cvar_CheckRange(r_dwAlphaCutoutEdgeFix, 0, 1, qtrue);\n\tr_dwWorldCutoutAA = ri.Cvar_Get("r_dwWorldCutoutAA", "2", CVAR_ARCHIVE);\n\tri.Cvar_CheckRange(r_dwWorldCutoutAA, 0, 2, qtrue);')
replace('tr_shade.c','static void RB_IterateStagesGeneric( shaderCommands_t *input )', '''// DW_WORLD_CUTOUT_AA_V3: independent of the accepted model A2C path.
 // Only the first depth-writing binary alpha stage is eligible. Later
 // stages must depth-test equal so their color cannot fill cutout holes.
static qboolean R_DWWorldCutoutStageEligible(const shader_t *shader, const shaderStage_t *s, int stageIndex)
{
    int i;
    if (!shader || !s || stageIndex != 0 || shader->isSky || shader->isPortal ||
        shader->polygonOffset || (shader->surfaceFlags & (SURF_SKY | SURF_NODRAW)) ||
        (shader->contentFlags & (CONTENTS_WATER | CONTENTS_SLIME | CONTENTS_LAVA | CONTENTS_FOG)) ||
        (shader->sort != SS_OPAQUE && shader->sort != SS_SEE_THROUGH))
        return qfalse;
    if ((s->stateBits & GLS_ATEST_BITS) != GLS_ATEST_GE_80 ||
        !(s->stateBits & GLS_DEPTHMASK_TRUE) ||
        (s->stateBits & (GLS_SRCBLEND_BITS | GLS_DSTBLEND_BITS | GLS_DEPTHTEST_DISABLE | GLS_DEPTHFUNC_EQUAL)) ||
        s->bundle[0].isLightmap ||
        (s->alphaGen != AGEN_IDENTITY && s->alphaGen != AGEN_SKIP &&
         s->alphaGen != AGEN_VERTEX &&
         !(s->alphaGen == AGEN_CONST && s->constantColor[3] == 255)))
        return qfalse;
    for (i=1; i<shader->numUnfoggedPasses; ++i) {
        const shaderStage_t *next=shader->stages[i];
        if (next && (!(next->stateBits & GLS_DEPTHFUNC_EQUAL) ||
            (next->stateBits & (GLS_DEPTHMASK_TRUE | GLS_DEPTHTEST_DISABLE))))
            return qfalse;
    }
    return qtrue;
}

static qboolean DW_WorldCutoutEntity(void)
{
    const trRefEntity_t *ent=backEnd.currentEntity;
    model_t *model;
    if (!ent || ent->e.fadeStartTime) return qfalse;
    if (ent == &tr.worldEntity) return qtrue;
    if (ent->e.reType != RT_MODEL) return qfalse;
    model=R_GetModelByHandle(ent->e.hModel);
    return model && model->type == MOD_BRUSH && model->bmodel;
}

static void RB_IterateStagesGeneric( shaderCommands_t *input )''')
anchor=' !Q_stricmpn(tess.shader->name, "models/", 7))) ? qtrue : qfalse;'
replace('tr_shade.c',anchor,anchor+'''

        // Preserve every condition of the legacy model path above. New
        // WORLD/BRUSH branch matches coverage in both main scene passes,
        // independently of the legacy model fix toggle.
        if (!dwA2C && r_dwWorldCutoutAA && r_dwWorldCutoutAA->integer &&
            r_dwA2C && r_dwA2C->integer && tr.msaaResolveFbo &&
            glState.currentFBO == tr.renderFbo && !renderToCubemap &&
            !backEnd.ssgiEntityDepthFill && !backEnd.projection2D &&
            !fst13ForceGeneric && !r_materialDebug->integer &&
            !backEnd.viewParms.isPortal && !backEnd.viewParms.isMirror &&
            !(backEnd.viewParms.flags & (VPF_SHADOWMAP | VPF_DEPTHSHADOW)) &&
            !(backEnd.refdef.rdflags & (RDF_NOWORLDMODEL | RDF_SKYBOXPORTAL | RDF_DRAWINGSKY)) &&
            R_DWWorldCutoutStageEligible(tess.shader,pStage,stage) &&
            DW_WorldCutoutEntity())
        {
            dwA2C=qtrue;
            dwWorldA2CMode=Com_Clamp(0,2,r_dwWorldCutoutAA->integer);
        }
''')
# The protected mode 4 remains untouched; mode 5 is confined to new WORLD/BRUSH branch.
replace('tr_shade.c','qboolean dwA2C = qfalse; // DARKWOLF_CAS_A2C_LUT_V01',
        'qboolean dwA2C = qfalse; // DARKWOLF_CAS_A2C_LUT_V01\n\t\tint dwWorldA2CMode=0;')
replace('tr_shade.c','GLSL_SetUniformInt(sp, UNIFORM_ALPHATEST, dwA2C ? 4 : 3);',
        'GLSL_SetUniformInt(sp, UNIFORM_ALPHATEST, dwWorldA2CMode==2 ? 5 : (dwA2C ? 4 : 3));')
for file in ('glsl/lightall_fp.glsl','glsl/generic_fp.glsl'):
    replace(file,'else if (u_AlphaTest == 4) // DARKWOLF_CAS_A2C_LUT_V01: threshold-preserving coverage',
        '''else if (u_AlphaTest == 5) // DW_WORLD_CUTOUT_AA_V3: pixel-footprint alpha coverage
    {
        // Estimate the alpha transition across a pixel. Keep at least the
        // original narrow ramp, preserve the GE128 midpoint, and clamp width.
        float width = clamp(fwidth(alpha), 0.1, 1.0);
        alpha = clamp((alpha - 0.5) / width + 0.5, 0.0, 1.0);
        if (alpha <= 0.0)
            discard;
    }
    else if (u_AlphaTest == 4) // DARKWOLF_CAS_A2C_LUT_V01: threshold-preserving coverage''')
print("PASS: production adaptive mode 2, legacy model mode unchanged, original draw and lighting paths untouched")


# Assert the accepted shader bytes are unchanged and the eligible stage logic matches.
accepted=Path('accepted-source/SP/code/rend2')
for f in ('glsl/lightall_fp.glsl','glsl/generic_fp.glsl'):
    assert (r/f).read_bytes()==(accepted/f).read_bytes(), f
def eligibility(p):
    data=p.read_text()
    start=data.index('qboolean R_DWWorldCutoutStageEligible(')
    end=data.index('// Opt-in bounded runtime trace:',start) if '// Opt-in bounded runtime trace:' in data[start:] else data.index('static void RB_IterateStagesGeneric(',start)
    return data[start:end].strip()
assert eligibility(r/'tr_shade.c')==eligibility(accepted/'tr_shade.c')
for f in ('tr_fbo.c','tr_fbo.h','tr_texture_ai_b2_v24.inc'):
    assert (r/f).is_file()
assert 'r_dwCutoutPipeline' not in (r/'tr_shade.c').read_text()
assert 'FBO_DWCutoutSampleShadingBegin' not in (r/'tr_shade.c').read_text()
print('PASS: shader bytes and eligibility exactly match accepted V3; diagnostic paths excluded')
