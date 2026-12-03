from pathlib import Path
r=Path('source/SP/code/rend2')
def edit(name,a,b):
    p=r/name
    d=p.read_bytes()
    a=a.encode();b=b.encode()
    assert d.count(a)==1,(name,a,d.count(a))
    p.write_bytes(d.replace(a,b,1))
edit('tr_local.h','extern cvar_t *r_dwGlassReflection, *r_dwGlassStrength;','extern cvar_t *r_dwGlassReflection, *r_dwGlassStrength;\nextern cvar_t *r_dwGlassEntityVisibility, *r_dwGlassStable;')
edit('tr_init.c','cvar_t *r_dwGlassReflection, *r_dwGlassStrength;','cvar_t *r_dwGlassReflection, *r_dwGlassStrength;\ncvar_t *r_dwGlassEntityVisibility, *r_dwGlassStable;')
edit('tr_init.c','    ri.Cvar_CheckRange(r_dwGlassStrength,0,2,qfalse);','''    ri.Cvar_CheckRange(r_dwGlassStrength,0,2,qfalse);
    r_dwGlassEntityVisibility=ri.Cvar_Get("r_dwGlassEntityVisibility","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwGlassEntityVisibility,0,1,qtrue);
    r_dwGlassStable=ri.Cvar_Get("r_dwGlassStable","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwGlassStable,0,1,qtrue);''')
edit('tr_main.c','static int s_dwGlassSeenCapacity;','''static int s_dwGlassSeenCapacity;
/* One glass command per frame; keep its entity snapshot and draws alive
   until backend consumption. Never use the primary draw storage for collection. */
static trRefEntity_t *s_dwGlassEntities;
static int s_dwGlassEntityCapacity;
static int s_dwGlassCaptureCount, s_dwGlassCaptureLimit;
static drawSurf_t *s_dwGlassCapture;
static qboolean s_dwGlassCaptureOverflow;
static void R_AddEntitySurface(int entityNum);''')
edit('tr_main.c','        s_dwGlassSeenCapacity=0;','''        s_dwGlassSeenCapacity=0;
        free(s_dwGlassEntities); s_dwGlassEntities=NULL;
        s_dwGlassEntityCapacity=0;
        s_dwGlassCapture=NULL;''')
edit('tr_main.c','\tindex = tr.refdef.numDrawSurfs;\n\tif (index == R_DrawSurfCapacity()) {','''    if (s_dwGlassCapture) {
        drawSurf_t *ds;
        if (s_dwGlassCaptureCount>=s_dwGlassCaptureLimit) {s_dwGlassCaptureOverflow=qtrue;return;}
        ds=s_dwGlassCapture+s_dwGlassCaptureCount++;
        Com_Memset(ds,0,sizeof(*ds));
        ds->sort=(shader->sortedIndex<<QSORT_SHADERNUM_SHIFT) |
            (atiTess<<QSORT_ATI_TESS_SHIFT) | tr.shiftedEntityNum |
            (fogIndex<<QSORT_FOGNUM_SHIFT);
        ds->surface=surface; ds->cubemapIndex=cubemap;
        return;
    }
\tindex = tr.refdef.numDrawSurfs;
\tif (index == R_DrawSurfCapacity()) {''')
# Glass-only independent collection; water and V1 diagnostic path remain identical.
edit('tr_world.c','    for (i=0;i<mainCount && !c.overflow;i++) {\n        int e,f,d,p,a;','''    for (i=0;i<mainCount && !c.overflow;i++) {
        int e,f,d,p,a;
        if (tr.dwGlassFbo && view->targetFbo==tr.dwGlassFbo &&
            r_dwGlassEntityVisibility && r_dwGlassEntityVisibility->integer) break;''')
edit('tr_dw_glass_view.inc','static void DW_QueuePlanarGlass(drawSurf_t *drawSurfs,int count) {','''/* Reuse the normal model submission functions with the reflected camera.
   Entity lighting, frame normalization, axis length and needDlights updates
   affect only the private copy referenced by the queued glass draw command. */
static int DW_GlassCollectModels(int first,int *models,int *health,int *healthDraws) {
    int i,oldNum=tr.currentEntityNum,oldShift=tr.shiftedEntityNum;
    model_t *oldModel=tr.currentModel;
    trRefEntity_t *oldEnt=tr.currentEntity;
    orientationr_t oldOr=tr.or;
    frontEndCounters_t oldPC=tr.pc;
    *models=*health=*healthDraws=0;
    s_dwGlassCapture=s_dwGlassList;
    s_dwGlassCaptureCount=first;
    s_dwGlassCaptureLimit=DW_REFLECT_LIST_LIMIT;
    s_dwGlassCaptureOverflow=qfalse;
    if (r_drawentities->integer) for(i=0;i<tr.refdef.num_entities && !s_dwGlassCaptureOverflow;i++) {
        trRefEntity_t *ent=tr.refdef.entities+i;
        model_t *m;
        int before, isHealth;
        if(ent->e.reType!=RT_MODEL || (ent->e.renderfx&(RF_FIRST_PERSON|RF_DEPTHHACK)) ||
           (ent->e.reFlags&(REFLAG_ZOMBIEFX|REFLAG_ZOMBIEFX2))) continue;
        m=R_GetModelByHandle(ent->e.hModel);
        if(!m || !(m->type==MOD_MESH || m->type==MOD_MDS || m->type==MOD_MDR || m->type==MOD_IQM)) continue;
        isHealth=!Q_stricmp(m->name,"models/powerups/health/health_w.md3");
        if(isHealth) (*health)++;
        before=s_dwGlassCaptureCount;
        R_AddEntitySurface(i);
        if(s_dwGlassCaptureCount>before) {
            (*models)++;
            if(isHealth) *healthDraws+=s_dwGlassCaptureCount-before;
        }
    }
    s_dwGlassCapture=NULL;
    tr.currentEntity=oldEnt;tr.currentEntityNum=oldNum;tr.shiftedEntityNum=oldShift;
    tr.currentModel=oldModel;tr.or=oldOr;tr.pc=oldPC;
    return s_dwGlassCaptureOverflow?-1:s_dwGlassCaptureCount;
}
static void DW_QueuePlanarGlass(drawSurf_t *drawSurfs,int count) {''')
edit('tr_dw_glass_view.inc','    static int lastFrame=-1;','''    static int lastFrame=-1,lastReport=-10000,lastMode=-1;
    static vec3_t lastOrigin;
    trRefEntity_t *mainEntities=tr.refdef.entities;
    qboolean independent=r_dwGlassEntityVisibility && r_dwGlassEntityVisibility->integer;
    qboolean stable=r_dwGlassStable && r_dwGlassStable->integer;
    int modelCount=0,healthCount=0,healthDraws=0;''')
edit('tr_dw_glass_view.inc','''    if(!Q_stricmp(lastMap,tr.world->baseName) && tr.frameCount>lastFrame && tr.frameCount-lastFrame<=2)
        for(j=0;j<groups;j++) if(DotProduct(lastPlane,planes[j])>0.9999f && fabsf(lastPlane[3]-planes[j][3])<0.35f && scores[j]>=bestScore*0.8f) {best=j;break;}''','''    if(!Q_stricmp(lastMap,tr.world->baseName) && tr.frameCount>lastFrame && tr.frameCount-lastFrame<=2) {
        vec3_t motion;
        float threshold=0.8f;
        VectorSubtract(tr.viewParms.or.origin,lastOrigin,motion);
        /* Retain a still-visible pane when looking around; switch only for a
           materially stronger candidate when moving. Never merge separate panes. */
        if(stable) threshold=VectorLengthSquared(motion)<=4.0f?0.35f:0.60f;
        for(j=0;j<groups;j++) if(DotProduct(lastPlane,planes[j])>0.9999f &&
            fabsf(lastPlane[3]-planes[j][3])<0.35f && scores[j]>=bestScore*threshold) {best=j;break;}
    }''')
edit('tr_dw_glass_view.inc','''    if(n<=0) return;
    R_RadixSort(s_dwGlassList,n);
    tr.viewParms=reflected; R_RotateForViewer(); R_SetupProjectionZ(&tr.viewParms);''','''    if(n<=0) return;
    if(independent && tr.refdef.num_entities>s_dwGlassEntityCapacity) {
        trRefEntity_t *next=realloc(s_dwGlassEntities,(size_t)tr.refdef.num_entities*sizeof(*next));
        if(!next) return;
        s_dwGlassEntities=next;s_dwGlassEntityCapacity=tr.refdef.num_entities;
    }
    tr.viewParms=reflected; R_RotateForViewer(); R_SetupProjectionZ(&tr.viewParms);
    if(independent && tr.refdef.num_entities>0) {
        Com_Memcpy(s_dwGlassEntities,mainEntities,(size_t)tr.refdef.num_entities*sizeof(*mainEntities));
        tr.refdef.entities=s_dwGlassEntities;
        n=DW_GlassCollectModels(n,&modelCount,&healthCount,&healthDraws);
    }
    if(n<=0) {tr.refdef.entities=mainEntities;tr.viewParms=old;tr.or=saved;return;}
    R_RadixSort(s_dwGlassList,n);''')
edit('tr_dw_glass_view.inc','''        Q_strncpyz(lastMap,tr.world->baseName,sizeof(lastMap));Vector4Copy(planes[best],lastPlane);lastFrame=tr.frameCount;''','''        if(lastMode!=independent || (r_dwGlassReflection->integer==2 &&
           (tr.refdef.time<lastReport || tr.refdef.time-lastReport>=1000))) {
            ri.Printf(PRINT_ALL,"DW Glass V2 independent=%d stable=%d groups=%d models=%d healthSubmitted=%d healthDraws=%d reflected=%d\\n",
                independent,stable,groups,modelCount,healthCount,healthDraws,n);
            lastMode=independent;lastReport=tr.refdef.time;
        }
        Q_strncpyz(lastMap,tr.world->baseName,sizeof(lastMap));Vector4Copy(planes[best],lastPlane);lastFrame=tr.frameCount;
        VectorCopy(old.or.origin,lastOrigin);''')
edit('tr_dw_glass_view.inc','    tr.viewParms=old;tr.or=saved;\n}','    tr.refdef.entities=mainEntities;tr.viewParms=old;tr.or=saved;\n}')
# Subtle quality adjustment; preserve diagnostics, original alpha compositing, and texture resolution.
edit('tr_dw_glass_glsl.inc','float f=0.08+0.34*pow','float f=0.10+0.36*pow')
print('PASS V2 isolated model capture, stable selection and Fresnel adjustment')
