import json, urllib.parse, urllib.request
def ckan(base, q, n=4):
    u = base + "/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": n})
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 public-records research"}), timeout=60))["result"]
    except Exception as e:
        print("==", base, q, "ERR", repr(e)[:100]); return
    print(f"== {base.split('//')[1]} :: {q} ({j.get('count')})")
    for r in j.get("results", []):
        rs = r.get("resources", [])
        big = sorted(rs, key=lambda x: -(int(x.get("size") or 0) if str(x.get("size") or "").isdigit() else 0))[:1]
        print("  ", (r.get("title") or "")[:75], "|", r.get("name", "")[:45], "|", len(rs), ",".join(sorted({(x.get("format") or "").upper() for x in rs}))[:20], "|", (big[0].get("url") if big else "")[:120])
Q = {
 "https://datos.jus.gob.ar": ["registro nacional de sociedades", "entidades civiles", "inspeccion general de justicia", "declaraciones juradas", "concursos y quiebras", "registro de reincidencia"],
 "https://datos.gob.ar": ["declaraciones juradas patrimoniales", "proveedores del estado", "directores entidades financieras", "sanciones", "padron exportadores importadores", "concesiones mineras", "audiencias"],
 "https://datos.gob.cl": ["sociedades", "directores", "sanciones", "proveedores", "concesiones mineras", "declaraciones de intereses"],
 "https://catalogodatos.gub.uy": ["sociedades", "registro de personas juridicas", "declaraciones juradas", "empresas", "concesiones", "beneficiarios finales", "diario oficial"],
 "https://www.datos.gov.py": ["sociedades", "accionistas", "declaraciones juradas", "proveedores sancionados", "funcionarios", "empresas"],
}
for base, qs in Q.items():
    for q in qs:
        ckan(base, q)
