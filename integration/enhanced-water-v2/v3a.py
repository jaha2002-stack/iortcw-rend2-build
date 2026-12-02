"""V3 milestone A: authored flow, conservative classification, plane audit,
isolated screen-space refraction and view-depth absorption prototype.
No reflected scene draw in this milestone. Keep mode 0 and V2.2 reference.
"""
from pathlib import Path
root=Path('source/SP')
def edit(path,a,b):
    p=root/path
    raw=p.read_bytes()
    a=a.encode('ascii'); b=b.encode('ascii')
    assert raw.count(a)==1,(path,a,raw.count(a))
    p.write_bytes(raw.replace(a,b,1))

edit('code/rend2/tr_local.h','extern cvar_t *r_dwWaterUniversal;','extern cvar_t *r_dwWaterUniversal;\nextern cvar_t *r_dwWaterFlow;\nextern cvar_t *r_dwWaterOptics;')
edit('code/rend2/tr_init.c','cvar_t *r_dwWaterUniversal;','cvar_t *r_dwWaterUniversal;\ncvar_t *r_dwWaterFlow;\ncvar_t *r_dwWaterOptics;')
edit('code/rend2/tr_init.c','ri.Cvar_CheckRange(r_dwWaterUniversal, 0, 1, qtrue);','''ri.Cvar_CheckRange(r_dwWaterUniversal, 0, 1, qtrue);
    r_dwWaterFlow = ri.Cvar_Get("r_dwWaterFlow", "1", CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterFlow, 0, 1, qtrue);
    r_dwWaterOptics = ri.Cvar_Get("r_dwWaterOptics", "0", CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterOptics, 0, 2, qtrue);''')
edit('code/rend2/tr_local.h','shaderProgram_t dwWaterShader[2];','''shaderProgram_t dwWaterShader[2];
    image_t *dwWaterSceneColor, *dwWaterSceneDepth;
    FBO_t *dwWaterSceneFbo;
    int dwWaterCaptureFrame, dwWaterCaptureScene;
    qboolean dwWaterCaptureAttempted, dwWaterCaptureValid;''')
edit('code/rend2/tr_image.c','tr.renderDepthImage  = R_CreateImage("*renderdepth",  NULL, width, height, IMGTYPE_COLORALPHA, IMGFLAG_NO_COMPRESSION | IMGFLAG_CLAMPTOEDGE, GL_DEPTH_COMPONENT24);','''tr.renderDepthImage  = R_CreateImage("*renderdepth",  NULL, width, height, IMGTYPE_COLORALPHA, IMGFLAG_NO_COMPRESSION | IMGFLAG_CLAMPTOEDGE, GL_DEPTH_COMPONENT24);
        /* Dedicated attachments; never sample the currently bound scene FBO. */
        if (glRefConfig.framebufferBlit && (r_hdr->integer || r_ext_framebuffer_multisample->integer>=2)) {
            tr.dwWaterSceneColor=R_CreateImage("*dwWaterSceneColor",NULL,width,height,IMGTYPE_COLORALPHA,
                IMGFLAG_NO_COMPRESSION|IMGFLAG_CLAMPTOEDGE,hdrFormat);
            tr.dwWaterSceneDepth=R_CreateImage("*dwWaterSceneDepth",NULL,width,height,IMGTYPE_COLORALPHA,
                IMGFLAG_NO_COMPRESSION|IMGFLAG_CLAMPTOEDGE,GL_DEPTH_COMPONENT24);
            qglTextureParameterfEXT(tr.dwWaterSceneDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
            qglTextureParameterfEXT(tr.dwWaterSceneDepth->texnum,GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        }''')
edit('code/rend2/tr_fbo.c','\t// clear render buffer\n','''    /* Separate, single-sample same-size color/depth capture for legal MSAA blit.
       Incomplete attachments disable only the water optics path. */
    if (tr.renderFbo && tr.dwWaterSceneColor && tr.dwWaterSceneDepth) {
        FBO_t *water=FBO_Create("_dwWaterScene",tr.renderFbo->width,tr.renderFbo->height);
        FBO_AttachImage(water,tr.dwWaterSceneColor,GL_COLOR_ATTACHMENT0,0);
        FBO_AttachImage(water,tr.dwWaterSceneDepth,GL_DEPTH_ATTACHMENT,0);
        if (R_CheckFBO(water)) tr.dwWaterSceneFbo=water;
        ri.Printf(PRINT_ALL,"DW Water V3A scene capture FBO=%d\\n",!!tr.dwWaterSceneFbo);
    }
\t// clear render buffer
''')
edit('code/rend2/tr_glsl.c','        GLSL_SetUniformInt(sp, UNIFORM_NORMALMAP, TB_NORMALMAP);','''        GLSL_SetUniformInt(sp, UNIFORM_DIFFUSEMAP, TB_DIFFUSEMAP);
        GLSL_SetUniformInt(sp, UNIFORM_LIGHTMAP, TB_LIGHTMAP);
        GLSL_SetUniformInt(sp, UNIFORM_NORMALMAP, TB_NORMALMAP);''')
edit('code/rend2/tr_glsl.c','DW Water V2.2 READY:','DW Water V3A READY:')
edit('code/rend2/tr_dw_water_policy.inc','if (universal && (!Q_stricmp(s->name,"textures/liquids/water_calm2") ||','''if (universal && (!Q_stricmp(s->name,"textures/liquids/water_calm2") ||
        !Q_stricmp(s->name,"textures/liquids/water_norway") ||
        !Q_stricmp(s->name,"textures/liquids/water_ripple1") ||
        !Q_stricmp(s->name,"textures/liquids/water_xlab1") ||
        !Q_stricmp(s->name,"textures/liquids/xwater_waste2") ||''')
edit('code/rend2/tr_dw_water_policy.inc','return sort>=SS_BLEND0 && sort<=SS_BLEND6 && !(bits & GLS_DEPTHMASK_TRUE);','''return sort>=SS_UNDERWATER && sort<=SS_BLEND6 &&
        !(bits & (GLS_DEPTHMASK_TRUE|GLS_DEPTHFUNC_EQUAL)) &&
        (bits & (GLS_SRCBLEND_BITS|GLS_DSTBLEND_BITS));''')
edit('code/rend2/glsl/dwwater_vp.glsl','varying vec3 var_Normal;','varying vec3 var_Normal;\nvarying vec2 var_WaterUV;')
edit('code/rend2/glsl/dwwater_vp.glsl','    var_World = pos;','    var_WaterUV = attr_TexCoord0.st;\n    var_World = pos;')
edit('code/rend2/glsl/dwwater_fp.glsl','uniform vec4 u_Color; // x = natural style, y = opaque path','''uniform vec4 u_Color; // x natural style, y opaque, z authored flow layers, w optics
uniform vec4 u_DiffuseTexMatrix0;
uniform vec4 u_DiffuseTexMatrix1;
uniform vec4 u_DiffuseTexMatrix2;
uniform vec4 u_DiffuseTexMatrix3;
uniform sampler2D u_DiffuseMap;
uniform sampler2D u_LightMap;
uniform vec4 u_ViewInfo; // projection[10], projection[14], distortion pixels, max path
uniform vec2 u_InvTexRes;''')
edit('code/rend2/glsl/dwwater_fp.glsl','varying vec3 var_Normal;','''varying vec3 var_Normal;
varying vec2 var_WaterUV;
float DW_EyeDepth(float d) {
    float den=2.0*d-1.0+u_ViewInfo.x;
    return max(0.0,u_ViewInfo.y/min(den,-0.000001));
}''')
edit('code/rend2/glsl/dwwater_fp.glsl','    vec2 a = texture2D(u_NormalMap,p+flow*u_Time).rg*2.0-1.0;','''    vec2 uvA=p+flow*u_Time;
    if (u_Color.z>0.5) {
        vec3 st=vec3(var_WaterUV,1.0);
        uvA=3.0*vec2(dot(u_DiffuseTexMatrix0.xyz,st),dot(u_DiffuseTexMatrix1.xyz,st));
    }
    vec2 a = texture2D(u_NormalMap,uvA).rg*2.0-1.0;''')
edit('code/rend2/glsl/dwwater_fp.glsl','    vec2 b = texture2D(u_DeluxeMap,p2+vec2(-flow.y,flow.x)*u_Time*0.71).rg*2.0-1.0;','''    vec2 uvB=p2+vec2(-flow.y,flow.x)*u_Time*0.71;
    if (u_Color.z>1.5) {
        vec3 st=vec3(var_WaterUV,1.0);
        uvB=4.0*vec2(dot(u_DiffuseTexMatrix2.xyz,st),dot(u_DiffuseTexMatrix3.xyz,st));
    } else if (u_Color.z>0.5) {
        vec3 st=vec3(var_WaterUV,1.0);
        uvB=5.0*vec2(dot(u_DiffuseTexMatrix0.xyz,st),dot(u_DiffuseTexMatrix1.xyz,st));
    }
    vec2 b = texture2D(u_DeluxeMap,uvB).rg*2.0-1.0;''')
edit('code/rend2/glsl/dwwater_fp.glsl','    gl_FragColor=vec4(clamp(rgb,0.0,u_SpecularScale.w)*visibility,alpha*visibility);','''    /* Only transparent water with a current, independent scene capture.
       Reject foreground displacement, cap distortion, approximate optical
       path along the view ray. This is screen-space, not planar reflection. */
    if (u_Color.w>0.5 && u_Color.y<0.5) {
        vec2 uv=gl_FragCoord.xy*u_InvTexRes;
        float z0=DW_EyeDepth(gl_FragCoord.z);
        float baseZ=DW_EyeDepth(texture2D(u_LightMap,uv).r);
        if (baseZ>z0+0.05) {
            float path=clamp((baseZ-z0)/max(nv,0.25),0.0,u_ViewInfo.w);
            float shore=smoothstep(0.0,24.0,path);
            vec2 offset=slope*u_ViewInfo.z*u_InvTexRes*shore;
            vec2 uv2=clamp(uv+offset,u_InvTexRes*0.5,vec2(1.0)-u_InvTexRes*0.5);
            float z2=DW_EyeDepth(texture2D(u_LightMap,uv2).r);
            if (z2<=z0+0.05) uv2=uv;
            else path=clamp((z2-z0)/max(nv,0.25),0.0,u_ViewInfo.w);
            vec3 original=texture2D(u_DiffuseMap,uv).rgb;
            vec3 transmitted=texture2D(u_DiffuseMap,uv2).rgb;
            vec3 transmittance=exp(-path*vec3(0.012,0.006,0.0045));
            vec3 body=mix(u_BaseColor.rgb,transmitted,transmittance);
            vec3 optical=f*env+(1.0-f)*body+spec;
            if (u_Color.w>1.5) optical=vec3(clamp(path/256.0,0.0,1.0));
            gl_FragColor=vec4(mix(original,clamp(optical,0.0,u_SpecularScale.w),visibility),1.0);
            return;
        }
    }
    gl_FragColor=vec4(clamp(rgb,0.0,u_SpecularScale.w)*visibility,alpha*visibility);''')
edit('code/rend2/tr_dw_water.inc','static qboolean DW_DrawWater(shaderCommands_t *input, int deformGen, const vec5_t deformParams)','''/* Reuse the actual affine stage transform, including scale/scroll/stretch.
   Do not infer motion from hardcoded world-axis velocities. */
static int DW_AuthoredWaterFlow(shaderCommands_t *input, vec4_t rows[4])
{
    int s,b,m,n=0;
    for (s=0;s<MAX_SHADER_STAGES && input->xstages[s] && n<2;s++) {
        shaderStage_t *stage=input->xstages[s];
        for (b=0;b<NUM_TEXTURE_BUNDLES && n<2;b++) {
            textureBundle_t *bundle=&stage->bundle[b];
            qboolean scroll=qfalse, unsupported=qfalse;
            vec4_t tex[8];
            if (!bundle->image[0] || bundle->isLightmap || bundle->tcGen!=TCGEN_TEXTURE) continue;
            for (m=0;m<bundle->numTexMods;m++) {
                if (bundle->texMods[m].type==TMOD_SCROLL) scroll=qtrue;
                if (bundle->texMods[m].type==TMOD_TURBULENT) unsupported=qtrue;
            }
            if (!scroll || unsupported) continue;
            ComputeTexMods(stage,b,tex);
            Vector4Copy(tex[0],rows[2*n]);
            Vector4Copy(tex[1],rows[2*n+1]);
            n++;
        }
    }
    return n;
}
/* Capture exactly once per eligible main view, before the first optical water
   batch. Earlier translucent batches can be present; never claim pure opaque
   scene capture. Full viewport and same-size HDR/depth only; fail open. */
static qboolean DW_WaterCaptureScene(void)
{
    FBO_t *src=glState.currentFBO;
    if (!r_dwWaterOptics || !r_dwWaterOptics->integer || !tr.dwWaterSceneFbo ||
        !glRefConfig.framebufferBlit || !src || src!=tr.renderFbo ||
        backEnd.viewParms.targetFbo || backEnd.viewParms.isPortal || backEnd.viewParms.isMirror ||
        (backEnd.viewParms.flags & (VPF_ORTHOGRAPHIC|VPF_SHADOWMAP|VPF_DEPTHSHADOW)) ||
        (backEnd.refdef.rdflags & (RDF_NOWORLDMODEL|RDF_SKYBOXPORTAL|RDF_DRAWINGSKY|RDF_UNDERWATER)) ||
        backEnd.viewParms.viewportX || backEnd.viewParms.viewportY ||
        backEnd.viewParms.viewportWidth!=src->width || backEnd.viewParms.viewportHeight!=src->height ||
        src->width!=tr.dwWaterSceneFbo->width || src->height!=tr.dwWaterSceneFbo->height ||
        backEnd.viewParms.projectionMatrix[14]>=0.0f) return qfalse;
    if (tr.dwWaterCaptureAttempted && tr.dwWaterCaptureFrame==backEnd.viewParms.frameCount &&
        tr.dwWaterCaptureScene==backEnd.viewParms.frameSceneNum) return tr.dwWaterCaptureValid;
    tr.dwWaterCaptureAttempted=qtrue;
    tr.dwWaterCaptureFrame=backEnd.viewParms.frameCount;
    tr.dwWaterCaptureScene=backEnd.viewParms.frameSceneNum;
    tr.dwWaterCaptureValid=qfalse;
    FBO_FastBlit(src,NULL,tr.dwWaterSceneFbo,NULL,GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT,GL_NEAREST);
    FBO_Bind(src);
    GL_Scissor(backEnd.viewParms.viewportX,backEnd.viewParms.viewportY,
        backEnd.viewParms.viewportWidth,backEnd.viewParms.viewportHeight);
    tr.dwWaterCaptureValid=(qglGetError()==GL_NO_ERROR);
    {
        static int last=-1;
        if (last!=(int)tr.dwWaterCaptureValid) {
            last=tr.dwWaterCaptureValid;
            ri.Printf(PRINT_ALL,"DW Water V3A CAPTURE valid=%d size=%dx%d\\n",last,src->width,src->height);
        }
    }
    return tr.dwWaterCaptureValid;
}
static qboolean DW_DrawWater(shaderCommands_t *input, int deformGen, const vec5_t deformParams)''')
edit('code/rend2/tr_dw_water.inc','    vec4_t options={0,0,0,0};','''    vec4_t options={0,0,0,0};
    vec4_t flowRows[4]={{1,0,0,0},{0,1,0,0},{1,0,0,0},{0,1,0,0}};
    vec4_t viewInfo={0,0,0,0};
    vec2_t invRes={0,0};
    int flowLayers=0;''')
edit('code/rend2/tr_dw_water.inc','    sp=&tr.dwWaterShader[cube?1:0];','''    if (r_dwWaterFlow && r_dwWaterFlow->integer)
        flowLayers=DW_AuthoredWaterFlow(input,flowRows);
    options[2]=(float)flowLayers;
    if (!opaque && r_dwWaterMode->integer==2 && DW_WaterCaptureScene()) {
        options[3]=(float)r_dwWaterOptics->integer;
        VectorSet4(viewInfo,backEnd.viewParms.projectionMatrix[10],backEnd.viewParms.projectionMatrix[14],6.0f,512.0f);
        VectorSet2(invRes,1.0f/tr.dwWaterSceneFbo->width,1.0f/tr.dwWaterSceneFbo->height);
        GL_BindToTMU(tr.dwWaterSceneColor,TB_DIFFUSEMAP);
        GL_BindToTMU(tr.dwWaterSceneDepth,TB_LIGHTMAP);
    }
    sp=&tr.dwWaterShader[cube?1:0];''')
edit('code/rend2/tr_dw_water.inc','    GLSL_SetUniformVec4(sp,UNIFORM_COLOR,options);','''    GLSL_SetUniformVec4(sp,UNIFORM_COLOR,options);
    GLSL_SetUniformVec4(sp,UNIFORM_DIFFUSETEXMATRIX0,flowRows[0]);
    GLSL_SetUniformVec4(sp,UNIFORM_DIFFUSETEXMATRIX1,flowRows[1]);
    GLSL_SetUniformVec4(sp,UNIFORM_DIFFUSETEXMATRIX2,flowRows[2]);
    GLSL_SetUniformVec4(sp,UNIFORM_DIFFUSETEXMATRIX3,flowRows[3]);
    GLSL_SetUniformVec4(sp,UNIFORM_VIEWINFO,viewInfo);
    GLSL_SetUniformVec2(sp,UNIFORM_INVTEXRES,invRes);''')
edit('code/rend2/tr_dw_water.inc','DW Water V2.2 DRAW map=%s material=%s mode=%d profile=%d sort=%.1f opaque=%d natural=%d cubemap=%d indexes=%d\\n','DW Water V3A DRAW map=%s material=%s mode=%d profile=%d sort=%.1f opaque=%d natural=%d cubemap=%d indexes=%d flow=%d optics=%d time=%.3f\\n')
edit('code/rend2/tr_dw_water.inc','current,input->shader->name,r_dwWaterMode->integer,p,input->shader->sort,opaque,natural,cube?input->cubemapIndex:0,input->numIndexes);','current,input->shader->name,r_dwWaterMode->integer,p,input->shader->sort,opaque,natural,cube?input->cubemapIndex:0,input->numIndexes,flowLayers,(int)options[3],(double)input->shaderTime);')
edit('code/rend2/tr_dw_water.inc','DW Water V2.2 SKIP','DW Water V3A SKIP')
# Front-end plane inventory is diagnostic only: no recursion and no additional views.
edit('code/rend2/tr_main.c','void R_SortDrawSurfs( drawSurf_t *drawSurfs, int numDrawSurfs ) {','''#include "tr_dw_water_policy.inc"
static void DW_WaterPlaneAudit(drawSurf_t *drawSurfs,int count)
{
    static char map[MAX_QPATH];
    static int lastCount=-1;
    float planes[32];
    int groups=0, candidates=0, unsupported=0, overflow=0, i;
    if (!r_dwWaterMode || r_dwWaterMode->integer!=3 || !tr.world ||
        tr.viewParms.isPortal || tr.viewParms.isMirror || tr.viewParms.targetFbo ||
        (tr.viewParms.flags & (VPF_SHADOWMAP|VPF_DEPTHSHADOW)) ||
        (tr.refdef.rdflags & (RDF_NOWORLDMODEL|RDF_SKYBOXPORTAL|RDF_DRAWINGSKY))) return;
    if (Q_stricmp(map,tr.world->baseName)) {
        Q_strncpyz(map,tr.world->baseName,sizeof(map));
        lastCount=-1;
    }
    for (i=0;i<count;i++) {
        shader_t *s;
        int e,f,d,p,a,j;
        surfaceType_t *type=drawSurfs[i].surface;
        srfBspSurface_t *surf;
        float z;
        R_DecomposeSort(drawSurfs[i].sort,&e,&s,&f,&d,&p,&a);
        if (e!=REFENTITYNUM_WORLD || !DW_WaterMaterial(s,qtrue)) continue;
        candidates++;
        if (!type || (*type!=SF_FACE && *type!=SF_TRIANGLES)) {unsupported++;continue;}
        surf=(srfBspSurface_t *)type;
        if (!surf->verts || surf->numVerts<3 || s->numDeforms) {unsupported++;continue;}
        z=surf->verts[0].xyz[2];
        for (j=1;j<surf->numVerts;j++) if (fabs(surf->verts[j].xyz[2]-z)>0.25f) break;
        if (j<surf->numVerts) {unsupported++;continue;}
        for (j=0;j<groups;j++) if (fabs(planes[j]-z)<0.5f) break;
        if (j==groups) {
            if (groups==32) {overflow++;continue;}
            planes[groups++]=z;
        }
    }
    if (candidates && lastCount!=candidates) {
        lastCount=candidates;
        ri.Printf(PRINT_ALL,"DW Water V3A PLANES map=%s visibleCandidates=%d horizontalGroups=%d unsupported=%d overflow=%d\\n",
            map,candidates,groups,unsupported,overflow);
        for (i=0;i<groups;i++) ri.Printf(PRINT_ALL,"DW Water V3A PLANE z=%.3f\\n",planes[i]);
    }
}
void R_SortDrawSurfs( drawSurf_t *drawSurfs, int numDrawSurfs ) {''')
edit('code/rend2/tr_main.c','R_RadixSort( drawSurfs, numDrawSurfs );','R_RadixSort( drawSurfs, numDrawSurfs );\n\tDW_WaterPlaneAudit(drawSurfs,numDrawSurfs);')
# Remove unused static policy function warning in front end: use state guard in audit reporting.
edit('code/rend2/tr_main.c','        candidates++;\n        if (!type','''        candidates++;
        if (lastCount<0 && s->stages[0])
            ri.Printf(PRINT_DEVELOPER,"DW Water V3A material=%s sort=%.1f stateSafe=%d\\n",s->name,s->sort,
                DW_WaterSortSafe(s->sort,s->stages[0]->stateBits,s->numDeforms));
        if (!type''')
print('V3A patch applied: authored flow, diagnostic planes, isolated refraction prototype; no planar reflection.')
