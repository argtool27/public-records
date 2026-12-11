"""Flag officials whose full name (any word order) matches an officer linked to the same country in the ICIJ Offshore
Leaks data. A same-name match to verify, not proof.
Usage: python3 build_flags.py OUT_DIR COUNTRY ISO3 ICIJ_DIR NAMES_TSV   (NAMES_TSV: name<TAB>office<TAB>id, one per line)"""
import collections, csv, json, pathlib, re, sys, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

key = lambda s: " ".join(sorted(re.sub(r"[^A-Z ]", " ", unicodedata.normalize("NFKD", s.upper()).encode("ascii", "ignore").decode()).split()))


def main():
    out, country, iso, icij, names = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], pathlib.Path(sys.argv[4]), sys.argv[5]
    X = sys.argv[6] if len(sys.argv) > 6 else "https://offshoreleaks.icij.org/#offshore-flags"
    people = collections.defaultdict(list)
    for line in open(names, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and len(key(p[0]).split()) >= 3:
            people[key(p[0])].append(p)
    csv.field_size_limit(10**9)
    hit = {}
    for r in csv.DictReader(open(icij / "nodes-officers.csv", encoding="utf-8")):
        if iso in (r.get("country_codes") or "") and key(r["name"]) in people:
            hit[r["node_id"]] = key(r["name"])
    rel = collections.defaultdict(list)
    for r in csv.DictReader(open(icij / "relationships.csv", encoding="utf-8")):
        if r["node_id_start"] in hit and r["rel_type"] != "registered_address":
            rel[r["node_id_end"]].append((r["node_id_start"], r["link"] or r["rel_type"], r["sourceID"]))
    ents = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in ("nodes-entities.csv", "nodes-others.csv"):
        for r in csv.DictReader(open(icij / f, encoding="utf-8")):
            for oid, link, src in rel.get(r["node_id"], []):
                roles = ents[hit[oid]][(r["name"], r.get("jurisdiction_description") or r.get("countries") or "", src)]
                if link not in roles:
                    roles.append(link)
    sh = bc.Shards(); n = 0
    for k, es in ents.items():
        ps = people[k]
        ids = {p[2] for p in ps if len(p) > 2 and p[2]}
        offices = "; ".join(dict.fromkeys(p[1] + (f" (ID {p[2]})" if len(p) > 2 and p[2] else "") for p in ps))[:500]
        warn = f" NOTE: {len(ids)} different officials share this name, so the match is weaker." if len(ids) > 1 else ""
        for (ent, jur, src), roles in es.items():
            sh.person(country, {"n": ps[0][0].title(), "r": f"OFFSHORE: {', '.join(roles)} of {ent} ({'; '.join(x for x in (jur, src) if x)}). PUBLIC OFFICE: {offices}.{warn} Same full name only: verify before relying on it", "co": ent, "x": X})
            n += 1
    bc.DT_META.clear()
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("pf_" + x["zip"])); x["zip"], x["set"] = "pf_" + x["zip"], "pepflag"
    (out / "pepflag.json").write_text(json.dumps({"counts": {f"{country} officials whose name is in the offshore leaks": len(ents)}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"names": len(ents), "links": n, "officials_checked": len(people), "shards": len(shards)}))


if __name__ == "__main__":
    main()
