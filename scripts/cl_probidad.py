"""Chile: InfoProbidad (CPLT) - shares and company rights declared by public officials in their declarations of interests
and assets: which official holds a stake in which company (RUT, name), how much, since when, and whether they control it.

Reads the CPLT SPARQL endpoint page by page, and the declarations CSV for the declarant's name, institution and post.
Stores data/cl_probidad/holdings.jsonl.gz. Re-read about once a week.
"""
import csv
import datetime as dt
import gzip
import io
import json
import urllib.parse

from common import DATA, Stop, get, load, now, save

SID = "cl_probidad"
SPARQL = "https://datos.cplt.cl/sparql?format=json&query="
IP = "http://datos.cplt.cl/ontologias/infoprobidad/"
Q = """SELECT ?decl ?rut ?ename ?cant ?fecha ?ctrl WHERE {
 ?decl <%(ip)stieneAccionDerecho> ?a .
 OPTIONAL { ?a <%(ip)srutJuridica> ?rut }
 OPTIONAL { ?a <%(ip)scantidadAcciones> ?cant }
 OPTIONAL { ?a <%(ip)sfechaAdquisicion> ?fecha }
 OPTIONAL { ?a <%(ip)sesControlador> ?ctrl }
 OPTIONAL { ?a <%(ip)sderechoSobre> ?e . ?e ?np ?ename . FILTER(isLiteral(?ename) && (CONTAINS(LCASE(STR(?np)), "nombre") || CONTAINS(LCASE(STR(?np)), "razon") || CONTAINS(STR(?np), "label"))) }
} ORDER BY ?a LIMIT %(lim)d OFFSET %(off)d"""
LIMIT = 10000


def main():
    man = load(f"{SID}/manifest.json", {"source": "Chile: InfoProbidad declared shareholdings"})
    last = man.get("last_complete")
    if last and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last)).days < 7:
        print("cl_probidad: refreshed within the week"); return
    people = {}
    try:
        t = get("http://datos.cplt.cl/catalogos/infoprobidad/csvdeclaraciones", timeout=600)
        t = t.decode("utf-8", "replace") if isinstance(t, bytes) else t
        for r in csv.DictReader(io.StringIO(t)):
            people[r["UriDeclaracion"]] = {"name": " ".join(x for x in [r.get("Nombre", ""), r.get("ApPaterno", ""), r.get("ApMaterno", "")] if x).strip(),
                                           "inst": r.get("Institucion", ""), "post": r.get("Cargo", ""), "date": r.get("Declaracion", ""), "type": r.get("Tipo", "")}
    except Exception as e:
        print("declarations csv", e)
    rows, off = [], 0
    while True:
        try:
            d = json.loads(get(SPARQL + urllib.parse.quote(Q % {"ip": IP, "lim": LIMIT, "off": off}), timeout=300))
        except Stop:
            break
        except Exception as e:
            print("sparql", off, e); break
        b = d.get("results", {}).get("bindings", [])
        for x in b:
            v = lambda k: (x.get(k) or {}).get("value", "")
            p = people.get(v("decl"), {})
            rows.append({"decl": v("decl"), "rut": v("rut"), "company": v("ename"), "share": v("cant"), "since": v("fecha")[:10], "controller": v("ctrl") == "1",
                         "name": p.get("name", ""), "inst": p.get("inst", ""), "post": p.get("post", ""), "declared": p.get("date", ""), "dtype": p.get("type", "")})
        off += LIMIT
        if len(b) < LIMIT:
            man["last_complete"] = now()
            break
    path = DATA / SID / "holdings.jsonl.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    man.update({"holdings": len(rows), "with_name": sum(1 for r in rows if r["name"]), "updated": now()})
    save(f"{SID}/manifest.json", man)
    print(f"cl_probidad: {len(rows)} holdings, {man['with_name']} with the declarant's name")


if __name__ == "__main__":
    main()
