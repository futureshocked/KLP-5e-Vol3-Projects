"""verify.py original.kicad_pcb routed.kicad_pcb cut_main.kicad_pcb cut_island.kicad_pcb
Compare what must not change, and write two boards with the bridges cut (main part only, island only)."""
import pcbnew, sys, collections
a, b = pcbnew.LoadBoard(sys.argv[1]), pcbnew.LoadBoard(sys.argv[2]); T = 1e6
def fps(x): return sorted((f.m_Uuid.AsString(), f.GetReference(), f.GetValue(), f.GetPosition().x, f.GetPosition().y, f.GetOrientationDegrees(), f.GetLayer(), f.IsLocked(), f.IsDNP(), tuple(sorted((p.GetNumber(), p.GetNetname(), p.GetPosition().x, p.GetPosition().y, p.GetSize().x, p.GetSize().y, p.GetDrillSize().x) for p in f.Pads()))) for f in x.GetFootprints())
def rules(x): return sorted((z.GetZoneName(), str(sorted(z.GetLayerSet().Seq())), z.GetDoNotAllowTracks(), z.GetDoNotAllowVias(), z.GetDoNotAllowZoneFills(), tuple((z.Outline().CVertex(i).x, z.Outline().CVertex(i).y) for i in range(z.Outline().TotalVertices()))) for z in x.Zones() if z.GetIsRuleArea())
def drw(x): return sorted((d.m_Uuid.AsString(), d.GetClass(), d.GetLayer(), d.GetPosition().x, d.GetPosition().y, d.GetBoundingBox().GetWidth(), d.GetBoundingBox().GetHeight()) for d in x.GetDrawings())
for n, f in (("footprints and pads", fps), ("rule areas", rules), ("outline and drawings", drw)): print(n, "unchanged" if f(a) == f(b) else "CHANGED", len(f(a)))
print("tracks/vias", collections.Counter(t.GetClass() for t in b.GetTracks()), "back pieces", [z.GetFilledPolysList(z.GetLayer()).OutlineCount() for z in b.Zones() if not z.GetIsRuleArea()])
isl = lambda p: p.x > 138.0*T and p.y < 90.0*T
cross = collections.Counter((t.GetNetname(), b.GetLayerName(t.GetLayer())) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and (t.GetStart().x < 139*T) != (t.GetEnd().x < 139*T) and min(t.GetStart().y, t.GetEnd().y) < 90*T)
print("bridge crossings", dict(cross))
for keep_main, out in ((True, sys.argv[3]), (False, sys.argv[4])):
    c = pcbnew.LoadBoard(sys.argv[2])
    for t in list(c.GetTracks()):
        s, e = isl(t.GetStart()), isl(t.GetEnd())
        if (s or e) if keep_main else not (s and e): c.Delete(t)
    for f in list(c.GetFootprints()):
        if isl(f.GetPosition()) == keep_main: c.Delete(f)
    if not keep_main:
        for z in list(c.Zones()):
            if not z.GetIsRuleArea(): c.Delete(z)
    pcbnew.SaveBoard(out, c)
