"""V3B first planar geometry test. Apply after verified V3A.1.
Reuse the main visible draw list, but rasterize it from a true reflected
camera into independent HDR/D24 textures. Never recurse or generate shared
shadow/SSGI/flare buffers. Coverage beyond the main draw list is not claimed.
"""
from pathlib import Path
r=Path('source/SP/code/rend2')
def edit(path,a,b):
    p=r/path
    raw=p.read_bytes(); a=a.encode('ascii'); b=b.encode('ascii')
    assert raw.count(a)==1,(path,a,raw.count(a))
    p.write_bytes(raw.replace(a,b,1))

edit('tr_local.h','extern cvar_t *r_dwWaterDamRipple;','''extern cvar_t *r_dwWaterDamRipple;
extern cvar_t *r_dwWaterPlanar;
extern cvar_t *r_dwWaterPlanarQuality;
extern cvar_t *r_dwWaterEdgeFix;''')
edit('tr_init.c','cvar_t *r_dwWaterDamRipple;','''cvar_t *r_dwWaterDamRipple;
cvar_t *r_dwWaterPlanar;
cvar_t *r_dwWaterPlanarQuality;
cvar_t *r_dwWaterEdgeFix;''')
edit('tr_init.c','ri.Cvar_CheckRange(r_dwWaterDamRipple,0,1,qtrue);','''ri.Cvar_CheckRange(r_dwWaterDamRipple,0,1,qtrue);
    r_dwWaterPlanar=ri.Cvar_Get("r_dwWaterPlanar","0",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterPlanar,0,2,qtrue);
    r_dwWaterPlanarQuality=ri.Cvar_Get("r_dwWaterPlanarQuality","2",CVAR_ARCHIVE|CVAR_LATCH);
    ri.Cvar_CheckRange(r_dwWaterPlanarQuality,1,3,qtrue);
    r_dwWaterEdgeFix=ri.Cvar_Get("r_dwWaterEdgeFix","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterEdgeFix,0,1,qtrue);''')
edit('tr_local.h','FBO_t *dwWaterSceneFbo;','''FBO_t *dwWaterSceneFbo;
    image_t *dwWaterReflectionColor, *dwWaterReflectionDepth;
    FBO_t *dwWaterReflectionFbo;
    int dwWaterReflectionQueuedFrame, dwWaterReflectionFrame, dwWaterReflectionScene;
    qboolean dwWaterReflectionQueued, dwWaterReflectionValid;
    float dwWaterReflectionPlane;''')
edit('tr_image.c','        /* Dedicated attachments; never sample the currently bound scene FBO. */','''        /* Independent single-sample reflection target; no shared scene attachments.
           Quality 1=quarter, 2=half, 3=full linear resolution. */
        {
            int divisor=r_dwWaterPlanarQuality->integer==1?4:r_dwWaterPlanarQuality->integer==2?2:1;
            int rw=MAX(1,width/divisor), rh=MAX(1,height/divisor);
            tr.dwWaterReflectionColor=R_CreateImage("*dwWaterReflectionColor",NULL,rw,rh,IMGTYPE_COLORALPHA,
                IMGFLAG_NO_COMPRESSION|IMGFLAG_CLAMPTOEDGE,hdrFormat);
            tr.dwWaterReflectionDepth=R_CreateImage("*dwWaterReflectionDepth",NULL,rw,rh,IMGTYPE_COLORALPHA,
                IMGFLAG_NO_COMPRESSION|IMGFLAG_CLAMPTOEDGE,GL_DEPTH_COMPONENT24);
            qglTextureParameterfEXT(tr.dwWaterReflectionDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
            qglTextureParameterfEXT(tr.dwWaterReflectionDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
            qglTextureParameterfEXT(tr.dwWaterReflectionDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_COMPARE_MODE,GL_NONE);
        }
        /* Dedicated attachments; never sample the currently bound scene FBO. */''')
edit('tr_fbo.c','    /* Separate, single-sample same-size color/depth capture for legal MSAA blit.','''    if (tr.renderFbo && tr.dwWaterReflectionColor && tr.dwWaterReflectionDepth) {
        FBO_t *f=FBO_Create("_dwWaterReflection",tr.dwWaterReflectionColor->width,tr.dwWaterReflectionColor->height);
        FBO_AttachImage(f,tr.dwWaterReflectionColor,GL_COLOR_ATTACHMENT0,0);
        FBO_AttachImage(f,tr.dwWaterReflectionDepth,GL_DEPTH_ATTACHMENT,0);
        if (R_CheckFBO(f)) tr.dwWaterReflectionFbo=f;
        ri.Printf(PRINT_ALL,"DW Water V3B reflection FBO=%d size=%dx%d singleSample=1\\n",
            !!tr.dwWaterReflectionFbo,f->width,f->height);
    }
    /* Separate, single-sample same-size color/depth capture for legal MSAA blit.''')
edit('tr_glsl.c','        GLSL_SetUniformInt(sp, UNIFORM_DIFFUSEMAP, TB_DIFFUSEMAP);','''        GLSL_SetUniformInt(sp, UNIFORM_SCREENIMAGEMAP, TB_SPECULARMAP);
        GLSL_SetUniformInt(sp, UNIFORM_SCREENDEPTHMAP, TB_SHADOWMAP);
        GLSL_SetUniformInt(sp, UNIFORM_DIFFUSEMAP, TB_DIFFUSEMAP);''')
edit('tr_glsl.c','DW Water V3A.1 READY:','DW Water V3B READY:')
# Camera setup is pure and native-testable. Reflection of a point/axis across z.
(r/'tr_dw_planar_math.inc').write_text('''
static void DW_ReflectCamera(float z, const float origin[3], const float axis[3][3],
                             float outOrigin[3], float outAxis[3][3])
{
    int i;
    outOrigin[0]=origin[0]; outOrigin[1]=origin[1]; outOrigin[2]=2.0f*z-origin[2];
    for (i=0;i<3;i++) {
        outAxis[i][0]=axis[i][0]; outAxis[i][1]=axis[i][1]; outAxis[i][2]=-axis[i][2];
    }
}
'''.lstrip(),encoding='ascii')
# No second visibility traversal: reuse already sorted main list, avoiding
# mutations of world surface bits, entity lighting, PVS, flare and shadow state.
edit('tr_main.c','void R_SortDrawSurfs( drawSurf_t *drawSurfs, int numDrawSurfs ) {','''#include "tr_dw_planar_math.inc"
static void DW_QueuePlanarWater(drawSurf_t *drawSurfs,int count)
{
    viewParms_t old, reflected;
    orientationr_t oldOrientation;
    float z[32], score[32], bestScore=0.0f;
    int groups=0,best=-1,i,j;
    if (!r_dwWaterPlanar || !r_dwWaterPlanar->integer || !r_dwWaterMode || r_dwWaterMode->integer!=2 ||
        !tr.dwWaterReflectionFbo || !tr.renderFbo || !tr.world || !tr.dwWaterShader[0].program ||
        tr.viewParms.isPortal || tr.viewParms.isMirror || tr.viewParms.targetFbo ||
        tr.viewParms.stereoFrame!=STEREO_CENTER || r_measureOverdraw->integer || r_uiFullScreen->integer ||
        r_materialDebug->integer || r_lightmap->integer || r_debugSort->integer ||
        (tr.viewParms.flags & (VPF_SHADOWMAP|VPF_DEPTHSHADOW|VPF_ORTHOGRAPHIC|VPF_NOCUBEMAPS)) ||
        (tr.refdef.rdflags & (RDF_NOWORLDMODEL|RDF_SKYBOXPORTAL|RDF_DRAWINGSKY|RDF_HYPERSPACE|RDF_SNOOPERVIEW)) ||
        tr.viewParms.viewportX || tr.viewParms.viewportY ||
        tr.viewParms.viewportWidth!=tr.renderFbo->width || tr.viewParms.viewportHeight!=tr.renderFbo->height ||
        (tr.dwWaterReflectionQueued && tr.dwWaterReflectionQueuedFrame==tr.frameCount)) return;
    for (i=0;i<count;i++) {
        int e,f,d,p,a,profile,k;
        shader_t *s;
        srfBspSurface_t *surf;
        surfaceType_t *type=drawSurfs[i].surface;
        float plane,area,weight;
        vec3_t lo,hi,center,delta;
        R_DecomposeSort(drawSurfs[i].sort,&e,&s,&f,&d,&p,&a);
        if (e!=REFENTITYNUM_WORLD || !type || (*type!=SF_FACE && *type!=SF_TRIANGLES) ||
            !s || !s->stages[0]) continue;
        profile=DW_WaterMaterial(s,r_dwWaterUniversal && r_dwWaterUniversal->integer);
        if (!profile) continue;
        if (!((profile==1 || profile==2) && s->sort>SS_OPAQUE) &&
            !DW_WaterSortSafe(s->sort,s->stages[0]->stateBits,s->numDeforms)) continue;
        if (s->numDeforms && (s->numDeforms!=1 || s->deforms[0].deformation!=DEFORM_WAVE ||
            fabs(s->deforms[0].deformationWave.base)+fabs(s->deforms[0].deformationWave.amplitude)>2.0f)) continue;
        surf=(srfBspSurface_t *)type;
        if (!surf->verts || surf->numVerts<3) continue;
        plane=surf->verts[0].xyz[2];
        if (tr.viewParms.or.origin[2]-plane<2.0f) continue;
        ClearBounds(lo,hi);
        for (k=0;k<surf->numVerts;k++) {
            if (fabs(surf->verts[k].xyz[2]-plane)>0.25f) break;
            AddPointToBounds(surf->verts[k].xyz,lo,hi);
        }
        if (k<surf->numVerts) continue;
        area=(hi[0]-lo[0])*(hi[1]-lo[1]);
        if (!(area>0.01f)) continue;
        VectorAdd(lo,hi,center); VectorScale(center,0.5f,center);
        VectorSubtract(center,tr.viewParms.or.origin,delta);
        weight=area/MAX(64.0f,VectorLengthSquared(delta));
        for (j=0;j<groups;j++) if (fabs(z[j]-plane)<0.5f) break;
        if (j==groups) {
            if (groups==32) continue;
            z[groups]=plane; score[groups]=0.0f; groups++;
        }
        score[j]+=weight;
    }
    for (j=0;j<groups;j++) if (score[j]>bestScore) {best=j;bestScore=score[j];}
    if (best<0) return;
    old=tr.viewParms; oldOrientation=tr.or;
    reflected=old;
    reflected.isPortal=qtrue; reflected.isMirror=qtrue;
    reflected.flags=VPF_NOVIEWMODEL|VPF_NOCUBEMAPS;
    reflected.targetFbo=tr.dwWaterReflectionFbo;
    reflected.viewportX=reflected.viewportY=0;
    reflected.viewportWidth=reflected.targetFbo->width;
    reflected.viewportHeight=reflected.targetFbo->height;
    DW_ReflectCamera(z[best],old.or.origin,old.or.axis,reflected.or.origin,reflected.or.axis);
    VectorSet(reflected.portalPlane.normal,0,0,1);
    reflected.portalPlane.dist=z[best]+0.25f;
    /* Keep original XY projection. Stock oblique near clip keeps above-water geometry.
       Reject a singular or wrongly oriented clip plane before changing any state. */
    {
        vec4_t plane,q;
        float denom;
        plane[0]=-reflected.or.axis[1][2];
        plane[1]=reflected.or.axis[2][2];
        plane[2]=-reflected.or.axis[0][2];
        plane[3]=reflected.or.origin[2]-reflected.portalPlane.dist;
        q[0]=((plane[0]>=0?1.0f:-1.0f)+old.projectionMatrix[8])/old.projectionMatrix[0];
        q[1]=((plane[1]>=0?1.0f:-1.0f)+old.projectionMatrix[9])/old.projectionMatrix[5];
        q[2]=-1.0f; q[3]=(1.0f+old.projectionMatrix[10])/old.projectionMatrix[14];
        denom=DotProduct4(plane,q);
        if (!(denom>0.0001f && denom<1000000.0f)) return;
    }
    tr.viewParms=reflected;
    R_RotateForViewer();
    R_SetupProjectionZ(&tr.viewParms);
    if (fabs(tr.viewParms.projectionMatrix[14])<10000000.0f) {
        tr.dwWaterReflectionQueued=qtrue;
        tr.dwWaterReflectionQueuedFrame=tr.frameCount;
        R_AddDrawSurfCmd(drawSurfs,count);
    }
    tr.viewParms=old; tr.or=oldOrientation;
}
void R_SortDrawSurfs( drawSurf_t *drawSurfs, int numDrawSurfs ) {''')
edit('tr_main.c','\n\tR_AddDrawSurfCmd( drawSurfs, numDrawSurfs );\n}\n\n/*\n=============\nR_AddEntitySurfaces','\n\tDW_QueuePlanarWater(drawSurfs,numDrawSurfs);\n\tR_AddDrawSurfCmd( drawSurfs, numDrawSurfs );\n}\n\n/*\n=============\nR_AddEntitySurfaces')
# The exact existing type name is orientationr_t (renderer orientation).
# Filter before the ordinary batching fast path; skipped surfaces never mutate
# batch identity. Do not run recursive portals, sky, flares, weapon or sprites.
edit('tr_backend.c','void RB_RenderDrawSurfList( drawSurf_t *drawSurfs, int numDrawSurfs ) {','''#include "tr_dw_water_policy.inc"
static qboolean DW_PlanarDrawEligible(const drawSurf_t *ds)
{
    shader_t *s;
    int e,f,d,p,a;
    R_DecomposeSort(ds->sort,&e,&s,&f,&d,&p,&a);
    if (!ds->surface || !s || s->isSky || s->isPortal || s==tr.shadowShader ||
        s==tr.projectionShadowShader || DW_WaterMaterial(s,qtrue) ||
        (s->contentFlags & (CONTENTS_WATER|CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_FOG)) ||
        !(s->sort==SS_OPAQUE || s->sort==SS_SEE_THROUGH || s->sort==SS_DECAL) ||
        *ds->surface==SF_FLARE || *ds->surface==SF_ENTITY || *ds->surface==SF_POLY) return qfalse;
    if (s->remappedShader) {
        shader_t *m=s->remappedShader;
        if (m->isPortal || m->isSky || DW_WaterMaterial(m,qtrue) ||
            (m->contentFlags & (CONTENTS_WATER|CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_FOG)) ||
            !(m->sort==SS_OPAQUE || m->sort==SS_SEE_THROUGH || m->sort==SS_DECAL)) return qfalse;
    }
    if (e!=REFENTITYNUM_WORLD) {
        trRefEntity_t *ent;
        if (e<0 || e>=backEnd.refdef.num_entities) return qfalse;
        ent=&backEnd.refdef.entities[e];
        if (ent->e.reType!=RT_MODEL ||
            (ent->e.renderfx & (RF_FIRST_PERSON|RF_DEPTHHACK)) ||
            (ent->e.reFlags & (REFLAG_ZOMBIEFX|REFLAG_ZOMBIEFX2))) return qfalse;
    }
    return qtrue;
}
void RB_RenderDrawSurfList( drawSurf_t *drawSurfs, int numDrawSurfs ) {''')
edit('tr_backend.c','\tfor (i = 0, drawSurf = drawSurfs ; i < numDrawSurfs ; i++, drawSurf++) {','''    for (i = 0, drawSurf = drawSurfs ; i < numDrawSurfs ; i++, drawSurf++) {
        if (tr.dwWaterReflectionFbo && backEnd.viewParms.targetFbo==tr.dwWaterReflectionFbo &&
            !DW_PlanarDrawEligible(drawSurf)) continue;''')
# Deliberately avoid RB_BeginDrawingView and ordinary RB_DrawSurfs postpasses.
edit('tr_backend.c','const void\t*RB_DrawSurfs( const void *data ) {','''static void DW_RenderPlanarView(const drawSurfsCommand_t *cmd)
{
    FBO_t *previous=glState.currentFBO;
    static char lastMap[MAX_QPATH];
    static int lastMode=-1;
    tr.dwWaterReflectionValid=qfalse;
    if (!r_dwWaterPlanar->integer || !tr.dwWaterReflectionFbo ||
        backEnd.viewParms.targetFbo!=tr.dwWaterReflectionFbo) return;
    FBO_Bind(tr.dwWaterReflectionFbo);
    backEnd.projection2D=qfalse;
    backEnd.depthFill=qfalse;
    backEnd.ssgiEntityDepthFill=qfalse;
    backEnd.skyRenderedThisView=qfalse;
    SetViewportAndScissor();
    GL_State(GLS_DEFAULT);
    qglDepthRange(0,1);
    qglColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    /* Preserve the shared clear color. Empty texels are rejected by the
       independent depth attachment, so no clear-color state query or change
       is needed. qglGetFloatv is absent from this renderer's dispatch table. */
    qglClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
    RB_RenderDrawSurfList(cmd->drawSurfs,cmd->numDrawSurfs);
    FBO_Bind(previous);
    qglColorMask(!backEnd.colorMask[0],!backEnd.colorMask[1],!backEnd.colorMask[2],!backEnd.colorMask[3]);
    tr.dwWaterReflectionFrame=cmd->viewParms.frameCount;
    tr.dwWaterReflectionScene=cmd->viewParms.frameSceneNum;
    tr.dwWaterReflectionPlane=cmd->viewParms.portalPlane.dist-0.25f;
    tr.dwWaterReflectionValid=qtrue;
    if (tr.world && (Q_stricmp(lastMap,tr.world->baseName) || lastMode!=r_dwWaterPlanar->integer)) {
        Q_strncpyz(lastMap,tr.world->baseName,sizeof(lastMap)); lastMode=r_dwWaterPlanar->integer;
        ri.Printf(PRINT_ALL,"DW Water V3B REFLECT map=%s plane=%.2f size=%dx%d inputSurfaces=%d visible-list-only=1\\n",
            lastMap,(double)tr.dwWaterReflectionPlane,tr.dwWaterReflectionFbo->width,
            tr.dwWaterReflectionFbo->height,cmd->numDrawSurfs);
    }
    backEnd.viewParms.isMirror=qfalse;
    backEnd.viewParms.flags=0;
}
const void\t*RB_DrawSurfs( const void *data ) {''')
edit('tr_backend.c','\tbackEnd.viewParms = cmd->viewParms;\n\n\tisShadowView =','''    backEnd.viewParms = cmd->viewParms;
    if (tr.dwWaterReflectionFbo && cmd->viewParms.targetFbo==tr.dwWaterReflectionFbo) {
        DW_RenderPlanarView(cmd);
        return (const void *)(cmd+1);
    }

    isShadowView =''')
# Reflected geometry uses existing authored/baked lighting only. Never invoke
# additive dynamic-light or projected-shadow passes inside the reflection.
edit('tr_shade.c','if (glRefConfig.framebufferObject && r_shadows->integer == 4 && tess.pshadowBits','if (!(tr.dwWaterReflectionFbo && backEnd.viewParms.targetFbo==tr.dwWaterReflectionFbo) && glRefConfig.framebufferObject && r_shadows->integer == 4 && tess.pshadowBits')
edit('tr_shade.c','if (!r_materialDebug->integer && tess.dlightBits && tess.shader->sort <= SS_OPAQUE','if (!(tr.dwWaterReflectionFbo && backEnd.viewParms.targetFbo==tr.dwWaterReflectionFbo) && !r_materialDebug->integer && tess.dlightBits && tess.shader->sort <= SS_OPAQUE')
# Reflection composition uses matching frame+scene, selected plane and actual
# depth occupancy. The projected XY of a point on the plane is invariant
# under reflected origin and reflected basis, so screen coordinates align.
edit('tr_dw_water.inc','    vec4_t options={0,0,0,0};','''    vec4_t options={0,0,0,0};
    vec4_t planar={0,0,0,0};''')
edit('tr_dw_water.inc','    sp=&tr.dwWaterShader[cube?1:0];','''    planar[3]=r_dwWaterEdgeFix && r_dwWaterEdgeFix->integer?1.0f:0.0f;
    if (r_dwWaterMode->integer==2 && r_dwWaterPlanar && r_dwWaterPlanar->integer &&
        !backEnd.viewParms.isPortal && !backEnd.viewParms.isMirror && !backEnd.viewParms.targetFbo &&
        glState.currentFBO==tr.renderFbo && tr.dwWaterReflectionValid && tr.dwWaterReflectionFbo &&
        tr.dwWaterReflectionFrame==backEnd.viewParms.frameCount &&
        tr.dwWaterReflectionScene==backEnd.viewParms.frameSceneNum &&
        !backEnd.viewParms.viewportX && !backEnd.viewParms.viewportY &&
        backEnd.viewParms.viewportWidth==tr.renderFbo->width &&
        backEnd.viewParms.viewportHeight==tr.renderFbo->height) {
        planar[0]=1.0f; planar[1]=tr.dwWaterReflectionPlane; planar[2]=(float)r_dwWaterPlanar->integer;
        VectorSet2(invRes,1.0f/tr.renderFbo->width,1.0f/tr.renderFbo->height);
        GL_BindToTMU(tr.dwWaterReflectionColor,TB_SPECULARMAP);
        GL_BindToTMU(tr.dwWaterReflectionDepth,TB_SHADOWMAP);
    } else if (r_dwWaterMode->integer==2 && r_dwWaterPlanar && r_dwWaterPlanar->integer==2)
        planar[2]=2.0f;
    sp=&tr.dwWaterShader[cube?1:0];''')
edit('tr_dw_water.inc','    GLSL_SetUniformVec4(sp,UNIFORM_COLOR,options);','''    GLSL_SetUniformVec4(sp,UNIFORM_COLOR,options);
    GLSL_SetUniformVec4(sp,UNIFORM_ENABLETEXTURES,planar);''')
edit('tr_dw_water.inc','static int lastOptics=-1,lastFlow=-1,lastDam=-1;','static int lastOptics=-1,lastFlow=-1,lastDam=-1,lastPlanar=-1;')
edit('tr_dw_water.inc','lastFlow!=r_dwWaterFlow->integer || lastDam!=r_dwWaterDamRipple->integer) {','lastFlow!=r_dwWaterFlow->integer || lastDam!=r_dwWaterDamRipple->integer || lastPlanar!=r_dwWaterPlanar->integer) {')
edit('tr_dw_water.inc','lastDam=r_dwWaterDamRipple->integer;','lastDam=r_dwWaterDamRipple->integer; lastPlanar=r_dwWaterPlanar->integer;')
edit('tr_dw_water.inc','DW Water V3A.1 DRAW map=','DW Water V3B DRAW map=')
edit('tr_dw_water.inc','damRipple=%d time=%.3f','damRipple=%d planarRequested=%d planarFrame=%d plane=%.2f time=%.3f')
edit('tr_dw_water.inc','options[1]>1.5f,(double)input->shaderTime','options[1]>1.5f,r_dwWaterPlanar->integer,(int)planar[0],(double)planar[1],(double)input->shaderTime')
edit('glsl/dwwater_fp.glsl','uniform vec2 u_InvTexRes;','''uniform vec2 u_InvTexRes;
uniform sampler2D u_ScreenImageMap;
uniform sampler2D u_ScreenDepthMap;
uniform vec4 u_EnableTextures; // current reflection, plane Z, debug mode, edge fix''')
edit('glsl/dwwater_fp.glsl','    // Bounded GGX/Smith/Schlick','''    // True reflected geometry, not screen-space reflection. The capture is
    // limited to one horizontal plane and the original main visible draw list.
    // Empty depth/other plane/outside texture uses existing cubemap.
    float planarValid=0.0;
    vec3 planarColor=vec3(0.0);
    if (u_EnableTextures.x>0.5 && abs(var_World.z-u_EnableTextures.y)<3.0 &&
        V.z>0.0 && abs(N0.z)>0.7) {
        vec2 uv=gl_FragCoord.xy*u_InvTexRes;
        vec2 offset=slope*0.008;
        vec2 ruv=uv+offset;
        if (all(greaterThan(ruv,vec2(0.002))) && all(lessThan(ruv,vec2(0.998)))) {
            float rd=texture2D(u_ScreenDepthMap,ruv).r;
            if (rd<0.999999) {
                planarColor=texture2D(u_ScreenImageMap,ruv).rgb;
                planarValid=1.0;
                float border=min(min(ruv.x,1.0-ruv.x),min(ruv.y,1.0-ruv.y));
                env=mix(env,clamp(planarColor,0.0,u_SpecularScale.w),0.85*smoothstep(0.002,0.025,border));
            }
        }
    }
    if (u_EnableTextures.z>1.5) {
        gl_FragColor=vec4(planarValid>0.5?planarColor:vec3(0.85,0.0,0.65),1.0);
        return;
    }
    // Bounded GGX/Smith/Schlick''')
edit('glsl/dwwater_fp.glsl','            if (z2<=z0+0.05) uv2=uv;','''            if (z2<=z0+0.05 || (u_EnableTextures.w>0.5 &&
                abs(z2-baseZ)>max(12.0,0.25*(baseZ-z0)))) uv2=uv;''')
edit('glsl/dwwater_fp.glsl','    if (u_Color.w>1.5) { gl_FragColor=vec4(0.9,0.0,0.0,1.0); return; }','''    if (u_Color.w>1.5) { gl_FragColor=vec4(0.9,0.0,0.0,1.0); return; }
    // Invalid resolved depth at mixed MSAA coverage: keep the already drawn
    // scene rather than smearing foreground or weapon pixels into the water.
    if (u_EnableTextures.w>0.5 && u_Color.w>0.5 && u_Color.y<0.5 &&
        V.z>0.0 && abs(N0.z)>0.7) { gl_FragColor=vec4(0.0); return; }''')
print('V3B: isolated reflected geometry pass, one plane per frame, depth validity and refraction edge guard.')


# V3B startup fix: the owner log reached both water FBOs then hit MAX_FBOS.
# Registry capacity is software-only; FBO_Create still allocates on demand.
edit('tr_local.h','#define\tMAX_FBOS      64','#define\tMAX_FBOS      96 // includes independent water capture and reflection')
edit('tr_fbo.c','if(tr.numFBOs == MAX_FBOS)','if(tr.numFBOs >= MAX_FBOS)')
edit('tr_fbo.c','ri.Error(ERR_DROP, "FBO_Create: MAX_FBOS hit");','ri.Error(ERR_DROP, "FBO_Create: MAX_FBOS hit allocating %s (used=%d limit=%d)", name, tr.numFBOs, MAX_FBOS);')
# Allocate every existing production FBO first, then the already accepted
# refraction capture, then optional reflection. Never starve the lamp-half
# target or any other previously accepted effect if future capacity is tight.
fboPath=r/'tr_fbo.c'
fbo=fboPath.read_bytes()
start=fbo.index(b'    if (tr.renderFbo && tr.dwWaterReflectionColor && tr.dwWaterReflectionDepth) {')
scene=fbo.index(b'    /* Separate, single-sample same-size color/depth capture for legal MSAA blit.',start)
end=fbo.index(b'\t// clear render buffer',scene)
reflectionBlock=fbo[start:scene]
sceneBlock=fbo[scene:end]
assert reflectionBlock.count(b'FBO_Create(')==1 and sceneBlock.count(b'FBO_Create(')==1
fbo=fbo[:start]+fbo[end:]
anchor=b'\n\tGL_CheckErrors();\n\n\tGL_BindFramebuffer(GL_FRAMEBUFFER, 0);\n\tglState.currentFBO = NULL;\n}'
assert fbo.count(anchor)==1
sceneBlock=sceneBlock.replace(b'if (tr.renderFbo && tr.dwWaterSceneColor && tr.dwWaterSceneDepth) {',b'if (tr.renderFbo && tr.dwWaterSceneColor && tr.dwWaterSceneDepth && tr.numFBOs < MAX_FBOS) {',1)
reflectionBlock=reflectionBlock.replace(b'if (tr.renderFbo && tr.dwWaterReflectionColor && tr.dwWaterReflectionDepth) {',b'if (tr.renderFbo && tr.dwWaterReflectionColor && tr.dwWaterReflectionDepth && tr.numFBOs < MAX_FBOS) {',1)
log=b'''    ri.Printf(PRINT_ALL,"DW Water V3B FBO budget production=%d limit=%d\\n",tr.numFBOs,MAX_FBOS);
'''
done=b'''    ri.Printf(PRINT_ALL,"DW Water V3B FBO budget total=%d limit=%d scene=%d reflection=%d\\n",
        tr.numFBOs,MAX_FBOS,!!tr.dwWaterSceneFbo,!!tr.dwWaterReflectionFbo);
    if (tr.renderFbo && !tr.dwWaterSceneFbo)
        ri.Printf(PRINT_WARNING,"DW Water V3B scene capture unavailable; base water fallback\\n");
    if (tr.renderFbo && !tr.dwWaterReflectionFbo)
        ri.Printf(PRINT_WARNING,"DW Water V3B reflection unavailable; cubemap fallback\\n");
'''
fboPath.write_bytes(fbo.replace(anchor,b'\n'+log+sceneBlock+reflectionBlock+done+anchor,1))
print('V3B startup fix: 96 registry slots; production FBOs first, water allocations guarded.')
