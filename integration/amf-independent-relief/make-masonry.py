"""Author a periodic normal/height sidecar from traced mortar joints.

The paths are laid out in a 760-unit drawing grid. The output contains geometry
channels only. It does not read, embed, or reproduce the original diffuse image.
"""
from pathlib import Path
from struct import pack
from sys import argv
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

import numpy as np

SIZE = 1024
GRID = 760
SCALE = SIZE / GRID
ROOT = 'textures/cathedrale_wall/cathedrale_c06dm_amf_v3a1_nh.tga'
HORIZONTAL = (
    ((0, 1), (91, 3), (202, 4), (331, 2), (500, 1), (665, 0), (760, 1)),
    ((0, 77), (89, 77), (161, 76), (250, 78), (306, 81), (403, 80), (476, 80), (575, 81), (669, 80), (760, 77)),
    ((0, 153), (50, 152), (103, 149), (183, 147), (248, 146), (281, 153), (326, 150), (386, 148), (448, 143), (514, 150), (585, 148), (665, 144), (719, 150), (760, 153)),
    ((0, 230), (74, 230), (142, 233), (206, 228), (286, 231), (358, 230), (407, 233), (473, 233), (539, 232), (617, 231), (690, 230), (760, 230)),
    ((0, 292), (74, 285), (150, 288), (213, 289), (285, 294), (352, 295), (425, 287), (500, 295), (574, 295), (659, 294), (729, 291), (760, 292)),
    ((0, 361), (73, 362), (158, 362), (230, 360), (300, 361), (374, 361), (453, 363), (519, 362), (590, 360), (667, 361), (760, 361)),
    ((0, 489), (84, 487), (150, 485), (223, 484), (270, 485), (340, 480), (400, 481), (475, 482), (540, 482), (612, 480), (680, 482), (760, 489)),
    ((0, 539), (67, 536), (143, 537), (223, 535), (296, 536), (363, 537), (438, 537), (516, 538), (590, 538), (654, 537), (725, 536), (760, 539)),
    ((0, 636), (74, 636), (135, 632), (211, 633), (289, 632), (363, 633), (425, 634), (500, 635), (592, 636), (649, 638), (724, 636), (760, 636)),
    ((0, 718), (65, 718), (128, 714), (204, 712), (277, 712), (345, 712), (420, 714), (489, 715), (561, 716), (624, 714), (698, 715), (760, 718)),
)
VERTICAL = (
    ((164, 20), (163, 43), (176, 78)), ((446, 20), (447, 45), (454, 75)), ((569, 1), (567, 26), (566, 78)), ((604, 2), (603, 45), (598, 77)),
    ((293, 82), (296, 110), (288, 149)), ((474, 80), (476, 114), (472, 143)), ((612, 81), (619, 109), (620, 146)),
    ((207, 147), (219, 184), (223, 226)), ((405, 147), (402, 182), (405, 233)), ((596, 151), (595, 184), (600, 231)),
    ((193, 232), (188, 262), (189, 288)), ((360, 231), (357, 264), (362, 293)), ((446, 232), (453, 258), (450, 288)), ((694, 231), (699, 261), (704, 292)),
    ((81, 288), (82, 322), (81, 362)), ((227, 289), (231, 319), (231, 359)), ((334, 295), (335, 324), (335, 361)), ((492, 295), (494, 328), (497, 363)), ((601, 293), (596, 326), (598, 360)),
    ((154, 361), (152, 403), (154, 484)), ((265, 362), (256, 411), (258, 484)), ((402, 362), (407, 417), (405, 480)), ((522, 362), (520, 418), (521, 481)), ((647, 361), (644, 426), (647, 481)),
    ((304, 482), (303, 512), (304, 536)), ((480, 482), (484, 506), (483, 537)), ((590, 482), (594, 511), (592, 539)),
    ((86, 537), (86, 585), (84, 636)), ((400, 538), (398, 583), (397, 634)), ((523, 538), (522, 595), (525, 635)), ((640, 538), (638, 588), (641, 638)), ((722, 536), (721, 585), (725, 636)),
    ((141, 633), (140, 670), (133, 714)), ((314, 633), (316, 670), (310, 712)), ((502, 635), (500, 674), (502, 716)), ((604, 636), (599, 673), (599, 715)), ((690, 637), (691, 675), (696, 715)),
    ((92, 717), (90, 748), (92, 761)), ((330, 713), (329, 743), (332, 760)), ((565, 716), (565, 744), (568, 761)), ((680, 715), (677, 741), (675, 761)),
)


def distances(paths, radius):
    field = np.full((SIZE, SIZE), radius * radius, dtype=np.float32)
    for path in paths:
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            dx, dy = (x1-x0)*SCALE, (y1-y0)*SCALE
            length = dx*dx + dy*dy
            assert length > 0
            for shift_x in (-SIZE, 0, SIZE):
                for shift_y in (-SIZE, 0, SIZE):
                    x, y = x0*SCALE+shift_x, y0*SCALE+shift_y
                    left = max(0, int(np.floor(min(x, x+dx)-radius)))
                    right = min(SIZE, int(np.ceil(max(x, x+dx)+radius)))
                    top = max(0, int(np.floor(min(y, y+dy)-radius)))
                    bottom = min(SIZE, int(np.ceil(max(y, y+dy)+radius)))
                    if left >= right or top >= bottom:
                        continue
                    py, px = np.ogrid[top:bottom, left:right]
                    px = px-x+.5
                    py = py-y+.5
                    along = np.clip((px*dx+py*dy)/length, 0, 1)
                    distance = (px-dx*along)**2 + (py-dy*along)**2
                    patch = field[top:bottom, left:right]
                    np.minimum(patch, distance, out=patch)
    return np.sqrt(field)


def tga():
    dist = distances((*HORIZONTAL, *VERTICAL), radius=21)
    bevel = np.clip((dist - 1.2)/16.8, 0, 1)
    bevel *= bevel * (3 - 2*bevel)
    height = 0.69 + bevel * 0.31
    dx = (np.roll(height, -1, axis=1)-np.roll(height, 1, axis=1))*3
    dy = (np.roll(height, -1, axis=0)-np.roll(height, 1, axis=0))*3
    length = np.sqrt(1 + dx*dx + dy*dy)
    rgba = np.stack((.5 + .5/length, .5 - .5*dy/length, .5 - .5*dx/length, height), axis=2)
    assert .68 < np.min(height) < .70 and np.max(height) == 1
    pixels = np.rint(rgba*255).astype(np.uint8)
    alpha = pixels[:, :, 3].astype(np.int16)
    assert (alpha.min(), alpha.max()) == (176, 255)
    for axis in (0, 1):
        assert np.max(np.abs(alpha - np.roll(alpha, 1, axis=axis))) <= 8
    header = pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 32, 40)
    return header + pixels.tobytes()


if __name__ == '__main__':
    with ZipFile(Path(argv[1]), 'w', ZIP_DEFLATED) as package:
        entry = ZipInfo(ROOT, (2026, 12, 14, 0, 0, 0))
        entry.compress_type = ZIP_DEFLATED
        package.writestr(entry, tga())
