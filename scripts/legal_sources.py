"""Collect national legislation indexes for the Legal app, stored as original files in the release legal-files.

  ar_infoleg  Argentina: InfoLEG base of national norms (Ministry of Justice open data, CKAN)
  br_senado   Brazil: federal legislation list by year (Senado Federal open data), 1946 on
  mx_leyes    Mexico: federal laws in force (Chamber of Deputies, LeyesBiblio index page)
"""
import json
import pathlib
import subprocess
import sys

from common import now, store_release

REL, TITLE = "legal-files", "National legislation indexes (originals)"


def curl(url, out, t=1800):
    r = subprocess.run(["curl", "-sSL", "--retry", "3", "--max-time", str(t), "-o", str(out), url])
    return r.returncode == 0 and pathlib.Path(out).exists() and pathlib.Path(out).stat().st_size > 200


def gz_store(p):
    subprocess.run(["gzip", "-9", "-f", str(p)], check=True)
    store_release(REL, TITLE, pathlib.Path(str(p) + ".gz"))


def ar_infoleg():
    out = pathlib.Path("/tmp/ar_pkg.json")
    if not curl("https://datos.jus.gob.ar/api/3/action/package_search?q=infoleg&rows=50", out, 120):
        print("ar: no package list"); return
    pk = json.loads(out.read_text())["result"]["results"]
    for p in pk:
        for r in p.get("resources", []):
            u = r.get("url", "")
            if "normativa" in u.lower() and u.lower().endswith((".zip", ".csv")):
                f = pathlib.Path(f"/tmp/ar_infoleg_{now()[:10]}_{pathlib.Path(u).name}")
                print("ar", u, curl(u, f))
                if f.exists() and f.stat().st_size > 200:
                    if f.suffix == ".zip":
                        store_release(REL, TITLE, f)
                    else:
                        gz_store(f)


def br_senado():
    for y in range(1946, int(now()[:4]) + 1):
        f = pathlib.Path(f"/tmp/br_senado_{y}.xml")
        ok = curl(f"https://legis.senado.leg.br/dadosabertos/legislacao/lista?ano={y}", f, 300)
        if ok:
            gz_store(f)
        print("br", y, ok)


def mx_leyes():
    f = pathlib.Path(f"/tmp/mx_leyesbiblio_{now()[:10]}.htm")
    print("mx", curl("https://www.diputados.gob.mx/LeyesBiblio/index.htm", f, 120))
    if f.exists():
        gz_store(f)


if __name__ == "__main__":
    {"ar_infoleg": ar_infoleg, "br_senado": br_senado, "mx_leyes": mx_leyes}[sys.argv[1]]()
