"""Build the "mirror trade" set: companies in countries that publish no declaration-level customs data, seen from the
other side. Every foreign supplier or consignee located in one of those countries that is named in the customs records
the archive holds (Colombia DIAN; Peru SUNAT where the supplier is given) becomes a record in its own country, with the
Colombian or Peruvian counterparties, values, months and flows. Nothing is inferred: the names, countries and values are
exactly those the declaring country's customs published.

Usage: python3 build_mirror.py OUT_DIR co_dian=DIR [pe_aduanas=DIR]"""
import collections, glob, gzip, hashlib, json, os, pathlib, re, sys, unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

# country as DIAN writes it (Spanish, UN names) or SUNAT (ISO alpha-2) -> the app's country name
CN = {"Ecuador": "Ecuador", "Venezuela (República Bolivariana de)": "Venezuela", "Venezuela": "Venezuela", "Guyana": "Guyana", "Suriname": "Suriname",
      "Panamá": "Panama", "Costa Rica": "Costa Rica", "Guatemala": "Guatemala", "Honduras": "Honduras", "El Salvador": "El Salvador", "Nicaragua": "Nicaragua",
      "Belice": "Belize", "República Dominicana": "Dominican Republic", "Bolivia (Estado Plurinacional de)": "Bolivia", "Bolivia": "Bolivia", "México": "Mexico",
      "Argentina": "Argentina", "Haití": "Haiti", "Jamaica": "Jamaica", "Trinidad y Tabago": "Trinidad and Tobago", "Trinidad y Tobago": "Trinidad and Tobago",
      "Barbados": "Barbados", "Bahamas": "Bahamas", "Cuba": "Cuba", "Puerto Rico": "Puerto Rico", "Curaçao": "Curaçao", "Aruba": "Aruba",
      "Islas Vírgenes Británicas": "British Virgin Islands", "Islas Caimán": "Cayman Islands", "Bermuda": "Bermuda", "Bermudas": "Bermuda",
      "EC": "Ecuador", "VE": "Venezuela", "GY": "Guyana", "SR": "Suriname", "PA": "Panama", "CR": "Costa Rica", "GT": "Guatemala", "HN": "Honduras", "SV": "El Salvador",
      "NI": "Nicaragua", "BZ": "Belize", "DO": "Dominican Republic", "BO": "Bolivia", "MX": "Mexico", "AR": "Argentina", "HT": "Haiti", "JM": "Jamaica", "TT": "Trinidad and Tobago",
      "BB": "Barbados", "BS": "Bahamas", "CU": "Cuba", "PR": "Puerto Rico", "CW": "Curaçao", "AW": "Aruba", "VG": "British Virgin Islands", "KY": "Cayman Islands", "BM": "Bermuda"}
CN.update({k.upper(): v for k, v in list(CN.items())})   # DIAN writes country names in capitals (MÉXICO, PANAMÁ)
TAIL = re.compile(r"^(.*?)\s*\(([^()]*)\)\s*$")


def split_partner(label):
    """'NAME (City, Country)' or 'NAME (Country)' -> (name, country as written, city)"""
    m = TAIL.match(label)
    if not m:
        return label.strip(), "", ""
    name, inside = m.group(1).strip(), m.group(2).strip()
    if ", " in inside:
        city, country = inside.rsplit(", ", 1)
        return name, country.strip(), city.strip()
    return name, inside, ""


def main():
    out = pathlib.Path(sys.argv[1])
    inputs = dict(a.split("=", 1) for a in sys.argv[2:])
    ents = {}

    def ent(country, name):
        k = (country, bc._pkey(name))
        e = ents.get(k)
        if e is None:
            e = ents[k] = {"n": name, "tot": collections.Counter(), "cp": collections.Counter(), "cpdoc": {}, "months": set(), "cities": collections.Counter(), "src": set(), "yv": collections.Counter()}
        return e

    if "co_dian" in inputs:
        for f in sorted(glob.glob(os.path.join(inputs["co_dian"], "co_dian_*_*.jsonl.gz"))):
            for line in gzip.open(f, "rt", encoding="utf-8"):
                r = json.loads(line)
                if "name" not in r:
                    continue
                fl = "Supplier to Colombian importers" if r["flow"] == "I" else "Consignee of Colombian exporters"
                for label, v in r.get("partners", []):
                    name, ctry, city = split_partner(label)
                    c = CN.get(ctry) or CN.get(ctry.upper())
                    if not c or len(name) < 3:
                        continue
                    e = ent(c, name)
                    e["tot"][fl] += v; e["months"].add(r["ym"]); e["src"].add("DIAN"); e["yv"][r["ym"][:4]] += v
                    e["cp"][(fl, r["name"], r.get("doc", ""))] += v
                    if city: e["cities"][city] += v
    if "pe_aduanas" in inputs:
        best = {}
        for f in sorted(glob.glob(os.path.join(inputs["pe_aduanas"], "pe_aduanas*_*.jsonl.gz"))):
            best[f[-17:-9]] = f
        for f in sorted(best.values()):
            for line in gzip.open(f, "rt", encoding="utf-8"):
                r = json.loads(line)
                fl = "Supplier to Peruvian importers" if r["flow"] == "I" else "Consignee of Peruvian exporters"
                for p in r.get("partners", []):
                    if len(p) < 3 or not p[0] or len(p[0]) < 3:
                        continue
                    c = CN.get(p[2]) or CN.get(str(p[2]).upper())
                    if not c:
                        continue
                    ym = f"20{r['week'][6:8]}-{r['week'][4:6]}"
                    e = ent(c, p[0])
                    e["tot"][fl] += p[1]; e["months"].add(ym); e["src"].add("SUNAT"); e["yv"][ym[:4]] += p[1]
                    e["cp"][(fl, r["name"], "RUC " + r["doc"] if str(r.get("doc_type")) == "4" else "")] += p[1]
    sh = bc.Shards()
    srcs = {"DIAN": "Colombia customs declarations (DIAN monthly statistics files)", "SUNAT": "Peru customs declarations (SUNAT weekly databases)"}
    counts = collections.Counter()
    for (country, k), e in ents.items():
        rid = "MIRR" + hashlib.sha1(f"{country}|{k}".encode()).hexdigest()[:12]
        ms = sorted(e["months"])
        rows = [[fl, nm, doc, f"{v:,}"] for (fl, nm, doc), v in e["cp"].most_common(60)]
        rec = {"id": rid, "n": e["n"], "t": "", "e": "Company or organisation" if bc.CO_WORDS.search(e["n"]) or re.search(r"\b(INC|LLC|LTD|CORP|S\.?A\.?|GMBH|BV|NV|CO)\b\.?$", e["n"], re.I) else "",
               "s": "; ".join(f"{fl}: USD {v:,} FOB" for fl, v in e["tot"].most_common()) + f" ({ms[0]} to {ms[-1]})",
               "k": "Seen in the customs records of " + " and ".join(sorted({"Colombia" if s == "DIAN" else "Peru" for s in e["src"]})) + f"; {len(e['cp'])} counterparties", "a": ", ".join(c for c, _ in e["cities"].most_common(2)),
               "o": "; ".join(f"{nm} ({'buyer' if fl.startswith('Supplier') else 'seller'})" for (fl, nm, doc), v in e["cp"].most_common(12))[:900],
               "x": "https://www.dian.gov.co/dian/cifras/Paginas/Bases-Estadisticas-de-Comercio-Exterior-Importaciones-y-Exportaciones.aspx" if "DIAN" in e["src"] else "http://www.aduanet.gob.pe/aduanas/informae/presentacion_bases_web.htm",
               "src": "Mirror trade: " + "; ".join(srcs[s] for s in sorted(e["src"])), "v": sum(e["tot"].values()), "yv": ",".join(f"{y}:{v}" for y, v in sorted(e["yv"].items(), reverse=True))}
        sh.company(country, rec)
        sh.detail(country, rid, {"kv": [[fl + " (FOB, USD)", f"{v:,}"] for fl, v in e["tot"].most_common()] + [["Months seen", f"{len(ms)}, {ms[0]} to {ms[-1]}"], ["Cities on the declarations", ", ".join(c for c, _ in e["cities"].most_common(5))]],
                                 "mr": rows})
        counts[country] += 1
    bc.DT_META.clear()
    for c in counts:
        bc.DT_META[c] = {"mr": {"title": "Counterparties in the customs records of Colombia and Peru", "src": "Foreign suppliers and consignees as named on Colombian (DIAN) and Peruvian (SUNAT) customs declarations; the counterparty is the Colombian or Peruvian importer or exporter. Values are FOB in US dollars",
                               "cols": ["Role", "Counterparty", "Tax ID", "FOB (USD)"]}}
    bc.DT_RAW = 2_000_000
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("mi_" + x["zip"])); x["zip"], x["set"] = "mi_" + x["zip"], "mirror"
    labels = {c: f"{c} companies named in other countries' customs records (mirror trade)" for c in counts}
    (out / "mirror.json").write_text(json.dumps({"counts": {labels[c]: n for c, n in counts.items()}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"counts": counts, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
