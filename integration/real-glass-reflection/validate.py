from pathlib import Path
import ast,re,subprocess,tempfile
base=Path('integration/enhanced-water-v2/validate.py').read_text()
prefix=base[:base.index('main=r')].replace("program=sys.argv[1] if len(sys.argv)>1 else 'dwwater'\nassert program in ('dwwater','dwwaterlegacy')\n","")
exec(prefix)
main=r'''
int main(int argc,char **argv) {
    char dest[32000];
    glRefConfig.glslMinorVersion=atoi(argv[1]);
    GLSL_GetShaderHeader(atoi(argv[2]),"",dest,sizeof(dest));
    fputs(dest,stdout);return 0;
}
'''
s=(r/'tr_dw_glass_glsl.inc').read_text()
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    c=t/'header.c'
    c.write_text(stub+'\n'.join(enums)+'\n'+header+main)
    exe=t/'header'
    subprocess.run(['cc','-std=c99',str(c),'-o',str(exe)],check=True)
    for ver in (20,30,50):
        paths=[]
        for stage,typ,var in [('vert',1,'VP'),('frag',2,'FP')]:
            match=re.search(r'static const char \*dwGlass'+var+r'\s*=\s*(.*?);\s*(?=static const char|\Z)',s,re.S)
            assert match,var
            shader=''.join(ast.literal_eval(l.strip()) for l in match.group(1).splitlines() if l.strip())
            h=subprocess.check_output([str(exe),str(ver),str(typ)],text=True)
            p=t/f'glass.{stage}';p.write_text(h+shader);paths.append(str(p))
        subprocess.run(['glslangValidator','-l',*paths],check=True)
        print('PASS glass exact GLSL header',ver)
