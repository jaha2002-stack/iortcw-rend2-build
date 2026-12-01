"""Independent strict validator for the final PK3; checks exact authored stage tokens."""
import re, sys, zipfile
from pathlib import Path
EXPECTED = {
    'lake_m01': [(2,2,-.018,.001),(2,2,.009,-.001),(1,2,.001,.009)],
    'river_m01': [(2,2,.035,-.012),(2,2,.0175,-.006)],
    'water_dam': [(1.3,13,.001,-.025)]
}
def verify(raw):
    s=re.sub(rb'//[^\r\n]*|/\*[\s\S]*?\*/',b'',raw)
    for name,expected in EXPECTED.items():
        m=re.search(rb'(?m)^\s*textures/liquids/'+name.encode()+rb'\s*\{',s)
        assert m, name
        i=m.end(); depth=1
        while depth:
            assert i<len(s)
            depth+=(s[i:i+1]==b'{')-(s[i:i+1]==b'}'); i+=1
        stages=re.findall(rb'\{([^{}]*)\}',s[m.start():i])
        assert len(stages)==len(expected)+1
        for j,stage in enumerate(stages):
            lines=[l.lower().split() for l in stage.splitlines() if l.strip()]
            commands={}
            for l in lines:
                k=l[0]
                assert k in (b'fog',b'map',b'blendfunc',b'rgbgen',b'tcmod'),(name,j,l)
                if k==b'tcmod':
                    assert l[1] in (b'scale',b'scroll',b'transform')
                    assert len(l)==(8 if l[1]==b'transform' else 4)
                    list(map(float,l[2:])); k=l[1]
                else: assert len(l)==(3 if k==b'blendfunc' else 2)
                assert k not in commands,(name,j,k)
                commands[k]=l
            assert commands[b'rgbgen']==[b'rgbgen',b'identity']
            if j<len(expected):
                assert commands[b'map']==[b'map',b'textures/liquids/'+(b'pool3d_5c.tga',b'pool3d_6c.tga',b'pool3d_3c.tga')[j]]
                assert commands[b'blendfunc']==[b'blendfunc',b'gl_dst_color',b'gl_one']
                assert tuple(map(float,commands[b'scale'][2:]+commands[b'scroll'][2:]))==expected[j]
                if j<2: assert b'transform' in commands
            else:
                assert commands[b'map']==[b'map',b'$lightmap']
                assert commands[b'blendfunc']==[b'blendfunc',b'gl_dst_color',b'gl_zero']
                assert not {b'scale',b'scroll',b'transform'} & commands.keys()
        print('PASS exact stage syntax and numeric values:',name)
with zipfile.ZipFile(sys.argv[1]) as z:
    assert z.testzip() is None
    raw=z.read('scripts/liquid.mtr')
verify(raw)
# Reproduce the real V1 malformed command, not merely an invalid archive.
broken,n=re.subn(rb'(?m)^([ \t]*)tcmod[ \t]+scale[ \t]+2[ \t]+2(?=[ \t\r]*$)',rb'12 2',raw,count=1)
assert n==1
try: verify(broken)
except AssertionError: print('PASS: real V1 malformed scale fixture rejected')
else: raise AssertionError('Malformed V1 fixture accepted')
