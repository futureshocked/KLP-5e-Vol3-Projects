#!/bin/bash
# run.sh nseeds iters : route with several seeds at once, print the best results
cd /tmp/w || exit; rm -f o_*.txt r_*.log
for s in $(seq 0 $(($1-1))); do ( timeout ${3:-110} nice ./router geom.txt plan.txt o_$s.txt $s $2 > r_$s.log 2>&1 ) & done; wait
grep -h "^seed.*score" r_*.log | sort -t' ' -k16 -n | awk '{print $NF, $0}' | sort -n | head -${4:-6}
