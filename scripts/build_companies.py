"""Build the company and people lookup for the records app (run in GitHub Actions).

Usage: python3 build_companies.py <out_dir>
Writes zipped shards, one per country and two-character name prefix:
  co/<country>/<pp>.zip   companies whose normalised name starts with pp   [{id,n,t,s,k,a,x}]
  pe/<country>/<pp>.zip   people (directors, officers, partners) by surname prefix  [{n,r,co,t,x}]
and companies.json: counts and the list of shards with their checksums.
"""
import csv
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
            addr = " ".join(x for x in [f[5] if len(f) > 5 else "", f[6] if len(f) > 6 else "", f[9] if len(f) > 9 else "", f[12] if len(f) > 12 else ""] if x and x != "-").strip()
            sh.company("Peru", {"id": "PE" + f[0], "n": f[1].strip(), "t": f[0], "s": f[2].strip(), "k": "", "a": addr + (f" (ubigeo {f[4]})" if f[4] and f[4] != "-" else ""),
                                "x": f"https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc/FrameCriterioBusquedaWeb.jsp"})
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
    shards = write(sh, out)
    man = {"counts": counts, "errors": errors, "shards": shards}
    (out / "companies.json").write_text(json.dumps(man, ensure_ascii=False))
    print(json.dumps({"counts": counts, "errors": errors, "shards": len(shards), "mb": sum(s["bytes"] for s in shards) // 1048576}))


if __name__ == "__main__":
    main()
