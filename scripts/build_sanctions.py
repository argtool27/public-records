"""Build the sanctions set: every person, company, vessel and aircraft on the US Treasury (OFAC) SDN and consolidated
lists, as published (names, aliases, addresses, dates of birth, identity documents, programmes).
Usage: python3 build_sanctions.py OUT_DIR FOLDER   (folder holds sanctions_*_SDN.XML.gz and *_CONSOLIDATED.XML.gz)"""
import collections, glob, gzip, json, os, pathlib, re, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

C = "Sanctions lists"


def main():
    out, folder = pathlib.Path(sys.argv[1]), sys.argv[2]
    sh = bc.Shards(); counts = collections.Counter(); seen = set()
    for part, lst in (("_SDN.XML", "OFAC SDN list"), ("_CONSOLIDATED.XML", "OFAC consolidated (non-SDN) list")):
        f = sorted(glob.glob(os.path.join(folder, f"sanctions_*{part}.gz")))
        if not f:
            continue
        root = ET.parse(gzip.open(f[-1])).getroot()
        ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
        t = lambda el, k: (el.findtext(ns + k) or "").strip() if el is not None else ""
        for e in root.iter(ns + "sdnEntry"):
            uid = t(e, "uid")
            if uid in seen:
                continue
            seen.add(uid)
            typ = t(e, "sdnType"); name = " ".join(x for x in (t(e, "firstName"), t(e, "lastName")) if x)
            progs = [p.text.strip() for p in e.iter(ns + "program") if p.text]
            akas = [" ".join(x for x in (t(a, "firstName"), t(a, "lastName")) if x) for a in e.iter(ns + "aka")]
            addrs = [", ".join(x for x in (t(a, "address1"), t(a, "address2"), t(a, "city"), t(a, "stateOrProvince"), t(a, "postalCode"), t(a, "country")) if x) for a in e.iter(ns + "address")]
            ctries = list(dict.fromkeys([t(a, "country") for a in e.iter(ns + "address") if t(a, "country")] + [t(a, "country") for a in e.iter(ns + "nationality")] + [t(a, "country") for a in e.iter(ns + "citizenship")]))
            ids = [f"{t(i, 'idType')} {t(i, 'idNumber')}" + (f" ({t(i, 'idCountry')})" if t(i, "idCountry") else "") for i in e.iter(ns + "id")]
            dob = [t(d, "dateOfBirth") for d in e.iter(ns + "dateOfBirthItem")]; pob = [t(d, "placeOfBirth") for d in e.iter(ns + "placeOfBirthItem")]
            url = f"https://sanctionssearch.ofac.treas.gov/Details.aspx?id={uid}"
            ves = e.find(ns + "vesselInfo")
            extra = "; ".join(x for x in (t(e, "title"), t(e, "remarks"), ("vessel: " + ", ".join(x for x in (t(ves, "vesselType"), "flag " + t(ves, "vesselFlag") if t(ves, "vesselFlag") else "", "owner " + t(ves, "vesselOwner") if t(ves, "vesselOwner") else "") if x)) if ves is not None else "") if x)
            head = f"Sanctioned by the United States ({lst}): {', '.join(progs)}"
            if typ == "Individual":
                sh.person(C, {"n": name, "r": "; ".join(x for x in (head, ("born " + ", ".join(dob)) if dob else "", ("in " + "; ".join(pob)) if pob else "", ("countries: " + ", ".join(ctries)) if ctries else "",
                                                                    ("also known as " + "; ".join(akas[:12])) if akas else "", ("documents: " + "; ".join(ids[:12])) if ids else "", extra, ("addresses: " + " | ".join(addrs[:6])) if addrs else "") if x)[:1800],
                              "co": "US Treasury sanctions list (OFAC)", "x": url})
                for a in akas[:12]:   # an alias is searchable in its own right
                    sh.person(C, {"n": a, "r": f"Alias of {name}. {head}", "co": "US Treasury sanctions list (OFAC)", "x": url})
            else:
                rid = "OFAC" + uid
                sh.company(C, {"id": rid, "n": name, "t": "; ".join(ids[:3])[:120], "e": {"Entity": "Company or organisation", "Vessel": "Vessel", "Aircraft": "Aircraft"}.get(typ, typ), "s": head[:200],
                               "k": "; ".join(x for x in (", ".join(ctries), extra) if x)[:200], "a": " | ".join(addrs[:3])[:300], "o": "", "h": ("Also known as: " + "; ".join(akas[:15]))[:500] if akas else "", "x": url, "src": "US Treasury OFAC sanctions lists"})
                sh.detail(C, rid, {"kv": [[k, v] for k, v in (("List", lst), ("Type", typ), ("Programmes", ", ".join(progs)), ("Countries", ", ".join(ctries)), ("Identifiers", "; ".join(ids)), ("Also known as", "; ".join(akas)),
                                                              ("Addresses", " | ".join(addrs)), ("Notes", extra)) if v]})
                for a in akas[:15]:
                    sh.company(C, {"id": rid, "n": a, "e": "Alias", "s": f"Alias of {name}. {head}"[:220], "k": ", ".join(ctries)[:120], "x": url, "src": "US Treasury OFAC sanctions lists"})
            counts[typ] += 1
    bc.DT_META.clear(); bc.DT_RAW = 20_000_000
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("sn_" + x["zip"])); x["zip"], x["set"] = "sn_" + x["zip"], "sanctions"
    (out / "sanctions.json").write_text(json.dumps({"counts": {"Sanctions lists people, companies, vessels and aircraft sanctioned by the United States (OFAC)": sum(counts.values())}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"counts": counts, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
