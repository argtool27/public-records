"""Download whole datos.gov.co (Socrata) datasets as gzipped CSV into a release, one file per dataset.

  python3 socrata_sets.py co_rucom   -> Colombia ANM mining registers (RUCOM, title annotations, royalties)
"""
import gzip
import pathlib
import sys

from common import get, now, store_release

SETS = {
    "co_rucom": ("Colombia: ANM mining registers (RUCOM, titles, royalties)", {
        "titulos": "42ha-fhvj",          # RUCOM: authorised operators holding a mining title
        "comercializadores": "xjzv-xx6n",  # RUCOM: certified traders and consumers of minerals
        "plantas": "74ct-m5y8",          # RUCOM: certified processing plants
        "subcontratos": "xzu3-gnau",     # RUCOM: formalisation subcontracts on titles
        "legalizacion": "7amp-4swy",     # RUCOM: legalisation / formalisation requests
        "reserva_especial": "f385-sqmw",  # RUCOM: special reserve area beneficiaries
        "anotaciones": "si2v-pbq5",      # National Mining Register annotations on titles
        "regalias": "r85m-vv6c",         # royalties paid and volumes by project
    }),
}


def ckan_latest(sid, title, api, pkg, pat):
    """The newest resource of a CKAN dataset whose name matches pat, stored gzipped."""
    import json, re
    res = json.loads(get(f"{api}/api/3/action/package_show?id={pkg}"))["result"]["resources"]
    res = [r for r in res if re.search(pat, r.get("url", "") or "", re.I)]
    res.sort(key=lambda r: r.get("created") or "", reverse=True)
    if not res:
        print(sid, "no resource"); return
    url = res[0]["url"]
    data = get(url, timeout=1800)
    p = pathlib.Path(f"/tmp/{sid}_{pathlib.Path(url).name}.gz")
    with gzip.open(p, "wb") as fh:
        fh.write(data)
    store_release(f"{sid}-files", title, p)
    print(sid, url, len(data), "bytes")


CKAN = {"br_rntrc": ("Brazil: road cargo carriers register (ANTT RNTRC)", "https://dados.antt.gov.br", "rntrc", r"transportadores_rntrc_\d+_\d+\.csv$")}


def main(sid):
    if sid in CKAN:
        return ckan_latest(sid, *CKAN[sid])
    title, sets = SETS[sid]
    for name, ds in sets.items():
        try:
            raw = get(f"https://www.datos.gov.co/api/views/{ds}/rows.csv?accessType=DOWNLOAD", timeout=600)
        except Exception as e:
            print(sid, name, "failed", repr(e)[:200]); continue
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        p = pathlib.Path(f"/tmp/{sid}_{name}_{now()[:10]}.csv.gz")
        with gzip.open(p, "wb") as fh:
            fh.write(data)
        store_release(f"{sid}-files", title, p)
        print(sid, name, len(data), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
