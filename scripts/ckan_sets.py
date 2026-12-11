"""Download whole datasets from CKAN open-data portals (Dominican Republic, Panama) into a release, one file per resource,
as published. A dataset is chosen by a search and a title pattern; for each, the CSV resource is kept (or the XLSX/ODS one
when there is no CSV).

  python3 ckan_sets.py do_regs | pa_regs
"""
import json, pathlib, re, subprocess, sys, time, urllib.parse, urllib.request
from common import now, store_release

UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
SETS = {
    "do_regs": ("Dominican Republic: state suppliers and debarred suppliers (DGCP), mining rights (DGM, MEM), bank sanctions (SB), certified MSMEs", "https://datos.gob.do", [
        ("proveedores del estado", r"^Proveedores del Estado"), ("proveedores inhabilitados", r"Inhabilitad"),
        ("derechos mineros", r"Derechos Mineros"), ("concesiones exploracion explotacion", r"^Concesiones de Exploraci"),
        ("sanciones superintendencia de bancos", r"Sanciones"), ("mipymes certificadas", r"[Mm]ipymes certificadas|MIPYMES")]),
    "pa_regs": ("Panama: SMV registers and investment companies, ASEP concessions, licences and broadcasting concessionaires, ARAP fisheries sanction processes, CGR works contracts, AMPYME business register, MiAmbiente fines", "https://www.datosabiertos.gob.pa", [
        ("SMV sociedades de inversion", r"Sociedades de Inversi"), ("SMV registro", r"SMV.*(Registro|Licencia|Emisor|Casas de Valores|Corredor)"),
        ("ASEP concesiones", r"ASEP.*[Cc]oncesi"), ("ASEP licencias operacion", r"ASEP.*Licencia"), ("ASEP concesionarios radio television", r"ASEP.*Concesionarios"),
        ("ARAP procesos administrativos sancionatorios", r"ARAP.*[Ss]ancionatorio"), ("CGR contratos ordenes de compra obras", r"CGR.*Contratos y .rdenes"),
        ("AMPYME registro empresas", r"AMPYME.*Registro"), ("MiAmbiente multas sanciones", r"MiAmbiente.*Multas")]),
}


def get(u, raw=False, timeout=120):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=timeout).read()
    return r if raw else json.loads(r)


def main(sid):
    title, base, queries = SETS[sid]
    done = set()
    for q, pat in queries:
        try:
            res = get(base + "/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 50}))["result"]["results"]
        except Exception as e:
            print(sid, q, "search failed", repr(e)[:150]); continue
        for p in res:
            if not re.search(pat, p.get("title") or "") or p["name"] in done:
                continue
            done.add(p["name"])
            rs = p.get("resources", [])
            pick = [r for r in rs if (r.get("format") or "").upper() in ("CSV", "CVS")] or [r for r in rs if (r.get("format") or "").upper() in ("XLSX", "XLS", "ODS")]
            for r in pick[:1]:
                url = r.get("url") or ""
                ext = (r.get("format") or "csv").lower().replace("cvs", "csv")
                name = re.sub(r"[^A-Za-z0-9_-]+", "_", p["name"])[:80]
                out = pathlib.Path(f"/tmp/{sid}_{name}_{now()[:10]}.{ext}")
                try:
                    time.sleep(2)
                    out.write_bytes(get(urllib.parse.quote(url, safe=":/?=&%"), raw=True, timeout=600))
                except Exception as e:
                    print(sid, p["title"][:60], "download failed", repr(e)[:150]); continue
                subprocess.run(["gzip", "-9", "-f", str(out)], check=True)
                store_release(f"{sid}-files", title, pathlib.Path(str(out) + ".gz"))
                print(sid, p["title"][:80], "|", url[:120], out.stat().st_size if out.exists() else "")


if __name__ == "__main__":
    main(sys.argv[1])
