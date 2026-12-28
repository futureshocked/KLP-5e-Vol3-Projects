"""Build the base and the lid. Runs inside FreeCAD, started by make_case.py.

Heights: Z points up, away from the top of the board. The base holds the board
from below, the lid from above. Each screw goes in through the lid and the
board, and cuts its thread in the base's post.

Both parts print with their flat outside on the bed (the STL files are turned
that way), so walls and posts grow upwards. The openings for the connectors are
notches that reach the rim, the screw heads sit in cones, and only the narrow
air slots in the walls are bridged. That's why no supports are needed.
"""
import math
import os
import sys

import MeshPart
import Part
from FreeCAD import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from case_common import (CABLES, NO_MODEL_HEIGHT, PLUG_H, PLUG_W, USB, CaseError, box,  # noqa: E402
                         load_board, run, side_box, usb_mouth)

# ---- Dimensions, in mm ------------------------------------------------------
WALL = 2.6                 # side walls: at the joint, two lips of three 0.4 mm lines each
FLOOR = 2.0                # floor of the base, top of the lid
CORNER_R = 3.0             # outside corners, seen from above
BOARD_GAP = 0.5            # between the edge of the board and the walls
PART_GAP = 0.5             # between the highest part and the lid, the lowest and the floor
PLUG_GAP = 0.5             # around the body of the USB-C plug
CABLE_GAP = 1.0            # around an I2C connector, for the plug of its cable
MAX_SETBACK = 5.0          # a connector's front may be this far inside the board's edge

MAX_COATING = 0.4          # copper and solder mask of both sides: not in the board's 3D body

LAP_H = 1.6                # height of the joint where the lid's lip sits inside the base's
LAP_GAP = 0.2              # play in that joint, on each face

SCREW_COUNT = 3
SCREW_D = 2.5              # M2.5
SCREW_FREE_D = 2.9         # hole in the lid that the screw passes through
SCREW_PILOT_D = 2.1        # hole in the base that the screw cuts its thread in
SCREW_HEAD_D = 5.0         # countersunk head, 90 degrees: 4.7 and some play
SCREW_LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30)   # sold lengths, head included
SCREW_GRIP = 4.0           # least length of thread in the base
SCREW_TIP_GAP = 0.5        # free depth under the tip of the screw
SKIN = 0.8                 # least plastic under a screw hole, and around a hole in a post
DEEPER_STEP = 0.2          # the base gets deeper in these steps until a sold screw fits
DEEPER_MAX = 6.0

SENSORS = ("U5", "U6")
VENT_REACH = 4.0           # air slots reach this far from the centre of a sensor
VENT_SLOT = 1.6            # width of an air slot; short enough to bridge
VENT_RIB = 1.6             # plastic between two slots
VENT_WALL_NEAR = 10.0      # a wall within this distance of a sensor gets slots too

STL_DEVIATION = 0.02       # largest distance between the STL and the true surface
STL_ANGLE = 0.2            # radians
# -----------------------------------------------------------------------------

EPS = 0.01
FAR = 100.0


def cylinder(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, Vector(x, y, z0))


class Plan:
    """The rectangle around the board, and the walls around that."""

    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1   # inside of the walls

    def prism(self, out, z0, z1):
        """A block that is `out` larger on each side than the inside of the walls."""
        b = box(self.x0 - out, self.y0 - out, z0, self.x1 + out, self.y1 + out, z1)
        r = CORNER_R - (WALL - out)
        if r > EPS:
            b = b.makeFillet(r, [e for e in b.Edges
                                 if abs(e.Vertexes[0].Z - e.Vertexes[-1].Z) > EPS])
        return b

    def inside(self, faces):
        return {"-x": self.x0, "+x": self.x1, "-y": self.y0, "+y": self.y1}[faces]

    def through_wall(self, faces, a0, a1, z0, z1):
        sign = 1 if faces[0] == "+" else -1
        d = self.inside(faces)
        return side_box(faces, d - sign * EPS, d + sign * (WALL + 1), a0, a1, z0, z1)


def openings(pcb, parts, data):
    """[(ref, side of the board, across from, to, height from, to)]"""
    result = []
    edge = pcb.BoundBox
    for ref in (USB,) + CABLES:
        if ref not in data["parts"]:
            raise CaseError(f"the board has no {ref}")
        faces = data["parts"][ref]["faces"]
        if not faces:
            raise CaseError(f"can't tell which way {ref} faces: it has no signal pads")
        if ref == USB and ref in data["stand_in"]:
            raise CaseError(f"{ref} has no 3D model, so the height of its mouth is unknown")
        b = parts[ref].BoundBox
        axis = faces[1].upper()
        name = axis + ("Max" if faces[0] == "+" else "Min")
        setback = abs(getattr(edge, name) - getattr(b, name))
        outside = getattr(b, name) > getattr(edge, name) if faces[0] == "+" \
            else getattr(b, name) < getattr(edge, name)
        if not outside and setback > MAX_SETBACK:
            raise CaseError(f"{ref} faces {faces}, but its front is {setback:.1f} mm inside the "
                            f"board's edge there, so a cable can't reach it through the wall")
        if outside and setback > BOARD_GAP + WALL:
            raise CaseError(f"{ref} sticks out {setback:.1f} mm, further than the wall is thick")
        other = "Y" if axis == "X" else "X"
        a0, a1 = getattr(b, other + "Min") - CABLE_GAP, getattr(b, other + "Max") + CABLE_GAP
        z0, z1 = b.ZMin - CABLE_GAP, b.ZMax + CABLE_GAP
        if ref == USB:
            _, across, z = usb_mouth(parts[ref], faces)
            a0, a1 = across - PLUG_W / 2 - PLUG_GAP, across + PLUG_W / 2 + PLUG_GAP
            z0, z1 = z - PLUG_H / 2 - PLUG_GAP, z + PLUG_H / 2 + PLUG_GAP
        result.append((ref, faces, a0, a1, z0, z1))
    return result


def choose_screw(lid_out, board_top, board_bottom, base_in, post_d):
    """Return (length, depth of the head below the lid's face, extra depth of the base)."""
    # Where the lid turns into the post, the cone must leave SKIN of plastic around it.
    deepest = FLOOR - (SCREW_HEAD_D - max(post_d - 2 * SKIN, SCREW_FREE_D)) / 2
    for n in range(int(DEEPER_MAX / DEEPER_STEP) + 1):
        deeper = n * DEEPER_STEP
        room = board_bottom - (base_in - deeper - FLOOR) - SKIN - SCREW_TIP_GAP
        for length in SCREW_LENGTHS:
            sink = max(0.0, SCREW_GRIP - (length - (lid_out - board_bottom)))
            grip = length - (lid_out - sink - board_bottom)
            if sink <= deepest and grip <= room + 1e-9:
                return length, sink, deeper
    raise CaseError("no sold length of screw fits between the lid and the base")


def slots(lo, hi):
    """Centres of the slots that fit between lo and hi."""
    pitch = VENT_SLOT + VENT_RIB
    n = int((hi - lo + VENT_RIB) / pitch)
    first = (lo + hi - (n - 1) * pitch) / 2
    return [first + i * pitch for i in range(n)]


def merge(spans):
    """Join ranges that overlap or nearly do: [(lo, hi, refs)]."""
    out = []
    for lo, hi, refs in sorted(spans):
        if out and lo <= out[-1][1] + VENT_RIB:
            out[-1] = (out[-1][0], max(out[-1][1], hi), out[-1][2] | refs)
        else:
            out.append((lo, hi, refs))
    return out


def vents(plan, data, holes, post_d, holes_in_walls, heights):
    """Return {"top": [cutters for the lid], "bottom": [cutters for the base]}."""
    cut = {"top": [], "bottom": []}
    for ref in SENSORS:
        if ref not in data["parts"]:
            raise CaseError(f"the board has no {ref}")
    for side in cut:
        here = {r: data["parts"][r] for r in SENSORS if data["parts"][r]["side"] == side}
        plate0, plate1, wall0, wall1 = heights[side]

        # Through the flat face, above (or below) the sensors.
        served = set()
        spans = merge([(max(p["y"] - VENT_REACH, plan.y0), min(p["y"] + VENT_REACH, plan.y1), {r})
                       for r, p in here.items()])
        for lo, hi, refs in spans:
            x0 = max(min(here[r]["x"] for r in refs) - VENT_REACH, plan.x0)
            x1 = min(max(here[r]["x"] for r in refs) + VENT_REACH, plan.x1)
            for y in slots(lo, hi):
                clear = max(post_d, SCREW_HEAD_D) / 2 + VENT_RIB + VENT_SLOT / 2
                if any(abs(h["y"] - y) < clear and x0 - clear < h["x"] < x1 + clear for h in holes):
                    continue
                cut[side].append(box(x0, y - VENT_SLOT / 2, plate0 - 1, x1, y + VENT_SLOT / 2, plate1 + 1))
                served |= {r for r in refs if abs(here[r]["y"] - y) <= VENT_REACH}
        if set(here) - served:
            raise CaseError("no room for air slots at " + ", ".join(sorted(set(here) - served)))

        # Through the nearest wall, so that air can pass across the sensors.
        walls = {}
        for r, p in here.items():
            reach = {"-x": p["x"] - plan.x0, "+x": plan.x1 - p["x"],
                     "-y": p["y"] - plan.y0, "+y": plan.y1 - p["y"]}
            faces = min(reach, key=reach.get)
            if reach[faces] <= VENT_WALL_NEAR and wall1 - wall0 >= VENT_SLOT:
                a, lo, hi = (p["y"], plan.y0, plan.y1) if faces[1] == "x" else (p["x"], plan.x0, plan.x1)
                walls.setdefault(faces, []).append(
                    (max(a - VENT_REACH, lo), min(a + VENT_REACH, hi), {r}))
        for faces, wall_spans in walls.items():
            for lo, hi, _ in merge(wall_spans):
                for a in slots(lo, hi):
                    a0, a1 = a - VENT_SLOT / 2, a + VENT_SLOT / 2
                    if any(f == faces and a0 < o1 + VENT_RIB and a1 > o0 - VENT_RIB
                           and z0 < wall1 + VENT_RIB and z1 > wall0 - VENT_RIB
                           for _, f, o0, o1, z0, z1 in holes_in_walls):
                        continue
                    cut[side].append(plan.through_wall(faces, a0, a1, wall0, wall1))
    return cut


def one_solid(shape, name):
    shape = shape.removeSplitter()
    if len(shape.Solids) != 1:
        raise CaseError(f"the {name} came out as {len(shape.Solids)} separate pieces; "
                        f"the board leaves no room to join them")
    return shape.Solids[0]


def write_stl(shape, path, turn_over):
    """The printer's file: flat face on the bed, at the origin."""
    m = Matrix()
    if turn_over:
        m.rotateX(math.pi)
    s = shape.transformGeometry(m) if turn_over else shape.copy()
    b = s.BoundBox
    s.translate(Vector(-b.XMin, -b.YMin, -b.ZMin))
    mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=STL_DEVIATION, AngularDeflection=STL_ANGLE)
    mesh.write(path)


def main(job):
    data = job["board"]
    pcb, parts = load_board(job["board_step"], data)

    holes = data["holes"]
    if len(holes) != SCREW_COUNT:
        raise CaseError(f"the board has {len(holes)} mounting holes; the case needs {SCREW_COUNT}")
    for h in holes:
        if h["drill"] < SCREW_D:
            raise CaseError(f"an M2.5 screw doesn't fit {h['ref']}, a hole of {h['drill']} mm")
        if h["land"] < SCREW_FREE_D + 2 * SKIN:
            raise CaseError(f"the copper ring of {h['ref']} is {h['land']} mm wide; "
                            f"a post needs {SCREW_FREE_D + 2 * SKIN:.1f} mm")
    # A post is as wide as the copper ring around its hole: the area that is kept free.
    post_d = min(h["land"] for h in holes)

    # The STEP body leaves out copper and solder mask. The posts have to meet the real faces.
    mid = (pcb.BoundBox.ZMin + pcb.BoundBox.ZMax) / 2
    coating = data["thickness"] - pcb.BoundBox.ZLength
    if not -EPS <= coating <= MAX_COATING:
        raise CaseError(f"the board is set to {data['thickness']:.2f} mm thick, but its layers make a "
                        f"3D body of {pcb.BoundBox.ZLength:.2f} mm; correct the stackup in Board Setup")
    board_top, board_bottom = mid + data["thickness"] / 2, mid - data["thickness"] / 2

    # A connector may reach into its opening. Everything else has to be inside the walls.
    boxes = [pcb.BoundBox] + [s.BoundBox for r, s in parts.items() if r != USB and r not in CABLES]
    plan = Plan(min(b.XMin for b in boxes) - BOARD_GAP, min(b.YMin for b in boxes) - BOARD_GAP,
                max(b.XMax for b in boxes) + BOARD_GAP, max(b.YMax for b in boxes) + BOARD_GAP)

    # Inside height: room for the parts, and for each opening to stay within the wall.
    doors = openings(pcb, parts, data)
    every = [s.BoundBox for s in parts.values()]
    lid_in = max([b.ZMax + PART_GAP for b in every] + [d[5] for d in doors] + [board_top + LAP_H])
    base_in = min([b.ZMin - PART_GAP for b in every] + [d[4] for d in doors] + [board_bottom - LAP_H])
    lid_out = lid_in + FLOOR
    length, sink, deeper = choose_screw(lid_out, board_top, board_bottom, base_in, post_d)
    base_in -= deeper
    base_out = base_in - FLOOR

    # The joint lies beside the board, so openings above and below it are open at the rim.
    lap0, lap1 = mid - LAP_H / 2, mid + LAP_H / 2
    lip = (WALL - LAP_GAP) / 2

    base = plan.prism(WALL, base_out, lap1 - LAP_GAP)
    base = base.cut(plan.prism(0, base_in, FAR))
    base = base.cut(plan.prism(WALL - lip, lap0, FAR))
    lid = plan.prism(WALL, lap1, lid_out).cut(plan.prism(0, -FAR, lid_in))
    lid = lid.fuse(plan.prism(lip, lap0 + LAP_GAP, lap1 + EPS).cut(plan.prism(0, -FAR, FAR)))

    head_z = lid_out - sink
    tip_z = head_z - length
    for h in holes:
        x, y = h["x"], h["y"]
        base = base.fuse(cylinder(x, y, post_d, base_in - EPS, board_bottom))
        lid = lid.fuse(cylinder(x, y, post_d, board_top, lid_in + EPS))
    for h in holes:
        x, y = h["x"], h["y"]
        base = base.cut(cylinder(x, y, SCREW_PILOT_D, tip_z - SCREW_TIP_GAP, board_bottom + 1))
        cone_h = (SCREW_HEAD_D - SCREW_FREE_D) / 2
        lid = lid.cut(cylinder(x, y, SCREW_FREE_D, board_top - 1, lid_out + 1))
        lid = lid.cut(Part.makeCone(SCREW_FREE_D / 2, SCREW_HEAD_D / 2, cone_h,
                                    Vector(x, y, head_z - cone_h)))
        lid = lid.cut(cylinder(x, y, SCREW_HEAD_D, head_z, lid_out + 1))

    for _, faces, a0, a1, z0, z1 in doors:
        base = base.cut(plan.through_wall(faces, a0, a1, z0, FAR))
        lid = lid.cut(plan.through_wall(faces, a0, a1, -FAR, z1))

    slots_cut = vents(plan, data, holes, post_d, doors,
                      {"top": (lid_in, lid_out, lap1 + VENT_RIB, lid_in),
                       "bottom": (base_out, base_in, base_in, lap0 - VENT_RIB)})
    for c in slots_cut["top"]:
        lid = lid.cut(c)
    for c in slots_cut["bottom"]:
        base = base.cut(c)

    base, lid = one_solid(base, "base"), one_solid(lid, "lid")
    out = job["out"]
    base.exportStep(os.path.join(out, "case-base.step"))
    lid.exportStep(os.path.join(out, "case-lid.step"))
    write_stl(base, os.path.join(out, "case-base.stl"), turn_over=False)
    write_stl(lid, os.path.join(out, "case-lid.stl"), turn_over=True)
    return {
        "size": [plan.x1 - plan.x0 + 2 * WALL, plan.y1 - plan.y0 + 2 * WALL, lid_out - base_out],
        "screw": f"{SCREW_COUNT} countersunk screws M2.5 x {length}, "
                 f"{board_bottom - tip_z:.1f} mm of thread in the base",
        "stand_in_height": NO_MODEL_HEIGHT,
    }


run(main)
