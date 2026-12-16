"""Generate all muzzle VFX assets. The two accepted V1 images are reused exactly."""
import math
from pathlib import Path
import runpy
import struct
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

NAME = 'zzzzzzz_dw_muzzle_flash_v2.pk3'
DIR = 'effects/dw_muzzle_v2'
MODEL = 'models/dw_muzzle_v2/burst.md3'

# Angles and spread describe the appearance of fictional effects in a 2D texture.
# Values are in normalized texture coordinates.
PROFILES = {
    'pistol':      (3, 0.61, .091, .037, (1.0,.51,.14)),
    'smg':         (5, 0.74, .089, .034, (1.0,.50,.12)),
    'rifle':       (4, 0.85, .091, .033, (1.0,.55,.16)),
    'shotgun':     (6, 0.79, .098, .047, (1.0,.48,.11)),
    'heavy':       (5, 0.88, .095, .038, (1.0,.54,.17)),
    'suppressed':  (3, 0.49, .088, .039, (.95,.39,.10)),
    'launcher':    (4, 0.86, .117, .057, (1.0,.45,.10)),
    'tesla':       (4, 0.76, .101, .030, (.18,.53,1.0)),
    'flame':       (3, 0.68, .103, .056, (1.0,.43,.10)),
}
WEAPONS = ('mp40', 'luger', *PROFILES)


def flash_image(name):
    count, span, core_width, ray_width, color = PROFILES[name]
    direction = .29 + .13 * (count % 4)
    size = 128
    data = bytearray(struct.pack('<3B2HB4H2B', 0, 0, 2, 0, 0, 0, 0, 0, size, size, 24, 0x20))
    for row in range(size):
        y = (row + 0.5) * 2 / size - 1
        for col in range(size):
            x = (col + 0.5) * 2 / size - 1
            radius = math.hypot(x, y)
            angle = math.atan2(y, x)
            core = math.exp(-.5 * (radius / core_width) ** 2)
            fringe = .13 * math.exp(-.5 * (radius / .23) ** 2)
            rays = 0.0
            for i in range(count):
                arm = angle - direction - 2 * math.pi * i / count
                forward = radius * math.cos(arm)
                across = radius * math.sin(arm)
                length = span * (1.0 - .09 * ((i * 3 + 1) % 4))
                if 0 < forward < length:
                    fade = min(1.0, 2.4 * (1 - forward / length))
                    root = min(1.0, forward / .18)
                    variance = .91 + .09 * math.cos(19*x - 13*y + 3*i)
                    rays += .83 * variance * root * fade ** 1.28 * math.exp(
                        -.5 * (across / (ray_width * (1 + fade))) ** 2)
            outer = min(1.0, max(0.0, (.94 - radius) / .23))
            rgb = [round(255 * min(1.0, outer * (.88 * core + (rays + fringe) * tint))) for tint in color]
            data.extend(reversed(rgb))
    return bytes(data)


def burst_model():
    # An original axial card and two narrower crossed cards. The muzzle is at
    # the local origin. Lateral cards keep the burst readable to a side viewer.
    axial = ((3,-16,-16), (3,-16,16), (3,16,16), (3,16,-16))
    side = ((-4,-8,0), (23,-8,0), (23,8,0), (-4,8,0))
    upright = ((-4,0,-8), (23,0,-8), (23,0,8), (-4,0,8))
    cards = (axial, side, upright)
    count = sum(map(len, cards))
    indices = b''.join(struct.pack('<6i', n, n+1, n+2, n, n+2, n+3) for n in range(0,count,4))
    uv = struct.pack('<8f', 0,0, 0,1, 1,1, 1,0) * len(cards)
    xyz = b''.join(struct.pack('<4h', *(c*64 for c in vertex), 0) for card in cards for vertex in card)
    shader = struct.pack('<64si', f'{DIR}/heavy'.encode(), 0)
    shader_offset = 108 + len(indices)
    uv_offset = shader_offset + len(shader)
    xyz_offset = uv_offset + len(uv)
    end = xyz_offset + len(xyz)
    surface = struct.pack('<4s64s10i', b'IDP3', b'burst', 0,1,1,count,6,108,
                          shader_offset,uv_offset,xyz_offset,end)
    model = struct.pack('<4si64s9i', b'IDP3',15,b'DarkWolf muzzle burst', 0,1,0,1,0,108,164,164,164+end)
    frame = struct.pack('<10f16s', -4,-16,-16, 23,16,16, 0,0,0, 30,b'burst')
    return model + frame + surface + indices + shader + uv + xyz


def write_assets(path):
    v1 = runpy.run_path(str(Path(__file__).resolve().parent.parent / 'muzzle-flash-v1/make-assets.py'))
    assets = {f'{DIR}/{name}_core.tga': v1['tga'](name) if name in ('mp40','luger') else flash_image(name)
              for name in WEAPONS}
    assets[MODEL] = burst_model()
    assets['scripts/dw_muzzle_flash_v2.shader'] = '\n'.join(
        f'{DIR}/{name}\n'
        '{\n'
        '    cull disable\n'
        '    nofog\n'
        '    sort additive\n'
        '    nopicmip\n'
        '    {\n'
        f'        clampmap {DIR}/{name}_core.tga\n'
        '        blendfunc GL_ONE GL_ONE\n'
        '        rgbGen entity\n'
        '    }\n'
        '}\n'
        for name in WEAPONS
    ).encode()
    with ZipFile(path, 'w') as out:
        for name, data in sorted(assets.items()):
            entry = ZipInfo(name, (2026,12,16,0,0,0))
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            out.writestr(entry, data)
    with ZipFile(path) as check:
        assert set(check.namelist()) == set(assets) and check.testzip() is None


if __name__ == '__main__':
    write_assets(Path(sys.argv[1]))
