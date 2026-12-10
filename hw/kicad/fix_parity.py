"""
fix_parity.py - Remet une carte générée en accord avec son schéma (contrôle « parité » du DRC), sans toucher au cuivre :
identifiant de bibliothèque des empreintes, champs du symbole (MPN, notes...), chemin du symbole (premier identifiant
pour les symboles à plusieurs unités), trous de fixation marqués « carte seulement », noms des nets « unconnected-(...) »
écrits comme KiCad les écrit ({slash}).

Usage (Python de KiCad) :  python fix_parity.py carte.kicad_pcb netlist.xml
"""
import sys
import xml.etree.ElementTree as ET

import pcbnew

PCB, XML = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(PCB)
root = ET.parse(XML).getroot()
comps = {}
for c in root.find("components"):
    comps[c.get("ref")] = {"fp": c.findtext("footprint"),
                           "path": c.find("sheetpath").get("tstamps") + c.findtext("tstamps").split()[0],
                           "fields": {f.get("name"): (f.text or "") for f in c.find("fields")},
                           "no_bom": any(q.get("name") == "exclude_from_bom" for q in c.findall("property"))}
SKIP = {"Reference", "Value", "Footprint", "Datasheet", "Description"}
n_fp = n_f = n_p = n_h = 0
for fp in b.GetFootprints():
    ref = fp.GetReference()
    c = comps.get(ref)
    if c is None:
        if ref.startswith("H"):                     # trou de fixation : pas de symbole
            fp.SetBoardOnly(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True); n_h += 1
        continue
    lib, name = c["fp"].split(":")
    if str(fp.GetFPID().GetLibNickname()) != lib:
        fp.SetFPID(pcbnew.LIB_ID(lib, name)); n_fp += 1
    if fp.IsExcludedFromBOM() != c["no_bom"]:
        fp.SetExcludedFromBOM(c["no_bom"])
    if fp.GetPath().AsString() != c["path"]:
        fp.SetPath(pcbnew.KIID_PATH(c["path"])); n_p += 1
    for k, v in c["fields"].items():
        if k in SKIP:
            continue
        f = fp.GetField(k) if fp.HasField(k) else None
        if f is None:
            f = pcbnew.PCB_FIELD(fp, fp.GetNextFieldOrdinal() if hasattr(fp, "GetNextFieldOrdinal") else -1, k)
            f.SetVisible(False); f.SetLayer(pcbnew.F_Fab); f.SetPosition(fp.GetPosition())
            fp.Add(f)
        if f.GetText() != v:
            f.SetText(v); n_f += 1
n_n = 0
for name, ni in list(b.GetNetsByName().items()):
    s = str(name)
    if s.startswith("unconnected-(") and "/" in s:
        ni.SetNetname(s.replace("/", "{slash}")); n_n += 1
b.Save(PCB)
print("empreintes : %d bibliotheques, %d chemins, %d champs ; %d trous ; %d nets renommes" % (n_fp, n_p, n_f, n_h, n_n))
