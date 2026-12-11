"""Build the sanctions set: every person, company, vessel and aircraft on the US Treasury (OFAC) SDN and consolidated
lists, the United Nations Security Council list, the UK sanctions list and the EU consolidated list, as published
(names, aliases, addresses, dates of birth, identity documents, programmes).
Usage: python3 build_sanctions.py OUT_DIR FOLDER"""
import collections, glob, gzip, json, os, pathlib, re, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

C = "Sanctions lists"
sh = bc.Shards(); counts = collections.Counter()


def emit(who, lst, uid, person, name, akas, progs, ctries, ids, dob, extra, addrs, url, kind=""):
    name = re.sub(r"\s+", " ", name or "").strip()
    if not name:
        return
    akas = [a for a in dict.fromkeys(re.sub(r"\s+", " ", a).strip() for a in akas) if a and a.upper() != name.upper()]
    head = f"Sanctioned by {who} ({lst})" + (": " + ", ".join(dict.fromkeys(p for p in progs if p)) if progs else "")
    src = f"{who} sanctions list"
    if person:
        sh.person(C, {"n": name, "r": "; ".join(x for x in (head, ("born " + ", ".join(dob)) if dob else "", ("countries: " + ", ".join(ctries)) if ctries else "", ("also known as " + "; ".join(akas[:12])) if akas else "",
                                                            ("documents: " + "; ".join(ids[:12])) if ids else "", extra, ("addresses: " + " | ".join(addrs[:6])) if addrs else "") if x)[:1800], "co": src, "x": url})
        for a in akas[:12]:
            sh.person(C, {"n": a, "r": f"Alias of {name}. {head}"[:400], "co": src, "x": url})
    else:
        rid = uid
        sh.company(C, {"id": rid, "n": name, "t": "; ".join(ids[:3])[:120], "e": kind or "Company or organisation", "s": head[:220], "k": "; ".join(x for x in (", ".join(ctries), extra) if x)[:200], "a": " | ".join(addrs[:3])[:300],
                       "h": ("Also known as: " + "; ".join(akas[:15]))[:500] if akas else "", "x": url, "src": src})
        sh.detail(C, rid, {"kv": [[k, v] for k, v in (("List", f"{who}: {lst}"), ("Programmes", ", ".join(progs)), ("Countries", ", ".join(ctries)), ("Identifiers", "; ".join(ids)), ("Also known as", "; ".join(akas)),
                                                      ("Addresses", " | ".join(addrs)), ("Notes", extra)) if v]})
        for a in akas[:15]:
            sh.company(C, {"id": rid, "n": a, "e": "Alias", "s": f"Alias of {name}. {head}"[:220], "k": ", ".join(ctries)[:120], "x": url, "src": src})
    counts[who] += 1


def latest(folder, pat):
    f = sorted(glob.glob(os.path.join(folder, pat)))
    return ET.parse(gzip.open(f[-1])).getroot() if f else None


def ofac(folder):
    seen = set()
    for part, lst in (("*SDN.XML.gz", "SDN list"), ("*CONSOLIDATED.XML.gz", "consolidated non-SDN list")):
        root = latest(folder, "sanctions_" + part)
        if root is None:
            continue
        ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
        t = lambda el, k: (el.findtext(ns + k) or "").strip() if el is not None else ""
        for e in root.iter(ns + "sdnEntry"):
            uid = t(e, "uid")
            if uid in seen:
                continue
            seen.add(uid)
            typ = t(e, "sdnType"); ves = e.find(ns + "vesselInfo")
            extra = "; ".join(x for x in (t(e, "title"), t(e, "remarks"), ("vessel: " + ", ".join(x for x in (t(ves, "vesselType"), "flag " + t(ves, "vesselFlag") if t(ves, "vesselFlag") else "", "owner " + t(ves, "vesselOwner") if t(ves, "vesselOwner") else "") if x)) if ves is not None else "") if x)
            emit("the United States (OFAC)", lst, "OFAC" + uid, typ == "Individual", " ".join(x for x in (t(e, "firstName"), t(e, "lastName")) if x),
                 [" ".join(x for x in (t(a, "firstName"), t(a, "lastName")) if x) for a in e.iter(ns + "aka")], [p.text.strip() for p in e.iter(ns + "program") if p.text],
                 list(dict.fromkeys([t(a, "country") for a in e.iter(ns + "address") if t(a, "country")] + [t(a, "country") for a in e.iter(ns + "nationality")] + [t(a, "country") for a in e.iter(ns + "citizenship")])),
                 [f"{t(i, 'idType')} {t(i, 'idNumber')}" + (f" ({t(i, 'idCountry')})" if t(i, "idCountry") else "") for i in e.iter(ns + "id")], [t(d, "dateOfBirth") for d in e.iter(ns + "dateOfBirthItem")], extra,
                 [", ".join(x for x in (t(a, "address1"), t(a, "address2"), t(a, "city"), t(a, "stateOrProvince"), t(a, "postalCode"), t(a, "country")) if x) for a in e.iter(ns + "address")],
                 f"https://sanctionssearch.ofac.treas.gov/Details.aspx?id={uid}", {"Vessel": "Vessel", "Aircraft": "Aircraft"}.get(typ, ""))


def un(folder):
    root = latest(folder, "sanctions_*un_consolidated.xml.gz")
    if root is None:
        return
    tx = lambda el, k: (el.findtext(k) or "").strip()
    for tag, person in (("INDIVIDUAL", True), ("ENTITY", False)):
        for e in root.iter(tag):
            name = " ".join(tx(e, k) for k in ("FIRST_NAME", "SECOND_NAME", "THIRD_NAME", "FOURTH_NAME") if tx(e, k))
            adr = [", ".join(x for x in (tx(a, "STREET"), tx(a, "CITY"), tx(a, "STATE_PROVINCE"), tx(a, "COUNTRY")) if x) for a in e.iter(tag + "_ADDRESS")]
            emit("the United Nations Security Council", "consolidated list", "UNSC" + tx(e, "DATAID"), person, name, [tx(a, "ALIAS_NAME") for a in e.iter(tag + "_ALIAS")], [tx(e, "UN_LIST_TYPE") + " " + tx(e, "REFERENCE_NUMBER")],
                 list(dict.fromkeys([v.text.strip() for n in e.iter("NATIONALITY") for v in n.iter("VALUE") if v.text] + [tx(a, "COUNTRY") for a in e.iter(tag + "_ADDRESS") if tx(a, "COUNTRY")])),
                 [f"{tx(d, 'TYPE_OF_DOCUMENT')} {tx(d, 'NUMBER')}" + (f" ({tx(d, 'ISSUING_COUNTRY')})" if tx(d, "ISSUING_COUNTRY") else "") for d in e.iter("INDIVIDUAL_DOCUMENT") if tx(d, "NUMBER")],
                 [tx(d, "DATE") or tx(d, "YEAR") for d in e.iter("INDIVIDUAL_DATE_OF_BIRTH") if tx(d, "DATE") or tx(d, "YEAR")], ("listed " + tx(e, "LISTED_ON") + ". " + tx(e, "COMMENTS1"))[:700], [a for a in adr if a],
                 "https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list")


def uk(folder):
    root = latest(folder, "sanctions_*UK-Sanctions-List.xml.gz")
    if root is None:
        return
    for e in root.iter("Designation"):
        tx = lambda k: (e.findtext(k) or "").strip()
        names = []
        for n in e.iter("Name"):
            nm = " ".join((n.findtext(f"Name{i}") or "").strip() for i in (1, 2, 3, 4, 5, 6) if (n.findtext(f"Name{i}") or "").strip())
            if nm:
                names.append(((n.findtext("NameType") or "") != "Primary Name", nm))
        names.sort()
        if not names:
            continue
        all_text = lambda tag: [x.text.strip() for x in e.iter(tag) if x.text and x.text.strip()]
        adr = [", ".join(x.text.strip() for x in a if x.text and x.text.strip()) for a in e.iter("Address")]
        emit("the United Kingdom", "UK sanctions list", "UKSL" + tx("UniqueID"), tx("IndividualEntityShip") == "Individual", names[0][1], [n for _, n in names[1:]], [tx("RegimeName")],
             list(dict.fromkeys(all_text("Nationality") + all_text("AddressCountry"))), [f"passport {x}" for x in all_text("PassportNumber")] + [f"national ID {x}" for x in all_text("NationalIdentifierNumber")],
             all_text("DOB"), "; ".join(x for x in (tx("SanctionsImposed"), "designated " + tx("DateDesignated"), "; ".join(all_text("Position")), tx("OtherInformation")) if x)[:700], [a for a in adr if a],
             "https://search-uk-sanctions-list.service.gov.uk/", "Vessel" if tx("IndividualEntityShip") == "Ship" else "")


def eu(folder):
    root = latest(folder, "sanctions_*europa*xmlFullSanctionsList*.gz")
    if root is None:
        return
    ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
    for e in root.iter(ns + "sanctionEntity"):
        names = [a.get("wholeName", "") for a in e.iter(ns + "nameAlias") if a.get("wholeName")]
        if not names:
            continue
        st = e.find(ns + "subjectType")
        emit("the European Union", "consolidated financial sanctions list", "EUFS" + e.get("logicalId", ""), st is not None and st.get("code") == "person", names[0], names[1:],
             list(dict.fromkeys(r.get("programme", "") for r in e.iter(ns + "regulation"))), list(dict.fromkeys([c.get("countryDescription", "").title() for c in e.iter(ns + "citizenship")] + [a.get("countryDescription", "").title() for a in e.iter(ns + "address")])),
             [f"{i.get('identificationTypeDescription', '')} {i.get('number', '')}" + (f" ({i.get('countryDescription', '').title()})" if i.get("countryDescription") else "") for i in e.iter(ns + "identification") if i.get("number")],
             [b.get("birthdate") or b.get("year") or "" for b in e.iter(ns + "birthdate") if b.get("birthdate") or b.get("year")], " ".join(r.text.strip() for r in e.iter(ns + "remark") if r.text)[:700],
             [", ".join(x for x in (a.get("street", ""), a.get("city", ""), a.get("countryDescription", "").title()) if x) for a in e.iter(ns + "address")], "https://www.sanctionsmap.eu/", "")


def main():
    out, folder = pathlib.Path(sys.argv[1]), sys.argv[2]
    for fn in (ofac, un, uk, eu):
        try:
            fn(folder)
        except Exception as ex:
            print(fn.__name__, "failed", repr(ex)[:300])
    bc.DT_META.clear(); bc.DT_RAW = 20_000_000
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("sn_" + x["zip"])); x["zip"], x["set"] = "sn_" + x["zip"], "sanctions"
    label = "Sanctions lists people, companies, vessels and aircraft sanctioned by the United States (OFAC)"   # the app's count key
    (out / "sanctions.json").write_text(json.dumps({"counts": {label: sum(counts.values())}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"counts": counts, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
