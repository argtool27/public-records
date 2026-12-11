"""Global legal-entity register (GLEIF golden copy): every entity with an LEI that is registered, based or governed in
Latin America and the Caribbean, with its registry number, address, status and its direct and ultimate parents and
subsidiaries as the entities themselves reported them. Open data, CC0."""
import collections, csv, gzip, io, json, pathlib, subprocess, sys, urllib.request, zipfile
from common import load, now, save, store_release

SID, TITLE = "gleif", "GLEIF legal-entity register: Latin America and the Caribbean, with parents"
G = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes/{}/latest.csv"
REGION = set("AR BO BR CL CO CR CU DO EC SV GT GY HT HN JM MX NI PA PY PE SR TT UY VE BS BB BZ VG KY AW CW AG DM GD KN LC VC TC AI BM PR MS SX BQ GF GP MQ".split())
csv.field_size_limit(10 ** 9)


def fetch(kind):
    p = pathlib.Path(f"/tmp/gleif_{kind}.zip")
    req = urllib.request.Request(G.format(kind), headers={"User-Agent": "public-records archive (github.com/argtool27/public-records)", "Accept": "application/zip"})
    with urllib.request.urlopen(req, timeout=600) as r, open(p, "wb") as fh:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            fh.write(b)
    z = zipfile.ZipFile(p)
    return csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="replace"))


def main():
    names, ents = {}, {}
    rd = fetch("lei2")
    print("lei2 columns", rd.fieldnames[:60])
    for r in rd:
        lei = r["LEI"]; names[lei] = (r.get("Entity.LegalName", ""), r.get("Entity.LegalAddress.Country", ""))
        cs = {r.get("Entity.LegalAddress.Country", ""), r.get("Entity.HeadquartersAddress.Country", ""), (r.get("Entity.LegalJurisdiction", "") or "")[:2]}
        if cs & REGION:
            g = lambda k: (r.get(k) or "").strip()
            ents[lei] = {"lei": lei, "name": g("Entity.LegalName"), "other": [g(f"Entity.OtherEntityNames.OtherEntityName.{i}") for i in (1, 2, 3) if g(f"Entity.OtherEntityNames.OtherEntityName.{i}")],
                         "country": g("Entity.LegalAddress.Country"), "hq": g("Entity.HeadquartersAddress.Country"), "jur": g("Entity.LegalJurisdiction"),
                         "addr": ", ".join(x for x in (g("Entity.LegalAddress.FirstAddressLine"), g("Entity.LegalAddress.City"), g("Entity.LegalAddress.Region"), g("Entity.LegalAddress.PostalCode")) if x),
                         "hq_addr": ", ".join(x for x in (g("Entity.HeadquartersAddress.FirstAddressLine"), g("Entity.HeadquartersAddress.City"), g("Entity.HeadquartersAddress.Country")) if x),
                         "reg_auth": g("Entity.RegistrationAuthority.RegistrationAuthorityID"), "reg_no": g("Entity.RegistrationAuthority.RegistrationAuthorityEntityID"),
                         "form": g("Entity.LegalForm.OtherLegalForm") or g("Entity.LegalForm.EntityLegalFormCode"), "category": g("Entity.EntityCategory"), "status": g("Entity.EntityStatus"),
                         "created": g("Entity.EntityCreationDate")[:10], "lei_status": g("Registration.RegistrationStatus"), "lei_since": g("Registration.InitialRegistrationDate")[:10],
                         "updated": g("Registration.LastUpdateDate")[:10], "parents": [], "children": []}
    print("entities", len(names), "in region", len(ents))
    rd = fetch("rr")
    print("rr columns", rd.fieldnames[:30])
    n = 0
    for r in rd:
        a, b, t, st = r.get("Relationship.StartNode.NodeID", ""), r.get("Relationship.EndNode.NodeID", ""), r.get("Relationship.RelationshipType", ""), r.get("Relationship.RelationshipStatus", "")
        if st and st != "ACTIVE":
            continue
        if a in ents:
            ents[a]["parents"].append([t, b, *names.get(b, ("", ""))]); n += 1
        if b in ents and len(ents[b]["children"]) < 200:
            ents[b]["children"].append([t, a, *names.get(a, ("", ""))]); n += 1
    print("relationships kept", n)
    p = pathlib.Path(f"/tmp/{SID}_latam_caribbean.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for e in ents.values():
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    store_release(f"{SID}-files", TITLE, p)
    subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)
    by = collections.Counter(e["country"] for e in ents.values())
    save(f"{SID}/manifest.json", {"source": TITLE, "entities": len(ents), "by_country": dict(by.most_common()), "asset": p.name, "last_run": now()})
    print(by.most_common(50))


if __name__ == "__main__":
    main()
