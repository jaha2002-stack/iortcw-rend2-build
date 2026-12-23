"""Apply the audit delta after F06. Emit one reproducible Forest patch."""
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
root = Path('source/SP/code/rend2')


def edit(file, old, new):
    path = root / file
    data = path.read_bytes()
    assert data.count(old.encode()) == 1, old
    path.write_bytes(data.replace(old.encode(), new.encode()))


# Match the single remap hop in RB_BeginSurface before both field and heat selection.
edit('tr_backend.c', 'if(!s || !s->flameClass', '''if (s && s->remappedShader) s = s->remappedShader;
        if(!s || !s->flameClass''')
# CG registers decimal frame numbers with %i, never zero-padded aliases.
edit('tr_shader.c', 'digits > 0 && !*p && number >= 1 && number <= 45',
     "digits > 0 && name[16] != '0' && !*p && number >= 1 && number <= 45")
for toggle in ['r_dwHeatHaze', 'r_dwFlameStream']:
    init = (root / 'tr_init.c').read_text()
    line, = [s for s in init.splitlines() if toggle in s and 'Cvar_Get' in s]
    guard = f'ri.Cvar_CheckRange({toggle}, 0, 1, qtrue);'
    assert guard not in init and 'CVAR_TEMP' in line
    edit('tr_init.c', line, line + '\n\t' + guard)

patch = subprocess.check_output(['git', '-C', 'source', 'diff', '--no-ext-diff', '--', 'SP/code/rend2'])
assert patch.count(b'diff --git ') == 8
(here / 'renderer.patch').write_bytes(patch)
