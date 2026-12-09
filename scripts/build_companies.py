"""Build the company and people lookup for the records app (run in GitHub Actions).

Usage: python3 build_companies.py <out_dir>
Writes zipped shards, one per country and two-character name prefix:
  co/<country>/<pp>.zip   companies whose normalised name starts with pp   [{id,n,t,s,k,a,x}]
  pe/<country>/<pp>.zip   people (directors, officers, partners) by surname prefix  [{n,r,co,t,x}]
and companies.json: counts and the list of shards with their checksums.
"""
import csv
import gzip
import os
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys
import unicodedata
import zipfile

from common import DATA

csv.field_size_limit(10**8)
REPO = os.environ.get("GITHUB_REPOSITORY", "argtool27/public-records")


def norm(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def prefix(s):
    n = norm(s).replace(" ", "")
    for art in ("the", "el", "la", "los", "las"):
        pass
    return (n[:2] or "__").ljust(2, "_")


def latest_asset(tag, contains):
    r = subprocess.run(["gh", "release", "view", tag, "--json", "assets"], capture_output=True, text=True)
    assets = [a for a in json.loads(r.stdout or "{}").get("assets", []) if contains in a["name"]]
    return sorted(assets, key=lambda a: a["name"])[-1] if assets else None


def fetch(url, path):
    subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", str(path), url], check=True)
    return path


def release_assets(tag):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/releases/tags/{tag}", "--jq", "[.assets[]|{name,url:.browser_download_url}]"], capture_output=True, text=True)
    return json.loads(r.stdout or "[]") if r.returncode == 0 else []


IVA = {"AC": "VAT registered", "NI": "not VAT registered", "EX": "VAT exempt", "NA": "VAT not applicable", "XN": "VAT exempt", "AN": "VAT not applicable"}


def argentina_afip(sh, tmp):
    """AFIP's list of every tax ID (CUIT) with its name; legal entities are the CUITs starting 30, 33 and 34. Names are cut at 30 characters by AFIP."""
    a = [x for x in release_assets("ar_afip-files") if "apellidoNombreDenominacion" in x["name"]]
    if not a:
        return 0
    z = zipfile.ZipFile(fetch(sorted(a, key=lambda x: x["name"])[-1]["url"], tmp / "afip.zip"))
    n = 0
    with z.open(z.infolist()[0]) as fh:
        for line in io.TextIOWrapper(fh, encoding="latin-1", errors="replace"):
            if line[:2] not in ("30", "33", "34"):
                continue
            cuit, name, iva, emp = line[:11], line[11:41].strip(), line[43:45], line[48:49]
            if not name:
                continue
            sh.company("Argentina", {"id": "AR" + cuit, "n": name, "t": f"{cuit[:2]}-{cuit[2:10]}-{cuit[10:]}", "s": IVA.get(iva, ""),
                                     "k": "Employer" if emp == "S" else "", "a": "", "x": "https://seti.afip.gob.ar/padron-puc-constancia-internet/ConsultaConstanciaAction.do"})
            n += 1
    return n


def chile(sh, tmp):
    """Chile's Register of Companies and Partnerships (Law 20.659): one row per act (constitution, amendment, dissolution); kept as one record per RUT."""
    by = {}
    for a in sorted(release_assets("cl_res-files"), key=lambda x: x["name"]):
        if not a["name"].lower().endswith(".csv"):
            continue
        b = fetch(a["url"], tmp / "cl.csv").read_bytes()
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("latin-1")
        for row in csv.DictReader(io.StringIO(t), delimiter=";"):
            rut = (row.get("RUT") or "").strip()
            if not rut:
                continue
            d = row.get("Fecha de actuacion (1era firma)") or ""
            iso = f"{d[6:10]}-{d[3:5]}-{d[0:2]}" if len(d) == 10 else d
            act = (row.get("Tipo de actuacion") or "").strip().capitalize()
            r = by.get(rut)
            if not r:
                r = by[rut] = {"id": "CL" + rut, "n": "", "t": rut, "s": "", "k": "", "a": "", "f": "", "acts": [], "x": "https://www.registrodeempresasysociedades.cl/"}
            if iso >= r.get("_last", ""):
                r["_last"] = iso
                r["n"] = (row.get("Razon Social") or r["n"]).strip()
                r["k"] = (row.get("Codigo de sociedad") or "").strip()
                r["a"] = " ".join(x for x in [(row.get("Comuna Social") or "").strip().title(), "Region " + (row.get("Region Social") or "").strip()] if x.strip() != "Region")
                r["s"] = f"Last act: {act} ({iso})"
            if "CONSTITU" in act.upper() and (not r["f"] or iso < r["f"]):
                r["f"] = iso
            if len(r["acts"]) < 12:
                r["acts"].append(f"{iso} {act}" + (f", capital {row.get('Capital')}" if row.get("Capital") else ""))
    for r in by.values():
        r.pop("_last", None)
        r["h"] = "; ".join(sorted(r.pop("acts")))
        sh.company("Chile", r)
    return len(by)


def colombia(sh, tmp):
    """Colombia's chambers of commerce register (RUES): legal entities, from the parts of the latest complete read."""
    man = DATA / "co_rues" / "manifest.json"
    if not man.exists():
        return 0
    m = json.loads(man.read_text())
    want = set(m.get("current") or [])
    if not want:
        return 0
    seen, n = set(), 0
    for a in release_assets("co_rues-files"):
        if a["name"] not in want:
            continue
        with gzip.open(fetch(a["url"], tmp / "co.csv.gz"), "rt", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                key = (row.get("numero_identificacion") or "") + "/" + (row.get("matricula") or "") + (row.get("camara_comercio") or "")
                if key in seen or not row.get("razon_social"):
                    continue
                seen.add(key)
                nit = row.get("numero_identificacion") or ""
                dv = row.get("digito_verificacion") or ""
                fm = row.get("fecha_matricula") or ""
                sh.company("Colombia", {"id": "CO" + (nit or key), "n": row["razon_social"].strip(), "t": f"NIT {nit}" + (f"-{dv}" if dv else "") if nit else "",
                                        "s": (row.get("estado_matricula") or "").capitalize() + (f", last renewed {row['ultimo_ano_renovado']}" if row.get("ultimo_ano_renovado") not in (None, "", "0") else ""),
                                        "k": " · ".join(x for x in [(row.get("organizacion_juridica") or "").capitalize(), (row.get("tipo_sociedad") or "").capitalize()] if x),
                                        "a": f"Chamber of commerce of {(row.get('camara_comercio') or '').title()}, registration {row.get('matricula') or ''}",
                                        "f": f"{fm[:4]}-{fm[4:6]}-{fm[6:8]}" if len(fm) == 8 else fm, "x": "https://www.rues.org.co/"})
                n += 1
    return n


def paraguay(sh, tmp):
    """Paraguay's taxpayer register (RUC), published in ten files by the last digit; legal entities have RUCs starting 80."""
    latest = {}
    for a in sorted(release_assets("py_ruc-files"), key=lambda x: x["name"]):
        m = re.search(r"ruc(\d)\.zip$", a["name"])
        if m:
            latest.setdefault(m.group(1), []).append(a)
    n = 0
    for digit, assets in latest.items():
        for a in reversed(assets):  # newest first; early copies were web pages, not zips
            try:
                z = zipfile.ZipFile(fetch(a["url"], tmp / f"py{digit}.zip"))
            except zipfile.BadZipFile:
                continue
            for info in z.infolist():
                with z.open(info) as fh:
                    for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
                        f = line.rstrip("\r\n").split("|")
                        if len(f) < 3 or not f[0].startswith("80"):
                            continue
                        ruc, name, dv = f[0].strip(), f[1].strip(), f[2].strip()
                        sh.company("Paraguay", {"id": "PY" + ruc, "n": name, "t": f"RUC {ruc}-{dv}", "s": (f[4].strip().capitalize() if len(f) > 4 else ""),
                                                "k": "", "a": "", "x": "https://www.dnit.gov.py/web/portal-institucional/consulta-ruc"})
                        n += 1
            break
    return n


class Shards:
    def __init__(self):
        self.co, self.pe = {}, {}

    def company(self, country, rec):
        self.co.setdefault((country, prefix(rec["n"])), []).append(rec)

    def person(self, country, rec):
        self.pe.setdefault((country, prefix(rec["n"])), []).append(rec)


def peru(sh, tmp):
    a = latest_asset("pe_sunat_ruc-files", "padron_reducido_ruc")
    if not a:
        return 0
    z = zipfile.ZipFile(fetch(a["url"], tmp / "pe.zip"))
    name = [n for n in z.namelist() if n.lower().endswith(".txt")][0]
    n = 0
    with z.open(name) as fh:
        rd = io.TextIOWrapper(fh, encoding="latin-1", errors="replace", newline="")
        header = rd.readline()
        for line in rd:
            f = line.rstrip("\r\n").split("|")
            if len(f) < 5 or not f[0].startswith("20"):
                continue  # RUC 20… = legal entities; people's own tax numbers are left out
            g = lambda i: (f[i].strip() if len(f) > i and f[i].strip() not in ("-", "----") else "")
            # padrón reducido: RUC|name|status|condition|ubigeo|street type|street|zone code|zone type|number|interior|lot|apartment|block|km
            addr = ", ".join(x for x in [" ".join(x for x in [g(5), g(6)] if x), ("Nro. " + g(9)) if g(9) else "", ("Int. " + g(10)) if g(10) else "",
                                         ("Dpto. " + g(12)) if g(12) else "", ("Mz. " + g(13)) if g(13) else "", ("Lote " + g(11)) if g(11) else "",
                                         ("Km " + g(14)) if g(14) else "", " ".join(x for x in [g(7), g(8)] if x)] if x)
            sh.company("Peru", {"id": "PE" + f[0], "n": f[1].strip(), "t": f[0], "s": " · ".join(x.capitalize() for x in [g(2), g(3)] if x),
                                "k": "", "a": addr + (f" (ubigeo {g(4)})" if g(4) else ""),
                                "x": "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc/FrameCriterioBusquedaWeb.jsp"})
            n += 1
    return n


def argentina(sh, tmp):
    man = DATA / "ar_igj" / "manifest.json"
    if not man.exists():
        return 0, 0
    r = subprocess.run(["gh", "release", "view", "ar_igj-files", "--json", "assets"], capture_output=True, text=True)
    assets = json.loads(r.stdout or "{}").get("assets", [])
    nc = npp = 0
    seen_co = set()
    for a in sorted(assets, key=lambda a: a["name"]):
        nm = a["name"].lower()
        p = fetch(a["url"], tmp / "ar.bin")
        blobs = []
        if nm.endswith(".zip"):
            zz = zipfile.ZipFile(p)
            blobs = [(n, zz.read(n)) for n in zz.namelist() if n.lower().endswith(".csv")]
        elif nm.endswith(".csv"):
            blobs = [(nm, p.read_bytes())]
        for bname, b in blobs:
            try:
                t = b.decode("utf-8-sig")
            except UnicodeDecodeError:
                t = b.decode("latin-1")
            rd = csv.DictReader(io.StringIO(t))
            cols = [c.lower() for c in (rd.fieldnames or [])]
            is_people = any("apellido" in c or "nombre_autoridad" in c or c in ("autoridad", "nombre") for c in cols) and any("cargo" in c or "rol" in c for c in cols)
            for row in rd:
                low = {k.lower(): (v or "").strip() for k, v in row.items() if k}
                cuit = low.get("cuit") or low.get("cuit_entidad") or ""
                ent = low.get("razon_social") or low.get("denominacion") or low.get("entidad") or low.get("nombre_entidad") or ""
                if is_people:
                    person = " ".join(x for x in [low.get("apellido", ""), low.get("nombre", "")] if x) or low.get("autoridad", "") or low.get("nombre_autoridad", "")
                    if not person:
                        continue
                    sh.person("Argentina", {"n": person, "r": low.get("cargo") or low.get("rol", ""), "co": ent, "t": cuit,
                                            "x": "https://www.argentina.gob.ar/justicia/igj"})
                    npp += 1
                elif ent:
                    key = cuit or ent
                    if key in seen_co:
                        continue
                    seen_co.add(key)
                    sh.company("Argentina", {"id": "AR" + (cuit or hashlib.sha1(ent.encode()).hexdigest()[:10]), "n": ent, "t": cuit,
                                             "s": low.get("estado", "") or low.get("fecha_baja", ""), "k": low.get("tipo_societario") or low.get("tipo_entidad", ""),
                                             "a": " ".join(x for x in [low.get("domicilio", ""), low.get("localidad", ""), low.get("provincia", "")] if x),
                                             "f": low.get("fecha_contrato_social") or low.get("fecha_inscripcion", ""), "x": "https://www.argentina.gob.ar/justicia/igj"})
                    nc += 1
    return nc, npp


BUCKET = 60000  # records per file: about 1-3 MB zipped, so a lookup loads one or two small files


def write(sh, out):
    """Group the two-letter name prefixes of each country into files of about BUCKET records, so there are dozens of files, not thousands."""
    shards = []
    for kind, data in (("co", sh.co), ("pe", sh.pe)):
        for country in sorted({c for c, _ in data}):
            pps = sorted(pp for c, pp in data if c == country)
            groups, cur, n = [], [], 0
            for pp in pps:
                k = len(data[(country, pp)])
                if cur and n + k > BUCKET:
                    groups.append(cur); cur, n = [], 0
                cur.append(pp); n += k
            if cur:
                groups.append(cur)
            for g in groups:
                recs = [r for pp in g for r in data[(country, pp)]]
                raw = json.dumps(recs, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                name = f"{kind}__{country}__{g[0]}-{g[-1]}.zip"
                p = out / "z" / name
                p.parent.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                    z.writestr(name[:-4] + ".json", raw)
                shards.append({"kind": kind, "country": country, "prefixes": g, "zip": name, "sha": hashlib.sha256(raw).hexdigest()[:16],
                               "bytes": p.stat().st_size, "records": len(recs)})
    return shards


def main():
    out = pathlib.Path(sys.argv[1])
    tmp = pathlib.Path("/tmp/cobuild")
    tmp.mkdir(parents=True, exist_ok=True)
    sh, counts, errors = Shards(), {}, []
    try:
        counts["Peru companies"] = peru(sh, tmp)
    except Exception as e:
        errors.append(f"peru: {e!r}"[:300])
    try:
        c, p = argentina(sh, tmp)
        counts["Argentina companies"], counts["Argentina directors and officers"] = c, p
    except Exception as e:
        errors.append(f"argentina: {e!r}"[:300])
    for label, fn in (("Argentina companies (AFIP tax register)", argentina_afip), ("Chile companies (Register of Companies and Partnerships)", chile),
                      ("Colombia companies (chambers of commerce, RUES)", colombia), ("Paraguay companies (DNIT taxpayer register)", paraguay)):
        try:
            counts[label] = fn(sh, tmp)
        except Exception as e:
            errors.append(f"{label}: {e!r}"[:300])
    shards = write(sh, out)
    man = {"counts": counts, "errors": errors, "shards": shards}
    (out / "companies.json").write_text(json.dumps(man, ensure_ascii=False))
    print(json.dumps({"counts": counts, "errors": errors, "shards": len(shards), "mb": sum(s["bytes"] for s in shards) // 1048576}))


if __name__ == "__main__":
    main()
