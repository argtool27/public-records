"""Colombia: company register (RUES, chambers of commerce), from datos.gov.co dataset c82u-588k.

Keeps legal entities only (individual traders, 'persona natural', are left out). The whole register is
re-read about once a week, page by page, and stored as one compressed CSV in a release.
"""
import csv
import datetime as dt
import gzip
import json
import pathlib
import urllib.parse

from common import Stop, get, load, now, save, store_release

SID, DS, TITLE = "co_rues", "c82u-588k", "Colombia: company register (RUES, chambers of commerce)"
PAGE = 50000
COLS = ["codigo_camara", "camara_comercio", "matricula", "inscripcion_proponente", "razon_social", "sigla", "clase_identificacion",
        "numero_identificacion", "nit", "digito_verificacion", "cod_ciiu_act_econ_pri", "cod_ciiu_act_econ_sec", "ciiu3", "ciiu4",
        "fecha_matricula", "fecha_renovacion", "ultimo_ano_renovado", "fecha_vigencia", "fecha_cancelacion", "tipo_sociedad",
        "organizacion_juridica", "categoria_matricula", "estado_matricula", "clase_identificacion_rl",
        "num_identificacion_representante_legal", "representante_legal", "fecha_actualizacion"]
VERSION = 2  # all register fields, including the legal representative


def main():
    man = load(f"{SID}/manifest.json", {"source": TITLE, "dataset": DS, "runs": []})
    st = man.get("partial") or {"offset": 0, "file": f"/tmp/{SID}_{now()[:10]}.csv.gz", "rows": 0}
    last = man.get("last_complete")
    if not man.get("partial") and last and man.get("version") == VERSION and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last)).days < 7:
        print("co_rues: refreshed within the week"); return
    if not man.get("partial"):
        man["started"] = now()
    # a run that stops part way keeps its place; the partial file is stored as a part and the next run continues
    part = pathlib.Path(f"/tmp/{SID}_{now()[:10]}_from{st['offset']}.csv.gz")
    n = 0
    with gzip.open(part, "wt", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        while True:
            q = {"$where": "organizacion_juridica != 'PERSONA NATURAL'", "$order": ":id", "$limit": PAGE, "$offset": st["offset"]}
            try:
                rows = json.loads(get(f"https://www.datos.gov.co/resource/{DS}.json?" + urllib.parse.urlencode(q), timeout=300))
            except Stop:
                break
            for r in rows:
                w.writerow(r)
            n += len(rows); st["offset"] += len(rows)
            if len(rows) < PAGE:
                st["done"] = True
                break
    if n:
        store_release(f"{SID}-files", TITLE, part)
        man.setdefault("parts", []).append({"asset": part.name, "rows": n, "fetched": now(), "from": st["offset"] - n})
    if st.get("done"):
        man["last_complete"] = now(); man["partial"] = None; man["version"] = VERSION
        man["current"] = [p["asset"] for p in man["parts"] if p["fetched"] >= man.get("started", "")]
        man["rows"] = sum(p["rows"] for p in man["parts"] if p["asset"] in man["current"])
    else:
        man["partial"] = st
    man["parts"] = man.get("parts", [])[-200:]
    save(f"{SID}/manifest.json", man)
    print(f"co_rues: {n} rows this run, offset {st['offset']}, done={bool(st.get('done'))}")


if __name__ == "__main__":
    main()
