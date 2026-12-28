"""Write the board's obstacles (pads, holes, edge, rule areas) as text for router.cpp.
usage: export_geom.py board.kicad_pcb geom.txt"""
import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1]); out = open(sys.argv[2], 'w'); T = 1e6
nets = [n for n in b.GetNetsByNetcode()]
for c, n in b.GetNetsByNetcode().items(): print("NET", c, (n.GetNetname() or "-").replace(" ", "_"), file=out)
def poly(ps):
    o = ps.Outline(0); return " ".join("%.4f %.4f" % (o.CPoint(i).x/T, o.CPoint(i).y/T) for i in range(o.PointCount()))
for fp in b.GetFootprints():
    ref = fp.GetReference()
    for p in fp.Pads():
        pos = p.GetPosition(); d = p.GetDrillSize(); npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        if d.x > 0:   # slots are approximated by their outline polygon being on both layers
            print("HOLE", int(npth), pos.x/T, pos.y/T, max(d.x, d.y)/T, file=out)
        if npth: continue
        for l, L in ((pcbnew.F_Cu, 0), (pcbnew.B_Cu, 1)):
            if p.IsOnLayer(l):
                ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, l, 0, 2000, pcbnew.ERROR_OUTSIDE)
                print("PAD", ref, p.GetNumber() or "-", p.GetNetCode(), L, pos.x/T, pos.y/T, ps.Outline(0).PointCount(), poly(ps), file=out)
    c = fp.GetCourtyard(fp.GetLayer())
    if c.OutlineCount() and fp.GetLayer() == pcbnew.F_Cu:
        bb = c.BBox(); print("BODY", ref, bb.GetLeft()/T, bb.GetTop()/T, bb.GetRight()/T, bb.GetBottom()/T, file=out)
    for z in fp.Zones():
        o = z.Outline(); bb = o.BBox()
        if z.GetDoNotAllowTracks():
            for L, l in ((0, pcbnew.F_Cu), (1, pcbnew.B_Cu)):
                if z.IsOnLayer(l): print("KEEP", L, o.Outline(0).PointCount(), poly(o), file=out)
for z in b.Zones():
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
        for L in (0, 1): print("KEEP", L, z.Outline().Outline(0).PointCount(), poly(z.Outline()), file=out)
ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False)
def chain(o): return "%d %s" % (o.PointCount(), " ".join("%.4f %.4f" % (o.CPoint(i).x/T, o.CPoint(i).y/T) for i in range(o.PointCount())))
print("EDGE", chain(ps.Outline(0)), file=out)
for h in range(ps.HoleCount(0)): print("EDGE", chain(ps.Hole(0, h)), file=out)
