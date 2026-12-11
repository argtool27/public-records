import json, urllib.parse, urllib.request
def cat(domain, q, n=12):
    u = "https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": domain, "q": q, "limit": n, "only": "datasets"})
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "public-records research"}), timeout=60))
    except Exception as e:
        print(domain, q, "ERR", repr(e)[:120]); return
    print(f"== {domain} :: {q} ({j.get('resultSetSize')})")
    for r in j.get("results", []):
        x = r["resource"]
        print("  ", x["id"], (x.get("updatedAt") or "")[:10], x["name"][:90], "|", (r.get("classification", {}).get("domain_metadata") or [{}])[0].get("value", "")[:0], "|cols:", ",".join(x.get("columns_name", [])[:14])[:230])
for q in ("superfinanciera entidades vigiladas", "emisores valores RNVE", "accionistas", "representantes legales", "junta directiva", "supersociedades", "beneficiarios finales", "personas expuestas politicamente", "sancionados", "importadores exportadores", "registro mercantil camara de comercio", "concesiones mineras titulos", "hidrocarburos contratos", "procuraduria sanciones", "contraloria responsables fiscales"):
    cat("www.datos.gov.co", q)
