from pathlib import Path
import hashlib
r=Path('source/SP/code/rend2')
for s,h in [('fp','4b90e8b8408d90d69c2cf558edb2fde50c003081960e31a14bb5ca36484cd569'),('vp','980c0fcc2d3da2a0362c72117a612bdc9cafeb7a43a422551a2fabad754a61b7')]:
    assert hashlib.sha256((r/'glsl'/('dwwaterlegacy_'+s+'.glsl')).read_bytes()).hexdigest()==h
    if s=='vp': assert (r/'glsl'/'dwwater_vp.glsl').read_bytes()==(r/'glsl'/'dwwaterlegacy_vp.glsl').read_bytes()
f=(r/'glsl/dwwater_fp.glsl').read_text()
legacy=(r/'glsl/dwwaterlegacy_fp.glsl').read_text()
a='    vec3 N0 = normalize(var_Normal);'
assert f[f.index(a):f.index('    if (u_EnableTextures.z>2.5)')]==legacy[legacy.index(a):legacy.index('    vec3 N=normalize(N0+T*slope.x+B*slope.y);')]
s=(r/'tr_dw_water.inc').read_text()
assert 'shaderProgram_t *programs=tr.dwWaterLegacyShader;' in s
assert 'if (usePlanar) programs=tr.dwWaterShader;' in s
assert 'input->shaderTime=backEnd.refdef.time*0.001-input->shader->timeOffset;' in s
assert 'DW_AuthoredWaterFlow(input,flowRows)' in s
assert 'time=%.4f dt=%.4f' in s
assert 'p==5' in s and 'DW_NorwaySortSafe' in s
assert 'nightDam=p==3' in s and 'tint[0]=0.020f; tint[1]=0.027f; tint[2]=0.031f;' in s
b=(r/'tr_backend.c').read_text()
assert b.index('dwPlanarSavedBackend=backEnd;')<b.index('backEnd.refdef = cmd->refdef;',b.index('dwPlanarSavedBackend=backEnd;'))
assert 'backEnd=dwPlanarSavedBackend; backEnd.pc=counters;' in b
assert 'GL_SetProjectionMatrix(projection); GL_SetModelviewMatrix(modelview);' in b
print('PASS V3B.1 exact V3A.1 shader hashes, unchanged UV equations, separate program selection, world clock, scoped backend restore and Norway/Dam source policy; GPU runtime pending')
