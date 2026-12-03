# NBA Live 06 Court Custom Maker — Parsed EBO Assets

This folder is the working archive for EBO assets parsed for the Court Custom Maker.

## Initial files analyzed

| Source | Size | EBO version | Mesh entries | Position vertices | 16-bit index entries |
|---|---:|---:|---:|---:|---:|
| `crowd3d__lodB.ebo` | 471,232 B | 0x11 | 78 | 14,656 | 32,079 |
| `security3d.ebo` | 120,004 B | 0x11 | 12 | 3,868 | 9,110 |

All extracted index values are within the corresponding mesh's position-vertex range.

## Confirmed structure

- EBO magic: `EBO\0`; version field: `0x11`.
- The files contain repeating geometry / auxiliary / vertex-buffer chunk groups.
- Geometry records expose an `AssetName`, a material index, and a 40-byte bounding record.
- Each mesh buffer group has three vertex attribute streams with **12, 8, and 4 bytes per vertex**.
- Stream 0 is confirmed as three little-endian 32-bit floats (XYZ position).
- The other two streams are retained as opaque bytes until their exact semantics and formats are verified.
- Index data is retained as little-endian uint16 values. The primitive topology is not yet confirmed, so these are not yet emitted as triangle faces in OBJ.

## Important limits

This is a structural/geometry-data parse, not a complete game-ready EBO rebuild. No original EBO bytes are modified. Material/texture references, the 8-byte and 4-byte vertex streams, and primitive topology still need dedicated verification before OBJ/3D preview and EBO repacking can be called complete.

## Re-run the parser

Use Python 3:

```bash
python parse_ebo.py crowd3d__lodB.ebo --out crowd3d__lodB.report.json --csv crowd3d__lodB.meshes.csv
python parse_ebo.py security3d.ebo --out security3d.report.json --csv security3d.meshes.csv
```

Optional extraction of decoded XYZ positions and raw uint16 index sequences:

```bash
python parse_ebo.py crowd3d__lodB.ebo --out crowd3d__lodB.report.json --csv crowd3d__lodB.meshes.csv --export-vertices crowd3d_vertices.csv --export-indices crowd3d_indices.csv
```

The original EBO files are not duplicated in this repository folder; keep them as source assets and use their SHA-256 values to identify exact versions.
