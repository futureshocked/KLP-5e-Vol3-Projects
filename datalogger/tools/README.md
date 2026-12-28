# Scripts for the MCU datalogger

These scripts go with Volume 3, Chapter 8, Automating KiCad: kicad-cli and Python on the Files, of
*KiCad Like a Pro*, 5th edition. The chapter explains how they work and how to test them. Chapter 10
uses them again on Rev B, the datalogger with a radio.

| Script | What it does | Writes to your project? |
|---|---|---|
| `check_nets.py` | Checks the I2C bus and the serial links against the pins in the datasheets | No |
| `check_drc.py` | Runs the DRC and reads its report: violations, exclusions, and whether the rules file loaded | No |
| `check_island.py` | Finds nets that split when the sensor island is snapped off | No |
| `mark_copper_only.py` | Leaves test points and mounting holes out of the BOM and the position files | Only with `--write` |
| `make_release.py` | Runs the ERC and the three checks on a tagged version, then makes the manufacturing files | No, it makes a new folder |

`kicad_text.py` reads KiCad's text files for `check_nets.py` and `mark_copper_only.py`. You don't run it yourself.

## What you need

1. KiCad 10, with `kicad-cli` on the PATH. Chapter 8 shows how to add it on macOS and Windows.
2. Python 3. The scripts use only its standard library. On Windows, use the Python that comes with
   KiCad, and type `python` instead of `python3`.
3. Git, for `make_release.py` only.

The scripts were run with KiCad 10.0.9 on Linux and on Windows 11, except for `make_release.py`,
which was run on Linux only. They haven't been tested on macOS.

## How to run them

Copy this folder and put it beside your `datalogger` project folder, not inside it. Then open a
terminal in the folder that holds both:

```bash
python3 tools/check_nets.py datalogger
python3 tools/check_drc.py datalogger
python3 tools/check_island.py datalogger
python3 tools/mark_copper_only.py datalogger
python3 tools/make_release.py datalogger v1.0 order-v1.0
```

`mark_copper_only.py` lists what it would change. Commit your work and close the project in KiCad
before you run it again with `--write`. `make_release.py` needs your project to be a Git repository
with the tag that you name.

The three checks exit with 0 if they find no fault, 1 if they find one, and 2 if the check couldn't
be made.

## Which stage passes

`stages/13-rules-as-code/`, where Chapter 8 starts, fails `check_drc.py` and `check_island.py` on
purpose, because `FRAM_WP` crosses the bridge to the island. `stages/14-rev-a-final/`, where the
chapter ends, passes all three checks.

The scripts check both revisions. On Rev B, `check_nets.py` also checks the radio's serial link, and
`check_drc.py` also expects the two exclusions of the radio module, U7. Stages 16, 17 and 18 fail
`check_nets.py` on purpose, because the radio's TX and RX are swapped. `stages/19-rev-b-final/`, where
Chapter 10 ends, passes all three checks.

The scripts are written for this board. To use them on another one, change the pins, the exclusions,
the rule and the area names that they hold, and test them again as the chapter describes.
