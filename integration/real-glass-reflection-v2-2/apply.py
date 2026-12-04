from pathlib import Path
r=Path('source/SP/code/rend2')
def edit(name,a,b):
    p=r/name; d=p.read_bytes(); a=a.encode(); b=b.encode()
    assert d.count(a)==1,(name,a,d.count(a))
    p.write_bytes(d.replace(a,b,1))
def replace(name,a,b,expected):
    p=r/name; d=p.read_bytes(); a=a.encode(); b=b.encode()
    assert d.count(a)==expected,(name,a,d.count(a))
    p.write_bytes(d.replace(a,b))
edit('tr_local.h','    image_t *dwGlassColor,*dwGlassDepth;\n    FBO_t *dwGlassFbo,*dwGlassMsaaFbo;\n    qboolean dwGlassQueued,dwGlassValid;\n    int dwGlassQueuedFrame,dwGlassFrame,dwGlassScene;\n    vec4_t dwGlassPlane;','''#define DW_GLASS_MAX_PLANES 4
    image_t *dwGlassColor[DW_GLASS_MAX_PLANES],*dwGlassDepth[DW_GLASS_MAX_PLANES];
    FBO_t *dwGlassFbo[DW_GLASS_MAX_PLANES],*dwGlassMsaaFbo;
    qboolean dwGlassQueued,dwGlassValid[DW_GLASS_MAX_PLANES];
    int dwGlassQueuedFrame,dwGlassFrame[DW_GLASS_MAX_PLANES],dwGlassScene[DW_GLASS_MAX_PLANES];
    vec4_t dwGlassPlane[DW_GLASS_MAX_PLANES];''')
edit('tr_local.h','extern cvar_t *r_dwGlassQuality;','extern cvar_t *r_dwGlassQuality,*r_dwGlassPlanes;')
edit('tr_local.h','extern trGlobals_t\ttr;','''extern trGlobals_t\ttr;
static ID_INLINE int DW_GlassSlotForFbo(const FBO_t *f) {
    int i;
    if(f) for(i=0;i<DW_GLASS_MAX_PLANES;i++) if(tr.dwGlassFbo[i]==f) return i;
    return -1;
}''')
edit('tr_init.c','cvar_t *r_dwGlassQuality;','cvar_t *r_dwGlassQuality,*r_dwGlassPlanes;')
edit('tr_init.c','    ri.Cvar_CheckRange(r_dwGlassQuality,0,3,qtrue);','''    ri.Cvar_CheckRange(r_dwGlassQuality,0,3,qtrue);
    r_dwGlassPlanes=ri.Cvar_Get("r_dwGlassPlanes","2",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwGlassPlanes,1,DW_GLASS_MAX_PLANES,qtrue);''')
# Keep a shared multisample scratch buffer, with separate resolved attachments.
p=r/'tr_image.c';d=p.read_bytes()
a=d.index(b'            tr.dwGlassColor=R_CreateImage(')
b=d.index(b'\n        }',a)
d=d[:a]+b'''            int slot;
            for(slot=0;slot<DW_GLASS_MAX_PLANES;slot++) {
                char name[MAX_QPATH];
                Com_sprintf(name,sizeof(name),"*dwGlassColor%d",slot);
                tr.dwGlassColor[slot]=R_CreateImage(name,NULL,gw,gh,IMGTYPE_COLORALPHA,
                    IMGFLAG_NO_COMPRESSION|IMGFLAG_CLAMPTOEDGE,hdrFormat);
                Com_sprintf(name,sizeof(name),"*dwGlassDepth%d",slot);
                tr.dwGlassDepth[slot]=R_CreateImage(name,NULL,gw,gh,IMGTYPE_COLORALPHA,
                    IMGFLAG_NO_COMPRESSION|IMGFLAG_CLAMPTOEDGE,GL_DEPTH_COMPONENT24);
                qglTextureParameterfEXT(tr.dwGlassDepth[slot]->texnum,GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
                qglTextureParameterfEXT(tr.dwGlassDepth[slot]->texnum,GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
                qglTextureParameterfEXT(tr.dwGlassDepth[slot]->texnum,GL_TEXTURE_2D,GL_TEXTURE_COMPARE_MODE,GL_NONE);
            }'''+d[b:];p.write_bytes(d)
p=r/'tr_fbo.c';d=p.read_bytes();a=d.index(b'    if (tr.renderFbo && tr.dwGlassColor &&');b=d.index(b'    ri.Printf(PRINT_ALL,"DW Water V3B FBO budget total=',a)
d=d[:a]+br'''    if(tr.renderFbo && tr.dwGlassColor[0] && tr.dwGlassDepth[0]) {
        int slot,available=0;
        for(slot=0;slot<DW_GLASS_MAX_PLANES && tr.numFBOs<MAX_FBOS;slot++) {
            FBO_t *f;
            char name[MAX_QPATH];
            if(!tr.dwGlassColor[slot] || !tr.dwGlassDepth[slot]) break;
            Com_sprintf(name,sizeof(name),"_dwGlassReflection%d",slot);
            f=FBO_Create(name,tr.dwGlassColor[slot]->width,tr.dwGlassColor[slot]->height);
            FBO_AttachImage(f,tr.dwGlassColor[slot],GL_COLOR_ATTACHMENT0,0);
            FBO_AttachImage(f,tr.dwGlassDepth[slot],GL_DEPTH_ATTACHMENT,0);
            if(!R_CheckFBO(f)) break;
            tr.dwGlassFbo[slot]=f;available++;
            /* Preserve the original V2.1 primary MSAA allocation priority. */
            if(slot==0 && (r_dwGlassQuality->integer==1 || r_dwGlassQuality->integer==2) &&
               multisample>=2 && glRefConfig.framebufferBlit && tr.numFBOs<MAX_FBOS) {
                FBO_t *aa=FBO_Create("_dwGlassMSAA",f->width,f->height);
                FBO_CreateBuffer(aa,hdrFormat,0,2);
                FBO_CreateBuffer(aa,GL_DEPTH_COMPONENT24,0,2);
                if(R_CheckFBO(aa)) {
                    GLint samples=0;
                    FBO_t *previous=glState.currentFBO;
                    FBO_Bind(aa);qglGetIntegerv(GL_SAMPLES,&samples);FBO_Bind(previous);
                    if(samples>=2) tr.dwGlassMsaaFbo=aa;
                }
            }
        }
        ri.Printf(PRINT_ALL,"DW Glass V2.2 FBO slots=%d quality=%d size=%dx%d samples=%d\n",
            available,r_dwGlassQuality->integer,tr.dwGlassColor[0]->width,tr.dwGlassColor[0]->height,tr.dwGlassMsaaFbo?2:1);
    }
'''+d[b:];p.write_bytes(d)
edit('tr_glsl.c','    if (!tr.dwGlassFbo) return;','    if (!tr.dwGlassFbo[0]) return;')
replace('tr_backend.c','tr.dwGlassFbo && backEnd.viewParms.targetFbo==tr.dwGlassFbo','DW_GlassSlotForFbo(backEnd.viewParms.targetFbo)>=0',1)
replace('tr_backend.c','tr.dwGlassFbo && cmd->viewParms.targetFbo==tr.dwGlassFbo','DW_GlassSlotForFbo(cmd->viewParms.targetFbo)>=0',3)
edit('tr_backend.c','''    tr.dwGlassValid=qfalse;
    if(!r_dwGlassReflection->integer || !tr.dwGlassFbo || backEnd.viewParms.targetFbo!=tr.dwGlassFbo) return;
    FBO_Bind(tr.dwGlassMsaaFbo?tr.dwGlassMsaaFbo:tr.dwGlassFbo);''','''    int slot=DW_GlassSlotForFbo(cmd->viewParms.targetFbo);
    if(slot<0) return;
    tr.dwGlassValid[slot]=qfalse;
    if(!r_dwGlassReflection->integer) return;
    FBO_Bind(tr.dwGlassMsaaFbo?tr.dwGlassMsaaFbo:tr.dwGlassFbo[slot]);''')
edit('tr_backend.c','FBO_FastBlit(tr.dwGlassMsaaFbo,NULL,tr.dwGlassFbo,NULL,','FBO_FastBlit(tr.dwGlassMsaaFbo,NULL,tr.dwGlassFbo[slot],NULL,')
edit('tr_backend.c','''    tr.dwGlassFrame=cmd->viewParms.frameCount;tr.dwGlassScene=cmd->viewParms.frameSceneNum;
    VectorCopy(cmd->viewParms.portalPlane.normal,tr.dwGlassPlane);tr.dwGlassPlane[3]=cmd->viewParms.portalPlane.dist-0.25f;
    tr.dwGlassValid=qtrue;''','''    tr.dwGlassFrame[slot]=cmd->viewParms.frameCount;tr.dwGlassScene[slot]=cmd->viewParms.frameSceneNum;
    VectorCopy(cmd->viewParms.portalPlane.normal,tr.dwGlassPlane[slot]);tr.dwGlassPlane[slot][3]=cmd->viewParms.portalPlane.dist-0.25f;
    tr.dwGlassValid[slot]=qtrue;''')
# Invalidate previous slot metadata at the start of the new capture set.
edit('tr_backend.c','    tr.dwGlassValid[slot]=qfalse;','''    if(slot==0) Com_Memset(tr.dwGlassValid,0,sizeof(tr.dwGlassValid));
    tr.dwGlassValid[slot]=qfalse;''')
replace('tr_shade.c','(tr.dwGlassFbo && backEnd.viewParms.targetFbo==tr.dwGlassFbo)','(DW_GlassSlotForFbo(backEnd.viewParms.targetFbo)>=0)',2)
edit('tr_world.c','tr.dwGlassFbo && c->view->targetFbo==tr.dwGlassFbo','DW_GlassSlotForFbo(c->view->targetFbo)>=0')
edit('tr_world.c','tr.dwGlassFbo && view->targetFbo==tr.dwGlassFbo','DW_GlassSlotForFbo(view->targetFbo)>=0')
# Per-slot immutable storage for queued commands.
edit('tr_main.c','static drawSurf_t *s_dwGlassList;','static drawSurf_t *s_dwGlassList[DW_GLASS_MAX_PLANES];')
edit('tr_main.c','static trRefEntity_t *s_dwGlassEntities;\nstatic int s_dwGlassEntityCapacity;','static trRefEntity_t *s_dwGlassEntities[DW_GLASS_MAX_PLANES];\nstatic int s_dwGlassEntityCapacity[DW_GLASS_MAX_PLANES];')
edit('tr_main.c','''        free(s_dwGlassList); s_dwGlassList=NULL;
        free(s_dwGlassSeen); s_dwGlassSeen=NULL;
        s_dwGlassSeenCapacity=0;
        free(s_dwGlassEntities); s_dwGlassEntities=NULL;
        s_dwGlassEntityCapacity=0;''','''        int slot;
        for(slot=0;slot<DW_GLASS_MAX_PLANES;slot++) {
            free(s_dwGlassList[slot]);s_dwGlassList[slot]=NULL;
            free(s_dwGlassEntities[slot]);s_dwGlassEntities[slot]=NULL;
            s_dwGlassEntityCapacity[slot]=0;
        }
        free(s_dwGlassSeen); s_dwGlassSeen=NULL;
        s_dwGlassSeenCapacity=0;'''.replace('        int slot;','        int slot;'))
# C99 is used by the renderer. Leave collection scratch shared; only final lists are retained.
edit('tr_dw_glass_view.inc','static int DW_GlassCollectModels(int first,','static int DW_GlassCollectModels(int slot,int first,')
edit('tr_dw_glass_view.inc','s_dwGlassCapture=s_dwGlassList;','s_dwGlassCapture=s_dwGlassList[slot];')
p=r/'tr_dw_glass_view.inc';d=p.read_bytes()
a=d.index(b'static void DW_QueuePlanarGlass(')
old=d[a:].decode()
start=old.index('    old=tr.viewParms; reflected=old; saved=tr.or;')
end=old.index('        if(Q_stricmp(lastMap')
capture=old[start:end]
capture=capture.replace('planes[best]','plane').replace('tr.dwGlassFbo','tr.dwGlassFbo[slot]').replace('s_dwGlassList','s_dwGlassList[slot]').replace('s_dwGlassEntities','s_dwGlassEntities[slot]').replace('s_dwGlassEntityCapacity','s_dwGlassEntityCapacity[slot]').replace('DW_GlassCollectModels(n,','DW_GlassCollectModels(slot,n,').replace('return;','return qfalse;')
helper='''static qboolean DW_GlassQueueOne(int slot,const vec4_t plane,drawSurf_t *drawSurfs,int count,int groups) {
    viewParms_t old,reflected;
    orientationr_t saved;
    trRefEntity_t *mainEntities=tr.refdef.entities;
    qboolean independent=r_dwGlassEntityVisibility && r_dwGlassEntityVisibility->integer;
    int i,n,modelCount=0,healthCount=0,healthDraws=0;
    static int lastReport[DW_GLASS_MAX_PLANES];
    static int lastMode[DW_GLASS_MAX_PLANES]={-1,-1,-1,-1};
'''+capture+r'''        if(lastMode[slot]!=independent || (r_dwGlassReflection->integer==2 &&
           (tr.refdef.time<lastReport[slot] || tr.refdef.time-lastReport[slot]>=1000))) {
            ri.Printf(PRINT_ALL,"DW Glass V2.2 slot=%d groups=%d plane=(%.3f %.3f %.3f %.2f) models=%d healthSubmitted=%d healthDraws=%d reflected=%d\n",
              slot,groups,(double)plane[0],(double)plane[1],(double)plane[2],(double)plane[3],modelCount,healthCount,healthDraws,n);
            lastMode[slot]=independent;lastReport[slot]=tr.refdef.time;
        }
        R_AddDrawSurfCmd(s_dwGlassList[slot],n);
        tr.refdef.entities=mainEntities;tr.viewParms=old;tr.or=saved;
        return qtrue;
    }
    tr.refdef.entities=mainEntities;tr.viewParms=old;tr.or=saved;
    return qfalse;
}
'''
guard=old[old.index('    if (!r_dwGlassReflection'):old.index('    for(i=0;i<count;i++)')]
guard=guard.replace('!tr.dwGlassFbo','!tr.dwGlassFbo[0]')
collect=old[old.index('    for(i=0;i<count;i++)'):old.index('    for(j=0;j<groups;j++) if(scores[j]>bestScore)')]
queue='''static void DW_QueuePlanarGlass(drawSurf_t *drawSurfs,int count) {
    vec4_t planes[64],candidate;
    float scores[64],weight;
    int i,j,groups=0,slot=0,limit,best,attempts;
    static vec4_t lastPlanes[DW_GLASS_MAX_PLANES];
    static char lastMap[MAX_QPATH];
    static int lastFrame=-1,lastCount=0,lastReport=-10000;
    static vec3_t lastOrigin;
    qboolean consecutive,stable=r_dwGlassStable && r_dwGlassStable->integer;
    float threshold=0.8f;
'''+guard+collect+r'''    limit=MAX(1,MIN(DW_GLASS_MAX_PLANES,r_dwGlassPlanes->integer));
    consecutive=!Q_stricmp(lastMap,tr.world->baseName) && tr.frameCount>lastFrame && tr.frameCount-lastFrame<=2;
    if(consecutive && stable) {
        vec3_t motion;
        VectorSubtract(tr.viewParms.or.origin,lastOrigin,motion);
        threshold=VectorLengthSquared(motion)<=4.0f?0.35f:0.60f;
    }
    for(attempts=0;attempts<groups && slot<limit && tr.dwGlassFbo[slot];attempts++) {
        float bestScore=0.0f;
        best=-1;
        for(j=0;j<groups;j++) if(scores[j]>bestScore) {best=j;bestScore=scores[j];}
        if(best<0) break;
        if(consecutive && slot<lastCount)
            for(j=0;j<groups;j++) if(scores[j]>0.0f && scores[j]>=bestScore*threshold &&
                DotProduct(lastPlanes[slot],planes[j])>0.9999f && fabsf(lastPlanes[slot][3]-planes[j][3])<0.35f) {best=j;break;}
        scores[best]=0.0f;
        if(DW_GlassQueueOne(slot,planes[best],drawSurfs,count,groups)) {
            Vector4Copy(planes[best],lastPlanes[slot]);slot++;
        }
    }
    if(slot>0) {
        tr.dwGlassQueued=qtrue;tr.dwGlassQueuedFrame=tr.frameCount;
        if(r_dwGlassReflection->integer==2 && (tr.refdef.time<lastReport || tr.refdef.time-lastReport>=1000)) {
            ri.Printf(PRINT_ALL,"DW Glass V2.2 map=%s groups=%d active=%d limit=%d\n",tr.world->baseName,groups,slot,limit);
            lastReport=tr.refdef.time;
        }
    }
    Q_strncpyz(lastMap,tr.world->baseName,sizeof(lastMap));
    lastFrame=tr.frameCount;lastCount=slot;VectorCopy(tr.viewParms.or.origin,lastOrigin);
}
'''
p.write_bytes(d[:a]+(helper+queue).encode())
# Draw only captures tagged for this main view. Do not reuse stale slots.
p=r/'tr_dw_glass_draw.inc';d=p.read_bytes()
d=d.replace(b'#include "tr_dw_glass_policy.inc"\n',b'''#include "tr_dw_glass_policy.inc"
static qboolean DW_GlassSlotReady(int slot) {
    return tr.dwGlassValid[slot] && tr.dwGlassFbo[slot] &&
        tr.dwGlassFrame[slot]==backEnd.viewParms.frameCount &&
        tr.dwGlassScene[slot]==backEnd.viewParms.frameSceneNum;
}
''',1)
d=d.replace(b'!tr.dwGlassValid || !tr.dwGlassFbo ||',b'!tr.dwGlassFbo[0] ||',1)
d=d.replace(b'       tr.dwGlassFrame!=backEnd.viewParms.frameCount || tr.dwGlassScene!=backEnd.viewParms.frameSceneNum ||\n',b'',1)
d=d.replace(b'    return qtrue;\n}',b'''    return DW_GlassSlotReady(0);
}''',1)
d=d.replace(b'    unsigned int oldBits;',b'    unsigned int oldBits;\n    int slot,i,j;',1)
a=d.index(b'    GLSL_SetUniformVec4(sp,UNIFORM_COLOR,tr.dwGlassPlane);');b=d.index(b'    GL_State(oldBits);',a)
d=d[:a]+b'''    GLSL_SetUniformVec4(sp,UNIFORM_BASECOLOR,params);
    GLSL_SetUniformVec3(sp,UNIFORM_VIEWORIGIN,backEnd.viewParms.or.origin);GLSL_SetUniformVec2(sp,UNIFORM_INVTEXRES,inv);
    GL_State(GLS_SRCBLEND_SRC_ALPHA|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);
    for(slot=0;slot<DW_GLASS_MAX_PLANES;slot++) if(DW_GlassSlotReady(slot)) {
        vec4_t other[3]={{0,0,0,0},{0,0,0,0},{0,0,0,0}};
        /* Other planes are sent in ascending slot order. A signed priority
           is unnecessary: ties always go to the lower slot via params.z. */
        for(i=0,j=0;i<DW_GLASS_MAX_PLANES;i++) if(i!=slot) {
            if(DW_GlassSlotReady(i)) Vector4Copy(tr.dwGlassPlane[i],other[j]);
            j++;
        }
        params[2]=(float)slot;
        GLSL_SetUniformVec4(sp,UNIFORM_BASECOLOR,params);
        GLSL_SetUniformVec4(sp,UNIFORM_COLOR,tr.dwGlassPlane[slot]);
        GLSL_SetUniformVec4(sp,UNIFORM_VERTCOLOR,other[0]);
        GLSL_SetUniformVec4(sp,UNIFORM_NORMALSCALE,other[1]);
        GLSL_SetUniformVec4(sp,UNIFORM_SPECULARSCALE,other[2]);
        GL_BindToTMU(tr.dwGlassColor[slot],TB_SPECULARMAP);GL_BindToTMU(tr.dwGlassDepth[slot],TB_SHADOWMAP);
        R_DrawElements(input->numIndexes,input->firstIndex);
    }
'''+d[b:];p.write_bytes(d)
edit('tr_dw_glass_glsl.inc','"uniform vec4 u_BaseColor;\\n"','''"uniform vec4 u_BaseColor;\\\\n"
"uniform vec4 u_VertColor;\\\\n"
"uniform vec4 u_NormalScale;\\\\n"
"uniform vec4 u_SpecularScale;\\\\n"
"bool nearer(vec4 p,vec3 N,vec3 w,float d,bool earlier){\\\\n"
"    float e=abs(dot(p.xyz,w)-p.w);\\\\n"
"    return abs(dot(N,p.xyz))>=0.95 && e<=0.45 && (e<d || (earlier && e==d));\\\\n"
"}\\\\n"'''.replace('\\\\n','\\n'))
edit('tr_dw_glass_glsl.inc','"    if(abs(dot(u_Color.xyz,var_World)-u_Color.w)>0.45 || abs(dot(N,u_Color.xyz))<0.95) discard;\\n"','''"    float d=abs(dot(u_Color.xyz,var_World)-u_Color.w);\\\\n"
"    if(d>0.45 || abs(dot(N,u_Color.xyz))<0.95) discard;\\\\n"
"    if(nearer(u_VertColor,N,var_World,d,u_BaseColor.z>0.5) || nearer(u_NormalScale,N,var_World,d,u_BaseColor.z>1.5) || nearer(u_SpecularScale,N,var_World,d,u_BaseColor.z>2.5)) discard;\\\\n"'''.replace('\\\\n','\\n'))
print('PASS V2.2 per-plane immutable command lists, independent resolved color/depth, shared MSAA, exclusive nearest plane compositing')
