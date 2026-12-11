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
import functools
import sys
import time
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


@functools.lru_cache(maxsize=None)  # one GitHub request per release per build: GitHub allows 1,000 an hour
def release_assets(tag):
    """The files of a release, or [] if it does not exist. Any other failure (rate limit, network) is retried, then raised,
    so a register is reported as an error rather than silently coming out empty."""
    for attempt in range(6):
        r = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/releases/tags/{tag}", "--jq", ".assets[]|{name,url:.browser_download_url}"], capture_output=True, text=True)
        if r.returncode == 0:
            return [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
        if "Not Found" in (r.stderr or "") or "404" in (r.stderr or ""):
            return []
        print("release_assets", tag, (r.stderr or "")[:200])
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"could not list release {tag}: {(r.stderr or '')[:200]}")


IVA = {"AC": "VAT registered", "NI": "not VAT registered", "EX": "VAT exempt", "NA": "VAT not applicable", "XN": "VAT exempt", "AN": "VAT not applicable"}


def argentina_bo(sh, tmp):
    """Argentina: people named in company notices of the Boletín Oficial (second section) since 2023, read by bo_people.py
    from the gazette archive: partners and founders, presidents, directors, managers, auditors, liquidators. Each links to
    its notice; ID numbers are not kept. Names are read automatically from the notice text, so check the notice."""
    path = pathlib.Path(os.environ.get("BO_PEOPLE", "/tmp/bo_people.jsonl.gz"))
    if not path.exists():
        return 0
    n = 0
    for line in gzip.open(path, "rt", encoding="utf-8"):
        d = json.loads(line)
        c = d.get("cuit") or ""
        t = f"{c[:2]}-{c[2:10]}-{c[10:]}" if len(c) == 11 else ""
        url = d.get("url") or f"https://www.boletinoficial.gob.ar/seccion/segunda/{d['date'].replace('-', '')}"
        kind = (d.get("cat") or "").split(" - ")[-1].strip().capitalize()
        g = IGJ_BY_CUIT.get(c) if c else None
        for name, roles in d.get("people") or []:
            role = " / ".join(roles) + f" (Boletín Oficial notice {d['date']}{': ' + kind if kind else ''})"
            sh.person("Argentina", {"n": name, "r": role, "co": d["co"], "t": t, "x": url})
            n += 1
            if g is not None and name.upper() not in (g.get("o") or "").upper():
                g["o"] = "; ".join(x for x in (g.get("o"), f"{name} ({' / '.join(roles)}, Boletín Oficial {d['date']})") if x)
    return n


RNS_BY_CUIT = {}


def argentina_rns(sh, tmp):
    """Argentina's Registro Nacional de Sociedades (Ministry of Justice open data): every company, partnership, association,
    cooperative and foundation in every province, with full name, legal form, date of the founding contract, registration
    number, legal and fiscal addresses and declared activities. One record per CUIT."""
    import csv, gzip, itertools, shutil
    a = [x for x in release_assets("ar_justicia-files") if re.search(r"registro-nacional-sociedades-\d{4}(-[a-z-]+bimestre)?\.zip\.gz$", x["name"])]
    if not a:
        return 0
    gz = fetch(sorted(a, key=lambda x: x["name"])[-1]["url"], tmp / "rns.zip.gz")
    with gzip.open(gz, "rb") as fi, open(tmp / "rns.zip", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    z = zipfile.ZipFile(tmp / "rns.zip")
    addr = lambda r, p: ", ".join(x for x in (" ".join(x for x in (r.get(p + "calle", ""), r.get(p + "numero", ""), ("piso " + r[p + "piso"]) if r.get(p + "piso") else "", ("dpto " + r[p + "departamento"]) if r.get(p + "departamento") else "") if x).strip(),
                                              r.get(p + "localidad", ""), r.get(p + "provincia", ""), ("CP " + r[p + "cp"]) if r.get(p + "cp") else "") if x)
    n = 0
    with z.open(z.infolist()[0]) as fh:
        rd = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig", errors="replace"))
        for cuit, grp in itertools.groupby(rd, key=lambda r: r.get("cuit", "")):
            rs = list(grp); r = rs[0]
            name = (r.get("razon_social") or "").strip()
            if len(cuit) != 11 or not name:
                continue
            acts = [x for x in rs if x.get("actividad_descripcion") and x.get("actividad_estado") == "AC"]
            acts.sort(key=lambda x: x.get("actividad_orden") or "9")
            legal, fiscal = addr(r, "dom_legal_"), addr(r, "dom_fiscal_")
            form = (r.get("tipo_societario") or "").capitalize()
            g = IGJ_BY_CUIT.get(cuit)
            if g:  # already in the IGJ register: add what the national register knows
                extra = "; ".join(x for x in (("National register: " + form) if form else "", ("legal address " + legal) if legal else "", ("activity: " + acts[0]["actividad_descripcion"]) if acts else "") if x)
                g["h"] = "; ".join(x for x in (g.get("h"), extra) if x)[:600]
                n += 1
                continue
            e = {"id": "AR" + cuit, "n": name, "t": f"{cuit[:2]}-{cuit[2:10]}-{cuit[10:]}", "e": form, "f": (r.get("fecha_hora_contrato_social") or "")[:10],
                 "s": ("Registration no. " + r["numero_inscripcion"]) if r.get("numero_inscripcion") else "", "k": acts[0]["actividad_descripcion"][:160] if acts else "", "a": legal or fiscal,
                 "h": "; ".join(x for x in (("Fiscal address: " + fiscal) if fiscal and fiscal != legal else "", ("Other activities: " + " | ".join(x["actividad_descripcion"] for x in acts[1:4])) if len(acts) > 1 else "",
                                            ("Record updated " + r["fecha_hora_actualizacion"][:10]) if r.get("fecha_hora_actualizacion") else "") if x)[:500],
                 "x": "https://www.argentina.gob.ar/justicia/registro-nacional-sociedades", "src": "Argentina national company register (RNS, all provinces)"}
            sh.company("Argentina", e); RNS_BY_CUIT[cuit] = e
            n += 1
    return n


def argentina_ddjj(sh, tmp):
    """Argentina: officials' public asset declarations (Oficina Anticorrupción). One entry per official with post, body and
    declared totals for the latest year, and one entry per company holding declared (unlisted shares and quotas, sole
    businesses, holdings abroad), plus the listed securities declared, for the three latest years."""
    import collections, csv, gzip, shutil
    a = [x for x in release_assets("ar_justicia-files") if re.search(r"declaraciones-juradas-\d{4}\.zip\.gz$", x["name"])]
    if not a:
        return 0
    gz = fetch(sorted(a, key=lambda x: x["name"])[-1]["url"], tmp / "dj.zip.gz")
    with gzip.open(gz, "rb") as fi, open(tmp / "dj.zip", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    z = zipfile.ZipFile(tmp / "dj.zip")
    X = "https://datos.jus.gob.ar/dataset/declaraciones-juradas-patrimoniales-integrales-de-caracter-publico"
    names = z.namelist()
    main = sorted(n for n in names if re.search(r"declaraciones-juradas-\d{4}-consolidado", n))
    goods = sorted(n for n in names if "bienes" in n)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig", errors="replace"))
    money = lambda v: f"ARS {float(v):,.0f}" if re.fullmatch(r"-?\d+(\.\d+)?", v or "") and float(v) else ""
    n = 0; latest = {}
    for f in main[-3:]:
        for r in rd(f):
            k = r.get("cuit") or r.get("funcionario_apellido_nombre")
            if k and (k not in latest or (r.get("anio", ""), r.get("rectificativa", "")) >= (latest[k].get("anio", ""), latest[k].get("rectificativa", ""))):
                latest[k] = r
    for k, r in latest.items():
        name = (r.get("funcionario_apellido_nombre") or "").strip()
        if len(name) < 4:
            continue
        since = r.get("desde") or ""
        sh.person("Argentina", {"n": name, "r": "; ".join(x for x in (f"Public official ({r.get('anio')} asset declaration): {(r.get('cargo') or '').capitalize()}", ("since " + since[:4] + "-" + since[4:6]) if len(since) == 6 else "",
                                ("CUIT " + r["cuit"]) if r.get("cuit") else "", ("declared assets " + money(r.get("total_bienes_final"))) if money(r.get("total_bienes_final")) else "", ("declared debts " + money(r.get("total_deudas_final"))) if money(r.get("total_deudas_final")) else "",
                                "state supplier or contractor: yes" if (r.get("proveedor_contratista") or "").upper().startswith("S") else "") if x), "co": (r.get("organismo") or "").strip(), "x": X})
        n += 1
    HOLD = re.compile(r"SIN COTIZACION|PARTICIPACIONES SOCIETARIAS|PATRIMONIO DE EMPRESAS|TITULOS Y ACCIONES EN EL EXTERIOR")
    LIST = re.compile(r"^ACCIONES")
    seen = set(); listed = collections.defaultdict(dict)
    for f in goods[-3:]:
        for r in rd(f):
            tipo = (r.get("bien_tipo") or "").strip(); name = (r.get("funcionario_apellido_nombre") or "").strip()
            desc = re.sub(r"\s*-\s*Fecha de ingreso al patrimonio.*$", "", (r.get("bien_descripcion") or "").strip())
            if len(name) < 4 or not desc:
                continue
            if HOLD.search(tipo):
                co = re.sub(r"^CLASE \d+\s+", "", desc)[:120]
                d = (r.get("cuit"), co.upper())
                if d in seen:
                    continue
                seen.add(d)
                val = money((r.get(" bien_importe") or r.get("bien_importe") or "").strip())
                sh.person("Argentina", {"n": name, "r": "; ".join(x for x in (f"Declared holding ({r.get('anio')} asset declaration): {tipo.capitalize()}", ("ownership " + (r.get(" bien_titularidad") or r.get("bien_titularidad") or "").strip() + "%") if (r.get(" bien_titularidad") or r.get("bien_titularidad") or "").strip() else "",
                                        ("declared value " + val) if val else "", ("funds: " + (r.get(" bien_origen_fondos") or "").strip().lower()) if (r.get(" bien_origen_fondos") or "").strip() else "", ("CUIT " + r["cuit"]) if r.get("cuit") else "") if x), "co": co, "x": X})
                n += 1
            elif LIST.search(tipo):
                listed[(r.get("cuit"), name)][desc[:60]] = 1
    for (cuit, name), ds in listed.items():
        sh.person("Argentina", {"n": name, "r": f"Declared listed securities and funds (asset declarations): {'; '.join(list(ds)[:40])}" + (f"; CUIT {cuit}" if cuit else ""), "co": "Listed securities", "x": X})
        n += 1
    # declared activities before taking office and after leaving it: employers, own firms, unpaid posts
    si = lambda v: (v or "").strip() if (v or "").strip() not in ("Sin información", "No", "Si") else ""
    XA = "https://datos.jus.gob.ar/dataset/declaraciones-juradas-de-actividades-anteriores-y-posteriores-a-la-funcion-publica"
    seen = set()
    def acts(rows, after):
        nonlocal n
        for r in rows:
            name = si(r.get("apellidos_nombres"))
            if len(name) < 4:
                continue
            post = "; ".join(x for x in (si(r.get("cargo_cese" if after else "cargo_actual")), si(r.get("cargo_descripcion")), si(r.get("cargo_jurisdiccion")),
                                         (("left " if after else "from ") + r.get("cargo_fecha_cese" if after else "cargo_fecha_inicio", "")[:10]) if r.get("cargo_fecha_cese" if after else "cargo_fecha_inicio") else "") if x)
            head = ("After leaving office" if after else "Before taking office") + f" ({post})"
            idn = ("; CUIT " + r["cuit_cuil"]) if r.get("cuit_cuil") else ""
            for co, cuit, what in ((si(r.get("relacion_dependencia_empleador")), si(r.get("relacion_dependencia_empleador_cuit")), "; ".join(x for x in ("employee", si(r.get("categoria_ocupacional_relacion_dependencia")), si(r.get("puesto_actual" if after else "ultimo_puesto_ocupado")), si(r.get("puesto_actual_descripcion" if after else "ultimo_puesto_ocupado_descripcion")),
                                     si(r.get("relacion_dependencia_sector")), ("from " + r["relacion_dependencia_fecha_inicio"][:10]) if r.get("relacion_dependencia_fecha_inicio") else "", ("to " + r["relacion_dependencia_fecha_cese"][:10]) if r.get("relacion_dependencia_fecha_cese") else "") if x)),
                                   (si(r.get("trabajo_independiente_razon_social")), "", "; ".join(x for x in ("own business or independent work", si(r.get("categoria_ocupacional_trabajo_independiente")), si(r.get("trabajo_independiente_sector")), ("from " + r["trabajo_independiente_fecha_inicio"][:10]) if r.get("trabajo_independiente_fecha_inicio") else "") if x)),
                                   (si(r.get("actividad_ad_honorem_entidad")), si(r.get("actividad_ad_honorem_entidad_cuit")), "; ".join(x for x in ("unpaid post", si(r.get("actividad_ad_honorem_descripcion")), si(r.get("actividad_ad_honorem_propositos"))[:160], ("from " + r["actividad_ad_honorem_fecha_inicio"][:10]) if r.get("actividad_ad_honorem_fecha_inicio") else "") if x))):
                if len(co) < 3 or (name, co.upper(), after) in seen:
                    continue
                seen.add((name, co.upper(), after))
                sh.person("Argentina", {"n": name, "r": f"{head}: {what}{idn}"[:800], "co": co, "t": (f"{cuit[:2]}-{cuit[2:10]}-{cuit[10:]}" if len(cuit) == 11 else ""), "x": XA})
                n += 1
    for x in release_assets("ar_justicia-files"):
        m = re.search(r"ddjj-actividades-(anteriores|posteriores)-funcion-publica-\d{8}\.csv\.gz$", x["name"])
        if m:
            f = fetch(x["url"], tmp / ("dja_" + m.group(1) + ".csv.gz"))
            acts(csv.DictReader(io.TextIOWrapper(gzip.open(f, "rb"), encoding="utf-8-sig", errors="replace")), m.group(1) == "posteriores")
    return n


def brazil_tse(sh, tmp):
    """Brazil: everyone who stood in the 2022 and 2024 elections (TSE open data), with office sought, place, party, result,
    occupation, and the assets they declared; company holdings declared (quotas, shares, other equity) become separate
    entries so a company search finds the candidates who declared owning part of it."""
    import collections, csv
    assets = release_assets("br_tse-files")
    X = "https://divulgacandcontas.tse.jus.br/"
    HOLD = re.compile(r"(?i)quotas|quinh|a[cç][oõ]es|participa[cç]")
    n = 0
    for year in ("2024", "2022"):
        ca = sorted((x for x in assets if f"consulta_cand_{year}" in x["name"]), key=lambda x: x["name"])
        ba = sorted((x for x in assets if f"bem_candidato_{year}" in x["name"]), key=lambda x: x["name"])
        if not ca:
            continue
        tot = collections.defaultdict(lambda: [0.0, 0]); hold = collections.defaultdict(list)
        if ba:
            z = zipfile.ZipFile(fetch(ba[-1]["url"], tmp / f"tse_bem_{year}.zip"))
            for nm in z.namelist():
                if not nm.endswith(".csv") or "BRASIL" in nm:
                    continue
                for r in csv.DictReader(io.TextIOWrapper(z.open(nm), encoding="latin-1"), delimiter=";"):
                    try:
                        v = float((r.get("VR_BEM_CANDIDATO") or "0").replace(".", "").replace(",", ".")) if "," in (r.get("VR_BEM_CANDIDATO") or "") else float(r.get("VR_BEM_CANDIDATO") or 0)
                    except ValueError:
                        v = 0.0
                    t = tot[r["SQ_CANDIDATO"]]; t[0] += v; t[1] += 1
                    if HOLD.search(r.get("DS_TIPO_BEM_CANDIDATO") or "") and len(hold[r["SQ_CANDIDATO"]]) < 25:
                        hold[r["SQ_CANDIDATO"]].append((r.get("DS_TIPO_BEM_CANDIDATO", ""), (r.get("DS_BEM_CANDIDATO") or "").strip(), v))
        z = zipfile.ZipFile(fetch(ca[-1]["url"], tmp / f"tse_cand_{year}.zip"))
        seen = set()
        for nm in z.namelist():
            if not nm.endswith(".csv") or "BRASIL" in nm:
                continue
            for r in csv.DictReader(io.TextIOWrapper(z.open(nm), encoding="latin-1"), delimiter=";"):
                sq = r.get("SQ_CANDIDATO"); name = (r.get("NM_CANDIDATO") or "").strip()
                if not sq or sq in seen or len(name) < 4:
                    continue
                seen.add(sq)
                ok = lambda v: v and not v.startswith("#") and v not in ("-1", "-4", "NÃO DIVULGÁVEL")
                t = tot.get(sq)
                who = "; ".join(x for x in ((("CPF " + r["NR_CPF_CANDIDATO"]) if ok(r.get("NR_CPF_CANDIDATO")) else ""), ("born " + r["DT_NASCIMENTO"]) if ok(r.get("DT_NASCIMENTO")) else "") if x)
                sh.person("Brazil", {"n": name.title(), "r": "; ".join(x for x in (f"Election candidate {year}: {(r.get('DS_CARGO') or '').capitalize()} in {(r.get('NM_UE') or '').title()}-{r.get('SG_UF', '')}", "result: " + (r.get("DS_SIT_TOT_TURNO") or "").lower() if ok(r.get("DS_SIT_TOT_TURNO")) else "",
                                     ("candidacy " + (r.get("DS_SITUACAO_CANDIDATURA") or "").lower()) if ok(r.get("DS_SITUACAO_CANDIDATURA")) else "", ("ballot name " + r["NM_URNA_CANDIDATO"].title()) if ok(r.get("NM_URNA_CANDIDATO")) else "",
                                     ("occupation: " + r["DS_OCUPACAO"].lower()) if ok(r.get("DS_OCUPACAO")) else "", (f"declared assets R$ {t[0]:,.0f} in {t[1]} item{'s' if t[1] != 1 else ''}") if t else "", who, ("email " + r["DS_EMAIL"].lower()) if ok(r.get("DS_EMAIL")) else "") if x)[:700],
                                     "co": f"{r.get('SG_PARTIDO', '')} ({(r.get('NM_PARTIDO') or '').title()})", "x": X})
                n += 1
                for tipo, desc, v in hold.get(sq, []):
                    if len(desc) < 3:
                        continue
                    sh.person("Brazil", {"n": name.title(), "r": f"Declared holding ({year} candidacy): {tipo.capitalize()}: {desc[:300]}; declared value R$ {v:,.0f}" + ("; " + who if who else ""), "co": desc[:110], "x": X})
                    n += 1
    return n


def paraguay_sanciones(sh, tmp):
    """Paraguay: every sanction the procurement authority (DNCP) has imposed on state suppliers, current and historical:
    debarments and warnings, with dates, the legal ground and the tender concerned. Companies and individuals as published."""
    import collections, csv
    a = sorted((x for x in release_assets("py_sanciones-files") if x["name"].endswith(".gz")), key=lambda x: x["name"])
    if not a:
        return 0
    X = "https://www.contrataciones.gov.py/buscador/sanciones.html"
    KIND = {"INHA": "Debarment", "AMO": "Warning"}
    by = collections.defaultdict(list)
    for r in csv.DictReader(io.TextIOWrapper(gzip.open(fetch(a[-1]["url"], tmp / "py_sanciones.csv.gz"), "rb"), encoding="utf-8", errors="replace"), delimiter=";"):
        if len((r.get("razon_social") or "").strip()) >= 3:
            by[((r.get("ruc") or "").strip(), r["razon_social"].strip())].append(r)
    for (ruc, name), rs in by.items():
        rs.sort(key=lambda r: r.get("fecha_desde") or "", reverse=True)
        line = lambda r: "; ".join(x for x in (KIND.get(r.get("tipo_sancion"), r.get("tipo_sancion") or "Sanction"), ("from " + r["fecha_desde"]) if r.get("fecha_desde") else "", ("to " + r["fecha_hasta"]) if r.get("fecha_hasta") else "",
                                               (r.get("estado_inhabilitacion") or ""), ("ground " + r["incisos"]) if r.get("incisos") else "", ("tender " + r["nro_licitacion"] + " " + (r.get("nombre_licitacion") or "")[:160]) if r.get("nro_licitacion") else "") if x)
        if ruc.startswith("80"):
            rid = "PYSAN" + re.sub(r"\D", "", ruc)
            sh.company("Paraguay", {"id": rid, "n": name, "t": "RUC " + ruc, "e": "Sanctioned state supplier", "s": f"{len(rs)} sanction{'s' if len(rs) != 1 else ''} by the DNCP, latest: {line(rs[0])}"[:220], "k": "", "a": "", "x": X,
                                    "src": "Paraguay sanctions on state suppliers (DNCP)"})
            sh.detail("Paraguay", rid, {"kv": [[r.get("fecha_desde") or "undated", line(r)] for r in rs[:60]]})
        else:
            for r in rs[:20]:
                sh.person("Paraguay", {"n": name.title(), "r": f"SANCTIONED state supplier (DNCP): {line(r)}" + (f"; RUC/ID {ruc}" if ruc else ""), "co": "DNCP sanctions on state suppliers", "x": X})
    return len(by)


def chile_sma(sh, tmp):
    """Chile: every environmental sanction proceeding opened by the Superintendencia del Medio Ambiente, grouped by the
    regulated facility (mine, plant, farm, landfill...): type, status, dates, total fine in UTA and the link to the file."""
    import collections, csv
    a = sorted((x for x in release_assets("cl_sma-files") if x["name"].endswith(".gz")), key=lambda x: x["name"])
    if not a:
        return 0
    by = collections.defaultdict(list)
    for r in csv.DictReader(io.TextIOWrapper(gzip.open(fetch(a[-1]["url"], tmp / "cl_sma.csv.gz"), "rb"), encoding="latin-1"), delimiter=";"):
        if len((r.get("Nombre") or "").strip()) >= 3:
            by[r.get("UnidadFiscalizableId") or r["Nombre"]].append(r)
    iso = lambda d: "-".join(reversed(d.split("-"))) if re.fullmatch(r"\d\d-\d\d-\d{4}", d or "") else (d or "")
    for uid, rs in by.items():
        rs.sort(key=lambda r: iso(r.get("FechaInicio")), reverse=True)
        r = rs[0]
        fines = sum(float(x["MultaTotalUTA"]) for x in rs if re.fullmatch(r"\d+(\.\d+)?", x.get("MultaTotalUTA") or ""))
        rid = "CLSMA" + re.sub(r"\W", "", str(uid))[:14]
        sh.company("Chile", {"id": rid, "n": r["Nombre"].strip(), "e": "Regulated facility (environmental regulator)", "s": f"{len(rs)} environmental sanction proceeding{'s' if len(rs) != 1 else ''}" + (f", fines totalling {fines:,.0f} UTA" if fines else "") + f"; latest: {r.get('ProcesoSancionEstado', '')} ({iso(r.get('FechaInicio'))})",
                             "k": "; ".join(x for x in (r.get("CategoriaEconomicaNombre"), r.get("SubCategoriaEconomicaNombre")) if x)[:160], "a": ", ".join(x for x in (r.get("ComunaNombre"), r.get("RegionNombre")) if x),
                             "x": (r.get("LinkSNIFA_UF") or "").strip().replace("http://", "https://") or "https://snifa.sma.gob.cl/Sancionatorio", "src": "Chile environmental sanction proceedings (SMA, SNIFA)"})
        sh.detail("Chile", rid, {"kv": [[f"{iso(x.get('FechaInicio'))} {x.get('Expediente', '')}", "; ".join(y for y in (x.get("ProcesoSancionTipoNombre"), x.get("ProcesoSancionEstado"), ("ended " + iso(x["FechaTermino"])) if x.get("FechaTermino") else "",
                                         ("fine " + x["MultaTotalUTA"] + " UTA") if x.get("MultaTotalUTA") else "", "compliance programme approved" if (x.get("ConfirmaPdC") or "").startswith("S") else "", (x.get("LinkSNIFA") or "").strip()) if y)] for x in rs[:60]]})
    return len(by)


def argentina_cnv(sh, tmp):
    """Argentina: every agent on the securities regulator's public register (CNV, Registros Públicos > Agentes): brokers,
    settlement and clearing agents, global investment advisers, producers (people and firms): licence number, CUIT/CUIL
    as published, type. Firms are companies; individual producers are searchable people."""
    a = [x for x in release_assets("ar_cnv-files") if x["name"].endswith(".jsonl.gz")]
    if not a:
        return 0
    X = "https://www.cnv.gov.ar/SitioWeb/RegistrosPublicos/Agentes"
    KIND = {"AAGI": "Global investment adviser (AAGI)", "ACVN": "Securities brokerage agent (ACVN)", "ALYC - Integral": "Settlement and clearing agent, integral (ALyC)", "ALYC - PD": "Settlement and clearing agent, direct participant (ALyC)",
            "ALYC - Propio": "Settlement and clearing agent, own account (ALyC)", "ALYC INTEGRAL AGRO": "Settlement and clearing agent, integral agro (ALyC)", "AN - Persona Juridica": "Trading agent (AN)", "AN RUCA": "Trading agent, agro register (AN RUCA)",
            "AP - Persona Humana": "Producer agent, individual (AP)", "AP - Persona Juridica": "Producer agent, firm (AP)", "PLAT. FINAN. COLECT.": "Crowdfunding platform"}
    n = 0
    for line in gzip.open(fetch(a[-1]["url"], tmp / "ar_cnv.jsonl.gz"), "rt", encoding="utf-8"):
        r = json.loads(line)
        name = (r.get("apellidoRzonSocial") or "").strip()
        if len(name) < 3:
            continue
        c = re.sub(r"\D", "", str(r.get("cuitCuil") or ""))
        t = f"{c[:2]}-{c[2:10]}-{c[10:]}" if len(c) == 11 else ""
        kind = KIND.get((r.get("tipoAgente") or "").strip(), (r.get("tipoAgente") or "").strip())
        lic = f"CNV licence no. {r.get('matricula')}" if r.get("matricula") else ""
        if (r.get("tipoPersona") or "").upper().startswith("JUR"):
            sh.company("Argentina", {"id": f"ARCNV{r.get('tipoAgenteId')}{r.get('id')}", "n": name, "t": ("CUIT " + t) if t else "", "e": kind, "s": "; ".join(x for x in ("Registered with the securities regulator (CNV)", lic) if x),
                                     "x": X, "src": "Argentina securities-market agents (CNV register)"})
        else:
            sh.person("Argentina", {"n": name, "r": "; ".join(x for x in (kind + " registered with the securities regulator (CNV)", lic) if x), "co": "CNV register of market agents", "t": t, "x": X})
        n += 1
    return n


def argentina_bcra(sh, tmp):
    """Argentina: every financial institution on the central bank's public register (BCRA): CUIT, address, type, and its
    shareholders with their share of capital and votes, directors and officers, external auditors and customer-service
    officers. People and shareholder companies are searchable by name."""
    a = sorted((x for x in release_assets("ar_bcra-files") if x["name"].endswith(".jsonl.gz")), key=lambda x: x["name"])
    if not a:
        return 0
    X = "https://www.bcra.gob.ar/entidades-financieras/"
    def who(d):
        if not isinstance(d, dict):
            return str(d), ""
        nm = next((str(d[k]).strip() for k in ("nombre", "apellido_nombre", "nombre_apellido", "apellido_y_nombres", "razon_social") if d.get(k)), "") or next((str(v).strip() for v in d.values() if isinstance(v, str) and len(v) > 3), "")
        rest = "; ".join(f"{k.replace('_', ' ')} {v}" for k, v in d.items() if v not in (None, "", nm) and not isinstance(v, (dict, list)) and str(v).strip() != nm)
        return nm, rest
    n = 0
    for line in gzip.open(fetch(a[-1]["url"], tmp / "ar_bcra.jsonl.gz"), "rt", encoding="utf-8"):
        r = json.loads(line)
        d = r.get("detail") or {}
        name = (d.get("nombre") or r.get("name") or "").strip()
        if len(name) < 3:
            continue
        cuit = re.sub(r"\D", "", d.get("cuit") or "")
        rid = "ARBCRA" + (r.get("code") or "")
        people = []
        LAB = {"shareholders": "Shareholder", "directors": "Director or officer", "auditores_externos": "External auditor", "auditores_internos": "Internal auditor", "socios_responsables": "Audit partner in charge",
               "comite_auditoria": "Audit committee member"}
        groups = [("shareholders", r.get("shareholders")), ("directors", r.get("directors"))] + (list(r["auditors"].items()) if isinstance(r.get("auditors"), dict) else [("auditores_externos", r.get("auditors"))])
        for key, v in groups:
            label = LAB.get(key, key.replace("_", " ").capitalize())
            for it in (v if isinstance(v, list) else []):
                nm, rest = who(it)
                if isinstance(it, dict) and it.get("cargo"):
                    rest = "; ".join(x for x in (str(it["cargo"]).capitalize(), "; ".join(f"{k.replace('_', ' ')} {val}" for k, val in it.items() if k not in ("cargo", "nombre") and val not in (None, ""))) if x)
                if len(nm) < 3:
                    continue
                if key == "shareholders" and isinstance(it, dict):
                    rest = "; ".join(x for x in ((f"{it['capital']}% of capital") if it.get("capital") not in (None, "") else "", (f"{it['votos']}% of votes") if it.get("votos") not in (None, "") else "") if x)
                people.append((nm, label, rest))
                sh.person("Argentina", {"n": nm, "r": f"{label} of a financial institution supervised by the central bank" + (f": {rest}" if rest else "") + (f" (as of {r['as_of']})" if r.get("as_of") else ""), "co": name,
                                        "t": (f"{cuit[:2]}-{cuit[2:10]}-{cuit[10:]}" if len(cuit) == 11 else ""), "x": r.get("url") or X})
        sh.company("Argentina", {"id": rid, "n": name, "t": (f"{cuit[:2]}-{cuit[2:10]}-{cuit[10:]}" if len(cuit) == 11 else ""), "e": "Financial institution (BCRA register)" + (f", {d['tipo']}" if d.get("tipo") else ""),
                                 "s": f"BCRA entity code {r.get('code')}" + (f"; data as of {r['as_of']}" if r.get("as_of") else ""), "a": (d.get("direccion") or "").strip(),
                                 "h": "; ".join(x for x in (("Phone " + str(d["telefono"])) if d.get("telefono") else "", ("Website " + str(d["sitio_web"])) if d.get("sitio_web") else "", ("Financial year ends " + str(d["mes_cierre_balance"])) if d.get("mes_cierre_balance") else "") if x),
                                 "o": "; ".join(f"{nm} ({label}{', ' + rest if rest else ''})" for nm, label, rest in people)[:3000], "x": r.get("url") or X, "src": "Argentina financial institutions and their owners and officers (BCRA)"})
        sh.detail("Argentina", rid, {"kv": [[k.replace("_", " ").capitalize(), str(v)] for k, v in d.items() if v not in (None, "", [], {}) and not isinstance(v, (dict, list))][:30] + [[label, nm + (": " + rest if rest else "")] for nm, label, rest in people[:150]]})
        n += 1
    return n


def chile_contracts(sh, tmp):
    """Chile: public contracts won (ChileCompra / Mercado Público, OCDS) attached to the companies already in the register,
    matched on RUT. Adds a one-line total to the search record and the yearly table and latest awards to the profile."""
    k = lambda i: re.sub(r"[^0-9K]", "", (i or "").upper())
    won = ocds_won("cl_ocds-files", pathlib.Path("/tmp/cobuild"), k)
    return attach_contracts(sh, "Chile", won, lambda r: k(r["id"][2:]) if re.match(r"CL\d", r.get("id", "")) else "", "ChileCompra, 2025 on", "CLP")


def brazil_contracts(sh, tmp):
    """Brazil: federal contracts won (Compras.gov.br, OCDS) attached to the companies already in the CNPJ register, matched
    on the 8-digit CNPJ root."""
    def k(i):
        d = re.sub(r"\D", "", i or "")
        return d[:8] if len(d) == 14 else ""
    won = ocds_won("br_ocds-files", pathlib.Path("/tmp/cobuild"), k)
    return attach_contracts(sh, "Brazil", won, lambda r: r["id"][2:] if re.fullmatch(r"BR\d{8}", r.get("id", "")) else "", "Compras.gov.br, 2024 on", "BRL")


def brazil_cvm_extra(sh, tmp):
    """Brazil: the securities regulator's other registers (dados.cvm.gov.br): portfolio managers, securities consultants
    and intermediaries with their partners, directors and responsible officers; autonomous investment agents; auditors;
    and every sanction proceeding with the people and companies accused."""
    import collections, csv
    assets = release_assets("br_cvm_extra-files")
    X = "https://dados.cvm.gov.br/#registers"
    def table(part, name):
        a = sorted((x for x in assets if part in x["name"] and x["name"].endswith(".zip.gz")), key=lambda x: x["name"])
        if not a:
            return []
        gz = fetch(a[-1]["url"], tmp / f"cvmx_{part}.zip.gz")
        z = zipfile.ZipFile(io.BytesIO(gzip.open(gz, "rb").read()))
        if name not in z.namelist():
            return []
        return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="latin-1"), delimiter=";")
    fmt = lambda c: f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}" if len(c) == 14 else c
    n = 0
    for part, label in (("cad_adm_cart", "Portfolio manager"), ("cad_consultor_vlmob", "Securities consultant"), ("cad_intermed", "Market intermediary"), ("cad_agente_auton", "Autonomous investment agent (firm)")):
        people = collections.defaultdict(list)
        for suffix, col, role in (("_socios", "SOCIOS", "Partner"), ("_diretor", "DIRETOR", "Director"), ("_resp", "RESP", "Responsible officer")):
            for r in table(part, part + suffix + ".csv"):
                nm = (r.get(col) or "").strip(); c = re.sub(r"\D", "", r.get("CNPJ") or "")
                if len(nm) > 3 and c:
                    extra = "; ".join(x for x in ((r.get("TP_RESP") or "").strip().capitalize(), ("since " + r["DT_INI_RESP"]) if r.get("DT_INI_RESP") else "") if x)
                    people[c].append((nm, role + (f" ({extra})" if extra else "")))
        for r in table(part, part + ("_pj.csv" if part != "cad_intermed" else ".csv")):
            c = re.sub(r"\D", "", r.get("CNPJ") or ""); name = (r.get("DENOM_SOCIAL") or "").strip()
            if not c or len(name) < 3:
                continue
            ps = list(dict.fromkeys(people.get(c, [])))
            rid = "BRCVMX" + part[4:7].upper() + c
            kind = label + (f", {r['TP_PARTIC'].strip().lower()}" if r.get("TP_PARTIC") else "") + (f", {r['CATEG_REG'].strip().lower()}" if r.get("CATEG_REG") else "")
            sh.company("Brazil", {"id": rid, "n": name, "t": "CNPJ " + fmt(c), "e": kind + " registered with the CVM", "s": "; ".join(x for x in ((r.get("SIT") or "").strip().capitalize(), ("registered " + r["DT_REG"]) if r.get("DT_REG") else "", ("cancelled " + r["DT_CANCEL"] + (" (" + r["MOTIVO_CANCEL"].strip().lower() + ")" if r.get("MOTIVO_CANCEL") else "")) if r.get("DT_CANCEL") else "") if x),
                                  "k": ("Control: " + r["CONTROLE_ACIONARIO"].strip().lower()) if r.get("CONTROLE_ACIONARIO") else "", "a": ", ".join(x.strip() for x in (r.get("LOGRADOURO") or "", r.get("COMPL") or "", r.get("BAIRRO") or "", r.get("MUN") or "", r.get("UF") or "", r.get("CEP") or "") if x.strip()),
                                  "h": "; ".join(x for x in (("Trades as " + r["DENOM_COMERC"].strip()) if (r.get("DENOM_COMERC") or "").strip() not in ("", name) else "", ("Email " + r["EMAIL"].strip().lower()) if r.get("EMAIL") else "", ("Website " + (r.get("SITE_ADMIN") or r.get("SITE_WEB") or "").strip().lower()) if (r.get("SITE_ADMIN") or r.get("SITE_WEB")) else "",
                                                             ("Phone " + (r.get("DDD") or r.get("DDD_TEL") or "").strip() + " " + r["TEL"].strip()) if r.get("TEL") else "", ("Net worth R$ " + r["VL_PATRIM_LIQ"] + " at " + (r.get("DT_PATRIM_LIQ") or "")) if r.get("VL_PATRIM_LIQ") else "") if x),
                                  "o": "; ".join(f"{nm} ({ro})" for nm, ro in ps)[:3000], "x": X, "src": "Brazil CVM registers of managers, consultants, intermediaries and agents"})
            for nm, ro in ps:
                sh.person("Brazil", {"n": nm.title(), "r": f"{ro} of a {label.lower()} registered with the CVM", "co": name, "t": "CNPJ " + fmt(c), "x": X})
            n += 1
    for part, fname, col, label in (("cad_adm_cart", "cad_adm_cart_pf.csv", "ADMIN", "Individual portfolio manager"), ("cad_consultor_vlmob", "cad_consultor_vlmob_pf.csv", "NOME", "Individual securities consultant"),
                                    ("cad_agente_auton", "cad_agente_auton_pf.csv", "NOME", "Autonomous investment agent"), ("cad_auditor", "cad_auditor_pf.csv", "AUDITOR", "Independent auditor (individual)")):
        for r in table(part, fname):
            nm = (r.get(col) or "").strip()
            if len(nm) < 4:
                continue
            sh.person("Brazil", {"n": nm.title(), "r": "; ".join(x for x in (label + " registered with the CVM", (r.get("SIT") or "").strip().lower(), ("registered " + r["DT_REG"]) if r.get("DT_REG") else "", ("cancelled " + r["DT_CANCEL"] + (" (" + r["MOTIVO_CANCEL"].strip().lower() + ")" if r.get("MOTIVO_CANCEL") else "")) if r.get("DT_CANCEL") else "",
                                                                         (r.get("CATEG_REG") or "").strip().lower()) if x), "co": "CVM register", "x": X})
            n += 1
    for r in table("cad_auditor", "cad_auditor_pj.csv"):
        c = re.sub(r"\D", "", r.get("CNPJ") or ""); name = (r.get("DENOM_SOCIAL") or "").strip()
        if c and len(name) >= 3:
            sh.company("Brazil", {"id": "BRCVMXAUD" + c, "n": name, "t": "CNPJ " + fmt(c), "e": "Independent audit firm registered with the CVM", "s": (r.get("SIT") or "").strip().capitalize() + ((" since " + r["DT_INI_SIT"]) if r.get("DT_INI_SIT") else ""),
                                  "a": ", ".join(x.strip() for x in (r.get("LOGRADOURO") or "", r.get("BAIRRO") or "", r.get("MUN") or "", r.get("UF") or "") if x.strip()), "x": X, "src": "Brazil CVM registers of managers, consultants, intermediaries and agents"})
            n += 1
    procs = {r.get("NUP"): r for r in table("processo_sancionador", "processo_sancionador.csv")}
    XS = "https://dados.cvm.gov.br/dataset/processo-sancionador"
    for r in table("processo_sancionador", "processo_sancionador_acusado.csv"):
        nm = (r.get("Nome_Acusado") or "").strip(); pr = procs.get(r.get("NUP")) or {}
        if len(nm) < 4:
            continue
        sh.person("Brazil", {"n": nm.title(), "r": "; ".join(x for x in (f"ACCUSED in CVM sanction proceeding {r.get('NUP', '')}", (r.get("Situacao") or "").strip() + ((" (" + r["Data_Situacao"] + ")") if r.get("Data_Situacao") else ""), ("opened " + pr["Data_Abertura"]) if pr.get("Data_Abertura") else "",
                                                                     ("phase: " + pr["Fase_Atual"].strip().lower()) if pr.get("Fase_Atual") else "", (pr.get("Objeto") or pr.get("Ementa") or "").strip()[:420]) if x), "co": "CVM sanction proceeding " + (r.get("NUP") or ""), "x": XS})
        n += 1
    return n


def pga_calls(t, snap):
    """Rows of the Paraná ports line-up page -> one dict per vessel programme and operator."""
    import html as _h
    x = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
    cells = lambda r: [re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.split(r"(?i)</t[dh]>", r)][:-1]
    out = []
    for m in re.finditer(r"(?is)<table[^>]*>(.*?)</table>", x):
        rows = [r for r in (cells(r) for r in re.split(r"(?i)</tr>", m.group(1))) if any(r)]
        if len(rows) < 3 or len(rows[0]) > 2:
            continue
        sec = " ".join(v for v in rows[0] if v).strip()
        hd = next((r for r in rows[1:3] if "Programação" in r), None)
        if not hd or sec == "LEGENDA":
            continue
        last = None
        for r in rows[rows.index(hd) + 1:]:
            if len(r) == len(hd) + 1:
                d = dict(zip(hd, r[1:]))
            elif len(r) == len(hd):
                d = dict(zip(hd, r))
            elif last and len(r) < len(hd):  # a further operator on the same vessel
                k = next((i for i, h in enumerate(hd) if h in ("Bordo", "Sentido") and len(hd) - i == len(r)), None)
                if k is None:
                    continue
                d = dict(last); d.update(zip(hd[k:], r))
            else:
                continue
            if not d.get("Embarcação") or not re.fullmatch(r"\d+", d.get("Programação") or ""):
                continue
            d["sec"], d["snap"] = sec, snap
            out.append(d); last = d
    return out


def pga_exporters(text):
    """Grain export corridor minutes (PDF text) -> {programme number: [(exporter, terminal)]}."""
    out, cur, term = {}, None, None
    for l in text.splitlines():
        l = l.strip()
        m = re.match(r"(?:LINE UP|SEM PROG|PROGRAMADO|ATRACADO|PR[ÉE]-LINE UP|ANUNCIADO|\d+)\s+(.+?)\s+(\d\d\.\d{3})\s+\d\d/\d\d \d", l)
        if m:
            cur, term = m.group(2).replace(".", ""), None
            continue
        if l.startswith("Terminal "):
            term = l[9:].strip()
            continue
        if l.startswith(("TOTAL", "NAVIO:", "SITUAÇÃO")):
            term = None if l.startswith("TOTAL") else term
            continue
        if cur and term and term != "TBN" and term in l:
            ex = l[:l.index(term)].strip()
            if 2 <= len(ex) <= 40 and (ex, term) not in out.setdefault(cur, []):
                out[cur].append((ex, term))
    return out


def brazil_paranagua(sh, tmp):
    """Brazil: vessel calls at the Paraná ports (Paranaguá, Antonina) from the port authority's public line-up, kept as
    dated snapshots: vessel and IMO, berth, direction, shipping agency, port operator, cargo, tonnes, dates; for grain
    vessels the exporters and terminals named in the export-corridor minutes. Searchable by vessel, agency, operator
    and exporter. Also the authority's yearly ranking of grain exporters (CNPJ root, tonnes)."""
    import collections
    a = release_assets("br_paranagua-files")
    X = "http://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"
    calls = {}
    for f in sorted((x for x in a if "_lineup_" in x["name"] and x["name"].endswith(".html.gz")), key=lambda x: x["name"]):
        try:
            t = gzip.open(fetch(f["url"], tmp / "pga.html.gz"), "rb").read().decode("utf-8", "replace")
        except Exception:
            continue
        snap = (re.search(r"(\d{4}-\d\d-\d\d)", f["name"]) or [0, ""])[1]
        for d in pga_calls(t, snap):
            k = (d["Programação"], d.get("Operador", ""), d.get("Mercadoria", ""))
            old = calls.get(k) or {}
            calls[k] = {**{kk: v for kk, v in old.items() if v}, **{kk: v for kk, v in d.items() if v}, "first": old.get("first") or snap}
    exps = collections.defaultdict(list)
    rank = []
    try:
        from pypdf import PdfReader
        for f in a:
            if re.search(r"_LINEUP_?\d{8}\.pdf\.gz$", f["name"]) or "ranking" in f["name"]:
                try:
                    txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(gzip.open(fetch(f["url"], tmp / "pga.pdf.gz"), "rb").read())).pages)
                except Exception:
                    continue
                if "ranking" in f["name"]:
                    per = (re.search(r"(\d\d/\d\d/\d{4}) à (\d\d/\d\d/\d{4})", txt) or [""])[0]
                    rank += [(m.group(1), m.group(2).strip(), m.group(3), m.group(4), per) for m in re.finditer(r"(?m)^(\d\d\.\d{3}\.\d{3}) - (.+?) ([\d.]+) ([\d,]+ %)$", txt)]
                else:
                    for k, v in pga_exporters(txt).items():
                        exps[k] += [e for e in v if e not in exps[k]]
    except ImportError:
        pass
    if not calls and not rank:
        return 0
    def line(d):
        tons = d.get("Realizado") or d.get("Previsto") or ""
        ex = "; exporters: " + ", ".join(f"{e} ({t})" for e, t in exps.get(d["Programação"], [])) if exps.get(d["Programação"]) else ""
        return "; ".join(x for x in (d["Embarcação"] + (f" (IMO {d['IMO']})" if d.get("IMO") else ""), {"Imp": "import", "Exp": "export", "Imp/Exp": "import and export"}.get(d.get("Sentido"), d.get("Sentido", "")),
                                    (d.get("Mercadoria") or "").capitalize(), tons, ("berth " + d["Berço"]) if d.get("Berço") else "", ("agency " + d["Agência"]) if d.get("Agência") else "", ("operator " + d["Operador"]) if d.get("Operador") else "",
                                    ("arrived " + d["Chegada"]) if d.get("Chegada") else (("expected " + d["ETA"]) if d.get("ETA") else ""), ("berthed " + d["Atracação"]) if d.get("Atracação") else "",
                                    ("sailed " + (d.get("Desatracação") or d.get("Desatracacao"))) if (d.get("Desatracação") or d.get("Desatracacao")) else "", "status " + d["sec"].lower() + " on " + d["snap"], "programme " + d["Programação"]) if x) + ex
    slug = lambda v: re.sub(r"[^A-Z0-9]", "", __import__("unicodedata").normalize("NFKD", v).encode("ascii", "ignore").decode().upper())[:24]
    groups = collections.defaultdict(list)
    for d in calls.values():
        for kind, v in (("V", d["Embarcação"]), ("A", d.get("Agência", "")), ("O", d.get("Operador", ""))):
            if len(v) >= 2:
                groups[(kind, v)].append(d)
        for e, t in exps.get(d["Programação"], []):
            groups[("E", e)].append(d)
    lab = {"V": "Vessel calling at the Paraná ports", "A": "Shipping agency at the Paraná ports", "O": "Port operator / terminal at the Paraná ports", "E": "Grain exporter named in Paraná export-corridor line-up"}
    n = 0
    for (kind, v), ds in groups.items():
        ds = sorted({id(d): d for d in ds}.values(), key=lambda d: d["snap"] + d["Programação"], reverse=True)
        rid = "BRPGA" + kind + slug(v)
        prog = {d["Programação"] for d in ds}
        d0 = ds[0]
        sh.company("Brazil", {"id": rid, "n": v, "e": lab[kind], "s": f"{len(prog)} vessel call{'s' if len(prog) != 1 else ''} in the public line-up; latest: {d0['snap']}" + (f"; IMO {d0['IMO']}, {d0.get('DWT', '')} dwt" if kind == "V" and d0.get("IMO") else ""),
                             "k": ", ".join(list(dict.fromkeys((d.get("Mercadoria") or "").capitalize() for d in ds if d.get("Mercadoria")))[:6])[:160], "a": "Paranaguá / Antonina, Paraná", "x": X, "src": "Brazil Paraná ports vessel line-up (Portos do Paraná)"})
        sh.detail("Brazil", rid, {"kv": [[d["snap"] + " " + d["sec"].capitalize(), line(d)[:900]] for d in ds[:150]]})
        n += 1
    for root, name, kg, pct, per in rank:
        rid = "BRPGAR" + root.replace(".", "")
        sh.company("Brazil", {"id": rid, "n": name, "t": "CNPJ root " + root, "e": "Grain exporter (Paraná export corridor ranking)", "s": f"{int(kg.replace('.', '')) / 1000:,.0f} t shipped through the Paranaguá export corridor, {pct} of the total ({per})",
                             "a": "Paranaguá, Paraná", "x": "https://www.portosdoparana.pr.gov.br/Operacional/Pagina/Ranking-de-Exportadores-Corredor-de-Exportacoes", "src": "Brazil Paraná ports vessel line-up (Portos do Paraná)"})
        n += 1
    return n


def brazil_santos(sh, tmp):
    """Brazil: vessel calls at the Port of Santos from the port authority's public pages (expected, anchored, expected
    passenger ships), kept as dated snapshots: vessel, flag, IMO, shipping agency, loading or discharging, cargo, tonnes,
    voyage, DUV, terminal, arrival. Searchable by vessel and by shipping agency."""
    import collections, html as _h
    X = "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/"
    calls = {}
    for f in sorted((x for x in release_assets("br_santos-files") if re.search(r"(esperados|fundeados).*\.html\.gz$", x["name"])), key=lambda x: x["name"]):
        try:
            t = gzip.open(fetch(f["url"], tmp / "sts.html.gz"), "rb").read().decode("utf-8", "replace")
        except Exception:
            continue
        snap = (re.search(r"(\d{4}-\d\d-\d\d)", f["name"]) or [0, ""])[1]
        page = "anchored" if "fundeados" in f["name"] else ("expected (passenger)" if "passageiros" in f["name"] else "expected")
        x = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
        cell = lambda c: re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>", " / ", c)))).strip(" /")
        for tb in re.findall(r"(?is)<table[^>]*>(.*?)</table>", x):
            rows = [[cell(c) for c in re.split(r"(?i)</t[dh]>", r)[:-1]] for r in re.split(r"(?i)</tr>", tb)]
            hi = next((i for i, r in enumerate(rows[:3]) if r and r[0].startswith("Navio")), None)
            if hi is None:
                continue
            hd = [h.split(" / ")[0].strip() for h in rows[hi]]
            sec = rows[0][0] if hi and len(rows[0]) == 1 else ""
            for r in rows[hi + 1:]:
                if len(r) < len(hd) or not r[0]:
                    continue
                d = dict(zip(hd, r))
                d.update(sec=sec, snap=snap, page=page)
                k = (d.get("Viagem") or d["Navio"], d.get("Mercadoria") or d.get("Tipo") or "")
                old = calls.get(k) or {}
                calls[k] = {**{a: b for a, b in old.items() if b}, **{a: b for a, b in d.items() if b}}
    if not calls:
        return 0
    def line(d):
        w = d.get("Peso") or ""
        return "; ".join(v for v in (d["Navio"] + (f" (IMO {d['IMO'].lstrip('0')})" if d.get("IMO") else ""), ("flag " + d["Bandeira"].title()) if d.get("Bandeira") else "",
                                    {"EMB": "loading", "DESC": "discharging", "EMB / DESC": "loading and discharging"}.get(d.get("Operaç", ""), d.get("Operaç", "")), (d.get("Mercadoria") or d.get("Tipo") or "").capitalize(),
                                    (w + " t") if w and w != "0" else "", ("terminal " + d["Terminal"]) if d.get("Terminal") else "", ("agency " + d["Agência"]) if d.get("Agência") else "",
                                    {"Long": "long-haul", "Cabo": "coastal", "Cab": "coastal"}.get(d.get("Nav", ""), ""), ("arrival " + d["Cheg/Arrival"]) if d.get("Cheg/Arrival") else "",
                                    ("voyage " + d["Viagem"].replace(" / ", "/")) if d.get("Viagem") else "", ("DUV " + d["DUV"]) if d.get("DUV") and d["DUV"] != "0" else "", d["page"] + " on " + d["snap"]) if v)
    slug = lambda v: re.sub(r"[^A-Z0-9]", "", __import__("unicodedata").normalize("NFKD", v).encode("ascii", "ignore").decode().upper())[:28]
    groups = collections.defaultdict(list)
    for d in calls.values():
        groups[("V", d["Navio"])].append(d)
        if len(d.get("Agência") or "") >= 3:
            groups[("A", d["Agência"])].append(d)
    lab = {"V": "Vessel calling at the Port of Santos", "A": "Shipping agency at the Port of Santos"}
    for (kind, v), ds in groups.items():
        ds.sort(key=lambda d: d["snap"] + (d.get("Viagem") or ""), reverse=True)
        d0 = ds[0]
        rid = "BRSTS" + kind + slug(v)
        sh.company("Brazil", {"id": rid, "n": v, "e": lab[kind], "s": f"{len(ds)} vessel call{'s' if len(ds) != 1 else ''} listed by the port authority; latest: {d0['snap']}" + (f"; IMO {d0['IMO'].lstrip('0')}, flag {d0.get('Bandeira', '').title()}" if kind == "V" and d0.get("IMO") else ""),
                             "k": ", ".join(list(dict.fromkeys((d.get("Mercadoria") or d.get("Tipo") or "").capitalize() for d in ds if d.get("Mercadoria") or d.get("Tipo")))[:6])[:160], "a": "Santos, São Paulo", "x": X + "navios-esperados-carga/", "src": "Brazil Port of Santos vessel calls (port authority)"})
        sh.detail("Brazil", rid, {"kv": [[d["snap"] + " " + ((d.get("sec") or "").capitalize() or d["page"]), line(d)[:900]] for d in ds[:150]]})
    return len(groups)


UY_TIPOS = ("BALIZADOR", "BARCAZA", "BUQUE TANQUE", "CABLERO", "CABOTAJE", "CARGA GENERAL", "CIENTIFICO", "CONTENEDORES", "CRUCERO", "DE GUERRA", "DIQUE", "DRAGA", "EMBAR.DEPORTIVA", "FLUVIAL PASAJEROS", "GANGUL", "GRANELERO",
            "GRÚA FLOTANTE", "LANCHA", "OFFSHORE", "PESCA CONGELADA", "PESQUERO", "PETROLERO", "PONTON", "REEFER", "REMOLCADOR", "RO-RO", "TRAFICO BAHIA")


def uy_arribos(text):
    """Text of an ANP 'Consulta de arribos' listing -> dicts (port, type, agent, call number, voyage, vessel, manifest, arrival, departure)."""
    out, port = [], ""
    rx = re.compile(r"^(" + "|".join(re.escape(t) for t in sorted(UY_TIPOS, key=len, reverse=True)) + r") (.*?)(20\d{6}) (\d+?)(\d\d/\d\d/\d{4})? (.+?) (20\d\d) (\d+?)(\d\d/\d\d/\d{4})$")
    for l in text.splitlines():
        l = l.strip()
        m = re.match(r"Puerto de (.+)$", l)
        if m:
            port = m.group(1).strip().title()
            continue
        m = rx.match(l)
        if m:
            out.append({"port": port, "type": m.group(1).capitalize(), "agent": re.sub(r"\s+", " ", m.group(2)).strip(), "call": m.group(3), "voy": m.group(4), "dep": m.group(5) or "", "vessel": m.group(6).strip(), "man": f"{m.group(7)}/{m.group(8)}", "arr": m.group(9)})
    return out


def uruguay_anp_arribos(sh, tmp):
    """Uruguay: vessel arrivals at the ports run by the port authority (ANP: Montevideo, Nueva Palmira, Fray Bentos,
    Paysandú, Juan Lacaze, Salto, La Paloma) from its public arrivals query: vessel, type, shipping agent, call and
    manifest numbers, arrival and departure dates. Searchable by vessel and by shipping agent."""
    import collections
    X = "https://www.anp.com.uy/es/inicio/puertos/montevideo/sistemas/consultas-sobre-arribos/consulta-de-arribos"
    calls = {}
    for f in sorted((x for x in release_assets("uy_anp_arribos-files") if x["name"].endswith(".txt.gz") and "detalle" not in x["name"]), key=lambda x: x["name"]):
        try:
            t = gzip.open(fetch(f["url"], tmp / "uy_anp.txt.gz"), "rt", encoding="utf-8").read()
        except Exception:
            continue
        for d in uy_arribos(t):
            calls[(d["call"], d["voy"], d["vessel"])] = d
    if not calls:
        return 0
    det = {}
    for f in (x for x in release_assets("uy_anp_arribos-files") if "detalle" in x["name"] and x["name"].endswith(".jsonl.gz")):
        try:
            for l in gzip.open(fetch(f["url"], tmp / "uy_anp_d.jsonl.gz"), "rt", encoding="utf-8"):
                r = json.loads(l)
                det[(r["call"], r["voy"])] = r
        except Exception:
            continue
    for k, d in calls.items():
        d["det"] = det.get((k[0], k[1])) or {}
    iso = lambda d: "-".join(reversed(d.split("/"))) if d else ""
    slug = lambda v: re.sub(r"[^A-Z0-9]", "", __import__("unicodedata").normalize("NFKD", v).encode("ascii", "ignore").decode().upper())[:28]
    line = lambda d: "; ".join(x for x in (d["vessel"], d["type"], "port " + d["port"], "agent " + d["agent"] if d["agent"] else "", "arrival " + d["arr"], ("departure " + d["dep"]) if d["dep"] else "", "call " + d["call"] + "/" + d["voy"], "manifest " + d["man"],
                                     ("flag " + d["det"]["flag"].title()) if d["det"].get("flag") else "", ("call sign " + d["det"]["sign"]) if d["det"].get("sign") else "", ("berth " + ", ".join(d["det"]["berths"][:3])) if d["det"].get("berths") else "",
                                     ("from " + "; ".join(d["det"]["prev"][:3])) if d["det"].get("prev") else "", ("to " + "; ".join(d["det"]["next"][:3])) if d["det"].get("next") else "") if x)
    groups = collections.defaultdict(list)
    for d in calls.values():
        groups[("V", d["vessel"])].append(d)
        if len(d["agent"]) >= 3:
            groups[("A", d["agent"])].append(d)
    for (kind, v), ds in groups.items():
        ds.sort(key=lambda d: iso(d["arr"]), reverse=True)
        ports = collections.Counter(d["port"] for d in ds)
        rid = "UYANP" + kind + slug(v)
        sh.company("Uruguay", {"id": rid, "n": v, "e": "Vessel calling at Uruguayan ports (ANP)" if kind == "V" else "Shipping agent at Uruguayan ports (ANP)",
                               "s": f"{len(ds)} port call{'s' if len(ds) != 1 else ''} between {iso(ds[-1]['arr'])} and {iso(ds[0]['arr'])}: " + ", ".join(f"{p} {n}" for p, n in ports.most_common(5)) + (f"; {ds[0]['type'].lower()}" if kind == "V" else ""),
                               "k": ", ".join(t for t, _ in collections.Counter(d["type"] for d in ds).most_common(5)) if kind == "A" else "", "a": ", ".join(p for p, _ in ports.most_common(3)), "x": X, "src": "Uruguay port arrivals (ANP consulta de arribos)"})
        sh.detail("Uruguay", rid, {"kv": [[iso(d["arr"]) + " " + d["port"], line(d)] for d in ds[:200]]})
    return len(groups)


def chile_sanantonio(sh, tmp):
    """Chile: Port of San Antonio, from its port community system's public data: every port-usage request (vessel, IMO,
    flag, shipping agency, shipping line, service, terminal and berth, previous and next port, ETA/ETD, cargo operations
    and quantities) and the port's register of companies (exporters, customs agencies, carriers, shipping agencies...) with
    RUT, address and category. Searchable by vessel, agency, line and company."""
    import collections
    a = release_assets("cl_sanantonio-files")
    X = "https://eps-hmi.pcspuertosanantonio.cl/information/ship-trail/public"
    load = lambda f: json.load(gzip.open(fetch(f["url"], tmp / "cl_sai.json.gz"), "rt", encoding="utf-8"))
    reqs = {}
    for f in sorted((x for x in a if "_requests_" in x["name"]), key=lambda x: ("current" in x["name"], x["name"])):
        try:
            d = load(f)
        except Exception:
            continue
        for r in d if isinstance(d, list) else d.get("content") or []:
            p = r.get("portUsageRequestDto") or {}
            if p.get("id") and (p.get("ship") or {}).get("name"):
                reqs[p["id"]] = r
    nm = lambda o: ((o or {}).get("businessName") or (o or {}).get("name") or (o or {}).get("description") or "").strip()
    LT = {"CONTENE": "containers", "GRLIQ": "liquid bulk", "GRSOL": "dry bulk", "FRACC": "break bulk", "VEHIC": "vehicles"}
    def line(r):
        p = r["portUsageRequestDto"]; sp = p["ship"]
        loc = (r.get("assignedLocationDto") or [{}])[0]
        ops = "; ".join(x for x in (" ".join(y for y in (nm(o.get("operationType")).lower(), LT.get(nm(o.get("loadType")), nm(o.get("loadType")).lower()), f"{o['quantity']:,.0f}" if isinstance(o.get("quantity"), (int, float)) and o["quantity"] else "") if y) for o in r.get("operations") or []) if x)
        return "; ".join(x for x in (sp["name"] + (f" (IMO {sp['imo']})" if sp.get("imo") else ""), ("flag " + nm(sp.get("country")).title()) if sp.get("country") else "", nm(sp.get("shipType")).capitalize(),
                                    ("agency " + nm(p.get("shippingAgency"))) if p.get("shippingAgency") else "", ("line " + nm(p.get("shippingCompany"))) if p.get("shippingCompany") else "", ("service " + nm(p.get("serviceType"))) if p.get("serviceType") else "",
                                    ("terminal " + nm(p.get("terminal"))) if p.get("terminal") else "", nm(loc.get("assignedLocation")), ("from " + nm(p.get("previousPort")).title()) if p.get("previousPort") else "", ("to " + nm(p.get("nextPort")).title()) if p.get("nextPort") else "",
                                    ("ETA " + p["eta"][:16].replace("T", " ")) if p.get("eta") else "", ("ETD " + p["etd"][:16].replace("T", " ")) if p.get("etd") else "", ("operations: " + ops) if ops else "", ("voyage " + str(p["travelNumber"])) if p.get("travelNumber") else "",
                                    ("request " + p["supNumber"]) if p.get("supNumber") else "", nm(p.get("status")).lower()) if x)
    slug = lambda v: re.sub(r"[^A-Z0-9]", "", __import__("unicodedata").normalize("NFKD", v).encode("ascii", "ignore").decode().upper())[:28]
    groups = collections.defaultdict(list)
    for r in reqs.values():
        p = r["portUsageRequestDto"]
        groups[("V", p["ship"]["name"].strip())].append(r)
        for kind, o in (("A", p.get("shippingAgency")), ("L", p.get("shippingCompany"))):
            if len(nm(o)) >= 2:
                groups[(kind, nm(o))].append(r)
    lab = {"V": "Vessel calling at the Port of San Antonio", "A": "Shipping agency at the Port of San Antonio", "L": "Shipping line at the Port of San Antonio"}
    n = 0
    for (kind, v), rs in groups.items():
        rs.sort(key=lambda r: r["portUsageRequestDto"].get("eta") or "", reverse=True)
        p0 = rs[0]["portUsageRequestDto"]
        rid = "CLSAI" + kind + slug(v)
        sh.company("Chile", {"id": rid, "n": v, "e": lab[kind], "s": f"{len(rs)} port call{'s' if len(rs) != 1 else ''} at San Antonio; latest ETA {(p0.get('eta') or '')[:10]}" + (f"; IMO {p0['ship'].get('imo')}, flag {nm(p0['ship'].get('country')).title()}" if kind == "V" and p0["ship"].get("imo") else ""),
                             "a": "San Antonio, Valparaíso Region", "x": X, "src": "Chile Port of San Antonio vessel calls and port companies (port community system)"})
        sh.detail("Chile", rid, {"kv": [[(r["portUsageRequestDto"].get("eta") or "")[:10], line(r)[:900]] for r in rs[:200]]})
        n += 1
    for f in (x for x in a if x["name"].endswith("_companies.json.gz")):
        d = load(f)
        for c in d if isinstance(d, list) else d.get("content") or []:
            name = (c.get("businessName") or c.get("shortName") or "").strip()
            if len(name) < 3:
                continue
            idt, idv = nm({"name": (c.get("identifierType") or {}).get("elementCode")}), (c.get("identifier") or "").strip()
            addr = (c.get("address") or "").strip()
            sh.company("Chile", {"id": f"CLSAIC{c.get('id')}", "n": name, "t": f"{idt or 'ID'} {idv}" if idv else "", "e": "Company on the Port of San Antonio register: " + (nm(c.get("companyCategorie")) or nm(c.get("companyType"))).capitalize(),
                                 "s": "; ".join(x for x in (nm(c.get("companyType")).capitalize(), nm(c.get("companyStatus")), nm(c.get("country")).title()) if x), "a": "" if addr.upper() in ("FALSE", "TRUE", "") else addr, "x": X,
                                 "src": "Chile Port of San Antonio vessel calls and port companies (port community system)"})
            n += 1
    return n


def brazil_aneel(sh, tmp):
    """Brazil: the power regulator's open data (ANEEL): every sector agent (generation, transmission, distribution,
    trading) with CNPJ; every power plant with type, fuel, capacity, phase and its owners with their percentages; and the
    declared ownership chain of each agent (who owns whom, with percentage and CPF/CNPJ as published), latest full quarter."""
    import collections, csv
    assets = release_assets("br_aneel-files")
    def rows(part):
        a = sorted((x for x in assets if part in x["name"] and x["name"].endswith(".csv.gz")), key=lambda x: x["name"])
        if not a:
            return []
        return csv.DictReader(io.TextIOWrapper(gzip.open(fetch(a[-1]["url"], tmp / f"aneel_{part[:8]}.csv.gz"), "rb"), encoding="utf-8-sig", errors="replace"), delimiter=";")
    fmt = lambda c: f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}" if len(c) == 14 else c
    X = "https://dadosabertos.aneel.gov.br/"
    n = 0
    for r in rows("agentes-setor-eletrico"):
        c = re.sub(r"\D", "", r.get("NumCnpj") or ""); name = (r.get("NomRazaoSocial") or "").strip(" '")
        if not c or len(name) < 3:
            continue
        acts = [l for k, l in (("IdcGeracao", "generation"), ("IdcTransmissao", "transmission"), ("IdcDistribuicao", "distribution"), ("IdcComercializacao", "trading")) if r.get(k) == "1"]
        sh.company("Brazil", {"id": "BRANEEL" + c, "n": name, "t": "CNPJ " + fmt(c), "e": "Power sector agent (ANEEL)", "s": ("Active" if r.get("IdcAtivo") == "A" else "Inactive") + ("; " + ", ".join(acts) if acts else ""),
                              "h": ("Short name " + r["SigPessoa"]) if r.get("SigPessoa") else "", "x": X + "dataset/agentes-do-setor-eletrico", "src": "Brazil power sector agents, plants and ownership chains (ANEEL)"})
        n += 1
    seen = set()
    for r in rows("siga-empreendimentos-geracao.csv"):
        ceg = r.get("CodCEG") or ""; name = (r.get("NomEmpreendimento") or "").strip()
        if not ceg or ceg in seen or len(name) < 1:
            continue
        seen.add(ceg)
        owners = (r.get("DscPropriRegimePariticipacao") or "").strip()
        kw = (r.get("MdaPotenciaOutorgadaKw") or "").split(",")[0]
        desc = "; ".join(x for x in (r.get("SigTipoGeracao"), r.get("DscOrigemCombustivel"), r.get("NomFonteCombustivel")) if x)
        rid = "BRUSINA" + re.sub(r"\W", "", ceg)
        sh.company("Brazil", {"id": rid, "n": name + " (power plant " + ceg + ")", "e": "Power plant (ANEEL generation register)", "s": "; ".join(x for x in ((r.get("DscFaseUsina") or ""), (f"{int(kw):,} kW granted") if kw.isdigit() else "", ("operating since " + r["DatEntradaOperacao"]) if r.get("DatEntradaOperacao") else "") if x),
                              "k": desc[:160], "a": ", ".join(x.strip() for x in (r.get("DscMuninicpios") or "", r.get("SigUFPrincipal") or "") if x.strip())[:200], "o": owners[:1500], "h": ("Grant: " + (r.get("DscTipoOutorga") or "") + ((", valid to " + r["DatFimVigencia"]) if r.get("DatFimVigencia") else "")),
                              "x": X + "dataset/siga-sistema-de-informacoes-de-geracao-da-aneel", "src": "Brazil power sector agents, plants and ownership chains (ANEEL)"})
        for m in re.finditer(r"([\d.,]+)%\s+para\s+(.+?)\s*\(([A-Z]+)\)(?:;|$)", owners):
            sh.person("Brazil", {"n": m.group(2).strip(), "r": f"Owner of power plant, {m.group(1)}% ({m.group(3)}): {desc}; {(int(kw) if kw.isdigit() else 0):,} kW; {r.get('DscFaseUsina') or ''}", "co": name + " (" + ceg + ")", "x": X + "dataset/siga-sistema-de-informacoes-de-geracao-da-aneel"})
        n += 1
    per = collections.Counter(); data = []
    for r in rows("composicao-societaria"):
        k = (r.get("AnoExercicio") or "", r.get("IdcTrimestreFormulario") or "")
        per[k] += 1; data.append((k, r))
        if len(data) > 400000:                               # keep memory flat: only the two newest periods seen so far matter
            top = set(sorted(per)[-3:]); data = [d for d in data if d[0] in top]
    if per:
        big = max(per.values()); latest = max(k for k, v in per.items() if v > big * 0.3)
        seen = set()
        for k, r in data:
            if k != latest or (r.get("NumNivelCadeiaSocietaria") or "0") == "0":
                continue
            nm = (r.get("NomRazaoSocialSocio") or "").strip(); par = (r.get("NomRazSocPaiCadeiaSocietaria") or "").strip()
            d = (r.get("NumCPFCNPJSocio"), r.get("NumCPFCNPJPaiCadeiaSocietaria"))
            if len(nm) < 3 or not par or d in seen:
                continue
            seen.add(d)
            flags = [l for f, l in (("IdcPessoaEstrangeira", "foreign person"), ("IdcEmpresaEstrangeira", "foreign company"), ("IdcGoverno", "government"), ("IdcFundacao", "foundation"), ("IdcEspolio", "estate")) if (r.get(f) or "").upper().startswith("S")]
            num = re.sub(r"\D", "", r.get("NumCPFCNPJSocio") or "")
            sh.person("Brazil", {"n": nm, "r": "; ".join(x for x in (f"Shareholder of a company in a power-sector ownership chain: {r.get('PctParticipacaoNivelAcima') or '?'}%", (r.get("DscTipoCadeiaSocietaria") or "").lower(), (r.get("DscTipoSociedade") or "").lower(), ", ".join(flags),
                                                           ((("CNPJ " + fmt(num)) if len(num) == 14 else ("CPF " + (r.get("NumCPFCNPJSocio") or ""))) if num or r.get("NumCPFCNPJSocio") else ""), f"ANEEL filing {latest[0]} Q{latest[1]}, level {r.get('NumNivelCadeiaSocietaria')}") if x),
                                 "co": par, "t": ("CNPJ " + fmt(re.sub(r"\D", "", r.get("NumCPFCNPJPaiCadeiaSocietaria") or ""))) if r.get("NumCPFCNPJPaiCadeiaSocietaria") else "", "x": X + "dataset/composicao-societaria"})
            n += 1
    return n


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
            g = IGJ_BY_CUIT.get(cuit) or RNS_BY_CUIT.get(cuit)
            if g:  # already in the IGJ or national register: add the tax details to that record
                g["s"] = " · ".join(x for x in [g["s"], IVA.get(iva, ""), "employer" if emp == "S" else ""] if x)
                n += 1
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
                r = by[rut] = {"id": "CL" + rut, "n": "", "t": rut, "s": "", "k": "", "a": "", "f": "", "acts": [], "x": "https://www.registrodeempresasysociedades.cl/BuscarActuaciones2.aspx"}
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
        r["h"] = "Acts in the Register of Companies and Partnerships: " + "; ".join(sorted(r.pop("acts")))
    n_sii = chile_sii(by, tmp)
    for r in by.values():
        sh.company("Chile", r)
    return len(by)


SII_BAND = {"1": "no sales or no information"} | {str(i): "micro" for i in (2, 3, 4)} | {str(i): "small" for i in (5, 6, 7)} | {str(i): "medium" for i in (8, 9)} | {str(i): "large" for i in (10, 11, 12, 13)}


def chile_sii(by, tmp):
    """Chile's tax office (SII) lists of legal entities: every company with its type, start and end of activities, sales
    band, number of employees, equity band, all registered activities, fiscal address and branches. Joined on the RUT;
    companies not in the Register of Companies and Partnerships are added."""
    assets = {}
    for a in release_assets("cl_sii-files"):
        key = re.sub(r"^\d{4}-\d{2}-\d{2}_[0-9a-f]+_", "", a["name"])
        if key not in assets or a["name"] > assets[key]["name"]:
            assets[key] = a
    if "PUB_NOMBRES_PJ.zip" not in assets:
        return 0
    def lines(key, member=None):
        z = zipfile.ZipFile(fetch(assets[key]["url"], tmp / ("sii_" + key)))
        name = member or next(n for n in z.namelist() if not n.startswith("CODIGO"))
        with z.open(name) as fh:
            rd = io.TextIOWrapper(fh, encoding="utf-8", errors="replace", newline="")
            head = rd.readline().rstrip("\r\n").split("\t")
            for line in rd:
                yield dict(zip(head, line.rstrip("\r\n").split("\t")))
    ruts = {}
    z = zipfile.ZipFile(fetch(assets["PUB_NOMBRES_PJ.zip"]["url"], tmp / "sii_nombres.zip"))
    sub = {}
    with z.open("CODIGO_TIPO_SUBTIPO_.txt") as fh:
        for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
            f = line.rstrip("\r\n").split("\t")
            if len(f) >= 3 and f[0].isdigit():
                sub[f[0]] = f"{f[1].capitalize()} ({f[2].lower()})"
    for r in lines("PUB_NOMBRES_PJ.zip", "PUB_NOMBRES_PJ.txt"):
        rut, dv = r.get("RUT", ""), r.get("DV", "")
        if not rut or "PRUEBA" in (r.get("RAZON_SOCIAL") or ""):
            continue
        key = f"{rut}-{dv}"
        e = by.get(key)
        if not e:
            e = by[key] = {"id": "CL" + key, "n": (r.get("RAZON_SOCIAL") or "").strip(), "t": key, "s": "", "k": "", "a": "", "f": "", "h": "",
                           "x": "https://www.registrodeempresasysociedades.cl/BuscarActuaciones2.aspx"}
        e["k"] = sub.get(r.get("COD_SUBTIPO", ""), e["k"])
        if r.get("FECHA_TG_VIG"):
            e["s"] = f"Ceased activities {r['FECHA_TG_VIG']}"
        e["src"] = "SII (Chilean tax office) lists of legal entities" + ("; Register of Companies and Partnerships" if e.get("h") else "")
        ruts[rut] = key
    # latest year: size, employees, equity band, main activity, location
    years = sorted(k for k in assets if re.match(r"PUB_EMPRESAS_PJ_\d{4}\.zip$", k))
    if years:
        for r in lines(years[-1]):
            key = ruts.get(r.get("RUT", ""))
            if not key:
                continue
            e = by[key]
            band = SII_BAND.get(r.get("Tramo según ventas", ""), "")
            extra = [f"{r.get('Año comercial', '')}: sales band {r.get('Tramo según ventas', '')} ({band})" if band else "",
                     f"{r['Número de trabajadores dependie']} employees" if r.get("Número de trabajadores dependie") else "",
                     f"equity band {r['Tramo capital propio positivo']}" if r.get("Tramo capital propio positivo") else "",
                     f"negative equity band {r['Tramo capital propio negativo']}" if r.get("Tramo capital propio negativo") else "",
                     f"tax regime {r['OTROS_REGIMENES']}" if r.get("OTROS_REGIMENES") else ""]
            e["s"] = " · ".join(x for x in [e["s"], *extra] if x)
            if not e.get("f") and r.get("Fecha primera inscripción de ac"):
                e["f"] = r["Fecha primera inscripción de ac"]
            loc = ", ".join(x.title() for x in [r.get("Comuna", ""), r.get("Región", "")] if x)
            if loc and not e["a"]:
                e["a"] = loc
            e["_sector"] = " / ".join(x.capitalize() for x in [r.get("Rubro económico", ""), r.get("Subrubro económico", "")] if x)
    if "PUB_NOM_ACTECOS.zip" in assets:
        for r in lines("PUB_NOM_ACTECOS.zip"):
            key = ruts.get(r.get("RUT", ""))
            if key:
                e = by[key]
                a = e.setdefault("_act", [])
                if len(a) < 15:
                    a.append(f"{(r.get('DESC. ACTIVIDAD ECONOMICA') or '').capitalize()} ({r.get('CODIGO ACTIVIDAD', '')}, since {r.get('FECHA', '')})")
    if "PUB_NOM_DIRECCIONES.zip" in assets:
        for member in ("PUB_NOM_DOMICILIO.txt", "PUB_NOM_SUCURSAL.txt"):
            for r in lines("PUB_NOM_DIRECCIONES.zip", member):
                key = ruts.get(r.get("RUT", ""))
                if not key or r.get("VIGENCIA") != "S":
                    continue
                e = by[key]
                ad = ", ".join(x.strip().title() for x in [" ".join(x for x in [r.get("CALLE", ""), r.get("NUMERO", ""), r.get("BLOQUE", ""), r.get("DEPARTAMENTO", "")] if x),
                                                            r.get("VILLA_POBLACION", ""), r.get("CIUDAD", ""), r.get("COMUNA", ""), r.get("REGION", "")] if x and x.strip())
                if member.endswith("DOMICILIO.txt"):
                    e["a"] = f"Fiscal address: {ad}"
                else:
                    b = e.setdefault("_br", [])
                    if len(b) < 10:
                        b.append(ad)
    for key in ruts.values():
        e = by[key]
        parts = [e.get("h", ""), f"Sector: {e.pop('_sector')}" if e.get("_sector") else "",
                 "Registered activities: " + "; ".join(e.pop("_act")) if e.get("_act") else "",
                 "Branches: " + "; ".join(e.pop("_br")) if e.get("_br") else ""]
        e.pop("_sector", None); e.pop("_act", None); e.pop("_br", None)
        e["h"] = " · ".join(x for x in parts if x)
    return len(ruts)


def co_contracts(tmp, nits):
    """Colombia: SECOP II contracts (2023 on) won by each company, by NIT: number and value by year, the most recent
    contracts, and the legal representatives the contracts name."""
    man = DATA / "co_secop2_contracts" / "manifest.json"
    if not man.exists():
        return {}
    assets = {}
    for y in range(2023, 2031):
        try:
            assets.update({a["name"]: a["url"] for a in release_assets(f"co_secop2_contracts-{y}")})
        except Exception:
            pass
    won = {}
    for month, m in sorted(json.loads(man.read_text()).get("months", {}).items()):
        url = assets.get(m.get("asset", ""))
        if not url:
            continue
        try:
            fh = gzip.open(fetch(url, tmp / "cosecop.csv.gz"), "rt", encoding="utf-8", errors="replace")
            for r in csv.DictReader(fh):
                if (r.get("tipodocproveedor") or "").strip().upper() != "NIT":
                    continue
                nit = re.sub(r"\D", "", r.get("documento_proveedor") or "")
                if nit not in nits:
                    nit = nit[:-1] if nit[:-1] in nits else ""  # sometimes written with the check digit
                if not nit:
                    continue
                try:
                    val = float(r.get("valor_del_contrato") or 0)
                except ValueError:
                    val = 0
                d = (r.get("fecha_de_firma") or "")[:10]
                w = won.setdefault(nit, {"y": {}, "last": [], "reps": {}})
                y = w["y"].setdefault(d[:4] or "?", [0, 0])
                y[0] += 1; y[1] += val
                u = re.search(r"noticeUID=([A-Z0-9.]+)", r.get("urlproceso") or "")  # the app rebuilds the SECOP link from it
                w["last"].append([d, (r.get("nombre_entidad") or "").strip(), round(val), (r.get("objeto_del_contrato") or r.get("descripcion_del_proceso") or "").strip()[:120], u.group(1) if u else ""])
                if len(w["last"]) > 40:
                    w["last"].sort(reverse=True); del w["last"][12:]
                rl = (r.get("nombre_representante_legal") or "").strip()
                if rl and rl.lower() not in ("no definido", "sin descripcion", "no aplica") and len(rl) > 4:
                    w["reps"][rl] = max(w["reps"].get(rl, ""), d)
        except Exception as ex:
            print("co_secop", month, ex)
    for w in won.values():
        w["last"].sort(reverse=True); del w["last"][12:]
    return won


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
                d8 = lambda v: f"{v[:4]}-{v[4:6]}-{v[6:8]}" if v and len(v) == 8 and v.isdigit() and v != "99991231" else ("indefinite" if v == "99991231" else (v or ""))
                acts = " · ".join(f"CIIU {c}" for c in [row.get("cod_ciiu_act_econ_pri"), row.get("cod_ciiu_act_econ_sec")] if c and c.strip("0"))
                rl = (row.get("representante_legal") or "").strip()
                rec = {"id": "CO" + (nit or key), "n": row["razon_social"].strip() + (f" ({row['sigla'].strip()})" if (row.get("sigla") or "").strip() else ""),
                       "t": f"NIT {nit}" + (f"-{dv}" if dv else "") if nit else "",
                       "s": " · ".join(x for x in [(row.get("estado_matricula") or "").capitalize(), f"last renewed {row['ultimo_ano_renovado']}" if row.get("ultimo_ano_renovado") not in (None, "", "0") else "",
                                                   f"renewal date {d8(row.get('fecha_renovacion'))}" if row.get("fecha_renovacion") else "", f"cancelled {d8(row.get('fecha_cancelacion'))}" if (row.get("fecha_cancelacion") or "").strip("0") else ""] if x),
                       "k": " · ".join(x for x in [(row.get("organizacion_juridica") or "").capitalize(), (row.get("tipo_sociedad") or "").capitalize(), (row.get("categoria_matricula") or "").capitalize()] if x),
                       "a": f"Chamber of commerce of {(row.get('camara_comercio') or '').title()}, registration no. {row.get('matricula') or ''}",
                       "f": d8(fm), "x": "https://www.rues.org.co/",
                       "src": "RUES (Colombian chambers of commerce), via datos.gov.co",
                       "o": f"{rl} (Legal representative)" if rl else "",
                       "h": " · ".join(x for x in [f"Economic activity: {acts}" if acts else "", f"Valid until: {d8(row.get('fecha_vigencia'))}" if row.get("fecha_vigencia") else "",
                                                   f"Register entry updated {(row.get('fecha_actualizacion') or '')[:10]}" if row.get("fecha_actualizacion") else "",
                                                   "Registered as a public-procurement bidder" if (row.get("inscripcion_proponente") or "").strip("0") else ""] if x)}
                sh.company("Colombia", rec)
                if rl:
                    sh.person("Colombia", {"n": rl, "r": "Legal representative", "co": rec["n"], "t": rec["t"], "x": rec["x"]})
                n += 1
    try:
        nits = {r["id"][2:] for (c, _), recs in sh.co.items() if c == "Colombia" for r in recs if r["id"][2:].isdigit()}
        won = co_contracts(tmp, nits)
    except Exception as ex:
        print("co_contracts", ex); won = {}
    for (c, _), recs in sh.co.items():
        if c != "Colombia":
            continue
        for rec in recs:
            w = won.get(rec["id"][2:])
            if not w:
                continue
            tot = sum(v[0] for v in w["y"].values()); amt = sum(v[1] for v in w["y"].values())
            rec["h"] = " · ".join(x for x in (rec.get("h"), f"Public contracts (SECOP II, 2023 on): {tot:,} worth COP {amt:,.0f}") if x)
            sh.detail("Colombia", rec["id"], {"ct": {"sum": [[y, v[0], round(v[1])] for y, v in sorted(w["y"].items(), reverse=True)], "last": w["last"]}})
            have = {_pkey(p.split(" (")[0]) for p in (rec.get("o") or "").split("; ") if p}
            for rl, d in sorted(w["reps"].items(), key=lambda x: x[1], reverse=True)[:10]:
                if _pkey(rl) in have:
                    continue
                have.add(_pkey(rl))
                role = f"Legal representative (named in SECOP II contracts, latest {d})" if d else "Legal representative (named in SECOP II contracts)"
                rec["o"] = "; ".join(x for x in (rec.get("o"), f"{rl} ({role})") if x)
                sh.person("Colombia", {"n": rl, "r": role, "co": rec["n"], "t": rec["t"], "x": rec["x"]})
    return n


PY_DNCP = "https://www.contrataciones.gov.py/buscador/proveedores.html"


def paraguay_dncp(tmp):
    """Paraguay: suppliers in DNCP procurement data (OCDS, via the Open Contracting Partnership registry): legal type, address,
    sectors, the contact names each supplier gave (for companies usually owners, directors or representatives) and awards.
    Emails and phone numbers are kept as the register publishes them."""
    sup = {}
    for a in sorted((x for x in release_assets("py_ocds-files") if x["name"].endswith(".jsonl.gz")), key=lambda x: x["name"]):
        try:
            fh = gzip.open(fetch(a["url"], tmp / "py_ocds.jsonl.gz"), "rt", encoding="utf-8", errors="replace")
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                won = {}
                for aw in d.get("awards") or []:
                    if (aw.get("status") or "active") not in ("active", "pending"):
                        continue
                    v = (aw.get("value") or {}).get("amount") or 0
                    for s_ in aw.get("suppliers") or []:
                        won.setdefault(s_.get("id"), []).append(v)
                for pt in d.get("parties") or []:
                    roles = set(pt.get("roles") or [])
                    if not roles & {"supplier", "tenderer", "payee", "notifiedSupplier", "candidate", "subcontractor"}:
                        continue
                    ide = pt.get("identifier") or {}
                    if ide.get("scheme") != "PY-RUC" or not ide.get("id"):
                        continue
                    ruc = ide["id"].split("-")[0].strip()
                    e = sup.setdefault(ruc, {"n": "", "dv": "", "type": "", "addr": "", "loc": "", "cats": set(), "contacts": set(), "awards": 0, "amount": 0.0, "tenders": set()})
                    e["n"] = (ide.get("legalName") or pt.get("name") or e["n"]).strip()
                    e["dv"] = ide["id"].split("-")[1] if "-" in ide["id"] else e["dv"]
                    det = pt.get("details") or {}
                    e["type"] = det.get("legalEntityTypeDetail") or e["type"]
                    for c in det.get("categories") or []:
                        if len(e["cats"]) < 8 and c.get("name"):
                            e["cats"].add(c["name"].strip())
                    ad = pt.get("address") or {}
                    loc = ", ".join(x for x in [(ad.get("locality") or "").strip().title(), (ad.get("region") or "").strip()] if x)
                    if loc:
                        e["loc"] = loc
                        e["addr"] = ", ".join(x for x in [(ad.get("streetAddress") or "").strip(), loc] if x)
                    cp = pt.get("contactPoint") or {}
                    for fld, key in (("email", "mail"), ("telephone", "tel")):
                        val = (cp.get(fld) or "").strip()
                        if val and len(e.setdefault(key, set())) < 6:
                            e[key].add(val)
                    cn = ((pt.get("contactPoint") or {}).get("name") or "").strip()
                    if cn and len(e["contacts"]) < 40:
                        for nm in re.split(r"\s*-\s+|\s+-\s*|\s*,\s+|;|/|\s+[yY]\s+(?=[A-ZÁÉÍÓÚÑ]{2,}\s)", cn):
                            nm = re.sub(r"^(SR\.?|SRA\.?|LIC\.?|ING\.?|ABOG\.?|DR\.?|DRA\.?|ARQ\.?)\s+", "", nm.strip(" .,"), flags=re.I).strip()
                            nm = re.sub(r"\s+", " ", nm)
                            if len(nm) > 5 and len(nm.split()) >= 2 and not re.search(r"\d|@", nm):
                                e["contacts"].add(nm.upper())
                    if d.get("ocid"):
                        if len(e["tenders"]) < 100000:
                            e["tenders"].add(d["ocid"])
                    for v in won.get(pt.get("id"), []):
                        e["awards"] += 1
                        try:
                            e["amount"] += float(v)
                        except (TypeError, ValueError):
                            pass
        except Exception as ex:
            print("py_ocds", a["name"], ex)
    return sup


def _py_hint(e):
    bits = []
    if e["type"]:
        bits.append(f"DNCP supplier type: {e['type']}")
    if e["awards"]:
        bits.append(f"{e['awards']} contract awards in DNCP data (2025–26)" + (", about Gs. " + f"{e['amount']:,.0f}".replace(",", ".") if e["amount"] else ""))
    elif e["tenders"]:
        bits.append(f"Took part in {len(e['tenders'])} DNCP procurement processes (2025–26)")
    if e["cats"]:
        bits.append("Sectors: " + "; ".join(sorted(e["cats"])))
    if e.get("tel"):
        bits.append("Phone (DNCP register): " + "; ".join(sorted(e["tel"])))
    if e.get("mail"):
        bits.append("Email (DNCP register): " + "; ".join(sorted(e["mail"])))
    return " · ".join(bits)


def paraguay(sh, tmp):
    """Paraguay's taxpayer register (RUC), published in ten files by the last digit; legal entities have RUCs starting 80.
    Merged with DNCP procurement suppliers: contact names (people searchable), awards; individual suppliers are added too."""
    try:
        dncp = paraguay_dncp(tmp)
    except Exception as ex:
        print("dncp", ex); dncp = {}
    seen = set()
    def add_people(ruc, e, cname):
        for nm in sorted(e["contacts"]):
            if nm != cname.upper():
                sh.person("Paraguay", {"n": nm, "r": "Contact person named in the DNCP supplier register (often an owner, director or representative)",
                                       "co": cname, "t": f"RUC {ruc}-{e['dv']}" if e["dv"] else f"RUC {ruc}", "x": PY_DNCP})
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
                        if len(f) < 3 or not f[0].startswith("80") or len(f[0].strip()) != 8:  # legal entities: 8-digit RUCs from 80000000; shorter ones are individuals' ID numbers
                            continue
                        ruc, name, dv = f[0].strip(), f[1].strip(), f[2].strip()
                        if ruc in seen:
                            continue  # listed twice: keep the first
                        rec = {"id": "PY" + ruc, "n": name, "t": f"RUC {ruc}-{dv}", "s": (f[4].strip().capitalize() if len(f) > 4 else ""),
                               "k": "", "a": "", "x": "https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias", "e": "Company or organisation"}
                        e = dncp.get(ruc)
                        if e:
                            rec["a"] = e["addr"]; rec["h"] = _py_hint(e); rec["k"] = e["type"]
                            if e["contacts"]:
                                rec["o"] = "; ".join(f"{c} (contact person, DNCP)" for c in sorted(e["contacts"]))
                            rec["src"] = "DNIT taxpayer register; DNCP procurement suppliers (OCDS)"
                            add_people(ruc, e, name)
                        seen.add(ruc)
                        sh.company("Paraguay", rec)
                        n += 1
            break
    for ruc, e in dncp.items():  # suppliers not in the RUC extract: sole traders (individuals) and any companies missing from it
        if ruc in seen or not e["n"]:
            continue
        indiv = ruc[:2] != "80" or "física" in e["type"].lower() or "fisica" in e["type"].lower()
        rec = {"id": "PY" + ruc, "n": e["n"], "t": f"RUC {ruc}-{e['dv']}" if e["dv"] else f"RUC {ruc}", "s": "State supplier (DNCP)", "k": e["type"],
               "a": e["loc"] if indiv else e["addr"], "x": PY_DNCP, "h": _py_hint(e), "src": "DNCP procurement suppliers (OCDS)",
               "e": "Individual (sole trader)" if indiv else "Company or organisation"}
        if not indiv and e["contacts"]:
            rec["o"] = "; ".join(f"{c} (contact person, DNCP)" for c in sorted(e["contacts"]))
            add_people(ruc, e, e["n"])
        sh.company("Paraguay", rec)
        n += 1
    return n


def _asset(tag, name_end, tmp, out):
    assets = sorted((a for a in release_assets(tag) if a["name"].endswith(name_end)), key=lambda a: a["name"])
    return fetch(assets[-1]["url"], tmp / out) if assets else None


def _money(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return ""
    return f"US${x:,.0f}"


EC_FIN = ["ingresos_ventas", "ingresos_totales", "costos_ventas_prod", "gastos_admin_ventas", "utilidad_an_imp", "impuesto_renta", "utilidad_neta",
          "activos", "deuda_total", "patrimonio", "n_empleados", "posicion_general"]
EC_KEEP = ["ciiu_n6", "cod_segmento", "cia_imvalores"]  # extended below; row values are kept as a tuple in this order
EC_COLS = ["Year", "Revenue (sales)", "Total income", "Cost of sales", "Admin and selling expenses", "Profit before tax", "Income tax", "Net profit",
           "Total assets", "Total debt", "Equity", "Employees", "National rank"]

EC_KEEP += EC_FIN
EC_IX = {f: i for i, f in enumerate(EC_KEEP)}


DT_LOOKUP = {}  # country -> {code: text}: values written "@code" in a detail file are looked up in its _meta.lk


def ec_contracts(tmp):
    """Ecuador: public contracts won, by supplier RUC, from SERCOP's procurement data (OCDS, via the Open Contracting data
    registry): number and total by year, and the most recent awards with the buying body, amount and purpose."""
    won = {}
    for a in sorted((x for x in release_assets("ec_ocds-files") if x["name"].endswith(".jsonl.gz")), key=lambda x: x["name"]):
        try:
            fh = gzip.open(fetch(a["url"], tmp / "ec_ocds.jsonl.gz"), "rt", encoding="utf-8", errors="replace")
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                buyer = ((d.get("buyer") or {}).get("name") or "").strip()
                t = d.get("tender") or {}
                what = (t.get("description") or t.get("title") or "").strip()
                for aw in d.get("awards") or []:
                    if (aw.get("status") or "active") not in ("active", "pending", ""):
                        continue
                    amt = ((aw.get("value") or {}).get("amount")) or 0
                    date = (aw.get("date") or d.get("date") or "")[:10]
                    for s in aw.get("suppliers") or []:
                        m = re.match(r"EC-RUC-(\d{13})", s.get("id") or "")
                        if not m:
                            continue
                        w = won.setdefault(m.group(1), {"y": {}, "seen": set(), "last": []})
                        key = (d.get("ocid"), aw.get("id"))
                        if key in w["seen"]:
                            continue
                        w["seen"].add(key)
                        y = w["y"].setdefault(date[:4], [0, 0])
                        y[0] += 1; y[1] += float(amt or 0)
                        w["last"].append([date, buyer, round(float(amt or 0)), what[:140], d.get("ocid") or ""])
                        if len(w["last"]) > 40:
                            w["last"].sort(reverse=True); del w["last"][12:]
        except Exception as ex:
            print("ec_ocds", a["name"], ex)
    for w in won.values():
        w["last"].sort(reverse=True); del w["last"][12:]; w.pop("seen")
    return won


def ocds_won(release, tmp, keyof):
    """Contracts won by each supplier in OCDS procurement data (yearly .jsonl.gz files in a release): number and value by
    year and the most recent awards. keyof(supplier id) gives the key companies are matched on (or "" to skip)."""
    won = {}
    for a in sorted((x for x in release_assets(release) if x["name"].endswith(".jsonl.gz")), key=lambda x: x["name"]):
        try:
            fh = gzip.open(fetch(a["url"], tmp / "ocds.jsonl.gz"), "rt", encoding="utf-8", errors="replace")
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                buyer = ((d.get("buyer") or {}).get("name") or "").strip()
                t = d.get("tender") or {}
                what = (t.get("title") or t.get("description") or "").strip()
                ids = {p.get("id"): ((p.get("identifier") or {}).get("id") or p.get("id") or "") for p in d.get("parties") or []}
                for aw in d.get("awards") or []:
                    if (aw.get("status") or "active") not in ("active", "pending", ""):
                        continue
                    v = aw.get("value") or {}
                    try:
                        amt = float(v.get("amount") or 0)
                    except (TypeError, ValueError):
                        amt = 0
                    cur = v.get("currency") or ""
                    if not amt:  # some publishers give only item prices
                        for it in aw.get("items") or []:
                            uv = ((it.get("unit") or {}).get("value") or {})
                            try:
                                amt += float(uv.get("amount") or 0) * float(it.get("quantity") or 1)
                            except (TypeError, ValueError):
                                pass
                            cur = cur or uv.get("currency") or ""
                    doc = next((x.get("url") for x in aw.get("documents") or [] if (x.get("url") or "").startswith(("http://", "https://"))), "")
                    date = (aw.get("date") or d.get("date") or "")[:10]
                    for sp in aw.get("suppliers") or []:
                        k = keyof(ids.get(sp.get("id")) or sp.get("id") or "")
                        if not k:
                            continue
                        w = won.setdefault(k, {"y": {}, "seen": set(), "last": [], "cur": {}})
                        key = (d.get("ocid"), aw.get("id"))
                        if key in w["seen"]:
                            continue
                        w["seen"].add(key)
                        y = w["y"].setdefault(date[:4] or "?", [0, 0])
                        y[0] += 1; y[1] += amt
                        w["cur"][cur] = w["cur"].get(cur, 0) + 1
                        w["last"].append([date, buyer, round(amt), (aw.get("title") or what or ", ".join(filter(None, ((it.get("description") or "") for it in (aw.get("items") or [])[:3]))))[:120] + (f" ({cur})" if cur else ""), doc.replace("http://", "https://", 1) if doc else (d.get("ocid") or "")])
                        if len(w["last"]) > 40:
                            w["last"].sort(reverse=True); del w["last"][12:]
        except Exception as ex:
            print("ocds", release, a["name"], ex)
    for w in won.values():
        w["last"].sort(reverse=True); del w["last"][12:]; w.pop("seen")
    return won


def attach_contracts(sh, country, won, keyof_rec, label, cur):
    """Contracts on each company's page (detail "ct") and a one-line total in its search record."""
    n = 0
    for (c, _), recs in sh.co.items():
        if c != country:
            continue
        for rec in recs:
            w = won.get(keyof_rec(rec))
            if not w:
                continue
            tot = sum(v[0] for v in w["y"].values()); amt = sum(v[1] for v in w["y"].values())
            rec["h"] = " · ".join(x for x in (rec.get("h"), f"Public contracts ({label}): {tot:,} worth {cur} {amt:,.0f}") if x)
            sh.detail(country, rec["id"], {"ct": {"sum": [[y, v[0], round(v[1])] for y, v in sorted(w["y"].items(), reverse=True)], "last": w["last"]}})
            n += 1
    return n


MX_LISTS = [("Cancelados.csv", "Tax debt cancelled (written off) by the SAT"), ("Exigibles.csv", "Tax debt due and enforceable"),
            ("Firmes.csv", "Tax debt final (firm)"), ("No_localizados.csv", "Not located at its tax address"),
            ("Sentencias.csv", "Convicted of a tax crime"), ("CSDsinefectos.csv", "Digital invoicing seal (CSD) revoked"),
            ("Listado_completo_69-B.csv", "Art. 69-B: invoices for simulated operations (invoice mill)"),
            ("Listado_69_B_Bis_Completo.csv", "Art. 69-B Bis: improper transfer of tax losses")]


def mexico(sh, tmp):
    """Mexico: companies on the SAT's published taxpayer lists (Art. 69, 69-B and 69-B Bis of the Federal Tax Code), one record
    per company RFC (12 characters) listing every list it is on, with the status, dates and amounts given. People's RFCs
    (13 characters, a personal ID) are left out."""
    cos = {}
    for fname, label in MX_LISTS:
        a = _latest("mx_sat-files", re.escape(fname) + r"$")
        if not a:
            continue
        raw = open(fetch(a["url"], tmp / ("mx_" + fname)), "rb").read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        lines = text.splitlines()
        hi = next((i for i, l in enumerate(lines[:20]) if re.search(r"\bRFC\b", l, re.I)), None)
        if hi is None:
            continue
        for r in csv.DictReader(lines[hi:]):
            r = {(k or "").strip().upper(): (v or "").strip() for k, v in r.items() if k}
            rfc = next((v for k, v in r.items() if k == "RFC"), "").upper().replace(" ", "")
            if len(rfc) != 12:
                continue  # companies only: 13-character RFCs belong to people
            name = next((v for k, v in r.items() if "RAZ" in k or "NOMBRE" in k), "")
            facts = [f"{k.capitalize()}: {v}" for k, v in r.items() if v and k not in ("RFC", "NO", "NO.", "#") and "RAZ" not in k and "NOMBRE" not in k][:8]
            e = cos.setdefault(rfc, {"n": name, "lists": []})
            e["n"] = e["n"] or name
            e["lists"].append([label, " · ".join(facts)[:400]])
    for rfc, e in cos.items():
        labels = list(dict.fromkeys(x[0] for x in e["lists"]))
        rid = "MX" + rfc
        sh.company("Mexico", {"id": rid, "n": e["n"] or rfc, "t": f"RFC {rfc}", "s": "; ".join(labels)[:200], "k": "", "a": "",
                              "x": "https://www.sat.gob.mx/minisitio/DatosAbiertos/contribuyentes_publicados.html",
                              "src": "SAT published taxpayer lists (Federal Tax Code Art. 69, 69-B, 69-B Bis)"})
        sh.detail("Mexico", rid, {"sx": [[l, f] for l, f in e["lists"]][:40]})
    return len(cos)


MX_FORMS = re.compile(r"\b(S\.?\s?A\.?\s?P\.?\s?I\.?|S\.?\s?A\.?\s?B\.?|S\.?\s?A\.?\s?S\.?|S\.?\s?A\.?|S\.?\s?DE\s?R\.?\s?L\.?|S\.?\s?EN\s?C\.?|S\.?\s?C\.?|A\.?\s?C\.?|I\.?\s?A\.?\s?P\.?|SOCIEDAD|COOPERATIVA|DE\s+C\.?\s?V\.?)(?=\W|$)", re.I)


def mexico_denue(sh, tmp):
    """Mexico: INEGI's DENUE directory of economic units, grouped into one record per legal name (razon social) that has a
    company legal form (S.A., S. de R.L., S.C., A.C., cooperative...). Each record lists its trade names, activity, size,
    states and up to 10 establishments. Phone numbers, emails and websites are kept as published. DENUE gives no RFC, owners or directors."""
    import zipfile, io
    states = {}
    for a in release_assets("mx_denue-files"):
        m = re.search(r"denue_(\d\d)_csv\.zip$", a["name"])
        if m and a["name"] > states.get(m.group(1), {"name": ""})["name"]:
            states[m.group(1)] = a
    if not states:
        return 0
    cos = {}
    for code, a in sorted(states.items()):
      path = fetch(a["url"], tmp / f"mx_denue_{code}.zip")
      z = zipfile.ZipFile(path)
      for info in z.infolist():
          if not info.filename.lower().endswith(".csv") or "diccionario" in info.filename.lower():
              continue
          raw = z.open(info)
          head = raw.read(4096); raw.close()
          enc = "utf-8" if head.startswith(b"\xef\xbb\xbf") else "latin-1"
          try:
              head.decode("utf-8"); enc = "utf-8-sig"
          except UnicodeDecodeError:
              enc = "latin-1"
          f = io.TextIOWrapper(z.open(info), encoding=enc, errors="replace", newline="")
          for r in csv.DictReader(f):
              r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items() if k}
              rs = r.get("raz_social", "")
              if len(rs) < 4 or not MX_FORMS.search(rs):
                  continue
              key = re.sub(r"[^A-Z0-9]+", " ", rs.upper()).strip()
              e = cos.get(key)
              if e is None:
                  e = cos[key] = {"n": rs, "est": [], "names": {}, "acts": {}, "states": {}, "size": {}, "since": "", "cnt": 0}
              e["cnt"] += 1
              for fld in ("telefono", "correoelec", "www"):
                  val = (r.get(fld) or "").strip()
                  if val and len(e.setdefault("ct_" + fld, set())) < 5:
                      e["ct_" + fld].add(val.lower() if fld != "telefono" else val)
              nm = r.get("nom_estab", "")
              if nm and nm.upper() != rs.upper():
                  e["names"][nm] = e["names"].get(nm, 0) + 1
              act = r.get("nombre_act", "")
              if act:
                  e["acts"][act] = e["acts"].get(act, 0) + 1
              st = r.get("entidad", "")
              if st:
                  e["states"][st] = e["states"].get(st, 0) + 1
              sz = r.get("per_ocu", "")
              if sz:
                  e["size"][sz] = e["size"].get(sz, 0) + 1
              fa = r.get("fecha_alta", "")
              if fa and (not e["since"] or fa < e["since"]):
                  e["since"] = fa
              if len(e["est"]) < 10:
                  e["est"].append([nm or rs, r.get("municipio", ""), st, sz, act])
      os.remove(path)
    top = lambda d, n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])[:n]]
    for key, e in cos.items():
        rid = "MXD" + hashlib.sha1(key.encode()).hexdigest()[:12]
        acts, states = top(e["acts"], 3), top(e["states"], 6)
        sh.company("Mexico", {"id": rid, "n": e["n"], "t": "", "s": f"{e['cnt']} establishment{'s' if e['cnt'] != 1 else ''} in DENUE",
                              "k": (acts[0] if acts else "")[:120], "a": ", ".join(states)[:160],
                              "h": " · ".join(f"{lab}: " + "; ".join(sorted(e[k])) for lab, k in (("Phone", "ct_telefono"), ("Email", "ct_correoelec"), ("Website", "ct_www")) if e.get(k))[:300],
                              "x": "https://www.inegi.org.mx/app/mapa/denue/", "src": "INEGI DENUE directory of economic units"})
        kv = [["Trade names", "; ".join(top(e["names"], 8))[:400]], ["Activities", "; ".join(acts)[:400]],
              ["Staff size (largest establishment band)", ", ".join(top(e["size"], 3))], ["States", ", ".join(states)],
              ["Establishments listed", str(e["cnt"])], ["First listed in DENUE", e["since"]]]
        sh.detail("Mexico", rid, {"kv": [x for x in kv if x[1]], "est": e["est"]})
    return len(cos)


CO_WORDS = re.compile(r"\b(S\.?\s?A\.?|S\.?\s?DE\s?R\.?\s?L\.?|LTDA|LIMITADA|SOCIEDAD|COMPA[NÑ]I?A|CIA|CORPORACI[OÓ]N|CORP|INC|LLC|GROUP|GRUPO|EMPRESA|INVERSIONES|ASOCIACI[OÓ]N|FUNDACI[OÓ]N|COOPERATIVA|CONSORCIO|INDUSTRIAS?|COMERCIAL|DISTRIBUIDORA|CONSTRUCTORA|SERVICIOS)\b", re.I)


def cicig_mentions(sh):
    """Guatemala: state-supplier companies whose name appears in CICIG case pages and press releases (2007-2019), with
    the pages that name them. Matched on the company name without its legal form, so check each page."""
    path = DATA / "gt_cicig" / "posts.jsonl.gz"
    if not path.exists():
        return 0
    posts = []
    for line in gzip.open(path, "rt", encoding="utf-8"):
        r = json.loads(line)
        posts.append((r.get("date", ""), r.get("title", ""), r.get("link", ""), " " + norm_text(r.get("title", "") + " " + r.get("text", "")) + " "))
    legal = re.compile(r"\b(sociedad anonima|s a|sa|s de r l|limitada|ltda|compania|cia|y compania|empresa individual|de c v)\b")
    n, found = 0, []
    for (c, _), recs in list(sh.co.items()):
        if c != "Guatemala":
            continue
        for rec in recs:
            key = re.sub(r"\s+", " ", legal.sub(" ", norm_text(rec["n"]))).strip()
            if len(key) < 8 or len(key.split()) < 2:
                continue
            hits = [[d, t, u] for d, t, u, txt in posts if f" {key} " in txt]
            if hits:
                rec["h"] = " · ".join(x for x in (rec.get("h"), f"Named in {len(hits)} CICIG case page(s) or press release(s)") if x)
                sh.detail("Guatemala", rec["id"], {"news": sorted(hits, reverse=True)[:30]})
                found.append((rec, hits))
    for rec, hits in found:  # also a category of its own: companies named in CICIG material
        rid = "GTCICIG" + rec["id"][2:]
        sh.company("Guatemala", {"id": rid, "n": rec["n"], "t": rec.get("t", ""), "s": f"Named in {len(hits)} CICIG case page(s) or press release(s)",
                                 "k": (sorted(hits, reverse=True)[0][1] or "")[:120], "a": rec.get("a", ""), "x": "https://www.cicig.org/",
                                 "src": "CICIG case pages and press releases (2007-2019), matched by company name"})
        sh.detail("Guatemala", rid, {"news": sorted(hits, reverse=True)[:30]})
        n += 1
    return n


def norm_text(t):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower())


CICIG_N = 0


def ocds_suppliers(sh, country, release, cc, idlabel, cur, label, link):
    """A country with no open company register: companies that supply the state, from its OCDS procurement data, with
    address and contracts won. Only names that read as companies are kept, so people's tax numbers are not stored."""
    info = {}
    keyof = lambda i: re.sub(r"\D", "", re.sub(r"^[A-Z]{2}-[A-Z]+-", "", i or ""))
    if country == "Mexico":  # an RFC has letters
        keyof = lambda i: re.sub(r"[^A-Z0-9&Ñ]", "", re.sub(r"^[A-Z]{2}-[A-Z]+-", "", (i or "").upper()))
    for a in sorted((x for x in release_assets(release) if x["name"].endswith(".jsonl.gz")), key=lambda x: x["name"]):
        try:
            for line in gzip.open(fetch(a["url"], tmp_ocds(country)), "rt", encoding="utf-8", errors="replace"):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                for p in d.get("parties") or []:
                    if "supplier" not in (p.get("roles") or []) and "tenderer" not in (p.get("roles") or []):
                        continue
                    name = ((p.get("identifier") or {}).get("legalName") or p.get("name") or "").strip()
                    k = keyof((p.get("identifier") or {}).get("id") or p.get("id"))
                    if not k or not name or not CO_WORDS.search(name):
                        continue
                    ad = p.get("address") or {}
                    e = info.setdefault(k, {"n": name, "a": ""})
                    e["a"] = e["a"] or ", ".join(x for x in (ad.get("streetAddress"), ad.get("locality"), ad.get("region")) if x)
        except Exception as ex:
            print("ocds suppliers", country, a["name"], ex)
    for k, e in info.items():
        sh.company(country, {"id": cc + k, "n": e["n"], "t": f"{idlabel} {k}", "s": "State supplier", "k": "", "a": e["a"], "x": link,
                             "src": f"{label} (procurement data, OCDS)"})
    won = ocds_won(release, pathlib.Path("/tmp/cobuild"), keyof)
    attach_contracts(sh, country, won, lambda r: r["id"][len(cc):], label, cur)
    if country == "Guatemala":
        global CICIG_N
        CICIG_N = cicig_mentions(sh)
        print("CICIG mentions:", CICIG_N)
    return len(info)


def tmp_ocds(country):
    return pathlib.Path("/tmp/cobuild") / f"ocds_{country[:2]}.jsonl.gz"


def ecuador(sh, tmp):
    """Ecuador's Superintendencia de Compañías: every company in its directory (RUC, type, province), with the main figures
    from its filed accounts for each year in the ranking file (revenue, assets, equity, profit, tax, employees)."""
    comp = _asset("ec_supercias-files", "_bi_compania.csv", tmp, "ec_co.csv")
    if not comp:
        return 0
    ciiu = {}
    p = _asset("ec_supercias-files", "_bi_ciiu.csv", tmp, "ec_ciiu.csv")
    if p:
        with open(p, encoding="utf-8", errors="replace", newline="") as fh:
            for r in csv.DictReader(fh):
                ciiu[(r.get("ciiu") or "").strip()] = (r.get("descripcion") or "").strip().rstrip(".").capitalize()
    fin = {}
    p = _asset("ec_supercias-files", "_bi_ranking.csv", tmp, "ec_rank.csv")
    if p:
        with open(p, encoding="utf-8", errors="replace", newline="") as fh:
            for r in csv.DictReader(fh):
                y = (r.get("anio") or "").strip()
                if y < "2008":
                    continue
                # one row per year (a later row for the same year wins); only the fields used, to keep memory low
                fin.setdefault(r["expediente"].strip(), {})[y] = tuple(r.get(f) or "" for f in EC_KEEP)
    seg = {}
    p = _asset("ec_supercias-files", "_bi_segmento.csv", tmp, "ec_seg.csv")
    if p:
        with open(p, encoding="utf-8", errors="replace", newline="") as fh:
            for r in csv.DictReader(fh):
                vals = list(r.values())
                if len(vals) >= 2:
                    seg[str(vals[0]).strip()] = str(vals[1]).strip().capitalize()
    def num(v):
        try:
            return round(float(v))
        except (TypeError, ValueError):
            return None
    def pct(v):
        try:
            return round(float(v) * 100, 1)
        except (TypeError, ValueError):
            return None
    def ratio(v):
        try:
            return round(float(v), 2)
        except (TypeError, ValueError):
            return None
    DT_LOOKUP["Ecuador"] = {k: f"{k} {v}" for k, v in ciiu.items()}
    try:
        won = ec_contracts(tmp)
    except Exception as ex:
        print("ec_contracts", ex); won = {}
    n = 0
    with open(comp, encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            exp, ruc, name = r["expediente"].strip(), r["ruc"].strip(), r["nombre"].strip()
            if not name:
                continue
            years = sorted(fin.get(exp, {}).items(), reverse=True)
            act, h, table = "", "", []
            g = lambda x, f: x[EC_IX[f]]
            for y, x in years:
                act = act or ciiu.get(g(x, "ciiu_n6").strip(), "")
                row = [num(g(x, f)) for f in EC_FIN]
                if any(row):
                    table.append([int(y)] + row)
            if years:
                y, x = years[0]
                emp = g(x, "n_empleados").split(".")[0]
                bits = [f"revenue {_money(g(x, 'ingresos_ventas'))}" if g(x, "ingresos_ventas") else "", f"assets {_money(g(x, 'activos'))}" if g(x, "activos") else "",
                        f"net profit {_money(g(x, 'utilidad_neta'))}" if g(x, "utilidad_neta") else "", f"{emp} employees" if emp and emp != "0" else ""]
                h = f"Latest accounts ({y}): " + ", ".join(b for b in bits if b) + f" · accounts filed for {len(years)} year{'s' if len(years) != 1 else ''}"
            rid = "EC" + exp
            sh.company("Ecuador", {"id": rid, "n": name, "t": f"RUC {ruc} · file no. {exp}", "s": "", "k": r["tipo"].strip().capitalize(),
                                   "a": r["provincia"].strip().title(), "x": "https://appscvsgen.supercias.gob.ec/consultaCompanias/societario/busquedaCompanias.jsf",
                                   "src": "Superintendencia de Compañías (company directory and filed accounts)",
                                   "h": " · ".join(([f"Economic activity: {act}"] if act else []) + ([h] if h else []))})
            last = years[0][1] if years else None
            code = g(last, "ciiu_n6").strip() if last else ""
            kv = [["Economic activity (CIIU)", "@" + code if code in ciiu else code],
                  ["Company size segment", seg.get(g(last, "cod_segmento").strip().split(".")[0], "") if last else ""],
                  ["Listed on the securities market", "Yes" if last and g(last, "cia_imvalores").strip() not in ("", "0", "0.0") else ""]]
            d = {"kv": [x for x in kv if x[1]]}
            if table:
                d["fin"] = table  # columns, currency and source: the country's entry in DT_META
            w = won.get(ruc)
            if w:
                tot = sum(v[0] for v in w["y"].values()); amt = sum(v[1] for v in w["y"].values())
                d["ct"] = {"sum": [[y, v[0], round(v[1])] for y, v in sorted(w["y"].items(), reverse=True)], "last": w["last"]}
                h = f"Public contracts (SERCOP, 2023 on): {tot:,} worth USD {amt:,.0f}"
                rec = sh.co[("Ecuador", prefix(name))][-1]
                rec["h"] = " · ".join(x for x in (rec["h"], h) if x)
            if table or d["kv"] or w:
                sh.detail("Ecuador", rid, d)
            n += 1
    return n


def uruguay(sh, tmp):
    """Uruguay's RUPE: the register of suppliers to the state (companies and sole traders), newest monthly extract."""
    assets = sorted((a for a in release_assets("uy_rupe-files") if a["name"].endswith(".csv")), key=lambda a: a["name"])
    if not assets:
        return 0
    months = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"])}
    def when(a):
        m = re.search(r"rupe-([a-z]+)-(\d{4})", a["name"])
        return (m.group(2), months.get(m.group(1), 0)) if m else ("0", 0)
    a = max(assets, key=when)
    p = fetch(a["url"], tmp / "uy.csv")
    n, seen = 0, set()
    with open(p, encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            rut, name = (r.get("identificacion_prov") or "").strip(), (r.get("denominacion_social_prov") or "").strip()
            if not name or rut in seen:
                continue
            seen.add(rut)
            sh.company("Uruguay", {"id": "UY" + rut, "n": name, "t": f"RUT {rut}", "e": "Company or organisation" if len(rut) == 12 else "Individual (sole trader)", "s": f"State supplier status: {(r.get('estado_prov') or '').strip().lower()}",
                                   "k": "", "a": ", ".join(x for x in [(r.get("domicilio_fiscal") or "").strip(), (r.get("localidad_prov") or "").strip().title(), (r.get("departamento_prov") or "").strip()] if x),
                                   "x": "https://www.comprasestatales.gub.uy/rupe/", "src": "RUPE register of state suppliers (" + re.sub(r".*rupe-([a-z]+)-(\d{4}).*", lambda m: m.group(1).capitalize() + " " + m.group(2), a["name"]) + ")"})
            n += 1
    return n


def _latest(tag, pat):
    xs = sorted((a for a in release_assets(tag) if re.search(pat, a["name"])), key=lambda a: a["name"])
    return xs[-1] if xs else None


def dominican_republic(sh, tmp):
    """Dominican Republic: DGII's list of all taxpayer numbers (companies have 9-digit RNCs), with the DGCP supplier register
    (RPE) merged in where the company sells to the state: registration in the trade register, contact person and position."""
    a = _latest("do_rnc-files", r"DGII_RNC\.zip$")
    if not a:
        return 0
    rpe = {}
    for x in sorted((a2 for a2 in release_assets("do_dgcp_api-files") if "proveedores" in a2["name"]), key=lambda z: z["name"]):
        try:
            with gzip.open(fetch(x["url"], tmp / "do_rpe.jsonl.gz"), "rt", encoding="utf-8") as fh:
                for line in fh:
                    r = json.loads(line)
                    if (r.get("numero_documento") or "").strip():
                        rpe[r["numero_documento"].strip().replace("-", "")] = r
        except Exception as e:
            print("rpe", e)
    # contracts awarded (DGCP open data), by supplier RPE number
    rpe_rnc = {str(r.get("rpe")): k for k, r in rpe.items() if r.get("rpe")}
    won = {}
    for x in sorted((a2 for a2 in release_assets("do_dgcp_api-files") if "contratos" in a2["name"]), key=lambda z: z["name"]):
        try:
            with gzip.open(fetch(x["url"], tmp / "do_ct.jsonl.gz"), "rt", encoding="utf-8") as fh:
                for line in fh:
                    c = json.loads(line)
                    rnc = rpe_rnc.get(str(c.get("rpe") or ""))
                    if not rnc:
                        continue
                    try:
                        val = float(c.get("valor_contratado") or 0)
                    except (TypeError, ValueError):
                        val = 0
                    d = (c.get("fecha_adjudicacion") or c.get("fecha_creacion_contrato") or "")[:10]
                    w = won.setdefault(rnc, {"y": {}, "last": [], "seen": set()})
                    if c.get("codigo_contrato") in w["seen"]:
                        continue
                    w["seen"].add(c.get("codigo_contrato"))
                    y = w["y"].setdefault(d[:4] or "?", [0, 0]); y[0] += 1; y[1] += val
                    u = c.get("url_contrato") or ""
                    w["last"].append([d, (c.get("unidad_compra") or "").strip(), round(val), (c.get("descripcion") or "").strip()[:120] + (f" ({c.get('divisa')})" if c.get("divisa") not in (None, "", "DOP") else ""), u if u.startswith("https://") else ""])
                    if len(w["last"]) > 40:
                        w["last"].sort(reverse=True); del w["last"][12:]
        except Exception as e:
            print("do contratos", e)
    for w in won.values():
        w["last"].sort(reverse=True); del w["last"][12:]; w.pop("seen")
    z = zipfile.ZipFile(fetch(a["url"], tmp / "do_rnc.zip"))
    n = 0
    for info in z.infolist():
        with z.open(info) as fh:
            for line in io.TextIOWrapper(fh, encoding="latin-1", errors="replace"):
                f = [x.strip() for x in line.rstrip("\r\n").split("|")]
                if len(f) < 11 or len(f[0]) != 9 or f[0][0] not in "1234" or not f[1]:
                    continue
                rnc = f[0]
                rec = {"id": "DO" + rnc, "n": f[1], "t": f"RNC {rnc}", "s": " · ".join(x for x in [f[9].capitalize(), f"tax regime: {f[10].lower()}" if f[10] else ""] if x),
                       "k": "", "a": "", "f": f[8], "x": "https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/rnc.aspx",
                       "src": "DGII taxpayer register (RNC)",
                       "h": " · ".join(x for x in [f"Trade name: {f[2]}" if f[2] else "", f"Economic activity: {f[3].capitalize()}" if f[3] else ""] if x)}
                r = rpe.get(rnc)
                if r:
                    rec["k"] = r.get("forma_juridica") or ""
                    rec["a"] = ", ".join(x for x in [r.get("direccion") or "", r.get("municipio") or "", r.get("provincia") or ""] if x)
                    if (r.get("contacto") or "").strip():
                        rec["o"] = f"{r['contacto'].strip()} ({(r.get('posicion_contacto') or 'contact').strip()}, state-supplier register)"
                        sh.person("Dominican Republic", {"n": r["contacto"].strip(), "r": (r.get("posicion_contacto") or "Contact").strip(), "co": f[1], "t": f"RNC {rnc}",
                                                          "x": r.get("url_certificacion") or ""})
                    rec["h"] = " · ".join(x for x in [rec["h"], f"State supplier no. {r.get('rpe')} (registered {(r.get('fecha_registro_rpe') or '')[:10]}, status {r.get('estado')})",
                                                      f"Trade register no. {r.get('numero_registro_mercantil')}" if r.get("numero_registro_mercantil") else "",
                                                      f"Founded {(r.get('fecha_creacion_empresa') or '')[:10]}" if r.get("fecha_creacion_empresa") else "",
                                                      f"Supplies: {r.get('provee')}" if r.get("provee") else ""] if x)
                    rec["src"] += "; DGCP state-supplier register (RPE)"
                w = won.get(rnc)
                if w:
                    tot = sum(v[0] for v in w["y"].values()); amt = sum(v[1] for v in w["y"].values())
                    rec["h"] = " · ".join(x for x in (rec["h"], f"Public contracts (DGCP): {tot:,} worth DOP {amt:,.0f}") if x)
                    sh.detail("Dominican Republic", rec["id"], {"ct": {"sum": [[y, v[0], round(v[1])] for y, v in sorted(w["y"].items(), reverse=True)], "last": w["last"]}})
                sh.company("Dominican Republic", rec)
                n += 1
    return n


def brazil_cvm(sh, tmp):
    """Brazil: CVM reference forms (FRE) of listed companies: directors, board and fiscal council members (with role and
    start date) and shareholders (with their percentage), from the newest filing of each company. CPF numbers are not kept."""
    a = _latest("br_cvm-files", r"fre_cia_aberta_20\d\d\.zip$")
    if not a:
        return 0, 0
    z = zipfile.ZipFile(fetch(a["url"], tmp / "fre.zip"))
    def rows(part):
        name = next((x for x in z.namelist() if re.search(part + r"_20\d\d\.csv$", x)), None)
        if not name:
            return
        with z.open(name) as fh:
            yield from csv.DictReader(io.TextIOWrapper(fh, encoding="latin-1", errors="replace"), delimiter=";")
    ver, cos = {}, {}
    adm = list(rows("administrador_membro_conselho_fiscal")); sha = list(rows("posicao_acionaria"))
    for r in adm + sha:
        c = r["CNPJ_Companhia"]; v = int(r.get("Versao") or 0)
        if v >= ver.get(c, -1):
            ver[c] = v; cos[c] = r["Nome_Companhia"]
    people, holders = {}, {}
    for r in adm:
        c = r["CNPJ_Companhia"]
        if int(r.get("Versao") or 0) != ver[c]:
            continue
        role = (r.get("Cargo_Eletivo_Ocupado") or "").split(" - ", 1)[-1] or r.get("Orgao_Administracao", "")
        extra = (r.get("Outro_Cargo_Funcao") or "").strip()
        people.setdefault(c, []).append((r["Nome"].strip(), role + (f" – {extra[:80]}" if extra else ""), r.get("Data_Posse") or r.get("Data_Eleicao") or ""))
    for r in sha:
        c = r["CNPJ_Companhia"]
        if int(r.get("Versao") or 0) != ver[c] or not (r.get("Acionista") or "").strip() or r["Acionista"].strip().lower().startswith(("ações tesouraria", "outros")):
            continue
        holders.setdefault(c, []).append((r["Acionista"].strip(), r.get("Percentual_Total_Acoes_Circulacao") or "", r.get("Acionista_Controlador") == "S", r.get("Tipo_Pessoa_Acionista") or ""))
    nc = npp = 0
    for c, name in cos.items():
        ps = list(dict.fromkeys(people.get(c, []))); hs = list(dict.fromkeys(holders.get(c, [])))
        o = "; ".join([f"{n} ({role}{', since ' + d if d else ''})" for n, role, d in ps[:60]] +
                      [f"{n} (shareholder, {float(pct or 0):.2f}%{', controlling' if ctl else ''})" for n, pct, ctl, _ in hs[:40]])
        sh.company("Brazil", {"id": "BRCVM" + re.sub(r"\D", "", c), "n": name, "t": f"CNPJ {c}", "s": "Listed / registered with CVM", "k": "Companhia aberta", "a": "",
                              "x": "https://www.rad.cvm.gov.br/ENET/frmConsultaExternaCVM.aspx", "src": f"CVM reference form (FRE), {a['name'][-8:-4]}", "o": o})
        nc += 1
        for n, role, d in ps:
            sh.person("Brazil", {"n": n, "r": role + (f", since {d}" if d else ""), "co": name, "t": f"CNPJ {c}", "x": "https://www.rad.cvm.gov.br/ENET/frmConsultaExternaCVM.aspx"}); npp += 1
        for n, pct, ctl, tp in hs:
            sh.person("Brazil", {"n": n, "r": f"Shareholder, {float(pct or 0):.2f}%" + (" (controlling)" if ctl else ""), "co": name, "t": f"CNPJ {c}", "x": "https://www.rad.cvm.gov.br/ENET/frmConsultaExternaCVM.aspx"}); npp += 1
    return nc, npp


def chile_cmf(sh, tmp):
    """Chile: CMF register of securities issuers, banks and insurers: directors and executives, and largest shareholders,
    from the public entity pages (collected by cl_cmf.py)."""
    path = DATA / "cl_cmf" / "entities.jsonl.gz"
    if not path.exists():
        return 0, 0
    nc = npp = 0
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            ppl, hold = [], []
            for tab, tbls in (r.get("tabs") or {}).items():
                for tb in tbls:
                    head = [h.lower() for h in tb[0]]
                    for row in tb[1:]:
                        if len(row) != len(head):
                            continue
                        d = dict(zip(head, row))
                        name = next((v for k, v in d.items() if k.startswith("nombre")), "")
                        if not name or len(name) < 4 or "rut" in d:  # skip any table that still holds personal ID numbers
                            continue
                        if tab in ("5", "7"):
                            pct = next((v for k, v in d.items() if "%" in k or "propiedad" in k or "porcentaje" in k), "")
                            hold.append((name, pct))
                        else:
                            role = next((v for k, v in d.items() if "cargo" in k), "") or ("Manager / principal executive" if tab == "47" else "")
                            since = next((v for k, v in d.items() if "fecha" in k), "")
                            m = re.match(r"(\d{2})/(\d{2})/(\d{4})$", since)
                            ppl.append((name, role, f"{m[3]}-{m[2]}-{m[1]}" if m else since))
            ppl = list(dict.fromkeys(ppl)); hold = list(dict.fromkeys(hold))
            o = "; ".join([f"{n} ({role or 'director/executive'}{', since ' + d if d else ''})" for n, role, d in ppl[:60]] +
                          [f"{n} (shareholder{', ' + p + '%' if p and '%' not in p else (', ' + p if p else '')})" for n, p in hold[:30]])
            if not ppl and not hold and r["name"].replace("-", "").replace("K", "").isdigit():
                continue  # an old read without the entity's name or people
            sh.company("Chile", {"id": "CLCMF" + r["rut"], "n": r["name"], "t": f"RUT {r['rut']}", "s": "Registered with the CMF", "k": "", "a": "",
                                 "x": r.get("url") or "https://www.cmfchile.cl/", "src": "CMF (financial market regulator) entity register", "o": o})
            nc += 1
            for n, role, d in ppl:
                sh.person("Chile", {"n": n, "r": (role or "Director/executive") + (f", since {d}" if d else ""), "co": r["name"], "t": f"RUT {r['rut']}", "x": r.get("url") or ""}); npp += 1
            for n, pct in hold:
                sh.person("Chile", {"n": n, "r": "Shareholder" + (f", {pct}" if pct else ""), "co": r["name"], "t": f"RUT {r['rut']}", "x": r.get("url") or ""}); npp += 1
    return nc, npp


def chile_probidad(sh, tmp):
    """Chile: shares and company rights declared by public officials (InfoProbidad), as person entries searchable by the
    official's name, naming the company (and its RUT), the stake, since when, and the official's post."""
    path = DATA / "cl_probidad" / "holdings.jsonl.gz"
    if not path.exists():
        return 0
    n, seen = 0, set()
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if not r.get("name"):
                continue
            key = (r["name"], r.get("rut"), r.get("share"))
            if key in seen:
                continue
            seen.add(key)
            share = r.get("share") or ""
            try:
                share = f"{float(share):g}"
            except ValueError:
                pass
            role = "Declared shareholding" + (f" ({share} shares/%)" if share else "") + (" – controller" if r.get("controller") else "")
            role += f"; public official: {r.get('post', '').strip().capitalize()}{', ' + r['inst'].strip().title() if r.get('inst') else ''}" if r.get("post") or r.get("inst") else ""
            role += f"; since {r['since']}" if r.get("since") else ""
            role += f"; declared {r['declared']}" if r.get("declared") else ""
            sh.person("Chile", {"n": r["name"], "r": role, "co": r.get("company") or (f"Company RUT {r['rut']}" if r.get("rut") else "Company (not named)"),
                                "t": f"RUT {r['rut']}" if r.get("rut") else "", "x": "https://www.infoprobidad.cl/"})
            n += 1
    return n


def brazil(sh, tmp):
    """Brazil's CNPJ register (Receita Federal). Kept for search: corporations (S.A.) and companies with declared capital of
    R$ 1 million or more, with their partners and shareholders. The full register stays in the archive."""
    man = DATA / "br_cnpj" / "manifest.json"
    if not man.exists():
        return 0, 0
    m = json.loads(man.read_text())
    month = m.get("latest_complete") or m.get("latest")
    files = (m.get("months", {}).get(month) or {}).get("files", {})
    if not any(f.startswith("Empresas") for f in files) or not any(f.startswith("Socios") for f in files):
        return 0, 0
    assets = {a["name"]: a["url"] for a in release_assets(f"br_cnpj-{month}")}
    def table(prefix):
        out = {}
        for f, v in files.items():
            if f.startswith(prefix) and v.get("asset") in assets:
                z = zipfile.ZipFile(fetch(assets[v["asset"]], tmp / "brt.zip"))
                with z.open(z.namelist()[0]) as fh:
                    for r in csv.reader(io.TextIOWrapper(fh, encoding="latin-1", errors="replace", newline=""), delimiter=";"):
                        if len(r) >= 2:
                            out[r[0]] = r[1].strip()
        return out
    nat, qual = table("Naturezas"), table("Qualificacoes")
    SA = {"2046", "2054", "2038", "2011", "2003", "2143"}  # S.A. (open, closed), state companies, cooperatives
    PORTE = {"01": "micro", "03": "small", "05": "other (medium or large)"}
    keep, nc = {}, 0
    for f in sorted(x for x in files if x.startswith("Empresas")):
        if files[f].get("asset") not in assets:
            continue
        z = zipfile.ZipFile(fetch(assets[files[f]["asset"]], tmp / "bre.zip"))
        with z.open(z.namelist()[0]) as fh:
            for r in csv.reader(io.TextIOWrapper(fh, encoding="latin-1", errors="replace", newline=""), delimiter=";"):
                if len(r) < 7:
                    continue
                try:
                    cap = float(r[4].replace(".", "").replace(",", ".") or 0)
                except ValueError:
                    cap = 0
                if r[2] not in SA and cap < 1_000_000:
                    continue
                rec = {"id": "BR" + r[0], "n": r[1].strip(), "t": f"CNPJ {r[0][:2]}.{r[0][2:5]}.{r[0][5:8]}/…", "s": f"Capital R$ {cap:,.0f}" + (f" · size: {PORTE[r[5]]}" if r[5] in PORTE else ""),
                       "k": nat.get(r[2], r[2]), "a": r[6].strip(), "x": "https://solucoes.receita.fazenda.gov.br/servicos/cnpjreva/cnpjreva_solicitacao.asp",
                       "src": f"Receita Federal CNPJ open data ({month})", "_p": [], "_cap": f"R$ {cap:,.2f}", "_size": PORTE.get(r[5], "")}
                keep[r[0]] = rec
                nc += 1
    # Establishments: the full CNPJ of each head office, its status, start date, activities and address, and how many branches
    cnae, mun, mot = table("Cnaes"), table("Municipios"), table("Motivos")
    SIT = {"01": "Null", "02": "Active", "03": "Suspended", "04": "Unfit (inapta)", "08": "Closed (baixada)"}
    dmy = lambda v: f"{v[:4]}-{v[4:6]}-{v[6:8]}" if len(v) == 8 and v.isdigit() and v != "00000000" else ""
    branches = {}
    for f in sorted(x for x in files if x.startswith("Estabelecimentos")):
        if files[f].get("asset") not in assets:
            continue
        try:
            z = zipfile.ZipFile(fetch(assets[files[f]["asset"]], tmp / "brest.zip"))
        except Exception as ex:
            print("br estabelecimentos", f, ex)
            continue
        with z.open(z.namelist()[0]) as fh:
            for line in fh:
                b = line[1:9].decode("latin-1")
                if b not in keep:
                    continue
                r = next(csv.reader([line.decode("latin-1")], delimiter=";"))
                if len(r) < 21:
                    continue
                if r[3] != "1":
                    branches[b] = branches.get(b, 0) + 1
                    continue
                e = keep[b]
                full = f"{r[0][:2]}.{r[0][2:5]}.{r[0][5:8]}/{r[1]}-{r[2]}"
                e["t"] = f"CNPJ {full}"
                sit = SIT.get(r[5], r[5])
                e["s"] = sit + (f" since {dmy(r[6])}" if dmy(r[6]) else "") + " · " + e["s"]
                addr = " ".join(x.strip() for x in (r[13], r[14]) if x.strip()) + (f", {r[15].strip()}" if r[15].strip() else "") + (f", {r[16].strip()}" if r[16].strip() else "")
                place = ", ".join(x for x in (r[17].strip(), mun.get(r[20], r[20]).title() if r[20] else "", r[19].strip(), f"CEP {r[18]}" if r[18].strip() else "") if x)
                e["a"] = ", ".join(x for x in (addr, place) if x)
                sec = [f"{c} {cnae.get(c, '')}".strip() for c in r[12].split(",") if c.strip()][:15]
                e["_kv"] = [["CNPJ (head office)", full], ["Trade name", r[4].strip()], ["Registration status", sit + (f" since {dmy(r[6])}" if dmy(r[6]) else "")],
                            ["Reason for status", mot.get(r[7], "") if r[7] not in ("", "00") else ""], ["Activity start date", dmy(r[10])],
                            ["Main activity (CNAE)", f"{r[11]} {cnae.get(r[11], '')}".strip()], ["Secondary activities", "; ".join(sec)],
                            ["Address", e["a"]], ["Special situation", r[28].strip() if len(r) > 28 else ""]]
    for b, e in keep.items():
        kv = [["Legal nature", e["k"]], ["Share capital", e.pop("_cap")], ["Company size (Receita Federal)", e.pop("_size")]] + e.pop("_kv", [])
        if branches.get(b):
            kv.append(["Branches (other establishments)", f"{branches[b]:,}"])
        e["_d"] = [x for x in kv if x[1]]
    npp = 0
    for f in sorted(x for x in files if x.startswith("Socios")):
        if files[f].get("asset") not in assets:
            continue
        z = zipfile.ZipFile(fetch(assets[files[f]["asset"]], tmp / "brs.zip"))
        with z.open(z.namelist()[0]) as fh:
            for r in csv.reader(io.TextIOWrapper(fh, encoding="latin-1", errors="replace", newline=""), delimiter=";"):
                if len(r) < 6 or r[0] not in keep:
                    continue
                e = keep[r[0]]
                kind = {"1": "company", "2": "person", "3": "foreign"}.get(r[1], "")
                role = qual.get(r[4], r[4])
                since = f"{r[5][:4]}-{r[5][4:6]}-{r[5][6:8]}" if len(r[5]) == 8 else ""
                if len(e["_p"]) < 80:
                    e["_p"].append(f"{r[2].strip()} ({role}{', since ' + since if since else ''})")
                sh.person("Brazil", {"n": r[2].strip(), "r": role + (f" since {since}" if since else "") + (" (company)" if kind == "company" else ""), "co": e["n"], "t": e["t"], "x": e["x"]})
                npp += 1
    for e in keep.values():
        e["o"] = "; ".join(e.pop("_p"))
        sh.detail("Brazil", e["id"], {"kv": e.pop("_d")})
        sh.company("Brazil", e)
    return nc, npp


# IGJ files carry accented capitals from an old DOS code page read as Latin-1: MAR¡A, CALDER¢N, RA£L, PI%EIRO, CARCAÏO
IGJ_FIX = {"¡": "Í", "¢": "Ó", "£": "Ú", "¤": "Ñ", "¥": "Ñ", "µ": "Á", "Ï": "Ñ", "%": "Ñ", "‚": "É", "Ð": "Ñ"}
_IGJ_RE = re.compile("(?<=[A-ZÁÉÍÓÚÑ])[" + re.escape("".join(IGJ_FIX)) + "](?=[A-ZÁÉÍÓÚÑ ,]|$)")


def fix_igj(rec, fields):
    for f in fields:
        if rec.get(f):
            rec[f] = _IGJ_RE.sub(lambda m: IGJ_FIX[m.group()], rec[f])


class Shards:
    def __init__(self):
        self.co, self.pe, self.dt = {}, {}, {}

    def detail(self, country, rid, d):
        """Extra detail for one company's page (labelled facts, financial tables, contracts), kept out of the search files and
        loaded only when the company is opened."""
        cur = self.dt.setdefault(country, {}).setdefault(rid, {})
        for k, v in d.items():
            if isinstance(v, list) and isinstance(cur.get(k), list):
                cur[k] = cur[k] + v
            else:
                cur[k] = v

    def company(self, country, rec):
        if country == "Argentina":
            fix_igj(rec, ("n", "o"))
        self.co.setdefault((country, prefix(rec["n"])), []).append(rec)

    def person(self, country, rec):
        if country == "Argentina":
            fix_igj(rec, ("n", "co"))
        self.pe.setdefault((country, prefix(rec["n"])), []).append(rec)


OSCE_ROLES = {"SOCIO_ACCIONISTA_TITULAR": "Partner / shareholder / owner", "REPRESENTANTE": "Legal representative", "REPRESENTANTE_LEGAL": "Legal representative",
              "ORGANO_ADMINISTRACION": "Board / management", "ORGANOS_ADMINISTRACION": "Board / management"}


def _pkey(name):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()).strip()


def dedupe_people(recs):
    """Person records with the same name and the same company (tax ID, or company name when there is none) become one,
    listing each distinct role once."""
    out = {}
    for r in recs:
        k = (_pkey(r.get("n")), (r.get("t") or "").strip() or _pkey(r.get("co")))
        e = out.get(k)
        if e is None:
            out[k] = dict(r)
        elif r.get("r") and r["r"] not in e.get("r", "").split(" / "):
            e["r"] = " / ".join(x for x in (e.get("r"), r["r"]) if x)
    return list(out.values())


def merge_people(rows):
    """One row per person per company: the same name (ignoring case, accents and spacing) listed several times is merged,
    keeping each distinct role once and the earliest start date."""
    out = {}
    for name, role, since in rows:
        k = re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()).strip()
        if not k:
            continue
        e = out.setdefault(k, [name, [], ""])
        if role and role not in e[1]:
            e[1].append(role)
        if since and (not e[2] or since < e[2]):
            e[2] = since
    return [(n, " / ".join(r), d) for n, r, d in out.values()]


def peru_osce_people(tmp):
    """Peru: OECE/OSCE Registro Nacional de Proveedores - people declared by state suppliers: partners, shareholders or
    owners, legal representatives and members of management bodies, by supplier RUC. ID numbers are not kept."""
    people = {}
    a = _latest("pe_osce-files", r"conformacion_juridica\.csv$")
    if not a:
        return people
    with open(fetch(a["url"], tmp / "pe_osce.csv"), encoding="latin-1", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="|"):
            ruc = (r.get("RUC") or "").strip(); name = (r.get("NOMBRE_RAZONODENOMINACIONSOCIAL") or "").strip()
            if not ruc or not name:
                continue
            t = (r.get("TIPO_CONF_JURIDICA") or "").strip().upper()
            role = OSCE_ROLES.get(t, t.replace("_", " ").capitalize())
            d = (r.get("FECHA_INICIO_VIGENCIA") or "").strip()
            since = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and d.isdigit() else ""
            people.setdefault(ruc, []).append((name, role, since))
    return people


def peru_sanctions(tmp):
    """Peru: OECE/OSCE sanctions of state suppliers by RUC: debarments (inhabilitación) and fines from the Contracting
    Tribunal, court-ordered debarments, and contract penalties imposed by buying bodies."""
    out = {}
    def rows(fname):
        a = _latest("pe_osce-files", re.escape(fname) + r"$")
        if not a:
            return []
        with open(fetch(a["url"], tmp / ("pe_" + fname)), encoding="latin-1", errors="replace", newline="") as fh:
            return list(csv.DictReader(fh, delimiter="|"))
    dmy = lambda v: (lambda m: f"{m[3]}-{m[2]}-{m[1]}" if m else (v or "")[:10])(re.match(r"(\d{2})/(\d{2})/(\d{4})", v or ""))
    for r in rows("sancionadas.csv"):
        out.setdefault((r.get("RUC") or "").strip(), []).append([dmy(r.get("Desde")), dmy(r.get("Hasta")) or "—", "Debarred by the Contracting Tribunal (" + (r.get("Periodo_Inhabilitacion") or "").strip().lower() + ")", (r.get("Resolucion") or "").strip(), ""])
    for r in rows("sancionados_multa.csv"):
        out.setdefault((r.get("RUC") or "").strip(), []).append([dmy(r.get("Desde")), dmy(r.get("Hasta")), "Suspended and fined by the Contracting Tribunal (" + (r.get("Periodo_Suspension") or "").strip().lower() + ")", (r.get("Resolucion") or "").strip(), (r.get("Monto") or "").strip()])
    for r in rows("inhabilitaciones_judiciales.csv"):
        out.setdefault((r.get("RUC/DNI") or "").strip(), []).append([dmy(r.get("FechaInicioInhabilitacion")), dmy(r.get("FechaFinInhabilitacion")), "Debarred by court order: " + (r.get("OrganoJurisdiccional") or "").strip(), (r.get("NumeroResolucion") or "").strip(), ""])
    for r in rows("penalidades.csv"):
        out.setdefault((r.get("RUC CONTRATISTA") or "").strip(), []).append([dmy(r.get("FECHA PENALIDAD")), "", "Contract penalty: " + " · ".join(x for x in ((r.get("TIPO PENALIDAD") or "").strip(), (r.get("ENTIDAD CONTRATANTE") or "").strip(), (r.get("DESCRIPCION/MOTIVO") or "").strip()[:120]) if x), "Contract " + (r.get("ID CONTRATO") or "").strip(), (r.get("MONTO") or "").strip().replace(",", ".")])
    for v in out.values():
        v.sort(reverse=True)
    return out


def peru(sh, tmp):
    a = latest_asset("pe_sunat_ruc-files", "padron_reducido_ruc")
    if not a:
        return 0
    try:
        osce = peru_osce_people(tmp)
    except Exception as e:
        print("osce", e); osce = {}
    try:
        sanc = peru_sanctions(tmp)
    except Exception as e:
        print("pe sanctions", e); sanc = {}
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
            rec = {"id": "PE" + f[0], "n": f[1].strip(), "t": f[0], "s": " · ".join(x.capitalize() for x in [g(2), g(3)] if x),
                   "k": "", "a": addr + (f" (ubigeo {g(4)})" if g(4) else ""),
                   "x": "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc/FrameCriterioBusquedaWeb.jsp", "src": "SUNAT taxpayer register (padrón reducido)"}
            sx = sanc.get(f[0])
            if sx:
                rec["h"] = f"State-supplier sanctions and penalties (OECE): {len(sx)}, latest {sx[0][0]}: {sx[0][2]}"
                sh.detail("Peru", rec["id"], {"sx": sx[:40]})
            ps = merge_people(osce.get(f[0], []))
            if ps:
                rec["o"] = "; ".join(f"{pn} ({pr}{', since ' + d if d else ''})" for pn, pr, d in ps[:80])
                rec["src"] += "; OECE state-supplier register (RNP)"
                for pn, pr, d in ps:
                    sh.person("Peru", {"n": pn, "r": pr + (f", since {d}" if d else ""), "co": f[1].strip(), "t": f"RUC {f[0]}",
                                       "x": "https://www.datosabiertos.gob.pe/dataset/personas-declaradas-en-la-conformaci%C3%B3n-jur%C3%ADdica-de-proveedores-en-el-registro-nacional-de"})
            sh.company("Peru", rec)
            n += 1
    return n


def argentina(sh, tmp):
    """Argentina's IGJ register (companies registered in the City of Buenos Aires, including most large companies): the latest
    half-yearly snapshot, joined on the company number: entity, addresses, officers and partners, balance sheets, assemblies."""
    a = [x for x in release_assets("ar_igj-files") if re.search(r"igj-\d{4}-semestre-\d\.zip$", x["name"])]
    if not a:
        return 0, 0
    newest = max(a, key=lambda x: re.search(r"igj-(\d{4}-semestre-\d)", x["name"]).group(1))
    z = zipfile.ZipFile(fetch(newest["url"], tmp / "igj.zip"))
    def rows(part):
        n = [x for x in z.namelist() if f"igj-{part}-" in x]
        if not n:
            return
        with z.open(n[0]) as fh:
            yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig", errors="replace", newline=""))
    ent = {}
    for r in rows("entidades"):
        cuit = (r.get("cuit") or "").strip()
        ent[r["numero_correlativo"]] = {"id": "ARIGJ" + r["numero_correlativo"], "n": (r.get("razon_social") or "").strip(),
            "t": f"{cuit[:2]}-{cuit[2:10]}-{cuit[10:]}" if len(cuit) == 11 else cuit, "k": (r.get("descripcion_tipo_societario") or "").strip().capitalize(),
            "s": ("Removed from the register" + (f": {r['detalle_baja'].strip().lower()}" if r.get("detalle_baja") else "")) if r.get("dada_de_baja") else "Registered",
            "a": "", "x": "https://www.argentina.gob.ar/justicia/igj", "src": "IGJ (Inspección General de Justicia)", "_off": [], "_bal": "", "_asm": [0, ""], "_bl": [], "_al": []}
    for r in rows("domicilios"):
        e = ent.get(r["numero_correlativo"])
        if e:
            ad = ", ".join(x.strip().title() for x in [f"{r.get('calle', '')} {r.get('numero', '')}", r.get("localidad", ""), r.get("provincia", "")] if x and x.strip())
            e["a"] = (e["a"] + "; " if e["a"] else "") + f"{(r.get('descripcion_tipo_domicilio') or '').capitalize()}: {ad}" + (f" ({r['codigo_postal']})" if r.get("codigo_postal") else "")
    for r in rows("balances"):
        e = ent.get(r["numero_correlativo"])
        fb = r.get("fecha_balance") or ""
        if e:
            e["_bl"].append([fb, (r.get("capital_informado") or "").strip(), (r.get("fecha_presentacion") or "").strip()])
        if e and fb > e["_bal"][:8]:
            e["_bal"] = f"{fb} capital {r.get('capital_informado', '')} (filed {r.get('fecha_presentacion', '')})"
    for r in rows("asambleas"):
        e = ent.get(r["numero_correlativo"])
        if e:
            e["_asm"][0] += 1
            e["_al"].append([(r.get("fecha_realizacion") or "").strip(), (r.get("descripcion_tipo_asamblea") or "").strip(), (r.get("numero_asamblea") or "").strip(), (r.get("fecha_presentacion") or "").strip()])
            d = r.get("fecha_realizacion") or r.get("fecha_presentacion") or ""
            if d > e["_asm"][1]:
                e["_asm"][1] = d
    npp = 0
    for r in rows("autoridades"):
        e = ent.get(r["numero_correlativo"])
        name = (r.get("apellido_nombre") or "").strip()
        if not e or not name:
            continue
        role = (r.get("descripcion_tipo_administrador") or "").strip().capitalize()
        key = (norm(name), role)
        if len(e["_off"]) < 80 and key not in e.setdefault("_seen", set()):
            e["_seen"].add(key)
            e["_off"].append(f"{name} ({role})")
        sh.person("Argentina", {"n": name, "r": role, "co": e["n"], "t": e["t"], "x": "https://www.argentina.gob.ar/justicia/igj"})
        npp += 1
    fmt = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) >= 8 and d[:8].isdigit() else d
    for e in ent.values():
        off, bal, asm = e.pop("_off"), e.pop("_bal"), e.pop("_asm"); e.pop("_seen", None)
        bl, al = sorted(e.pop("_bl"), reverse=True)[:30], sorted(e.pop("_al"), reverse=True)[:30]
        d = {}
        if bl:
            d["bal"] = [[fmt(b), c, fmt(f)] for b, c, f in bl]
        if al:
            d["asm"] = [[fmt(a), t, n, fmt(f)] for a, t, n, f in al]
        if d:
            sh.detail("Argentina", e["id"], d)
        e["o"] = "; ".join(off)
        e["h"] = "; ".join(x for x in [f"Latest balance sheet: {fmt(bal[:8])}{bal[8:]}" if bal else "", f"{asm[0]} assemblies filed, latest {fmt(asm[1])}" if asm[0] else ""] if x)
        IGJ_BY_CUIT[e["t"].replace("-", "")] = e
        sh.company("Argentina", e)
    return len(ent), npp


IGJ_BY_CUIT = {}


BUCKET = 60000  # records per file: about 1-3 MB zipped, so a lookup loads one or two small files


def columnar(recs):
    """Store a file's records column by column (about 22% smaller once zipped): fields with the same value in every record
    are written once in "c"; "v" holds one list per other field, with "" where a record has no value. The app turns this
    back into records."""
    keys = sorted({k for r in recs for k in r})
    const = {k: recs[0].get(k) for k in keys if recs and all(r.get(k) == recs[0].get(k) for r in recs)}
    cols = [k for k in keys if k not in const]
    return {"_col": 1, "n": len(recs), "c": const, "v": {k: [r.get(k, "") for r in recs] for k in cols}}


def write(sh, out):
    """Group the two-letter name prefixes of each country into files of about BUCKET records, so there are dozens of files, not thousands."""
    shards = []
    for key, recs in sh.pe.items():  # one row per person per company, in every country
        sh.pe[key] = dedupe_people(recs)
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
                allrecs = [r for pp in g for r in data[(country, pp)]]
                parts = [allrecs[i:i + BUCKET] for i in range(0, len(allrecs), BUCKET)] or [[]]
                for pi, recs in enumerate(parts):  # one very common prefix (e.g. "co" for comercial) can exceed a file's size limit
                    raw = json.dumps(columnar(recs), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                    name = f"{kind}__{country.replace(' ', '_')}__{g[0]}-{g[-1]}" + (f"_{pi + 1}" if len(parts) > 1 else "") + ".zip"
                    p = out / "z" / name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                        z.writestr(name[:-4] + ".json", raw)
                    shards.append({"kind": kind, "country": country, "prefixes": g, "zip": name, "sha": hashlib.sha256(raw).hexdigest()[:16],
                                   "bytes": p.stat().st_size, "records": len(recs)})
    for country, recs in sorted(sh.dt.items()):
        raw_all = len(json.dumps(recs, ensure_ascii=False, separators=(",", ":")))
        nb = max(1, -(-raw_all // DT_RAW))
        buckets = [{} for _ in range(nb)]
        for rid, d in recs.items():
            buckets[dt_bucket(rid, nb)][rid] = d
        for bi, b in enumerate(buckets):
            lk, used = DT_LOOKUP.get(country, {}), set()
            for d in b.values():
                used |= {v[1:] for _, v in d.get("kv", []) if isinstance(v, str) and v.startswith("@")}
            meta = dict(DT_META.get(country, {}), lk={k: lk[k] for k in sorted(used) if k in lk})
            raw = json.dumps({"_meta": meta, **b}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            name = f"dt__{country.replace(' ', '_')}__{bi:03d}.zip"
            p = out / "z" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                z.writestr(name[:-4] + ".json", raw)
            shards.append({"kind": "dt", "country": country, "prefixes": [], "bucket": bi, "of": nb, "zip": name,
                           "sha": hashlib.sha256(raw).hexdigest()[:16], "bytes": p.stat().st_size, "records": len(b)})
    return shards


DT_META = {"Guatemala": {"news": {"src": "CICIG case pages and press releases that name the company (matched by name: check each page)", "cols": ["Date", "Page", "Link"]},
                         "ct": {"cur": "GTQ", "src": "Guatecompras procurement data (OCDS via the Open Contracting Partnership data registry), 2025 on"}},
           "Honduras": {"ct": {"cur": "HNL", "src": "HonduCompras / ONCAE procurement data (OCDS via the Open Contracting Partnership data registry), 2023 on"}},
           "Panama": {"ct": {"cur": "USD", "src": "PanamaCompra (DGCP) procurement data, OCDS via the Open Contracting Partnership data registry"}},
           "Bolivia": {"ct": {"cur": "BOB", "src": "SICOES procurement data published by AGETIC, OCDS via the Open Contracting Partnership data registry"}},
           "Costa Rica": {"ct": {"cur": "CRC", "src": "Poder Judicial purchases, OCDS via the Open Contracting Partnership data registry"}},
           "Mexico": {"sx": {"src": "SAT published taxpayer lists (Federal Tax Code Art. 69, 69-B and 69-B Bis)", "cols": ["List", "Details as published"]}, "est": {"src": "INEGI DENUE", "cols": ["Establishment", "Municipality", "State", "Staff", "Activity"]},
                      "ct": {"cur": "MXN", "src": "CompraNet federal procurement, OCDS published by QuiénEsQuién.Wiki via the Open Contracting Partnership data registry"}},
           "Argentina": {"bal": {"src": "IGJ: balance sheets filed (most recent 30)", "cols": ["Balance-sheet date", "Capital reported (ARS)", "Filed"]},
                         "asm": {"src": "IGJ: shareholders' and partners' meetings filed (most recent 30)", "cols": ["Meeting date", "Type", "Number", "Filed"]}},
           "Brazil": {"ct": {"cur": "BRL", "src": "Federal government purchases (SEGES, Compras.gov.br), OCDS via the Open Contracting Partnership data registry, 2024 on"}},
           "Chile": {"ct": {"cur": "CLP", "src": "ChileCompra (Mercado Público) procurement data, OCDS via the Open Contracting Partnership data registry, 2025 on"}},
           "Uruguay": {"ct": {"cur": "UYU", "src": "ARCE state purchases, OCDS via the Open Contracting Partnership data registry, 2023 on; amounts in the currency of each award"}},
           "Dominican Republic": {"ct": {"cur": "DOP", "src": "DGCP open data (Dirección General de Contrataciones Públicas): contracts awarded"}},
           "Peru": {"sx": {"cur": "PEN", "src": "OECE (formerly OSCE) Registro Nacional de Proveedores: sanctioned, fined and court-debarred suppliers, and contract penalties", "cols": ["From", "To", "Sanction or penalty", "Resolution or contract", "Amount (PEN)"]}},
           "Colombia": {"ct": {"cur": "COP", "src": "SECOP II public contracts (Colombia Compra Eficiente, via datos.gov.co), 2023 on", "link": "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID={}&isFromPublicArea=True"}},
           "Ecuador": {"fin": {"cur": "USD", "src": "Annual accounts filed with the Superintendencia de Compañías (ranking data)", "cols": EC_COLS},
                       "ct": {"cur": "USD", "src": "SERCOP public procurement data (OCDS), via the Open Contracting Partnership data registry, 2023 on",
                              "link": "https://www.compraspublicas.gob.ec/ProcesoContratacion/compras/"}}}
DT_RAW = 700_000  # raw bytes of detail per file (about 100-250 KB zipped, so a profile opens quickly)


def dt_bucket(rid, n):
    """Which detail file holds a company: FNV-1a of its id, the same sum the app computes."""
    h = 0x811C9DC5
    for ch in rid.encode("utf-8"):
        h = ((h ^ ch) * 0x01000193) & 0xFFFFFFFF
    return h % n


def main():
    out = pathlib.Path(sys.argv[1])
    tmp = pathlib.Path("/tmp/cobuild")
    tmp.mkdir(parents=True, exist_ok=True)
    sh, counts, errors = Shards(), {}, []
    only = {c.strip() for c in os.environ.get("ONLY", "").split(",") if c.strip()}
    if only:  # a fast build of some countries; the apps keep every other country's live files
        g = globals()
        for name, country, pair in (("peru", "Peru", False), ("argentina", "Argentina", True), ("argentina_bo", "Argentina", False),
                                    ("argentina_rns", "Argentina", False), ("argentina_ddjj", "Argentina", False), ("argentina_bcra", "Argentina", False), ("argentina_cnv", "Argentina", False), ("argentina_afip", "Argentina", False), ("chile", "Chile", False), ("chile_sma", "Chile", False), ("chile_sanantonio", "Chile", False), ("chile_contracts", "Chile", False), ("brazil_contracts", "Brazil", False), ("chile_probidad", "Chile", False),
                                    ("chile_cmf", "Chile", True), ("brazil", "Brazil", True), ("brazil_cvm", "Brazil", True), ("brazil_tse", "Brazil", False), ("brazil_aneel", "Brazil", False), ("brazil_paranagua", "Brazil", False), ("brazil_santos", "Brazil", False), ("brazil_cvm_extra", "Brazil", False),
                                    ("colombia", "Colombia", False), ("paraguay", "Paraguay", False), ("paraguay_sanciones", "Paraguay", False), ("mexico", "Mexico", False),
                                    ("mexico_denue", "Mexico", False), ("ecuador", "Ecuador", False), ("uruguay", "Uruguay", False), ("uruguay_anp_arribos", "Uruguay", False),
                                    ("dominican_republic", "Dominican Republic", False)):
            if country not in only and name in g:
                g[name] = (lambda *a, _p=pair, **k: (0, 0) if _p else 0)
        _ocds = g["ocds_suppliers"]
        g["ocds_suppliers"] = lambda sh_, country, *a, **k: _ocds(sh_, country, *a, **k) if country in only else 0
        print("fast build of", sorted(only))
    try:
        counts["Peru companies"] = peru(sh, tmp)
    except Exception as e:
        errors.append(f"peru: {e!r}"[:300])
    try:
        c, p = argentina(sh, tmp)
        counts["Argentina companies (IGJ register)"], counts["Argentina officers and partners (IGJ)"] = c, p
    except Exception as e:
        errors.append(f"argentina: {e!r}"[:300])
    for label, fn in (("Argentina people in Boletín Oficial company notices", argentina_bo), ("Argentina national company register (RNS, all provinces)", argentina_rns), ("Argentina officials: asset declarations and declared company holdings (Oficina Anticorrupción)", argentina_ddjj), ("Argentina financial institutions with shareholders, directors and auditors (BCRA)", argentina_bcra), ("Argentina securities-market agents: brokers, clearing agents, advisers, producers (CNV)", argentina_cnv), ("Argentina companies (AFIP tax register)", argentina_afip), ("Chile companies (SII and Register of Companies and Partnerships)", chile), ("Chile environmental sanction proceedings by facility (SMA)", chile_sma), ("Chile companies with public contracts won (ChileCompra)", chile_contracts),
                      ("Colombia companies (chambers of commerce, RUES)", colombia), ("Paraguay companies (DNIT taxpayer register and DNCP state suppliers)", paraguay), ("Paraguay sanctioned and debarred state suppliers (DNCP)", paraguay_sanciones)):
        try:
            counts[label] = fn(sh, tmp)
        except Exception as e:
            errors.append(f"{label}: {e!r}"[:300])
    try:
        c, p = brazil(sh, tmp)
        counts["Brazil companies (CNPJ: S.A. and capital of R$ 1 million or more)"], counts["Brazil partners and shareholders (CNPJ)"] = c, p
    except Exception as e:
        errors.append(f"brazil: {e!r}"[:300])
    try:
        counts["Chile officials' declared shareholdings (InfoProbidad)"] = chile_probidad(sh, tmp)
    except Exception as e:
        errors.append(f"chile_probidad: {e!r}"[:300])
    try:
        c, p = chile_cmf(sh, tmp)
        counts["Chile regulated companies (CMF)"], counts["Chile directors, executives and shareholders (CMF)"] = c, p
    except Exception as e:
        errors.append(f"chile_cmf: {e!r}"[:300])
    try:
        c, p = brazil_cvm(sh, tmp)
        counts["Brazil listed companies (CVM)"], counts["Brazil listed-company directors and shareholders (CVM)"] = c, p
    except Exception as e:
        errors.append(f"brazil_cvm: {e!r}"[:300])
    try:
        counts["Brazil election candidates and their declared assets (TSE 2022, 2024)"] = brazil_tse(sh, tmp)
    except Exception as e:
        errors.append(f"brazil_tse: {e!r}"[:300])
    try:
        counts["Brazil asset managers, advisers, intermediaries, agents and sanction proceedings (CVM)"] = brazil_cvm_extra(sh, tmp)
    except Exception as e:
        errors.append(f"brazil_cvm_extra: {e!r}"[:300])
    try:
        counts["Brazil vessel calls, agencies, operators and grain exporters at the Paraná ports (line-up)"] = brazil_paranagua(sh, tmp)
    except Exception as e:
        errors.append(f"brazil_paranagua: {e!r}"[:300])
    try:
        counts["Brazil vessel calls and shipping agencies at the Port of Santos (port authority)"] = brazil_santos(sh, tmp)
    except Exception as e:
        errors.append(f"brazil_santos: {e!r}"[:300])
    try:
        counts["Uruguay port arrivals: vessels and shipping agents (ANP)"] = uruguay_anp_arribos(sh, tmp)
    except Exception as e:
        errors.append(f"uruguay_anp_arribos: {e!r}"[:300])
    try:
        counts["Chile Port of San Antonio: vessel calls, agencies, lines and port companies"] = chile_sanantonio(sh, tmp)
    except Exception as e:
        errors.append(f"chile_sanantonio: {e!r}"[:300])
    try:
        counts["Brazil power sector: agents, plants with owners, ownership chains (ANEEL)"] = brazil_aneel(sh, tmp)
    except Exception as e:
        errors.append(f"brazil_aneel: {e!r}"[:300])
    try:
        counts["Brazil companies with federal contracts won (Compras.gov.br)"] = brazil_contracts(sh, tmp)
    except Exception as e:
        errors.append(f"brazil_contracts: {e!r}"[:300])
    for label, fn in (("Guatemala state suppliers (Guatecompras)", lambda sh, tmp: ocds_suppliers(sh, "Guatemala", "gt_ocds-files", "GT", "NIT", "GTQ", "Guatecompras, 2025 on", "https://www.guatecompras.gt/")),
                      ("Honduras state suppliers (HonduCompras, ONCAE)", lambda sh, tmp: ocds_suppliers(sh, "Honduras", "hn_ocds-files", "HN", "RTN", "HNL", "HonduCompras (ONCAE), 2023 on", "https://h2.honducompras.gob.hn/")),
                      ("Panama state suppliers (PanamaCompra, DGCP)", lambda sh, tmp: ocds_suppliers(sh, "Panama", "pa_ocds-files", "PA", "RUC", "USD", "PanamaCompra (DGCP)", "https://www.panamacompra.gob.pa/")),
                      ("Bolivia state suppliers (SICOES, via AGETIC)", lambda sh, tmp: ocds_suppliers(sh, "Bolivia", "bo_ocds-files", "BO", "NIT", "BOB", "SICOES (via AGETIC)", "https://www.sicoes.gob.bo/")),
                      ("Mexico federal government suppliers (CompraNet, via QuiénEsQuién.Wiki)", lambda sh, tmp: ocds_suppliers(sh, "Mexico", "mx_ocds-files", "MXC", "RFC", "MXN", "CompraNet federal procurement (via QuiénEsQuién.Wiki)", "https://www.quienesquien.wiki/")),
                      ("Costa Rica judiciary suppliers (Poder Judicial)", lambda sh, tmp: ocds_suppliers(sh, "Costa Rica", "cr_ocds-files", "CR", "Cédula jurídica", "CRC", "Poder Judicial de Costa Rica purchases", "https://pj.poder-judicial.go.cr/")),
                      ("Mexico companies on SAT taxpayer lists (Art. 69, 69-B)", mexico), ("Mexico companies and organisations in INEGI DENUE (with legal form)", mexico_denue), ("Ecuador companies (Superintendencia de Compañías, with filed accounts)", ecuador), ("Uruguay state suppliers (RUPE)", uruguay),
                      ("Dominican Republic companies (DGII register, with state-supplier details)", dominican_republic)):
        try:
            counts[label] = fn(sh, tmp)
        except Exception as e:
            errors.append(f"{label}: {e!r}"[:300])
    digits = lambda x: re.sub(r"\D", "", x)
    for country, release, keyof, keyrec, label, cur in (
            ("Chile", "cl_ocds-files", lambda i: digits(re.sub(r"[-‐]?[\dkK]$", "", re.sub(r"^[A-Z]{2}-[A-Z]+-", "", i))),
             lambda r: digits(r["id"][2:].split("-")[0]) if r["id"].startswith("CL") and not r["id"].startswith("CLCMF") else "", "ChileCompra, 2025 on", "CLP"),
            ("Brazil", "br_ocds-files", lambda i: digits(i)[-14:-6] if len(digits(i)) >= 14 else "", lambda r: r["id"][2:] if r["id"][2:].isdigit() else "", "federal purchases, Compras.gov.br, 2024 on", "BRL"),
            ("Uruguay", "uy_ocds-files", lambda i: digits(re.sub(r"^[A-Z]{2}-[A-Z]+-", "", i)), lambda r: digits(r["id"][2:]), "ARCE, 2023 on", "UYU"),
            ("Dominican Republic", "do_ocds-files", lambda i: digits(re.sub(r"^[A-Z]{2}-[A-Z]+-", "", i))[:9], lambda r: r["id"][2:], "DGCP, 2023 on", "DOP")):
        try:
            if not any(k for (c, k) in sh.co if c == country):
                continue
            if country == "Dominican Republic" and any("ct" in d for d in sh.dt.get(country, {}).values()):
                continue  # contracts already attached from the DGCP API
            won = ocds_won(release, tmp, keyof)
            print(country, "contracts matched", attach_contracts(sh, country, won, keyrec, label, cur), "of", len(won), "suppliers")
            del won
        except Exception as e:
            errors.append(f"{country} contracts: {e!r}"[:300])
    if CICIG_N:
        counts["Guatemala companies named in CICIG case material"] = CICIG_N
    shards = write(sh, out)
    man = {"counts": counts, "errors": errors, "shards": shards}
    out.mkdir(parents=True, exist_ok=True)
    (out / "companies.json").write_text(json.dumps(man, ensure_ascii=False))
    print(json.dumps({"counts": counts, "errors": errors, "shards": len(shards), "mb": sum(s["bytes"] for s in shards) // 1048576}))


if __name__ == "__main__":
    main()
