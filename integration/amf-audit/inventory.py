"""Inventory RTCW 47 BSP references and existing Rend2 material audit output.

The BSP rows describe references on disk. The optional renderer rows describe
registered stages selected by name. Neither table counts draw calls.
"""
import argparse
import csv
import json
import re
import struct
from collections import Counter
from hashlib import sha256
from pathlib import Path

IMAGE_EXTENSIONS = {".tga", ".png", ".jpg", ".jpeg", ".dds", ".bmp", ".pcx"}
SURFACE_TYPES = ["BAD", "PLANAR", "PATCH", "TRIANGLE_SOUP", "FLARE"]
SHADER_ENTRY = struct.Struct("<64sII")
MODEL_ENTRY = struct.Struct("<6f4i")
SURFACE_ENTRY = struct.Struct("<12i12f2i")


def unpack_lump(data, index, entry):
    offset, length = struct.unpack_from("<II", data, 8 + 8 * index)
    if offset + length > len(data) or length % entry.size:
        raise ValueError(f"Invalid BSP lump {index}")
    return list(entry.iter_unpack(data[offset:offset + length]))


def scan_bsp(path):
    data = path.read_bytes()
    if data[:8] != b"IBSP" + struct.pack("<I", 47):
        raise ValueError(f"Unsupported BSP format: {path.name}")
    shaders = unpack_lump(data, 1, SHADER_ENTRY)
    models = unpack_lump(data, 7, MODEL_ENTRY)
    surfaces = unpack_lump(data, 13, SURFACE_ENTRY)
    first, count = models[0][6:8]
    if first < 0 or count < 0 or first + count > len(surfaces):
        raise ValueError("Invalid model 0 range")
    groups = Counter()
    lightmaps = {s[7] for s in surfaces if s[7] >= 0}
    lightmap_offset, length = struct.unpack_from("<II", data, 8 + 8 * 14)
    if lightmap_offset + length > len(data) or length % (128 * 128 * 3):
        raise ValueError("Invalid lightmap lump")
    raw_lightmaps = length // (128 * 128 * 3)
    # Match the inference in R_LoadLightmaps, including the odd-index veto.
    deluxe = raw_lightmaps > 1 and not any(index & 1 for index in lightmaps)
    for index, surface in enumerate(surfaces):
        shader, fog, kind = surface[:3]
        if not 0 <= shader < len(shaders) or not 0 <= kind < len(SURFACE_TYPES):
            raise ValueError(f"Invalid shader or type at surface {index}")
        name, flags, contents = shaders[shader]
        name = name.split(b"\0", 1)[0].decode("latin-1").lower()
        scope = "world_model_0" if first <= index < first + count else "inline_model"
        groups[name, flags, contents, scope, SURFACE_TYPES[kind], fog >= 0, surface[7] >= 0] += 1
    stats = {
        "map": path.stem,
        "sha256": sha256(data).hexdigest(),
        "shader_lump_entries": len(shaders),
        "referenced_shader_names": len({key[0] for key in groups}),
        "bsp_surfaces": len(surfaces),
        "world_model_0_surfaces": count,
        "inline_surfaces": len(surfaces) - count,
        "raw_lightmap_images": raw_lightmaps,
        "referenced_odd_lightmap_indices": sum(index & 1 for index in lightmaps),
        "world_deluxe_inferred": deluxe,
    }
    rows = [(path.stem, name, f"0x{flags:08x}", f"0x{contents:08x}", scope,
             kind, int(fog), int(lightmap), uses)
            for (name, flags, contents, scope, kind, fog, lightmap), uses in sorted(groups.items())]
    return stats, rows


def scan_audit(path):
    current = None
    summary = None
    for line in path.read_text(errors="replace").splitlines():
        if line.startswith("AMF_MATERIAL "):
            current = line.split()[1]
        if current is None or not line.startswith("[DW_PBR_AUDIT]"):
            continue
        fields = dict(re.findall(r"(\w+)=([^ ]+)", line))
        if "status" in fields:
            summary = fields
            if fields["status"] != "FOUND":
                yield {"query": current, **fields}
        if "stage" in fields and summary and summary.get("status") == "FOUND":
            yield {"query": current, **summary, **fields}


def write_tsv(path, fields, records):
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("main", type=Path, help="Read-only loose RTCW Main assets")
    parser.add_argument("output", type=Path)
    parser.add_argument("--log", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    map_stats = []
    map_rows = []
    image_counts = Counter()
    for bsp in sorted((args.main / "maps").glob("*.bsp")):
        stats, rows = scan_bsp(bsp)
        map_stats.append(stats)
        map_rows.extend(rows)
    for folder in ("textures", "models"):
        for item in (args.main / folder).rglob("*"):
            if item.is_file() and item.suffix.lower() in IMAGE_EXTENSIONS:
                for suffix in ("_nh", "_n", "_s", "_orm"):
                    if item.stem.lower().endswith(suffix):
                        image_counts[f"{folder}/{suffix}"] += 1
    stats = {"maps": map_stats, "loose_image_suffixes": dict(sorted(image_counts.items())),
             "loose_shader_scripts": len(list((args.main / "scripts").glob("*.shader"))),
             "pk3_inputs": sorted(p.name for p in args.main.glob("*.pk3")),
             "coverage_type": "BSP references and registered stages, not draw coverage"}
    (args.output / "AMF_INVENTORY_SUMMARY.json").write_text(json.dumps(stats, indent=2) + "\n")
    write_tsv(args.output / "AMF_MATERIAL_INVENTORY.tsv",
              ["map", "bsp_shader", "surface_flags", "contents", "scope", "type", "fog_lump", "lightmap_ordinal", "surface_refs"],
              map_rows)
    fields = ["query", "status", "shader", "explicit", "lightmapIndex", "passes", "r_pbr", "r_parallaxMapping",
              "stage", "lightall", "glslIndex", "diffuse", "normal", "normalType", "heightAlpha", "orm", "packedORM",
              "lightmap", "parallax", "parallaxDepth", "pomV32"]
    for log in args.log:
        write_tsv(args.output / f"AMF_REGISTERED_{log.stem}.tsv", fields,
                  ([row.get(field, "") for field in fields] for row in scan_audit(log)))
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
