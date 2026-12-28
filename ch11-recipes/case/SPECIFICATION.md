Write the scripts that make a 3D-printed case for a KiCad 10 board. The project is in the folder `datalogger`.

The board is the source of every number about the board. When the board changes, I want to run the scripts again and get a new case.

What goes in: the project's folder, and the folder to write to.

What comes out: `case-base.step`, `case-lid.step`, and an STL file of each for the printer.

The case:

1. Two parts, a base and a lid, held together by three M2.5 screws through the board's mounting holes.
2. An opening for the USB-C connector, J1. The body of a USB-C plug is up to 12.35 mm wide and 6.5 mm high, and it must reach the connector.
3. An opening for the cable of each I²C connector, J2 on the top of the board and J3 on the bottom.
4. Air for the two sensors, U5 and U6.
5. Room for the parts on both sides of the board, including the coin cell holder.
6. It prints on an ordinary printer with a 0.4 mm nozzle, without supports.

Put each dimension that you choose, such as the thickness of the walls, in a named constant at the top of a script.

Then check the case against the board's own 3D model, exported with `kicad-cli`. Print one line for each test:

1. The base and the lid are each one closed solid.
2. Neither touches any part of the board, except where a post holds it.
3. A USB-C plug goes in.
4. The base and the lid don't overlap.

If a part of the board has no 3D model, name it. Don't treat it as absent.

Show me that the check can fail: run it as well with the board moved by 1 mm.

What the scripts may use: Python's standard library, `kicad-cli`, KiCad's `pcbnew` module to read the board, and FreeCAD without its window.

What they must never do: change anything in the project's folder.

Exit code: 0 if every test passes, 1 if one fails, 2 if the case couldn't be made, with the reason.
