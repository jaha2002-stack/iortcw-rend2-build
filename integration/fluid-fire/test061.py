from pathlib import Path
import subprocess
import tempfile

root = Path('source/SP/code/rend2')
backend = (root/'tr_backend.c').read_text()
start = backend.index('if (s && s->remappedShader)')
end = backend.index('continue;', start) + len('continue;')
assert 's->flameClass==1' in backend[end: end+300]
fixture = '''
#include <assert.h>
typedef struct S {int flameClass; struct S *remappedShader;} S;
struct C {int integer;} flag, *r_dwFlameStream=&flag;
int select_class(S *s){ do {
''' + backend[start:end] + '''
return s->flameClass;
} while(0); return 0; }
int main(void){
 S orange={3,0}, torch={1,0}, normal={0,0}, alias={0,&torch};
 assert(!select_class(0) && select_class(&alias)==1);
 torch.remappedShader=&normal;
 assert(!select_class(&torch) && select_class(&alias)==1);
 alias.remappedShader=&orange;
 assert(!select_class(&alias)); flag.integer=1; assert(select_class(&alias)==3);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'remap'
    subprocess.run(['cc','-std=c99','-x','c','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True)
# Extend the actual selector harness, including noncanonical names accepted by F06.
test = Path(__file__).with_name('test.py').read_text()
marker = 'assert(!DW_IsOrangeFlameSprite("nozzleFlame1"));'
assert test.count(marker)==1
exec(compile(test.replace(marker, marker + '''
    assert(!DW_IsOrangeFlameSprite("flamethrowerFire01"));
    assert(!DW_IsOrangeFlameSprite("flamethrowerFire09"));
    assert(DW_IsOrangeFlameSprite("FLAMETHROWERFIRE45"));
    assert(!DW_IsOrangeFlameSprite(NULL));'''), 'test.py', 'exec'))
fp = (root/'glsl/generic_fp.glsl').read_text()
assert 'fract(var_DiffuseTex)' in fp and 'var_DiffuseTex + clamp(weight * drift, -border, border)' in fp
assert '0.85 * min(uv, 1.0 - uv)' in fp
for n in range(-384,385):
    x=n/128; u=x%1; b=.85*min(u,1-u)
    for d in [-1,0,1]:
        y=x+max(-b,min(b,d))
        assert y//1==x//1 and (u!=0 or x==y)
cg=(root.parent/'cgame/cg_flamethrower.c').read_text()
for token in ['DW_FlameStreamFade(', 'flameShaders[frameNum], 4, verts', 'nozzleShaders[', 'cgs.media.flamethrowerFireStream']:
    assert token in cg
print('PASS F06.1 remaps, stream gate, selectors, signed UV tiles, Forest submission markers')
