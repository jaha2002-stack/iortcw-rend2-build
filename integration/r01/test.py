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
for version in ['120','150 compatibility']:
    code='#version '+version+'\nuniform sampler2D u_DiffuseMap;\n'+Path('integration/r01/normal.glsl').read_text()+'\nvoid main(){gl_FragColor=vec4(dwRelief(vec2(0.5),vec2(0.01),0.22),1.0);}'
    Path('/tmp/r.frag').write_text(code)
    subprocess.run(['glslangValidator','/tmp/r.frag'],check=True)
