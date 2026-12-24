"""
fab_cpu.py - Sort les fichiers de fabrication et d'assemblage de la carte CPU dans hw/kicad/cpu/fab/.

Usage (depuis hw/kicad/cpu, Python ordinaire) :
    python fab_cpu.py

Contenu produit (la nomenclature du schéma, ecu_cpu_bom.csv, est réexportée au passage) :
    fab/gerbers/            Gerber X2 des 6 couches cuivre, vernis, crème, sérigraphie, contour,
                            perçages Excellon (PTH et NPTH séparés, mm) et leur plan PDF,
                            netlist IPC-D-356 pour le test électrique
    fab/ecu_cpu_gerbers.zip le dossier gerbers/ zippé, à envoyer au fabricant
    fab/ecu_cpu_pos.csv     positions des composants (mm, deux faces, sans les non montés)
    fab/ecu_cpu_bom_assemblage.csv
                            nomenclature d'assemblage : composants montés seulement, sans points de test
                            ni ponts à souder (simples pastilles du circuit)
    fab/montage_dessus.pdf, fab/montage_dessous.pdf
                            plans de montage (couches Fab et contour ; dessous vu en miroir)

Les zones ne sont pas recalculées ici : la carte doit avoir été remplie et vérifiée (DRC) avant.
"""
import csv
import os
import re
import shutil
import subprocess
import sys
import zipfile

ICI = os.path.dirname(os.path.abspath(__file__))
KICAD_CLI = os.environ.get("KICAD_CLI", "D:/2-Tools/kicad/bin/kicad-cli.exe")
PCB = os.path.join(ICI, "ecu_cpu.kicad_pcb")
SCH = os.path.join(ICI, "ecu_cpu.kicad_sch")
FAB = os.path.join(ICI, "fab")
GERB = os.path.join(FAB, "gerbers")

COUCHES = ("F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,"
           "F.Silkscreen,B.Silkscreen,Edge.Cuts")
SANS_POSE = ("TestPoint:", "Jumper:SolderJumper")      # pastilles du circuit, rien à poser


def cli(*args):
    r = subprocess.run([KICAD_CLI, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit("kicad-cli %s : échec\n%s%s" % (" ".join(args[:3]), r.stdout, r.stderr))


def refs(chaine):
    """« R9,R12-R14 » -> [R9, R12, R13, R14]."""
    out = []
    for p in chaine.split(","):
        m = re.match(r"([A-Z]+)(\d+)-[A-Z]+(\d+)$", p)
        out += [m.group(1) + str(i) for i in range(int(m.group(2)), int(m.group(3)) + 1)] if m else [p]
    return out


def nomenclature_assemblage():
    bom = os.path.join(ICI, "ecu_cpu_bom.csv")
    cli("sch", "export", "bom", "-o", bom,
        "--fields", "Reference,Value,Footprint,MPN,${QUANTITY},${DNP}",
        "--labels", "Reference,Value,Footprint,MPN,QUANTITY,DNP",
        "--group-by", "Value,Footprint,${DNP}", "--ref-range-delimiter", "-", SCH)
    with open(bom, encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
    garde = [l for l in lignes if not l["DNP"] and not l["Footprint"].startswith(SANS_POSE)]
    sans_mpn = [l["Reference"] for l in garde if not l["MPN"]]
    if sans_mpn:
        sys.exit("composants montés sans MPN : " + ", ".join(sans_mpn))
    with open(os.path.join(FAB, "ecu_cpu_bom_assemblage.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Reference", "Value", "Footprint", "MPN", "QUANTITY"],
                           extrasaction="ignore", quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(garde)
    return garde


def main():
    if os.path.isdir(FAB):
        shutil.rmtree(FAB)
    os.makedirs(GERB)
    cli("pcb", "export", "gerbers", "-o", GERB + "/", "-l", COUCHES, "--subtract-soldermask", PCB)
    cli("pcb", "export", "drill", "-o", GERB + "/", "--format", "excellon", "-u", "mm",
        "--excellon-separate-th", "--generate-map", "--map-format", "pdf", PCB)
    cli("pcb", "export", "ipcd356", "-o", os.path.join(GERB, "ecu_cpu.d356"), PCB)
    pos = os.path.join(FAB, "ecu_cpu_pos.csv")
    cli("pcb", "export", "pos", "-o", pos, "--side", "both", "--format", "csv", "--units", "mm", "--exclude-dnp", PCB)
    cli("pcb", "export", "pdf", "-o", os.path.join(FAB, "montage_dessus.pdf"), "-l", "F.Fab,Edge.Cuts",
        "--mode-single", "--include-border-title", "--crossout-DNP-footprints-on-fab-layers", PCB)
    cli("pcb", "export", "pdf", "-o", os.path.join(FAB, "montage_dessous.pdf"), "-l", "B.Fab,Edge.Cuts",
        "--mode-single", "--mirror", "--include-border-title", "--crossout-DNP-footprints-on-fab-layers", PCB)
    with zipfile.ZipFile(os.path.join(FAB, "ecu_cpu_gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(GERB)):
            z.write(os.path.join(GERB, n), n)

    garde = nomenclature_assemblage()
    a_poser = {r for l in garde for r in refs(l["Reference"])}
    with open(pos, encoding="utf-8", newline="") as f:
        places = {l["Ref"] for l in csv.DictReader(f)}
    places -= {r for r in places if r.startswith("FID")}            # mires : gravées, rien à poser
    if a_poser != places:
        sys.exit("positions et nomenclature divergent : %s / %s" % (sorted(places - a_poser), sorted(a_poser - places)))
    print("gerbers : %d fichiers ; %d composants à poser (%d lignes de nomenclature)"
          % (len(os.listdir(GERB)), len(places), len(garde)))


if __name__ == "__main__":
    main()
