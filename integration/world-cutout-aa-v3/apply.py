"""World/brush alpha cutout AA V3: pipeline isolation from exact production; exact protected Run 47294708822."""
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
replace('tr_init.c','cvar_t *r_dwAlphaCutoutEdgeFix;', 'cvar_t *r_dwAlphaCutoutEdgeFix;\ncvar_t *r_dwWorldCutoutAA;\ncvar_t *r_dwCutoutPipeline;')
replace('tr_local.h','extern cvar_t *r_dwAlphaCutoutEdgeFix;', 'extern cvar_t *r_dwAlphaCutoutEdgeFix;\nextern cvar_t *r_dwWorldCutoutAA;\nextern cvar_t *r_dwCutoutPipeline;')
replace('tr_init.c','ri.Cvar_CheckRange(r_dwAlphaCutoutEdgeFix, 0, 1, qtrue);',
        'ri.Cvar_CheckRange(r_dwAlphaCutoutEdgeFix, 0, 1, qtrue);\n\tr_dwWorldCutoutAA = ri.Cvar_Get("r_dwWorldCutoutAA", "1", CVAR_ARCHIVE);\n\tri.Cvar_CheckRange(r_dwWorldCutoutAA, 0, 3, qtrue);\n\tr_dwCutoutPipeline = ri.Cvar_Get("r_dwCutoutPipeline", "0", CVAR_TEMP);\n\tri.Cvar_CheckRange(r_dwCutoutPipeline, 0, 3, qtrue);')
replace('tr_local.h','void R_DWTextureInfoV24_f(void);',
        'void R_DWTextureInfoV24_f(void);\nqboolean R_DWWorldCutoutStageEligible(const shader_t *shader, const shaderStage_t *stage, int stageIndex);\nvoid R_DWWorldCutoutTracePick(int shaderIndex);')
replace('tr_shade.c','static void RB_IterateStagesGeneric( shaderCommands_t *input )', '''// DW_WORLD_CUTOUT_AA_V3: independent of the accepted model A2C path.
 // Only the first depth-writing binary alpha stage is eligible. Later
 // stages must depth-test equal so their color cannot fill cutout holes.
qboolean R_DWWorldCutoutStageEligible(const shader_t *shader, const shaderStage_t *s, int stageIndex)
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

// Opt-in bounded runtime trace: dw_tex_info arms the selected material.
// Both modes and passes get at most one line per stage. No draw calls.
static int dwWorldCutoutTraceShader=-1;
static unsigned int dwWorldCutoutTraceSeen[4][4][2];
static unsigned int dwCutoutSkipSeen;
static qboolean DW_CutoutPipelineTarget(void)
{
    return dwWorldCutoutTraceShader>=0 && tess.shader &&
        tess.shader->index==dwWorldCutoutTraceShader && tess.xstages[0] &&
        DW_WorldCutoutEntity() && R_DWWorldCutoutStageEligible(tess.shader,tess.xstages[0],0) &&
        tr.msaaResolveFbo && glState.currentFBO==tr.renderFbo &&
        !backEnd.ssgiEntityDepthFill && !backEnd.projection2D &&
        !backEnd.viewParms.isPortal && !backEnd.viewParms.isMirror &&
        !(backEnd.viewParms.flags & (VPF_SHADOWMAP | VPF_DEPTHSHADOW)) &&
        !(backEnd.refdef.rdflags & (RDF_NOWORLDMODEL | RDF_SKYBOXPORTAL | RDF_DRAWINGSKY));
}
void R_DWWorldCutoutTracePick(int shaderIndex)
{
    dwWorldCutoutTraceShader=shaderIndex;
    dwCutoutSkipSeen=0;
    Com_Memset(dwWorldCutoutTraceSeen,0,sizeof(dwWorldCutoutTraceSeen));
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
            dwWorldA2CMode=r_dwWorldCutoutAA->integer;
            if (dwWorldA2CMode==3 && !FBO_DWCutoutSampleShadingAvailable()) dwWorldA2CMode=2;
        }
''')
replace('tr_shade.c','\t\tGLSL_BindProgram(sp);\n\t\tR_FST1ApplyGenericStage(pStage, sp);','''        if (dwWorldCutoutTraceShader >= 0 && tess.shader &&
            tess.shader->index == dwWorldCutoutTraceShader &&
            !backEnd.ssgiEntityDepthFill && !backEnd.projection2D &&
            glState.currentFBO == tr.renderFbo && !backEnd.viewParms.isPortal &&
            !(backEnd.viewParms.flags & (VPF_SHADOWMAP | VPF_DEPTHSHADOW))) {
            int mode=r_dwWorldCutoutAA ? Com_Clamp(0,3,r_dwWorldCutoutAA->integer) : 0;
            int depth=!!backEnd.depthFill;
            int pipeline=r_dwCutoutPipeline ? Com_Clamp(0,3,r_dwCutoutPipeline->integer):0;
            unsigned int bit=1u << stage;
            if (!(dwWorldCutoutTraceSeen[pipeline][mode][depth] & bit)) {
                dwWorldCutoutTraceSeen[pipeline][mode][depth] |= bit;
                ri.Printf(PRINT_ALL,
                    "DW_WORLD_CUTOUT_AA_V3 DRAW shader=%s stage=%d mode=%d pass=%s worldBrush=%d eligible=%d a2c=%d effectiveMode=%d alphaUniform=%d program=%s state=0x%x pipeline=%d programId=%u tcGen=%d texMods=%d dlightBits=0x%x pshadowBits=0x%x\\n",
                    tess.shader->name,stage,mode,depth?"depth":"color",
                    DW_WorldCutoutEntity(),R_DWWorldCutoutStageEligible(tess.shader,pStage,stage),
                    dwA2C && dwWorldA2CMode!=3,dwWorldA2CMode,dwWorldA2CMode==2?5:(dwA2C && dwWorldA2CMode!=3?4:3),sp->name,(unsigned)pStage->stateBits,pipeline,(unsigned)sp->program,pStage->bundle[0].tcGen,pStage->bundle[0].numTexMods,(unsigned)tess.dlightBits,(unsigned)tess.pshadowBits);
            }
        }
\t\tGLSL_BindProgram(sp);
\t\tR_FST1ApplyGenericStage(pStage, sp);''')
replace('tr_texture_ai_b2_v24.inc','    if (s_dwtrv2.count <= 0) {','''    // Actual loaded material stage state (not inferred from texture names).
    R_IssuePendingRenderCommands();
    if (s_dwtr.shader) {
        int i;
        shader_t *sh=s_dwtr.shader;
        int worldBrush=!Q_stricmp(s_dwtrv24PickSource,"WORLD") ||
                       !Q_stricmp(s_dwtrv24PickSource,"BRUSH");
        ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 MATERIAL shader=%s source=%s sort=%g stages=%d mode=%d masterA2C=%d msaaFbo=%d\\n",
            sh->name,s_dwtrv24PickSource,sh->sort,sh->numUnfoggedPasses,
            r_dwWorldCutoutAA->integer,r_dwA2C->integer,!!tr.msaaResolveFbo);
        for (i=0;i<sh->numUnfoggedPasses && i<MAX_SHADER_STAGES;++i) {
            shaderStage_t *s=sh->stages[i];
            unsigned a;
            if (!s) continue;
            a=s->stateBits & GLS_ATEST_BITS;
            ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 STAGE %d alphaTest=%s depthWrite=%d blend=0x%x depthEqual=%d alphaGen=%d family=%s permutation=%d materialEligible=%d worldBrush=%d vertexAlpha=%d surfaceFlags=0x%x contentFlags=0x%x sky=%d portal=%d polyOffset=%d lightmap0=%d\\n",
                i,a==GLS_ATEST_GE_80?"GE128":a==GLS_ATEST_GT_0?"GT0":a==GLS_ATEST_LT_80?"LT128":"NONE",
                !!(s->stateBits & GLS_DEPTHMASK_TRUE),
                (unsigned)(s->stateBits & (GLS_SRCBLEND_BITS | GLS_DSTBLEND_BITS)),
                !!(s->stateBits & GLS_DEPTHFUNC_EQUAL),s->alphaGen,
                s->glslShaderGroup==tr.lightallShader?"LightAll":"Generic",
                s->glslShaderIndex,R_DWWorldCutoutStageEligible(sh,s,i),worldBrush,
                s->alphaGen==AGEN_VERTEX,(unsigned)sh->surfaceFlags,(unsigned)sh->contentFlags,
                sh->isSky,sh->isPortal,sh->polygonOffset,s->bundle[0].isLightmap);
        }
        R_DWWorldCutoutTracePick(sh->index);
    }
    if (s_dwtrv2.count <= 0) {''')
print('PASS: protected hashes, legacy model path untouched, isolated world/brush coverage and bounded material trace')

# The protected mode 4 remains untouched; mode 5 is confined to new WORLD/BRUSH branch.
replace('tr_shade.c','qboolean dwA2C = qfalse; // DARKWOLF_CAS_A2C_LUT_V01',
        'qboolean dwA2C = qfalse; // DARKWOLF_CAS_A2C_LUT_V01\n\t\tint dwWorldA2CMode=0;')
replace('tr_shade.c','GLSL_SetUniformInt(sp, UNIFORM_ALPHATEST, dwA2C ? 4 : 3);',
        'GLSL_SetUniformInt(sp, UNIFORM_ALPHATEST, dwWorldA2CMode==2 ? 5 : (dwA2C && dwWorldA2CMode!=3 ? 4 : 3));')
replace('tr_shade.c','\t\tif (dwA2C)\n\t\t\tqglEnable(GL_SAMPLE_ALPHA_TO_COVERAGE);\n\t\tR_DrawElements(input->numIndexes, input->firstIndex);\n\t\tif (dwA2C)\n\t\t\tqglDisable(GL_SAMPLE_ALPHA_TO_COVERAGE);',
        '''        if (dwWorldA2CMode==3)
            FBO_DWCutoutSampleShadingBegin();
        else if (dwA2C)
            qglEnable(GL_SAMPLE_ALPHA_TO_COVERAGE);
        R_DrawElements(input->numIndexes, input->firstIndex);
        if (dwWorldA2CMode==3)
            FBO_HDRMSAAUpdateSelectiveSampleShading(glState.glStateBits);
        else if (dwA2C)
            qglDisable(GL_SAMPLE_ALPHA_TO_COVERAGE);''')
replace('tr_fbo.h','void FBO_HDRMSAAUpdateSelectiveSampleShading(unsigned long stateBits);',
        'void FBO_HDRMSAAUpdateSelectiveSampleShading(unsigned long stateBits);\nqboolean FBO_DWCutoutSampleShadingAvailable(void);\nvoid FBO_DWCutoutSampleShadingBegin(void);')
replace('tr_fbo.c','void FBO_HDRMSAAUpdateSelectiveSampleShading(unsigned long stateBits)',
        '''// Scoped diagnostic: actual sample-frequency hard alpha test, never fake blend state.
qboolean FBO_DWCutoutSampleShadingAvailable(void)
{
    if (!tr.renderFbo || !tr.msaaResolveFbo || glState.currentFBO != tr.renderFbo ||
        !FBO_HDRMSAASampleShadingSupported()) return qfalse;
    FBO_HDRMSAALoadSampleShadingProc();
    return s_hdrMsaaMinSampleShading ? qtrue : qfalse;
}

void FBO_DWCutoutSampleShadingBegin(void)
{
    if (!FBO_DWCutoutSampleShadingAvailable()) return;
    if (!s_hdrMsaaSampleShadingEnabled) {
        qglEnable(GL_SAMPLE_SHADING_ARB);
        s_hdrMsaaMinSampleShading(1.0f);
        s_hdrMsaaSampleShadingEnabled=qtrue;
    }
}

void FBO_HDRMSAAUpdateSelectiveSampleShading(unsigned long stateBits)''')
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
print('PASS: protected model mode 4 unchanged; mode 2 adaptive A2C; mode 3 scoped sample-frequency hard test')

# Isolate selected material only. Do not touch its shadow / reflection / SSGI-mask views.
replace('tr_shade.c','\t\tif (backEnd.depthFill)\n\t\t{\n\t\t\tif (pStage->glslShaderGroup == tr.lightallShader)',
        '''        if (backEnd.depthFill && r_dwCutoutPipeline && (r_dwCutoutPipeline->integer & 1) && DW_CutoutPipelineTarget()) {
            if (!(dwCutoutSkipSeen & 1)) {
                dwCutoutSkipSeen |= 1;
                ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 ISOLATE selected depth omitted; color writes depth normally\\n");
            }
            break;
        }
\t\tif (backEnd.depthFill)
\t\t{
\t\t\tif (pStage->glslShaderGroup == tr.lightallShader)''')
# The actual material has permutation 0, so both legacy projected and forward routes matter.
replace('tr_shade.c','\t\tif (tess.shader->numUnfoggedPasses == 1 && tess.xstages[0]->glslShaderGroup == tr.lightallShader\n\t\t\t&& (tess.xstages[0]->glslShaderIndex & LIGHTDEF_LIGHTTYPE_MASK) && r_dlightMode->integer)\n\t\t{\n\t\t\tForwardDlight();\n\t\t}\n\t\telse\n\t\t{\n\t\t\tProjectDlightTexture();\n\t\t}',
        '''        if (DW_CutoutPipelineTarget() && r_dwCutoutPipeline && (r_dwCutoutPipeline->integer & 2)) {
            if (!(dwCutoutSkipSeen & 2)) {
                dwCutoutSkipSeen |= 2;
                ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 ISOLATE selected additive dlight omitted bits=0x%x\\n",(unsigned)tess.dlightBits);
            }
        } else if (tess.shader->numUnfoggedPasses == 1 && tess.xstages[0]->glslShaderGroup == tr.lightallShader
\t\t\t&& (tess.xstages[0]->glslShaderIndex & LIGHTDEF_LIGHTTYPE_MASK) && r_dlightMode->integer)
\t\t{
            if (DW_CutoutPipelineTarget() && !(dwCutoutSkipSeen & 4)) {
                dwCutoutSkipSeen |= 4;
                ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 DLIGHT route=ForwardDlight bits=0x%x\\n",(unsigned)tess.dlightBits);
            }
\t\t\tForwardDlight();
\t\t}
\t\telse
\t\t{
            if (DW_CutoutPipelineTarget() && !(dwCutoutSkipSeen & 8)) {
                dwCutoutSkipSeen |= 8;
                ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 DLIGHT route=ProjectDlightTexture bits=0x%x\\n",(unsigned)tess.dlightBits);
            }
\t\t\tProjectDlightTexture();
\t\t}''')
# Inspect source alpha and a simulated box-filter mip chain, never mutate the live image.
replace('tr_texture_ai_b2_v24.inc','        R_DWWorldCutoutTracePick(sh->index);',
        '''        R_DWWorldCutoutTracePick(sh->index);
        if (sh->stages[0] && sh->stages[0]->bundle[0].image[0]) {
            image_t *im=sh->stages[0]->bundle[0].image[0];
            byte *pic=NULL;
            int w=0,h=0,mips=0,level=0;
            GLenum fmt;
            ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 IMAGE name=%s uploaded=%dx%d flags=0x%x format=0x%x mipmap=%d\\n",
                im->imgName,im->uploadWidth,im->uploadHeight,(unsigned)im->flags,(unsigned)im->internalFormat,!!(im->flags & IMGFLAG_MIPMAP));
            R_LoadImage(im->imgName,&pic,&w,&h,&fmt,&mips);
            if (pic && fmt==GL_RGBA8 && w>0 && h>0 && w<=4096 && h<=4096 &&
                !(w & (w-1)) && !(h & (h-1))) {
                for (;;) {
                    unsigned int n=(unsigned)(w*h),k,covered=0,partial=0;
                    double sum=0.0;
                    int x,y,nw,nh;
                    for(k=0;k<n;++k) {
                        unsigned int a=pic[k*4+3];
                        covered+=a>=128;
                        partial+=a>0 && a<255;
                        sum+=a;
                    }
                    ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 SOURCE_BOX_ESTIMATE level=%d size=%dx%d coverageGE128=%.6f meanAlpha=%.6f partial=%.6f\\n",
                        level,w,h,(double)covered/n,sum/(255.0*n),(double)partial/n);
                    if(w==1 && h==1) break;
                    nw=MAX(w/2,1); nh=MAX(h/2,1);
                    for(y=0;y<nh;++y) for(x=0;x<nw;++x) {
                        unsigned int a=pic[(2*y*w+2*x)*4+3];
                        unsigned int b=pic[(2*y*w+MIN(2*x+1,w-1))*4+3];
                        unsigned int c=pic[(MIN(2*y+1,h-1)*w+2*x)*4+3];
                        unsigned int d=pic[(MIN(2*y+1,h-1)*w+MIN(2*x+1,w-1))*4+3];
                        pic[(y*nw+x)*4+3]=(byte)((a+b+c+d+2)/4);
                    }
                    w=nw; h=nh; ++level;
                }
            } else {
                ri.Printf(PRINT_ALL,"DW_WORLD_CUTOUT_AA_V3 SOURCE_BOX_ESTIMATE unavailable (non-RGBA8 or unsupported size)\\n");
            }
            if(pic) ri.Free(pic);
        }''')
print('PASS: isolated selected-material depth and additive controls; source-only coverage histogram; no live texture mutation')
