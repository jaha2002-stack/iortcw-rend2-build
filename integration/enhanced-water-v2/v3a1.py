"""V3A.1: fix legacy flag alias, independently probe color/depth, bounded
capture diagnostics, corrected ray depth, Dam ripple isolation. Apply after V3A."""
from pathlib import Path
root=Path('source/SP/code/rend2')
def edit(path,a,b):
    p=root/path
    raw=p.read_bytes(); a=a.encode('ascii'); b=b.encode('ascii')
    assert raw.count(a)==1,(path,a,raw.count(a))
    p.write_bytes(raw.replace(a,b,1))
# Do not alter the shared renderer/cgame flag definitions or Portal Sky.
edit('tr_local.h','extern cvar_t *r_dwWaterOptics;','extern cvar_t *r_dwWaterOptics;\nextern cvar_t *r_dwWaterDamRipple;')
edit('tr_init.c','cvar_t *r_dwWaterOptics;','cvar_t *r_dwWaterOptics;\ncvar_t *r_dwWaterDamRipple;')
edit('tr_init.c','ri.Cvar_CheckRange(r_dwWaterOptics, 0, 2, qtrue);','''ri.Cvar_CheckRange(r_dwWaterOptics, 0, 2, qtrue);
    r_dwWaterDamRipple=ri.Cvar_Get("r_dwWaterDamRipple","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterDamRipple,0,1,qtrue);''')
edit('tr_local.h','qboolean dwWaterCaptureAttempted, dwWaterCaptureValid;','''qboolean dwWaterCaptureAttempted, dwWaterCaptureValid;
    int dwWaterCaptureProbe; /* 0 untested, 1 both attachments verified, -1 failed */''')
edit('tr_image.c','qglTextureParameterfEXT(tr.dwWaterSceneDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);','''qglTextureParameterfEXT(tr.dwWaterSceneDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
            qglTextureParameterfEXT(tr.dwWaterSceneDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_COMPARE_MODE,GL_NONE);''')
edit('tr_fbo.c','DW Water V3A scene capture FBO=%d','DW Water V3A.1 scene capture FBO=%d')
edit('tr_glsl.c','DW Water V3A READY:','DW Water V3A.1 READY:')
path=root/'tr_dw_water.inc'
s=path.read_text()
a=s.index('static qboolean DW_WaterCaptureScene(void)')
b=s.index('static qboolean DW_DrawWater(',a)
s=s[:a]+'''/* RDF_UNDERWATER aliases RDF_DRAWSKYBOX (0x10) in this engine.
   Do not test that bit here. Reject actual portal/sky views; the fragment
   shader rejects views from below a horizontal water surface geometrically. */
static const char *DW_WaterCaptureReject(int rdflags,int viewFlags,
    qboolean portal,qboolean mirror,qboolean target,qboolean mainFbo)
{
    if (rdflags & RDF_NOWORLDMODEL) return "no-world";
    if (rdflags & (RDF_SKYBOXPORTAL|RDF_DRAWINGSKY)) return "sky-view";
    if (portal || mirror || target) return "secondary-view";
    if (viewFlags & (VPF_ORTHOGRAPHIC|VPF_SHADOWMAP|VPF_DEPTHSHADOW)) return "non-perspective-view";
    if (!mainFbo) return "not-main-render-fbo";
    return NULL;
}
static void DW_WaterCaptureDiagnostic(const char *reason,FBO_t *src)
{
    static char last[128], map[MAX_QPATH];
    static int lastOptics=-1;
    const char *current=tr.world?tr.world->baseName:"unknown";
    int mode=r_dwWaterOptics?r_dwWaterOptics->integer:0;
    if (Q_stricmp(last,reason) || Q_stricmp(map,current) || lastOptics!=mode) {
        Q_strncpyz(last,reason,sizeof(last)); Q_strncpyz(map,current,sizeof(map)); lastOptics=mode;
        ri.Printf(PRINT_ALL,"DW Water V3A.1 CAPTURE map=%s requested=%d reason=%s src=%s target=%s rdflags=0x%x viewflags=0x%x viewport=%d,%d,%d,%d fbo=%dx%d projection14=%.5f\\\\n",
            current,mode,reason,src?src->name:"NULL",
            backEnd.viewParms.targetFbo?backEnd.viewParms.targetFbo->name:"NULL",
            backEnd.refdef.rdflags,backEnd.viewParms.flags,
            backEnd.viewParms.viewportX,backEnd.viewParms.viewportY,
            backEnd.viewParms.viewportWidth,backEnd.viewParms.viewportHeight,
            src?src->width:0,src?src->height:0,(double)backEnd.viewParms.projectionMatrix[14]);
    }
}
static qboolean DW_WaterCaptureScene(void)
{
    FBO_t *src=glState.currentFBO;
    const char *reject;
    GLenum colorError=GL_NO_ERROR,depthError=GL_NO_ERROR,restoreError=GL_NO_ERROR,prior=GL_NO_ERROR;
    int n;
    if (!r_dwWaterOptics || !r_dwWaterOptics->integer) return qfalse;
    reject=DW_WaterCaptureReject(backEnd.refdef.rdflags,backEnd.viewParms.flags,
        backEnd.viewParms.isPortal,backEnd.viewParms.isMirror,
        backEnd.viewParms.targetFbo!=NULL,src && src==tr.renderFbo);
    if (!reject && (!tr.dwWaterSceneFbo || !tr.dwWaterSceneColor || !tr.dwWaterSceneDepth)) reject="capture-fbo-missing";
    if (!reject && !glRefConfig.framebufferBlit) reject="blit-unavailable";
    if (!reject && (backEnd.viewParms.viewportX || backEnd.viewParms.viewportY ||
        backEnd.viewParms.viewportWidth!=src->width || backEnd.viewParms.viewportHeight!=src->height)) reject="partial-viewport";
    if (!reject && (src->width!=tr.dwWaterSceneFbo->width || src->height!=tr.dwWaterSceneFbo->height)) reject="size-mismatch";
    if (!reject && (backEnd.viewParms.projectionMatrix[14]>=0.0f ||
        fabsf(backEnd.viewParms.projectionMatrix[11]+1.0f)>0.0001f)) reject="unsupported-projection";
    if (!reject && tr.dwWaterCaptureProbe<0) reject="capture-disabled-after-gl-error-restart-renderer";
    if (reject) { DW_WaterCaptureDiagnostic(reject,src); return qfalse; }
    if (tr.dwWaterCaptureAttempted && tr.dwWaterCaptureFrame==backEnd.viewParms.frameCount &&
        tr.dwWaterCaptureScene==backEnd.viewParms.frameSceneNum) return tr.dwWaterCaptureValid;
    tr.dwWaterCaptureAttempted=qtrue;
    tr.dwWaterCaptureFrame=backEnd.viewParms.frameCount;
    tr.dwWaterCaptureScene=backEnd.viewParms.frameSceneNum;
    tr.dwWaterCaptureValid=qfalse;
    /* Drain bounded preexisting errors to avoid attributing them to the copy.
       No readpixels, no fence, no glFinish. Probe once per renderer init. */
    for (n=0;n<8;n++) {
        GLenum e=qglGetError();
        if (e==GL_NO_ERROR) break;
        if (prior==GL_NO_ERROR) prior=e;
    }
    if (n==8) { DW_WaterCaptureDiagnostic("preexisting-gl-errors",src); tr.dwWaterCaptureProbe=-1; return qfalse; }
    if (tr.dwWaterCaptureProbe==0) {
        FBO_FastBlit(src,NULL,tr.dwWaterSceneFbo,NULL,GL_COLOR_BUFFER_BIT,GL_NEAREST);
        colorError=qglGetError();
        FBO_FastBlit(src,NULL,tr.dwWaterSceneFbo,NULL,GL_DEPTH_BUFFER_BIT,GL_NEAREST);
        depthError=qglGetError();
        ri.Printf(PRINT_ALL,"DW Water V3A.1 PROBE colorError=0x%x depthError=0x%x priorError=0x%x size=%dx%d msaa=%d hdr=%d\\\\n",
            colorError,depthError,prior,src->width,src->height,r_ext_framebuffer_multisample->integer,r_hdr->integer);
    } else {
        /* Both attachments in ONE blit on the normal per-view path. */
        FBO_FastBlit(src,NULL,tr.dwWaterSceneFbo,NULL,GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT,GL_NEAREST);
        colorError=qglGetError();
    }
    FBO_Bind(src);
    GL_Scissor(backEnd.viewParms.viewportX,backEnd.viewParms.viewportY,
        backEnd.viewParms.viewportWidth,backEnd.viewParms.viewportHeight);
    restoreError=qglGetError();
    tr.dwWaterCaptureValid=(colorError==GL_NO_ERROR && depthError==GL_NO_ERROR && restoreError==GL_NO_ERROR);
    if (!tr.dwWaterCaptureValid) {
        ri.Printf(PRINT_WARNING,"DW Water V3A.1 BLIT_FAIL colorOrCombined=0x%x depth=0x%x restore=0x%x prior=0x%x\\\\n",
            colorError,depthError,restoreError,prior);
        tr.dwWaterCaptureProbe=-1;
        DW_WaterCaptureDiagnostic("blit-error",src);
    } else {
        tr.dwWaterCaptureProbe=1;
        DW_WaterCaptureDiagnostic("valid-color-depth",src);
    }
    return tr.dwWaterCaptureValid;
}
'''+s[b:]
path.write_text(s,encoding='ascii')
edit('tr_dw_water.inc','options[2]=(float)flowLayers;','''options[2]=(float)flowLayers;
    /* Dam only: keep authored first layer, isotropic moving second layer.
       0 restores V3A exactly. No additional texture reads. */
    if (opaque && p==3 && flowLayers>0 && r_dwWaterDamRipple && r_dwWaterDamRipple->integer)
        options[1]=2.0f;''')
edit('tr_dw_water.inc','    if (!opaque && r_dwWaterMode->integer==2 && DW_WaterCaptureScene()) {','''    if (!opaque && r_dwWaterMode->integer==2 && r_dwWaterOptics->integer==2)
        options[3]=-2.0f; /* diagnostic distinguishes capture failure from valid depth */
    if (!opaque && r_dwWaterMode->integer==2 && DW_WaterCaptureScene()) {''')
edit('tr_dw_water.inc','    GLSL_SetUniformVec4(sp,UNIFORM_VIEWINFO,viewInfo);','''    GLSL_SetUniformVec4(sp,UNIFORM_VIEWINFO,viewInfo);
    GLSL_SetUniformVec3(sp,UNIFORM_VIEWFORWARD,backEnd.viewParms.or.axis[0]);''')
edit('tr_dw_water.inc','        static unsigned int seen[MAX_SHADERS];','''        static unsigned int seen[4][MAX_SHADERS];
        static int lastOptics=-1,lastFlow=-1,lastDam=-1;
        int opticsKey=options[3]<0.0f?3:(int)options[3];''')
edit('tr_dw_water.inc','        if (Q_stricmp(map,current)) {','''        if (Q_stricmp(map,current) || lastOptics!=r_dwWaterOptics->integer ||
            lastFlow!=r_dwWaterFlow->integer || lastDam!=r_dwWaterDamRipple->integer) {
            lastOptics=r_dwWaterOptics->integer; lastFlow=r_dwWaterFlow->integer;
            lastDam=r_dwWaterDamRipple->integer;''')
edit('tr_dw_water.inc','if (i>=0 && i<MAX_SHADERS && !(seen[i]&bit)) {\n            seen[i]|=bit;','if (i>=0 && i<MAX_SHADERS && !(seen[opticsKey][i]&bit)) {\n            seen[opticsKey][i]|=bit;')
edit('tr_dw_water.inc','DW Water V3A DRAW map=%s material=%s mode=%d profile=%d sort=%.1f opaque=%d natural=%d cubemap=%d indexes=%d flow=%d optics=%d time=%.3f','DW Water V3A.1 DRAW map=%s material=%s mode=%d profile=%d sort=%.1f opaque=%d natural=%d cubemap=%d indexes=%d flow=%d opticsRequested=%d opticsEffective=%d damRipple=%d time=%.3f')
edit('tr_dw_water.inc','flowLayers,(int)options[3],(double)input->shaderTime','flowLayers,r_dwWaterOptics->integer,(int)options[3],options[1]>1.5f,(double)input->shaderTime')
# Capture diagnostics must remain bounded even if an unusual view alternates with main.
edit('tr_dw_water.inc','static char last[128], map[MAX_QPATH];','static char logged[16][128], map[MAX_QPATH];\n    static int count;')
edit('tr_dw_water.inc','''    if (Q_stricmp(last,reason) || Q_stricmp(map,current) || lastOptics!=mode) {
        Q_strncpyz(last,reason,sizeof(last)); Q_strncpyz(map,current,sizeof(map)); lastOptics=mode;''','''    int i;
    if (Q_stricmp(map,current) || lastOptics!=mode) {
        count=0; Q_strncpyz(map,current,sizeof(map)); lastOptics=mode;
    }
    for (i=0;i<count;i++) if (!Q_stricmp(logged[i],reason)) return;
    if (count<16) {
        Q_strncpyz(logged[count++],reason,sizeof(logged[0]));''')
# Diagnostic mode 2 should show a visible failure color even if copy is rejected,
# and invalid per-pixel depth must not silently look like the original water.
edit('glsl/dwwater_fp.glsl','uniform vec3 u_ViewOrigin;','uniform vec3 u_ViewOrigin;\nuniform vec3 u_ViewForward;')
edit('glsl/dwwater_fp.glsl','    vec2 b = texture2D(u_DeluxeMap,uvB).rg*2.0-1.0;\n    vec2 slope = (a+b*0.65)*u_NormalScale.w;','''    if (u_Color.y>1.5 && u_Color.z>0.5)
        uvB=p2+5.0*vec2(u_DiffuseTexMatrix0.z,u_DiffuseTexMatrix1.z);
    vec2 b = texture2D(u_DeluxeMap,uvB).rg*2.0-1.0;
    vec2 slope = (a+b*0.65)*u_NormalScale.w;
    if (u_Color.y>1.5 && u_Color.z>0.5)
        slope=(a*0.35+b*0.85)*u_NormalScale.w;''')
edit('glsl/dwwater_fp.glsl','    if (u_Color.w>0.5 && u_Color.y<0.5) {','''    if (u_Color.w < -1.5) { gl_FragColor=vec4(1.0,0.30,0.0,1.0); return; }
    // Only view rays from above a near-horizontal water surface. The legacy
    // RDF_UNDERWATER bit is ambiguous, so it cannot classify the main view.
    if (u_Color.w>0.5 && u_Color.y<0.5 && V.z>0.0 && abs(N0.z)>0.7) {''')
edit('glsl/dwwater_fp.glsl','            float path=clamp((baseZ-z0)/max(nv,0.25),0.0,u_ViewInfo.w);','''            float rayCos=max(dot(-V,normalize(u_ViewForward)),0.1);
            float path=clamp((baseZ-z0)/rayCos,0.0,u_ViewInfo.w);
            if (u_Color.w>1.5) { gl_FragColor=vec4(vec3(clamp(path/256.0,0.0,1.0)),1.0); return; }''')
edit('glsl/dwwater_fp.glsl','else path=clamp((z2-z0)/max(nv,0.25),0.0,u_ViewInfo.w);','else path=clamp((z2-z0)/rayCos,0.0,u_ViewInfo.w);')
edit('glsl/dwwater_fp.glsl','            if (u_Color.w>1.5) optical=vec3(clamp(path/256.0,0.0,1.0));\n            gl_FragColor=vec4(mix(original,clamp(optical,0.0,u_SpecularScale.w),visibility),1.0);','''            float edge=smoothstep(0.0,6.0,path);
            gl_FragColor=vec4(mix(original,clamp(optical,0.0,u_SpecularScale.w),visibility*edge),1.0);''')
edit('glsl/dwwater_fp.glsl','    gl_FragColor=vec4(clamp(rgb,0.0,u_SpecularScale.w)*visibility,alpha*visibility);','''    if (u_Color.w>1.5) { gl_FragColor=vec4(0.9,0.0,0.0,1.0); return; }
    gl_FragColor=vec4(clamp(rgb,0.0,u_SpecularScale.w)*visibility,alpha*visibility);''')
print('V3A.1 applied: sky/underwater flag alias fixed locally, color/depth probe, diagnostic colors, ray-depth, Dam-only ripple.')
