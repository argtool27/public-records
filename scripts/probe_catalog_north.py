"""Search the open-data catalogues of Mexico, Colombia, Peru, Ecuador, Panama, Central America and the Dominican
Republic for registers that name companies or people (audit of overlooked sources)."""
import json, time, urllib.parse, urllib.request
H = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}


def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=60))


def ckan(base, q, n=6):
    try:
        j = get(base + "/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": n}))["result"]
    except Exception as e:
        print("==", base, q, "ERR", repr(e)[:100]); return
    print(f"== {base.split('//')[1]} :: {q} ({j.get('count')})")
    for r in j.get("results", []):
        rs = r.get("resources", [])
        print("  ", (r.get("title") or "")[:80], "|", (r.get("organization") or {}).get("title", "")[:40], "|", r.get("metadata_modified", "")[:10], "|", len(rs), ",".join(sorted({(x.get("format") or "").upper() for x in rs}))[:25], "|", (rs[0].get("url") if rs else "")[:130])


def socrata(domain, q, n=8):
    try:
        j = get("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": domain, "q": q, "limit": n, "only": "dataset"}))
    except Exception as e:
        print("==", domain, q, "ERR", repr(e)[:100]); return
    print(f"== {domain} :: {q} ({j.get('resultSetSize')})")
    for r in j.get("results", []):
        res = r["resource"]
        print("  ", res["name"][:85], "|", res["id"], "|", (r.get("classification", {}).get("domain_category") or "")[:25], "|", res.get("data_updated_at", "")[:10], "|", (res.get("attribution") or "")[:40])


Q = {
    "https://www.datos.gob.mx": ["proveedores sancionados", "servidores publicos sancionados", "concesiones mineras", "permisos CRE", "permisos importacion petroliferos", "contratos CNH", "padron entidades supervisadas",
                                 "SIPRES", "concursos mercantiles", "COFECE", "padron de proveedores", "declaraciones patrimoniales", "personas morales", "registro nacional de proveedores INE", "IMPI marcas", "aeronaves", "embarcaciones"],
    "https://datosabiertos.gob.ec": ["compañias", "accionistas", "concesiones mineras", "proveedores", "sancionados", "importadores", "petroleo"],
    "https://www.datosabiertos.gob.pa": ["sociedades", "proveedores", "superintendencia", "concesiones", "importadores", "sancion"],
    "https://datos.gob.do": ["proveedores", "RNC", "contratistas", "sanciones", "importadores", "mineria", "superintendencia"],
    "https://datosabiertos.gob.pe": ["empresas", "sancionados", "concesiones mineras", "proveedores", "exportadores", "accionistas", "OSINERGMIN", "visitas"],
    "https://www.datosabiertos.go.cr": ["proveedores", "sociedades", "sanciones"],
    "https://datos.gob.gt": ["proveedores", "empresas", "licencias mineras"],
    "https://www.datos.gob.hn": ["proveedores", "empresas", "concesiones"],
    "https://www.datos.gob.sv": ["proveedores", "empresas"],
}
for base, qs in Q.items():
    for q in qs:
        ckan(base, q); time.sleep(1)
for q in ["sancion", "sanciones", "proveedores", "representante legal", "accionistas", "junta directiva", "contratistas", "inhabilidades", "mineria titulos", "hidrocarburos", "regalias",
          "exportadores", "importadores", "superintendencia de sociedades", "camara de comercio", "PEP", "declaracion de bienes", "cuentas claras", "financiacion campañas", "multas", "licencias ambientales ANLA",
          "puertos", "zonas francas", "vigilados", "cooperativas", "IPS", "transportadoras", "lobby", "agenda"]:
    socrata("www.datos.gov.co", q); time.sleep(1)
