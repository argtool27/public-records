"""Build the politically-exposed-persons set for Brazil: every person on the federal PEP list (Portal da Transparência,
CGU) as published (masked CPF, office, body, dates), plus a flag where the same full name is an officer linked to
Brazil in the ICIJ Offshore Leaks data (a name match to verify, not proof).
Usage: python3 build_pep.py OUT_DIR PEP_CSV [ICIJ_DIR]"""
import collections, csv, io, json, pathlib, re, sys, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

C = "Brazil"
X = "https://portaldatransparencia.gov.br/download-de-dados/pep"
norm = lambda s: re.sub(r"[^A-Z ]", " ", unicodedata.normalize("NFKD", s.upper()).encode("ascii", "ignore").decode()).split()


def icij(folder, wanted):
    """officers linked to Brazil whose normalised full name is in wanted -> name key: [{role, entity, jur, source}]"""
    csv.field_size_limit(10**9)
    hit = {}
    for r in csv.DictReader(open(folder / "nodes-officers.csv", encoding="utf-8")):
        if "BRA" not in (r.get("country_codes") or ""):
            continue
        k = " ".join(norm(r["name"]))
        if k in wanted:
            hit[r["node_id"]] = k
    rel = collections.defaultdict(list)
    for r in csv.DictReader(open(folder / "relationships.csv", encoding="utf-8")):
        if r["node_id_start"] in hit and r["rel_type"] != "registered_address":
            rel[r["node_id_end"]].append((r["node_id_start"], r["link"] or r["rel_type"], r["sourceID"]))
    out = collections.defaultdict(list)
    for f in ("nodes-entities.csv", "nodes-others.csv"):
        for r in csv.DictReader(open(folder / f, encoding="utf-8")):
            for oid, link, src in rel.get(r["node_id"], []):
                out[hit[oid]].append({"role": link, "entity": r["name"], "jur": r.get("jurisdiction_description") or r.get("countries") or "", "source": src})
    return out


def main():
    out, src = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    rows = list(csv.reader(io.open(src, encoding="latin-1"), delimiter=";"))[1:]
    people = collections.defaultdict(list)
    for r in rows:
        if len(r) >= 9 and len(r[1].strip()) > 3:
            people[(r[0].strip(), r[1].strip())].append(r)
    keys = {" ".join(norm(n)) for (_, n) in people if len(norm(n)) >= 3}
    matches = icij(pathlib.Path(sys.argv[3]), keys) if len(sys.argv) > 3 else {}
    sh = bc.Shards(); sh2 = bc.Shards(); flags = 0
    for (cpf, name), rs in people.items():
        for r in rs:
            dates = "; ".join(x for x in (("from " + r[6]) if r[6][:1].isdigit() else "", ("to " + r[7]) if r[7][:1].isdigit() else "", ("exposure period ends " + r[8]) if r[8][:1].isdigit() else "") if x)
            sh.person(C, {"n": name.title(), "r": "; ".join(x for x in ("Politically exposed person: " + r[3].strip().capitalize() + (f" ({r[2].strip()})" if r[2].strip() else ""), dates, "CPF " + cpf) if x), "co": r[5].strip(), "x": X})
        seen = set()
        for m in matches.get(" ".join(norm(name)), []):
            if (m["entity"], m["role"]) in seen:
                continue
            seen.add((m["entity"], m["role"]))
            sh.person(C, {"n": name.title(), "r": f"FLAG, same full name in offshore leaks: {m['role']} {m['entity']} ({m['jur']}; {m['source']}; officer linked to Brazil). A name match to verify, not proof", "co": m["entity"], "x": X}); flags += 1
    # the short list: one line per name and offshore company, readable
    byname = collections.defaultdict(list)
    for (cpf, name), rs in people.items():
        if " ".join(norm(name)) in matches:
            byname[" ".join(norm(name))].append((cpf, name, rs))
    for k, ps in byname.items():
        offices = "; ".join(f"{', '.join(dict.fromkeys(r[3].strip().capitalize() + ' of ' + r[5].strip().title() for r in rs))} (CPF {cpf})" for cpf, _, rs in ps)[:500]
        warn = f" NOTE: {len(ps)} different people on the PEP list share this name, so the match is weaker." if len(ps) > 1 else ""
        ents = collections.defaultdict(list)
        for m in matches[k]:
            if m["role"] not in ents[(m["entity"], m["jur"], m["source"])]:
                ents[(m["entity"], m["jur"], m["source"])].append(m["role"])
        for (ent, jur, src), roles in ents.items():
            sh2.person(C, {"n": ps[0][1].title(), "r": f"OFFSHORE: {', '.join(roles)} of {ent} ({'; '.join(x for x in (jur, src) if x)}). PUBLIC OFFICE: {offices}.{warn} Same full name only: verify before relying on it",
                           "co": ent, "x": X + "#offshore-flags"})
    bc.DT_META.clear()
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("pp_" + x["zip"])); x["zip"], x["set"] = "pp_" + x["zip"], "pep"
    (out / "pep.json").write_text(json.dumps({"counts": {"Brazil politically exposed persons (CGU)": len(people)}, "shards": shards}, ensure_ascii=False))
    bc.DT_META.clear()
    shards2 = bc.write(sh2, out / "flags")
    for x in shards2:
        (out / "flags" / "z" / x["zip"]).rename(out / "z" / ("pf_" + x["zip"])); x["zip"], x["set"] = "pf_" + x["zip"], "pepflag"
    (out / "pepflag.json").write_text(json.dumps({"counts": {"Brazil politically exposed persons whose name is in the offshore leaks": len(byname)}, "shards": shards2}, ensure_ascii=False))
    print(json.dumps({"people": len(people), "rows": len(rows), "flags": flags, "flagged_names": len(matches), "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
