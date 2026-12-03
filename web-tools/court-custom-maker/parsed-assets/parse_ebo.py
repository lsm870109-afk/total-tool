#!/usr/bin/env python3
"""Read-only NBA Live 06 EBO v0x11 geometry inventory and position extractor.

This parser intentionally does not guess the meaning of the 8-byte and 4-byte
vertex streams or the primitive topology. It extracts XYZ positions and keeps
uint16 index sequences as index data, not as assumed triangles.
"""
import argparse
import csv
import hashlib
import json
import os
import struct
import sys


def u16(data, off):
    return struct.unpack_from("<H", data, off)[0]


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def parse(path):
    data = open(path, "rb").read()
    if len(data) < 0x60 or data[:4] != b"EBO\0":
        raise ValueError("Not a supported EBO file (missing EBO header)")
    version = u32(data, 4)
    declared = u32(data, 8)
    if declared > len(data) or len(data) - declared > 16:
        raise ValueError("Declared EBO size does not match file length")

    chunks_off = u32(data, 16)
    usd_off = u32(data, 20)
    strings_off = u32(data, 32)
    chunk_count = u16(data, 36)
    usd_count = u16(data, 38)
    string_count = u16(data, 44)

    # String table: offsets are relative to strings_off.
    pos = strings_off + 4
    rel_strings = {}
    strings = []
    for _ in range(string_count):
        if pos >= len(data):
            raise ValueError("String table exceeds file")
        end = data.find(b"\0", pos)
        if end < 0:
            raise ValueError("Unterminated string in EBO string table")
        value = data[pos:end].decode("latin1")
        rel_strings[pos - strings_off] = value
        strings.append(value)
        pos += (end - pos + 1)
        if (pos - strings_off) & 1:
            pos += 1

    usd = []
    for i in range(usd_count):
        rel = u32(data, usd_off + i * 4)
        usd.append(rel_strings.get(rel, ""))

    chunks = []
    cur = chunks_off
    for ci in range(chunk_count):
        if cur + 20 > len(data):
            raise ValueError("Chunk header exceeds file")
        toc_count = u16(data, cur + 2)
        toc_rel = u32(data, cur + 4)
        chunk_type = u32(data, cur + 8)
        chunk_size = u32(data, cur + 16)
        if chunk_size < 0x14 or cur + chunk_size > len(data):
            raise ValueError("Invalid chunk size at chunk %d" % ci)
        toc = []
        for ti in range(toc_count):
            entry = cur + toc_rel + ti * 16
            if entry + 16 > cur + chunk_size:
                raise ValueError("TOC entry exceeds chunk")
            type_id = u16(data, entry + 2)
            count = u32(data, entry + 4)
            relative = struct.unpack_from("<i", data, entry + 12)[0]
            target = entry + relative
            if target < 0 or target > len(data):
                raise ValueError("TOC target outside file")
            toc.append({
                "type": usd[type_id] if type_id < len(usd) else "",
                "count": count,
                "off": target
            })
        chunks.append({
            "index": ci, "type": chunk_type, "off": cur,
            "size": chunk_size, "toc": toc
        })
        cur += chunk_size

    meshes = []
    for geom in chunks:
        name_entry = next((t for t in geom["toc"] if t["type"] == "AssetName"), None)
        if name_entry is None:
            continue
        if geom["index"] + 2 >= len(chunks):
            raise ValueError("Missing vertex-buffer chunk after geometry chunk")
        name_rel = u32(data, name_entry["off"])
        name = rel_strings.get(name_rel, "unknown")
        material_entry = next((t for t in geom["toc"] if t["type"] == "Material"), None)
        bbox_entry = next((t for t in geom["toc"] if t["type"] == "i8" and t["count"] == 40), None)
        if material_entry is None or bbox_entry is None:
            raise ValueError("Missing material or bounding record at chunk %d" % geom["index"])
        material_index = u32(data, material_entry["off"])
        bounds = list(struct.unpack_from("<6f", data, bbox_entry["off"]))

        vb_chunk = chunks[geom["index"] + 2]
        streams = []
        index_data = None
        toc = vb_chunk["toc"]
        for i, entry in enumerate(toc[:-1]):
            if entry["type"] == "PCVertexBuffer":
                streams.append(toc[i + 1])
            elif entry["type"] == "PCIndexBuffer":
                index_data = toc[i + 1]
        if len(streams) != 3 or index_data is None:
            raise ValueError("Unexpected buffer layout at geometry chunk %d" % geom["index"])

        pos_bytes = streams[0]["count"]
        if pos_bytes % 12:
            raise ValueError("Position stream is not a multiple of 12 bytes")
        vertex_count = pos_bytes // 12
        if streams[1]["count"] % vertex_count or streams[2]["count"] % vertex_count:
            raise ValueError("Attribute stream sizes do not match vertex count")
        if index_data["count"] % 2:
            raise ValueError("Index stream is not a multiple of uint16")
        index_count = index_data["count"] // 2
        positions = list(struct.iter_unpack("<3f", data[streams[0]["off"]:streams[0]["off"] + pos_bytes]))
        indices = list(struct.unpack_from("<%dH" % index_count, data, index_data["off"])) if index_count else []
        max_index = max(indices) if indices else -1
        if max_index >= vertex_count:
            raise ValueError("Index value exceeds vertex count at chunk %d" % geom["index"])

        meshes.append({
            "chunk": geom["index"],
            "name": name,
            "material_index": material_index,
            "vertex_count": vertex_count,
            "index_count": index_count,
            "max_index": max_index,
            "index_in_range": max_index < vertex_count,
            "bounds_min": bounds[:3],
            "bounds_max": bounds[3:],
            "streams": [
                {"slot": slot, "byte_count": s["count"],
                 "bytes_per_vertex": s["count"] // vertex_count,
                 "offset": s["off"]}
                for slot, s in enumerate(streams)
            ],
            "index_offset": index_data["off"],
            "_positions": positions,
            "_indices": indices
        })

    report = {
        "source_file": os.path.basename(path),
        "file_size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "magic": "EBO\\0",
        "version": version,
        "declared_size": declared,
        "chunk_count": chunk_count,
        "string_count": string_count,
        "chunk_type_counts": {
            str(k): v for k, v in __import__("collections").Counter(c["type"] for c in chunks).items()
        },
        "mesh_count": len(meshes),
        "total_vertices": sum(m["vertex_count"] for m in meshes),
        "total_index_entries": sum(m["index_count"] for m in meshes),
        "all_indices_in_vertex_range": all(m["index_in_range"] for m in meshes),
        "stream_semantics": {
            "slot_0": "Float3 XYZ position (confirmed)",
            "slot_1": "8 bytes per vertex; opaque pending format verification",
            "slot_2": "4 bytes per vertex; opaque pending format verification",
            "indices": "uint16 sequence; primitive topology not yet confirmed"
        },
        "meshes": []
    }
    csv_rows = []
    vertex_rows = []
    index_rows = []
    for m in meshes:
        public = {k: v for k, v in m.items() if not k.startswith("_")}
        report["meshes"].append(public)
        csv_rows.append({
            "chunk": m["chunk"], "name": m["name"],
            "material_index": m["material_index"],
            "vertices": m["vertex_count"], "index_entries": m["index_count"],
            "max_index": m["max_index"], "index_in_range": m["index_in_range"],
            "bounds_min": " ".join(map(str, m["bounds_min"])),
            "bounds_max": " ".join(map(str, m["bounds_max"])),
            "stream0_bytes": m["streams"][0]["byte_count"],
            "stream1_bytes": m["streams"][1]["byte_count"],
            "stream2_bytes": m["streams"][2]["byte_count"],
            "index_offset": m["index_offset"]
        })
        vertex_rows.extend({
            "mesh_chunk": m["chunk"], "vertex": i,
            "x": p[0], "y": p[1], "z": p[2]
        } for i, p in enumerate(m["_positions"]))
        index_rows.extend({
            "mesh_chunk": m["chunk"], "sequence_index": i, "vertex_index": value
        } for i, value in enumerate(m["_indices"]))

    return report, csv_rows, vertex_rows, index_rows


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ebo")
    ap.add_argument("--out", default=None, help="JSON report path")
    ap.add_argument("--csv", default=None, help="Per-mesh CSV path")
    ap.add_argument("--export-vertices", default=None, help="Optional XYZ vertex CSV")
    ap.add_argument("--export-indices", default=None, help="Optional raw uint16 index CSV")
    args = ap.parse_args()

    report, mesh_rows, vertex_rows, index_rows = parse(args.ebo)
    out = args.out or os.path.splitext(args.ebo)[0] + ".report.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    if args.csv:
        write_csv(args.csv, mesh_rows)
    if args.export_vertices:
        write_csv(args.export_vertices, vertex_rows)
    if args.export_indices:
        write_csv(args.export_indices, index_rows)
    print("Parsed %s: %d meshes, %d vertices, %d index entries" % (
        report["source_file"], report["mesh_count"],
        report["total_vertices"], report["total_index_entries"]))
    print("Report: " + out)


if __name__ == "__main__":
    main()
