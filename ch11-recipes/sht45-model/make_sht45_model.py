#!/usr/bin/env python3
"""Write a 3D model (STEP) of Sensirion's SHT45 for its KiCad 10 footprint.

    .venv/bin/python make_sht45_model.py MODEL.step

Axes: seen from above, X to the right, Y up, Z out of the board. The board's
surface is Z = 0 and the middle of the part is X = Y = 0. A footprint's Y axis
points down, so its pad 1 at (-0.7, -0.4) is at (-0.7, +0.4) here: top left,
where figure 18 of the datasheet has pin 1.

"Page" is the page of SHT4x_datasheet_V7.3.pdf. "My choice, scaled" means that
the drawing shows the feature without a dimension, and I measured the picture.
"""

import argparse
import sys
from pathlib import Path

from build123d import (
    Align, Axis, Box, Color, Compound, Cone, Cylinder, Pos, export_step, fillet,
)

# All dimensions are in mm.

# Body
BODY_LENGTH_X = 1.5          # page 15, figure 15 (1.5 +/-0.1)
BODY_WIDTH_Y = 1.5           # page 15, figure 15 (1.5 +/-0.1)
BODY_HEIGHT = 0.54           # page 15, figure 15 (0.54 +/-0.05)

# Sensor opening: centred on the top (page 15, section 5.1), drawn as 2 circles
OPENING_TOP_DIAMETER = 0.6   # page 15, figure 15 (reference dimension)
OPENING_FLOOR_DIAMETER = 0.4 # my choice, scaled from figure 15's inner circle
OPENING_DEPTH = 0.25         # my choice

# Contacts: flush with the body's underside and with its sides
CONTACT_LENGTH_X = 0.3       # page 15, figure 15 (0.3 +/-0.1)
CONTACT_WIDTH_Y = 0.3        # page 15, figure 15 (0.3 +/-0.05)
CONTACT_HEIGHT = 0.2         # page 15, figure 15
CONTACT_PITCH_Y = 0.8        # page 15, figure 15
CONTACT_CORNER_RADIUS = 0.05 # my choice, scaled from figure 15

# Die pad: bare metal under the body, not a pin, and not to be soldered
DIE_PAD_LENGTH_X = 0.4       # page 15, figure 15 (0.4 +/-0.1)
DIE_PAD_WIDTH_Y = 1.0        # page 15, figure 15 (1 +/-0.1)
DIE_PAD_HEIGHT = 0.2         # my choice, the same as the contacts
DIE_PAD_NOTCH_RADIUS = 0.08  # my choice, scaled from figure 15
DIE_PAD_NOTCH_Y = 0.25       # my choice, scaled from figure 15

# Pin 1 mark: a filled circle (page 17, section 5.4), level with the top
MARK_DIAMETER = 0.24         # my choice, scaled from figure 15
MARK_X = -0.515              # my choice, scaled from figure 15
MARK_Y = 0.515               # my choice, scaled from figure 15
MARK_DEPTH = 0.02            # my choice

# Colours (red, green, blue)
BODY_COLOR = (0.09, 0.09, 0.10)     # my choice
CONTACT_COLOR = (0.86, 0.74, 0.45)  # my choice, for the gold finish on page 15
MARK_COLOR = (0.85, 0.85, 0.85)     # my choice

STANDING = (Align.CENTER, Align.CENTER, Align.MIN)
HANGING = (Align.CENTER, Align.CENTER, Align.MAX)


def make_contact(side_x, side_y):
    """One contact. side_x is -1 (left) or 1; side_y is -1 (bottom) or 1."""
    x = side_x * (BODY_LENGTH_X - CONTACT_LENGTH_X) / 2
    y = side_y * CONTACT_PITCH_Y / 2
    contact = Pos(x, y, 0) * Box(
        CONTACT_LENGTH_X, CONTACT_WIDTH_Y, CONTACT_HEIGHT, align=STANDING)
    # Only the two corners that face the middle of the part are round.
    upright_edges = contact.edges().filter_by(Axis.Z)
    inner_edges = [e for e in upright_edges if abs(e.center().X) < abs(x)]
    return fillet(inner_edges, CONTACT_CORNER_RADIUS)


def make_model():
    # Pins run anticlockwise from the top left (page 17, figure 18).
    contacts = {
        "pin 1": make_contact(-1, 1),
        "pin 2": make_contact(-1, -1),
        "pin 3": make_contact(1, -1),
        "pin 4": make_contact(1, 1),
    }

    die_pad = Box(DIE_PAD_LENGTH_X, DIE_PAD_WIDTH_Y, DIE_PAD_HEIGHT, align=STANDING)
    # The notch is on the side of pins 1 and 2 (page 17, figure 18).
    die_pad -= Pos(-DIE_PAD_LENGTH_X / 2, DIE_PAD_NOTCH_Y, 0) * Cylinder(
        DIE_PAD_NOTCH_RADIUS, DIE_PAD_HEIGHT, align=STANDING)

    mark = Pos(MARK_X, MARK_Y, BODY_HEIGHT) * Cylinder(
        MARK_DIAMETER / 2, MARK_DEPTH, align=HANGING)

    opening = Pos(0, 0, BODY_HEIGHT) * Cone(
        OPENING_FLOOR_DIAMETER / 2, OPENING_TOP_DIAMETER / 2, OPENING_DEPTH,
        align=HANGING)

    # Every part gets its own space in the body, so that no two parts overlap.
    body = Box(BODY_LENGTH_X, BODY_WIDTH_Y, BODY_HEIGHT, align=STANDING)
    for part in (opening, mark, die_pad, *contacts.values()):
        body -= part

    parts = []
    for label, part, color in (
        ("body", body, BODY_COLOR),
        *((name, contact, CONTACT_COLOR) for name, contact in contacts.items()),
        ("die pad", die_pad, CONTACT_COLOR),
        ("pin 1 mark", mark, MARK_COLOR),
    ):
        solid = part.solid()
        solid.label = label
        solid.color = Color(*color)
        parts.append(solid)
    return Compound(label="SHT45", children=parts)


def main():
    parser = argparse.ArgumentParser(description="Write the SHT45's 3D model.")
    parser.add_argument("step_file", type=Path, help="the STEP file to write")
    step_file = parser.parse_args().step_file

    # This also keeps a slip of the keyboard from overwriting the datasheet or
    # the footprint.
    if step_file.suffix.lower() not in (".step", ".stp"):
        parser.error(f"the name must end in .step or .stp: {step_file}")
    if not step_file.parent.is_dir():
        parser.error(f"there is no such folder: {step_file.parent}")

    if not export_step(make_model(), step_file):
        sys.exit(f"Could not write {step_file}")
    print(f"Wrote {step_file}")


if __name__ == "__main__":
    main()
