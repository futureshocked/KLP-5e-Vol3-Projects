#!/bin/bash
# farm.sh first last plan outdir : route the seeds 12 at a time, build and DRC every complete result, one summary line each
cd "$(dirname "$0")/.."; O=$4; mkdir -p "$O"; export PLAN=$3 O
one(){ s=$1; timeout 75 nice /tmp/w/router /tmp/w/geom.txt $PLAN $O/$s.txt $s 90 2>/dev/null > $O/$s.log
 grep -q "conflicts 0 fails 0" $O/$s.log || { rm -f $O/$s.txt; return; }
 D=$O/b$s; cp -r /tmp/w/src $D; /usr/bin/python3 scripts/build.py /tmp/w/src/datalogger.kicad_pcb $PLAN $O/$s.txt $D/datalogger.kicad_pcb > $O/$s.b 2>&1
 scripts/check.sh $D/datalogger.kicad_pcb $O/$s.json > $O/$s.d 2>&1
 echo "$(grep -o 'unconnected [0-9]*' $O/$s.d|head -1) errors $(grep -c ' error ' $O/$s.d) | $(grep -o 'GND_B.*' $O/$s.b) | $(cut -d' ' -f1,2,9-14 $O/$s.log)" >> $O/summary; }
export -f one; seq $1 $2 | xargs -P 12 -I{} bash -c 'one {}'
