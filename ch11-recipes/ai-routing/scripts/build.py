"""Put plan + router result on a copy of the board, add the ground zones and stitching vias, fill, save.
usage: build.py src.kicad_pcb plan.txt routes.txt dest.kicad_pcb"""
import pcbnew, sys, math
src, plan, routes, dst = sys.argv[1:5]
b = pcbnew.LoadBoard(src); T = 1e6; mm = lambda v: int(round(v*T)); L = (pcbnew.F_Cu, pcbnew.B_Cu)
nets = b.GetNetsByNetcode(); gnd = b.FindNet("GND")
def seg(net, l, w, x1, y1, x2, y2):
    if (x1, y1) == (x2, y2): return
    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1))); t.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
    t.SetWidth(mm(w)); t.SetLayer(L[l]); t.SetNet(nets[net]); b.Add(t)
def via(net, x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets[net]); b.Add(v)
for f in (plan, routes):
    for l in open(f):
        a = l.split()
        if a[0] in ("FIX", "SEG"): seg(int(a[1]), int(a[2]), *map(float, a[3:8]))
        elif a[0] in ("FIXVIA", "VIA"): via(int(a[1]), float(a[2]), float(a[3]))
zones = []
for l in L:
    z = pcbnew.ZONE(b); z.SetLayer(l); z.SetNet(gnd); z.SetZoneName("GND_" + b.GetLayerName(l)[0])
    o = z.Outline(); o.NewOutline()
    for x, y in ((100, 80), (150, 80), (150, 106.5), (100, 106.5)): o.Append(mm(x), mm(y))
    z.SetLocalClearance(mm(.2)); z.SetMinThickness(mm(.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(.2)); z.SetThermalReliefSpokeWidth(mm(.3)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(0); b.Add(z); zones.append(z)
def fill():
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
fill()
pads = [(p.GetBoundingBox(), p) for p in b.GetPads()]
holes = [(v.GetPosition().x/T, v.GetPosition().y/T) for v in b.GetTracks() if v.GetClass() == "PCB_VIA"]
gv = [(v.GetPosition().x/T, v.GetPosition().y/T) for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]
fF, fB = [z.GetFilledPolysList(z.GetLayer()) for z in zones]
ring = [(math.cos(a*math.pi/8), math.sin(a*math.pi/8)) for a in range(16)]
def ok(x, y, r=.36):
    for q, s in [(0, 0)] + [(r*c, r*t) for c, t in ring]:
        p = pcbnew.VECTOR2I(mm(x+q), mm(y+s))
        if not (fF.Contains(p) and fB.Contains(p)): return False
    for bb, p in pads:
        dx = max(bb.GetLeft()/T-x, x-bb.GetRight()/T, 0); dy = max(bb.GetTop()/T-y, y-bb.GetBottom()/T, 0)
        if math.hypot(dx, dy) < .4: return False
    return all(math.hypot(x-a, y-c) > .8 for a, c in holes)
cand = [(x/10, y/10) for x in range(1005, 1498, 2) for y in range(805, 1062, 2)]
cand = [c for c in cand if ok(*c)]
n = 0
def add(c):
    global n
    via(gnd.GetNetCode(), *c); holes.append(c); gv.append(c); n += 1
# one via at least in each front piece, then every 3 mm
for i in range(fF.OutlineCount()):
    o = fF.Outline(i); inside = lambda c: o.PointInside(pcbnew.VECTOR2I(mm(c[0]), mm(c[1])))
    if not any(inside(c) for c in gv):
        m = [c for c in cand if inside(c)]
        if m: add(m[len(m)//2])
        else: print("front piece without a ground via: %.1f mm2 near" % (o.Area()/T/T), o.BBox().GetCenter().x/T, o.BBox().GetCenter().y/T)
for c in cand:
    if all(math.hypot(c[0]-a, c[1]-d) > 3.0 for a, d in gv) and all(math.hypot(c[0]-a, c[1]-d) > .8 for a, d in holes): add(c)
fill()
for z in zones:
    f = z.GetFilledPolysList(z.GetLayer()); print(z.GetZoneName(), "pieces", f.OutlineCount(), [round(f.Outline(i).Area()/T/T, 1) for i in range(f.OutlineCount())], "%.0f mm2" % z.GetFilledArea().__truediv__(T*T))
print("stitching vias", n); pcbnew.SaveBoard(dst, b)
