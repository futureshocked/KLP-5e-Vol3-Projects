#!/usr/bin/env python3
"""Make a 3D-printed case for a KiCad 10 board, and check it.

    python3 make_case.py PROJECT_FOLDER OUTPUT_FOLDER

Writes case-base.step, case-lid.step, case-base.stl and case-lid.stl.
The project's folder is only read: all work is done on a temporary copy.

Exit code: 0 every test passes, 1 a test fails, 2 the case couldn't be made.

The dimensions of the case are at the top of build_case.py, those of the check at
the top of check_case.py, and those that both use at the top of case_common.py.

FreeCAD is found as `freecadcmd`, or as the Flatpak org.freecad.FreeCAD. To use
another one, put its command in the environment variable FREECADCMD.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---- Dimensions, in mm ------------------------------------------------------
# After the real check, it runs again with the board moved. Each of these must fail.
TEST_MOVES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
# -----------------------------------------------------------------------------

TIMEOUT = 900              # seconds, for each program that is started
FLATPAK_ID = "org.freecad.FreeCAD"
HERE = Path(__file__).resolve().parent
OUTPUTS = ("case-base.step", "case-lid.step", "case-base.stl", "case-lid.stl")


class CaseError(Exception):
    pass


def start(command, **kw):
    try:
        return subprocess.run([str(c) for c in command], stdin=subprocess.DEVNULL, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT, **kw)
    except FileNotFoundError:
        raise CaseError(f"{command[0]} isn't installed")
    except subprocess.TimeoutExpired:
        raise CaseError(f"{command[0]} didn't finish in {TIMEOUT} s")


def tail(text, lines=8):
    return "\n".join(text.strip().splitlines()[-lines:])


def find_board(project):
    if not project.is_dir():
        raise CaseError(f"{project} isn't a folder")
    boards = sorted(project.glob("*.kicad_pcb"))
    if len(boards) > 1:
        boards = [b for b in boards if b.with_suffix(".kicad_pro").exists()]
    if len(boards) != 1:
        raise CaseError(f"{project} has {len(boards) or 'no'} boards to choose from; it needs one .kicad_pcb")
    return boards[0]


def freecad_command(work, job_file):
    if os.environ.get("FREECADCMD"):
        return shlex.split(os.environ["FREECADCMD"])
    for name in ("freecadcmd", "FreeCADCmd"):
        if shutil.which(name):
            return [name]
    if shutil.which("flatpak") and start(["flatpak", "info", FLATPAK_ID]).returncode == 0:
        # A Flatpak sees neither /tmp nor our environment unless it's told to.
        return ["flatpak", "run", f"--filesystem={work}", f"--filesystem={HERE}:ro",
                f"--env=CASE_JOB={job_file}", "--env=PYTHONDONTWRITEBYTECODE=1",
                "--command=freecadcmd", FLATPAK_ID]
    raise CaseError("FreeCAD isn't installed")


def freecad(work, script, job, name="job"):
    """Run one of the scripts in FreeCAD. `name` keeps runs at the same time apart."""
    job_file, result = work / f"{name}.json", work / f"{name}-result.json"
    job_file.write_text(json.dumps({**job, "result": str(result)}))
    env = {**os.environ, "CASE_JOB": str(job_file), "PYTHONDONTWRITEBYTECODE": "1"}
    run = start(freecad_command(work, job_file) + [HERE / script], env=env, cwd=work)
    if not result.exists():
        raise CaseError(f"FreeCAD stopped in {script}: {tail(run.stdout) or 'it gave no message'}")
    answer = json.loads(result.read_text())
    if "error" in answer:
        raise CaseError(answer["error"] + ("\n" + answer["trace"] if "trace" in answer else ""))
    return answer


def read_board(board, work):
    out = work / "board.json"
    run = start([sys.executable, HERE / "read_board.py", board, out])
    if run.returncode or not out.exists():
        raise CaseError(f"pcbnew couldn't read {board.name}: {tail(run.stdout)}")
    return json.loads(out.read_text())


def export_step(board, work, data):
    """Export the board's 3D model, and find out which parts are missing from it."""
    step = work / "board.step"
    run = start(["kicad-cli", "pcb", "export", "step", "--force", "--user-origin", "0x0mm",
                 "--output", step, board])
    if run.returncode or not step.exists():
        raise CaseError(f"kicad-cli couldn't export the board: {tail(run.stdout)}")
    # kicad-cli succeeds even when models are missing. The STEP file names each part in it.
    inside = set(re.findall(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\s*\(\s*'[^']*'\s*,\s*'([^']*)'",
                            step.read_text(errors="replace")))
    failed = set(re.findall(r"Could not add 3D model for (.+?)\.?\s*$", run.stdout, re.M))
    data["no_model"] = sorted(r for r in data["parts"] if r not in inside)
    data["stand_in"] = sorted(r for r in data["parts"]
                              if r in failed or (r not in inside and not data["parts"][r]["bare"]))
    return step


def natural(ref):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", ref)]


def show_missing(data, height):
    for ref in sorted(data["stand_in"], key=natural):
        p = data["parts"][ref]
        x0, y0, x1, y1 = p["body"]
        print(f"NO 3D MODEL: {ref} ({p['value']}). A block of {x1 - x0:.1f} x {y1 - y0:.1f} x "
              f"{height:.1f} mm takes its place; the height is assumed.")
    bare = sorted((r for r in data["no_model"] if r not in data["stand_in"]), key=natural)
    if bare:
        print("No 3D model, bare copper with no part on it: " + ", ".join(bare))


def show_tests(run):
    for i, t in enumerate(run["tests"], 1):
        detail = t["note"]
        if t["bad"]:
            more = len(t["bad"]) - 3
            detail = "; ".join(t["bad"][:3]) + (f"; and {more} more" if more > 0 else "")
        print(f"  {'FAIL' if t['bad'] else 'PASS'}  {i}. {t['name']}: {detail}")
    return not any(t["bad"] for t in run["tests"])


def main(argv):
    if len(argv) != 2:
        raise CaseError("usage: make_case.py PROJECT_FOLDER OUTPUT_FOLDER")
    project, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    board = find_board(project)
    if out == project or project in out.parents:
        raise CaseError("the output folder is inside the project's folder, which must not change")

    with tempfile.TemporaryDirectory(prefix="make_case_") as tmp:
        work = Path(tmp).resolve()
        copy = work / "project"
        shutil.copytree(project, copy, ignore=shutil.ignore_patterns(".git", "*-backups", "*.lck"))
        copied_board = copy / board.name
        made = work / "made"
        made.mkdir()

        data = read_board(copied_board, work)
        job = {"board": data, "board_step": str(export_step(copied_board, work, data)), "out": str(made)}
        case = freecad(work, "build_case.py", job, "build")
        try:
            out.mkdir(parents=True, exist_ok=True)
            for name in OUTPUTS:
                shutil.copyfile(made / name, out / name)
        except OSError as e:
            raise CaseError(f"can't write the case: {e}")

        print("Case for {}: {:.1f} x {:.1f} x {:.1f} mm, in {}".format(board.name, *case["size"], out))
        print(f"Screws: {case['screw']}")
        show_missing(data, case["stand_in_height"])

        try:
            # The checks don't depend on each other, so each gets a FreeCAD of its own.
            moves = [(0.0, 0.0, 0.0), *TEST_MOVES]
            with ThreadPoolExecutor(min(len(moves), os.cpu_count() or 1)) as pool:
                runs = list(pool.map(
                    lambda i: freecad(work, "check_case.py", {**job, "move": moves[i]}, f"check{i}"),
                    range(len(moves))))
        except CaseError as e:
            print(f"\nFAIL  The case was made, but the check couldn't run: {e}")
            return 1

    print("\nCheck:")
    good = show_tests(runs[0])
    for run in runs[1:]:
        where = ", ".join(f"{v:+g} mm in {a}" for a, v in zip("XYZ", run["move"]) if v)
        print(f"\nThe same check with the board moved {where}. It has to fail:")
        if show_tests(run):
            print("  The check did NOT notice that the board moved, so it can't be trusted.")
            good = False
    print("\nResult: " + ("every test passes; with the board moved, the check fails as it should."
                          if good else "a test failed."))
    return 0 if good else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except CaseError as e:
        print(f"The case couldn't be made: {e}\nNo case was written.", file=sys.stderr)
        sys.exit(2)
