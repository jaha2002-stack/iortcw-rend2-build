"""Check the existing profile fingerprint against canonical FNV-1a vectors."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

rend2 = Path(sys.argv[1]) / 'SP/code/rend2'
iflc = (rend2 / 'tr_iflc.inc').read_text(encoding='latin-1')
elss = (rend2 / 'tr_elss.inc').read_text(encoding='latin-1')
bsp = (rend2 / 'tr_bsp.c').read_text(encoding='latin-1')
hash_fn = iflc[iflc.index('unsigned int R_IFLC_Hash('):iflc.index('static qboolean R_IFLC_SafeMapName')]
catalog = iflc[iflc.index('static qboolean R_IFLC_EnsureCatalog('):iflc.index('static iflcProfile_t *R_IFLC_ProfileForOwner')]
electric = elss[elss.index('static qboolean R_ELSS_EnsureMap('):elss.index('void R_ELSS_ResetWorld(void)\n{')]
loader = bsp[bsp.index('void RE_LoadWorldMap( const char *name ) {'):]
load = loader.index('fileLength = ri.FS_ReadFile')
hash_at = loader.index('s_worldData.fixtureBspHash = R_IFLC_Hash(buffer.b, (int)fileLength)')
swap = loader.index('// swap all the lumps')
assert load < hash_at < swap
assert 's_iflcFingerprint = tr.world->fixtureBspHash' in catalog
assert 's_elssFingerprint = tr.world->fixtureBspHash' in electric
assert 'FS_ReadFile' not in catalog and 'FS_ReadFile' not in electric

with TemporaryDirectory() as temp:
    root = Path(temp)
    source = root / 'fixture_hash.c'
    source.write_text('#include <assert.h>\ntypedef unsigned char byte;\n' + hash_fn + r'''
int main(void)
{
    const byte raw[] = {0xff,0,0x80,0x41,0,0x7f};
    assert(R_IFLC_Hash("", 0) == 0x811c9dc5u);
    assert(R_IFLC_Hash("a", 1) == 0xe40c292cu);
    assert(R_IFLC_Hash("foobar", 6) == 0xbf9cf968u);
    assert(R_IFLC_Hash(raw, sizeof(raw)) == 0xbce3f178u);
    return 0;
}
''')
    exe = root / 'fixture_hash'
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print('Legacy BSP fingerprint vectors and both profile consumers verified.')
