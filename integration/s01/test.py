import pathlib, subprocess, re, tarfile
from pathlib import Path
base=Path('source/SP/code/rend2/glsl')
with tarfile.open(next(Path('incoming').glob('*tar.gz'))) as t:
    for p in sorted(base.glob('*_fp.glsl')):
        code=p.read_text(errors='replace')
        if 'DW_S01' not in code: continue
        orig,=[x for x in t if x.name.endswith('/'+str(p.relative_to('source')))]
        before=t.extractfile(orig).read().decode(errors='replace')
        def select(which):
            return re.sub(r'#ifdef DW_S01\n(.*?)\n#else\n(.*?)\n#endif',lambda m:m[which],code,flags=re.S)
        assert select(2).split()==before.split(),p
        active=select(1)
        sun=p.name=='shadowmask_fp.glsl'
        start=active.index('float PCF(' if sun else 'float FilterDlightShadow(')
        kernel=active[start:active.index('\n}',start)+2]
        if sun:
            assert 'inner = 1.0 * texel' in kernel and 'outer = 2.0 * texel' in kernel
            header='#version 150\n#define shadow2D texture\n#define r_shadowMapSize 2048.0\n'
        else:
            dense=kernel.split('return smoothResult')[0]
            assert dense.count('CompareDlightShadow(')==16 and dense.count('SampleDlightShadowCube(')==1
            assert '0.90 - 0.20 * contact' in dense
            header='#version 120\nuniform vec4 u_DlightShadowParams; vec4 SampleDlightShadowCube(vec3 d); float DecodeDlightShadowDepth(vec3 d); float CompareDlightShadow(vec3 d,float z,float b);\n'
        sun_flags=['','#define USE_SHADOW_FILTER\n','#define USE_SHADOW_FILTER2\n','#define USE_SHADOW_FILTER\n#define USE_SHADOW_FILTER2\n']
        for flags in (sun_flags if sun else [f'#define r_dlightShadowFilter {level}\n' for level in range(3)]):
            shader=header+flags+kernel+'\nvoid main(){}\n'
            Path('/tmp/s01.frag').write_text(shader)
            subprocess.run(['glslangValidator','/tmp/s01.frag'],check=True)
        print('F06.1 off token parity and S01 isolated kernel syntax levels 0/1/2:',p)
