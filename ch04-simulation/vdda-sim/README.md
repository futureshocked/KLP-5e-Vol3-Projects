# VDDA filter simulation: get Murata's model first

This project needs `BLM18PG121SN1.mod`, Murata's SPICE model of the ferrite bead FB3. Murata's terms
don't allow us to include it, so download it yourself:

1. Download Murata's BLM18 models (a ZIP file):
   <https://www.murata.com/-/media/webrenewal/tool/netlist/ferritebeads/v22/blm18-n-v22.ashx>
2. Copy `BLM18PG121SN1.mod` from the ZIP file into this folder, next to `vdda-sim.kicad_sch`.
3. Open the project. FB3 already points to the file, so there's nothing else to set.
