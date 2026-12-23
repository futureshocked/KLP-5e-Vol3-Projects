#!/usr/bin/env python3
"""Leave test points (TP...) and mounting holes (MP...) out of the BOM and the position files.

Usage: mark_copper_only.py PROJECT_FOLDER [--write]
They are copper on the board: nobody buys them and no machine places them. The script changes
the schematic symbols and the footprints on the board, so that the two still agree.
Without --write, it only lists what it would change.
Exit code: 0 done, 2 stopped without changing anything.
"""
import re
import sys
from pathlib import Path

from kicad_text import load, parse

COPPER_ONLY = re.compile(r"(TP|MP)\d+")


def schematic_edits(sheet):
    """One edit is (reference, start, end, new text)."""
    for s in sheet.all("symbol"):
        if COPPER_ONLY.fullmatch(s.prop("Reference") or ""):
            for name in ("in_bom", "in_pos_files"):
                flag = s.one(name)
                if flag[1] == "yes":
                    yield s.prop("Reference"), flag.start, flag.end, f"({name} no)"


def board_edits(board):
    for f in board.all("footprint"):
        if COPPER_ONLY.fullmatch(f.prop("Reference") or ""):
            attr = f.one("attr")
            have = attr[1:] if attr else []
            want = [w for w in ("exclude_from_pos_files", "exclude_from_bom")
                    if w not in have]
            new = f"(attr {' '.join(want + have)})"
            if want and attr:
                yield f.prop("Reference"), attr.start, attr.end, new
            elif want:                                  # no attributes yet
                after = f.one("units").end
                yield f.prop("Reference"), after, after, "\n\t\t" + new


def main(folder, write):
    locks = list(Path(folder).glob("~*.lck"))
    if locks:
        print("STOPPED: close the project in KiCad first. Lock files:", ", ".join(p.name for p in locks))
        return 2
    new_texts = {}
    for path in sorted([*Path(folder).glob("*.kicad_sch"), *Path(folder).glob("*.kicad_pcb")]):
        text, top = load(path)
        find = board_edits if path.suffix == ".kicad_pcb" else schematic_edits
        edits = sorted(find(top), key=lambda e: e[1], reverse=True)      # last first
        for ref, start, end, new in edits:
            text = text[:start] + new + text[end:]
        if edits:
            parse(text)                                                  # still a complete file?
            new_texts[path] = text
            refs = sorted({e[0] for e in edits}, key=lambda r: (r[:2], int(r[2:])))
            print(f"{path.name}: {', '.join(refs)}")
    if not new_texts:
        print("Nothing to change")
    elif not write:
        print("Nothing written. Add --write to make these changes.")
    else:
        for path, text in new_texts.items():
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        print(f"Wrote {len(new_texts)} files. Now run the ERC, and the DRC with schematic parity.")
    return 0


if __name__ == "__main__":
    if not 2 <= len(sys.argv) <= 3 or sys.argv[2:] not in ([], ["--write"]):
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], "--write" in sys.argv))
