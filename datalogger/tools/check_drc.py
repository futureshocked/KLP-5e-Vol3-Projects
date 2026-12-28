#!/usr/bin/env python3
"""Run the datalogger's DRC and read the report: violations, exclusions, and proof that the rules loaded.

Usage: check_drc.py PROJECT_FOLDER
Both runs work on temporary copies. Your project is only read.
Exit code: 0 clean, 1 something needs attention, 2 the check couldn't be made.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

# The exclusions you have reviewed: the type, and the two items it names.
REVIEWED = Counter(
    ("hole_clearance", f"Pad {pad} [GND] of J1", "NPTH pad of J1")
    for pad in ("A1", "A12", "B1", "B12"))
# Rev B's radio module, U7: two lines of its outline cross the board's edge.
REVIEWED_RADIO = Counter({("silk_edge_clearance", "Segment", "Segment of U7"): 2})

# A track that breaks rule 2a. If the DRC doesn't report it, the rules file
# didn't load.
PLANT = """\t(segment
\t\t(start 138.5 83)
\t\t(end 139.5 83)
\t\t(width 0.15)
\t\t(layer "B.Cu")
\t\t(net "/mcu/NRST")
\t\t(uuid "00000000-0000-4000-8000-000000000001")
\t)
"""
PLANT_RULE = "2a Top bridge"

# The checks that KiCad leaves switched off in a new project. A check that is
# off finds nothing and says nothing, so any other one is a fault.
OFF = {"footprint_filters_mismatch", "footprint_type_mismatch",
       "missing_courtyard", "track_not_centered_on_via",
       "tuning_profile_track_geometries"}


def drc(folder, plant=None):
    boards = list(Path(folder).glob("*.kicad_pcb"))
    if len(boards) != 1:
        print(f"NOT CHECKED: {len(boards)} board files in {folder}")
        sys.exit(2)
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(folder, tmp + "/copy", ignore=shutil.ignore_patterns(".git", "*.kicad_prl"))
        board = Path(tmp, "copy", boards[0].name)
        if plant:
            text = board.read_text(encoding="utf-8")
            end = text.rindex(")")
            board.write_text(text[:end] + plant + text[end:], encoding="utf-8")
        run = subprocess.run(["kicad-cli", "pcb", "drc", "--refill-zones", "--schematic-parity",
                              "--severity-all", "--format", "json", "--output", tmp + "/drc.json",
                              str(board)], capture_output=True, text=True)
        if run.returncode:
            print("NOT CHECKED: kicad-cli failed:", run.stderr.strip())
            sys.exit(2)
        return json.loads(Path(tmp, "drc.json").read_text(encoding="utf-8"))


def key(violation):
    names = sorted(i["description"].split(" on ")[0] for i in violation["items"])
    return (violation["type"], *sorted(names, key=lambda n: n.startswith("NPTH")))


def show(label, items):
    print(f"{'FAIL' if items else 'OK'} {label}: {len(items)}")
    for v in items:
        print(f"     {v['severity']}: {v['description']}")
        for i in v["items"]:
            print(f"       {i['description']}")
    return len(items)


def main(folder):
    planted = drc(folder, PLANT)
    if not any(PLANT_RULE in v["description"] for v in planted["violations"]):
        print(f"FAIL the planted track didn't break rule {PLANT_RULE}: is the rules file loaded?")
        return 1
    print("OK the rules file is loaded")

    report = drc(folder)
    off = {c["key"] for c in report["ignored_checks"]} - OFF
    print(f"{'FAIL' if off else 'OK'} checks switched off in this project: {', '.join(sorted(off)) or 'none'}")
    excluded = [v for v in report["violations"] if v.get("excluded")]
    live = [v for v in report["violations"] if not v.get("excluded")]
    faults = show("violations", live)
    faults += show("unconnected items", report["unconnected_items"])
    faults += show("differences from the schematic", report["schematic_parity"])
    board = next(Path(folder).glob("*.kicad_pcb")).read_text(encoding="utf-8")
    reviewed = REVIEWED + REVIEWED_RADIO if '(property "Reference" "U7"' in board else REVIEWED
    found = Counter(key(v) for v in excluded)
    new, lost = found - reviewed, reviewed - found
    print(f"{'FAIL' if new or lost else 'OK'} exclusions: {len(excluded)}, {sum(reviewed.values())} reviewed")
    for label, items in (("not reviewed", new), ("reviewed, but gone", lost)):
        for k in items:
            print(f"     {label}: {k[0]}, {', '.join(k[1:])}")
    return 1 if faults or off or new or lost else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    try:
        sys.exit(main(sys.argv[1]))
    except Exception as error:      # Python's own exit code for a crash is 1, which means a fault here
        print(f"NOT CHECKED: {type(error).__name__}: {error}")
        sys.exit(2)
