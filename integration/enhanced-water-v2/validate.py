"""Compile GLSL with the actual protected renderer's header generator, not invented macros."""
from pathlib import Path
import sys
program=sys.argv[1] if len(sys.argv)>1 else 'dwwater'
assert program in ('dwwater','dwwaterlegacy')
import re, subprocess, tempfile
r=Path('source/SP/code/rend2')
source=(r/'tr_glsl.c').read_text()
h=(r/'tr_local.h').read_text()
start=source.index('static void GLSL_GetShaderHeader(')
end=source.index('\nstatic int GLSL_CompileGPUShader(',start)
header=source[start:end]
enums=[]
for name in ('deformGen_t','alphaGen_t','colorGen_t','texCoordGen_t'):
    match=re.search(r'typedef enum\s*\{[^{}]*\}\s*'+name+r'\s*;',h)
    assert match,name
    enums.append(match.group())
stub=r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
typedef unsigned int GLenum;
typedef char GLchar;
#define GL_VERTEX_SHADER 1
#define GL_FRAGMENT_SHADER 2
#define MAX(a,b) ((a)>(b)?(a):(b))
static struct {int glslMajorVersion,glslMinorVersion,framebufferObject,textureFloat;} glRefConfig={1,50,1,1};
static struct {int vidWidth,vidHeight,numTextureUnits;} glConfig={1280,768,32};
typedef struct {int integer;} cvar_t;
static cvar_t pbr={0},cube={1},size={1024};
static cvar_t *r_pbr=&pbr,*r_cubeMapping=&cube,*r_cubemapSize=&size;
static void Q_strcat(char *dest,int n,const char *s) {
    if(strlen(dest)+strlen(s)>=(size_t)n) abort();
    strcat(dest,s);
}
static char *va(const char *fmt,...) {
    static char buf[8192]; va_list args; va_start(args,fmt);
    vsnprintf(buf,sizeof(buf),fmt,args); va_end(args); return buf;
}
'''
main=r'''
int main(int argc,char **argv) {
    char dest[32000];
    if(argc!=5 || DGEN_NONE!=0 || DGEN_BULGE!=7) return 1;
    glRefConfig.glslMinorVersion=atoi(argv[1]);
    pbr.integer=atoi(argv[4]);
    GLSL_GetShaderHeader(atoi(argv[2]),atoi(argv[3])?"#define DW_WATER_CUBE\n":"",dest,sizeof(dest));
    fputs(dest,stdout); return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    c=t/'header.c'
    c.write_text(stub+'\n'.join(enums)+'\n'+header+main)
    exe=t/'header'
    subprocess.run(['cc','-std=c99',str(c),'-o',str(exe)],check=True)
    for version in (20,30,50):
        for cube in (0,1):
            for pbr in (0,3):
                for stage,typ,suffix in [('vert',1,'vp'),('frag',2,'fp')]:
                    prefix=subprocess.check_output([str(exe),str(version),str(typ),str(cube),str(pbr)],text=True)
                    assert '#define DGEN_NONE' not in prefix
                    assert '#define DGEN_BULGE 7' in prefix
                    (t/f'water.{stage}').write_text(prefix+(r/'glsl'/f'{program}_{suffix}.glsl').read_text())
                subprocess.run(['glslangValidator','-l',str(t/'water.vert'),str(t/'water.frag')],check=True)
                print('PASS exact header: GLSL 1.%02d cube=%d pbr=%d'%(version,cube,pbr),flush=True)
