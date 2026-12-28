Route a KiCad 10 board. The project is in the folder `datalogger`. The board has two layers. Its parts are placed, and it has no tracks, no vias and no copper zones.

What comes out: the same project in a new folder, `routed`, with the board finished. Also write `NOTES.md`, one page at most: the order in which you routed the nets, and the reason for each decision that a designer would want to know about.

The finished board:

1. Every connection is made.
2. It has a ground zone on both layers, filled.
3. KiCad's DRC, with the project's own rules and with the zones refilled, reports no error and nothing unconnected, except the four violations at J1 that the project already excludes.
4. Read the schematic before you route. Decide what each net needs from its function: the USB pair, the crystals, the supplies, the bus, and the slow signals.
5. Keep the ground on the back in as few pieces as you can, and connect the ground of both layers with vias.
6. The corner with U5, U6 and J3 is a sensor island, joined to the board by two narrow bridges. Someone may cut the bridges and connect the island with a cable. The rest of the board must still work without it.

What you must not change: the position of any part, the outline, the rule areas, the design rules, the net classes and the schematic. Change nothing in the folder `datalogger`.

What you may use: Python, KiCad's `pcbnew` module, `kicad-cli`, and any program that you write yourself. Don't use an existing autorouter. Use only the files in this folder, and nothing else on this computer about this board.

Check the finished file with KiCad's DRC, not with your own program. Then look at a plot of each copper layer, and improve what you wouldn't accept from a colleague.
