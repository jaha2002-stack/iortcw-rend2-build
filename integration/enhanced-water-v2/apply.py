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
