"""
gen_schema_board.py - Pilote commun de génération des schémas des cartes du coffret (façade, puissance, TBTS).

Réutilise les fonctions de cpu/gen_schema_cpu.py (place, label, cap, rail, wire…) et les aides de
cpu/sheet_alim.py et cpu/sheet_com.py (pin_net, hook, pull, capn, series…). Chaque carte a son dossier,
son projet KiCad et ses feuilles (fichiers sheet_*.py qui définissent une fonction build_*).

Usage :  python gen_schema_board.py facade | puissance | tbts
"""
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "cpu"))
import gen_schema_cpu as g                                  # noqa: E402

for helper in ("sheet_alim.py", "sheet_com.py"):
    exec(open(os.path.join(HERE, "cpu", helper), encoding="utf-8").read(), g.__dict__)

BOARDS = {
    "facade": {"title": "Carte de facade", "sheets": [("Façade", "facade_feuille.kicad_sch", "sheet_facade.py", "build_facade", "A4")]},
    "puissance": {"title": "Carte de puissance 230 V", "sheets": [
        ("Secteur et 24 V", "secteur.kicad_sch", "sheet_secteur.py", "build_secteur", "A3"),
        ("Co-processeur", "copro.kicad_sch", "sheet_copro_pw.py", "build_copro_pw", "A3"),
        ("Relais", "relais.kicad_sch", "sheet_relais.py", "build_relais", "A1")]},
    "tbts": {"title": "Carte d'entrees TBTS", "sheets": [
        ("Alimentation", "alim_tbts.kicad_sch", "sheet_alim_tbts.py", "build_alim_tbts", "A3"),
        ("Co-processeur", "copro.kicad_sch", "sheet_copro_tb.py", "build_copro_tb", "A3"),
        ("Entrées universelles 1-8", "ui_a.kicad_sch", "sheet_ui.py", "build_ui_a", "A1"),
        ("Entrées universelles 9-16", "ui_b.kicad_sch", "sheet_ui.py", "build_ui_b", "A1"),
        ("Entrées TOR", "di.kicad_sch", "sheet_di.py", "build_di", "A2"),
        ("Sorties 0-10 V", "ao.kicad_sch", "sheet_ao.py", "build_ao", "A2"),
        ("Borniers", "borniers.kicad_sch", "sheet_bornes_tb.py", "build_bornes_tb", "A2")]},
}


def write_root(d, board, cfg, root_uuid, sheets):
    s = ['(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")\n',
         '  (uuid "%s")\n  (paper "A4")\n' % root_uuid,
         '  (title_block (title "%s") (company "ECU Chaufferie") (rev "A"))\n' % cfg["title"], '  (lib_symbols)\n']
    for k, (name, fname, suid) in enumerate(sheets):
        x, y = 30.48 + 63.5 * (k % 4), 30.48 + 45.72 * (k // 4)
        s += ['  (sheet (at %s %s) (size 50.8 25.4) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n' % (g.g(x), g.g(y)),
              '    (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0)) (uuid "%s")\n' % suid,
              '    (property "Sheetname" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left bottom)))\n' % (name, g.g(x), g.g(y - 0.71)),
              '    (property "Sheetfile" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left top)))\n' % (fname, g.g(x), g.g(y + 25.99)),
              '    (instances (project "%s" (path "/%s" (page "%d"))))\n  )\n' % (board, root_uuid, k + 2)]
    s += ['  (sheet_instances (path "/" (page "1")))\n)\n']
    open(os.path.join(d, board + ".kicad_sch"), "w", encoding="utf-8", newline="\n").write("".join(s))


def project_files(d, board, title):
    pro = os.path.join(d, board + ".kicad_pro")
    if not os.path.exists(pro):
        open(pro, "w", encoding="utf-8").write(
            '{\n  "meta": { "filename": "%s.kicad_pro", "version": 3 },\n  "board": { "design_settings": { "defaults": {}, "rules": {} } },\n'
            '  "net_settings": { "classes": [ { "name": "Default", "clearance": 0.2, "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3 } ], "meta": { "version": 3 } },\n'
            '  "schematic": { "legacy_lib_dir": "", "legacy_lib_list": [] },\n  "text_variables": { "PROJET": "ECU Chaufferie", "CARTE": "%s", "REVISION": "A" }\n}\n'
            % (board, title))
    for t, kind, ext in (("sym-lib-table", "sym_lib_table", "ECU_CPU.kicad_sym"), ("fp-lib-table", "fp_lib_table", "ECU_CPU.pretty")):
        open(os.path.join(d, t), "w", encoding="utf-8").write(
            '(%s\n  (version 7)\n  (lib (name "ECU_CPU")(type "KiCad")(uri "${KIPRJMOD}/../lib/%s")(options "")(descr "Bibliotheque du projet ECU"))\n)\n'
            % (kind, ext))


def main(board):
    cfg = BOARDS[board]
    d = os.path.join(HERE, board)
    os.makedirs(d, exist_ok=True)
    project_files(d, board, cfg["title"])
    g.NS = uuid.UUID(str(uuid.uuid5(uuid.NAMESPACE_URL, "ecu-chaufferie/" + board)))
    g.PROJECT = board
    root_uuid = str(uuid.uuid5(g.NS, "root"))
    g.REFS.clear(); g.USED_REFS.clear()
    # repères donnés explicitement dans les feuilles : réservés d'avance pour que la numérotation automatique les saute
    import re as _re
    srcs = [os.path.join(d, s_[2]) for s_ in cfg["sheets"]] + [os.path.join(HERE, "copro_ra4e2.py")]
    for f_ in set(srcs):
        for r_ in _re.findall(r'ref="([A-Z]+\d+)"', open(f_, encoding="utf-8").read()):
            g.USED_REFS.add(r_)
    for r_ in [("X%d" % k) for k in range(1, 14)] if board == "tbts" else []:
        g.USED_REFS.add(r_)
    done, sheets = set(), []
    for name, fname, src, fn, paper in cfg["sheets"]:
        if src not in done:
            exec(open(os.path.join(d, src), encoding="utf-8").read(), g.__dict__)
            done.add(src)
        suid = str(uuid.uuid5(g.NS, "sheet-" + fname))
        g.SALT, g.PATH = fname + ":", "/%s/%s" % (root_uuid, suid)
        g.ITEMS.clear(); g.USED_LIBS.clear()
        r = g.__dict__[fn]()
        g.write_sheet(os.path.join(d, fname), name, paper, g.ITEMS, g.USED_LIBS, str(uuid.uuid5(g.NS, "file-" + fname)))
        print("feuille %s : %d objets (%s)" % (name, len(g.ITEMS), r))
        sheets.append((name, fname, suid))
    write_root(d, board, cfg, root_uuid, sheets)


if __name__ == "__main__":
    main(sys.argv[1])
