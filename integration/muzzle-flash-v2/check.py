"""Verify the ammunition-independent world and per-weapon presentation rules."""
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

source = Path(sys.argv[1]) / 'SP/code/cgame'
weapons = (source / 'cg_weapons.c').read_text()
main = (source / 'cg_main.c').read_text()
pulse = re.search(r'static float CG_DWMuzzlePulse\([^{}]+\{.*?^}', weapons, re.M | re.S).group()
styles = {
    token: (label, *map(int, (flash, light)))
    for token, label, flash, light in re.findall(r'\[(DWM_\w+)\]\s*= \{ "(\w+)",\s+(\d+), (\d+),', weapons)
}
assigned = dict(re.findall(r'\[(WP_\w+)\] = (DWM_\w+)', weapons))
expected = {
    'WP_LUGER','WP_MP40','WP_COLT','WP_AKIMBO','WP_THOMPSON','WP_DW_MP34','WP_DW_PPSH',
    'WP_STEN','WP_SILENCER','WP_DW_HDM','WP_MAUSER','WP_GARAND','WP_FG42','WP_SNIPERRIFLE',
    'WP_SNOOPERSCOPE','WP_FG42SCOPE','WP_DW_MP44','WP_DW_BAR','WP_DW_MOSIN','WP_DW_M1GARAND',
    'WP_DW_G43','WP_DW_TT33','WP_DW_DUAL_TT33','WP_DW_REVOLVER','WP_DW_M97','WP_VENOM',
    'WP_DW_BROWNING','WP_DW_MG42M','WP_PANZERFAUST','WP_TESLA','WP_FLAMETHROWER'
}
assert set(assigned) == expected
assert set(assigned.values()) == set(styles)
assert styles['DWM_MP40'] == ('mp40',46,56) and styles['DWM_LUGER'] == ('luger',40,50)
assert all(assigned[name] == 'DWM_SUPPRESSED' for name in ('WP_SILENCER', 'WP_STEN', 'WP_DW_HDM'))
assert 'cent->muzzleFlashWeapon = ent->weapon;' in weapons
assert 'cent->muzzleFlashWeapon = WP_NONE;' in (source/'cg_snapshot.c').read_text()
assert 'cent->dwMountedFlashStart = -1;' in (source/'cg_snapshot.c').read_text()
assert 'WP_DW_DUAL_TT33 && ps && ( ps->ammoclip[WP_DW_DUAL_TT33] & 1 )' in weapons
assert 'CG_DWMuzzleClear( ps ? cg.refdef.vieworg : gun.origin, newMuzzle.origin, cent->currentState.number )' in weapons
assert 'if ( firing && ( continuousMuzzle || flashAge <= MUZZLE_FLASH_TIME ) )' in weapons
assert 'CG_FlamethrowerFlame( cent, flash.origin );' in weapons
assert 'CG_PlayerTeslaCoilFire( cent, flash.origin );' in weapons
assert 'CG_DWScopedMuzzleLight( cent );' in weapons
assert 'CG_DWServerMuzzle( cent, &ent )' in (source/'cg_ents.c').read_text()
assert 'CG_DWRenderMuzzleEvent( le );' in (source/'cg_localents.c').read_text()
assert (source/'cg_ents.c').read_text().count('CG_DWAircraftMuzzle( cent, &flash,') == 2
for name in ('cg_dwMuzzleFlash', 'cg_dwMuzzleLight'):
    assert f'{{ &{name}, "{name}", "0", CVAR_TEMP }}' in main

with TemporaryDirectory() as directory:
    rehearsal = Path(directory)
    package = rehearsal / 'muzzle.pk3'
    subprocess.run([sys.executable, '-B', Path(__file__).with_name('make-assets.py'), package], check=True)
    with ZipFile(package) as assets:
        shaders = assets.read('scripts/dw_muzzle_flash_v2.shader').decode()
        for label, _, _ in styles.values():
            assert f'effects/dw_muzzle_v2/{label}\n' in shaders
            assert f'effects/dw_muzzle_v2/{label}_core.tga' in assets.namelist()
        md3 = assets.read('models/dw_muzzle_v2/burst.md3')
        assert md3[:8] == struct.pack('<4si', b'IDP3',15)
        assert len(md3) == struct.unpack_from('<i', md3, 104)[0]

    durations = sorted({duration for _, *values in styles.values() for duration in values})
    source_file = rehearsal / 'pulse.c'
    source_file.write_text(
        '#include <assert.h>\n' + pulse +
        '\nstatic const int durations[] = { ' + ', '.join(map(str, durations)) + ' };\n' +
        r'''
int main(void) {
    for (unsigned int i = 0; i < sizeof(durations) / sizeof(durations[0]); i++) {
        const int duration = durations[i];
        assert(CG_DWMuzzlePulse(-1, 12, duration) == 0.0f);
        assert(CG_DWMuzzlePulse(0, 12, duration) == 1.0f);
        assert(CG_DWMuzzlePulse(12, 12, duration) == 1.0f);
        assert(CG_DWMuzzlePulse(duration, 12, duration) == 0.0f);
        for (int age = 13; age < duration; age++) {
            float level = CG_DWMuzzlePulse(age, 12, duration);
            assert(level > 0.0f && level < CG_DWMuzzlePulse(age - 1, 12, duration));
        }
    }
    return 0;
}
''')
    test = rehearsal / 'pulse'
    subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror',str(source_file),'-o',str(test)], check=True)
    subprocess.run([str(test)], check=True)
print(f'PASS {len(expected)} weapon IDs, {len(styles)} complete styles, both CVars, scope, events and pulse.')
