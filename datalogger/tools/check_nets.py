#!/usr/bin/env python3
"""Check the datalogger's I2C bus and serial links against the pin tables in the datasheets.

Usage: check_nets.py PROJECT_FOLDER
Works on a temporary copy. Your project is only read.
Exit code: 0 every group is wired as listed, 1 a fault was found, 2 the check couldn't be made.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from kicad_text import load

# Each group is one connection, and its first pin is the reference.
# The pins come from the datasheets, not from the schematic.
GROUPS = {
    # PB9, then SDA, SDA, SDI on the three chips
    "I2C data": ["U3.46", "U4.5", "U5.1", "U6.3", "J2.3", "J3.3"],
    # PB8, then SCL, SCL, SCK
    "I2C clock": ["U3.45", "U4.6", "U5.2", "U6.4", "J2.4", "J3.4"],
    "serial, bridge to MCU": ["U1.30", "U3.11"],   # TXD to LPUART1_RX
    "serial, MCU to bridge": ["U3.10", "U1.2"],    # LPUART1_TX to RXD
}
# Rev B adds the radio module, U7.
RADIO = {
    "radio, MCU to module": ["U3.22", "U7.30"],    # USART3_TX to RXD0
    "radio, module to MCU": ["U7.31", "U3.25"],    # TXD0 to USART3_RX
}
SERIES_LIMIT = 1000      # ohms: a fitted resistor up to this value counts as a connection


def ohms(value):
    m = re.fullmatch(r"([\d.]+)\s*(R|k|M)?", value.strip())
    return float(m[1]) * {None: 1, "R": 1, "k": 1e3, "M": 1e6}[m[2]] if m else None


def read(folder):
    """Export the netlist from a temporary copy, and read it."""
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(folder, tmp + "/copy",
                        ignore=shutil.ignore_patterns(".git", "*.kicad_prl"))
        projects = list(Path(tmp, "copy").glob("*.kicad_pro"))
        if len(projects) != 1:
            print(f"NOT CHECKED: {len(projects)} projects in {folder}")
            sys.exit(2)
        run = subprocess.run(["kicad-cli", "sch", "export", "netlist",
                              "--output", tmp + "/project.net",
                              str(projects[0].with_suffix(".kicad_sch"))],
                             capture_output=True, text=True)
        if run.returncode:
            print("NOT CHECKED: kicad-cli failed:", run.stderr.strip())
            sys.exit(2)
        return load(tmp + "/project.net")[1]


def main(folder):
    netlist = read(folder)
    net_of = {}
    for net in netlist.one("nets").all("net"):
        for node in net.all("node"):
            net_of[f"{node.value('ref')}.{node.value('pin')}"] = net.value("name")

    joined = {name: name for name in net_of.values()}          # nets joined by a series resistor

    def end(name):
        while joined[name] != name:
            name = joined[name]
        return name

    for part in netlist.one("components").all("comp"):
        ref = part.value("ref")
        if re.fullmatch(r"R\d+", ref):
            value = ohms(part.value("value", ""))
            fitted = not any(p.value("name") == "dnp" for p in part.all("property"))
            if fitted and value is not None and value <= SERIES_LIMIT:
                joined[end(net_of[ref + ".1"])] = end(net_of[ref + ".2"])

    groups = dict(GROUPS)
    title = netlist.one("design").one("sheet").one("title_block")
    if title.value("rev") == "B" or any(pin.startswith("U7.") for pin in net_of):
        groups.update(RADIO)     # a Rev B without its radio is "NOT CHECKED", not a pass

    faults = 0
    used = {}
    for group, pins in groups.items():
        missing = [p for p in pins if p not in net_of]
        if missing:
            print(f"NOT CHECKED: {', '.join(missing)} not in the netlist")
            return 2
        ends = [end(net_of[p]) for p in pins]
        wrong = [p for p, e in zip(pins, ends) if e != ends[0]]
        for pin in wrong:
            print(f"FAIL {group}: {pin} is on {net_of[pin]}, "
                  f"but {pins[0]} is on {net_of[pins[0]]}")
        if ends[0] in used:
            wrong.append(group)
            print(f"FAIL {group} and {used[ends[0]]} are the same net")
        used[ends[0]] = group
        faults += len(wrong)
        if not wrong:
            print(f"OK {group}: {', '.join(pins)}")
    print("OK every group is wired as listed" if not faults else f"{faults} fault(s)")
    return 1 if faults else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    try:
        sys.exit(main(sys.argv[1]))
    except Exception as error:      # Python's own exit code for a crash is 1, which means a fault here
        print(f"NOT CHECKED: {type(error).__name__}: {error}")
        sys.exit(2)
