from pathlib import Path
import re
root = Path('source/SP/code/rend2')

def edit(name, old, new, count=1):
    p = root / name
    b = p.read_bytes()
    assert b.count(old.encode()) == count, (name,old,b.count(old.encode()))
    p.write_bytes(b.replace(old.encode(),new.encode()))

cv = 'r_dwUnifiedShadows'
anchor = 'r_shadowFilter = ri.Cvar_Get('
edit('tr_init.c',anchor,'''r_dwUnifiedShadows = ri.Cvar_Get( "r_dwUnifiedShadows", "1", CVAR_LATCH );
	ri.Cvar_CheckRange( r_dwUnifiedShadows, 0, 1, qtrue );
	''' + anchor)
edit('tr_init.c','cvar_t  *r_shadowFilter;', 'cvar_t *r_dwUnifiedShadows;\ncvar_t  *r_shadowFilter;')
anchor = 'static void GLSL_GetShaderHeader('
edit('tr_glsl.c',anchor,'extern cvar_t *r_dwUnifiedShadows;\n' + anchor)
anchor = 'GLSL_GetShaderHeader(GL_FRAGMENT_SHADER, extra, fpCode, size);'
edit('tr_glsl.c',anchor,anchor + '\n\t\t\tif (r_dwUnifiedShadows->integer) Q_strcat(fpCode, size, "\\n#define DW_S01 1\\n");')

def variant(name,old,new):
    edit('glsl/'+name+'_fp.glsl',old,'\n#ifdef DW_S01\n\t'+new+'\n#else\n\t'+old+'\n#endif\n')

for var, orig, value in [('inner','1.35','1.0'),('outer','2.70','2.0'),('radius','1.25','1.0')]:
    variant('shadowmask',f'float {var} = {orig} * texel;',f'float {var} = {value} * texel;')

# Both forward and fallback variants, if they contain this F06.1 kernel.
for p in sorted((root/'glsl').glob('*_fp.glsl')):
    if b'float FilterDlightShadow(' not in p.read_bytes():
        continue
    name = p.name[:-8]
    print('cube receiver',name)
    variant(name,'float inner = radius * 0.45;', '''// Reuse the centre comparison; no additional lookup. Keep some
        // filtering even at contact. Distances are in encoded depth units.
        float centreDepth = DecodeDlightShadowDepth(SampleDlightShadowCube(dir).rgb);
        float centreLit = step(currentDepth - bias, centreDepth);
        float gap = max(currentDepth - bias - centreDepth, 0.0);
        float contact = (1.0 - centreLit) * (1.0 - smoothstep(0.0, max(4.0 * abs(bias), 0.00001), gap));
        float footprint = radius * (0.90 - 0.20 * contact);
        float inner = footprint * 0.50;''')
    variant(name,'float middle = radius * 0.72;', 'float middle = footprint * 0.70710678;')
    variant(name,'float outer = radius;', 'float outer = footprint;')
    variant(name,'float smoothResult = CompareDlightShadow(dir, currentDepth, bias) * 4.0;', 'float smoothResult = centreLit * 4.0;')
assert 'DW_S01' in (root/'glsl/lightall_fp.glsl').read_text()
