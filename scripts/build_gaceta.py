"""Build the Paraguay company-notices set from the Gaceta Oficial "Avisos y Anuncios" section: every notice a company
published (shareholder meetings, statute changes, quota transfers, formations, share issues, dissolutions), with the
notice text, RUC, deed, notary and registry entry as printed.
Usage: python3 build_gaceta.py OUT_DIR FOLDER"""
import collections, glob, gzip, hashlib, json, os, pathlib, re, sys, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

C = "Paraguay"
SRC = "Paraguay Gaceta Oficial company notices"
key = lambda s: re.sub(r"[^A-Z0-9]+", " ", unicodedata.normalize("NFKD", s.upper()).encode("ascii", "ignore").decode()).strip()
HEAD = re.compile(r"(?m)^([^\n]{3,110})\n((?:[^\n]{1,60}\n)?)([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ]{5,48}?)\s*:\s*")
SKIP = re.compile(r"GACETA OFICIAL|S U M A R I O|^P[aá]g\.|^- ")


def main():
    out, folder = pathlib.Path(sys.argv[1]), sys.argv[2]
    cos = {}; seen = set(); n = 0
    for f in sorted(glob.glob(os.path.join(folder, "py_gaceta_*.jsonl.gz"))):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            for ch in re.split(r"Dep[oó]sito\s+N[º°o.]*\s*\d+[^\n]*\n", r.get("text") or ""):
                m = None
                for m in HEAD.finditer(ch):
                    pass                                   # the last heading in the chunk is the notice's own
                if not m or SKIP.search(m.group(1)):
                    continue
                g1, g2 = m.group(1).strip(), m.group(2).strip()
                if re.match(r"(?i)(asamblea|convocatoria|modificaci|constituci|emisi|disoluci|transcripci|aumento|fusi)", g1):
                    g1, g2 = g2, ""
                name = re.sub(r"[«»\"“”]", "", (g1 + " " + g2) if g2 and g2.upper() == g2 else g1).strip(" .-")
                typ = m.group(3).strip().capitalize()
                body = re.sub(r"\s+", " ", ch[m.end():]).strip()
                body = re.sub(r"P[aá]g\. \d+ GACETA OFICIAL[^-]*- Asunci[oó]n, [^ ]+ de \w+ de \d{4} ?", "", body)
                if len(name) < 3 or len(body) < 40 or name.upper() != name:
                    continue
                k = key(name); d = (k, typ, key(body[:160]))
                e = cos.setdefault(k, {"n": name, "ruc": "", "ev": []})
                ruc = re.search(r"RUC\s*N?[°ºo.]*\s*:?\s*(\d[\d.]{5,10}\s*-\s*\d)", body)
                if ruc and not e["ruc"]:
                    e["ruc"] = re.sub(r"[.\s]", "", ruc.group(1))
                if d in seen:                              # the same notice runs several days: keep first and last date
                    for ev in e["ev"]:
                        if ev[3] == d:
                            ev[4] = max(ev[4], r["date"])
                    continue
                seen.add(d); e["ev"].append([r["date"], typ, body[:1500], d, r["date"], r["url"]]); n += 1
    sh = bc.Shards()
    for k, e in cos.items():
        ev = sorted(e["ev"], key=lambda x: x[0], reverse=True)
        types = collections.Counter(x[1] for x in ev)
        rid = "PYGZ" + hashlib.sha1(k.encode()).hexdigest()[:12]
        sh.company(C, {"id": rid, "n": e["n"], "t": ("RUC " + e["ruc"]) if e["ruc"] else "", "s": f"{len(ev)} notice{'s' if len(ev) != 1 else ''} in the official gazette, latest {ev[0][0]}",
                       "k": "; ".join(f"{t} ({c})" for t, c in types.most_common(4))[:160], "h": ev[0][2][:300], "x": ev[0][5], "src": SRC})
        sh.detail(C, rid, {"kv": [[f"{x[0]}{(' to ' + x[4]) if x[4] != x[0] else ''}: {x[1]}", x[2]] for x in ev[:40]]})
    bc.DT_META.clear(); bc.DT_RAW = 20_000_000
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("gz_" + x["zip"])); x["zip"], x["set"] = "gz_" + x["zip"], "gaceta"
    (out / "gaceta.json").write_text(json.dumps({"counts": {"Paraguay companies with notices in the official gazette": len(cos)}, "shards": shards}, ensure_ascii=False))
    top = collections.Counter(x[1] for e in cos.values() for x in e["ev"]).most_common(12)
    print(json.dumps({"companies": len(cos), "notices": n, "with_ruc": sum(1 for e in cos.values() if e["ruc"]), "types": top, "shards": len(shards)}, ensure_ascii=False))
    print([e["n"] for e in list(cos.values())[:12]])


if __name__ == "__main__":
    main()
