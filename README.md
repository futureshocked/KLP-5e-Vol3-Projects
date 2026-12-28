# KiCad Like a Pro, 5th Edition: Volume 3 project files

These are the KiCad projects from **Volume 3** of *KiCad Like a Pro, 5th Edition* by Peter Dalmaris,
published by [Tech Explorations](https://techexplorations.com). This repository holds the finished
project for each chapter, plus the saved stages along the way, so you can open a working design,
compare it against your own, or pick up from the stage where you got stuck.

Volume 3 is being published one chapter at a time, and this repository grows with it. It now covers
Chapters 1 to 8, 10 and 11, and Appendix B.

Book page and table of contents: <https://techexplorations.com/kicad/book/>

## Projects

| Folder | What it is | Book chapter |
|---|---|---|
| [`ch01-led-matrix-hierarchy/`](ch01-led-matrix-hierarchy/stages/) | Volume 2's 4×8×8 LED matrix board, changed from a flat schematic to one sheet used four times, in six stages | 1, Hierarchical and Multi-Sheet Schematics |
| [`ch02-blinker-git/`](ch02-blinker-git/stages/) | Volume 1's 555 LED blinker, for practising commits, branches and a merge, in five stages | 2, Version Control with Git |
| [`datalogger/`](datalogger/) | The MCU datalogger, with a USB-C connector and two sensors on an island that breaks off. Its schematic in stages 01 to 07, its board, two-layer and four-layer, in stages 08 to 12, its custom design rules in stage 13, the finished Rev A in stage 14, and Rev B, which adds a radio module, in stages 15 to 19. `tools/` holds the scripts that check it and make its manufacturing files. `rules-library.kicad_dru` is a shorter copy of the rules to reuse on other boards | 3, Project: MCU Datalogger, Schematic; 6, Project: MCU Datalogger, Layout Two Ways; 7, Rules as Code: the Design Rule Language; 8, Automating KiCad: kicad-cli and Python on the Files; 10, Project: MCU Datalogger Rev B, Adding a Radio |
| [`ch04-simulation/`](ch04-simulation/) | Three circuits to simulate, and the blinker that the first one starts from | 4, Simulation: Checking a Circuit Before Copper |
| [`ch05-four-layer-template/`](ch05-four-layer-template/) | A KiCad project template for a four-layer board, with NextPCB's stackup and a Board Setup to start from | 5, Going Multi-Layer |
| [`ch11-recipes/`](ch11-recipes/) | The scripts, settings and results of five recipes: a board routed by an AI assistant, a panel made with KiKit, a 3D model of the SHT45 sensor, a 3D-printed case, and a custom drawing sheet | 11, Advanced Recipes |
| [`appendix-b-git/`](appendix-b-git/) | [`git-cheat-sheet.pdf`](appendix-b-git/git-cheat-sheet.pdf), two A4 pages to print: the Git commands that are most useful in a KiCad project, and the main Git terms | Appendix B, Git Beyond the Basics |

The datalogger folder also holds [`HOW_IT_WORKS.md`](datalogger/HOW_IT_WORKS.md), which explains the
board block by block, and Chapter 6's route lists, [`ROUTES_TWO_LAYERS.md`](datalogger/ROUTES_TWO_LAYERS.md) and
[`ROUTES_FOUR_LAYERS.md`](datalogger/ROUTES_FOUR_LAYERS.md), which give every track and via of the two boards. The Python scripts of Chapters 8 and 10 are in
[`tools/`](datalogger/tools/), with a [README](datalogger/tools/README.md) that explains what each one does and how to run it.

## How to use them

1. Install KiCad 10 from <https://www.kicad.org/download/>. The projects were saved with KiCad 10,
   and older versions may not open them.
2. Clone this repository, or download it as a ZIP with the green **Code** button.
3. Copy the folder you want to the place where you keep your own projects.
4. In KiCad's project manager choose **File, Open Project**, and open the `.kicad_pro` file in your
   copy.

The Chapter 5 folder is different: it holds a project template, which you install once and then
choose when you start a new project. Its [README](ch05-four-layer-template/README.md) gives the steps.

For Chapter 2, the third step matters: the chapter turns the project into a Git repository of its
own, and that shouldn't happen inside a clone of this one.

### Stages

Folders named `stages` hold numbered snapshots. Each snapshot is a complete KiCad project with its
own libraries, so you can copy or open any of them on its own. The last one is the finished project.

Some stages are unfinished on purpose, so ERC and DRC report problems in them:

1. Stages 01 to 05 of the datalogger have sheets that aren't drawn yet. Stage 06 holds a mistake that
   Chapter 3 finds and fixes. Stage 07 passes ERC.
2. The datalogger's stages 08, 08b and 09 have a board that isn't routed yet, so DRC reports unconnected
   items. Stages 10 to 12 pass ERC and DRC, but they still hold a routing mistake that Chapter 7's
   custom rules find. In stage 13 those rules report it: DRC gives 2 errors, both on `FRAM_WP`.
   Stage 14 fixes the mistake, and passes ERC, DRC and the scripts in `tools/`.
3. The datalogger's stages 15 to 19 are Rev B. In stage 15 only the schematic is changed, so the board
   doesn't match it yet. In stage 16 the new parts aren't routed. Stages 17 and 18 pass ERC and DRC,
   but the radio's TX and RX are swapped in stages 16 to 18, and `check_nets.py` reports it. Stage 19
   fixes the mistake, and passes ERC, DRC and the scripts in `tools/`.
4. Stages 03 and 04 of the LED matrix have connections that aren't routed yet.

### Chapter 4: the simulations

| Folder | What it holds |
|---|---|
| [`blinker-start/`](ch04-simulation/blinker-start/) | The blinker before any simulation settings. Start here |
| [`blinker-sim/`](ch04-simulation/blinker-sim/) | The finished blinker simulation, with the 555 model in `ne555.lib` |
| [`i2c-sim/`](ch04-simulation/i2c-sim/) | The datalogger's I2C data line, with its cable |
| [`vdda-sim/`](ch04-simulation/vdda-sim/) | The filter on the datalogger's VDDA supply |

`vdda-sim` doesn't run until you add one file. It needs Murata's model of the ferrite bead, and
Murata's terms don't allow us to include it. The [README in that folder](ch04-simulation/vdda-sim/README.md)
says where to download it and where to put it.

### Chapter 11: the recipes

| Folder | What it holds |
|---|---|
| [`ai-routing/`](ch11-recipes/ai-routing/) | The two-layer datalogger, routed by an AI assistant: the specification, the assistant's notes, its scripts, and the finished board in `routed/`. The scripts are there to read. They were written for this board and need a temporary folder that isn't included |
| [`panel/`](ch11-recipes/panel/) | `panel.json`, the KiKit settings for a panel of four dataloggers |
| [`sht45-model/`](ch11-recipes/sht45-model/) | The specification, the script that makes the 3D model, the script that checks it, and the finished model, `SHT45.step` |
| [`case/`](ch11-recipes/case/) | The specification, and the scripts that make a case for the datalogger in FreeCAD and check that it fits |
| [`drawing-sheet/`](ch11-recipes/drawing-sheet/) | `datalogger-sheet.kicad_wks`, a drawing sheet with two extra fields in its title block |

The recipes start from the datalogger's stages, mostly `14-rev-a-final`.

## What is not here

1. **Part datasheets.** They belong to their manufacturers, and you can download the current ones
   from the manufacturers' websites.
2. **Murata's ferrite bead model**, as explained above.
3. **Backups and local settings** that KiCad writes for its own use.

## If something does not match the book

Your own result may look a little different from the one here, and that is normal. Differences in
placement and routing are fine as long as ERC and DRC pass. If a project does not open, or something
does not match the chapter, please open an issue on this repository.

Corrections to the book, and the project files they affect, are listed on the book's errata page,
<https://techexplorations.com/kicad/errata>.

## Licence and credits

The project files written for the book are released under the [MIT licence](LICENSE), with these
exceptions:

1. **The datalogger** is derived from Antmicro's
   [Environment Sensor](https://github.com/antmicro/environment-sensor), copyright (c) 2022-2025
   Antmicro, and is licensed under the Apache License, Version 2.0. Each stage holds a copy of that
   licence and a README that says what changed. The routed board in `ch11-recipes/ai-routing/` is the
   same design, under the same licence.
2. **Symbols, footprints and 3D models** that come from a part's manufacturer or from a parts service,
   and the Arduino Nano 3D model derived from Arduino's open-source KiCad project, stay under their
   own terms.

## The rest of the series

- Volume 1: <https://github.com/futureshocked/KLP-5e-Vol1-Projects>
- Volume 2: <https://github.com/futureshocked/KLP-5e-Vol2-Projects>
