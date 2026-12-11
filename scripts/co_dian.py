"""Colombia: DIAN's monthly customs statistics files (imports and exports, declaration by declaration), published at
dian.gov.co/dian/cifras as one zipped Excel file per month and flow, from 2001. Each file is about 300 MB for imports, so
the originals are copied to the archive's B2 store (not GitHub) and each month is summarised per importer or exporter:
declarations, items, FOB and CIF value, net weight, tariff codes, countries, customs offices, foreign suppliers or
consignees, customs brokers, transport modes, origin departments, and fuel and energy products (chapter 27) month by month.

  YEARS=2001-2026 python3 co_dian.py      (newest month first; a month already in the release is skipped)
"""
import io, collections, datetime as dt, gzip, json, os, pathlib, re, subprocess, sys, time, urllib.request, zipfile
from common import DEADLINE, store_release
from xlsx_stream import rows

SID, TITLE = "co_dian", "Colombia: customs declarations by importer and exporter (DIAN monthly statistics files)"
B = "https://www.dian.gov.co/dian/cifras/"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
MES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

# column names as DIAN publishes them; the first one found in a file's header is used (names changed over the years)
COLS = {
    "E": {"doc": ["NIT_EXPORTADOR", "NIT_EXPORTADOR_", "NIT EXPORTADOR", "NIT"], "dtype": ["TIPO_IDENT", "TIPO_IDENTIFICACION"], "name": ["RAZON_SOCIAL_EXPORTADOR", "RAZON SOCIAL EXPORTADOR", "RAZON_SOCIAL"],
          "addr": ["DIREC_EXPORTADOR", "DIRECCION_EXPORTADOR"], "hs": ["SUBPARTIDA", "POSICION_ARANCELARIA", "SUBPARTIDA_ARANCELARIA"], "v": ["VALOR_FOB_USD", "FOB_USD", "VALOR FOB USD", "VALOR_FOB_DOLARES"],
          "kg": ["PESO_NETO_KGS", "PESO_NETO", "PESO NETO KGS"], "ctry": ["PAIS_DESTINO_FINAL", "PAIS_DESTINO", "COD_PAIS_DESTINO_ALF"], "office": ["ADUANA_SALIDA", "ADUANA_DESPACHO", "COD_ADUANA_SALIDA"],
          "partner": ["RAZON_SOCIAL_DESTINATARIO", "NOMBRE_DESTINATARIO"], "broker": ["RAZON_SOCIAL_DECLARANTE"], "mode": ["MODO_TRANSPORTE"], "region": ["REGION_DE_ORIGEN", "REGION_ORIGEN", "DEPARTAMENTO_ORIGEN"], "carrier": [], "cls": [], "pctry": ["PAIS_DESTINO_FINAL", "PAIS_DESTINO"], "pcity": ["CIUDAD_DESTINATARIO"],
          "decl": ["NUMERO_FORMULARIO", "NUM_SOLICITUD_AUTO_EMBARQUE", "NUMERO_DECLARACION"], "date": ["FECHA_DECLARACION_EXPORTACION", "FECHA_PROCESO"], "regime": ["MODALIDAD_EXPORTACION"]},
    "I": {"doc": ["NIT_IMPORTADOR", "NIT_IMPORTADOR_", "NIT IMPORTADOR", "NIT"], "dtype": ["TIPO_IDENTIFICAC_IMPORTAD", "TIPO_IDENT", "TIPO_IDENTIFICACION", "TIPO_IDENT_IMPORTADOR"], "name": ["NOMBRE_IMPORTADOR", "RAZON_SOCIAL_IMPORTADOR", "RAZON SOCIAL IMPORTADOR", "RAZON_SOCIAL"],
          "addr": ["DIREC_IMPORTADOR", "DIRECCION_IMPORTADOR"], "hs": ["SUBPARTIDA", "POSICION_ARANCELARIA", "SUBPARTIDA_ARANCELARIA"], "v": ["VALOR_FOB_USD", "FOB_USD", "VALOR FOB USD", "VALOR_FOB_DOLARES"],
          "cif": ["VALOR_CIF_USD", "CIF_USD", "VALOR CIF USD", "VALOR_CIF_DOLARES"], "kg": ["PESO_NETO_KGS", "PESO_NETO", "PESO NETO KGS"],
          "ctry": ["PAIS_ORIGEN", "PAIS_DE_ORIGEN", "COD_PAIS_ORIGEN_ALF", "PAIS_PROCEDENCIA"], "office": ["ADUANA_PRESENTADA", "ADUANA", "ADUANA_DESPACHO", "ADUANA_INGRESO", "COD_ADUANA"],
          "partner": ["NOMBRE_EXPORTADOR", "RAZON_SOCIAL_PROVEEDOR", "NOMBRE_PROVEEDOR", "PROVEEDOR"], "pctry": ["PAIS_EXPORTADOR"], "carrier": ["EMPRESA_TRANSPORTADORA"], "cls": ["CLASE IMPORTADOR", "CLASE_IMPORTADOR"],
          "duty": ["VALOR_TOTAL_ARANCEL"], "vat": ["VALOR_TOTAL_IVA"], "city": ["CIUDAD_PAIS_IMPORTADOR"], "dept": ["DEPARTAMENTO_IMPORTADOR"], "broker": ["RAZON_SOCIAL_DECLARANTE"], "mode": ["MODO_TRANSPORTE", "MEDIO_TRANSPORTE"],
          "region": ["DEPARTAMENTO_DESTINO", "DEPTO_DESTINO", "REGION_DESTINO", "DEPARTAMENTO_IMPORTADOR"], "decl": ["NUMERO_FORMULARIO", "NUMERO_DECLARACION", "NUM_DECLARACION"],
          "date": ["FECHA_PRESENTACION", "FECHA_DECLARACION", "FECHA_PROCESO"], "regime": ["TIPO_IMPORTACION", "MODALIDAD_IMPORTACION", "MODALIDAD"], "desc": ["DESCRIPCION_MERCANCIA", "DESCRIPCION_MERCANCIAS", "DESCRIPCION"]},
}


def num(x):
    try:
        return float(str(x).replace(",", "") or 0)
    except ValueError:
        return 0.0


def clean_code(x):
    x = str(x or "").strip()
    return x[:-2] if x.endswith(".0") else x


def fetch(url):
    """The month's zip, or b"" after a 404 or five failed tries. A truncated download (not a readable zip) counts as a failure."""
    for i in range(5):
        try:
            time.sleep(15)   # one file at a time, with a pause: DIAN's server resets connections when pressed
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=3600) as r:
                raw = r.read()
            if raw[:2] == b"PK":
                zipfile.ZipFile(io.BytesIO(raw)).testzip()   # complete and readable, or the next try
            return raw
        except Exception as e:
            if getattr(e, "code", 0) == 404:
                print("404", url[-40:], flush=True); return b""
            print("retry", url[-40:], repr(e)[:120], flush=True)
            time.sleep(180 * (i + 1))   # a reset, a 403 or a truncated file: wait, then try again
    print("fetch failed", url[-40:], flush=True)
    return b""


def summarise(flow, ym, path):
    """One month's file -> per-trader summary lines."""
    it = rows(path)
    head = [h.strip().upper() for h in next(it)]
    pos = {k: next((head.index(c) for c in cands if c in head), None) for k, cands in COLS[flow].items()}
    missing = [k for k in ("doc", "v") if pos[k] is None]   # files before about 2012 give the NIT only, no name
    if missing:
        raise ValueError(f"{ym} {flow}: no column for {missing}; header: {head}")
    print(ym, flow, "columns:", {k: head[v] for k, v in pos.items() if v is not None}, flush=True)
    g = lambda r, k: (r[pos[k]] if pos.get(k) is not None and pos[k] < len(r) else "")
    agg = {}
    masked = [0, 0.0]
    for r in it:
        name = str(g(r, "name")).strip(); doc = clean_code(g(r, "doc"))
        if (not name and not doc) or (name.upper() == "PERSONA NATURAL" and doc.strip("0") == ""):
            masked[0] += 1; masked[1] += num(g(r, "v"))   # DIAN withholds the names of individuals: kept as a total only
            continue
        k = doc or name.upper()
        a = agg.get(k)
        if a is None:
            a = agg[k] = {"name": name, "doc": doc, "dt": clean_code(g(r, "dtype")), "addr": "", "decl": set(), "items": 0, "v": 0.0, "cif": 0.0, "kg": 0.0, "hs": collections.Counter(), "desc": {},
                          "ctry": collections.Counter(), "office": collections.Counter(), "par": collections.Counter(), "brk": collections.Counter(), "mode": collections.Counter(),
                          "reg": collections.Counter(), "regime": collections.Counter(), "energy": {}, "car": collections.Counter(), "cls": "", "duty": 0.0, "vat": 0.0, "city": ""}
        if name and not a["name"]:
            a["name"] = name
        ad = str(g(r, "addr")).strip()
        if ad:
            a["addr"] = ad
        v, kg, hs = num(g(r, "v")), num(g(r, "kg")), clean_code(g(r, "hs")).zfill(10)
        a["decl"].add(clean_code(g(r, "decl")) or len(a["decl"])); a["items"] += 1; a["v"] += v; a["cif"] += num(g(r, "cif")); a["kg"] += kg; a["hs"][hs] += v
        d = str(g(r, "desc")).strip()
        if d and hs not in a["desc"]:
            a["desc"][hs] = d[:90]
        c = str(g(r, "ctry")).strip()
        a["ctry"][c] += v; a["office"][str(g(r, "office")).strip()] += v; a["mode"][str(g(r, "mode")).strip()] += v; a["reg"][str(g(r, "region")).strip().title()] += v
        a["regime"][str(g(r, "regime")).strip()] += v
        p = str(g(r, "partner")).strip()
        if p:
            pc = ", ".join(x for x in (str(g(r, "pcity")).strip().title() if pos.get("pcity") is not None else "", str(g(r, "ctry" if flow == "E" else "pctry")).strip() if flow == "E" else str(g(r, "pctry")).strip()) if x)
            a["par"][p + (f" ({pc})" if pc else "")] += v   # the counterparty with its country (and city, for consignees)
        cr = str(g(r, "carrier")).strip()
        if cr:
            a["car"][cr] += v
        a["duty"] += num(g(r, "duty")); a["vat"] += num(g(r, "vat"))
        if g(r, "cls"): a["cls"] = str(g(r, "cls")).strip()
        if g(r, "city") or g(r, "dept"): a["city"] = ", ".join(x for x in (str(g(r, "city")).strip(), str(g(r, "dept")).strip().title()) if x)
        b = str(g(r, "broker")).strip()
        if b and b.upper() != "PERSONA NATURAL":
            a["brk"][b] += v
        if hs[:2] == "27":
            e = a["energy"].setdefault((ym.replace("-", ""), hs[:6], c), [0.0, 0.0]); e[0] += v; e[1] += kg
    p = pathlib.Path(f"/tmp/{SID}_{ym}_{flow}.jsonl.gz")
    top = lambda c, n=8: [[k, round(v)] for k, v in c.most_common(n) if k]
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for a in agg.values():
            fh.write(json.dumps({"ym": ym, "flow": flow, "name": a["name"], "doc": a["doc"], "doc_type": a["dt"], "address": a["addr"], "declarations": len(a["decl"]), "items": a["items"],
                                 "fob": round(a["v"]), "cif": round(a["cif"]), "kg": round(a["kg"]),
                                 "ncm": [[k, round(v), a["desc"].get(k, "")] for k, v in a["hs"].most_common(12)], "countries": top(a["ctry"]), "ports": top(a["office"], 5),
                                 "partners": top(a["par"], 10), "brokers": top(a["brk"], 4), "modes": top(a["mode"], 3), "regions": top(a["reg"], 4), "regimes": top(a["regime"], 3), "carriers": top(a["car"], 4), "class": a["cls"], "city": a["city"],
                                 **({"duty_cop": round(a["duty"]), "vat_cop": round(a["vat"])} if a["duty"] or a["vat"] else {}),
                                 **({"energy": [[m, h, c, round(x[0]), round(x[1])] for (m, h, c), x in sorted(a["energy"].items())]} if a["energy"] else {})}, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"ym": ym, "flow": flow, "masked_individuals": {"lines": masked[0], "fob": round(masked[1])}}) + "\n")
    return p, len(agg)


def main():
    lo, hi = (int(x) for x in os.environ.get("YEARS", "2026-2026").split("-"))
    flows = os.environ.get("FLOWS", "EI")
    have = set(subprocess.run(["gh", "release", "view", f"{SID}-files", "--json", "assets", "-q", ".assets[].name"], capture_output=True, text=True).stdout.split())
    today = dt.date.today()
    for y in range(hi, lo - 1, -1):
        for m in range(12, 0, -1):
            if (y, m) >= (today.year, today.month):
                continue
            ym = f"{y}-{m:02d}"
            for flow in flows:
                out = f"{SID}_{ym}_{flow}.jsonl.gz"
                if out in have:
                    continue
                if time.time() > DEADLINE - 1800:
                    print("deadline: stopping before", ym, flow); return
                kind = "exportaciones" if flow == "E" else "importaciones"
                fn = f"{m:02d}_{kind.capitalize()}_{y}_{MES[m - 1]}.zip"
                t = time.time()
                raw = fetch(f"{B}Basesestadisticas{kind}/{fn}")
                if raw[:2] != b"PK":
                    print(ym, flow, "not published" if raw == b"" else "not a zip", len(raw), flush=True); continue
                zp = pathlib.Path(f"/tmp/{fn}"); zp.write_bytes(raw); del raw
                try:   # the original, as published, to the archive's B2 copy (too large for GitHub releases)
                    import b2
                    b2.upload(str(zp), f"public-records/{SID}-originals/{fn}")
                except Exception as e:
                    print("B2 copy skipped:", str(e)[:160])
                z = zipfile.ZipFile(zp)
                inner = next((i for i in z.infolist() if i.filename.lower().endswith((".xlsx", ".xlsm"))), None)
                if inner is None:
                    print(ym, flow, "no xlsx inside:", z.namelist()); continue
                x = pathlib.Path(f"/tmp/{SID}.xlsx")
                with z.open(inner) as src, open(x, "wb") as dst:
                    while True:
                        b = src.read(1 << 24)
                        if not b:
                            break
                        dst.write(b)
                zp.unlink()
                try:
                    p, n = summarise(flow, ym, x)
                except Exception as e:
                    print("FAILED", ym, flow, repr(e)[:3000], flush=True); x.unlink(); continue
                p2 = p.with_name(out); p.rename(p2)
                if not store_release(f"{SID}-files", TITLE, p2, notes="Per-trader monthly summaries of DIAN's customs statistics files; the originals are at dian.gov.co/dian/cifras."):
                    print("UPLOAD FAILED", out, flush=True)   # the next run makes the month again
                x.unlink(); p2.unlink()
                print(ym, flow, n, "traders", int(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    main()
