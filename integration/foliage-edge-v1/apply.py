"""Verified source-only candidate; no material/GLSL/default changes to existing effects."""
from pathlib import Path
import hashlib
r=Path('source/SP/code/rend2')
def replace(file, old, new):
    p=r/file
    b=p.read_bytes()
    a=old.encode('ascii'); z=new.encode('ascii')
    assert b.count(a)==1,(file,old)
    p.write_bytes(b.replace(a,z,1))
expected={
 'tr_init.c':'848c45a7f11f88a8e44ce3fa19c90990bba174a148d8da48c12f91653fc5043c',
 'tr_local.h':'fdb9ae7148411a49ef967e6faeb7c57042634057a2f6d83c7df7dd19e7f819d5',
 'tr_shade.c':'7c50caf1f1894151e9f1abd1f1a17fd3c187b8fe2b7e196430fd33db5768c8ef'
}
for f,h in expected.items():
    assert hashlib.sha256((r/f).read_bytes()).hexdigest()==h,f
assert hashlib.sha256(Path('source/SOURCE_SHA256SUMS.txt').read_bytes()).hexdigest()=='5ceff4b3596cd0ae0d56b07824f5dd01aa9cd384b64109c44d6adbbf5876f805'
replace('tr_init.c','cvar_t *r_dwA2C;', 'cvar_t *r_dwA2C;\ncvar_t *r_dwFoliageEdgeFix;')
replace('tr_local.h','extern cvar_t *r_dwA2C;', 'extern cvar_t *r_dwA2C;\nextern cvar_t *r_dwFoliageEdgeFix;')
replace('tr_init.c','ri.Cvar_CheckRange(r_dwA2C, 0, 1, qtrue);',
        'ri.Cvar_CheckRange(r_dwA2C, 0, 1, qtrue);\n\tr_dwFoliageEdgeFix = ri.Cvar_Get("r_dwFoliageEdgeFix", "3", CVAR_ARCHIVE);\n\tri.Cvar_CheckRange(r_dwFoliageEdgeFix, 0, 3, qtrue);')
replace('tr_shade.c','static void ForwardDlight( void ) {', '''// DW_FOLIAGE_EDGE_V1: use existing material classifier and cutout state,
 // not map names or transparent/blended effects.
static qboolean DW_FoliageCutout(const shaderStage_t *s)
{
    return s && s->materialHeuristicClass == MATDBG_CLASS_ORGANIC &&
        (s->stateBits & GLS_ATEST_BITS) &&
        (s->stateBits & GLS_DEPTHMASK_TRUE) &&
        !(s->stateBits & (GLS_SRCBLEND_BITS | GLS_DSTBLEND_BITS | GLS_DEPTHTEST_DISABLE));
}

static qboolean DW_FoliageMainView(void)
{
    return !backEnd.projection2D && !backEnd.ssgiEntityDepthFill &&
        !(backEnd.viewParms.flags & (VPF_SHADOWMAP | VPF_DEPTHSHADOW)) &&
        (!backEnd.currentEntity || !backEnd.currentEntity->e.fadeStartTime);
}

// Preserve the existing A2C eligibility; match its alpha threshold in the
// additive pass without enabling a second independent sample coverage mask.
static int DW_FoliageForwardAlpha(const shaderStage_t *s)
{
    if (!r_dwFoliageEdgeFix || !(r_dwFoliageEdgeFix->integer & 2) ||
        !DW_FoliageCutout(s) || !DW_FoliageMainView())
        return 0;
    switch (s->stateBits & GLS_ATEST_BITS)
    {
        case GLS_ATEST_GT_0: return 1;
        case GLS_ATEST_LT_80: return 2;
        case GLS_ATEST_GE_80:
            if (r_dwA2C && r_dwA2C->integer && tr.msaaResolveFbo &&
                glState.currentFBO == tr.renderFbo && backEnd.currentEntity &&
                backEnd.currentEntity != &tr.worldEntity && tess.shader &&
                !Q_stricmpn(tess.shader->name, "models/", 7))
                return 4;
            return 3;
        default: return 0;
    }
}

static void ForwardDlight( void ) {''')
replace('tr_shade.c','GL_State( GLS_SRCBLEND_ONE | GLS_DSTBLEND_ONE | GLS_DEPTHFUNC_EQUAL );\n\t\tGLSL_SetUniformInt(sp, UNIFORM_ALPHATEST, 0);',
        'GL_State( GLS_SRCBLEND_ONE | GLS_DSTBLEND_ONE | GLS_DEPTHFUNC_EQUAL );\n\t\tGLSL_SetUniformInt(sp, UNIFORM_ALPHATEST, DW_FoliageForwardAlpha(pStage));')
replace('tr_shade.c','!backEnd.depthFill && !backEnd.ssgiEntityDepthFill &&\n\t\t\t!backEnd.projection2D && !fst13ForceGeneric &&',
        '''(!backEnd.depthFill || (r_dwFoliageEdgeFix && (r_dwFoliageEdgeFix->integer & 1) &&
                DW_FoliageCutout(pStage) && DW_FoliageMainView())) &&
            !backEnd.ssgiEntityDepthFill &&
\t\t\t!backEnd.projection2D && !fst13ForceGeneric &&''')
print('PASS: exact anchors; isolated organic cutout depth/A2C and forward-light alpha guard')
