"""
ra4e2_pins.py - Lit le tableau 1.15 « Pin list » de la datasheet RA4E2 (R01DS0438) pour le boîtier LQFP64
(R7FA4E2B93CFM) : numéro de broche -> nom (port ou alimentation) et fonctions alternatives.

Usage (module) :  from ra4e2_pins import pins ; pins("datasheets/ra4e2_ds.txt")
"""
import re
import sys


def pins(txt):
    L = [l.strip() for l in open(txt, encoding="utf-8").read().splitlines()]
    start = next(i for i, l in enumerate(L) if l == "Pin Lists")
    end = next(i for i, l in enumerate(L) if i > start and re.match(r"^2\.\s+Electrical", l))
    seq = L[start:end]
    out, k, expect = {}, 0, 1
    starts = []
    for i in range(len(seq) - 1):
        if seq[i] == str(expect) and re.match(r"^[A-H]\d$|^—$", seq[i + 1]) and expect <= 64:
            starts.append((expect, i))
            expect += 1
    for n, (num, i) in enumerate(starts):
        j = starts[n + 1][1] if n + 1 < len(starts) else min(len(seq), i + 40)
        toks = [t for t in seq[i + 1:j] if t and not t.startswith(("RA4E2", "R01DS", "Table", "Pin list", "LQFP", "BGA",
                                                                     "QFN", "Power,", "Clock,", "CAC", "I/O", "Ex.", "SCI/",
                                                                     "CANFD", "SSIE", "GPT/", "ADC12", "Page", "Jul", "Mar",
                                                                     "Dec", "Nov", "Sep", "Oct"))]
        cols = toks[4:]                       # après BGA64, QFN48, BGA36, QFN32
        port = next((t for t in cols if re.fullmatch(r"P\d{3}", t)), None)
        sysf = cols[0] if cols else "?"
        name = port if port else sysf.rstrip("*1").rstrip("*")
        out[num] = {"name": name, "sys": sysf if port and sysf != "—" else "", "funcs": " ".join(cols)}
    return out


if __name__ == "__main__":
    p = pins(sys.argv[1])
    for k in sorted(p):
        print(k, p[k]["name"], p[k]["sys"], "|", p[k]["funcs"][:110])
    print(len(p), "broches")
