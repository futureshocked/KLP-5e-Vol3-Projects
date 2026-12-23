#!/usr/bin/env python3
"""Check a tagged version of the datalogger and make its manufacturing files.

Usage: make_release.py REPOSITORY TAG OUTPUT_FOLDER
Works on a fresh clone of the tag, so only committed work can reach the fabricator.
Exit code: 0 the files are made, 1 a check failed, 2 the script couldn't run.
"""
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKS = ["check_nets.py", "check_drc.py", "check_island.py"]
BOM_FIELDS = "Reference,Value,Footprint,${QUANTITY},Manufacturer,MPN,Supplier"
BOM_LABELS = "Designator,Value,Footprint,Quantity,Manufacturer,MPN,Supplier"


def run(*command, ok=(0,)):
    r = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    if r.returncode not in ok:
        print(f"FAILED, exit {r.returncode}: {' '.join(map(str, command[:4]))}\n{r.stdout}{r.stderr}")
        sys.exit(1)
    return r.stdout


def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main(repository, tag, output):
    out = Path(output)
    if out.exists():
        print(f"STOPPED: {out} exists. Give a new folder, so that old files can't mix with new ones.")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp, "clone")
        run("git", "clone", "--quiet", "--branch", tag, "--", Path(repository).resolve(), copy)
        commit = run("git", "-C", copy, "rev-parse", "--short=8", "HEAD").strip()
        project = next(copy.glob("*.kicad_pro"))
        schematic, board = project.with_suffix(".kicad_sch"), project.with_suffix(".kicad_pcb")
        print(f"{tag} is commit {commit}")

        run("kicad-cli", "sch", "erc", "--severity-all", "--exit-code-violations",
            "--output", tmp + "/erc.rpt", schematic)
        print("OK ERC")
        for check in CHECKS:
            run(sys.executable, HERE / check, copy)
            print("OK", check)

        run("kicad-cli", "jobset", "run", "--stop-on-error",
            "--file", next(copy.glob("*.kicad_jobset")), project)
        made = copy / "fabrication"
        run("kicad-cli", "sch", "export", "bom", "--exclude-dnp", "--fields", BOM_FIELDS, "--labels",
            BOM_LABELS, "--group-by", "Value,Footprint,MPN", "--ref-range-delimiter", "",
            "--output", made / "assembly-bom.csv", schematic)
        run("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--exclude-dnp",
            "--use-drill-file-origin", "--output", made / "assembly-positions.csv", board)

        bom = rows(made / "assembly-bom.csv")
        parts = {r for line in bom for r in line["Designator"].split(",")}
        positions = rows(made / "assembly-positions.csv")
        placed = {line["Ref"] for line in positions}
        no_mpn = [line["Designator"] for line in bom if not line["MPN"]]
        if parts != placed or no_mpn:
            print("FAIL in the BOM or the position file, but not in both:", sorted(parts ^ placed))
            print("FAIL no part number:", no_mpn)
            return 1
        jobset = [line for side in ("top", "bottom")
                  for line in rows(made / f"{project.stem}-{side}-pos.csv")]
        moved = [line["Ref"] for line in positions if line not in jobset]
        if moved:
            print("FAIL the position file disagrees with the jobset's:", moved)
            return 1
        print(f"OK {len(parts)} parts to fit, on {len(bom)} BOM lines")

        shutil.copytree(made, out)
    files = sorted(p for p in out.rglob("*") if p.is_file())
    print(f"Made {len(files)} files in {out}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    try:
        sys.exit(main(*sys.argv[1:]))
    except Exception as error:      # Python's own exit code for a crash is 1, which means a failed check here
        print(f"STOPPED: {type(error).__name__}: {error}")
        sys.exit(2)
