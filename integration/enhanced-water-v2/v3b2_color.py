"""V3B.2 map color only. Exact V3B.1 source inputs; no GLSL or flow changes."""
from pathlib import Path
import hashlib
r=Path('source/SP/code/rend2')
hashes={
 'tr_local.h':'be1d63eb2f30e367941ce55e0d9c4ad2e22a02cabdbdde562b182088a04f2742',
 'tr_init.c':'03a82ff9293b8e8e9a7ddc6b040b1093cc286dc1cb1ac61e436f14d15133bf1d',
 'tr_dw_water.inc':'97ed3fe7fb6a9470f5916a1e407d5f01b7deac2775afbebaae04245ac3d6ba4f',
 'glsl/dwwater_fp.glsl':'bad5f561ecc77bc765c3fc7e159c20e4eee50834263847af9ebeac1909cc32f1',
 'glsl/dwwater_vp.glsl':'980c0fcc2d3da2a0362c72117a612bdc9cafeb7a43a422551a2fabad754a61b7',
 'glsl/dwwaterlegacy_fp.glsl':'4b90e8b8408d90d69c2cf558edb2fde50c003081960e31a14bb5ca36484cd569',
 'glsl/dwwaterlegacy_vp.glsl':'980c0fcc2d3da2a0362c72117a612bdc9cafeb7a43a422551a2fabad754a61b7'
}
for path,h in hashes.items():
    assert hashlib.sha256((r/path).read_bytes()).hexdigest()==h, path
def edit(path,a,b):
    f=r/path
    raw=f.read_bytes(); a=a.encode('ascii'); b=b.encode('ascii')
    assert raw.count(a)==1,(path,a,raw.count(a))
    f.write_bytes(raw.replace(a,b,1))
edit('tr_local.h','extern cvar_t *r_dwWaterDamNight;','''extern cvar_t *r_dwWaterDamNight;
#define DW_WATER_COLOR_MAPS 11
extern const char *const dwWaterColorMaps[DW_WATER_COLOR_MAPS];
extern cvar_t *r_dwWaterMapColors[DW_WATER_COLOR_MAPS];''')
edit('tr_init.c','cvar_t *r_dwWaterDamNight;','''cvar_t *r_dwWaterDamNight;
const char *const dwWaterColorMaps[DW_WATER_COLOR_MAPS]={
    "baseout","dam","dig","factory","forest","norway",
    "sfm","swf","village1","village2","xlabs"
};
cvar_t *r_dwWaterMapColors[DW_WATER_COLOR_MAPS];''')
edit('tr_init.c','    ri.Cvar_CheckRange(r_dwWaterDamNight,0,1,qtrue);','''    ri.Cvar_CheckRange(r_dwWaterDamNight,0,1,qtrue);
    {
        int i;
        char name[MAX_QPATH];
        for (i=0;i<DW_WATER_COLOR_MAPS;i++) {
            Com_sprintf(name,sizeof(name),"r_dwWaterColor_%s",dwWaterColorMaps[i]);
            r_dwWaterMapColors[i]=ri.Cvar_Get(name,"default",CVAR_ARCHIVE);
        }
    }''')
edit('tr_dw_water.inc','static qboolean DW_DrawWater(shaderCommands_t *input, int deformGen, const vec5_t deformParams)','''/* Strict 0..255 sRGB triplet; invalid text never partially overrides a map.
   Return 0 for default, -1 for invalid, 1 for valid. */
static int DW_ParseMapWaterColor(const char *s,float out[3])
{
    int i,n;
    float parsed[3];
    if (!s || !Q_stricmp(s,"default")) return 0;
    for (i=0;i<3;i++) {
        float c;
        while (*s==' ' || *s=='\\t') s++;
        if (*s<'0' || *s>'9') return -1;
        n=0;
        do {
            n=n*10+(*s++-'0');
            if (n>255) return -1;
        } while (*s>='0' && *s<='9');
        if (i<2 && *s!=' ' && *s!='\\t') return -1;
        c=n/255.0f;
        parsed[i]=c<=0.04045f?c/12.92f:powf((c+0.055f)/1.055f,2.4f);
    }
    while (*s==' ' || *s=='\\t') s++;
    if (*s) return -1;
    for (i=0;i<3;i++) out[i]=parsed[i];
    return 1;
}
static void DW_ApplyMapWaterColor(float tint[4])
{
    /* Cache parse results by cvar modification count. No per-frame parsing,
       GPU queries, new texture samples or uniform slots. Only body RGB. */
    static int known[DW_WATER_COLOR_MAPS], revision[DW_WATER_COLOR_MAPS], valid[DW_WATER_COLOR_MAPS];
    static float colors[DW_WATER_COLOR_MAPS][3];
    static char lastMap[MAX_QPATH];
    static int idx=-1;
    cvar_t *cv;
    int i;
    if (!tr.world) return;
    if (Q_stricmp(lastMap,tr.world->baseName)) {
        Q_strncpyz(lastMap,tr.world->baseName,sizeof(lastMap));
        idx=-1;
        for (i=0;i<DW_WATER_COLOR_MAPS;i++)
            if (!Q_stricmp(lastMap,dwWaterColorMaps[i])) { idx=i; break; }
    }
    if (idx<0 || !(cv=r_dwWaterMapColors[idx])) return;
    if (!known[idx] || revision[idx]!=cv->modificationCount) {
        known[idx]=1;
        revision[idx]=cv->modificationCount;
        valid[idx]=DW_ParseMapWaterColor(cv->string,colors[idx]);
        if (valid[idx]<0)
            ri.Printf(PRINT_WARNING,"DW Water V3B.2 COLOR map=%s invalid; use default or \\"R G B\\" (0..255)\\n",lastMap);
        else if (valid[idx]>0)
            ri.Printf(PRINT_ALL,"DW Water V3B.2 COLOR map=%s linearRGB=%.5f %.5f %.5f\\n",lastMap,
                (double)colors[idx][0],(double)colors[idx][1],(double)colors[idx][2]);
        else ri.Printf(PRINT_ALL,"DW Water V3B.2 COLOR map=%s default\\n",lastMap);
    }
    if (valid[idx]>0) {
        tint[0]=colors[idx][0]; tint[1]=colors[idx][1]; tint[2]=colors[idx][2];
    }
}
static qboolean DW_DrawWater(shaderCommands_t *input, int deformGen, const vec5_t deformParams)''')
edit('tr_dw_water.inc','    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;','''    DW_ApplyMapWaterColor(tint);
    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;''')
print('V3B.2: archived map-specific sRGB water body color; default V3B.1; shader bytes unchanged.')
