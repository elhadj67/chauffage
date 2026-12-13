"""
marquage.py - Outils communs des scripts marquage_<carte>.py : textes et traits de sérigraphie posés sur la carte.
À l'ouverture, les anciens marquages (dessins de la carte en F.Silkscreen, hors empreintes) sont retirés.
"""
import pcbnew

MM, TO = pcbnew.FromMM, pcbnew.ToMM


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


class ouvrir:
    def __init__(self, path):
        self.path, self.b = path, pcbnew.LoadBoard(path)
        for d in [d for d in self.b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS]:
            self.b.Delete(d)

    def text(self, s, x, y, h=1.0, ang=0, bold=False):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(V(x, y))
        t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(h * (0.2 if bold else 0.15)))
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        self.b.Add(t)

    def line(self, x1, y1, x2, y2, w=0.2):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2)); s.SetWidth(MM(w)); s.SetLayer(pcbnew.F_SilkS)
        self.b.Add(s)

    def repere(self, ref, x, y, h=1.0):
        t = self.b.FindFootprintByReference(ref).Reference()
        t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(h * 0.15))
        t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetPosition(V(x, y))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)

    def pads(self, ref):
        return {p.GetNumber(): (TO(p.GetPosition().x), TO(p.GetPosition().y))
                for p in self.b.FindFootprintByReference(ref).Pads() if p.GetNumber()}

    def net(self, ref, n):
        return next(p.GetNetname() for p in self.b.FindFootprintByReference(ref).Pads() if p.GetNumber() == n)

    def enregistrer(self):
        self.b.Save(self.path)
        print("marquages posés")
