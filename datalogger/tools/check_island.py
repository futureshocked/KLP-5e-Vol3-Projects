#!/usr/bin/env python3
"""Check whether a KiCad 10 board still holds together without its ISLAND.

Usage: python3 check_island.py PROJECT_FOLDER

Works on a temporary copy; the project's folder is only ever read.

Exit code: 0  no net falls apart
           1  at least one net falls apart
           2  the check couldn't be made (the reason goes to stderr)
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AREA_NAME = "ISLAND"
DRC_TIMEOUT = 600  # seconds
EPSILON = 1e-6     # mm; KiCad's own resolution


class CheckError(Exception):
    """The check can't be made; the message says why."""


# --- Reading the board file -------------------------------------------------

class Node:
    """One (key value ... (child) ...) expression and its place in the text."""

    def __init__(self, start):
        self.start = start
        self.end = None
        self.atoms = []     # the key, then any plain values
        self.children = []

    @property
    def key(self):
        return self.atoms[0] if self.atoms else ""

    def all(self, key):
        return [c for c in self.children if c.key == key]

    def first(self, key):
        return next((c for c in self.children if c.key == key), None)

    def value(self, key):
        """The first value of a child: "GND" for the child (net "GND")."""
        child = self.first(key)
        return child.atoms[1] if child and len(child.atoms) > 1 else None

    def point(self, key):
        child = self.first(key)
        if child is None or len(child.atoms) < 3:
            raise CheckError(f"a {self.key} in the board file has no '{key}' position")
        return float(child.atoms[1]), float(child.atoms[2])

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


TOKEN = re.compile(r'[()]|"(?:[^"\\]|\\.)*"|[^\s()"]+', re.DOTALL)


def parse(text):
    root = None
    stack = []
    for match in TOKEN.finditer(text):
        token = match.group()
        if token == "(":
            node = Node(match.start())
            if stack:
                stack[-1].children.append(node)
            elif root is None:
                root = node
            stack.append(node)
        elif not stack:
            break
        elif token == ")":
            stack.pop().end = match.end()
        elif token[0] == '"':
            stack[-1].atoms.append(re.sub(r"\\(.)", r"\1", token[1:-1]))
        else:
            stack[-1].atoms.append(token)
    if root is None or stack or root.key != "kicad_pcb":
        raise CheckError("the board file isn't a complete KiCad board")
    return root


# --- Geometry (millimetres) -------------------------------------------------

def arc_points(start, mid, end, steps=64):
    """Points along the arc through three points."""
    (ax, ay), (bx, by), (cx, cy) = start, mid, end
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return [start, mid, end]  # the three points are in a line
    a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    ox = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
    oy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
    radius = math.hypot(ax - ox, ay - oy)
    first = math.atan2(ay - oy, ax - ox)
    to_mid = (math.atan2(by - oy, bx - ox) - first) % math.tau
    sweep = (math.atan2(cy - oy, cx - ox) - first) % math.tau
    if to_mid > sweep:
        sweep -= math.tau  # the arc runs the other way round
    return [(ox + radius * math.cos(first + sweep * i / steps),
             oy + radius * math.sin(first + sweep * i / steps))
            for i in range(steps + 1)]


def point_to_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    t = 0.0
    if length2:
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def segments_cross(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (side(a, b, c) * side(a, b, d) < 0) and (side(c, d, a) * side(c, d, b) < 0)


def segment_distance(a, b, c, d):
    if segments_cross(a, b, c, d):
        return 0.0
    return min(point_to_segment(a, c, d), point_to_segment(b, c, d),
               point_to_segment(c, a, b), point_to_segment(d, a, b))


class Area:
    """The outline of a rule area, with any cutouts."""

    def __init__(self, zone):
        self.edges = []
        for polygon in zone.all("polygon"):
            points = []
            for item in polygon.first("pts").children:
                if item.key == "xy":
                    points.append((float(item.atoms[1]), float(item.atoms[2])))
                elif item.key == "arc":
                    points += arc_points(*(item.point(k) for k in ("start", "mid", "end")))
            self.edges += zip(points, points[1:] + points[:1])
        if not self.edges:
            raise CheckError(f"the rule area {AREA_NAME} has no outline")

    def contains(self, p):
        if any(point_to_segment(p, a, b) <= EPSILON for a, b in self.edges):
            return True
        inside = False
        for (x1, y1), (x2, y2) in self.edges:
            if (y1 > p[1]) != (y2 > p[1]):
                if p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
                    inside = not inside
        return inside

    def touches(self, path, width):
        """Does a track along path, with its full copper width, touch the area?"""
        if self.contains(path[0]):
            return True
        return any(segment_distance(a, b, c, d) <= width / 2 + EPSILON
                   for a, b in zip(path, path[1:]) for c, d in self.edges)


# --- Finding and removing the island ----------------------------------------

def find_island(board):
    areas = [z for z in board.all("zone")
             if z.first("keepout") and z.value("name") == AREA_NAME]
    if not areas:
        raise CheckError(f"the board has no rule area called {AREA_NAME}")
    if len(areas) > 1:
        raise CheckError(f"the board has {len(areas)} rule areas called {AREA_NAME}")
    return areas[0]


def footprint_centre(footprint):
    """The middle of the footprint's pads.

    Not its anchor: on many connectors the anchor is pin 1, at one end.
    """
    x, y = footprint.point("at")
    pads = [pad.point("at") for pad in footprint.all("pad")]
    if not pads:
        return x, y
    xs, ys = zip(*pads)
    px, py = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    at = footprint.first("at").atoms
    angle = math.radians(float(at[3])) if len(at) > 3 else 0.0
    return (x + px * math.cos(angle) + py * math.sin(angle),
            y - px * math.sin(angle) + py * math.cos(angle))


def reference(footprint):
    for prop in footprint.all("property"):
        if prop.atoms[1:2] == ["Reference"] and len(prop.atoms) > 2:
            return prop.atoms[2]
    return "(no reference)"


def natural(name):
    """Sort key that puts C9 before C10."""
    return [(int(s), "") if s.isdecimal() else (-1, s) for s in re.split(r"(\d+)", name)]


def island_items(board, area):
    """The footprints, vias and tracks that go with the island."""
    doomed = []
    for item in board.children:
        if item.key == "footprint":
            gone = area.contains(footprint_centre(item))
        elif item.key == "via":
            gone = area.contains(item.point("at"))
        elif item.key == "segment":
            path = [item.point("start"), item.point("end")]
            gone = area.touches(path, float(item.value("width")))
        elif item.key == "arc":
            path = arc_points(item.point("start"), item.point("mid"), item.point("end"))
            gone = area.touches(path, float(item.value("width")))
        else:
            continue
        if gone:
            doomed.append(item)
    return doomed


def without_island(text, zone, doomed):
    """The board's text without the doomed items.

    Zone fills must not cross the missing island either, so the rule area is
    made to keep them out on every copper layer, in case it doesn't already.
    """
    changes = [(item.start, item.end, "") for item in doomed]
    pour = zone.first("keepout").first("copperpour")
    layers = zone.first("layers") or zone.first("layer")
    if pour is None or layers is None:
        raise CheckError(f"the rule area {AREA_NAME} has no layers or zone fill setting")
    changes.append((pour.start, pour.end, "(copperpour not_allowed)"))
    changes.append((layers.start, layers.end, '(layers "*.Cu")'))
    for start, end, new in sorted(changes, reverse=True):
        text = text[:start] + new + text[end:]
    return text


# --- KiCad ------------------------------------------------------------------

def report_all_unconnected(project_file):
    """Make sure the copy's settings don't tell the DRC to skip this test."""
    try:
        settings = json.loads(project_file.read_text(encoding="utf-8"))
        severities = (settings.setdefault("board", {})
                      .setdefault("design_settings", {})
                      .setdefault("rule_severities", {}))
        severities["unconnected_items"] = "error"
    except (ValueError, AttributeError, TypeError) as error:
        raise CheckError(f"can't read {project_file.name}: {error}")
    project_file.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def unconnected_items(board_file, report):
    """Refill the zones, run the DRC and return its unconnected items."""
    command = ["kicad-cli", "pcb", "drc", "--refill-zones", "--severity-all",
               "--format", "json", "--output", str(report), str(board_file)]
    try:
        run = subprocess.run(command, cwd=board_file.parent, capture_output=True,
                             text=True, errors="replace", timeout=DRC_TIMEOUT)
    except FileNotFoundError:
        raise CheckError("kicad-cli isn't installed, or isn't on the PATH")
    except subprocess.TimeoutExpired:
        raise CheckError(f"the DRC didn't finish in {DRC_TIMEOUT} seconds")
    if run.returncode != 0 or not report.is_file():
        output = " ".join((run.stderr + " " + run.stdout).split())
        raise CheckError(f"kicad-cli couldn't run the DRC (exit code {run.returncode}): "
                         f"{output or 'no message'}")
    return json.loads(report.read_text(encoding="utf-8"))["unconnected_items"]


def nets_of(violations, board):
    """Group unconnected items by net: {net name: [violation, ...]}."""
    net_by_uuid = {}
    for node in board.walk():
        uuid, net = node.value("uuid"), node.value("net")
        if uuid and net:
            net_by_uuid[uuid] = net.replace("{slash}", "/")
    nets = {}
    for violation in violations:
        names = {net_by_uuid.get(item["uuid"]) for item in violation["items"]} - {None}
        if len(names) != 1:
            raise CheckError("can't tell which net this DRC result belongs to: "
                             + describe(violation))
        nets.setdefault(names.pop(), []).append(violation)
    return nets


def describe(violation):
    return " / ".join(f'{item["description"]} at ({item["pos"]["x"]:g}, {item["pos"]["y"]:g})'
                      for item in violation["items"])


# --- The check --------------------------------------------------------------

def find_project(folder):
    if not folder.is_dir():
        raise CheckError(f"{folder} isn't a folder")
    projects = sorted(folder.glob("*.kicad_pro"))
    if len(projects) != 1:
        raise CheckError(f"{folder} has {len(projects)} .kicad_pro files; it must have one")
    if not projects[0].with_suffix(".kicad_pcb").is_file():
        raise CheckError(f"{folder} has no board called {projects[0].stem}.kicad_pcb")
    return projects[0].name


def check(folder):
    """Return the references of the removed parts, and the broken nets."""
    project_name = find_project(folder)
    with tempfile.TemporaryDirectory(prefix="check_island_") as temp:
        # copyfile leaves permissions behind, so a read-only project works too.
        copy = Path(temp) / "project"
        shutil.copytree(folder, copy, copy_function=shutil.copyfile,
                        ignore=shutil.ignore_patterns(".git", "*-backups", "~*.lck"),
                        ignore_dangling_symlinks=True)
        os.chmod(copy, 0o700)
        project_file = copy / project_name
        board_file = project_file.with_suffix(".kicad_pcb")
        report_all_unconnected(project_file)

        text = board_file.read_text(encoding="utf-8")
        board = parse(text)
        if board.first("net"):
            raise CheckError("the board is in an older format; save it in KiCad 10 first")

        already = unconnected_items(board_file, Path(temp) / "before.json")
        if already:
            names = ", ".join(sorted(nets_of(already, board), key=natural))
            raise CheckError(f"the board already has unconnected items, on: {names}")

        zone = find_island(board)
        doomed = island_items(board, Area(zone))
        text = without_island(text, zone, doomed)
        board_file.write_text(text, encoding="utf-8")

        broken = unconnected_items(board_file, Path(temp) / "after.json")
        parts = [reference(item) for item in doomed if item.key == "footprint"]
        return sorted(parts, key=natural), nets_of(broken, parse(text))


def main():
    parser = argparse.ArgumentParser(
        description=f"Check whether a KiCad board still holds together without its {AREA_NAME}.")
    parser.add_argument("project", type=Path, help="the project's folder")
    folder = parser.parse_args().project

    # Python's own exit code for a crash is 1, which here means "a net falls
    # apart". So every failure, expected or not, has to end as a 2.
    try:
        parts, nets = check(folder)
        print(f"Removed parts ({len(parts)}): {', '.join(parts) or 'none'}")
        for name in sorted(nets, key=natural):
            print(f"Net {name} falls apart: "
                  + "; ".join(describe(violation) for violation in nets[name]))
        if not nets:
            print("No net falls apart.")
        sys.stdout.flush()
    except CheckError as error:
        print(f"Check not made: {error}", file=sys.stderr)
        return 2
    except Exception as error:
        print(f"Check not made: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    return 1 if nets else 0


if __name__ == "__main__":
    sys.exit(main())
