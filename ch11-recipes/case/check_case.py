"""Check the case against the board's 3D model. Runs inside FreeCAD, started by make_case.py.

It reads the finished STEP and STL files and the STEP file of the board, and uses
nothing that build_case.py worked out. The board can be moved first, which has to
make the check fail.
"""
import os
import sys

import Mesh
import Part
from FreeCAD import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from case_common import PLUG_H, PLUG_W, USB, load_board, run, side_box, usb_mouth  # noqa: E402

# ---- Dimensions, in mm ------------------------------------------------------
MIN_GAP = 0.2              # closer than this counts as touching: a printer isn't more exact
PLUG_LENGTH = 30.0         # length of plug and cable that has to pass
POST_ZONE_H = 1.0          # above and below the board, a post may be in contact this near to it
POST_ZONE_PLAY = 0.01      # the post's zone is this much wider than the copper ring
NO_VOLUME = 1e-4           # mm3; less is rounding
STL_VOLUME_ERROR = 0.01    # the STL's volume may differ from the STEP's by this fraction
# -----------------------------------------------------------------------------


def bb_gap(a, b):
    """Distance between two bounding boxes: never more than the true distance."""
    d = [max(getattr(a, k + "Min") - getattr(b, k + "Max"),
             getattr(b, k + "Min") - getattr(a, k + "Max"), 0) for k in "XYZ"]
    return sum(v * v for v in d) ** 0.5


def overlap(a, b):
    return a.common(b).Volume if bb_gap(a.BoundBox, b.BoundBox) == 0 else 0.0


def test_solids(case, stl):
    bad, notes = [], []
    for name, shape in case.items():
        solids = shape.Solids
        if len(solids) != 1 or not shape.isValid() or not all(s.isClosed() for s in solids):
            bad.append(f"{name}: {len(solids)} solids, valid: {shape.isValid()}")
            continue
        if len(shape.Faces) != len(solids[0].Faces):
            bad.append(f"{name}: has faces outside its solid")
        mesh = Mesh.Mesh(stl[name])
        if not mesh.isSolid() or mesh.countComponents() != 1 or mesh.hasNonManifolds():
            bad.append(f"{name}: the STL isn't one closed surface")
        elif abs(mesh.Volume / shape.Volume - 1) > STL_VOLUME_ERROR:
            bad.append(f"{name}: the STL has another volume than the STEP")
        notes.append(f"{name} {shape.Volume / 1000:.1f} cm3")
    return bad, ", ".join(notes)


def test_clear(case, pcb, parts, posts):
    bad, nearest = [], (float("inf"), "")
    for name, shape in case.items():
        # The board itself: a post may touch it, but nothing may go into it.
        v = overlap(shape, pcb)
        if v > NO_VOLUME:
            bad.append(f"{name} goes into the board ({v:.1f} mm3)")
        d = shape.cut(posts).distToShape(pcb)[0]
        if d < MIN_GAP and v <= NO_VOLUME:
            bad.append(f"{name} is {d:.2f} mm from the board, away from the posts")
        nearest = min(nearest, (d, f"{name} to board"))
        # The parts: posts get no exception.
        for ref, part in sorted(parts.items()):
            if bb_gap(shape.BoundBox, part.BoundBox) >= MIN_GAP:
                continue
            d = shape.distToShape(part)[0]
            v = overlap(shape, part)
            if v > NO_VOLUME:
                bad.append(f"{name} goes into {ref} ({v:.1f} mm3)")
            elif d < MIN_GAP:
                bad.append(f"{name} is {d:.2f} mm from {ref}")
            nearest = min(nearest, (d, f"{name} to {ref}"))
    return bad, f"{len(parts)} parts and the board; smallest gap {nearest[0]:.2f} mm, {nearest[1]}"


def test_plug(case, pcb, parts, faces):
    front, across, z = usb_mouth(parts[USB], faces)
    out = front + PLUG_LENGTH * (1 if faces[0] == "+" else -1)
    plug = side_box(faces, front, out, across - PLUG_W / 2, across + PLUG_W / 2,
                    z - PLUG_H / 2, z + PLUG_H / 2)
    bad, gaps = [], []
    for name, shape in case.items():
        v, d = overlap(shape, plug), shape.distToShape(plug)[0]
        if v > NO_VOLUME:
            bad.append(f"the {name} is in the way of the plug ({v:.1f} mm3)")
        elif d < MIN_GAP:
            bad.append(f"the {name} is {d:.2f} mm from the plug")
        gaps.append(d)
    others = {"board": pcb, **{r: s for r, s in parts.items() if r != USB}}
    bad += [f"{r} is in the way of the plug" for r, s in others.items() if overlap(s, plug) > NO_VOLUME]
    return bad, f"body {PLUG_W} x {PLUG_H} mm up to {USB}'s front; smallest gap {min(gaps):.2f} mm"


def test_apart(case):
    v = overlap(case["base"], case["lid"])
    d = case["base"].distToShape(case["lid"])[0]
    return ([f"they share {v:.2f} mm3"] if v > NO_VOLUME else []), f"smallest gap {d:.2f} mm"


def main(job):
    data = job["board"]
    pcb, parts = load_board(job["board_step"], data)
    case, stl = {}, {}
    for name in ("base", "lid"):
        case[name] = Part.Shape()
        case[name].read(os.path.join(job["out"], f"case-{name}.step"))
        stl[name] = os.path.join(job["out"], f"case-{name}.stl")

    # The posts belong to the case: their zones stay where they are when the board moves.
    b = pcb.BoundBox
    zones = [Part.makeCylinder(h["land"] / 2 + POST_ZONE_PLAY, b.ZLength + 2 * POST_ZONE_H,
                               Vector(h["x"], h["y"], b.ZMin - POST_ZONE_H)) for h in data["holes"]]
    posts = Part.Compound(zones)
    faces = data["parts"][USB]["faces"]

    v = Vector(*job["move"])
    moved = {r: s.translated(v) for r, s in parts.items()}
    board = pcb.translated(v)
    tests = [
        ("The base and the lid are each one closed solid", test_solids(case, stl)),
        ("Neither touches the board, except at a post", test_clear(case, board, moved, posts)),
        ("A USB-C plug goes in", test_plug(case, board, moved, faces)),
        ("The base and the lid don't overlap", test_apart(case)),
    ]
    return {"move": job["move"],
            "tests": [{"name": n, "bad": bad, "note": note} for n, (bad, note) in tests]}


run(main)
