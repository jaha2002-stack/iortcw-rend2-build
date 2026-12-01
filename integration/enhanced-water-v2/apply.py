"""Apply isolated water V2 to verified exact source of Run 46628727827."""
from pathlib import Path
import hashlib
root=Path('source/SP')
r=root/'code/rend2'
def edit(path,old,new):
    p=root/path
    raw=p.read_bytes()
    # Preserve existing encoding and newline conventions.
    a=old.encode('ascii'); b=new.encode('ascii')
    assert raw.count(a)==1,(path,old,raw.count(a))
    p.write_bytes(raw.replace(a,b,1))
def add(path,content):
    p=root/path
    assert not p.exists(),p
    p.write_text(content,encoding='ascii')
edit('Makefile','  $(B)/rend2/glsl/dwfinal_fp.o '+chr(92),'  $(B)/rend2/glsl/dwwater_fp.o '+chr(92)+'\n  $(B)/rend2/glsl/dwwater_vp.o '+chr(92)+'\n  $(B)/rend2/glsl/dwfinal_fp.o '+chr(92))
edit('code/rend2/tr_local.h','shaderProgram_t dwFinalPolishShader;', 'shaderProgram_t dwWaterShader[2];\n\timage_t *dwWaterNormal[2];\n\tshaderProgram_t dwFinalPolishShader;')
edit('code/rend2/tr_local.h','extern cvar_t *r_dwA2C;', 'extern cvar_t *r_dwWaterMode;\nextern cvar_t *r_dwA2C;')
edit('code/rend2/tr_init.c','cvar_t *r_dwA2C;', 'cvar_t *r_dwWaterMode;\ncvar_t *r_dwA2C;')
edit('code/rend2/tr_init.c','r_dwA2C = ri.Cvar_Get("r_dwA2C", "1", CVAR_ARCHIVE);','r_dwWaterMode = ri.Cvar_Get("r_dwWaterMode", "2", CVAR_ARCHIVE);\n\tri.Cvar_CheckRange(r_dwWaterMode, 0, 3, qtrue);\n\tr_dwA2C = ri.Cvar_Get("r_dwA2C", "1", CVAR_ARCHIVE);')
edit('code/rend2/tr_glsl.c','extern const char *fallbackShader_dwfinal_fp;', 'extern const char *fallbackShader_dwfinal_fp;\nextern const char *fallbackShader_dwwater_vp;\nextern const char *fallbackShader_dwwater_fp;')
edit('code/rend2/tr_glsl.c','void GLSL_InitGPUShaders(void)', '''
/* Two periodic, independent slope maps, generated once, no external assets. */
static void DW_InitWaterShaders(void)
{
    int k, x, y;
    byte pixels[64*64*4];
    for (k = 0; k < 2; k++)
    {
        shaderProgram_t *sp = &tr.dwWaterShader[k];
        if (!GLSL_InitGPUShaderInternal(sp, "dwwater",
            ATTR_POSITION | ATTR_NORMAL | ATTR_TEXCOORD, qtrue,
            k ? "#define DW_WATER_CUBE\\n" : "", qtrue,
            fallbackShader_dwwater_vp, fallbackShader_dwwater_fp, qtrue))
        {
            ri.Printf(PRINT_WARNING, "DW Water V2: shader variant %d unavailable; fallback active.\\n", k);
            continue;
        }
        GLSL_InitUniforms(sp);
        GLSL_SetUniformInt(sp, UNIFORM_NORMALMAP, TB_NORMALMAP);
        GLSL_SetUniformInt(sp, UNIFORM_DELUXEMAP, TB_DELUXEMAP);
        GLSL_SetUniformInt(sp, UNIFORM_CUBEMAP, TB_CUBEMAP);
        GLSL_FinishGPUShader(sp);
    }
    if (!tr.dwWaterShader[0].program) return;
    for (k = 0; k < 2; k++)
    {
        for (y = 0; y < 64; y++) for (x = 0; x < 64; x++)
        {
            float u = x * (2.0f * M_PI / 64.0f), v = y * (2.0f * M_PI / 64.0f);
            float a = 2*u + (k ? -3 : 1)*v;
            float b = (k ? 3 : 1)*u - 2*v + 1.3f;
            float c = 5*u + (k ? 2 : -3)*v + 2.1f;
            float sx = 0.42f*cos(a) + 0.22f*cos(b) + 0.12f*cos(c);
            float sy = (k ? -0.63f : 0.21f)*cos(a) - (k ? 0.147f : 0.44f)*cos(b) + (k ? 0.048f : -0.072f)*cos(c);
            int i = (y*64+x)*4;
            pixels[i] = (byte)(127.5f + 127.5f * sx);
            pixels[i+1] = (byte)(127.5f + 127.5f * sy);
            pixels[i+2] = 255; pixels[i+3] = 255;
        }
        tr.dwWaterNormal[k] = R_CreateImage(k ? "*dwWaterNormalB" : "*dwWaterNormalA",
            pixels, 64, 64, IMGTYPE_COLORALPHA,
            IMGFLAG_MIPMAP | IMGFLAG_NO_COMPRESSION | IMGFLAG_NOLIGHTSCALE | IMGFLAG_PBRDATA, GL_RGBA8);
    }
    ri.Printf(PRINT_ALL, "DW Water V2.1 READY: normal/Fresnel=%d cubemap=%d\\n",
        !!tr.dwWaterShader[0].program, !!tr.dwWaterShader[1].program);
}

void GLSL_InitGPUShaders(void)'''.lstrip())
edit('code/rend2/tr_glsl.c','\tstartTime = ri.Milliseconds();\n\n\tfor (i = 0; i < GENERICDEF_COUNT; i++)','\tstartTime = ri.Milliseconds();\n\tDW_InitWaterShaders();\n\n\tfor (i = 0; i < GENERICDEF_COUNT; i++)')
edit('code/rend2/tr_glsl.c','GLSL_DeleteGPUShader(&tr.dwFinalPolishShader);','GLSL_DeleteGPUShader(&tr.dwWaterShader[0]);\n\tGLSL_DeleteGPUShader(&tr.dwWaterShader[1]);\n\tGLSL_DeleteGPUShader(&tr.dwFinalPolishShader);')
# Reuse the exact protected vertex deform function without altering generic shaders.
generic=(r/'glsl/generic_vp.glsl').read_text()
deform=generic.split('vec3 DeformPosition(',1)[1].split('\n#endif',1)[0]
add('code/rend2/glsl/dwwater_vp.glsl','''attribute vec3 attr_Position;
attribute vec3 attr_Normal;
attribute vec4 attr_TexCoord0;
uniform mat4 u_ModelViewProjectionMatrix;
uniform int u_DeformGen;
uniform float u_DeformParams[5];
uniform float u_Time;
uniform vec3 u_FireRiseDir;
varying vec3 var_World;
varying vec3 var_Normal;
vec3 DeformPosition('''+deform+'''
void main() {
    vec3 pos = attr_Position;
    // DGEN_NONE is zero in deformGen_t; stock GLSL header does not export it.
    if (u_DeformGen != 0)
        pos = DeformPosition(pos, attr_Normal, attr_TexCoord0.st);
    var_World = pos;
    var_Normal = attr_Normal;
    gl_Position = u_ModelViewProjectionMatrix * vec4(pos,1.0);
}
''')
add('code/rend2/glsl/dwwater_fp.glsl','''uniform sampler2D u_NormalMap;
uniform sampler2D u_DeluxeMap;
#ifdef DW_WATER_CUBE
uniform samplerCube u_CubeMap;
uniform vec4 u_CubeMapInfo;
#endif
uniform vec3 u_ViewOrigin;
uniform vec4 u_BaseColor; // water tint and base opacity
uniform vec4 u_NormalScale; // UV scale, speed x/y, slope amplitude
uniform vec4 u_SpecularScale; // roughness, reflection strength, highlight strength, HDR limit
uniform vec4 u_PrimaryLightOrigin;
uniform vec3 u_PrimaryLightColor;
uniform float u_Time;
uniform vec4 u_FogDistance;
uniform vec4 u_FogDepth; // start, end, density, mode
varying vec3 var_World;
varying vec3 var_Normal;

void main() {
    // Diagnostic mode: unmistakable output, independent of probes and lighting.
    if (u_BaseColor.a < 0.0) { gl_FragColor = vec4(1.0,0.0,1.0,1.0); return; }
    vec3 N0 = normalize(var_Normal);
    vec3 V = normalize(u_ViewOrigin-var_World);
    if (dot(N0,V)<0.0) N0=-N0;
    vec3 T = normalize(cross(abs(N0.z)>0.95?vec3(0,1,0):vec3(0,0,1),N0));
    vec3 B = cross(N0,T);
    vec2 p = vec2(dot(var_World,T),dot(var_World,B))*u_NormalScale.x;
    vec2 flow = u_NormalScale.yz;
    vec2 a = texture2D(u_NormalMap,p+flow*u_Time).rg*2.0-1.0;
    vec2 b = texture2D(u_DeluxeMap,p*1.71+vec2(-flow.y,flow.x)*u_Time*0.71).rg*2.0-1.0;
    vec2 slope = (a+b*0.65)*u_NormalScale.w;
    vec3 N=normalize(N0+T*slope.x+B*slope.y);
    float nv=clamp(dot(N,V),0.0,1.0);
    float f=0.02037+0.97963*pow(1.0-nv,5.0);
    vec3 R=reflect(-V,N);
    // Mode 1: deliberately approximate ambient reflection, no scene sampling.
    vec3 env=mix(vec3(0.10,0.16,0.19),vec3(0.34,0.44,0.52),clamp(R.z*0.5+0.5,0.0,1.0));
#ifdef DW_WATER_CUBE
    vec3 d=u_CubeMapInfo.xyz-var_World;
    float radius=u_CubeMapInfo.w;
    // Conservative per-fragment proximity/height gate, not proof of probe visibility.
    float valid=(1.0-smoothstep(radius*0.55,radius,length(d)))*smoothstep(-16.0,16.0,d.z);
#if __VERSION__ >= 130
    vec3 reflected=textureCubeLod(u_CubeMap,R,u_SpecularScale.x*5.0).rgb;
#else
    vec3 reflected=textureCube(u_CubeMap,R).rgb;
#endif
    env=mix(env,clamp(reflected,0.0,u_SpecularScale.w),valid*u_SpecularScale.y);
#endif
    // Bounded GGX/Smith/Schlick directional specular; no new lighting or shadow pass.
    vec3 L=normalize(u_PrimaryLightOrigin.xyz+vec3(0,0,0.0001));
    vec3 H=normalize(V+L+vec3(0.00001));
    float nl=max(dot(N,L),0.0), nh=max(dot(N,H),0.0), vh=max(dot(V,H),0.0);
    float rough=max(u_SpecularScale.x,0.12);
    float a2=rough*rough*rough*rough;
    float den=nh*nh*(a2-1.0)+1.0;
    float D=a2/max(3.14159265*den*den,0.0001);
    float k=(rough+1.0)*(rough+1.0)/8.0;
    float G=(nv/(nv*(1.0-k)+k))*(nl/(nl*(1.0-k)+k));
    float F=0.02037+0.97963*pow(1.0-vh,5.0);
    vec3 spec=min(u_PrimaryLightColor*(D*G*F*nl/max(4.0*nv*nl,0.001))*u_SpecularScale.z,vec3(0.6));
    float absorb=(1.0-f)*u_BaseColor.a;
    float alpha=clamp(f+absorb,0.0,1.0);
    vec3 rgb=f*env+absorb*u_BaseColor.rgb+spec;
    // Match classic RTCW translucent fog attenuation; BSP fog pass stays intact.
    float z=max(dot(vec4(var_World,1.0),u_FogDistance),0.0);
    float fog=0.0;
    if (u_FogDepth.w>1.5) fog=1.0-exp(-u_FogDepth.z*z);
    else if (u_FogDepth.w>0.5) fog=clamp((z-u_FogDepth.x)/max(u_FogDepth.y-u_FogDepth.x,0.001),0.0,1.0);
    float visibility=1.0-clamp(fog,0.0,1.0);
    gl_FragColor=vec4(clamp(rgb,0.0,u_SpecularScale.w)*visibility,alpha*visibility);
}
''')
add('code/rend2/tr_dw_water.inc','''
/* DarkWolf Water B V2.1: strictly world-only, exact material basename, main color draw. */
static int DW_WaterProfile(shaderCommands_t *input)
{
    char name[MAX_QPATH];
    const char *base;
    if (!r_dwWaterMode || !r_dwWaterMode->integer || !tr.dwWaterShader[0].program ||
        !tr.dwWaterNormal[0] || !tr.dwWaterNormal[1] || !input->shader ||
        backEnd.currentEntity != &tr.worldEntity || backEnd.projection2D ||
        backEnd.depthFill || backEnd.ssgiEntityDepthFill || r_materialDebug->integer ||
        r_lightmap->integer || glState.vertexAnimation || glState.boneAnimation ||
        (backEnd.viewParms.flags & (VPF_DEPTHSHADOW | VPF_SHADOWMAP | VPF_NOCUBEMAPS)) ||
        (tr.renderCubeFbo && glState.currentFBO == tr.renderCubeFbo) ||
        backEnd.viewParms.isMirror || (backEnd.refdef.rdflags & RDF_DRAWINGSKY) ||
        input->shader->sort <= SS_OPAQUE || !input->xstages[0])
        return 0;
    Q_strncpyz(name,input->shader->name,sizeof(name));
    base=strrchr(name,'/'); base=base?base+1:name;
    if (!Q_stricmp(base,"lake_m01")) return 1;
    if (!Q_stricmp(base,"river_m01")) return 2;
    if (!Q_stricmp(base,"water_dam")) return 3;
    return 0;
}
static qboolean DW_DrawWater(shaderCommands_t *input, int deformGen, const vec5_t deformParams)
{
    int p=DW_WaterProfile(input);
    shaderProgram_t *sp;
    vec4_t tint, wave, spec, probe={0,0,0,0}, fogD={0,0,0,0}, fogP={0,0,0,0};
    float eye=0.0f;
    vec3_t light={0,0,0};
    image_t *cube=NULL;
    glfog_t *fog=NULL;
    if (!p || (deformGen != DGEN_NONE && deformParams[3]<0)) return qfalse;
    if (p==1) {
        VectorSet4(tint,0.045f,0.115f,0.105f,0.27f);
        VectorSet4(wave,0.0038f,0.010f,0.006f,0.35f);
        VectorSet4(spec,0.23f,0.8f,0.65f,2.0f);
    } else if (p==2) {
        VectorSet4(tint,0.055f,0.15f,0.12f,0.24f);
        VectorSet4(wave,0.0060f,0.065f,0.018f,0.52f);
        VectorSet4(spec,0.28f,0.7f,0.65f,2.0f);
    } else {
        VectorSet4(tint,0.035f,0.085f,0.12f,0.39f);
        VectorSet4(wave,0.0028f,0.014f,0.008f,0.43f);
        VectorSet4(spec,0.25f,0.85f,0.65f,2.0f);
    }
    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;
    if (r_dwWaterMode->integer==2 && tr.dwWaterShader[1].program &&
        r_cubeMapping->integer && tr.cubemaps && input->cubemapIndex>0 &&
        input->cubemapIndex<=tr.numCubemaps)
    {
        cubemap_t *c=&tr.cubemaps[input->cubemapIndex-1];
        if (c->image && c->parallaxRadius>0.0f) {
            cube=(r_pbr->integer>=3 && c->prefilteredImage && tr.pbrBrdfLutReady)?c->prefilteredImage:c->image;
            VectorSet4(probe,c->origin[0],c->origin[1],c->origin[2],MIN(c->parallaxRadius,512.0f));
        }
    }
    sp=&tr.dwWaterShader[cube?1:0];
    if (r_wolffog->integer && (!input->shader->noFog || input->xstages[0]->isFogged)) {
        if (skyboxportal && (backEnd.refdef.rdflags & RDF_SKYBOXPORTAL)) {
            if (glfogsettings[FOG_PORTALVIEW].registered) fog=&glfogsettings[FOG_PORTALVIEW];
        } else if (glfogNum>FOG_NONE) fog=&glfogsettings[FOG_CURRENT];
    }
    if (fog) {
        ComputeFogValues(fogD,fogP,&eye,fog);
        fogP[3]=(fog->mode==GL_LINEAR)?1.0f:2.0f;
    }
    if (backEnd.viewParms.flags & VPF_USESUNLIGHT)
        VectorCopy(backEnd.refdef.sunCol,light);
    GLSL_BindProgram(sp);
    GLSL_SetUniformMat4(sp,UNIFORM_MODELVIEWPROJECTIONMATRIX,glState.modelviewProjection);
    GLSL_SetUniformVec3(sp,UNIFORM_VIEWORIGIN,backEnd.viewParms.or.origin);
    GLSL_SetUniformFloat(sp,UNIFORM_TIME,input->shaderTime);
    GLSL_SetUniformInt(sp,UNIFORM_DEFORMGEN,deformGen);
    GLSL_SetUniformFloat5(sp,UNIFORM_DEFORMPARAMS,deformParams);
    GLSL_SetUniformVec4(sp,UNIFORM_BASECOLOR,tint);
    GLSL_SetUniformVec4(sp,UNIFORM_NORMALSCALE,wave);
    GLSL_SetUniformVec4(sp,UNIFORM_SPECULARSCALE,spec);
    GLSL_SetUniformVec4(sp,UNIFORM_PRIMARYLIGHTORIGIN,backEnd.refdef.sunDir);
    GLSL_SetUniformVec3(sp,UNIFORM_PRIMARYLIGHTCOLOR,light);
    GLSL_SetUniformVec4(sp,UNIFORM_FOGDISTANCE,fogD);
    GLSL_SetUniformVec4(sp,UNIFORM_FOGDEPTH,fogP);
    if (cube) {
        GL_BindToTMU(cube,TB_CUBEMAP);
        GLSL_SetUniformVec4(sp,UNIFORM_CUBEMAPINFO,probe);
    }
    GL_BindToTMU(tr.dwWaterNormal[0],TB_NORMALMAP);
    GL_BindToTMU(tr.dwWaterNormal[1],TB_DELUXEMAP);
    GL_State(GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);
    R_DrawElements(input->numIndexes,input->firstIndex);
    {
        static char map[MAX_QPATH];
        static unsigned int seen[3];
        unsigned int bit=1u << (r_dwWaterMode->integer*2+(cube?1:0));
        const char *current=tr.world?tr.world->baseName:"unknown";
        if (Q_stricmp(map,current)) {
            Q_strncpyz(map,current,sizeof(map));
            Com_Memset(seen,0,sizeof(seen));
        }
        if (!(seen[p-1]&bit)) {
            seen[p-1]|=bit;
            ri.Printf(PRINT_ALL,"DW Water V2.1 DRAW map=%s material=%s mode=%d cubemap=%d indexes=%d\\n",
                current,input->shader->name,r_dwWaterMode->integer,cube?input->cubemapIndex:0,input->numIndexes);
        }
    }
    return qtrue;
}
'''.lstrip())
# Include after ComputeFogValues and before vertex attribute calculation, with all dependencies declared.
edit('code/rend2/tr_shade.c','static unsigned int RB_CalcShaderVertexAttribs( shaderCommands_t *input )','#include "tr_dw_water.inc"\n\nstatic unsigned int RB_CalcShaderVertexAttribs( shaderCommands_t *input )')
edit('code/rend2/tr_shade.c','unsigned int vertexAttribs = input->shader->vertexAttribs;','unsigned int vertexAttribs = input->shader->vertexAttribs;\n\tif (DW_WaterProfile(input)) vertexAttribs |= ATTR_POSITION | ATTR_NORMAL | ATTR_TEXCOORD;')
edit('code/rend2/tr_shade.c','\tComputeDeformValues(&deformGen, deformParams);\n\n\tfor ( stage = 0; stage < MAX_SHADER_STAGES; stage++ )','\tComputeDeformValues(&deformGen, deformParams);\n\tif (DW_DrawWater(input,deformGen,deformParams)) return;\n\n\tfor ( stage = 0; stage < MAX_SHADER_STAGES; stage++ )')
print('Water V2 source patch applied; generic shaders unchanged.')


# V2.2: preserve original material sorting; support safe opaque water and
# semantic world-water classification, with exact V2.1 Forest style retained.
edit('code/rend2/tr_local.h','image_t *dwWaterNormal[2];','image_t *dwWaterNormal[2];\n\timage_t *dwWaterNatural[2];')
edit('code/rend2/tr_local.h','extern cvar_t *r_dwWaterMode;','extern cvar_t *r_dwWaterMode;\nextern cvar_t *r_dwWaterStyle;\nextern cvar_t *r_dwWaterUniversal;')
edit('code/rend2/tr_init.c','cvar_t *r_dwWaterMode;','cvar_t *r_dwWaterMode;\ncvar_t *r_dwWaterStyle;\ncvar_t *r_dwWaterUniversal;')
edit('code/rend2/tr_init.c','ri.Cvar_CheckRange(r_dwWaterMode, 0, 3, qtrue);','''ri.Cvar_CheckRange(r_dwWaterMode, 0, 3, qtrue);
    r_dwWaterStyle = ri.Cvar_Get("r_dwWaterStyle", "1", CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterStyle, 0, 1, qtrue);
    r_dwWaterUniversal = ri.Cvar_Get("r_dwWaterUniversal", "1", CVAR_ARCHIVE);
    ri.Cvar_CheckRange(r_dwWaterUniversal, 0, 1, qtrue);''')
edit('code/rend2/tr_glsl.c','    ri.Printf(PRINT_ALL, "DW Water V2.1 READY:', '''    /* Periodic, multi-directional slopes; no frame-time generation.
       Integer spatial frequencies make both maps seamless. Separate phases
       and frequency permutations break the dominant V2.1 stripe pattern. */
    for (k = 0; k < 2; k++)
    {
        static const int modes[16][2] = {
            {2,1},{1,-3},{3,2},{-4,1},{2,-5},{5,3},{-3,4},{4,-6},
            {7,2},{-5,5},{1,7},{6,-3},{-8,2},{3,8},{7,-6},{-4,9}
        };
        int j;
        for (y = 0; y < 64; y++) for (x = 0; x < 64; x++)
        {
            float u = x*(2.0f*M_PI/64.0f), v = y*(2.0f*M_PI/64.0f);
            float sx=0.0f, sy=0.0f;
            int i=(y*64+x)*4;
            for (j=0;j<16;j++) {
                int m=(j+5*k)%16;
                float fx=modes[m][0], fy=modes[m][1];
                float len=sqrt(fx*fx+fy*fy);
                float phase=(j+1)*(j+3)*0.731f+k*1.917f;
                float amp=(j<6?0.17f:0.085f);
                float c=cos(fx*u+fy*v+phase)*amp;
                sx+=c*fx/len; sy+=c*fy/len;
            }
            pixels[i]=(byte)(127.5f+127.5f*Com_Clamp(-0.98f,0.98f,sx));
            pixels[i+1]=(byte)(127.5f+127.5f*Com_Clamp(-0.98f,0.98f,sy));
            pixels[i+2]=255; pixels[i+3]=255;
        }
        tr.dwWaterNatural[k]=R_CreateImage(k?"*dwWaterNaturalB":"*dwWaterNaturalA",
            pixels,64,64,IMGTYPE_COLORALPHA,
            IMGFLAG_MIPMAP | IMGFLAG_NO_COMPRESSION | IMGFLAG_NOLIGHTSCALE | IMGFLAG_PBRDATA,GL_RGBA8);
    }
    ri.Printf(PRINT_ALL, "DW Water V2.2 READY:''')
# Use an existing renderer uniform slot rather than changing global uniform enum.
edit('code/rend2/glsl/dwwater_fp.glsl','uniform vec4 u_BaseColor;','uniform vec4 u_Color; // x = natural style, y = opaque path\nuniform vec4 u_BaseColor;')
edit('code/rend2/glsl/dwwater_fp.glsl','    vec2 b = texture2D(u_DeluxeMap,p*1.71+vec2(-flow.y,flow.x)*u_Time*0.71).rg*2.0-1.0;','''    vec2 p2=p*1.71;
    if (u_Color.x>0.5) p2=mat2(0.8660254,0.5,-0.5,0.8660254)*p2;
    vec2 b = texture2D(u_DeluxeMap,p2+vec2(-flow.y,flow.x)*u_Time*0.71).rg*2.0-1.0;''')
edit('code/rend2/glsl/dwwater_fp.glsl','    // Bounded GGX/Smith/Schlick','''    if (u_Color.x>0.5) env=mix(env,vec3(dot(env,vec3(0.2126,0.7152,0.0722))),0.10);
    // Bounded GGX/Smith/Schlick''')
edit('code/rend2/glsl/dwwater_fp.glsl','    float alpha=clamp(f+absorb,0.0,1.0);','''    float alpha=clamp(f+absorb,0.0,1.0);
    // Opaque authored water already occupies scene depth. No transmission
    // or scene readback is possible here. Keep alpha one and use body color.
    if (u_Color.y>0.5) { absorb=1.0-f; alpha=1.0; }''')
edit('code/rend2/glsl/dwwater_fp.glsl','    float visibility=1.0-clamp(fog,0.0,1.0);','''    float visibility=1.0-clamp(fog,0.0,1.0);
    // Original opaque Wolf fog is applied after the material, not twice.
    if (u_Color.y>0.5) visibility=1.0;''')
# Separate semantic policy for native unit tests. No dependency on global state.
add('code/rend2/tr_dw_water_policy.inc','''
/* Exact authored water names + conservative semantic fallback. No map names. */
static int DW_WaterMaterial(const shader_t *s, qboolean universal)
{
    if (!s || s->defaultShader || s->isSky || s->isPortal || s->polygonOffset ||
        (s->surfaceFlags & (SURF_SKY|SURF_NODRAW)) ||
        (s->contentFlags & (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_FOG))) return 0;
    if (!Q_stricmp(s->name,"textures/liquids/lake_m01")) return 1;
    if (!Q_stricmp(s->name,"textures/liquids/river_m01")) return 2;
    if (!Q_stricmp(s->name,"textures/liquids/water_dam")) return 3;
    if (universal && (!Q_stricmp(s->name,"textures/liquids/water_calm2") ||
        (s->contentFlags & CONTENTS_WATER))) return 4;
    return 0;
}
static qboolean DW_WaterSortSafe(float sort, unsigned int bits, int numDeforms)
{
    if (bits & (GLS_ATEST_BITS|GLS_DEPTHTEST_DISABLE|GLS_DEPTHFUNC_GREATER)) return qfalse;
    if (sort==SS_OPAQUE)
        return !numDeforms && (bits & GLS_DEPTHMASK_TRUE) &&
            !(bits & (GLS_SRCBLEND_BITS|GLS_DSTBLEND_BITS));
    return sort>=SS_BLEND0 && sort<=SS_BLEND6 && !(bits & GLS_DEPTHMASK_TRUE);
}
'''.lstrip())
path='code/rend2/tr_dw_water.inc'
f=(root/path).read_text()
begin=f.index('static int DW_WaterProfile(')
end=f.index('static qboolean DW_DrawWater(',begin)
f=f[:begin]+'''#include "tr_dw_water_policy.inc"
static int DW_WaterProfile(shaderCommands_t *input)
{
    int p;
    if (!r_dwWaterMode || !r_dwWaterMode->integer || !tr.dwWaterShader[0].program ||
        !tr.dwWaterNormal[0] || !tr.dwWaterNormal[1] || !input->shader ||
        backEnd.currentEntity != &tr.worldEntity || backEnd.projection2D ||
        backEnd.depthFill || backEnd.ssgiEntityDepthFill || r_materialDebug->integer ||
        r_lightmap->integer || glState.vertexAnimation || glState.boneAnimation ||
        (backEnd.viewParms.flags & (VPF_DEPTHSHADOW | VPF_SHADOWMAP | VPF_NOCUBEMAPS)) ||
        (tr.renderCubeFbo && glState.currentFBO == tr.renderCubeFbo) ||
        backEnd.viewParms.isMirror || (backEnd.refdef.rdflags & RDF_DRAWINGSKY) ||
        !input->xstages[0]) return 0;
    p=DW_WaterMaterial(input->shader,r_dwWaterUniversal && r_dwWaterUniversal->integer);
    if (!p) return 0;
    /* Preserve V2.1 Forest translucent behavior exactly; require conservative
       state validation for opaque and newly discovered materials. */
    if ((p==1 || p==2) && input->shader->sort>SS_OPAQUE) return p;
    if (!DW_WaterSortSafe(input->shader->sort,input->xstages[0]->stateBits,input->shader->numDeforms)) {
        if (r_dwWaterMode->integer==3) {
            static unsigned char rejected[MAX_SHADERS];
            int i=input->shader->index;
            if (i>=0 && i<MAX_SHADERS && !rejected[i]) {
                rejected[i]=1;
                ri.Printf(PRINT_ALL,"DW Water V2.2 SKIP material=%s sort=%.1f state=0x%x deforms=%d\\n",
                    input->shader->name,input->shader->sort,input->xstages[0]->stateBits,input->shader->numDeforms);
            }
        }
        return 0;
    }
    return p;
}
'''+f[end:]
def replace_one(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
f=replace_one(f,'    shaderProgram_t *sp;','''    shaderProgram_t *sp;
    qboolean opaque,natural;
    vec4_t options={0,0,0,0};''')
f=replace_one(f,'    if (p==1) {','''    opaque=input->shader->sort==SS_OPAQUE;
    natural=r_dwWaterStyle && r_dwWaterStyle->integer && tr.dwWaterNatural[0] && tr.dwWaterNatural[1];
    options[0]=natural?1.0f:0.0f;
    options[1]=opaque?1.0f:0.0f;
    if (p==1) {''')
f=replace_one(f,'    } else {\n        VectorSet4(tint,0.035f','    } else if (p==3) {\n        VectorSet4(tint,0.035f')
f=replace_one(f,'    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;','''    else {
        VectorSet4(tint,0.045f,0.105f,0.105f,0.32f);
        VectorSet4(wave,0.0045f,0.025f,0.011f,0.40f);
        VectorSet4(spec,0.27f,0.75f,0.60f,2.0f);
    }
    if (natural) {
        if (p==1 || p==2) {
            tint[2]*=0.92f;
            wave[3]*=0.95f;
            spec[0]+=0.025f;
            spec[2]*=0.90f;
        }
    }
    if (opaque) {
        /* Deep, colored body; no screen-space transmission in opaque path. */
        if (p==3) VectorSet4(tint,0.065f,0.125f,0.145f,1.0f);
        else tint[3]=1.0f;
    }
    if (r_dwWaterMode->integer==3) tint[3]=-1.0f;''')
f=replace_one(f,'    GLSL_SetUniformFloat5(sp,UNIFORM_DEFORMPARAMS,deformParams);','''    if (deformGen==DGEN_NONE) {
        const vec5_t zero={0,0,0,0,0};
        GLSL_SetUniformFloat5(sp,UNIFORM_DEFORMPARAMS,zero);
    } else GLSL_SetUniformFloat5(sp,UNIFORM_DEFORMPARAMS,deformParams);
    GLSL_SetUniformVec4(sp,UNIFORM_COLOR,options);''')
f=replace_one(f,'''    GL_BindToTMU(tr.dwWaterNormal[0],TB_NORMALMAP);
    GL_BindToTMU(tr.dwWaterNormal[1],TB_DELUXEMAP);
    GL_State(GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);''','''    GL_BindToTMU(natural?tr.dwWaterNatural[0]:tr.dwWaterNormal[0],TB_NORMALMAP);
    GL_BindToTMU(natural?tr.dwWaterNatural[1]:tr.dwWaterNormal[1],TB_DELUXEMAP);
    if (opaque) GL_State(input->xstages[0]->stateBits);
    else GL_State(GLS_SRCBLEND_ONE|GLS_DSTBLEND_ONE_MINUS_SRC_ALPHA);''')
f=replace_one(f,'static unsigned int seen[3];','static unsigned int seen[MAX_SHADERS];')
f=replace_one(f,'unsigned int bit=1u << (r_dwWaterMode->integer*2+(cube?1:0));','unsigned int bit=1u << (r_dwWaterMode->integer*4+(natural?2:0)+(cube?1:0));\n        int i=input->shader->index;')
f=replace_one(f,'''        if (!(seen[p-1]&bit)) {
            seen[p-1]|=bit;
            ri.Printf(PRINT_ALL,"DW Water V2.1 DRAW map=%s material=%s mode=%d cubemap=%d indexes=%d\\n",
                current,input->shader->name,r_dwWaterMode->integer,cube?input->cubemapIndex:0,input->numIndexes);
        }''','''        if (i>=0 && i<MAX_SHADERS && !(seen[i]&bit)) {
            seen[i]|=bit;
            ri.Printf(PRINT_ALL,"DW Water V2.2 DRAW map=%s material=%s mode=%d profile=%d sort=%.1f opaque=%d natural=%d cubemap=%d indexes=%d\\n",
                current,input->shader->name,r_dwWaterMode->integer,p,input->shader->sort,opaque,natural,cube?input->cubemapIndex:0,input->numIndexes);
        }''')
(root/path).write_text(f,encoding='ascii')
print('Water V2.2: semantic classification, safe opaque path, natural style with V2.1 fallback.')
