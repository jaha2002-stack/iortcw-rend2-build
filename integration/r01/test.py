import tarfile,re,subprocess
from pathlib import Path
r=Path('source/SP/code/rend2')
f=r/'glsl/lightall_fp.glsl'
with tarfile.open('incoming/s01.tar.gz') as t:
    for p in (r/'glsl').glob('*.glsl'):
        before=t.extractfile(str(p)).read()
        assert re.sub(rb'#if defined\(DW_R01\).*?#endif // R01\n',b'',p.read_bytes(),flags=re.S)==before,p
print('off: S01 all GLSL byte parity, including sun and dlight kernels')
assert (r/'tr_shade.c').read_bytes().count(b'UNIFORM_NORMALSCALE, pStage->normalScale')==2
subprocess.run(['cc','-Wall','-Werror','integration/r01/gate.c','-o','/tmp/gate'],check=True)
subprocess.run(['/tmp/gate'],check=True)
blocks=re.findall(r'#if defined\(DW_R01\).*?#endif // R01',f.read_text(),flags=re.S)
assert len(blocks)==5
for version in ['120','150 compatibility']:
    for defs in ['', 'USE_NORMALMAP','USE_NORMALMAP DW_R01 USE_LIGHT_VECTOR','USE_NORMALMAP DW_R01 USE_LIGHTMAP','USE_NORMALMAP DW_R01 USE_LIGHTMAP USE_DELUXEMAP','USE_NORMALMAP DW_R01 USE_LIGHTMAP USE_SHADOWMAP']:
        code='#version '+version+'\n'+''.join('#define '+x+'\n' for x in defs.split())
        code+='uniform sampler2D u_DiffuseMap; uniform vec4 u_NormalScale,u_EnableTextures;\n'+blocks[0]+'''
void main(){
 vec3 N=vec3(0,0,1),L=vec3(1,0,0),L2=vec3(0,1,0);
 mat3 tangentToWorld=mat3(1.0); vec2 texCoords=vec2(0.5);
 float NL=0.0, NL2=0.0;
'''+ '\n'.join(blocks[1:])+'\ngl_FragColor=vec4(NL,NL2,0,1);}'
        Path('/tmp/r.frag').write_text(code)
        subprocess.run(['glslangValidator','/tmp/r.frag'],check=True)
print('R01 extracted non-PBR shader paths OK')
import math,random
def slope(tex,limit):
    a,b,c,d,f,g,h,i=tex
    u=(a+2*d+g-c-2*f-i)/4; v=(a+2*b+c-g-2*h-i)/4
    m=math.hypot(u,v); noise=abs(a+c+g+i-b-d-f-h)/4
    def smooth(l,h,x):
        t=max(0,min(1,(x-l)/(h-l))); return t*t*(3-2*t)
    return m*smooth(.014,.11,m)*(1-smooth(.04,.24,noise))*min(limit,.22)/max(m,.18)
assert slope([1]*8,.22)==slope([1,0,1,0,0,1,0,1],.22)==0
assert slope([1,.5,0,1,0,1,.5,0],1)==.22
random.seed(1)
for cap in [.065,.11,.14,.22,1]:
    for _ in range(2000): assert 0<=slope([random.random() for _ in range(8)],cap)<=min(.22,cap)+1e-7
print('noise and 10000 slope limits OK')
