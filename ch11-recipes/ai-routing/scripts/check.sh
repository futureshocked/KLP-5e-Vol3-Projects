#!/bin/bash
# check.sh board out.json : KiCad's own DRC, zones refilled, summarised
kicad-cli pcb drc --refill-zones --schematic-parity --severity-all --severity-exclusions --format json -o "$2" "$1" > /dev/null
python3 - "$2" <<'P'
import json,sys,collections
d=json.load(open(sys.argv[1])); V=d['violations']
print("unconnected",len(d['unconnected_items']),"parity",len(d['schematic_parity']),dict(collections.Counter((v['type'],v['severity'],'excluded' if v.get('excluded') else 'OPEN') for v in V)))
for v in d['unconnected_items']+[v for v in V if not v.get('excluded')]: print(v['type'],v['severity'],v['description'][-70:],[(i['description'][:60],i['pos']['x'],i['pos']['y']) for i in v['items']])
P
