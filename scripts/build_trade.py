"""Build the Trade, Transport & Commodities app's search files: aircraft, ship and mining-title registers and lists of
exporters and importers, one record per owner, operator or holder (a company or a person), with the aircraft, vessels or
titles listed on its page. Same file format as the company apps (see build_companies.write).

ID numbers of individuals (CPF, DNI, RUT...) are never kept; company tax IDs are."""
import csv, hashlib, json, os, pathlib, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_companies as bc  # noqa: E402

RAB_COLS = ["Registration", "Role", "Manufacturer", "Model", "Type (ICAO)", "Year built", "Registered", "Status / encumbrance", "Use"]


def _clean_rab_name(n):
    return re.sub(r"\s*R\d{6}$", "", re.sub(r"\s{2,}", " ", n or "")).strip()


def _cnpj(d):
    d = re.sub(r"\D", "", d or "")
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if len(d) == 14 else ""


def brazil_rab(sh, path):
    """Brazil: ANAC's Registro Aeronáutico Brasileiro (RAB) open data. One record per owner or operator, with every
    aircraft they hold. Company owners keep their CNPJ; CPF numbers of individual owners are dropped."""
    f = open(path, encoding="utf-8-sig", errors="replace")
    first = f.readline()
    if not first.startswith('"MARCAS"'):
        pass  # the first line is "Atualizado em: <date>"
    else:
        f.seek(0)
    updated = re.sub(r"[^0-9-]", "", first) if not first.startswith('"') else ""
    ents = {}
    for r in csv.DictReader(f, delimiter=";"):
        mark = (r.get("MARCAS") or "").strip()
        if not mark:
            continue
        reg = mark[:2] + "-" + mark[2:]
        status = "; ".join(x for x in ((r.get("DS_GRAVAME") or "").strip(), ("cancelled " + r["DT_CANC"].strip() + (" (" + r["DS_MOTIVO_CANC"].strip() + ")" if (r.get("DS_MOTIVO_CANC") or "").strip() else "")) if (r.get("DT_CANC") or "").strip() else "") if x)
        use = (r.get("NM_PROPOSITO_CAVE") or r.get("TP_OPERACAO") or "").strip().title()
        for col, role in (("PROPRIETARIOS", "Owner"), ("OPERADORES", "Operator")):
            try:
                people = json.loads(r.get(col) or "[]")
            except ValueError:
                continue
            for p in people:
                name = _clean_rab_name(p.get("NOME", ""))
                if not name or name.lower().startswith("indispon"):
                    continue
                doc = re.sub(r"\D", "", p.get("DOCUMENTO") or "")
                cn = _cnpj(doc)
                key = cn or ("P:" + bc._pkey(name))
                e = ents.get(key)
                if e is None:
                    e = ents[key] = {"n": name, "t": cn, "uf": {}, "rows": [], "own": 0, "op": 0, "models": {}}
                pct = (p.get("PERCENTUAL") or "").strip()
                rl = role + (f" ({pct.rstrip('0').rstrip('.')}%)" if role == "Owner" and pct and not pct.startswith("100") and pct[:1].isdigit() else "")
                e["own" if role == "Owner" else "op"] += 1
                uf = (p.get("UF") or "").strip()
                if uf and not uf.lower().startswith("indispon"):
                    e["uf"][uf] = e["uf"].get(uf, 0) + 1
                model = " ".join(x for x in ((r.get("NM_FABRICANTE") or "").strip(), (r.get("DS_MODELO") or "").strip()) if x)
                if model:
                    e["models"][model] = e["models"].get(model, 0) + 1
                e["rows"].append([reg, rl, (r.get("NM_FABRICANTE") or "").strip(), (r.get("DS_MODELO") or "").strip(), (r.get("CD_TIPO_ICAO") or "").strip(),
                                  (r.get("NR_ANO_FABRICACAO") or "").strip().lstrip("0"), (r.get("DT_MATRICULA") or "").strip()[:10], status, use])
    top = lambda d, n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])[:n]]
    for key, e in ents.items():
        rid = "BRAC" + hashlib.sha1(key.encode()).hexdigest()[:12]
        live = sum(1 for x in e["rows"] if "cancel" not in x[7].lower())
        parts = [f"{e['own']} aircraft owned" if e["own"] else "", f"{e['op']} operated" if e["op"] else ""]
        sh.company("Brazil", {"id": rid, "n": e["n"], "t": e["t"], "s": ", ".join(x for x in parts if x) + (f" ({live} not cancelled)" if live != len(e["rows"]) else ""),
                              "k": "; ".join(top(e["models"], 2))[:120], "a": ", ".join(top(e["uf"], 4)),
                              "x": "https://sistemas.anac.gov.br/aeronaves/cons_rab.asp", "src": "ANAC Registro Aeronáutico Brasileiro (RAB)"})
        rows = sorted(e["rows"], key=lambda x: ("cancel" in x[7].lower(), x[0]))
        kv = [["Aircraft as owner", str(e["own"])], ["Aircraft as operator", str(e["op"])], ["Not cancelled", str(live)],
              ["Most common types", "; ".join(top(e["models"], 5))], ["States (UF)", ", ".join(top(e["uf"], 6))],
              ["Register date", updated]]
        sh.detail("Brazil", rid, {"kv": [x for x in kv if x[1] and x[1] != "0"], "ac": rows[:200]})
    return len(ents)


META = {"Brazil": {"ac": {"title": "Aircraft", "src": "ANAC Registro Aeronáutico Brasileiro (RAB) open data; owners' CPF numbers are not kept", "cols": RAB_COLS}}}


def main():
    out = pathlib.Path(sys.argv[1])
    inputs = dict(a.split("=", 1) for a in sys.argv[2:])
    sh, counts, errors = bc.Shards(), {}, []
    bc.DT_META.clear(); bc.DT_META.update(META)
    for label, key, fn in (("Brazil aircraft owners and operators (ANAC RAB)", "br_rab", brazil_rab),):
        if key not in inputs:
            continue
        try:
            counts[label] = fn(sh, inputs[key])
        except Exception as e:
            errors.append(f"{label}: {e!r}"[:300])
    shards = bc.write(sh, out)
    man = {"counts": counts, "errors": errors, "shards": shards}
    (out / "trade.json").write_text(json.dumps(man, ensure_ascii=False))
    print(json.dumps({"counts": counts, "errors": errors, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
