"""Roll-on jig for Zebra 1.5 x 0.75 in labels on 3 mL vials (hand-fed, no peeler).

How it works
------------
1. Peel: drape the printed strip label-side up over the knife edge on the
   left, pull the backing down and back under the blade. The label lifts off.
2. Seat the vial on the ramp. It rolls down into the V corner and its bottom
   rests against the stop plate, which sets the label height on the vial.
3. Drop the label in the channel sticky side UP. It slides down the 20 degree
   ramp until its front edge touches the vial and sticks.
4. Roll the top of the vial toward the ramp with your thumb, pressing down.
   The vial turns in place and winds the label on (about 3/4 of a turn).

Geometry is built with manifold3d (pip install manifold3d numpy) so it runs
without OCCT. Coordinates: X right, Y up (as the jig sits on the bench), Z is
the vial axis. Z = 0 is the outside of the vial stop plate, which is also the
face that goes on the print bed, so the exported files are already in print
orientation.

Run from the repo root:  python zebra_jig/roll_jig.py
"""

from __future__ import annotations

import json
import math
import struct
import zipfile
from pathlib import Path

import numpy as np
from manifold3d import CrossSection, Manifold

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "models" / "zebra_jig"

# ---------------------------------------------------------------------------
# Parameters (mm). Change these, re-run, re-print.
# ---------------------------------------------------------------------------
P = {
    # Vial: assumed common 3 mL serum vial, 16 mm body. Measure yours.
    "vial_diameter": 16.0,
    # Zebra roll in use: 1.5 x 0.75 in. 1.5 in runs across the roll.
    # On the vial the 1.5 in side wraps around and 0.75 in runs along the axis.
    "label_wrap_length": 38.1,  # 1.5 in
    "label_height": 19.05,  # 0.75 in
    "label_offset_from_bottom": 3.0,  # label bottom edge above vial bottom
    "liner_width": 41.3,  # typical 1.625 in liner for 1.5 in labels
    # Jig
    "ramp_angle_deg": 20.0,  # shelf slope, vial rolls into the corner
    "vertex_height": 5.0,  # floor under the V corner
    "shelf_length": 62.0,  # from V corner to top of ramp
    "back_wall_length": 16.0,  # along the wall from V corner
    "right_edge_x": 12.0,
    "stop_plate_thickness": 6.0,
    "jig_depth": 46.0,  # total along vial axis (covers liner width for peeling)
    "channel_clearance": 0.2,  # per side around the label
    "channel_wall_width": 1.2,
    "channel_wall_height": 0.8,
    "channel_start_from_tangent": 8.0,  # walls stop short so vials up to ~19 mm fit
    "channel_end_s": 60.0,
    "blade_overhang": 12.0,
    "blade_angle_deg": 30.0,  # included angle at the knife edge
}


def derived(p: dict) -> dict:
    a = math.radians(p["ramp_angle_deg"])
    u = np.array([-math.cos(a), math.sin(a)])  # up the shelf, away from corner
    w = np.array([math.sin(a), math.cos(a)])  # up the back wall
    O = np.array([0.0, p["vertex_height"]])
    R = p["vial_diameter"] / 2
    C = O + R * u + R * w  # vial center
    T_shelf = O + R * u  # where the label meets the vial
    T_wall = O + R * w
    z0 = p["stop_plate_thickness"]  # vial bottom rests here
    lab_z0 = z0 + p["label_offset_from_bottom"]
    lab_z1 = lab_z0 + p["label_height"]
    return dict(
        a=a,
        u=u,
        w=w,
        O=O,
        R=R,
        C=C,
        T_shelf=T_shelf,
        T_wall=T_wall,
        z0=z0,
        lab_z0=lab_z0,
        lab_z1=lab_z1,
    )


def _ccw(pts):
    pts = [tuple(map(float, q)) for q in pts]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    return pts if area > 0 else pts[::-1]


def _prism(poly2d, z_from, z_to) -> Manifold:
    cs = CrossSection([_ccw(poly2d)])
    return cs.extrude(z_to - z_from).translate((0, 0, z_from))


def build(p: dict = P) -> tuple[Manifold, dict]:
    d = derived(p)
    u, w, O = d["u"], d["w"], d["O"]
    shelf_top = O + p["shelf_length"] * u
    wall_top = O + p["back_wall_length"] * w
    xr = p["right_edge_x"]
    xl = shelf_top[0]
    blade_tip = (xl - p["blade_overhang"], shelf_top[1])
    blade_under = (
        xl,
        shelf_top[1]
        - p["blade_overhang"] * math.tan(math.radians(p["blade_angle_deg"])),
    )

    profile = [
        (xl, 0.0),
        (xr, 0.0),
        (xr, wall_top[1]),
        tuple(wall_top),
        tuple(O),
        tuple(shelf_top),
        blade_tip,
        blade_under,
    ]
    body = _prism(profile, 0.0, p["jig_depth"])

    # Stop plate: backs the vial bottom disc
    C = d["C"]
    R = d["R"]
    stop = _prism(
        [
            (C[0] - R - 2, 0),
            (C[0] + R + 2, 0),
            (C[0] + R + 2, C[1] + 5),
            (C[0] - R - 2, C[1] + 5),
        ],
        0.0,
        d["z0"],
    )

    # Label channel: two low rails on the ramp, outside the label edges
    s0 = d["R"] + p["channel_start_from_tangent"]
    s1 = p["channel_end_s"]
    h = p["channel_wall_height"]
    rail = [
        O + s0 * u - 0.3 * w,
        O + s1 * u - 0.3 * w,
        O + s1 * u + h * w,
        O + s0 * u + h * w,
    ]
    c = p["channel_clearance"]
    ww = p["channel_wall_width"]
    rails = _prism(rail, d["lab_z0"] - c - ww, d["lab_z0"] - c) + _prism(
        rail, d["lab_z1"] + c, d["lab_z1"] + c + ww
    )

    jig = body + stop + rails
    info = {
        "vial_center_xy": [round(float(C[0]), 3), round(float(C[1]), 3)],
        "label_contact_xy": [round(float(v), 3) for v in d["T_shelf"]],
        "label_z_range": [round(d["lab_z0"], 3), round(d["lab_z1"], 3)],
        "wrap_fraction": round(
            p["label_wrap_length"] / (math.pi * p["vial_diameter"]), 3
        ),
        "wrap_gap_mm": round(
            math.pi * p["vial_diameter"] - p["label_wrap_length"], 2
        ),
        "channel_inner_width": round(p["label_height"] + 2 * c, 2),
        "bbox_mm": None,
        "volume_cm3": round(jig.volume() / 1000.0, 2),
    }
    lo, hi = np.array(jig.bounding_box()[:3]), np.array(jig.bounding_box()[3:])
    info["bbox_mm"] = [round(float(x), 2) for x in (hi - lo)]
    return jig, info


# ---------------------------------------------------------------------------
# Export helpers (no trimesh needed)
# ---------------------------------------------------------------------------
def mesh_arrays(m: Manifold):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    f = np.asarray(mesh.tri_verts, dtype=np.int64)
    return v, f


def write_stl(path: Path, v, f, name="part"):
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    with open(path, "wb") as fh:
        fh.write(name.encode().ljust(80, b" ")[:80])
        fh.write(struct.pack("<I", len(f)))
        for i in range(len(f)):
            fh.write(struct.pack("<3f", *n[i]))
            for k in range(3):
                fh.write(struct.pack("<3f", *tri[i, k]))
            fh.write(b"\x00\x00")


def write_3mf(path: Path, v, f, name="part"):
    verts = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v)
    tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
    model = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
        f'<metadata name="Title">{name}</metadata>'
        f'<resources><object id="1" name="{name}" type="model"><mesh>'
        f"<vertices>{verts}</vertices><triangles>{tris}</triangles>"
        "</mesh></object></resources>"
        '<build><item objectid="1"/></build></model>'
    )
    ctypes = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" '
        'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jig, info = build(P)
    assert jig.status().name == "NoError", jig.status()
    v, f = mesh_arrays(jig)
    write_stl(OUT_DIR / "zebra_roll_jig.stl", v, f, "zebra_roll_jig")
    write_3mf(OUT_DIR / "zebra_roll_jig.3mf", v, f, "zebra_roll_jig")
    (OUT_DIR / "zebra_roll_jig.json").write_text(
        json.dumps({"params": P, "check": info}, indent=2)
    )
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
