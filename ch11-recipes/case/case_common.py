"""Shared by build_case.py and check_case.py. Runs inside FreeCAD.

Loads the STEP file that kicad-cli exported and says which shape is which part.
"""
import json
import os
import traceback

import Part
from FreeCAD import Vector

# ---- Dimensions, in mm ------------------------------------------------------
PLUG_W = 12.35             # USB-C plug body, widest allowed (from the specification)
PLUG_H = 6.5               # USB-C plug body, highest allowed (from the specification)
MOUTH_DEPTH = 0.3          # how far behind J1's front its mouth is measured
NO_MODEL_HEIGHT = 3.0      # height assumed for a part that has no 3D model
# -----------------------------------------------------------------------------

USB = "J1"
CABLES = ("J2", "J3")


class CaseError(Exception):
    """The case can't be made; the message is the reason."""


def run(job_main):
    """Run job_main(job) and write its result, or the reason it failed, as JSON.

    FreeCAD's exit code doesn't tell if a script failed, so the result file does.
    """
    with open(os.environ["CASE_JOB"]) as f:
        job = json.load(f)
    try:
        result = job_main(job)
    except CaseError as e:
        result = {"error": str(e)}
    except Exception as e:
        result = {"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()}
    with open(job["result"], "w") as f:
        json.dump(result, f, indent=1)


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))


def leaves(shape):
    """The solids, and also loose shells and faces: a model needn't be a solid."""
    if shape.ShapeType in ("Compound", "CompSolid"):
        for child in shape.childShapes():
            yield from leaves(child)
    elif shape.ShapeType in ("Solid", "Shell", "Face"):
        yield shape


def load_board(step_path, data):
    """Return (board body, {ref: shape}). Parts without a model get a stand-in box."""
    whole = Part.Shape()
    whole.read(step_path)
    x0, y0, x1, y1 = data["outline"]

    bodies, loose = [], []
    for s in leaves(whole):
        b = s.BoundBox
        same = max(abs(b.XMin - x0), abs(b.YMin - y0), abs(b.XMax - x1), abs(b.YMax - y1)) < 0.05
        (bodies if same and s.ShapeType == "Solid" else loose).append(s)
    if len(bodies) != 1:
        raise CaseError(f"found {len(bodies)} solids with the board's outline in the STEP export, not 1")
    pcb = bodies[0]
    mid = (pcb.BoundBox.ZMin + pcb.BoundBox.ZMax) / 2

    # The parts that are in the export, by the area each one keeps free on the board.
    present = {r: p for r, p in data["parts"].items() if r not in data["no_model"]}
    found = {}
    for s in loose:
        c = s.BoundBox.Center
        side = "top" if c.z > mid else "bottom"

        def rank(ref):
            p = present[ref]
            a = p["courtyard"] or [p["x"], p["y"], p["x"], p["y"]]
            outside = max(a[0] - c.x, c.x - a[2], a[1] - c.y, c.y - a[3], 0)
            return (p["side"] != side, outside, (a[2] - a[0]) * (a[3] - a[1]))

        if not present:
            raise CaseError("the STEP export has parts that the board doesn't list")
        found.setdefault(min(present, key=rank), []).append(s)

    lost = sorted(set(present) - set(found))
    if lost:
        raise CaseError("in the STEP export, but no shape could be matched to: " + ", ".join(lost))
    parts = {r: Part.Compound(s) for r, s in found.items()}

    half = data["thickness"] / 2
    for ref in data["stand_in"]:
        p = data["parts"][ref]
        if not p["body"]:
            raise CaseError(f"{ref} has no 3D model and no outline, so its size is unknown")
        bx0, by0, bx1, by1 = p["body"]
        z = (mid + half, mid + half + NO_MODEL_HEIGHT) if p["side"] == "top" \
            else (mid - half - NO_MODEL_HEIGHT, mid - half)
        parts[ref] = box(bx0, by0, z[0], bx1, by1, z[1])
    return pcb, parts


def usb_mouth(shape, faces):
    """Where the plug goes in: (front, centre across, centre height)."""
    b = shape.BoundBox
    axis, sign = faces[1], 1 if faces[0] == "+" else -1
    front = getattr(b, axis.upper() + ("Max" if sign > 0 else "Min"))
    normal = Vector(1, 0, 0) if axis == "x" else Vector(0, 1, 0)
    wires = shape.slice(normal, front - sign * MOUTH_DEPTH)
    if not wires:
        raise CaseError(f"{USB}'s 3D model has nothing at its front, so its mouth can't be found")
    m = Part.Compound(wires).BoundBox
    across = (m.YMin + m.YMax) / 2 if axis == "x" else (m.XMin + m.XMax) / 2
    return front, across, (m.ZMin + m.ZMax) / 2


def side_box(faces, d0, d1, a0, a1, z0, z1):
    """A box given by its range outwards (d, a coordinate), across, and in height."""
    d0, d1 = sorted((d0, d1))
    if faces[1] == "x":
        return box(d0, a0, z0, d1, a1, z1)
    return box(a0, d0, z0, a1, d1, z1)
