Write two Python scripts that give a KiCad 10 footprint the 3D model that it lacks. The part is Sensirion's SHT45 sensor.

What goes in:

- The datasheet, `SHT4x_datasheet_V7.3.pdf`. The dimensions are in the package drawing.
- The footprint, the `.kicad_mod` file in this folder.

The first script, `make_sht45_model.py`, takes the name of a STEP file and writes the model to it:

1. The body, with the round sensor opening in its top.
2. The metal contacts.
3. A mark on the top at pin 1.

Put each dimension in a named constant at the top of the script. Beside it, write the datasheet's page, or "my choice" if the datasheet doesn't give it.

Place the model so that it needs no offset and no rotation in KiCad: it sits on the board with the opening up, each contact is on its own pad, and pin 1 is on pad 1.

The second script, `check_sht45_model.py`, takes the STEP file and the footprint. It measures the model that is in the file, not the constants of the first script, and prints one line for each test:

1. The model's size is the datasheet's.
2. The model stands on the board, not in it or above it.
3. There is one contact on each pad.
4. The pin 1 mark is at pad 1.

Show me that the second script can fail: run it on a mirrored model as well.

What they may use: Python's standard library and `build123d`, installed in a virtual environment in this folder.

What they must never do: change the datasheet or the footprint.

Exit code of the check: 0 if every test passes, 1 if one fails, 2 if the check couldn't be made, with the reason.
