"""Apply only to exact Universal MSAA Edge V2 CP source."""
from pathlib import Path
r=Path('source/SP/code/rend2')
def edit(path,a,b):
    p=r/path
    d=p.read_bytes(); a=a.encode('ascii'); b=b.encode('ascii')
    assert d.count(a)==1,(path,a,d.count(a))
    p.write_bytes(d.replace(a,b,1))
edit('tr_local.h','extern cvar_t *r_dwWaterPlanar;','extern cvar_t *r_dwWaterPlanar;\nextern cvar_t *r_dwWaterReflectStable;')
edit('tr_local.h','void R_AddWorldSurfaces( void );','''void R_AddWorldSurfaces( void );
int R_DWBuildReflectionList(const viewParms_t *view,const drawSurf_t *mainList,int mainCount,
    drawSurf_t *out,int capacity,byte *seen,float waterZ);''')
edit('tr_init.c','cvar_t *r_dwWaterPlanar;','cvar_t *r_dwWaterPlanar;\ncvar_t *r_dwWaterReflectStable;')
edit('tr_init.c','    ri.Cvar_CheckRange(r_dwWaterPlanar,0,2,qtrue);','''    ri.Cvar_CheckRange(r_dwWaterPlanar,0,2,qtrue);
    r_dwWaterReflectStable=ri.Cvar_Get("r_dwWaterReflectStable","1",CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterReflectStable,0,1,qtrue);''')
# Separate draw list persists through backend command consumption. Only one
# reflection command per frame already enforced by V3B. Never grow/overwrite
# primary draw storage or mutate primary world visibility or light masks.
edit('tr_main.c','static drawSurfBuffer_t *s_drawSurfBuffer;','''static drawSurfBuffer_t *s_drawSurfBuffer;
#define DW_REFLECT_LIST_LIMIT 65536
static drawSurf_t *s_dwReflectionList;
static byte *s_dwReflectionSeen;
static int s_dwReflectionSeenCapacity;''')
edit('tr_main.c','void R_ResetDrawSurfStorage(qboolean shutdown) {','''void R_ResetDrawSurfStorage(qboolean shutdown) {
    if (shutdown) {
        free(s_dwReflectionList); s_dwReflectionList=NULL;
        free(s_dwReflectionSeen); s_dwReflectionSeen=NULL;
        s_dwReflectionSeenCapacity=0;
    }''')
edit('tr_main.c','static void DW_QueuePlanarWater(drawSurf_t *drawSurfs,int count)\n{','''/* Reflect the side planes of the primary camera, not its visibility list.
   For reflection H(x,y,z)=(x,y,2h-z), n'=(nx,ny,-nz), d'=d-2h*nz. */
static void DW_ReflectFrustum(viewParms_t *v,const viewParms_t *main,float h)
{
    int i;
    for (i=0;i<4;i++) {
        v->frustum[i]=main->frustum[i];
        v->frustum[i].normal[2]=-main->frustum[i].normal[2];
        v->frustum[i].dist=main->frustum[i].dist-2.0f*h*main->frustum[i].normal[2];
        v->frustum[i].type=PLANE_NON_AXIAL;
        SetPlaneSignbits(&v->frustum[i]);
    }
}
static void DW_QueuePlanarWater(drawSurf_t *drawSurfs,int count)
{''')
edit('tr_main.c','    int groups=0,best=-1,i,j;','''    int groups=0,best=-1,i,j;
    qboolean stable=r_dwWaterReflectStable && r_dwWaterReflectStable->integer;
    static char lastMap[MAX_QPATH];
    static int lastFrame=-1,lastStable=-1,lastListMode=-1;
    static float lastPlane;
    static vec3_t lastOrigin;
    int listCount=count, listMode=0;
    drawSurf_t *list=drawSurfs;''')
edit('tr_main.c','    if (best<0) return;\n    old=tr.viewParms; oldOrientation=tr.or;','''    if (best<0) return;
    if (stable && lastStable==1 && !Q_stricmp(lastMap,tr.world->baseName) &&
        tr.frameCount>lastFrame && tr.frameCount-lastFrame<=2) {
        vec3_t movement;
        VectorSubtract(tr.viewParms.or.origin,lastOrigin,movement);
        for (j=0;j<groups;j++) if (fabs(z[j]-lastPlane)<0.5f) {
            /* Keep the same visible water plane when only looking around.
               When moving, switch only for a clearly better candidate. */
            if (VectorLengthSquared(movement)<=4.0f || score[j]>=0.80f*bestScore)
                best=j;
            break;
        }
    }
    old=tr.viewParms; oldOrientation=tr.or;''')
edit('tr_main.c','    reflected.portalPlane.dist=z[best]+0.25f;','''    reflected.portalPlane.dist=z[best]+0.25f;
    if (stable) {
        /* A primary-view zFar can shrink when the camera looks at water.
           Use a view-angle-independent world extent for this isolated pass,
           respecting explicit r_zfar overrides. */
        vec3_t ext;
        int axis;
        DW_ReflectFrustum(&reflected,&old,z[best]);
        if (tr.world->nodes && tr.world->numnodes>0 && r_zfar->integer<=0) {
            for (axis=0;axis<3;axis++)
                ext[axis]=MAX(fabsf(tr.world->nodes[0].mins[axis]-reflected.or.origin[axis]),
                    fabsf(tr.world->nodes[0].maxs[axis]-reflected.or.origin[axis]));
            reflected.zFar=MAX(old.zFar,sqrtf(VectorLengthSquared(ext))+32.0f);
        }
    }''')
edit('tr_main.c','        q[2]=-1.0f; q[3]=(1.0f+old.projectionMatrix[10])/old.projectionMatrix[14];','''        q[2]=-1.0f; q[3]=stable?1.0f/reflected.zFar:
            (1.0f+old.projectionMatrix[10])/old.projectionMatrix[14];''')
edit('tr_main.c','''        tr.dwWaterReflectionQueued=qtrue;
        tr.dwWaterReflectionQueuedFrame=tr.frameCount;
        R_AddDrawSurfCmd(drawSurfs,count);''','''        if (stable && !(r_mapLightingLearn && r_mapLightingLearn->integer) &&
            tr.world->numWorldSurfaces>0) {
            if (!s_dwReflectionList)
                s_dwReflectionList=malloc((size_t)DW_REFLECT_LIST_LIMIT*sizeof(*s_dwReflectionList));
            if (s_dwReflectionSeenCapacity<tr.world->numWorldSurfaces) {
                byte *next=realloc(s_dwReflectionSeen,(size_t)tr.world->numWorldSurfaces);
                if (next) {
                    s_dwReflectionSeen=next;
                    s_dwReflectionSeenCapacity=tr.world->numWorldSurfaces;
                }
            }
            if (s_dwReflectionList && s_dwReflectionSeenCapacity>=tr.world->numWorldSurfaces) {
                int n=R_DWBuildReflectionList(&reflected,drawSurfs,count,s_dwReflectionList,
                    DW_REFLECT_LIST_LIMIT,s_dwReflectionSeen,z[best]);
                if (n>0) {
                    R_RadixSort(s_dwReflectionList,n);
                    list=s_dwReflectionList; listCount=n; listMode=1;
                } else listMode=-1;
            } else listMode=-1;
        }
        if (Q_stricmp(lastMap,tr.world->baseName) || lastStable!=stable ||
            lastListMode!=listMode || fabs(lastPlane-z[best])>=0.5f) {
            ri.Printf(PRINT_ALL,"DW Water Reflection Stability V1 map=%s stable=%d list=%d main=%d reflected=%d plane=%.2f groups=%d zFar=%.1f\\n",
                tr.world->baseName,stable,listMode,count,listCount,(double)z[best],groups,(double)reflected.zFar);
        }
        Q_strncpyz(lastMap,tr.world->baseName,sizeof(lastMap));
        lastStable=stable; lastFrame=tr.frameCount; lastListMode=listMode;
        lastPlane=z[best]; VectorCopy(old.or.origin,lastOrigin);
        tr.dwWaterReflectionQueued=qtrue;
        tr.dwWaterReflectionQueuedFrame=tr.frameCount;
        R_AddDrawSurfCmd(list,listCount);''')
# The separate traversal uses the *eye position* PVS and area connectivity,
# but the reflected frustum. No R_MarkLeaves, R_AddWorldSurface, R_DlightSurface,
# R_AddEntitySurface, view counters, shared visibility bits or shadow updates.
edit('tr_world.c','''/*
===============
R_MarkLeaves''','''/* Water-only, read-only reflected visibility. BSP traversal is bounded by
   four reflected side planes and connected/PVS leaves of the real eye.
   Deduplication and output storage are private to the reflection command. */
typedef struct {
    const viewParms_t *view;
    const byte *pvs;
    drawSurf_t *out;
    byte *seen;
    int count,capacity;
    float waterZ;
    qboolean overflow;
} dwReflectionCollect_t;

static qboolean DW_ReflectionBoxVisible(const dwReflectionCollect_t *c,const vec3_t lo,const vec3_t hi)
{
    int i,j;
    if (hi[2]<c->waterZ-8.0f) return qfalse;
    if (r_nocull->integer) return qtrue;
    for (i=0;i<4;i++) {
        const cplane_t *p=&c->view->frustum[i];
        float furthest=0.0f;
        for (j=0;j<3;j++)
            furthest+=p->normal[j]*(p->normal[j]>=0.0f?hi[j]:lo[j]);
        if (furthest<p->dist-8.0f) return qfalse;
    }
    return qtrue;
}
static qboolean DW_ReflectionShaderEligible(const shader_t *s)
{
    if (!s || s->isSky || s->isPortal || s==tr.shadowShader || s==tr.projectionShadowShader ||
        (s->contentFlags & (CONTENTS_WATER|CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_FOG)) ||
        !Q_stricmpn(s->name,"textures/liquids/",17) ||
        !(s->sort==SS_OPAQUE || s->sort==SS_SEE_THROUGH || s->sort==SS_DECAL)) return qfalse;
    return qtrue;
}
static void DW_ReflectionAppend(dwReflectionCollect_t *c,msurface_t *s,int entity,int fog)
{
    drawSurf_t *ds;
    if (!s->data || !DW_ReflectionShaderEligible(s->shader) ||
        (s->shader->remappedShader && !DW_ReflectionShaderEligible(s->shader->remappedShader)) ||
        (*s->data!=SF_FACE && *s->data!=SF_GRID && *s->data!=SF_TRIANGLES) ||
        (r_nocurves->integer && *s->data==SF_GRID)) return;
    if (c->count>=c->capacity) {c->overflow=qtrue; return;}
    ds=&c->out[c->count++];
    Com_Memset(ds,0,sizeof(*ds));
    ds->sort=(s->shader->sortedIndex<<QSORT_SHADERNUM_SHIFT) |
        (entity<<QSORT_REFENTITYNUM_SHIFT) | (fog<<QSORT_FOGNUM_SHIFT);
    ds->surface=s->data;
    ds->cubemapIndex=s->cubemapIndex;
    ds->mapLightingKey=R_MapLightingLearnWorldSurfaceKey(s);
}
static void DW_ReflectionCollectNode(dwReflectionCollect_t *c,mnode_t *node)
{
    int i;
    if (c->overflow || !DW_ReflectionBoxVisible(c,node->mins,node->maxs)) return;
    if (node->contents==CONTENTS_NODE) {
        DW_ReflectionCollectNode(c,node->children[0]);
        DW_ReflectionCollectNode(c,node->children[1]);
        return;
    }
    if (node->cluster<0 || node->cluster>=tr.world->numClusters ||
        node->area<0 || node->area>=MAX_MAP_AREA_BYTES*8 ||
        (tr.refdef.areamask[node->area>>3] & (1<<(node->area&7))) ||
        (c->pvs && !(c->pvs[node->cluster>>3] & (1<<(node->cluster&7))))) return;
    for (i=0;i<node->nummarksurfaces && !c->overflow;i++) {
        int n=tr.world->marksurfaces[node->firstmarksurface+i];
        msurface_t *s;
        if (n<0 || n>=tr.world->numWorldSurfaces || c->seen[n]) continue;
        c->seen[n]=1;
        s=tr.world->surfaces+n;
        if ((s->cullinfo.type & CULLINFO_BOX) &&
            !DW_ReflectionBoxVisible(c,s->cullinfo.bounds[0],s->cullinfo.bounds[1])) continue;
        DW_ReflectionAppend(c,s,REFENTITYNUM_WORLD,s->fogIndex);
    }
}
static model_t *DW_ReflectionBrush(int e)
{
    model_t *m;
    trRefEntity_t *ent;
    if (e<0 || e>=tr.refdef.num_entities) return NULL;
    ent=tr.refdef.entities+e;
    if (ent->e.reType!=RT_MODEL || (ent->e.renderfx&(RF_FIRST_PERSON|RF_DEPTHHACK))) return NULL;
    m=R_GetModelByHandle(ent->e.hModel);
    return m && m->type==MOD_BRUSH && m->bmodel?m:NULL;
}
int R_DWBuildReflectionList(const viewParms_t *view,const drawSurf_t *mainList,int mainCount,
    drawSurf_t *out,int capacity,byte *seen,float waterZ)
{
    dwReflectionCollect_t c;
    vec3_t pvsOrigin;
    int i;
    if (!tr.world || !tr.world->nodes || !out || !seen || capacity<=0) return -1;
    Com_Memset(&c,0,sizeof(c));
    c.view=view; c.out=out; c.capacity=capacity; c.seen=seen; c.waterZ=waterZ;
    VectorCopy(view->pvsOrigin,pvsOrigin);
    c.pvs=r_novis->integer?NULL:R_ClusterPVS(R_PointInLeaf(pvsOrigin)->cluster);
    Com_Memset(seen,0,tr.world->numWorldSurfaces);
    if (r_drawworld->integer) DW_ReflectionCollectNode(&c,tr.world->nodes);
    /* Non-brush models keep their original submissions. Rebuild brush
       models from submitted entity transforms; they can be out of the
       main frustum but visible in water (e.g. indoor structures). */
    for (i=0;i<mainCount && !c.overflow;i++) {
        int e,f,d,p,a;
        shader_t *s;
        R_DecomposeSort(mainList[i].sort,&e,&s,&f,&d,&p,&a);
        if (e==REFENTITYNUM_WORLD || DW_ReflectionBrush(e)) continue;
        if (c.count>=capacity) {c.overflow=qtrue; break;}
        out[c.count++]=mainList[i];
    }
    if (r_drawentities->integer) for (i=0;i<tr.refdef.num_entities && !c.overflow;i++) {
        model_t *m=DW_ReflectionBrush(i);
        trRefEntity_t *ent=tr.refdef.entities+i;
        bmodel_t *b;
        vec3_t lo,hi;
        int j,k,fog;
        if (!m) continue;
        b=m->bmodel;
        ClearBounds(lo,hi);
        for (j=0;j<8;j++) {
            vec3_t pos;
            VectorCopy(ent->e.origin,pos);
            for (k=0;k<3;k++)
                VectorMA(pos,b->bounds[(j>>k)&1][k],ent->e.axis[k],pos);
            AddPointToBounds(pos,lo,hi);
        }
        if (!DW_ReflectionBoxVisible(&c,lo,hi)) continue;
        fog=R_BmodelFogNum(ent,b);
        for (j=0;j<b->numSurfaces && !c.overflow;j++) {
            int n=b->firstSurface+j;
            if (n>=0 && n<tr.world->numsurfaces)
                DW_ReflectionAppend(&c,tr.world->surfaces+n,i,fog);
        }
    }
    return c.overflow?-1:c.count;
}

/*
===============
R_MarkLeaves''')
edit('tr_dw_water.inc','    planarControls[0]=nightDam?1.0f:0.0f;','''    planarControls[0]=nightDam?1.0f:0.0f;
    planarControls[1]=r_dwWaterReflectStable && r_dwWaterReflectStable->integer?1.0f:0.0f;''')
edit('glsl/dwwater_fp.glsl','''    // limited to one horizontal plane and the original main visible draw list.''','''    // limited to one horizontal plane; stable mode uses reflected BSP visibility.''')
edit('glsl/dwwater_fp.glsl','''            float rd=texture2D(u_ScreenDepthMap,ruv).r;
            if (rd<0.999999) {''','''            float rd=texture2D(u_ScreenDepthMap,ruv).r;
            float depthLimit=u_DiffuseTexMatrix4.y>0.5?1.0:0.999999;
            // If normal-map distortion lands on an empty depth texel, use
            // the valid undistorted reflection instead of dropping the whole
            // contribution. Only the exceptional invalid path adds a lookup.
            if (u_DiffuseTexMatrix4.y>0.5 && rd>=depthLimit &&
                all(greaterThan(uv,vec2(0.002))) && all(lessThan(uv,vec2(0.998)))) {
                float centerDepth=texture2D(u_ScreenDepthMap,uv).r;
                if (centerDepth<depthLimit) { ruv=uv; rd=centerDepth; }
            }
            if (rd<depthLimit) {''')
print('PASS applied water-only reflected visibility, stable plane selection, depth fallback; MSAA shader/header unchanged')
