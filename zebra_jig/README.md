# Zebra roll-on jig

A one-piece, hand-fed jig for putting **1.5 × 0.75 in** labels from a
**Zebra ZD421t** (no peeler) onto a **3 mL serum vial**. It replaces the
roll-fed peel-and-wind machine in `src/` for now, because that design does not
fit this label roll or this printer (see "Why not the original design" below).

Files (generated, in `models/zebra_jig/`):

| File | What it is |
| --- | --- |
| `zebra_roll_jig.3mf` | Print-ready part for Bambu Studio, already in print orientation |
| `zebra_roll_jig.stl` | Same part as STL |
| `zebra_roll_jig.json` | Parameters and checked dimensions |
| `renders/*.png` | Still renders: each step, and the finished vial |
| `scene.json` | Jig mesh and parameters for the interactive demo |

The interactive demo is `zebra_jig/demo/index.html` (open it in a browser).

## How it works

1. **Peel.** Pull the label strip over the knife edge at the top of the
   ramp, label side up, and pull the backing down and back. The label's
   front edge lifts off.
2. **Seat the vial.** Lay the vial on the ramp. It rolls into the 90° corner.
   Push its bottom against the end plate; the plate sets the label 3 mm above
   the bottom of the vial.
3. **Drop the label in.** Turn the label a quarter turn, sticky side up, and
   lay it between the two rails. It slides down until its front edge touches
   the vial.
4. **Roll it on.** Press the top of the vial with your thumb and roll it
   toward the ramp. The vial spins in place in the corner and winds the label
   on in about three quarters of a turn.

## Key numbers (3 mL, 16 mm vial assumed)

- Label: 38.1 mm wraps around, 19.05 mm runs along the vial.
- Vial circumference 50.3 mm, so the label covers 76% with a 12.2 mm gap.
- Label sits from 3.0 to 22.05 mm above the vial bottom (body is about 26 mm).
- Channel between rails: 19.45 mm (label + 0.4 mm).
- Fits vials from 16 to about 19 mm across without changes (checked for
  overlap). For another size, change `vial_diameter` in `roll_jig.py` and
  rebuild.
- Part: 82 × 26 × 46 mm, about 54 cm³.

## Printing on the Bambu H2D

The exported part is already lying on its side, end plate face down. Print it
as is.

- Material: PLA or PETG (ASA from the old docs is not needed for a hand jig).
- Nozzle 0.4 mm, layer height 0.12 to 0.16 mm (finer layers keep the knife
  edge and ramp smooth).
- 3 walls, 15% gyroid infill.
- No supports. Add a 3 mm brim only if the corners lift.
- One nozzle is enough; no second material needed.

After printing, check the channel with a label: it should drop in flat and
slide freely. If the ramp feels rough, a light sanding helps the label slide.

## Why not the original design

The repo's `src/` machine was built around a NiimBot M2 40 × 20 mm roll that
sits on the machine. Against the Zebra setup:

1. **Label size.** It is sized for 40 × 20 mm; the Zebra label is
   38.1 × 19.05 mm.
2. **Orientation.** The peel plate sends the 40 mm side along the vial's
   length, longer than the vial body, so the label cannot wrap. The cradle and
   config assume 20 mm along the vial. The two disagree.
3. **Roll on the printer.** The spool, dancer and tension parts assume the
   roll is on the machine. With the Zebra, the roll stays in the printer, so
   labels arrive one at a time.
4. **Peel edge too blunt.** A 2 mm peel radius will not reliably peel
   paper labels; a sharp edge is needed.
5. **Parts don't line up.** In `frame.py` the cradle sits 25 mm off the label
   channel, and the cradle ignores `cradle_v_block_height`.
6. **Bug.** `src/label_path.py` used `PEEL_WALL_X` without defining it
   (fixed on this branch).
7. **Friction.** The vial slides in a V-block instead of rolling.

A roll-fed machine becomes practical later if the rolls are 0.75 in across
the web (labels fed short side first) and the printer has a peeler.

## Rebuilding

```bash
pip install manifold3d numpy pillow
python zebra_jig/roll_jig.py   # writes models/zebra_jig/
python zebra_jig/render.py     # renders and scene.json
python zebra_jig/build_demo.py # writes zebra_jig/demo/index.html
```
