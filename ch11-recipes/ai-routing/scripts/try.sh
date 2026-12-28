#!/bin/bash
# try.sh tag routes.txt plan.txt : build in /tmp/w/<tag>, DRC, plot
cd "$(dirname "$0")/.."; D=/tmp/w/$1; rm -rf "$D"; cp -r /tmp/w/src "$D"
/usr/bin/python3 scripts/build.py /tmp/w/src/datalogger.kicad_pcb "$3" "$2" "$D/datalogger.kicad_pcb" && scripts/check.sh "$D/datalogger.kicad_pcb" "$D.json"
scripts/plot.sh "$D/datalogger.kicad_pcb" "/tmp/w/v_$1" 99 79 52 28.5 900
