"""Uruguay: customs declarations (DUA) published daily by the Dirección Nacional de Aduanas under Ley 19.438 art. 43.

ftp://ftp.aduanas.gub.uy/DUA Diarios XML/<year>/ddYYYYMMDD.zip, one row per declaration item, with the importer's or
exporter's name and document. Kept here as one summary per trader, regime and year: declarations, customs value, weight,
main products (NCM chapter and 8-digit code), countries, customs offices and months. Document numbers are kept as published.
"""
import collections, ftplib, gzip, io, json, pathlib, re, subprocess, sys, time, zipfile
import datetime as dt
import xml.etree.ElementTree as ET
from common import DEADLINE, load, now, save, store_release

import os
TEST = os.environ.get("TEST") == "1"
SID, TITLE = "uy_dua", "Uruguay: customs declarations by importer and exporter (DNA, DUA diarios)"
HOST, BASE = "ftp.aduanas.gub.uy", "DUA Diarios XML"


def connect():
    f = ftplib.FTP(HOST, timeout=120); f.login(); f.cwd(BASE); return f


def num(x):
    try:
        return float((x or "0").replace(",", "."))
    except ValueError:
        return 0.0


def year(f, y, sample=None):
    """One year of daily files, applied in order as customs describes: declarations entered, then replaced by their
    modifications, then removed if cancelled. Returns the summary file and the number of traders."""
    f.cwd(str(y))
    names = sorted(n for n in f.nlst() if n.lower().endswith(".zip"))
    if TEST:
        names = names[40:43]
    duas, first = {}, True   # (customs office, public number) -> list of item tuples
    for n in names:
        if time.time() > DEADLINE:
            f.cwd(".."); return None, 0
        buf = io.BytesIO()
        for attempt in range(3):
            try:
                buf.seek(0); buf.truncate(); f.retrbinary("RETR " + n, buf.write); break
            except Exception as e:
                time.sleep(5)
                try:
                    f.close()
                except Exception:
                    pass
                f2 = connect(); f2.cwd(str(y)); f.__dict__.update(f2.__dict__)
        try:
            z = zipfile.ZipFile(buf)
        except Exception:
            continue
        order = {"ing": 0, "mod": 1, "anu": 2}
        members = sorted((m for m in z.namelist() if m.lower()[2:5] in order), key=lambda m: order[m.lower()[2:5]])
        for m in members:
            kind = m.lower()[2:5]
            if first and kind == "ing":
                print("sample", n, z.namelist()); first = False
            fresh = {}
            try:
                for _, el in ET.iterparse(io.BytesIO(z.read(m)), events=("end",)):
                    if not (el.tag.startswith("ROW_") or el.tag == "ROW"):
                        continue
                    g = lambda k: (el.findtext(k) or "").strip()
                    if kind == "anu":
                        duas.pop(g("DDNUME_CORRE_PUBLICO"), None)
                    else:
                        name = re.sub(r"\s+", " ", g("DDDNOMBRE"))
                        if name:
                            fresh.setdefault(g("DDNUME_CORRE_PUBLICO"), []).append(
                                (name, g("DDTIPO_REGI"), g("DDTIPO_DOCUM"), re.sub(r"\D", "", g("DDLIBR_TRIBU")), num(g("DDVAD_INCR")), num(g("DDPESO_NETO")), g("DDPART_NANDI")[:8],
                                 g("DDPUER_EMBAR"), g("DDADUAINGEGR") or g("DDCODI_ADUAN"), n[6:8], g("DDCODI_REGI")))
                    el.clear()
            except Exception as e:
                print("parse", n, m, repr(e)[:120])
            duas.update(fresh)   # a declaration listed again (entered or modified) replaces what was held for it
        time.sleep(0.3)
    f.cwd("..")
    agg = {}
    for key, items in duas.items():
        for name, reg, tdoc, doc, v, kg, ncm, ctry, office, month, sub in items:
            k = (name.upper(), reg)
            a = agg.get(k)
            if a is None:
                a = agg[k] = {"name": name, "regime": reg, "doc_type": tdoc, "doc": doc, "duas": set(), "items": 0, "value": 0.0, "kg": 0.0,
                              "ncm": collections.Counter(), "country": collections.Counter(), "office": collections.Counter(), "months": set(), "sub": collections.Counter(), "energy": {}}
            if ncm[:2] == "27":   # fuels and energy: kept month by month, by product heading and country
                en = a["energy"].setdefault((month, ncm[:6], ctry), [0.0, 0.0]); en[0] += v; en[1] += kg
            a["duas"].add(key); a["items"] += 1; a["value"] += v; a["kg"] += kg
            a["ncm"][ncm] += v; a["country"][ctry] += v; a["office"][office] += 1; a["months"].add(month); a["sub"][sub] += 1
    p = pathlib.Path(f"/tmp/{SID}_{y}.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for a in agg.values():
            top = lambda c, n=8: [[k, round(v)] for k, v in c.most_common(n) if k]
            fh.write(json.dumps({"year": y, "name": a["name"], "regime": a["regime"], "doc_type": a["doc_type"], "doc": a["doc"], "declarations": len(a["duas"]), "items": a["items"],
                                 "value": round(a["value"]), "kg": round(a["kg"]), "ncm": top(a["ncm"], 10), "countries": top(a["country"]), "offices": top(a["office"], 5),
                                 "months": sorted(a["months"]), "regimes": top(a["sub"], 5),
                                 **({"energy": [[m, h, c, round(x[0]), round(x[1])] for (m, h, c), x in sorted(a["energy"].items())]} if a["energy"] else {})}, ensure_ascii=False) + "\n")
    print(y, "declarations kept", len(duas))
    return p, len(agg)


def main():
    """Years are independent: each is one file in the release, named uy_dua3_<year>. A year already there is skipped
    (except the current year). YEARS=a-b limits a run to a range, so several runs can work side by side."""
    lo, hi = (int(x) for x in os.environ.get("YEARS", "1990-2100").split("-"))
    have = subprocess.run(["gh", "release", "view", f"{SID}-files", "--json", "assets", "-q", ".assets[].name"], capture_output=True, text=True).stdout.split()
    f = connect()
    years = sorted((int(n) for n in f.nlst() if n.isdigit()), reverse=True)
    this = dt.date.today().year
    for y in years:
        if not lo <= y <= hi or (f"{SID}4_{y}.jsonl.gz" in have and y != this):
            continue
        p, n = year(f, y)
        if p is None:
            break
        if TEST:
            print(n, gzip.open(p, "rt", encoding="utf-8").read()[:3000]); return
        p2 = p.with_name(f"{SID}4_{y}.jsonl.gz"); p.rename(p2)
        store_release(f"{SID}-files", TITLE, p2)
        subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p2), "--clobber"], capture_output=True)
        print(y, n)


if __name__ == "__main__":
    main()
