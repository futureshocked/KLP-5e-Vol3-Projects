#!/bin/bash
# improve.sh plan outdir seconds per start.txt... : improve each start with several seeds, list the scores
P=$1; O=$2; T=$3; R=$4; shift 4; mkdir -p $O; i=0
for f in "$@"; do for r in $(seq $R); do i=$((i+1)); (nice /tmp/w/router4 /tmp/w/geom.txt $P $O/$i.txt $((i*7+RANDOM%1000)) $T $f > $O/$i.log 2>/dev/null) & done; done; wait
for f in $O/*.log; do echo "$(grep ^end $f) $(grep -o 'vias.*' $f) $f"; done | sort -k2 -n | head -8
