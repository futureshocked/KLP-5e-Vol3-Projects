# Chapter 5: a four-layer project template

`NextPCB_four_layer_stackup/` is a KiCad project template: a blank four-layer board whose Board
Setup is ready for NextPCB's standard process. Chapter 5, "Going Multi-Layer", opens it and reads
it section by section.

## What it holds

1. The four-layer stackup that NextPCB's stackup tool recommends for a 1.6 mm board with 1080
   prepreg (`4L-1.6mm-0.5oz-1080`): F.Cu for signals, In1.Cu a ground plane, In2.Cu a power plane,
   and B.Cu for signals, with 1 oz finished copper outside and 0.5 oz inside. Its copper and
   dielectric layers add up to 1.524 mm, a little under the 1.6 mm the board is ordered as.
2. Two net classes: Default, and POWER for the nets GND, +3V3, +5V and VBUS.
3. Track widths of 0.114, 0.15, 0.2 and 0.3 mm, and vias of 0.3/0.15 mm and 0.4/0.2 mm.
4. Minimum values in Constraints: track 0.11 mm, clearance 0.1 mm, via 0.3 mm, hole 0.15 mm,
   annular ring 0.1 mm, and copper to board edge 0.5 mm.
5. One custom rule, which sets the clearance between pads of the same footprint.

It has no board outline and no parts. Check the stackup and the limits against your fabricator's
current capabilities before you order a board made from it.

## How to install it

1. In KiCad's project manager, open **Preferences, Configure Paths...** and note the folder in
   `KICAD_USER_TEMPLATE_DIR`.
2. Copy the folder `NextPCB_four_layer_stackup` (the whole folder, with its `meta` folder inside)
   into that folder.
3. Choose **File, New Project...**. Set the filter above the list to **User Templates**. The
   template appears under its folder name, **NextPCB_four_layer_stackup**. Select it, and its page on
   the right is headed **4-Layer Starter (NextPCB)**. Click **OK**, and choose a name and a place for
   the new project.

KiCad copies every file in the template folder into the new project and renames the KiCad files to
match the project's name.
