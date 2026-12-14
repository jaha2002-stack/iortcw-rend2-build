"""Run the untouched native Rend2 client on headless Mesa with local assets."""
import argparse
import csv
import json
import os
import re
import selectors
import struct
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

CVARS = (
    "r_renderer", "r_pbr", "r_normalMapping", "r_specularMapping", "r_deluxeMapping",
    "r_parallaxMapping", "r_parallaxMapShadows", "r_genNormalMaps", "r_glossType",
    "r_materialAwareFallback", "r_materialFallbackClassMask", "r_materialAwareReflections",
    "r_materialReflectionClassMask", "r_cubeMapping", "r_dwMaterialFidelity", "r_dwTextureFidelity",
    "r_externalGLSL", "r_hdr", "r_bloom", "r_postProcess", "r_ssgi", "r_ext_framebuffer_multisample",
    "r_volumetricSunMode", "r_volumetricLocalMode", "r_dwNorwayRailingFogFix", "r_dwSunVolTransitionAA",
    "r_dwPointDirectCapture", "r_dwWorldDirectCapture",
)
PROBE = "textures/amf_v0/checker"
VERTEX_PROBE = "textures/amf_v0/vertex_lit"


def make_probe():
    surfaces = bytearray()
    for index, shader in enumerate((PROBE, VERTEX_PROBE)):
        name = f"probe{index}".encode()
        surfaces += struct.pack("<4s64s10i", b"IDP3", name, 0, 1, 1, 3, 1, 108, 120, 188, 212, 236)
        surfaces += struct.pack("<3i64si6f", 0, 1, 2, shader.encode(), 0, 0, 0, 1, 0, 0, 1)
        surfaces += struct.pack("<12h", 0, 0, 0, 0, 128, 0, 0, 0, 0, 128, 0, 0)
    header = struct.pack("<4si64s9i", b"IDP3", 15, b"amf fixture", 0, 1, 0, 2, 0, 108, 164, 164, 164 + len(surfaces))
    return header + struct.pack("<10f16s", 0, 0, 0, 2, 2, 0, 1, 1, 0, 2, b"probe") + surfaces


def tga(rgba):
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, 8, 8, 32, 40)
    r, g, b, a = rgba
    return header + bytes((b, g, r, a)) * 64


def make_fixture(build, assets, home, synthetic):
    fixture = home / "base" / "dwtest"
    fixture.mkdir(parents=True, exist_ok=True)
    for asset in assets.iterdir():
        if asset.suffix.lower() in {".exe", ".dll", ".pk3"} or asset.name in {"save", "wolfconfig.cfg"}:
            continue
        link = fixture / asset.name
        if not link.exists():
            link.symlink_to(asset)
    for library in (build / "main").glob("*.so"):
        link = fixture / library.name
        if not link.exists():
            link.symlink_to(library)
    profile = home / "profile" / "dwtest"
    profile.mkdir(parents=True, exist_ok=True)
    # One local probe keeps software-renderer startup practical. The map stays byte-identical.
    environment = profile / "cubemaps" / "escape1"
    environment.mkdir(parents=True, exist_ok=True)
    (environment / "env.json").write_text(json.dumps({"Cubemaps": [{"Name": "", "Position": [-942, 507, -304], "Radius": 768}]}))
    if synthetic:
        with ZipFile(profile / "amf_audit_synthetic.pk3", "w") as pack:
            pack.writestr("models/amf_v0/probe.md3", make_probe())
            pack.writestr("scripts/amf_audit.shader",
                          f"{VERTEX_PROBE}\n{{\n{{\nmap {PROBE}.tga\nrgbGen vertexLit\n}}\n}}\n")
            for suffix, rgba in (("", (95, 80, 70, 255)), ("_n", (128, 128, 255, 255)),
                                 ("_nh", (128, 128, 255, 128)), ("_s", (20, 20, 20, 120)),
                                 ("_orm", (255, 95, 150, 255))):
                pack.writestr(PROBE + suffix + ".tga", tga(rgba))
    return fixture, profile


def run_game(build, fixture, profile, log, mode, synthetic):
    settings = {
        "ttycon": 0, "com_basegame": "dwtest", "fs_basepath": str(fixture.parent),
        "fs_homepath": str(profile.parent), "com_recommendedSet": 1, "com_introplayed": 1,
        "vm_ui": 0, "vm_game": 0, "vm_cgame": 0, "r_fullscreen": 0, "r_mode": 3,
        "r_externalGLSL": 0, "r_pbr": mode, "r_parallaxMapping": 2 if synthetic else 0,
        "r_cubemapSize": 32, "r_shadowMapSize": 256, "r_ext_framebuffer_multisample": 4,
        "r_volumetricSunMode": 1, "r_volumetricLocalMode": 5,
        "r_dwWorldDirectCapture": 1, "r_dwPointDirectCapture": 1, "s_initsound": 0,
    }
    cvars = [value for key, setting in settings.items() for value in ("+set", key, str(setting))]
    env = dict(os.environ, SDL_VIDEODRIVER="offscreen", SDL_AUDIODRIVER="dummy", LIBGL_ALWAYS_SOFTWARE="1")
    started = sent = False
    recent = b""
    with log.open("wb") as handle, selectors.DefaultSelector() as selector, subprocess.Popen(
        [str(build / "iowolfsp.x86_64"), *cvars], cwd=build, env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    ) as game:
        selector.register(game.stdout, selectors.EVENT_READ)
        end = time.monotonic() + 190
        try:
            while time.monotonic() < end:
                if not selector.select(0.25):
                    continue
                data = os.read(game.stdout.fileno(), 65536)
                if not data:
                    break
                handle.write(data)
                handle.flush()
                recent = (recent + data)[-131072:]
                if not started and b"DarkWolf UI v4.4.2" in recent:
                    game.stdin.write(b"devmap escape1\n")
                    game.stdin.flush()
                    started = True
                if started and not sent and b"CL_InitCGame:" in recent:
                    game.stdin.write(b"exec amf_smoke.cfg\n")
                    game.stdin.flush()
                    sent = True
            else:
                raise TimeoutError(log.name)
            if not started or not sent or b"AMF_BASELINE_DONE" not in recent or game.wait(timeout=5):
                raise RuntimeError(f"Engine run failed: {log.name}")
        finally:
            if game.poll() is None:
                game.kill()
                game.wait()
    print(log.name, "completed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("main", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--pbr", type=int, choices=range(4), default=0)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    args.build = args.build.resolve()
    args.output = args.output.resolve()
    name = f"pbr{args.pbr}" + ("-synthetic" if args.synthetic else "")
    with args.inventory.open() as data:
        shaders = sorted({row["bsp_shader"] for row in csv.DictReader(data, delimiter="\t") if row["map"] == "escape1"})
    if args.synthetic:
        shaders = [PROBE, VERTEX_PROBE]
    cfg = ["wait 2", "gfxinfo", *CVARS]
    if args.synthetic:
        cfg += ["testmodel models/amf_v0/probe.md3", "wait 2"]
    for shader in shaders:
        if re.fullmatch(r"[a-z0-9_./@+\\-]{1,63}", shader):
            cfg += [f"echo AMF_MATERIAL {shader}", f'r_pbrMaterialAudit "{shader}"']
    cfg += ["echo AMF_BASELINE_DONE", "quit"]
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f"{name}-", dir=args.output) as directory:
        fixture, profile = make_fixture(args.build, args.main.resolve(), Path(directory), args.synthetic)
        (profile / "amf_smoke.cfg").write_text("\n".join(cfg) + "\n")
        run_game(args.build, fixture, profile, args.output / (name + ".log"), args.pbr, args.synthetic)


if __name__ == "__main__":
    main()
