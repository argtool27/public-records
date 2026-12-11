"""Probe: what else the Panama and Dominican open-data portals hold on companies, concessions, sanctions and PEPs."""
import json
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"


def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60).read())


for base in ("https://www.datosabiertos.gob.pa", "https://datos.gob.do"):
    seen = set()
    for q in ("inhabilitados", "proveedores", "contratistas", "concesion", "mineria", "minera", "hidrocarburos", "sanciones", "sancionados", "funcionarios", "declaracion patrimonial", "sociedades", "empresas", "licencias", "bancos", "seguros", "aduanas", "importadores", "exportadores", "puerto", "naves", "pesca", "zona libre", "zonas francas", "sector electrico", "telecomunicaciones", "casinos", "juegos de azar", "registro publico", "contraloria", "tribunal electoral", "partidos", "lobby", "donantes"):
        try:
            res = get(base + "/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 100}))["result"]
        except Exception as e:
            print(base, q, "failed", repr(e)[:80]); continue
        for p in res["results"]:
            if p["name"] in seen:
                continue
            seen.add(p["name"])
            fm = sorted({(r.get("format") or "").upper() for r in p.get("resources", [])})
            org = (p.get("organization") or {}).get("title", "")
            print(f"{base[8:30]} | {q} | {p['title'][:90]} | {org[:50]} | {','.join(fm)} | {p['name']}")
    print(base, len(seen), "datasets seen")
