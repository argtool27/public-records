"""Uruguay: customs declarations (DUA) published daily by the Dirección Nacional de Aduanas under Ley 19.438 art. 43.

ftp://ftp.aduanas.gub.uy/DUA Diarios XML/<year>/ddYYYYMMDD.zip, one row per declaration item, with the importer's or
exporter's name and document. Kept here as one summary per trader, regime and year: declarations, customs value, weight,
main products (NCM chapter and 8-digit code), countries, customs offices and months. Documents of individuals are dropped.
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
    f.cwd(str(y))
    names = sorted(n for n in f.nlst() if n.lower().endswith(".zip"))
    if TEST:
        names = names[40:43]
    agg, first = {}, True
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
        for m in z.namelist():
            if "ing" not in m.lower():
                continue
            if first:
                print("sample", n, z.namelist(), z.read(m)[:1500].decode("latin-1")); first = False
            try:
                it = ET.iterparse(io.BytesIO(z.read(m)), events=("end",))
                for _, el in it:
                    if not el.tag.startswith("ROW_"):
                        continue
                    g = lambda k: (el.findtext(k) or "").strip()
                    name = re.sub(r"\s+", " ", g("DDDNOMBRE"))
                    if name:
                        tdoc, doc = g("DDTIPO_DOCUM"), re.sub(r"\D", "", g("DDLIBR_TRIBU"))
                        reg = g("DDTIPO_REGI")
                        k = (name.upper(), reg)
                        a = agg.get(k)
                        if a is None:
                            a = agg[k] = {"name": name, "regime": reg, "doc_type": tdoc, "doc": doc, "duas": set(), "items": 0, "value": 0.0, "kg": 0.0,
                                          "ncm": collections.Counter(), "country": collections.Counter(), "office": collections.Counter(), "months": set(), "sub": collections.Counter()}
                        a["duas"].add(g("DDCODI_ADUAN") + "/" + g("DDNUME_CORRE_PUBLICO")); a["items"] += 1
                        v = num(g("DDVAD_INCR")); a["value"] += v; a["kg"] += num(g("DDPESO_NETO"))
                        a["ncm"][g("DDPART_NANDI")[:8]] += v; a["country"][g("DDPUER_EMBAR")] += v; a["office"][g("DDADUAINGEGR") or g("DDCODI_ADUAN")] += 1
                        a["months"].add(n[6:8]); a["sub"][g("DDCODI_REGI")] += 1
                    el.clear()
            except Exception as e:
                print("parse", n, m, repr(e)[:120])
        time.sleep(0.3)
    f.cwd("..")
    p = pathlib.Path(f"/tmp/{SID}_{y}.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for a in agg.values():
            top = lambda c, n=8: [[k, round(v)] for k, v in c.most_common(n) if k]
            fh.write(json.dumps({"year": y, "name": a["name"], "regime": a["regime"], "doc_type": a["doc_type"], "doc": a["doc"], "declarations": len(a["duas"]), "items": a["items"],
                                 "value": round(a["value"]), "kg": round(a["kg"]), "ncm": top(a["ncm"], 10), "countries": top(a["country"]), "offices": top(a["office"], 5),
                                 "months": sorted(a["months"]), "regimes": top(a["sub"], 5)}, ensure_ascii=False) + "\n")
    return p, len(agg)


def main():
    man = load(f"{SID}/manifest.json", {"source": TITLE, "years": {}})
    f = connect()
    years = sorted((int(n) for n in f.nlst() if n.isdigit()), reverse=True)
    this = dt.date.today().year
    for y in years:
        if man["years"].get(str(y), {}).get("complete") and y != this:
            continue
        p, n = year(f, y)
        if p is None:
            break
        if TEST:
            print(n, gzip.open(p, "rt", encoding="utf-8").read()[:3000]); return
        store_release(f"{SID}-files", TITLE, p)
        subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)
        man["years"][str(y)] = {"complete": True, "traders": n, "asset": p.name, "updated": now()}
        save(f"{SID}/manifest.json", man); print(y, n)
    man["last_run"] = now(); save(f"{SID}/manifest.json", man)


if __name__ == "__main__":
    main()
