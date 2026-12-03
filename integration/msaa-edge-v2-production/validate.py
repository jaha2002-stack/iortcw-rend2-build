"""Compile/link LightAll and Generic with exact renderer header; assert qualifier selection."""
from pathlib import Path
# Reuse the checked-in exact header extraction/stub, replacing only the driver.
base=Path('integration/enhanced-water-v2/validate.py').read_text()
prefix=base[:base.index('main=r')]
prefix=prefix.replace("program=sys.argv[1] if len(sys.argv)>1 else 'dwwater'\nassert program in ('dwwater','dwwaterlegacy')\n","")
exec(prefix)
main=r'''
int main(int argc,char **argv) {
    char dest[32000];
    if(argc!=5) return 1;
    glRefConfig.glslMinorVersion=atoi(argv[1]);
    pbr.integer=atoi(argv[3]);
    GLSL_GetShaderHeader(atoi(argv[2]),argv[4],dest,sizeof(dest));
    fputs(dest,stdout); return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    c=t/'header.c'
    c.write_text(stub+'\n'.join(enums)+'\n'+header+main)
    exe=t/'header'
    subprocess.run(['cc','-std=c99',str(c),'-o',str(exe)],check=True)
    variants=[
        ('bsp','USE_LIGHTMAP USE_DELUXEMAP USE_NORMALMAP USE_SPECULARMAP USE_CUBEMAP GLOSS_IS_SMOOTHNESS'),
        ('vertex','USE_LIGHT_VERTEX USE_NORMALMAP USE_SPECULARMAP USE_CUBEMAP GLOSS_IS_SMOOTHNESS'),
        ('model','USE_LIGHT_VECTOR USE_NORMALMAP USE_SPECULARMAP USE_CUBEMAP GLOSS_IS_SMOOTHNESS USE_VERTEX_ANIMATION USE_MODELMATRIX DW_MATERIAL_FIDELITY'),
        ('sun','USE_LIGHTMAP USE_NORMALMAP USE_SPECULARMAP USE_CUBEMAP GLOSS_IS_SMOOTHNESS USE_SHADOWMAP SHADOWMAP_MODULATE'),
        ('box','USE_LIGHTMAP USE_NORMALMAP USE_SPECULARMAP USE_CUBEMAP USE_BOX_CUBEMAP_PARALLAX GLOSS_IS_SMOOTHNESS'),
        ('nocube','USE_LIGHTMAP USE_NORMALMAP USE_SPECULARMAP GLOSS_IS_SMOOTHNESS'),
    ]
    count=0
    for version in (30,50):
        for pbr in (0,1,3):
            for mode in (0,1):
                for name,defs in variants:
                    extra='#define USE_LIGHT\n'+''.join('#define '+d+'\n' for d in defs.split())
                    if mode: extra+='#define DW_MSAA_CENTROID\n'
                    if 'USE_CUBEMAP' not in defs: extra+='#define r_deluxeSpecular 0.1\n'
                    if 'USE_LIGHT_VECTOR' in defs: extra+='#define r_dlightFalloff 1\n'
                    for stage,typ,suffix in [('vert',1,'vp'),('frag',2,'fp')]:
                        h= subprocess.check_output([str(exe),str(version),str(typ),str(pbr),extra],text=True)
                        assert ('#define varying centroid ' in h)==bool(mode)
                        (t/f'lightall.{stage}').write_text(h+(r/'glsl'/f'lightall_{suffix}.glsl').read_text())
                    p=subprocess.run(['glslangValidator','-l',str(t/'lightall.vert'),str(t/'lightall.frag')],capture_output=True,text=True)
                    assert p.returncode==0,(version,pbr,mode,name,p.stdout,p.stderr)
                    count+=1
    for version in (30,50):
        for mode in (0,):
            for defs in ('','USE_TCGEN USE_TCMOD','USE_RGBAGEN USE_VERTEX_ANIMATION','USE_FOG USE_WOLF_FOG_LINEAR','USE_DEFORM_VERTEXES USE_TCGEN USE_TCMOD'):
                extra=''.join('#define '+d+'\n' for d in defs.split())
                if mode: extra+='#define DW_MSAA_CENTROID\n'
                for stage,typ,suffix in [('vert',1,'vp'),('frag',2,'fp')]:
                    h=subprocess.check_output([str(exe),str(version),str(typ),'0',extra],text=True)
                    assert ('#define varying centroid ' in h)==bool(mode)
                    (t/f'generic.{stage}').write_text(h+(r/'glsl'/f'generic_{suffix}.glsl').read_text())
                p=subprocess.run(['glslangValidator','-l',str(t/'generic.vert'),str(t/'generic.frag')],capture_output=True,text=True)
                assert p.returncode==0,(version,mode,defs,p.stdout,p.stderr)
                count+=1
    for typ in (1,2):
        h=subprocess.check_output([str(exe),'20',str(typ),'0','#define DW_MSAA_CENTROID\n'],text=True)
        assert '#version 120' in h and '#define varying centroid' not in h
    print(f'PASS: {count} exact-header LightAll/Generic linked permutations and GLSL 120 fallback; Generic stock only')
