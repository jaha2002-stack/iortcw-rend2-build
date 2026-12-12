"""Make a reversible material addon for seven inspected atlases."""
import argparse
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageDraw


def orm(roughness, metal=0):
    return 255, round(255 * roughness), round(255 * metal)


def legacy_specular(roughness, metal):
    if metal:
        reflectance = 0.092 + 0.34 * metal
    else:
        reflectance = 0.026 if roughness >= 0.8 else 0.04
    strength = round(255 * reflectance)
    # The stock r_glossType 1 reads alpha as smoothness in r_pbr 0.
    return strength, strength, strength, round(255 * (1 - roughness))


def make_map(size, roughness, metal, areas, mode, encode):
    image = Image.new(mode, (size, size), encode(roughness, metal))
    draw = ImageDraw.Draw(image)
    for polygon, surface_roughness, surface_metal in areas:
        draw.polygon(polygon, fill=encode(surface_roughness, surface_metal))
    buffer = io.BytesIO()
    image.save(buffer, format='TGA')
    return buffer.getvalue()


def box(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


materials = {
    'weapons2/mp40/gun11': (256, 0.44, 0.12, [
        ([(150, 189), (255, 153), (255, 255), (150, 255)], 0.72, 0),
    ]),
    'players/infantryss/acc/i_helmut': (256, 0.48, 0.16, [
        (box(0, 162, 255, 255), 0.76, 0),
        (box(12, 75, 41, 102), 0.59, 0),
        (box(171, 72, 197, 104), 0.59, 0),
    ]),
    'powerups/armor/armor_head1': (128, 0.45, 0.14, [
        (box(0, 78, 127, 127), 0.78, 0),
    ]),
    'players/infantryss/i_body1': (512, 0.84, 0, [
        (box(2, 225, 335, 252), 0.62, 0),
        (box(207, 228, 236, 248), 0.44, 0.24),
        (box(18, 230, 40, 248), 0.48, 0.18),
        (box(20, 375, 214, 511), 0.61, 0),
    ]),
    'weapons2/mp40/hand16': (128, 0.64, 0, [
        (box(0, 80, 127, 127), 0.77, 0),
    ]),
    'players/warrior/armor1': (512, 0.57, 0.20, [
        (box(329, 130, 374, 235), 0.72, 0),
        (box(431, 194, 461, 303), 0.72, 0),
    ]),
    'powerups/armor/armor_body': (512, 0.86, 0, []),
}

parser = argparse.ArgumentParser()
parser.add_argument('destination', type=Path)
parser.add_argument('--legacy', action='store_true', help='write RGB specular and alpha smoothness for r_pbr 0')
args = parser.parse_args()
destination = args.destination
suffix, mode, encode = ('s', 'RGBA', legacy_specular) if args.legacy else ('orm', 'RGB', orm)
with ZipFile(destination, 'x', ZIP_DEFLATED, compresslevel=9) as package:
    for material, settings in sorted(materials.items()):
        member = ZipInfo(f'models/{material}_{suffix}.tga', date_time=(2026, 12, 12, 0, 0, 0))
        member.compress_type = ZIP_DEFLATED
        member.external_attr = 0o100644 << 16
        package.writestr(member, make_map(*settings, mode, encode))

with ZipFile(destination) as package:
    assert package.testzip() is None and len(package.namelist()) == len(materials)
    for material, (size, _, _, _) in materials.items():
        image = Image.open(io.BytesIO(package.read(f'models/{material}_{suffix}.tga')))
        assert image.mode == mode and image.size == (size, size)
        if args.legacy:
            red, green, blue, smoothness = image.getextrema()
            assert red == green == blue and 0 < red[0] <= red[1] <= 51
            assert 0 < smoothness[0] <= smoothness[1] <= 153
        else:
            assert image.getextrema()[0] == (255, 255)
print(f'{len(materials)} verified _{suffix} maps in {destination.name}')
