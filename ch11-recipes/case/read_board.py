#!/usr/bin/env python3
"""Read a KiCad board with pcbnew and write what the case needs as JSON.

Called by make_case.py, always on a copy of the project: opening a board can
make KiCad write files beside it.

    read_board.py BOARD.kicad_pcb OUT.json

Coordinates are written as in the STEP export: millimetres, Y pointing up
(KiCad's own Y points down).
"""
import json
import sys

import pcbnew

# Connectors that need an opening. The spec names them.
CONNECTORS = ("J1", "J2", "J3")

# Pads that only hold a connector down. They say nothing about which way it faces.
SHELL_PADS = ("MP", "SH", "S")


def mm(v):
    return pcbnew.ToMM(v)


def box(rect):
    """[x0, y0, x1, y1] with Y up."""
    return [mm(rect.GetLeft()), -mm(rect.GetBottom()), mm(rect.GetRight()), -mm(rect.GetTop())]


def join(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def body_box(fp):
    """The outline of the part: its drawing on the Fab layer, and its pads."""
    fab = pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab
    boxes = [box(g.GetBoundingBox()) for g in fp.GraphicalItems()
             if g.GetLayer() == fab and isinstance(g, pcbnew.PCB_SHAPE)]
    boxes += [box(p.GetBoundingBox()) for p in fp.Pads()]
    return join(boxes) if boxes else None


def courtyard_box(fp):
    poly = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    return box(poly.BBox()) if poly.OutlineCount() else None


def mating_side(fp):
    """The side a horizontal connector faces: away from its row of signal pads."""
    pads = [p.GetPosition() for p in fp.Pads()
            if p.GetNumber() and not p.GetNumber().upper().startswith(SHELL_PADS)]
    if not pads:
        return None
    b = body_box(fp)
    dx = (b[0] + b[2]) / 2 - sum(mm(p.x) for p in pads) / len(pads)
    dy = (b[1] + b[3]) / 2 + sum(mm(p.y) for p in pads) / len(pads)
    if abs(dx) > abs(dy):
        return "+x" if dx > 0 else "-x"
    return "+y" if dy > 0 else "-y"


def main(board_path, out_path):
    board = pcbnew.LoadBoard(board_path)
    if board is None:
        raise RuntimeError("pcbnew could not load the board")

    outline = pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outline, False) or not outline.OutlineCount():
        raise RuntimeError("the board has no closed outline on Edge.Cuts")

    parts, holes = {}, []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in parts:
            raise RuntimeError(f"two footprints are called {ref!r}")
        pos = fp.GetPosition()
        paste = any(p.IsOnLayer(pcbnew.F_Paste) or p.IsOnLayer(pcbnew.B_Paste) for p in fp.Pads())
        parts[ref] = {
            "value": fp.GetValue(),
            "side": "bottom" if fp.IsFlipped() else "top",
            "x": mm(pos.x), "y": -mm(pos.y),
            "body": body_box(fp),
            "courtyard": courtyard_box(fp) or body_box(fp),
            # Test points and mounting holes: copper only, nothing is soldered on.
            "bare": bool(fp.IsExcludedFromBOM() and fp.IsExcludedFromPosFiles()
                         and not paste and not len(fp.Models())),
        }
        if ref in CONNECTORS:
            parts[ref]["faces"] = mating_side(fp)
        if "MountingHole" in fp.GetFPIDAsString():
            drilled = [p for p in fp.Pads() if p.GetDrillSize().x > 0]
            if drilled:
                p = max(drilled, key=lambda q: q.GetDrillSize().x)
                holes.append({
                    "ref": ref,
                    "x": mm(p.GetPosition().x), "y": -mm(p.GetPosition().y),
                    "drill": mm(min(p.GetDrillSize().x, p.GetDrillSize().y)),
                    # The copper ring around the hole is the area kept free for a post.
                    "land": mm(max(max(q.GetSize().x, q.GetSize().y) for q in fp.Pads())),
                })

    with open(out_path, "w") as f:
        json.dump({
            "outline": box(outline.BBox()),
            "thickness": mm(board.GetDesignSettings().GetBoardThickness()),
            "parts": parts,
            "holes": sorted(holes, key=lambda h: h["ref"]),
        }, f, indent=1)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:3])
    except Exception as e:
        sys.exit(f"{type(e).__name__}: {e}")
