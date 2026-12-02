"""V3B.1, applied after V3B. Exact V3A.1 shader snapshots are supplied by CI.
No change to authored animation velocities or protected graphics shaders.
"""
from pathlib import Path
import hashlib
r=Path('source/SP/code/rend2')
def edit(path,a,b):
    f=r/path
    raw=f.read_bytes(); a=a.encode('ascii'); b=b.encode('ascii')
    assert raw.count(a)==1,(path,a,raw.count(a))
    f.write_bytes(raw.replace(a,b,1))
for stage,digest in [('fp','4b90e8b8408d90d69c2cf558edb2fde50c003081960e31a14bb5ca36484cd569'),('vp','980c0fcc2d3da2a0362c72117a612bdc9cafeb7a43a422551a2fabad754a61b7')]:
    data=Path('legacy-water-'+stage+'.glsl').read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest
    (r/'glsl'/('dwwaterlegacy_'+stage+'.glsl')).write_bytes(data)
edit('../../Makefile','  $(B)/rend2/glsl/dwwater_vp.o \\','''  $(B)/rend2/glsl/dwwater_vp.o \\
  $(B)/rend2/glsl/dwwaterlegacy_fp.o \\
  $(B)/rend2/glsl/dwwaterlegacy_vp.o \\''')
edit('tr_local.h','shaderProgram_t dwWaterShader[2];','''shaderProgram_t dwWaterShader[2];
    shaderProgram_t dwWaterLegacyShader[2];''')
edit('tr_local.h','extern cvar_t *r_dwWaterEdgeFix;','''extern cvar_t *r_dwWaterEdgeFix;
extern cvar_t *r_dwWaterFlowDebug;
extern cvar_t *r_dwWaterNorway;
extern cvar_t *r_dwWaterDamNight;''')
edit('tr_init.c','cvar_t *r_dwWaterEdgeFix;','''cvar_t *r_dwWaterEdgeFix;
cvar_t *r_dwWaterFlowDebug;
cvar_t *r_dwWaterNorway;
cvar_t *r_dwWaterDamNight;''')
edit('tr_init.c','ri.Cvar_CheckRange(r_dwWaterEdgeFix,0,1,qtrue);','''ri.Cvar_CheckRange(r_dwWaterEdgeFix,0,1,qtrue);
    r_dwWaterFlowDebug=ri.Cvar_Get("r_dwWaterFlowDebug","0",0);
    ri.Cvar_CheckRange(r_dwWaterFlowDebug,0,2,qtrue);
    r_dwWaterNorway=ri.Cvar_Get("r_dwWaterNorway","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterNorway,0,1,qtrue);
    r_dwWaterDamNight=ri.Cvar_Get("r_dwWaterDamNight","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterDamNight,0,1,qtrue);''')
edit('tr_glsl.c','extern const char *fallbackShader_dwwater_fp;','''extern const char *fallbackShader_dwwater_fp;
extern const char *fallbackShader_dwwaterlegacy_vp;
extern const char *fallbackShader_dwwaterlegacy_fp;''')
edit('tr_glsl.c','''    for (k = 0; k < 2; k++)
    {
        shaderProgram_t *sp = &tr.dwWaterShader[k];
        if (!GLSL_InitGPUShaderInternal(sp, "dwwater",
            ATTR_POSITION | ATTR_NORMAL | ATTR_TEXCOORD, qtrue,
            k ? "#define DW_WATER_CUBE\\n" : "", qtrue,
            fallbackShader_dwwater_vp, fallbackShader_dwwater_fp, qtrue))''','''    for (k = 0; k < 4; k++)
    {
        qboolean legacy=k<2;
        shaderProgram_t *sp=legacy?&tr.dwWaterLegacyShader[k&1]:&tr.dwWaterShader[k&1];
        if (!GLSL_InitGPUShaderInternal(sp, legacy?"dwwaterlegacy":"dwwater",
            ATTR_POSITION | ATTR_NORMAL | ATTR_TEXCOORD, qtrue,
            (k&1) ? "#define DW_WATER_CUBE\\n" : "", qtrue,
            legacy?fallbackShader_dwwaterlegacy_vp:fallbackShader_dwwater_vp,
            legacy?fallbackShader_dwwaterlegacy_fp:fallbackShader_dwwater_fp, qtrue))''')
edit('tr_glsl.c','''        GLSL_SetUniformInt(sp, UNIFORM_SCREENIMAGEMAP, TB_SPECULARMAP);
        GLSL_SetUniformInt(sp, UNIFORM_SCREENDEPTHMAP, TB_SHADOWMAP);''','''        if (!legacy) {
            GLSL_SetUniformInt(sp, UNIFORM_SCREENIMAGEMAP, TB_SPECULARMAP);
            GLSL_SetUniformInt(sp, UNIFORM_SCREENDEPTHMAP, TB_SHADOWMAP);
        }''')
edit('tr_glsl.c','    if (!tr.dwWaterShader[0].program) return;','    if (!tr.dwWaterLegacyShader[0].program) return;')
edit('tr_glsl.c','''    ri.Printf(PRINT_ALL, "DW Water V3B READY: normal/Fresnel=%d cubemap=%d\\n",
        !!tr.dwWaterShader[0].program, !!tr.dwWaterShader[1].program);''','''    ri.Printf(PRINT_ALL,"DW Water V3B.1 READY: legacy=%d legacyCube=%d planar=%d planarCube=%d\\n",
        !!tr.dwWaterLegacyShader[0].program,!!tr.dwWaterLegacyShader[1].program,
        !!tr.dwWaterShader[0].program,!!tr.dwWaterShader[1].program);''')
edit('tr_glsl.c','GLSL_DeleteGPUShader(&tr.dwWaterShader[1]);','''GLSL_DeleteGPUShader(&tr.dwWaterShader[1]);
    GLSL_DeleteGPUShader(&tr.dwWaterLegacyShader[0]);
    GLSL_DeleteGPUShader(&tr.dwWaterLegacyShader[1]);''')
edit('tr_glsl.c','if ( r_externalGLSL->integer && Q_stricmp(name, "dwfinal") ) {','if ( r_externalGLSL->integer && Q_stricmp(name, "dwfinal") && Q_stricmp(name,"dwwaterlegacy") && Q_stricmp(name,"dwwater") ) {')
# Explicit Norway profile independent of universal flag. Keep original safety
# exclusions; accept guarded depth-writing stages and authored depth equality.
edit('tr_dw_water_policy.inc','    if (universal && (!Q_stricmp(s->name,"textures/liquids/water_calm2") ||\n        !Q_stricmp(s->name,"textures/liquids/water_norway") ||','''    if (!Q_stricmp(s->name,"textures/liquids/water_norway")) return 5;
    if (universal && (!Q_stricmp(s->name,"textures/liquids/water_calm2") ||''')
with (r/'tr_dw_water_policy.inc').open('a') as f:
    f.write('''
static inline qboolean DW_NorwaySortSafe(float sort,unsigned int bits)
{
    unsigned int blend=bits & (GLS_SRCBLEND_BITS|GLS_DSTBLEND_BITS);
    if (bits & (GLS_ATEST_BITS|GLS_DEPTHTEST_DISABLE|GLS_DEPTHFUNC_GREATER)) return qfalse;
    if (sort<SS_OPAQUE || sort>SS_BLEND6 || sort==SS_FOG || sort==SS_DECAL || sort==SS_BANNER) return qfalse;
    return blend || (bits & GLS_DEPTHMASK_TRUE);
}
''')
edit('tr_dw_water.inc','!tr.dwWaterShader[0].program ||','!tr.dwWaterLegacyShader[0].program ||')
edit('tr_dw_water.inc','    if (!p) return 0;','''    if (!p) return 0;
    if (p==5) {
        static int last=-1;
        int result=(r_dwWaterNorway && r_dwWaterNorway->integer &&
            DW_NorwaySortSafe(input->shader->sort,input->xstages[0]->stateBits));
        if (last!=result) {
            last=result;
            ri.Printf(PRINT_ALL,"DW Water V3B.1 NORWAY eligible=%d sort=%.1f state=0x%x deforms=%d\\n",
                result,input->shader->sort,input->xstages[0]->stateBits,input->shader->numDeforms);
        }
        return result?5:0;
    }''')
edit('tr_dw_water.inc','    qboolean opaque,natural;','''    qboolean opaque,natural,usePlanar=qfalse,planarRequested=qfalse,canCapture;
    shaderProgram_t *programs=tr.dwWaterLegacyShader;
    unsigned int authoredState;
    int debugFlow=r_dwWaterFlowDebug?r_dwWaterFlowDebug->integer:0;
    double priorTime;
    qboolean nightDam=qfalse;
    vec4_t planarControls={0,0,0,0};''')
edit('tr_dw_water.inc','    opaque=input->shader->sort==SS_OPAQUE;','''    authoredState=input->xstages[0]->stateBits;
    opaque=input->shader->sort==SS_OPAQUE;
    if (p==5) opaque=!(authoredState & (GLS_SRCBLEND_BITS|GLS_DSTBLEND_BITS));
    canCapture=!opaque && !(p==5 && (authoredState & (GLS_DEPTHMASK_TRUE|GLS_DEPTHFUNC_EQUAL)));
    planarRequested=r_dwWaterMode->integer==2 && r_dwWaterPlanar && r_dwWaterPlanar->integer &&
        tr.dwWaterShader[0].program;
    usePlanar=planarRequested || (debugFlow==1 && tr.dwWaterShader[0].program);
    if (usePlanar) programs=tr.dwWaterShader;
    /* RB_BeginSurface can precede an entity switch. Reconstruct the world
       batch clock from the current render command, not an entity offset.
       Preserve original shader offset/clamp semantics and scroll speed. */
    priorTime=input->shaderTime;
    input->shaderTime=backEnd.refdef.time*0.001-input->shader->timeOffset;
    if (input->shader->clampTime && input->shaderTime>=input->shader->clampTime)
        input->shaderTime=input->shader->clampTime;
    nightDam=p==3 && r_dwWaterDamNight && r_dwWaterDamNight->integer;
    planarControls[0]=nightDam?1.0f:0.0f;''')
edit('tr_dw_water.inc','    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;','''    /* Night-time Dam only; neutral dark water body, no change to normals,
       authored movement, opacity or reflected geometry. */
    if (nightDam) { tint[0]=0.020f; tint[1]=0.027f; tint[2]=0.031f; }
    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;''')
edit('tr_dw_water.inc','r_dwWaterMode->integer==2 && tr.dwWaterShader[1].program &&','r_dwWaterMode->integer==2 && programs[1].program &&')
edit('tr_dw_water.inc','if (!opaque && r_dwWaterMode->integer==2 && r_dwWaterOptics->integer==2)','if (canCapture && r_dwWaterMode->integer==2 && r_dwWaterOptics->integer==2)')
edit('tr_dw_water.inc','if (!opaque && r_dwWaterMode->integer==2 && DW_WaterCaptureScene()) {','if (canCapture && r_dwWaterMode->integer==2 && DW_WaterCaptureScene()) {')
edit('tr_dw_water.inc','    planar[3]=r_dwWaterEdgeFix && r_dwWaterEdgeFix->integer?1.0f:0.0f;','    planar[3]=usePlanar && r_dwWaterEdgeFix && r_dwWaterEdgeFix->integer?1.0f:0.0f;')
edit('tr_dw_water.inc','    if (r_dwWaterMode->integer==2 && r_dwWaterPlanar && r_dwWaterPlanar->integer &&','    if (usePlanar && planarRequested &&')
edit('tr_dw_water.inc','''    } else if (r_dwWaterMode->integer==2 && r_dwWaterPlanar && r_dwWaterPlanar->integer==2)
        planar[2]=2.0f;
    sp=&tr.dwWaterShader[cube?1:0];''','''    } else if (usePlanar && planarRequested && r_dwWaterPlanar->integer==2)
        planar[2]=2.0f;
    if (usePlanar && debugFlow==1) planar[2]=3.0f;
    /* No reflection for this view: use exact legacy program in normal mode. */
    if (usePlanar && planar[0]==0.0f && planar[2]<1.5f) {
        usePlanar=qfalse; programs=tr.dwWaterLegacyShader;
    }
    sp=&programs[cube && programs[1].program?1:0];
    if (!programs[1].program) cube=NULL;''')
edit('tr_dw_water.inc','    GLSL_SetUniformVec4(sp,UNIFORM_ENABLETEXTURES,planar);','''    if (usePlanar) {
        GLSL_SetUniformVec4(sp,UNIFORM_ENABLETEXTURES,planar);
        GLSL_SetUniformVec4(sp,UNIFORM_DIFFUSETEXMATRIX4,planarControls);
    }''')
edit('tr_dw_water.inc','''    if (opaque) GL_State(input->xstages[0]->stateBits);
    else GL_State(GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);''','''    if (opaque) GL_State(authoredState);
    else if (p==5) GL_State((authoredState & (GLS_DEPTHMASK_TRUE|GLS_DEPTHFUNC_EQUAL))|
        GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);
    else GL_State(GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);''')
edit('tr_dw_water.inc','    R_DrawElements(input->numIndexes,input->firstIndex);','''    R_DrawElements(input->numIndexes,input->firstIndex);
    /* CPU-side bounded diagnostics; no synchronous GPU readback. */
    if (debugFlow) {
        static int lastMS[6][2], lastFrame[6][2];
        static double lastTime[6][2];
        static float lastRows[6][2][4];
        int key=usePlanar?1:0, now=backEnd.refdef.time;
        float a=flowRows[0][2], b=flowRows[1][2], c=flowRows[2][2], d=flowRows[3][2];
        if (p>=1 && p<=5 && (lastMS[p][key]==0 || now<lastMS[p][key] ||
            now-lastMS[p][key]>=500) && lastFrame[p][key]!=backEnd.viewParms.frameCount) {
            ri.Printf(PRINT_ALL,"DW Water V3B.1 FLOW profile=%d program=%s frame=%d time=%.4f dt=%.4f oldTime=%.4f layers=%d uvA=%.5f,%.5f uvB=%.5f,%.5f delta=%.5f,%.5f,%.5f,%.5f uniformTime=%d normalA=%d normalB=%d\\n",
                p,usePlanar?"planar":"legacy",backEnd.viewParms.frameCount,input->shaderTime,
                input->shaderTime-lastTime[p][key],priorTime,flowLayers,
                (double)a,(double)b,(double)c,(double)d,
                (double)(a-lastRows[p][key][0]),(double)(b-lastRows[p][key][1]),
                (double)(c-lastRows[p][key][2]),(double)(d-lastRows[p][key][3]),
                sp->uniforms[UNIFORM_TIME],sp->uniforms[UNIFORM_NORMALMAP],sp->uniforms[UNIFORM_DELUXEMAP]);
            lastMS[p][key]=now; lastFrame[p][key]=backEnd.viewParms.frameCount;
            lastTime[p][key]=input->shaderTime;
            lastRows[p][key][0]=a; lastRows[p][key][1]=b; lastRows[p][key][2]=c; lastRows[p][key][3]=d;
        }
    }''')
edit('tr_dw_water.inc','DW Water V3B DRAW map=','DW Water V3B.1 DRAW map=')
edit('tr_dw_water.inc','planarFrame=%d plane=%.2f time=%.3f','planarFrame=%d plane=%.2f program=%s nightDam=%d time=%.3f')
edit('tr_dw_water.inc','(double)planar[1],(double)input->shaderTime','(double)planar[1],usePlanar?"planar":"legacy",nightDam,(double)input->shaderTime')
edit('glsl/dwwater_fp.glsl','uniform vec4 u_EnableTextures;','uniform vec4 u_DiffuseTexMatrix4; // x: night Dam fallback palette\nuniform vec4 u_EnableTextures;')
edit('glsl/dwwater_fp.glsl','    vec3 N=normalize(N0+T*slope.x+B*slope.y);','''    if (u_EnableTextures.z>2.5) {
        gl_FragColor=vec4(clamp(vec3(0.5+slope*0.5,0.5+0.25*(a.x+b.y)),0.0,1.0),1.0);
        return;
    }
    vec3 N=normalize(N0+T*slope.x+B*slope.y);''')
edit('glsl/dwwater_fp.glsl','    vec3 env=mix(vec3(0.10,0.16,0.19),vec3(0.34,0.44,0.52),clamp(R.z*0.5+0.5,0.0,1.0));','''    vec3 env=mix(vec3(0.10,0.16,0.19),vec3(0.34,0.44,0.52),clamp(R.z*0.5+0.5,0.0,1.0));
    if (u_DiffuseTexMatrix4.x>0.5)
        env=mix(vec3(0.018,0.022,0.026),vec3(0.060,0.070,0.080),clamp(R.z*0.5+0.5,0.0,1.0));''')
edit('glsl/dwwater_fp.glsl','vec2 offset=slope*0.008;','''vec3 waveWorld=T*slope.x+B*slope.y;
        vec3 forward=normalize(u_ViewForward);
        vec3 right=normalize(cross(forward,vec3(0.0,0.0,1.0))+vec3(0.00001,0.0,0.0));
        vec3 up=cross(right,forward);
        vec2 offset=vec2(dot(waveWorld,right),dot(waveWorld,up))*0.012;''')
edit('glsl/dwwater_fp.glsl','0.85*smoothstep(0.002,0.025,border)','0.65*smoothstep(0.002,0.025,border)')
# Preserve backend state across the extra pass. Actual GL state is restored
# with renderer setters, not by blindly copying GL caches. No new GPU query.
edit('tr_backend.c','''    backEnd.viewParms.isMirror=qfalse;
    backEnd.viewParms.flags=0;
}
const void\t*RB_DrawSurfs''','''}
const void\t*RB_DrawSurfs''')
edit('tr_backend.c','''const void\t*RB_DrawSurfs( const void *data ) {
\tconst drawSurfsCommand_t\t*cmd;''','''const void\t*RB_DrawSurfs( const void *data ) {
    static backEndState_t dwPlanarSavedBackend;
\tconst drawSurfsCommand_t\t*cmd;''')
edit('tr_backend.c','''\tcmd = (const drawSurfsCommand_t *)data;

\tbackEnd.refdef = cmd->refdef;''','''\tcmd = (const drawSurfsCommand_t *)data;
    if (tr.dwWaterReflectionFbo && cmd->viewParms.targetFbo==tr.dwWaterReflectionFbo)
        dwPlanarSavedBackend=backEnd;

\tbackEnd.refdef = cmd->refdef;''')
edit('tr_backend.c','''    if (tr.dwWaterReflectionFbo && cmd->viewParms.targetFbo==tr.dwWaterReflectionFbo) {
        DW_RenderPlanarView(cmd);
        return (const void *)(cmd+1);
    }''','''    if (tr.dwWaterReflectionFbo && cmd->viewParms.targetFbo==tr.dwWaterReflectionFbo) {
        mat4_t projection, modelview;
        int viewport[4], scissor[4], cull=glState.faceCulling;
        unsigned int bits=glState.glStateBits;
        qboolean vpValid=glState.viewportValid, scValid=glState.scissorValid;
        backEndCounters_t counters;
        Mat4Copy(glState.projection,projection); Mat4Copy(glState.modelview,modelview);
        Com_Memcpy(viewport,glState.viewportRect,sizeof(viewport));
        Com_Memcpy(scissor,glState.scissorRect,sizeof(scissor));
        DW_RenderPlanarView(cmd);
        counters=backEnd.pc;
        backEnd=dwPlanarSavedBackend; backEnd.pc=counters;
        GL_SetProjectionMatrix(projection); GL_SetModelviewMatrix(modelview);
        GL_State(bits);
        if (cull>=CT_FRONT_SIDED && cull<=CT_TWO_SIDED) GL_Cull(cull);
        if (vpValid) GL_Viewport(viewport[0],viewport[1],viewport[2],viewport[3]);
        if (scValid) GL_Scissor(scissor[0],scissor[1],scissor[2],scissor[3]);
        qglColorMask(!backEnd.colorMask[0],!backEnd.colorMask[1],!backEnd.colorMask[2],!backEnd.colorMask[3]);
        return (const void *)(cmd+1);
    }''')
edit('tr_main.c','''        if (!((profile==1 || profile==2) && s->sort>SS_OPAQUE) &&
            !DW_WaterSortSafe(s->sort,s->stages[0]->stateBits,s->numDeforms)) continue;''','''        if (profile==5) {
            if (!r_dwWaterNorway || !r_dwWaterNorway->integer ||
                !DW_NorwaySortSafe(s->sort,s->stages[0]->stateBits)) continue;
        } else if (!((profile==1 || profile==2) && s->sort>SS_OPAQUE) &&
            !DW_WaterSortSafe(s->sort,s->stages[0]->stateBits,s->numDeforms)) continue;''')
print('V3B.1: exact legacy program, main-world clock, separate planar program, Norway profile and dark Dam palette.')
