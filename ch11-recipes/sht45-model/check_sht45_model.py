#!/usr/bin/env python3
"""Check a 3D model (STEP) of the SHT45 against its KiCad footprint.

    .venv/bin/python check_sht45_model.py MODEL.step FOOTPRINT.kicad_mod

Everything is measured on the solids in the STEP file. Names and colours in the
file are not used, and nothing is taken from make_sht45_model.py. The model is
judged as KiCad shows it with no offset and no rotation.

How the parts are told apart: the solid with the largest volume is the body.
Of the others, those that reach the model's underside are metal, and those that
reach only its top are marks.

Exit code: 0 if every test passes, 1 if one fails, 2 if the check couldn't be
made.
"""

import argparse
import math
import re
import sys
from collections import namedtuple
from pathlib import Path

# From SHT4x_datasheet_V7.3.pdf, page 15, figure 15, in mm.
DATASHEET_SIZE = (1.5, 1.5, 0.54)
DATASHEET_DIE_PAD = (0.4, 1.0)

TOLERANCE = 0.01    # mm, my choice: far less than the package's own tolerances
MARK_MARGIN = 0.1   # mm, my choice: how much nearer to pad 1 the mark must be

# A rectangle seen from above, in the model's axes (Y up).
Rect = namedtuple("Rect", "x0 y0 x1 y1")
Pad = namedtuple("Pad", "number rect")


class CannotCheck(Exception):
    """The check couldn't be made; the message is the reason."""


# --- The footprint -----------------------------------------------------------

def parse_s_expression(text):
    """Turn KiCad's file format into nested lists of strings."""
    root = []
    stack = [root]
    for token in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', text):
        if token == "(":
            new = []
            stack[-1].append(new)
            stack.append(new)
        elif token == ")":
            stack.pop()
            if not stack:
                raise CannotCheck("the footprint has a ')' too many")
        else:
            stack[-1].append(token[1:-1] if token[0] == '"' else token)
    if len(stack) != 1:
        raise CannotCheck("the footprint is cut short: a ')' is missing")
    return root


def read_pads(path):
    try:
        root = parse_s_expression(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise CannotCheck(f"can't read the footprint: {error}")
    if len(root) != 1 or not root[0] or root[0][0] != "footprint":
        raise CannotCheck(f"not a KiCad footprint: {path}")

    pads = []
    for item in root[0]:
        if not isinstance(item, list) or not item or item[0] != "pad":
            continue
        number, shape = item[1], item[3]
        fields = {f[0]: f[1:] for f in item[4:] if isinstance(f, list) and f}
        if not {"F.Cu", "*.Cu"} & set(fields["layers"]):
            continue
        x, y, *angle = map(float, fields["at"])
        width, height = map(float, fields["size"])
        angle = angle[0] % 180 if angle else 0
        if shape not in ("rect", "roundrect") or angle not in (0, 90):
            raise CannotCheck(
                f"pad {number} isn't an upright rectangle; I can't compare it")
        if angle == 90:
            width, height = height, width
        y = -y  # a footprint's Y axis points down, a model's points up
        pads.append(Pad(number, Rect(x - width / 2, y - height / 2,
                                     x + width / 2, y + height / 2)))
    if [pad.number for pad in pads].count("1") != 1:
        raise CannotCheck("the footprint doesn't have exactly one pad 1")
    return sorted(pads)


# --- The model ---------------------------------------------------------------

def read_solids(path):
    if not path.is_file():
        raise CannotCheck(f"there is no such STEP file: {path}")
    try:
        from build123d import import_step
    except ImportError as error:
        raise CannotCheck(f"build123d isn't available ({error}); "
                          "run me with .venv/bin/python")
    try:
        solids = list(import_step(path).solids())
    except Exception as error:
        raise CannotCheck(f"can't read {path} as STEP: {error}")
    if len(solids) < 2:
        raise CannotCheck(f"{path} has {len(solids)} solid(s), so I can't tell "
                          "the contacts and the mark from the body")
    return solids


def bottom_rect(solid, z):
    """The rectangle around the solid's flat faces at height z, or None."""
    boxes = [face.bounding_box() for face in solid.faces()]
    boxes = [b for b in boxes
             if abs(b.min.Z - z) <= TOLERANCE and abs(b.max.Z - z) <= TOLERANCE]
    if not boxes:
        return None
    return Rect(min(b.min.X for b in boxes), min(b.min.Y for b in boxes),
                max(b.max.X for b in boxes), max(b.max.Y for b in boxes))


class Model:
    def __init__(self, solids):
        boxes = [solid.bounding_box() for solid in solids]
        self.low = [min(getattr(b.min, axis) for b in boxes) for axis in "XYZ"]
        self.high = [max(getattr(b.max, axis) for b in boxes) for axis in "XYZ"]
        self.size = [h - l for l, h in zip(self.low, self.high)]

        body = max(range(len(solids)), key=lambda i: solids[i].volume)
        self.metal = []  # the rectangle that each metal part puts on the board
        self.marks = []  # the middle of each mark
        for i, (solid, box) in enumerate(zip(solids, boxes)):
            if i == body:
                continue
            if abs(box.min.Z - self.low[2]) <= TOLERANCE:
                rect = bottom_rect(solid, self.low[2])
                if rect:
                    self.metal.append(rect)
            elif abs(box.max.Z - self.high[2]) <= TOLERANCE:
                self.marks.append(((box.min.X + box.max.X) / 2,
                                   (box.min.Y + box.max.Y) / 2))


# --- The tests: each returns (passed, what was measured) ---------------------

def overlaps(a, b):
    return (min(a.x1, b.x1) - max(a.x0, b.x0) > TOLERANCE
            and min(a.y1, b.y1) - max(a.y0, b.y0) > TOLERANCE)


def is_inside(inner, outer):
    return (inner.x0 >= outer.x0 - TOLERANCE and inner.x1 <= outer.x1 + TOLERANCE
            and inner.y0 >= outer.y0 - TOLERANCE
            and inner.y1 <= outer.y1 + TOLERANCE)


def is_die_pad(rect):
    """The bare metal in the middle, which the footprint has no pad for."""
    expected = (-DATASHEET_DIE_PAD[0] / 2, -DATASHEET_DIE_PAD[1] / 2,
                DATASHEET_DIE_PAD[0] / 2, DATASHEET_DIE_PAD[1] / 2)
    return all(abs(a - b) <= TOLERANCE for a, b in zip(rect, expected))


def test_size(model, pads):
    passed = all(abs(measured - expected) <= TOLERANCE
                 for measured, expected in zip(model.size, DATASHEET_SIZE))
    return passed, ("{:.3f} x {:.3f} x {:.3f} mm".format(*model.size)
                    + "; the datasheet has {} x {} x {}".format(*DATASHEET_SIZE))


def test_stands_on_board(model, pads):
    z = model.low[2]
    if abs(z) <= TOLERANCE:
        return True, f"its underside is at Z = {abs(z):.3f} mm"
    where = "above" if z > 0 else "below"
    return False, f"its underside is {abs(z):.3f} mm {where} the board's surface"


def test_contacts(model, pads):
    problems = []
    for pad in pads:
        on_pad = [m for m in model.metal if overlaps(m, pad.rect)]
        if len(on_pad) != 1:
            problems.append(f"pad {pad.number} has {len(on_pad)} contacts")
        elif not is_inside(on_pad[0], pad.rect):
            problems.append(f"the contact on pad {pad.number} sticks out of it")
    stray = [m for m in model.metal if not is_die_pad(m)
             and not any(overlaps(m, pad.rect) for pad in pads)]
    if stray:
        problems.append(f"{len(stray)} contact(s) on no pad")
    if problems:
        return False, "; ".join(problems)
    note = ""
    if any(is_die_pad(m) for m in model.metal):
        note = " (and the die pad, which has no pad)"
    return True, (f"pads {', '.join(pad.number for pad in pads)} have one contact "
                  f"each, inside the pad{note}")


def test_pin_1_mark(model, pads):
    if len(model.marks) != 1:
        return False, f"found {len(model.marks)} marks on the top, not 1"
    x, y = model.marks[0]
    distances = sorted(
        (math.hypot(x - (pad.rect.x0 + pad.rect.x1) / 2,
                    y - (pad.rect.y0 + pad.rect.y1) / 2), pad.number)
        for pad in pads)
    nearest = distances[0][1]
    clear = len(distances) < 2 or distances[1][0] - distances[0][0] >= MARK_MARGIN
    where = f"the mark is at X = {x:.3f}, Y = {y:.3f} (Y up)"
    if not clear:
        return False, (f"{where}, about as near to pad {distances[1][1]} "
                       f"as to pad {nearest}")
    return nearest == "1", f"{where}, nearest to pad {nearest}"


TESTS = (
    ("size is the datasheet's", test_size),
    ("stands on the board", test_stands_on_board),
    ("one contact on each pad", test_contacts),
    ("pin 1 mark at pad 1", test_pin_1_mark),
)


def main():
    parser = argparse.ArgumentParser(
        description="Check the SHT45's 3D model against its footprint.")
    parser.add_argument("step_file", type=Path)
    parser.add_argument("footprint", type=Path)
    args = parser.parse_args()  # exits with 2 if an argument is wrong

    try:
        pads = read_pads(args.footprint)
        model = Model(read_solids(args.step_file))
        results = [(name, *test(model, pads)) for name, test in TESTS]
    except CannotCheck as reason:
        print(f"CANNOT CHECK: {reason}", file=sys.stderr)
        return 2
    except Exception as error:
        # Python would exit with 1 here, which would say that a test failed.
        print(f"CANNOT CHECK: {type(error).__name__}: {error}", file=sys.stderr)
        return 2

    for number, (name, passed, detail) in enumerate(results, 1):
        print(f"{'PASS' if passed else 'FAIL'}  {number}. {name}: {detail}")
    return 0 if all(passed for _, passed, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
