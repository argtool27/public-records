"""Build the GLEIF set: entities with an LEI in Latin America and the Caribbean, with parents and subsidiaries.
Usage: python3 build_gleif.py OUT_DIR gleif_latam_caribbean.jsonl.gz"""
import collections, gzip, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402
import pycountry

FIX = {"BO": "Bolivia", "VE": "Venezuela", "VG": "British Virgin Islands", "CW": "Curaçao", "BQ": "Bonaire, Sint Eustatius and Saba", "SX": "Sint Maarten", "TC": "Turks and Caicos Islands"}
REL = {"IS_DIRECTLY_CONSOLIDATED_BY": "Direct parent", "IS_ULTIMATELY_CONSOLIDATED_BY": "Ultimate parent", "IS_FUND-MANAGED_BY": "Fund manager", "IS_SUBFUND_OF": "Umbrella fund", "IS_FEEDER_TO": "Master fund",
       "IS_INTERNATIONAL_BRANCH_OF": "Head office"}
CH = {"IS_DIRECTLY_CONSOLIDATED_BY": "Direct subsidiary", "IS_ULTIMATELY_CONSOLIDATED_BY": "Ultimate subsidiary", "IS_FUND-MANAGED_BY": "Fund managed", "IS_SUBFUND_OF": "Sub-fund", "IS_FEEDER_TO": "Feeder fund",
      "IS_INTERNATIONAL_BRANCH_OF": "Branch"}
cn = lambda c: FIX.get(c) or getattr(pycountry.countries.get(alpha_2=c), "name", c) if c else ""
flag = lambda c: "".join(chr(0x1F1E6 + ord(x) - 65) for x in c)


def main():
    out = pathlib.Path(sys.argv[1]); sh = bc.Shards(); counts = collections.Counter(); codes = {}
    REGION = set("AR BO BR CL CO CR CU DO EC SV GT GY HT HN JM MX NI PA PY PE SR TT UY VE BS BB BZ VG KY AW CW AG DM GD KN LC VC TC AI BM PR MS SX BQ GF GP MQ".split())
    for line in gzip.open(sys.argv[2], "rt", encoding="utf-8"):
        e = json.loads(line)
        code = next((c for c in (e["country"], e["hq"], e["jur"][:2]) if c in REGION), None)
        if not code or not e["name"]:
            continue
        country = cn(code); codes[country] = code
        url = f"https://search.gleif.org/#/record/{e['lei']}"
        par = [[REL.get(t, t.replace("_", " ").capitalize()), nm or lei, cn(c), lei] for t, lei, nm, c in e["parents"]]
        chi = [[CH.get(t, t.replace("_", " ").capitalize()), nm or lei, cn(c), lei] for t, lei, nm, c in e["children"]]
        up = next((p for p in par if p[0] == "Ultimate parent"), None) or (par[0] if par else None)
        rec = {"id": "LEI" + e["lei"], "n": e["name"], "t": "LEI " + e["lei"], "s": "; ".join(x for x in (e["status"].capitalize(), ("LEI " + e["lei_status"].lower()) if e["lei_status"] else "") if x),
               "k": "; ".join(x for x in (e["form"], e["category"].replace("_", " ").lower() if e["category"] not in ("", "GENERAL") else "") if x), "a": e["addr"] + (", " + cn(e["country"]) if e["country"] != code else ""),
               "h": "; ".join(x for x in ((f"Registry number {e['reg_no']}" if e["reg_no"] else ""), (f"{up[0]}: {up[1]} ({up[2]})" if up else ""), (f"{len(chi)} subsidiaries or managed funds reported" if chi else ""),
                                          ("also known as " + "; ".join(e["other"])) if e["other"] else "") if x)[:400],
               "x": url, "src": "GLEIF legal-entity register (LEI)"}
        sh.company(country, rec); counts[country] += 1
        d = {"kv": [[k, v] for k, v in (("LEI", e["lei"]), ("Registered in", cn(e["country"])), ("Headquarters", e["hq_addr"]), ("Governing jurisdiction", e["jur"]), ("Registry number", e["reg_no"]),
                                        ("Registration authority code", e["reg_auth"]), ("Legal form", e["form"]), ("Entity created", e["created"]), ("LEI first issued", e["lei_since"]), ("LEI record updated", e["updated"])) if v]}
        if par: d["pr"] = par
        if chi: d["ch"] = chi
        sh.detail(country, rec["id"], d)
        for role, nm, c, lei in par:
            sh.person(country, {"n": nm, "r": f"{role} (company{', ' + c if c else ''})", "co": e["name"], "x": url}); counts[country] += 1
    bc.DT_META.clear(); bc.DT_RAW = 8_000_000
    for c in counts:
        bc.DT_META[c] = M
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("gl_" + x["zip"])); x["zip"], x["set"] = "gl_" + x["zip"], "gleif"
    (out / "gleif.json").write_text(json.dumps({"counts": {f"{c} entities with an LEI and their parents (GLEIF)": n for c, n in counts.items()}, "flags": {c: flag(codes[c]) for c in counts}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"top": counts.most_common(50), "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


M = {"pr": {"title": "Parents, fund managers and head offices", "src": "GLEIF relationship records, as reported by the entity itself to its LEI issuer", "cols": ["Relationship", "Name", "Country", "LEI"]},
     "ch": {"title": "Subsidiaries, branches and managed funds", "src": "GLEIF relationship records reported by the other entity; up to 200 shown", "cols": ["Relationship", "Name", "Country", "LEI"]}}

if __name__ == "__main__":
    main()
