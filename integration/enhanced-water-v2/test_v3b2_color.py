from pathlib import Path
import subprocess,tempfile,hashlib
r=Path('source/SP/code/rend2')
s=(r/'tr_dw_water.inc').read_text()
i=s.index('static int DW_ParseMapWaterColor')
j=s.index('static void DW_ApplyMapWaterColor',i)
code='#include <assert.h>\n#include <math.h>\n#include <strings.h>\n#include <stdio.h>\n#define Q_stricmp strcasecmp\n'+s[i:j]+r'''
int main(void) {
    float v[3]={0.7f,0.8f,0.9f};
    assert(DW_ParseMapWaterColor("default",v)==0 && v[0]==0.7f);
    assert(DW_ParseMapWaterColor("DEFAULT",v)==0);
    assert(DW_ParseMapWaterColor("0 128 255",v)==1);
    assert(v[0]==0.0f && fabsf(v[1]-0.2158605f)<1e-6f && v[2]==1.0f);
    assert(DW_ParseMapWaterColor("255 0 17",v)==1 && v[0]==1.0f);
    assert(DW_ParseMapWaterColor(" 1\t2  3 ",v)==1);
    { const char *bad[]={"","1 2","1 2 3 4","-1 0 0","256 0 0","1.5 2 3","nan 0 0","1,2,3","999999999999999999999 0 0","1 2 3x"};
      int i; float a=v[0],b=v[1],c=v[2];
      for(i=0;i<(int)(sizeof(bad)/sizeof(bad[0]));i++){
          assert(DW_ParseMapWaterColor(bad[i],v)==-1);
          assert(v[0]==a && v[1]==b && v[2]==c);
      }
    }
    puts("PASS V3B.2 exact native RGB parser, sRGB endpoints, invalid/default no partial overwrite");
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'test.c'; p.write_text(code); exe=Path(d)/'test'
    subprocess.run(['cc','-std=c99','-Wall','-Werror',str(p),'-lm','-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
for name,expected in [('dwwater_fp','bad5f561ecc77bc765c3fc7e159c20e4eee50834263847af9ebeac1909cc32f1'),('dwwater_vp','980c0fcc2d3da2a0362c72117a612bdc9cafeb7a43a422551a2fabad754a61b7'),('dwwaterlegacy_fp','4b90e8b8408d90d69c2cf558edb2fde50c003081960e31a14bb5ca36484cd569'),('dwwaterlegacy_vp','980c0fcc2d3da2a0362c72117a612bdc9cafeb7a43a422551a2fabad754a61b7')]:
    assert hashlib.sha256((r/'glsl'/(name+'.glsl')).read_bytes()).hexdigest()==expected
init=(r/'tr_init.c').read_text()
assert 'ri.Cvar_Get(name,"default",CVAR_ARCHIVE)' in init
for name in ['baseout','dam','dig','factory','forest','norway','sfm','swf','village1','village2','xlabs']:
    assert '"'+name+'"' in init[init.index('const char *const dwWaterColorMaps'):init.index('cvar_t *r_dwWaterMapColors')]
assert s.index('if (nightDam) { tint[0]')<s.index('DW_ApplyMapWaterColor(tint);')<s.index('GLSL_SetUniformVec4(sp,UNIFORM_BASECOLOR,tint);')
assert 'revision[idx]!=cv->modificationCount' in s
print('PASS V3B.2 all 11 archived map profiles, unchanged four shader hashes, tint override only, runtime pending')
