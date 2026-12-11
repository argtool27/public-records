"""Build the offshore-leaks set from the ICIJ Offshore Leaks Database (Panama Papers, Paradise Papers, Pandora Papers,
Bahamas Leaks, Offshore Leaks): entities of Latin American and Caribbean jurisdictions, and entities elsewhere that the
data links to a Latin American or Caribbean country, with their officers, shareholders, beneficiaries and intermediaries.

Usage: python3 build_leaks.py OUT_DIR FOLDER_WITH_CSVS
Source and licence: ICIJ Offshore Leaks Database, https://offshoreleaks.icij.org (ODbL 1.0, contents CC BY-SA).
"""
import collections, csv, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

csv.field_size_limit(10 ** 9)
JUR = {"BAH": "Bahamas", "BHS": "Bahamas", "BVI": "British Virgin Islands", "VG": "British Virgin Islands", "VGB": "British Virgin Islands", "KNA": "Saint Kitts and Nevis", "KN": "Saint Kitts and Nevis",
       "AW": "Aruba", "ABW": "Aruba", "PMA": "Panama", "PAN": "Panama", "PA": "Panama", "BRB": "Barbados", "BB": "Barbados", "BM": "Bermuda", "BMU": "Bermuda", "KY": "Cayman Islands", "CYM": "Cayman Islands",
       "CAYMN": "Cayman Islands", "ANG": "Anguilla", "AIA": "Anguilla", "AI": "Anguilla", "BLZ": "Belize", "BZ": "Belize", "CRI": "Costa Rica", "CR": "Costa Rica", "URY": "Uruguay", "UY": "Uruguay",
       "CW": "Curaçao", "CUW": "Curaçao", "AN": "Netherlands Antilles", "ANT": "Netherlands Antilles", "AG": "Antigua and Barbuda", "ATG": "Antigua and Barbuda", "DM": "Dominica", "DMA": "Dominica",
       "LC": "Saint Lucia", "LCA": "Saint Lucia", "VC": "Saint Vincent and the Grenadines", "VCT": "Saint Vincent and the Grenadines", "TC": "Turks and Caicos Islands", "TCA": "Turks and Caicos Islands",
       "GD": "Grenada", "GRD": "Grenada", "DO": "Dominican Republic", "DOM": "Dominican Republic", "TT": "Trinidad and Tobago", "TTO": "Trinidad and Tobago", "JM": "Jamaica", "JAM": "Jamaica"}
REGION = {"ARG": "Argentina", "BOL": "Bolivia", "BRA": "Brazil", "CHL": "Chile", "COL": "Colombia", "CRI": "Costa Rica", "CUB": "Cuba", "DOM": "Dominican Republic", "ECU": "Ecuador", "SLV": "El Salvador",
          "GTM": "Guatemala", "GUY": "Guyana", "HTI": "Haiti", "HND": "Honduras", "JAM": "Jamaica", "MEX": "Mexico", "NIC": "Nicaragua", "PAN": "Panama", "PRY": "Paraguay", "PER": "Peru", "SUR": "Suriname",
          "TTO": "Trinidad and Tobago", "URY": "Uruguay", "VEN": "Venezuela", "BHS": "Bahamas", "BRB": "Barbados", "BLZ": "Belize", "VGB": "British Virgin Islands", "CYM": "Cayman Islands", "ABW": "Aruba",
          "CUW": "Curaçao", "ATG": "Antigua and Barbuda", "DMA": "Dominica", "GRD": "Grenada", "KNA": "Saint Kitts and Nevis", "LCA": "Saint Lucia", "VCT": "Saint Vincent and the Grenadines",
          "TCA": "Turks and Caicos Islands", "AIA": "Anguilla", "BMU": "Bermuda", "PRI": "Puerto Rico", "MSR": "Montserrat", "SXM": "Sint Maarten"}
LATAM = {k for k, v in REGION.items() if v in ("Argentina", "Bolivia", "Brazil", "Chile", "Colombia", "Costa Rica", "Cuba", "Dominican Republic", "Ecuador", "El Salvador", "Guatemala", "Guyana", "Haiti", "Honduras",
                                                "Jamaica", "Mexico", "Nicaragua", "Paraguay", "Peru", "Suriname", "Trinidad and Tobago", "Uruguay", "Venezuela", "Puerto Rico")}
ROLE = lambda l: (l or "officer").strip().rstrip(" of").strip().capitalize()


def rd(folder, name):
    return csv.DictReader(open(pathlib.Path(folder) / name, encoding="utf-8", errors="replace"))


def main():
    out, folder = pathlib.Path(sys.argv[1]), sys.argv[2]
    sh = bc.Shards()
    ents = {}
    for r in rd(folder, "nodes-entities.csv"):
        codes = [c for c in r["country_codes"].split(";") if c]
        country = JUR.get(r["jurisdiction"]) or ("Other offshore jurisdictions" if any(c in LATAM for c in codes) else None)
        if country == "Uruguay":
            country = "Other offshore jurisdictions"
        if not country or not r["name"].strip():
            continue
        ents[r["node_id"]] = {"c": country, "n": r["name"].strip(), "r": r, "off": [], "lk": [REGION.get(c) or c for c in codes]}
    others = {}
    for r in rd(folder, "nodes-others.csv"):
        country = JUR.get(r["jurisdiction"])
        if country and r["name"].strip():
            ents[r["node_id"]] = {"c": country, "n": r["name"].strip(), "r": dict(r, company_type=r.get("type", ""), address="", status="", service_provider="", inactivation_date=r.get("closed_date", "")), "off": [], "lk": []}
    people = {}
    for f in ("nodes-officers.csv", "nodes-intermediaries.csv"):
        for r in rd(folder, f):
            people[r["node_id"]] = (r["name"].strip(), r.get("countries", ""), f.startswith("nodes-int"))
    links = collections.defaultdict(list)
    n_rel = 0
    for r in rd(folder, "relationships.csv"):
        if r["rel_type"] not in ("officer_of", "intermediary_of"):
            continue
        a, b = r["node_id_start"], r["node_id_end"]
        if b in ents and (a in people or a in ents):
            nm, ctry, inter = people[a] if a in people else (ents[a]["n"], "", False)
            if nm:
                links[b].append((nm, ROLE(r["link"]), ctry, a, r["start_date"], r["end_date"])); n_rel += 1
    counts = collections.Counter()
    for nid, e in ents.items():
        r = e["r"]
        ls = links.get(nid, [])
        seen, offs = set(), []
        for nm, role, ctry, a, d1, d2 in ls:
            k = (nm.upper(), role)
            if k in seen:
                continue
            seen.add(k); offs.append(f"{nm} ({role})")
            sh.person(e["c"], {"n": nm, "r": role + (f", {d1}" if d1 else "") + (f" to {d2}" if d2 else "") + (f"; linked to {ctry}" if ctry else ""), "co": e["n"], "x": f"https://offshoreleaks.icij.org/nodes/{a}"})
            counts[e["c"]] += 1
        dates = "; ".join(f"{lab} {r[k]}" for lab, k in (("incorporated", "incorporation_date"), ("inactive", "inactivation_date"), ("struck off", "struck_off_date")) if r.get(k))
        rec = {"id": "ICIJ" + nid, "n": e["n"], "s": "; ".join(x for x in (r.get("status", ""), dates) if x), "k": "; ".join(x for x in ((r.get("jurisdiction_description") or "") if e["c"].startswith("Other") else "", r.get("company_type", ""), ("agent: " + r["service_provider"]) if r.get("service_provider") else "") if x),
               "a": (r.get("address") or "")[:200], "o": "; ".join(offs[:40])[:1800], "h": ("Linked to: " + ", ".join(dict.fromkeys(e["lk"]))) if e["lk"] else "",
               "x": f"https://offshoreleaks.icij.org/nodes/{nid}", "src": "ICIJ Offshore Leaks Database: " + r.get("sourceID", "")}
        if r.get("former_name"):
            rec["h"] = (rec["h"] + "; " if rec["h"] else "") + "formerly " + r["former_name"][:120]
        sh.company(e["c"], rec)
        counts[e["c"]] += 1
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("lk_" + x["zip"]))
        x["zip"], x["set"] = "lk_" + x["zip"], "leaks"
    (out / "leaks.json").write_text(json.dumps({"counts": {f"{c} offshore entities and officers (ICIJ Offshore Leaks)": n for c, n in counts.items()}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"entities": len(ents), "links": n_rel, "top": counts.most_common(14), "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
