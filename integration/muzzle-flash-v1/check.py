"""Exercise the cgame pulse and check that the two A/B controls stay independent."""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

source = Path(sys.argv[1]) / 'SP/code/cgame'
weapons = (source / 'cg_weapons.c').read_text()
main = (source / 'cg_main.c').read_text()
pulse = re.search(r'static float CG_DWMuzzlePulse\([^{}]+\{.*?^}', weapons, re.M | re.S).group()
for name in ('cg_dwMuzzleFlash', 'cg_dwMuzzleLight'):
    assert f'{{ &{name}, "{name}", "0", CVAR_TEMP }}' in main
assert 'cent->muzzleFlashWeapon = ent->weapon;' in weapons
assert 'cent->muzzleFlashWeapon = WP_NONE;' in (source / 'cg_snapshot.c').read_text()
assert 'weaponNum == WP_MP40 || weaponNum == WP_LUGER' in weapons
assert 'newFlash = muzzlePilot && cg_dwMuzzleFlash.integer == 1 && flash.hModel && weapon->dwMuzzleFlashShader;' in weapons
assert 'newLight = muzzlePilot && cg_dwMuzzleLight.integer == 1;' in weapons
assert 'if ( cent->muzzleFlashWeapon == weaponNum && ( newFlash || newLight ) )' in weapons
assert 'else if ( firing && ( !muzzlePilot || flashAge <= MUZZLE_FLASH_TIME ) )' in weapons
assert 'CG_DWMuzzleClear( ps ? cg.refdef.vieworg : gun.origin, flash.origin, cent->currentState.number )' in weapons
assert weapons.count('CG_AddEffectLightToScene( flash.origin, 216.0f,') == 1
assert 'if ( ps || cg.renderingThirdPerson || !isPlayer ) {\n\n\t\tif ( newLight )' in weapons

with TemporaryDirectory() as folder:
    program = Path(folder) / 'pulse.c'
    program.write_text('#include <assert.h>\n' + pulse + r'''
int main(void) {
    const int durations[] = { 40, 46, 50, 56 };
    for (int i = 0; i < 4; i++) {
        const int duration = durations[i];
        assert(CG_DWMuzzlePulse(-1, 12, duration) == 0.0f);
        assert(CG_DWMuzzlePulse(0, 12, duration) == 1.0f);
        assert(CG_DWMuzzlePulse(12, 12, duration) == 1.0f);
        assert(CG_DWMuzzlePulse((12 + duration) / 2, 12, duration) == 0.5f);
        assert(CG_DWMuzzlePulse(duration, 12, duration) == 0.0f);
        for (int age = 13; age < duration; age++) {
            float level = CG_DWMuzzlePulse(age, 12, duration);
            assert(level > 0.0f && level < CG_DWMuzzlePulse(age - 1, 12, duration));
        }
    }
    return 0;
}
''')
    executable = program.with_suffix('')
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', str(program), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
print('Validated the C pulse, shot ownership, wall trace, both switches and the flash-only light cutoff.')
