#!/bin/bash
# plot.sh board out-prefix : F.Cu and B.Cu (as seen from the front) as PNG of the board area. Optional: x y w h in mm, dpi
B=$1; O=$2; X=${3:-99}; Y=${4:-79}; W=${5:-52}; H=${6:-28.5}; D=${7:-700}
px(){ awk "BEGIN{printf \"%d\",$1/25.4*$D}"; }
for L in F B; do ( kicad-cli pcb export pdf --mode-single -l $L.Cu,$L.Mask,Edge.Cuts -o $O-$L.pdf "$B" >/dev/null
 pdftoppm -r $D -x $(px $X) -y $(px $Y) -W $(px $W) -H $(px $H) -singlefile -png $O-$L.pdf $O-$L ) & done; wait
