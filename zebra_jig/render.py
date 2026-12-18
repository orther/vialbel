"""Still renders and scene data for the Zebra roll-on jig.

Pure numpy + Pillow software renderer, so it runs anywhere.
Run from the repo root:  python zebra_jig/render.py
Writes PNGs to models/zebra_jig/renders/ and scene.json (meshes + params)
for the interactive viewer.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from manifold3d import CrossSection, Manifold
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from roll_jig import OUT_DIR, P, build, derived, mesh_arrays  # noqa: E402

D = derived(P)
R = D["R"]
L = P["label_wrap_length"]
LINER_Z = (P["jig_depth"] / 2 - P["liner_width"] / 2, P["jig_depth"] / 2 + P["liner_width"] / 2)


# ---------------------------------------------------------------------------
# Scene pieces
# ---------------------------------------------------------------------------
def vial_mesh(spin=0.0):
    """3 mL serum vial, axis along +Z, bottom at the stop plate."""
    prof = [
        (0.0, 0.0),
        (R - 1.0, 0.0),
        (R, 1.0),
        (R, 26.0),
        (6.4, 29.0),
        (6.2, 30.5),
        (6.6, 30.6),
        (6.6, 33.5),
        (6.3, 33.6),
        (6.3, 36.5),
        (0.0, 36.5),
    ]
    cs = CrossSection([prof])
    m = Manifold.revolve(cs, 96)  # profile x = radius, result axis = Z
    m = m.rotate((0, 0, math.degrees(spin)))
    C = D["C"]
    m = m.translate((C[0], C[1], D["z0"]))
    v, f = mesh_arrays(m)
    # color: glass body, purple flip-off cap
    cen = v[f].mean(axis=1)
    col = np.where(
        (cen[:, 2] - D["z0"] > 30.55)[:, None],
        np.array([0.45, 0.32, 0.72]),
        np.array([0.78, 0.86, 0.90]),
    )
    return v, f, col


def label_points(q, slide, wound):
    """2D (x, y) of label arc-coordinate q (0 = front edge)."""
    O, u, w = D["O"], D["u"], D["w"]
    phi_t = math.atan2(-w[1], -w[0])
    C = D["C"]
    t = 0.12  # sit just off surfaces
    out = np.zeros((len(q), 2))
    on_vial = q < wound
    phi = phi_t + (wound - q[on_vial]) / R
    out[on_vial] = C + (R + t) * np.stack([np.cos(phi), np.sin(phi)], 1)
    s = R + slide + (q[~on_vial] - wound)
    out[~on_vial] = O + s[:, None] * u + t * w
    return out


def label_print_color(qc, zc, z0):
    base = np.tile(np.array([0.98, 0.98, 0.96]), (len(qc), 1))
    rel = zc - z0
    bars = [
        (3.5, 5.5, 4.0, 26.0, 0.30),
        (8.0, 8.9, 4.0, 22.0, 0.55),
        (10.5, 11.4, 4.0, 18.0, 0.60),
        (13.0, 13.9, 4.0, 24.0, 0.60),
    ]
    for za, zb, qa, qb, g in bars:
        m = (rel > za) & (rel < zb) & (qc > qa) & (qc < qb)
        base[m] = g
    stripe = (qc > 33.0) & (qc < 36.5)
    base[stripe] = np.array([0.85, 0.25, 0.25])
    return base


def strip_mesh(pts2d, z0, z1, colfn=None, qs=None):
    n = len(pts2d)
    nz = 8
    zs = np.linspace(z0, z1, nz + 1)
    v = np.array([[x, y, z] for (x, y) in pts2d for z in zs])
    f, col = [], []
    for i in range(n - 1):
        for j in range(nz):
            a = i * (nz + 1) + j
            b = (i + 1) * (nz + 1) + j
            f += [[a, b, b + 1], [a, b + 1, a + 1]]
            if colfn is not None:
                qc = 0.5 * (qs[i] + qs[i + 1])
                zc = 0.5 * (zs[j] + zs[j + 1])
                c = colfn(np.array([qc]), np.array([zc]), z0)[0]
                col += [c, c]
    f = np.array(f)
    col = np.array(col) if col else None
    return v, f, col


def label_mesh(slide, wound):
    q = np.linspace(0.0, L, 160)
    pts = label_points(q, slide, wound)
    return strip_mesh(pts, D["lab_z0"], D["lab_z1"], label_print_color, q)


def peel_scene():
    """Backing strip bent around the knife edge with the label lifting off."""
    O, u = D["O"], D["u"]
    top = O + P["shelf_length"] * u
    tip = np.array([top[0] - P["blade_overhang"], top[1]])
    under = math.radians(P["blade_angle_deg"])
    t = 0.15
    pts = []
    for x in np.linspace(top[0] + 20, tip[0], 30):  # along blade/ramp top
        if x > top[0]:
            s = (x - O[0]) / u[0]
            p = O + s * u + t * D["w"]
        else:
            p = np.array([x, top[1] + t])
        pts.append(p)
    back = np.array([math.cos(under), -math.sin(under)])
    for r in np.linspace(0.5, 30, 20):
        pts.append(tip + r * back - np.array([0, 0.3]))
    liner = strip_mesh(np.array(pts), *LINER_Z)
    # label: 19.05 along the feed (X), 38.1 across (Z); front 12 mm lifted
    zc = P["jig_depth"] / 2
    lz0, lz1 = zc - L / 2, zc + L / 2
    q = np.linspace(0, P["label_height"], 40)
    lift = math.radians(12)
    lp = []
    for qq in q:
        if qq < 12.0:
            d_ = 12.0 - qq
            lp.append(tip + d_ * np.array([-math.cos(lift), math.sin(lift)]) + [0, 0.5])
        else:
            lp.append(np.array([tip[0] + (qq - 12.0), top[1] + 0.35]))
    lab = strip_mesh(np.array(lp), lz0, lz1)
    return liner, lab


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------
def look_at(eye, target, up=(0, 1, 0)):
    eye, target, up = map(np.asarray, (eye, target, up))
    f = target - eye
    f = f / np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    uu = np.cross(r, f)
    return eye, r, uu, f


def render(objs, eye, target, size=(1200, 800), fov=30.0, ss=2):
    W, H = size[0] * ss, size[1] * ss
    eye, r, uu, f = look_at(eye, target)
    fl = 0.5 * H / math.tan(math.radians(fov) / 2)
    img = np.zeros((H, W, 3))
    yy = np.linspace(0, 1, H)[:, None]
    img[:] = (np.array([0.97, 0.97, 0.98]) * (1 - yy) + np.array([0.86, 0.88, 0.91]) * yy)[
        :, None, :
    ]
    zbuf = np.full((H, W), np.inf)
    light = np.array([-0.35, 0.8, 0.5])
    light /= np.linalg.norm(light)
    light2 = np.array([0.6, 0.3, 0.7])
    light2 /= np.linalg.norm(light2)
    for v, fc, col in objs:
        rel = v - eye
        cx, cy, cz = rel @ r, rel @ uu, rel @ f
        sx = W / 2 + fl * cx / cz
        sy = H / 2 - fl * cy / cz
        tri = v[fc]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        view = eye - tri.mean(axis=1)
        flip = np.sum(n * view, axis=1) < 0
        n[flip] *= -1
        shade = 0.38 + 0.5 * np.clip(n @ light, 0, 1) + 0.2 * np.clip(n @ light2, 0, 1)
        for i in range(len(fc)):
            a, b, c = fc[i]
            xs = np.array([sx[a], sx[b], sx[c]])
            ys = np.array([sy[a], sy[b], sy[c]])
            zs = np.array([cz[a], cz[b], cz[c]])
            if np.any(zs <= 0.1):
                continue
            x0, x1 = max(int(xs.min()), 0), min(int(xs.max()) + 1, W - 1)
            y0, y1 = max(int(ys.min()), 0), min(int(ys.max()) + 1, H - 1)
            if x0 > x1 or y0 > y1:
                continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            l0 = ((ys[1] - ys[2]) * (px - xs[2]) + (xs[2] - xs[1]) * (py - ys[2])) / den
            l1 = ((ys[2] - ys[0]) * (px - xs[2]) + (xs[0] - xs[2]) * (py - ys[2])) / den
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
            if not inside.any():
                continue
            iz = l0 / zs[0] + l1 / zs[1] + l2 / zs[2]
            depth = 1.0 / np.where(inside, iz, 1e-9)
            sub = zbuf[y0 : y1 + 1, x0 : x1 + 1]
            upd = inside & (depth < sub)
            if not upd.any():
                continue
            sub[upd] = depth[upd]
            cc = col[i] if col.ndim == 2 else col
            img[y0 : y1 + 1, x0 : x1 + 1][upd] = np.clip(cc * shade[i], 0, 1)
    im = Image.fromarray((img * 255).astype(np.uint8))
    return im.resize(size, Image.LANCZOS)


def caption(im, text, sub=None):
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 30)
        small = ImageFont.truetype("DejaVuSans.ttf", 22)
    except OSError:
        font = small = ImageFont.load_default()
    d.text((28, 22), text, fill=(30, 30, 40), font=font)
    if sub:
        d.text((28, 62), sub, fill=(70, 70, 85), font=small)
    return im


def with_col(v, f, c):
    return v, f, np.asarray(c, dtype=float) if np.ndim(c) == 1 else c


def main():
    out = OUT_DIR / "renders"
    out.mkdir(parents=True, exist_ok=True)
    jig, _ = build(P)
    jv, jf = mesh_arrays(jig)
    JIG = (jv, jf, np.array([0.30, 0.55, 0.62]))

    def vial(spin):
        return vial_mesh(spin)

    def lab(slide, wound):
        v, f, c = label_mesh(slide, wound)
        return v, f, c

    eye = (55, 75, 135)
    tgt = (-18, 10, 22)
    frames = []
    liner, plab = peel_scene()
    frames.append(
        caption(
            render([JIG, with_col(*liner[:2], [0.93, 0.88, 0.70]), with_col(*plab[:2], [0.98, 0.98, 0.96])], eye, tgt),
            "1. Peel",
            "Strip label-up over the knife edge, pull the backing down and back",
        )
    )
    frames.append(
        caption(
            render([JIG, vial(0.0)], eye, tgt),
            "2. Seat the vial",
            "It rolls into the corner; bottom against the stop plate",
        )
    )
    frames.append(
        caption(
            render([JIG, vial(0.0), lab(0.0, 0.0)], eye, tgt),
            "3. Drop the label in, sticky side up",
            "Turn it 90 degrees; it slides down the channel and touches the vial",
        )
    )
    wound = 0.55 * L
    frames.append(
        caption(
            render([JIG, vial(wound / R), lab(0.0, wound)], eye, tgt),
            "4. Roll the top of the vial toward the ramp",
            "Press down with your thumb; about 3/4 of a turn winds it on",
        )
    )
    for i, fr in enumerate(frames, 1):
        fr.save(out / f"step{i}.png")
    grid = Image.new("RGB", (2400, 1600), "white")
    for i, fr in enumerate(frames):
        grid.paste(fr, ((i % 2) * 1200, (i // 2) * 800))
    grid.save(out / "how_it_works.png")

    hero = render(
        [JIG, vial(L / R + 0.4), lab(0.0, L)],
        (-55, 115, 105),
        (-6, 12, 20),
        size=(1600, 1000),
    )
    caption(hero, "Zebra roll-on jig, label applied", "3 mL vial (16 mm assumed), 1.5 x 0.75 in label").save(
        out / "hero.png"
    )
    plain = render([JIG], (60, 70, 110), (-30, 10, 22), size=(1600, 1000))
    caption(plain, "Jig only", "82 x 26 x 46 mm, one piece, no supports").save(out / "jig_only.png")

    scene = {
        "params": P,
        "derived": {
            "R": R,
            "O": D["O"].tolist(),
            "u": D["u"].tolist(),
            "w": D["w"].tolist(),
            "C": D["C"].tolist(),
            "z0": D["z0"],
            "lab_z0": D["lab_z0"],
            "lab_z1": D["lab_z1"],
        },
        "jig": {"v": np.round(jv, 3).ravel().tolist(), "f": jf.ravel().tolist()},
    }
    (OUT_DIR / "scene.json").write_text(json.dumps(scene))
    print("renders in", out)


if __name__ == "__main__":
    main()
