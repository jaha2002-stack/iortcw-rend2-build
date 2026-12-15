"""Generate the original textures and shaders for the two in-game flash models."""
import math
from pathlib import Path
import struct
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

NAME = 'zzz_dw_muzzle_flash_v1.pk3'
WEAPONS = ('mp40', 'luger')
FOLDER = 'effects/dw_muzzle_v1'


def gaussian(distance, width):
    return math.exp(-0.5 * (distance / width)**2)


def flash_rgb(weapon, x, y):
    radius = math.hypot(x, y)
    angle = math.atan2(y, x)
    if weapon == 'mp40':
        lengths = (0.77, 0.62, 0.71, 0.51, 0.72)
        directions = (0.22, 1.44, 2.68, 3.84, 5.16)
        core = gaussian(math.hypot(x / 1.12, y), 0.090)
        fringe = gaussian(radius, 0.215) * 0.19
    else:
        lengths = (0.59, 0.42, 0.51)
        directions = (0.42, 2.50, 4.56)
        core = gaussian(math.hypot(x, y / 1.22), 0.095)
        fringe = gaussian(radius, 0.180) * 0.21

    fingers = 0.0
    for direction, length in zip(directions, lengths):
        along = radius * math.cos(angle - direction)
        across = radius * math.sin(angle - direction)
        if along > 0.0:
            taper = max(1.0 - along / length, 0.0)
            taper = min(taper * 2.4, 1.0)
            root = min(1.0, along / 0.19)
            fingers += 0.75 * root * taper**1.2 * gaussian(across, 0.028 + 0.045 * taper)

    edge = max(0.0, min(1.0, (0.88 - radius) / 0.22))
    flicker = 0.93 + 0.04 * math.sin(17.0 * x + 10.0 * y) * math.cos(21.0 * y - 5.0 * x)
    warm = (fingers + fringe) * flicker
    return tuple(round(255 * min(1.0, max(0.0, edge * (core * near + warm * far))))
                 for near, far in ((1.11, 0.99), (0.92, 0.53), (0.69, 0.145)))


def tga(weapon):
    size = 128
    image = bytearray(struct.pack('<3B2HB4H2B', 0, 0, 2, 0, 0, 0, 0, 0, size, size, 24, 0x20))
    for row in range(size):
        y = (row + 0.5) * 2.0 / size - 1.0
        for column in range(size):
            x = (column + 0.5) * 2.0 / size - 1.0
            image.extend(reversed(flash_rgb(weapon, x, y)))
    return bytes(image)


def write_assets(path):
    shader = '\n'.join(
        f'{FOLDER}/{weapon}\n'
        '{\n'
        '    cull disable\n'
        '    nofog\n'
        '    sort additive\n'
        '    nopicmip\n'
        '    {\n'
        f'        clampmap {FOLDER}/{weapon}_core.tga\n'
        '        blendfunc GL_ONE GL_ONE\n'
        '        rgbGen entity\n'
        '    }\n'
        '}\n'
        for weapon in WEAPONS
    ).encode()
    assets = {f'{FOLDER}/{weapon}_core.tga': tga(weapon) for weapon in WEAPONS}
    assets['scripts/dw_muzzle_flash_v1.shader'] = shader
    with ZipFile(path, 'w') as out:
        for name, data in sorted(assets.items()):
            entry = ZipInfo(name, (2026, 12, 15, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            out.writestr(entry, data)
    with ZipFile(path) as check:
        assert set(check.namelist()) == set(assets)
        assert check.read(f'{FOLDER}/mp40_core.tga') != check.read(f'{FOLDER}/luger_core.tga')
        assert check.testzip() is None


if __name__ == '__main__':
    write_assets(Path(sys.argv[1]))
