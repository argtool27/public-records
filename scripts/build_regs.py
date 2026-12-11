"""Build the "regs" set for Panama and the Dominican Republic from the regulator files in the do_regs and pa_regs releases:

  Dominican Republic: mining concessions (MEM, 1958 on), the general list of mining rights and the applications entered in
                      the public register of mining rights (DGM), one record per holder with every right.
  Panama:             SMV registered issuers (bonds, shares, funds) year by year, with instruments, law firm and contact
                      persons; SMV investment companies with their administrators and contacts; ASEP generation
                      concessions in operation, granted and in process (company, project, resource, MW, place).

The files are spreadsheet exports: each parser finds the header row itself. Phone numbers and emails are left out.
Usage: python3 build_regs.py OUT_DIR do_regs=DIR pa_regs=DIR"""
import collections, csv, glob, gzip, hashlib, json, os, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

H = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
SH = bc.Shards(); COUNTS = collections.Counter()
PHONE = re.compile(r"tel|correo|e-?mail|phone", re.I)


def read(path):
    raw = gzip.open(path, "rb").read()
    try:
        txt = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        l1 = raw.decode("latin-1")
        txt = raw.decode("cp850", errors="replace") if len(re.findall("[\x82\xa1\xa2\xa4\xa5\xad\xb5\x8d\x8b]", l1)) > len(re.findall("[\xe0-\xfa]", l1)) else l1   # some exports are DOS code page 850
    txt = txt.replace("\ufffd", "").replace("\ufeff", "").replace("\u00ef\u00bb\u00bf", "")
    txt = re.sub(r"(^|[;,\n])[^\w\s;,\"']{1,3}(\d)", r"\1\2", txt)   # a stray BOM or accent byte before row numbers in some files
    delim = ";" if txt.count(";") > txt.count(",") else ","
    return list(csv.reader(txt.splitlines(), delimiter=delim))


def clean(x):
    x = re.sub(r"\s+", " ", x or "").strip()
    return "" if x.lower() in ("n/a", "na", "no aplica", "-", "null") else x


def latest(folder, pat):
    f = sorted(glob.glob(os.path.join(folder, pat)))
    return f[-1] if f else None


def table(rows, must):
    """rows from the first row that holds every word in must (case-insensitive), as dicts"""
    for i, r in enumerate(rows):
        line = " ".join(r).lower()
        if all(m in line for m in must):
            head = [clean(c) for c in r]
            out = []
            for x in rows[i + 1:]:
                if not any(clean(c) for c in x):
                    continue
                out.append({head[j] or f"col{j}": clean(x[j]) for j in range(min(len(head), len(x)))})
            return out
    return []


# ---- Dominican Republic ----
def do_mining(folder):
    C = "Dominican Republic"
    hold = {}
    def ent(name):
        k = bc._pkey(name)
        return hold.setdefault(k, {"n": name, "rows": [], "kinds": collections.Counter(), "min": collections.Counter(), "prov": collections.Counter(), "status": collections.Counter()}) if k else None
    f = latest(folder, "do_regs_concesiones-de-exploracion*")
    if f:
        for r in table(read(f), ["titular", "estado"]):
            e = ent(r.get("TITULAR", ""))
            if not e:
                continue
            kind = r.get("CONCESIONES", "") or "Concesión"
            e["rows"].append([r.get("CÓDIGO", ""), r.get("NOMBRE", ""), kind.capitalize(), r.get("RECURSOS MINERALES", ""), r.get("ESTADO", "").capitalize(), r.get("FECHA DE SOLICITUD", ""), r.get("FECHA DE OTORGAMIENTO", ""),
                             r.get("FECHA DE VENCIMIENTO CON PRORROGA", "") or r.get("FECHA DE VENCIMIENTO", ""), r.get("ÁREA (HA)", ""), r.get("PROVINCIA(S)", ""), r.get("MUNICIPIO(S)", ""), "MEM concessions list"])
            e["kinds"][kind.capitalize()] += 1; e["status"][r.get("ESTADO", "").capitalize()] += 1
            for m in re.split(r",\s*", r.get("RECURSOS MINERALES", "")): e["min"][m.strip().capitalize()] += 1
            e["prov"][r.get("PROVINCIA(S)", "")] += 1
    for pat, src in (("do_regs_listado-general-derechos-mineros*", "DGM general list of mining rights"), ("do_regs_informe-de-solicitudes-inscritas*", "DGM public register: applications entered")):
        f = latest(folder, pat)
        if not f:
            continue
        for r in table(read(f), ["titular", "tipo de solicitud"]):
            e = ent(r.get("Titular", ""))
            if not e:
                continue
            code = next((v for k, v in r.items() if k.lower().startswith("c") and "digo" in k.lower()), "")
            when = " ".join(x for x in (r.get("Mes de Cambio", "") or r.get("Mes de Solicidtud", "") or r.get("Mes de Solicitud", ""), r.get("Año", "") or r.get("Ao", "")) if x)
            area = next((v for k, v in r.items() if "rea" in k.lower()), "")
            e["rows"].append([code, r.get("Nombre", ""), r.get("Tipo de Solicitud", ""), r.get("Recursos Minerales", ""), r.get("Estado", "").capitalize(), when, "", "", area, r.get("Provincia(s)", ""), r.get("Municipio(s)", ""), src])
            e["kinds"][r.get("Tipo de Solicitud", "")] += 1
            if r.get("Estado"): e["status"][r["Estado"].capitalize()] += 1
            for m in re.split(r",\s*", r.get("Recursos Minerales", "")):
                if m.strip() and m.strip().lower() != "n/a": e["min"][m.strip().capitalize()] += 1
            e["prov"][r.get("Provincia(s)", "")] += 1
    for k, e in hold.items():
        rid = "DOMN" + H(k)
        SH.company(C, {"id": rid, "n": e["n"], "e": "Company or organisation" if bc.CO_WORDS.search(e["n"]) or re.search(r"\b(S\.?\s?R\.?\s?L|C\.? ?X ?A|S\.?A\.?S?|E\.?I\.?R\.?L|INC|LTD)\b", e["n"], re.I) else "",
                       "s": f"{len(e['rows'])} mining rights or applications: " + "; ".join(f"{k2} ({n})" for k2, n in e["kinds"].most_common(3)) + (" · " + ", ".join(f"{s} {n}" for s, n in e["status"].most_common(3)) if e["status"] else ""),
                       "k": "Minerals: " + ", ".join(m for m, _ in e["min"].most_common(5)), "a": ", ".join(p for p, _ in e["prov"].most_common(3) if p),
                       "x": "https://datos.gob.do/organization/direccion-general-de-mineria", "src": "Dominican Republic mining rights (DGM register, MEM concessions)"})
        SH.detail(C, rid, {"mt": sorted(e["rows"], key=lambda x: x[5], reverse=True)[:300]})
    COUNTS["Dominican Republic mining rights holders (DGM, MEM)"] = len(hold)


# ---- Panama ----
def pa_smv(folder):
    C = "Panama"
    iss = {}
    def ent(name):
        name = clean(re.sub(r"\s*\(\d+\)\s*", " ", name))
        k = bc._pkey(name)
        if not re.search(r"[A-Za-z]{3}", name):
            return None
        return iss.setdefault(k, {"n": name, "years": {}, "inst": collections.Counter(), "shares": [], "firm": "", "contacts": [], "addr": "", "web": "", "kind": "Issuer", "admin": "", "res": ""}) if k else None
    for f in sorted(glob.glob(os.path.join(folder, "pa_regs_smv-de-emisores-registrados-*"))):
        y = re.search(r"-(\d{4})_", f).group(1)
        for r in read(f):
            cells = [clean(c) for c in r]
            if len(cells) >= 3 and re.search(r"[A-Za-z]{3}", cells[1]) and not re.search(r"[A-Za-z]", cells[0]):
                e = ent(cells[1])
                if e:
                    e["years"][y] = cells[2]; e["inst"][cells[2]] += 1
    for f in sorted(glob.glob(os.path.join(folder, "pa_regs_smv-de-emisores-con-acciones-registradas-*"))):
        y = re.search(r"-(\d{4})_", f).group(1)
        for r in read(f):
            cells = [clean(c) for c in r]
            if len(cells) >= 4 and re.search(r"[A-Za-z]{3}", cells[1]) and not re.search(r"[A-Za-z]", cells[0]):
                e = ent(cells[1])
                if e:
                    e["shares"].append([y, cells[2], cells[3], cells[4] if len(cells) > 4 else ""]); e["years"].setdefault(y, cells[2])
    PH = re.compile(r"^[\d\s()/+.-]{6,}$")
    for f in sorted(glob.glob(os.path.join(folder, "pa_regs_smv-de-*nformativo-de-emisores-*"))):
        y = re.search(r"-(\d{4})_", f).group(1)
        for r in read(f):
            cells = [clean(c) for c in r]
            cells = [c for c in cells if c and re.search(r"[A-Za-z]", c) and c.lower() not in ("n/d", "no aplica", "n/a")]   # drop row numbers and blanks: layouts differ by year
            if len(cells) < 3 or cells[0].lower().startswith(("emisor", "nombre", "superintendencia", "rep")):
                continue
            e = ent(cells[0])
            if not e:
                continue
            e["years"].setdefault(y, cells[1])
            for c in cells[2:]:
                if PH.match(c) or "@" in c:
                    continue   # phone numbers and emails are left out
                if re.match(r"(www\.|https?://)", c, re.I) or re.search(r"\.(com|net|org|pa|co)(\.|/|$)", c, re.I):
                    e["web"] = c
                elif re.search(r"\b(calle|ave|avenida|edif|torre|p\.?h\.?|corregimiento|urbani|v[ií]a|piso|oficina|plaza|costa del este|sector|boulevard|bulevar)\b", c, re.I):
                    e["addr"] = c
                elif re.search(r"&|abogados|asociados|\bLLP\b|law|legal", c, re.I) and len(c.split()) <= 8:
                    e["firm"] = c
                elif re.match(r"^[A-Za-zÁÉÍÓÚÑáéíóúñ'.\- ]{5,60}$", c) and 2 <= len(c.split()) <= 6 and (y, c) not in e["contacts"]:
                    e["contacts"].append((y, c))
    for f in sorted(glob.glob(os.path.join(folder, "pa_regs_smv-de-informativo-de-sociedades-de-inversion-*"))):
        y = re.search(r"-(\d{4})_", f).group(1)
        for r in table(read(f), ["social", "registro"]):
            e = ent(next((v for k, v in r.items() if "social" in k.lower()), ""))
            if not e:
                continue
            e["kind"] = "Investment company"; e["years"].setdefault(y, "Sociedad de inversión")
            for k, v in r.items():
                kl = k.lower()
                if "registro" in kl and v: e["res"] = v
                elif "administrador" in kl and v: e["admin"] = v
                elif "contacto" in kl and v and (y, v) not in e["contacts"]: e["contacts"].append((y, v))
                elif "abogados" in kl and v: e["firm"] = v
    for k, e in iss.items():
        rid = "PASM" + H(k)
        ys = sorted(e["years"])
        SH.company(C, {"id": rid, "n": e["n"], "e": "Company or organisation", "s": f"{e['kind']} registered with the Superintendencia del Mercado de Valores ({ys[0]}–{ys[-1]}): " + "; ".join(dict.fromkeys(v for v in e["years"].values() if v))[:160],
                       "k": "; ".join(x for x in (("Law firm: " + e["firm"]) if e["firm"] else "", ("Administrator: " + e["admin"]) if e["admin"] else "", e["res"]) if x)[:220], "a": e["addr"], "h": e["web"],
                       "o": "; ".join(f"{c} (contact {min(ys2)}{'–' + max(ys2) if len(ys2) > 1 else ''})" for c, ys2 in {c: {yy for yy, cc in e["contacts"] if cc == c} for _, c in e["contacts"]}.items())[:600], "x": "https://www.datosabiertos.gob.pa/organization/superintendencia-del-mercado-de-valores", "src": "Panama SMV: registered issuers and investment companies"})
        d = {"kv": [["Registered in", ", ".join(f"{y}: {v}" for y, v in sorted(e["years"].items()))], ["Law firm", e["firm"]], ["Investment administrator", e["admin"]], ["Registration resolution", e["res"]], ["Address", e["addr"]], ["Website", e["web"]]]}
        d["kv"] = [x for x in d["kv"] if x[1]]
        if e["shares"]: d["sv"] = e["shares"]
        SH.detail(C, rid, d)
        byname = {}
        for y, c in e["contacts"]:
            byname.setdefault(c, set()).add(y)
        for c, ys2 in byname.items():
            y = min(ys2) if len(ys2) == 1 else f"{min(ys2)}–{max(ys2)}"
            SH.person(C, {"n": c, "r": f"Contact person for the SMV ({y})" + (f"; investment administrator {e['admin']}" if e["admin"] and e["admin"].lower() != "autoadministrada" else ""), "co": e["n"], "x": "https://www.datosabiertos.gob.pa/organization/superintendencia-del-mercado-de-valores"})
        if e["admin"] and e["admin"].lower() != "autoadministrada":
            SH.person(C, {"n": e["admin"], "r": "Investment administrator (SMV register of investment companies)", "co": e["n"], "x": "https://www.datosabiertos.gob.pa/organization/superintendencia-del-mercado-de-valores"})
    COUNTS["Panama issuers and investment companies registered with the SMV"] = len(iss)


def pa_asep(folder):
    C = "Panama"
    cos = {}
    for f in sorted(set(glob.glob(os.path.join(folder, "pa_regs_*asep*")) + glob.glob(os.path.join(folder, "pa_regs_https-www-asep*")) + glob.glob(os.path.join(folder, "pa_regs_concesiones-en-tramite*")) + glob.glob(os.path.join(folder, "pa_regs_licencias-*")))):
        if "concesionarios" in f:
            continue   # radio and television concessionaires: pa_broadcast
        rows = read(f)
        base = os.path.basename(f).split("_2026-12")[0]
        yr = re.search(r"(20\d\d)", base)
        if "solar" in base:
            tag = "provisional solar licences"
        elif "licencia" in base:
            tag = "generation licences in commercial operation or test"
        else:
            tag = "concessions " + ("in operation" if "operacion" in base else ("granted" if "otorgadas" in base else ("in process" if "tramite" in base else "list")))
        src = f"ASEP {tag}" + (f" ({yr.group(1)})" if yr else "")
        t = table(rows, ["empresa"]) or table(rows, ["concesionario"])
        if not t:
            t = table(rows, ["nombre"])
        for r in t:
            name = next((v for k, v in r.items() if k.lower().startswith("empresa") or "concesionario" in k.lower()), "")
            if not name or not re.search(r"[A-Za-z]{3}", name):
                continue
            key = bc._pkey(name)
            e = cos.setdefault(key, {"n": clean(name), "rows": [], "mw": 0.0, "res": collections.Counter(), "prov": collections.Counter()})
            g = lambda *ws: next((v for k, v in r.items() if any(w in k.lower() for w in ws)), "")
            mw = g("(mw)", "mw", "capacidad")
            try:
                e.setdefault("mwp", {})[bc._pkey(g("proyecto", "nombre"))] = max(float(mw.replace(",", "")), e.get("mwp", {}).get(bc._pkey(g("proyecto", "nombre")), 0.0))
            except ValueError:
                pass
            loc = g("ubicaci")
            e["rows"].append([g("proyecto", "nombre"), g("recurso", "tipo", "tecnolog"), mw, g("provi") or loc.split("-")[0], g("distrito") or (loc.split("-")[1] if loc.count("-") > 1 else ""), g("corregimiento") or (loc.split("-")[2] if loc.count("-") > 1 else ""), g("inicio", "fecha"), g("condici", "estado", "estatus"), src])
            if g("recurso", "tipo", "tecnolog"): e["res"][g("recurso", "tipo", "tecnolog").capitalize()] += 1
            if g("provi"): e["prov"][g("provi").title()] += 1
    for k, e in cos.items():
        rid = "PAEP" + H(k)
        e["mw"] = sum(e.get("mwp", {}).values())
        seen = {}
        for x in e["rows"]:
            seen.setdefault((x[0], x[8]), x)
        rows = list(seen.values())
        SH.company(C, {"id": rid, "n": e["n"], "e": "Company or organisation", "s": f"Holder of {len({x[0] for x in rows})} ASEP generation concessions or licences" + (f", {e['mw']:,.0f} MW in the lists held" if e["mw"] else ""),
                       "k": "Resources: " + ", ".join(r for r, _ in e["res"].most_common(3)), "a": ", ".join(p for p, _ in e["prov"].most_common(3)), "x": "https://www.datosabiertos.gob.pa/organization/autoridad-nacional-de-los-servicios-publicos",
                       "src": "Panama ASEP: electricity generation concessions", "et": "power"})
        SH.detail(C, rid, {"ep": rows[:200]})
    COUNTS["Panama electricity generation concession holders (ASEP)"] = len(cos)


def pa_broadcast(folder):
    """Radio and television concessionaires (ASEP services 801, 802, 901, 902)."""
    C = "Panama"
    cos = {}
    for f in sorted(glob.glob(os.path.join(folder, "pa_regs_asep-resumen-de-concesionarios*"))):
        rows = read(f)
        base = os.path.basename(f)
        kind = ("Television" if "television" in base else "Radio") + (" type B (non-commercial)" if "tipo-b" in base else " type A (commercial)")
        if "television" in base:
            cur = ""
            for r in rows:
                cells = [clean(c) for c in r]
                filled = [c for c in cells if c]
                if not filled or cells[0].lower().startswith("concesionarios del") or cells[0].lower() == "canal":
                    continue
                if len(filled) == 1 and not cells[0].isdigit():
                    cur = cells[0]; continue
                if cur and cells[0]:
                    e = cos.setdefault(bc._pkey(cur), {"n": cur, "rows": [], "brands": set()})
                    e["rows"].append([kind, "Channel " + cells[0], cells[1] if len(cells) > 1 else "", cells[2] if len(cells) > 2 else "", cells[3] if len(cells) > 3 else ""])
                    if len(cells) > 2 and cells[2]: e["brands"].add(cells[2])
        else:
            for r in table(rows, ["concesionario", "frecuencia"]):
                name = r.get("Concesionario", "")
                if not name:
                    continue
                e = cos.setdefault(bc._pkey(name), {"n": name, "rows": [], "brands": set()})
                e["rows"].append([kind, r.get("Frecuencias", ""), r.get("Banda", ""), r.get("Nombre Comercial", ""), r.get("Area de Cobertura", "")])
                if r.get("Nombre Comercial"): e["brands"].add(r["Nombre Comercial"])
    for k, e in cos.items():
        rid = "PABC" + H(k)
        kinds = sorted({x[0].split(" type")[0] for x in e["rows"]})
        SH.company(C, {"id": rid, "n": e["n"], "e": "Company or organisation" if bc.CO_WORDS.search(e["n"]) or "," in e["n"] else "", "s": f"Holder of {len(e['rows'])} open {' and '.join(kinds).lower()} broadcasting concessions (ASEP)",
                       "k": ("Brands: " + ", ".join(sorted(e["brands"])[:6])) if e["brands"] else "", "x": "https://www.datosabiertos.gob.pa/organization/autoridad-nacional-de-los-servicios-publicos",
                       "src": "Panama ASEP: radio and television concessionaires", "et": "media"})
        SH.detail(C, rid, {"bc": e["rows"]})
    COUNTS["Panama radio and television concessionaires (ASEP)"] = len(cos)


# ---- Mexico: SAT import and export registers ----
RFC = r"([A-Z&Ñ]{3,4}\d{6}[A-Z0-9]{3})"


def mx_padron(folder):
    import pypdf
    C = "Mexico"
    ents = {}
    def ent(rfc, name):
        e = ents.setdefault(rfc, {"n": name, "rfc": rfc, "lists": [], "sectors": [], "susp": []})
        return e
    def lines(pat):
        f = latest(folder, pat)
        if not f:
            return
        for pg in pypdf.PdfReader(f).pages:
            for ln in (pg.extract_text() or "").splitlines():
                yield re.sub(r"\s+", " ", ln).strip()
    cut = ""
    f = latest(folder, "*mx_padron_Cifras.pdf")
    if f:
        m = re.search(r"Fecha de corte: (\d+ de \w+ de \d{4})", " ".join(pg.extract_text() or "" for pg in pypdf.PdfReader(f).pages))
        cut = m.group(1) if m else ""
    for ln in lines("*mx_padron_Pad_Imp.pdf"):
        m = re.match(r"^[\d,]+ " + RFC + r" (.+)$", ln)
        if m:
            ent(m.group(1), m.group(2))["lists"].append("Padrón de Importadores")
    for pat, lab in (("*mx_padron_Pad_Imp_Sec.pdf", "Padrón de Importadores de Sectores Específicos"), ("*mx_padron_Pad_Exp_Sec.pdf", "Padrón de Exportadores Sectorial")):
        for ln in lines(pat):
            m = re.match(r"^[\d,]+ " + RFC + r" (.+?) (\d\d/\d\d/\d{4}) (\d+) (.+)$", ln)
            if m:
                e = ent(m.group(1), m.group(2)); e["lists"].append(lab); e["sectors"].append([lab, m.group(5).rstrip("."), m.group(4), m.group(3)])
    for ln in lines("*mx_padron_ImportadoresActivos_CanastaBasica.pdf"):
        m = re.match(r"^[\d,]+ " + RFC + r" (.+?) (\d\d/\d\d/\d{4})$", ln)
        if m:
            e = ent(m.group(1), m.group(2)); e["lists"].append("Importadores activos de canasta básica (PACIC)"); e["sectors"].append(["Canasta básica (PACIC)", "Basic-basket importer", "", m.group(3)])
    for ln in lines("*mx_padron_ContribuyentesSuspendidos.pdf"):
        m = re.match(r"^[\d,]+ " + RFC + r" (.+?) ((?:[IVX]+(?:, )?)+) (\d\d/\d\d/\d{4}) (\w+)$", ln)
        if m:
            e = ent(m.group(1), m.group(2)); e["lists"].append("Suspended from the padrón"); e["susp"].append([m.group(4), "Suspension (causal " + m.group(3).strip() + ", " + m.group(5).lower() + ")"])
    X = "https://www.sat.gob.mx/minisitio/PadronImportadoresExportadores/material_adicional.html"
    nco = npe = 0
    for rfc, e in ents.items():
        person = len(rfc) == 13
        ls = list(dict.fromkeys(e["lists"]))
        s = "; ".join(ls) + (f" (cut-off {cut})" if cut else "")
        if person:   # individuals: name and lists only, as elsewhere in the app their RFC is not kept
            SH.person(C, {"n": e["n"].title(), "r": "SAT import/export registers: " + s + ("; " + "; ".join(f"{a}: {b}" for a, b in e["susp"]) if e["susp"] else "") + ("; sectors: " + "; ".join(x[1] for x in e["sectors"]) if e["sectors"] else ""),
                          "co": "", "x": X}); npe += 1
            continue
        rid = "MXPI" + rfc
        SH.company(C, {"id": rid, "n": e["n"], "t": "RFC " + rfc, "e": "Company or organisation", "s": s[:220], "k": "; ".join(dict.fromkeys(x[1] for x in e["sectors"]))[:200] + ("; SUSPENDED: " + "; ".join(f"{a} {b}" for a, b in e["susp"]) if e["susp"] else ""),
                       "x": X, "src": "SAT: Padrón de Importadores, Sectores Específicos, Exportadores Sectorial, suspended taxpayers"})
        d = {"kv": [["Lists", "; ".join(ls)], ["Cut-off date", cut]]}
        if e["sectors"]: d["ps2"] = e["sectors"]
        if e["susp"]: d["sx"] = [[a, "", b, "", ""] for a, b in e["susp"]]
        SH.detail(C, rid, d); nco += 1
    COUNTS["Mexico companies in SAT import and export registers (padrón)"] = nco
    COUNTS["Mexico individuals in SAT import and export registers (padrón)"] = npe


# ---- Guyana: government crude lifts announced by the Ministry of Natural Resources ----
def gy_lifts(folder):
    C = "Guyana"
    f = os.path.join(folder, "posts.jsonl.gz")
    if not os.path.exists(f):
        return
    lifts = {}
    posts = []
    MON = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1)}
    def iso(d):
        m = re.match(r"(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})", d) or re.match(r"([A-Za-z]+) (\d{1,2}),? (\d{4})", d)
        if not m:
            return d
        a, b, y = m.groups()
        day, mon = (a, b) if a.isdigit() else (b, a)
        return f"{y}-{MON.get(mon.lower(), 0):02d}-{int(day):02d}"
    DATE = r"(\d{1,2}\s*(?:st|nd|rd|th)?\s+[A-Z][a-z]+,?\s+\d{4}|[A-Z][a-z]+ \d{1,2},? \d{4})"
    for line in gzip.open(f, "rt", encoding="utf-8"):
        r = json.loads(line)
        t = r.get("text") or ""
        if "lift" not in (r.get("title", "") + t[:4000]).lower() or "barrel" not in t.lower():
            continue
        fpso = "Liza Unity" if "Liza Unity" in t else ("Liza Destiny" if "Liza Destiny" in t else "")
        n = 0
        for m in re.finditer(DATE + r"\s+([\d,]{6,})\s+([\d,]+\.\d\d)", t):
            d = iso(m.group(1))
            key = (d, m.group(2))
            if key not in lifts:
                lifts[key] = [d, fpso, m.group(2), m.group(3), r.get("link", "")]; n += 1
        m = re.search(r"On " + DATE + r",? ([\d,]+) barrels of oil were lifted from (Liza \w+)[^.]*?value of US\$ ?([\d,]+\.\d\d)", t)
        if m:
            d = iso(m.group(1))
            lifts.setdefault((d, m.group(2)), [d, m.group(3), m.group(2), m.group(4), r.get("link", "")])
        posts.append([r.get("date", "")[:10], r.get("title", ""), r.get("link", "")])
    if not lifts:
        return
    rows = sorted(lifts.values(), key=lambda x: x[0])
    rid = "GYLIFT0001"
    tot = sum(int(x[2].replace(",", "")) for x in rows)
    SH.company(C, {"id": rid, "n": "Government of Guyana crude oil lifts (Stabroek Block)", "e": "Government", "s": f"{len(rows)} government entitlement lifts announced by the Ministry of Natural Resources, {rows[0][0]} to {rows[-1][0]}: {tot:,} barrels",
                   "k": "Liza Destiny and Liza Unity FPSOs; proceeds paid into the Natural Resources Fund", "x": "https://mnr.gov.gy/category/press-releases/", "src": "Ministry of Natural Resources press releases"})
    SH.detail(C, rid, {"kv": [["Lifts announced", str(len(rows))], ["Barrels", f"{tot:,}"], ["Note", "Later lifts are reported in the Ministry of Finance's Natural Resource Fund reports and the mid-year and budget reports, not in MNR press releases"]],
                       "gl": rows, "gp": sorted(posts, reverse=True)})
    COUNTS["Guyana government crude oil lifts (Ministry of Natural Resources)"] = len(rows)


# ---- Ecuador: PRO ECUADOR exporter directory ----
def ec_exporters(folder):
    C = "Ecuador"
    f = os.path.join(folder, "exporters.jsonl.gz")
    if not os.path.exists(f):
        return
    n = 0
    for line in gzip.open(f, "rt", encoding="utf-8"):
        r = json.loads(line)
        name = clean(r.get("name") or "")
        if not name:
            continue
        ruc = (r.get("ruc") or "").strip()
        rid = "ECPX" + (ruc if re.fullmatch(r"\d{13}", ruc) else H(bc._pkey(name)))
        subs = ", ".join(r.get("subsectors") or [])
        prods = r.get("products") or []
        bits = [b for b in ((r.get("type") or "").capitalize(), (r.get("size") or "").split(" (")[0].capitalize(), subs) if b]
        person = bool(ruc) and ruc[2:3] < "6" and not re.search(r"\b(S\.?A\.?S?|LTDA|CIA|C\.A\.|COMPA|ASOCIACION|CORP|E\.?P\.?)\b", name)
        e = "Individual exporter (natural person with RUC)" if person else "Company or organisation"
        SH.company(C, {"id": rid, "n": name, "e": e, "t": ruc, "s": "Exporter listed in PRO ECUADOR's directory: " + "; ".join(bits) + (f"; {len(prods)} products" if prods else ""),
                       "k": ("Products: " + "; ".join(prods[:12])) if prods else "", "a": ", ".join(x for x in (r.get("city"), r.get("province")) if x),
                       "x": r.get("url") or "http://sgrn.proecuadorb2b.com.ec/MIPYME/Exportador/Index", "src": "PRO ECUADOR exporter directory (MIPYME al mundo)", "et": "trade"})
        kv = [[lab, r.get(k) or ""] for lab, k in (("RUC", "ruc"), ("Trade name", "trade_name"), ("Brand on card", "brand"), ("Company type", "type"), ("Size", "size"),
                                                   ("Province", "province"), ("City", "city"), ("Website", "web"), ("Sectors", "subsectors"))]
        kv = [[a, ", ".join(b) if isinstance(b, list) else b] for a, b in kv if b]
        if r.get("social"):
            kv.append(["Social networks", ", ".join(r["social"]) if isinstance(r["social"], list) else r["social"]])
        kv.append(["Last seen in the directory", r.get("last_seen") or r.get("fetched", "")[:10]])
        SH.detail(C, rid, {"kv": kv, "xp": [[p] for p in prods]})
        n += 1
    COUNTS["Ecuador exporters listed by PRO ECUADOR"] = n


# ---- Mexico: PDN Sistema 3 sanctioned companies and individuals ----
MX_STATES = {"01": "Aguascalientes", "02": "Baja California", "03": "Baja California Sur", "04": "Campeche", "05": "Coahuila", "06": "Colima", "07": "Chiapas", "08": "Chihuahua", "09": "Ciudad de México", "10": "Durango",
             "11": "Guanajuato", "12": "Guerrero", "13": "Hidalgo", "14": "Jalisco", "15": "Estado de México", "16": "Michoacán", "17": "Morelos", "18": "Nayarit", "19": "Nuevo León", "20": "Oaxaca", "21": "Puebla",
             "22": "Querétaro", "23": "Quintana Roo", "24": "San Luis Potosí", "25": "Sinaloa", "26": "Sonora", "27": "Tabasco", "28": "Tamaulipas", "29": "Tlaxcala", "30": "Veracruz", "31": "Yucatán", "32": "Zacatecas"}
PDN_COLL = {"faltas_graves_personas_morales": "Company: serious offence", "faltas_graves_personas_fisicas": "Private individual: serious offence",
            "faltas_administrativas_graves": "Public servant: serious administrative offence", "faltas_administrativas_no_graves": "Public servant: non-serious administrative offence"}


def _w(x):
    return re.sub(r"_", " ", str(x or "")).strip().capitalize()


def _v(x):
    """A PDN value may be a string, a {clave, valor} pair, or that pair as a JSON string."""
    if isinstance(x, str) and x.startswith("{"):
        try:
            x = json.loads(x)
        except ValueError:
            pass
    if isinstance(x, dict):
        return str(x.get("valor") or x.get("clave") or "")
    return str(x or "")


def mx_pdn(folder):
    C = "Mexico"
    X = "https://www.plataformadigitalnacional.org/sancionados"
    SRC = "Plataforma Digital Nacional, Sistema 3 (sanctioned public servants and private parties)"
    cos, n = {}, 0
    for coll, label in PDN_COLL.items():
        f = os.path.join(folder, f"{coll}.jsonl.gz")
        if not os.path.exists(f):
            continue
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            g = r.get("datosGenerales") or {}
            company = coll == "faltas_graves_personas_morales"
            if company:
                name = clean(g.get("nombreRazonSocial") or "")
            else:
                name = clean(" ".join(_v(g.get(k)) for k in ("nombres", "primerApellido", "segundoApellido")))
            if not name:
                continue
            w = r.get("dondeCometioLaFalta") or {}
            body = clean(_v(w.get("nombreEntePublico")) or _v((r.get("entePublico") or {}).get("nombre")))
            state = MX_STATES.get(_v(w.get("entidadFederativa")), "")
            offences = "; ".join(x for x in (_w(fc.get("clave")) + (f" ({fc.get('valor')})" if fc.get("valor") else "") for fc in r.get("faltaCometida") or []) if x)
            facts = " ".join(clean(fc.get("descripcionHechos") or "") for fc in r.get("faltaCometida") or [])[:600]
            norms = "; ".join(f"{nn.get('nombreNormatividad') or ''} art. {nn.get('articulo') or ''}" + (f" fr. {nn.get('fraccion')}" if nn.get("fraccion") else "") for fc in r.get("faltaCometida") or [] for nn in fc.get("normatividadInfringida") or [])
            res = r.get("resolucion") or {}
            sanc, inh, fine = [], "", ""
            for t in r.get("tipoSancion") or []:
                k = _w(t.get("clave"))
                if t.get("inhabilitacion"):
                    i = t["inhabilitacion"]; dur = ", ".join(f"{i.get(a)} {u}" for a, u in (("plazoAnios", "years"), ("plazoMeses", "months"), ("plazoDias", "days")) if i.get(a))
                    inh = f"{i.get('fechaInicial') or ''} to {i.get('fechaFinal') or ''}" + (f" ({dur})" if dur else ""); k += ": " + inh
                if t.get("sancionEconomica") and (t["sancionEconomica"].get("monto") is not None):
                    e2 = t["sancionEconomica"]; fine = f"{e2.get('monto'):,} {e2.get('moneda') or 'MXN'}"; k += ": " + fine
                if t.get("indemnizacion") and isinstance(t["indemnizacion"], dict) and t["indemnizacion"].get("monto") is not None:
                    k += f": {t['indemnizacion'].get('monto'):,} {t['indemnizacion'].get('moneda') or 'MXN'}"
                if t.get("otro") and isinstance(t["otro"], dict) and t["otro"].get("denominacionSancion"):
                    k += ": " + clean(t["otro"]["denominacionSancion"])
                if t.get("suspensionActividades") and isinstance(t["suspensionActividades"], dict):
                    sa = t["suspensionActividades"]; k += f": {sa.get('fechaInicial') or ''} to {sa.get('fechaFinal') or ''}"
                sanc.append(k)
            links = " ".join(u for u in (res.get("urlResolucion"), res.get("urlResolucionFirme")) if u)
            row = [res.get("fechaResolucion") or r.get("fecha") or (r.get("date_created") or "")[:10], label, offences, body + (f" ({state})" if state else ""), clean(res.get("autoridadResolutora") or ""),
                   "; ".join(sanc), norms, facts, links, r.get("expediente") or "", r.get("_provider_name") or r.get("_provider") or ""]
            emp = r.get("empleoCargoComision") or {}
            post = clean(_v(emp.get("denominacion")) or _v(emp.get("nombre"))) if isinstance(emp, dict) else ""
            if isinstance(emp, dict) and _v(emp.get("nivelJerarquico")):
                post = (post + ", " if post else "") + _w(_v(emp.get("nivelJerarquico")))
            if isinstance(emp, dict) and not body:
                body = clean(_v(emp.get("nombreEntePublico")))
            if company:
                rfc = (g.get("rfc") or "").strip()
                key = rfc or bc._pkey(name)
                e = cos.setdefault(key, {"n": name, "rfc": rfc, "obj": clean(g.get("objetoSocial") or "")[:300], "rows": [], "addr": "", "fine": 0.0, "inh": ""})
                dm = g.get("domicilioMexico") or {}
                de = g.get("domicilioExtranjero") or {}
                if dm:
                    e["addr"] = ", ".join(x for x in (" ".join(_v(dm.get(k)) for k in ("tipoVialidad", "nombreVialidad", "numeroExterior", "numeroInterior")).strip(), _v(dm.get("coloniaLocalidad")), _v(dm.get("municipioAlcaldia")), MX_STATES.get(_v(dm.get("entidadFederativa")), _v(dm.get("entidadFederativa"))), _v(dm.get("codigoPostal"))) if x)
                elif de:
                    e["addr"] = ", ".join(_v(x) for x in (de.get("calle"), de.get("ciudad"), de.get("provincia"), de.get("pais")) if x)
                e["rows"].append(row)
                if inh: e["inh"] = inh
            else:
                rr = "; ".join(x for x in (label + (f" as {post}" if post else ""), offences, "sanction: " + "; ".join(sanc) if sanc else "", "resolved " + (res.get("fechaResolucion") or "") if res.get("fechaResolucion") else "",
                                           "authority: " + clean(res.get("autoridadResolutora") or "") if res.get("autoridadResolutora") else "", "file " + str(r.get("expediente")) if r.get("expediente") else "",
                                           "published by " + str(r.get("_provider_name") or "")) if x)
                SH.person(C, {"n": name, "r": rr[:900], "co": body or "(public body not given)", "x": links.split(" ")[0] if links else X})
                n += 1
    for key, e in cos.items():
        rid = "MXPD" + (e["rfc"] if re.fullmatch(r"[A-Z&Ñ]{3}\d{6}[A-Z0-9]{3}", e["rfc"]) else H(key))
        rows = sorted(e["rows"], reverse=True)
        SH.company(C, {"id": rid, "n": e["n"], "t": ("RFC " + e["rfc"]) if e["rfc"] else "", "e": "Company or organisation",
                       "s": f"Sanctioned for {len(rows)} serious offence{'s' if len(rows) > 1 else ''} (PDN Sistema 3)" + (": " + "; ".join(sorted({x[2] for x in rows if x[2]}))[:200] if any(x[2] for x in rows) else "") + (f"; disqualified {e['inh']}" if e["inh"] else ""),
                       "k": ("Business purpose: " + e["obj"])[:180] if e["obj"] else "", "a": e["addr"][:200], "x": X, "src": SRC, "et": "sanction"})
        SH.detail(C, rid, {"kv": [x for x in (["RFC", e["rfc"]], ["Address", e["addr"]], ["Business purpose", e["obj"]]) if x[1]], "pd": rows})
    COUNTS["Mexico companies sanctioned for serious offences (PDN Sistema 3)"] = len(cos)
    COUNTS["Mexico individuals and public servants sanctioned (PDN Sistema 3)"] = n


# ---- Central America: SUGEF (Costa Rica), SIBOIF (Nicaragua), CNBS (Honduras) ----
NI_PAGES = {"ni_siboif_bancos": "Bank", "ni_siboif_bancos_representacion": "Representative office of a foreign bank", "ni_siboif_bancos_auditores": "External auditor", "ni_siboif_bancos_centrales_riesgo": "Private credit bureau",
            "ni_siboif_tarjetas": "Non-bank card issuer", "ni_siboif_seguros": "Insurer", "ni_siboif_seguros_comercializadores": "Insurance seller", "ni_siboif_seguros_auxiliares": "Insurance auxiliary (adjuster, inspector)",
            "ni_siboif_reaseguro_corredores": "Reinsurance broker", "ni_siboif_reaseguro_sociedades": "Foreign reinsurer", "ni_siboif_valores_emisores": "Securities issuer", "ni_siboif_valores_instituciones": "Securities market institution",
            "ni_siboif_almacenes": "Bonded warehouse", "ni_siboif_instituciones": "Supervised institution"}
NI_DROP = {"Teléfono", "Web", "Observaciones"}


def _jl(folder, pid):
    f = os.path.join(folder, pid + ".json")
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else None


def _tbl(d):
    """the page's main table as dicts (first row = header)"""
    if not d or not d.get("tables"):
        return []
    t = max(d["tables"], key=len)
    head = [c["t"] for c in t[0]]
    return [{head[i]: c["t"] for i, c in enumerate(r) if i < len(head)} for r in t[1:] if any(c["t"] for c in r)]


def ca_regs(folder):
    # Costa Rica: SUGEF supervised entities (newest PDF list) and sanctions
    C = "Costa Rica"
    pdf = _jl(folder, "cr_sugef_entidades__pdf")
    cr = {}
    if pdf:
        txt = "\n".join(pdf["pages"])
        txt = re.sub(r"P\u00e1gina \d+ de \d+\s*\n\s*\n?\s*Uso Interno\s*", "", txt)
        asof = re.search(r"ACTUALIZADA AL (\d+ DE [A-Z]+ DE \d{4})", txt)
        asof = asof.group(1).title() if asof else ""
        heads = list(re.finditer(r"\n\s*\d\.\d+\s+([A-Z\u00c1\u00c9\u00cd\u00d3\u00da\u00d1 ,()/-]{6,}?)\s*\(Total: ?(\d+)\)", txt))
        for i, m in enumerate(heads):
            cat = m.group(1).strip().title().replace(" De ", " de ").replace(" Y ", " y ").replace(" Por ", " por ").replace(" Del ", " del ")
            seg = txt[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(txt)]
            seg = seg.split("\n2. ENTIDADES")[0] if "\n2. " in seg and "Conglomerado" in seg else seg
            for m2 in re.finditer(r"(?:^|\n)\s*\d+\.\s+(.+?)\s+(\d-\d{3}-\d{6})", seg, re.S):
                name = re.sub(r"\s+", " ", m2.group(1)).strip()
                if len(name) > 120 or "\n\n" in m2.group(1).strip():
                    continue
                e = cr.setdefault(m2.group(2), {"n": name, "cats": [], "rows": []})
                if cat not in e["cats"]: e["cats"].append(cat)
        # conglomerates: "N. Conglomerado Financiero X" followed by member lines ending in a percentage
        for m in re.finditer(r"\n\s*\d+\.\s+((?:Conglomerado|Grupo) Financiero [^\n]+?)\s*\n(.*?)(?=\n\s*\d+\.\s+(?:Conglomerado|Grupo) Financiero|\Z)", txt, re.S):
            group = re.sub(r"\s+", " ", m.group(1)).strip()
            body = re.sub(r"\n", " ", m.group(2))
            body = re.sub(r"Entidad\s+Domicilio Legal.*?NG-\d/", "", body, flags=re.S)
            members = re.findall(r"(.+?)\s+(Costa Rica|Panam\u00e1|Guatemala|El Salvador|Honduras|Nicaragua|Estados Unidos|Bahamas|Colombia|M\u00e9xico|Puerto Rico|Islas Caim\u00e1n|Rep\u00fablica Dominicana)\s+((?:Superintendencia|Banco Central|Comisi\u00f3n|Superintendencia)[^%]+?)\s+(\d+\.\d+%)", body)
            if not members:
                continue
            gid = "CRSG" + H(bc._pkey(group))
            rows = [[re.sub(r"\s+", " ", a).strip(" ,"), dom, re.sub(r"\s+", " ", sup).strip(), pct] for a, dom, sup, pct in members]
            SH.company(C, {"id": gid, "n": group, "e": "Financial conglomerate", "s": f"Financial conglomerate supervised in Costa Rica: {len(rows)} entities (SUGEF list, {asof})", "k": "Members: " + "; ".join(r[0] for r in rows[:5]),
                           "x": "https://www.sugef.fi.cr/entidades_supervisadas/lista_entidades_supervisadas_por_SUGEF.aspx", "src": "SUGEF: list of supervised entities (conglomerates)", "et": "finance"})
            SH.detail(C, gid, {"cg": rows})
            for r in rows:
                k = next((kk for kk, e in cr.items() if bc._pkey(e["n"]) == bc._pkey(r[0])), None)
                if k:
                    cr[k]["rows"].append([group, r[1], r[2], r[3]])
                SH.person(C, {"n": r[0], "r": f"Member entity of the conglomerate ({r[3]} of aggregated assets; supervised by {r[2]})", "co": group, "x": "https://www.sugef.fi.cr/entidades_supervisadas/lista_entidades_supervisadas_por_SUGEF.aspx"})
    san = _tbl(_jl(folder, "cr_sugef_sanciones"))
    sx = {}
    for r in san:
        name = clean(r.get("Entidad", ""))
        if name:
            sx.setdefault(bc._pkey(name), []).append([r.get("Firmeza de la sanci\u00f3n", ""), r.get("Acto final SUGEF", ""), r.get("Resoluci\u00f3n del CONASSIF que confirma sanci\u00f3n", ""), r.get("Tipo Sanci\u00f3n", ""), r.get("Monto de la Sanci\u00f3n", ""), r.get("Norma", "")])
    for ced, e in cr.items():
        rid = "CRSF" + ced.replace("-", "")
        key = bc._pkey(e["n"])
        d = {"kv": [["C\u00e9dula jur\u00eddica", ced], ["Categories (SUGEF list)", "; ".join(e["cats"])], ["List as of", asof]]}
        if e["rows"]: d["cg"] = e["rows"]
        if key in sx: d["sn"] = sx.pop(key)
        SH.company(C, {"id": rid, "n": e["n"], "t": "C\u00e9dula jur\u00eddica " + ced, "e": "Financial entity supervised by SUGEF", "s": "Supervised by SUGEF: " + "; ".join(e["cats"]) + (f" ({asof})" if asof else "") + ("; sanctioned by SUGEF" if "sn" in d else ""),
                       "x": "https://www.sugef.fi.cr/entidades_supervisadas/lista_entidades_supervisadas_por_SUGEF.aspx", "src": "SUGEF: list of supervised entities", "et": "finance"})
        SH.detail(C, rid, d)
    for key, rows in sx.items():
        name = next(r.get("Entidad") for r in san if bc._pkey(r.get("Entidad", "")) == key)
        rid = "CRSS" + H(key)
        SH.company(C, {"id": rid, "n": name, "e": "Financial entity", "s": f"Sanctioned by SUGEF ({len(rows)} sanction{'s' if len(rows) > 1 else ''}): " + rows[0][3][:150], "x": "https://www.sugef.fi.cr/informacion_relevante/Sanciones/index.aspx", "src": "SUGEF: sanctions imposed", "et": "sanction"})
        SH.detail(C, rid, {"sn": rows})
    COUNTS["Costa Rica financial entities supervised by SUGEF"] = len(cr)
    COUNTS["Costa Rica entities sanctioned by SUGEF"] = len(san)
    # Nicaragua: SIBOIF supervised institutions and sanctions
    C = "Nicaragua"
    ni = {}
    for pid, label in NI_PAGES.items():
        d = _jl(folder, pid)
        for r in _tbl(d):
            name = clean(r.get("Instituciones", ""))
            if not name:
                continue
            e = ni.setdefault(bc._pkey(name), {"n": name, "kinds": [], "kv": [], "pages": set()})
            kind = clean(r.get("Tipo Instituci\u00f3n", "")) or label
            if kind not in e["kinds"]: e["kinds"].append(kind)
            for k, v in r.items():
                v = clean(v)
                if k in NI_DROP or k == "Instituciones" or not v or v == "Ir a Web" or [k, v] in e["kv"]:
                    continue
                e["kv"].append([k, v])
            e["pages"].add(d["url"])
    sn = {}
    for r in _tbl(_jl(folder, "ni_siboif_sanciones")):
        name = clean(r.get("Entidad Sancionada", ""))
        if name:
            sn.setdefault(bc._pkey(name), []).append([r.get("Fecha Sanci\u00f3n", ""), r.get("Resoluci\u00f3n", ""), "", r.get("Causa de la Sanci\u00f3n", ""), r.get("Monto Sanci\u00f3n", ""), ""])
    for key, e in ni.items():
        rid = "NISB" + H(key)
        d = {"kv": e["kv"]}
        if key in sn: d["sn"] = sn.pop(key)
        SH.company(C, {"id": rid, "n": e["n"], "e": "Financial entity supervised by SIBOIF", "s": "Supervised by the Superintendencia de Bancos (SIBOIF): " + "; ".join(e["kinds"]) + ("; sanctioned" if "sn" in d else ""),
                       "a": next((v for k, v in e["kv"] if k == "Direcci\u00f3n"), "")[:200], "x": sorted(e["pages"])[0], "src": "SIBOIF: supervised institutions", "et": "finance"})
        SH.detail(C, rid, d)
    for key, rows in sn.items():
        name = next(r.get("Entidad Sancionada") for r in _tbl(_jl(folder, "ni_siboif_sanciones")) if bc._pkey(r.get("Entidad Sancionada", "")) == key)
        rid = "NISS" + H(key)
        SH.company(C, {"id": rid, "n": name, "e": "Financial entity", "s": f"Sanctioned by SIBOIF ({len(rows)}): " + rows[0][3][:150], "x": "https://www.superintendencia.gob.ni/nosotros/informacion-publica/sanciones", "src": "SIBOIF: sanctions imposed", "et": "sanction"})
        SH.detail(C, rid, {"sn": rows})
    COUNTS["Nicaragua financial institutions supervised by SIBOIF"] = len(ni)
    COUNTS["Nicaragua entities sanctioned by SIBOIF"] = sum(1 for _ in _tbl(_jl(folder, "ni_siboif_sanciones")))



def hn_cnbs(folder):
    """Honduras CNBS public registers published as PDFs: remittance companies (registration cards with representative,
    directors and shareholders), loss adjusters and insurance auxiliaries (natural and legal persons). Individuals' identity
    numbers, phones and emails are left out."""
    C = "Honduras"
    X = "https://www.cnbs.gob.hn/registros-publicos/"
    n = 0
    d = _jl(folder, "hn_cnbs_remesadoras__pdf")
    if d:
        full = "\n".join(d["pages"])
        txt = re.sub(r"Gerencia de Protección al Usuario Financiero\s*\nDepartamento de Registros Públicos.*?P á g i n a\s+\d+ \| \d+\s*", "\n", full, flags=re.S)
        asof = re.search(r"Honduras C\. A\., (\d+ de \w+ de \d{4})", full)
        cards = re.split(r"TARJETA DE REGISTRO", txt)[1:]

        def fld(c, lab):
            m = re.search(r"(?m)^\s*" + lab + r"\s+(.+?)\s*$", c)
            return clean(m.group(1)) if m else ""
        for c in cards:
            name = fld(c, "Razón Social")
            if not name:
                continue
            rtn = fld(c, r"R\.T\.N\.?")
            rid = "HNRM" + (re.sub(r"\D", "", rtn) if rtn else H(bc._pkey(name)))
            addr = fld(c, "Dirección") + (", " + fld(c, "Ciudad") if fld(c, "Ciudad") else "")
            kv = [["RTN", rtn], ["Trade name", fld(c, "Nombre Comercial")], ["Type", fld(c, "Tipo de Compañía")], ["Main activity", fld(c, "Actividad Principal del Negocio")],
                  ["CNBS registration resolution", fld(c, r"No\. de Resolución de Inscripción")], ["Registered", fld(c, r"Fecha de resolución de Inscripción")], ["Commercial register", fld(c, r"No\. de Registro")],
                  ["Subscribed capital", fld(c, "Capital Suscrito en Lempiras")], ["Paid capital", fld(c, "Capital Pagado en Lempiras")], ["Address", addr], ["Card date", asof.group(1) if asof else ""]]
            officers = []
            m = re.search(r"REPRESENTANTE LEGAL\s*\nNombre (.+?)\s*\nCargo (.+?)\s*\n", c)
            if m:
                officers.append([clean(m.group(1)), "Legal representative: " + clean(m.group(2)), "", ""])
            m = re.search(r"GERENTE GENERAL\s*\n\s*Nombre (.+?)\s*\n", c)
            if m and not any(o[0] == clean(m.group(1)) for o in officers):
                officers.append([clean(m.group(1)), "General manager", "", ""])
            m = re.search(r"AUDITOR EXTERNO\s*\n\s*Razón Social (.+?)\s*\n", c)
            if m:
                officers.append([clean(m.group(1)), "External auditor", "", ""])
            for m in re.finditer(r"Nombre (.+?)\s*\n(?:Documento[^\n]*\n)?Nacionalidad (.+?)\s*\nCargo (.+?)\s*\nFecha de Inicio ([^\n]*)", c):
                officers.append([clean(m.group(1)), "Director: " + clean(m.group(3)), clean(m.group(2)), clean(m.group(4))])
            holders = []
            for m in re.finditer(r"Nombre (.+?)\s*\n(?:Documento[^\n]*\n)?Nacionalidad (.+?)\s*\nMonto ([^\n]*)\nParticipación ([^\n]*)\n(?:Fecha de Inicio ([^\n]*))?", c):
                holders.append([clean(m.group(1)), clean(m.group(4)), clean(m.group(3)), clean(m.group(2)), clean(m.group(5) or "")])
            act = fld(c, "Actividad Principal del Negocio")
            SH.company(C, {"id": rid, "n": name, "t": ("RTN " + rtn) if rtn else "", "e": "Company", "s": "Remittance company registered with the CNBS" + (f": {act}" if act else ""),
                           "k": ("Shareholders: " + "; ".join(f"{h[0]} ({h[1]})" for h in holders[:5])) if holders else "", "o": "; ".join(f"{o[0]} ({o[1]})" for o in officers)[:600], "a": addr[:200],
                           "x": X + "registro-de-sociedades-remesadoras/", "src": "CNBS: register of remittance companies", "et": "finance"})
            dd = {"kv": [x for x in kv if x[1]]}
            if officers:
                dd["of"] = officers
            if holders:
                dd["hs"] = holders
            SH.detail(C, rid, dd)
            for o in officers:
                SH.person(C, {"n": o[0], "r": o[1] + (f" ({o[2]})" if o[2] else "") + (f", since {o[3]}" if o[3] else ""), "co": name, "t": ("RTN " + rtn) if rtn else "", "x": X + "registro-de-sociedades-remesadoras/"})
            for h in holders:
                SH.person(C, {"n": h[0], "r": f"Shareholder, {h[1]}" + (f" ({h[3]})" if h[3] else ""), "co": name, "t": ("RTN " + rtn) if rtn else "", "x": X + "registro-de-sociedades-remesadoras/"})
            n += 1
    COUNTS["Honduras remittance companies registered with the CNBS"] = n
    d = _jl(folder, "hn_cnbs_ajustadores__pdf")
    m2 = 0
    if d:
        txt = "\n".join(d["pages"])
        date = re.search(r"Honduras, (\d+ de \w+ de \d{4})", txt)
        sec, kind = "", ""
        for line in txt.split("\n"):
            st = line.strip()
            if re.match(r"(AJUSTADORES|INVESTIGADORES|INSPECTORES|LIQUIDADORES|AUXILIARES)[A-Z ÁÉÍÓÚ]+$", st) and len(st) > 12:
                sec, kind = st.title(), ""
                continue
            if st in ("PERSONA NATURAL", "PERSONA JURÍDICA"):
                kind = st
                continue
            m = re.match(r"\s*(\d{1,3}) (.+?) ([A-Z]{2,4}-\d+) (No\.\s?\d+/[\d-]+)", line)
            if not m:
                continue
            name, reg, res = clean(m.group(2)), m.group(3), m.group(4)
            lf = re.search(r"^(.+?\b(?:S\.? ?de R\.? ?L\.?(?: de C\.? ?V\.?)?|S\.? ?A\.?(?: de C\.? ?V\.?)?|C[ií]a\.?(?: Ltda\.?)?|Ltda\.?|Inc\.?)) ?(.*)$", name)
            if lf or kind == "PERSONA JURÍDICA":
                rep = clean(lf.group(2)) if lf else ""
                name = clean(lf.group(1)) if lf else name
                rid = "HNAJ" + H(bc._pkey(name) + reg)
                SH.company(C, {"id": rid, "n": name, "e": "Company", "s": f"Registered with the CNBS as {sec.lower() or 'loss adjuster or insurance auxiliary'} ({reg}, resolution {res})", "o": (rep + " (legal representative)") if rep else "",
                               "x": X + "registro-de-ajustadores-de-perdidas-y-auxiliares-de-seguros/", "src": "CNBS: register of loss adjusters and insurance auxiliaries", "et": "finance"})
                SH.detail(C, rid, {"kv": [["Register number", reg], ["Registration resolution", res], ["Section", sec], ["Legal representative", rep], ["Register date", date.group(1) if date else ""]]})
                if rep:
                    SH.person(C, {"n": rep, "r": "Legal representative", "co": name, "x": X + "registro-de-ajustadores-de-perdidas-y-auxiliares-de-seguros/"})
            else:
                SH.person(C, {"n": name, "r": f"Registered with the CNBS as {sec.lower() or 'loss adjuster'} (natural person, {reg}, resolution {res})", "co": "Comisión Nacional de Bancos y Seguros (register)", "x": X + "registro-de-ajustadores-de-perdidas-y-auxiliares-de-seguros/"})
            m2 += 1
    COUNTS["Honduras loss adjusters and insurance auxiliaries registered with the CNBS"] = m2


# ---- Caribbean: BMA (Bermuda), FSRC (St Kitts and Nevis), FSC Barbados, FSC Jamaica ----
KN_PAGES = {"kn_fsrc_credit_unions": "Credit union", "kn_fsrc_development_bank": "Development bank", "kn_fsrc_insurance_agents": "Insurance agent", "kn_fsrc_insurance_brokers": "Insurance broker",
            "kn_fsrc_insurance_companies": "Insurance company", "kn_fsrc_escrow_agents": "Escrow agent", "kn_fsrc_casinos": "Casino", "kn_fsrc_distributor": "Gaming equipment distributor",
            "kn_fsrc_internet_gaming": "Internet gaming operator", "kn_fsrc_lottery": "Lottery operator", "kn_fsrc_lottery_agents": "Lottery agent", "kn_fsrc_slot_operator": "Slot machine operator",
            "kn_fsrc_slot_parlour": "Slot parlour", "kn_fsrc_supplier": "Gaming supplier", "kn_fsrc_money_services_businesses": "Money services business"}
KN_NAV = {"Contact Information", "Law Library", "Regulated Entities", "Service Providers", "Insurance", "Stay Informed", "Explore", "Help Center", "Browse Topics", "Credit Unions", "Development Bank",
          "Domestic Insurance", "Money Services Businesses", "Escrow Agents", "Gaming Entities", "Casinos", "Lottery", "Lottery Agents", "Slot Parlour", "Internet Gaming", "Slot Operator", "Distributor", "Supplier",
          "Insurance Companies", "Insurance Brokers", "Insurance Agents", "Foundations", "Companies", "Limited Partnerships", "Trusts", "Financial Services"}


def cb_regs(folder):
    # Bermuda
    C = "Bermuda"
    d = _jl(folder, "bm_bma_entities")
    n = 0
    if d and d.get("tables"):
        t = max(d["tables"], key=len)
        for r in t[1:]:
            cells = [c["t"] for c in r] + [""] * 5
            name, sector, addr, contact, det = cells[:5]
            if not name:
                continue
            pa = re.search(r"Principal Address\s*(.*?)(?:\s*Registered Address|$)", addr)
            ra = re.search(r"Registered Address\s*(.*)$", addr)
            lic = re.search(r"(?:License/Registration )?Type:\s*(.*?)(?:\s+(?:Effective Date|Liquidation Status|Class):|$)", det)
            eff = re.search(r"Effective Date:\s*([^A-Z]*\d{4})", det)
            liq = re.search(r"Liquidation Status:\s*(.*)$", det)
            rid = "BMBA" + H(bc._pkey(name) + sector)
            kv = [["Sector", sector], ["Licence / registration type", lic.group(1).strip() if lic else det.replace("---", "").strip()], ["Principal address", pa.group(1).strip() if pa else (addr if addr != "---" else "")],
                  ["Registered address", ra.group(1).strip() if ra else ""], ["Effective date", eff.group(1).strip() if eff else ""], ["Liquidation status", liq.group(1).strip() if liq else ""],
                  ["Contact (as published)", contact if contact and contact != "---" else ""]]
            kv = [x for x in kv if x[1]]
            SH.company(C, {"id": rid, "n": name, "e": "Entity regulated by the Bermuda Monetary Authority", "s": f"Regulated by the BMA: {sector}" + (f" ({lic.group(1).strip()})" if lic else "") + (f"; {liq.group(1).strip()}" if liq else ""),
                           "a": (pa.group(1).strip() if pa else "")[:200], "x": "https://www.bma.bm/regulated-entities", "src": "Bermuda Monetary Authority: regulated entities", "et": "finance"})
            SH.detail(C, rid, {"kv": kv})
            n += 1
    COUNTS["Bermuda entities regulated by the BMA"] = n
    # St Kitts and Nevis
    C = "Saint Kitts and Nevis"
    kn = {}
    for pid, label in KN_PAGES.items():
        d = _jl(folder, pid)
        if not d:
            continue
        for h in d.get("headings", []):
            h = clean(h)
            if not h or h in KN_NAV or len(h) < 3 or h.lower().startswith(("regulated", "help")):
                continue
            e = kn.setdefault(bc._pkey(h), {"n": h, "kinds": [], "url": d["url"]})
            if label not in e["kinds"]:
                e["kinds"].append(label)
    for k, e in kn.items():
        rid = "KNFS" + H(k)
        person = any(x in e["kinds"] for x in ("Insurance agent", "Escrow agent", "Lottery agent")) and not bc.CO_WORDS.search(e["n"]) and not re.search(r"\b(Ltd|Limited|Inc|Co|Bar|Shop|Mart|Store|Services|Enterprises|Supermarket|Snackette|&)\b", e["n"], re.I)
        if person:
            SH.person(C, {"n": e["n"], "r": "Registered with the FSRC as " + ", ".join(e["kinds"]).lower(), "co": "Financial Services Regulatory Commission (register)", "x": e["url"]})
        else:
            SH.company(C, {"id": rid, "n": e["n"], "e": "Entity regulated by the FSRC", "s": "Regulated by the Financial Services Regulatory Commission: " + ", ".join(e["kinds"]), "x": e["url"], "src": "FSRC St Kitts and Nevis: regulated entities", "et": "finance"})
            SH.detail(C, rid, {"kv": [["Categories", ", ".join(e["kinds"])]]})
    COUNTS["Saint Kitts and Nevis entities regulated by the FSRC"] = len(kn)
    # Barbados
    C = "Barbados"
    bb = {}
    for i in ("", "1", "2", "3"):
        d = _jl(folder, f"bb_fsc_entities__pdf{i}")
        if not d:
            continue
        u = d["pdf_url"]
        txt = "\n".join(d["pages"])
        if "Securities" in u:
            for line in txt.split("\n"):
                line = clean(line)
                if re.search(r"\b(Inc\.?|Limited|Ltd\.?|Bank|Corporation|Company|Trust|Capital|Markets|Management|Securities|Brokerage|Services)\b", line) and not line.startswith(("Securities Company", "Investment Adviser", "Registration date")):
                    name = re.split(r"\s{2,}", line)[0]
                    # the company name ends at a legal-form word; the rest of the line lists its brokers and traders
                    m = re.match(r"^(.*?\b(?:Inc\.?|Limited|Ltd\.?|\(Barbados\) Ltd\.?|Corporation|Company|N\.V\.)(?:\s*\([^)]*\))?)\s*(.*)$", name)
                    if not m:
                        continue
                    cname, rest = clean(m.group(1)), clean(m.group(2))
                    e = bb.setdefault(bc._pkey(cname), {"n": cname, "cats": [], "people": []})
                    if "Securities company or investment adviser" not in e["cats"]:
                        e["cats"].append("Securities company or investment adviser")
                    if rest:
                        e["people"].append(rest)
        elif "Insurance" in u or "licensed-Entities" in u:
            sec, dormant, assoc = "", False, ""
            SKIP = re.compile(r"^(No\. of|\(dissolved|NAME|ASSOCIATED INSURANCE COMPANY|LICENCE EFFECTIVE DATE|\(NEW LICENCEE\)|\d|NOVEMBER|Financial Services Commission|WWW\.|STATISTIC|CHART)")
            for line in txt.split("\n"):
                line = clean(line.replace("`", ""))
                if not line or SKIP.search(line) or len(line) < 4:
                    continue
                m = re.match(r"^(INSURANCE COMPANIES - Class \d Licence|INSURANCE SALESMEN - Class \d Licence|REGISTERED INSURANCE [A-Z -]+|REGISTERED ASSOCIATION OF UNDERWRITERS|QUALIFYING INSURANCE[A-Z -]*|EXEMPT INSURANCE[A-Z -]*)\s*$", line)
                if m:
                    sec, dormant, assoc = m.group(1).title().replace(" Of ", " of ").replace(" - Class", ", class"), False, ""; continue
                if line == "DORMANT":
                    dormant = True; continue
                individuals = bool(re.search(r"(?i)sub-agents|salesm", sec))
                if individuals:
                    if re.fullmatch(r"[A-Z0-9 .,&()'/-]{6,}", line):
                        assoc = line.title().replace("'S", "'s"); continue
                    if re.search(r"[\[\]\d]", line) or len(line.split()) < 2:
                        continue
                    bb.setdefault("__people", []).append([line, sec, assoc])
                    continue
                if re.fullmatch(r"[A-Z ,&()/-]{8,}", line):
                    continue
                e = bb.setdefault(bc._pkey(line), {"n": line, "cats": [], "people": []})
                cat = (sec or "Licensed insurance entity") + (" (dormant)" if dormant else "")
                if cat not in e["cats"]:
                    e["cats"].append(cat)
        elif "Credit" in u:
            on = False
            for line in txt.split("\n"):
                line = clean(line)
                if line.startswith("Credit Union Name"):
                    on = True; continue
                if on and line and not re.search(r"^(WWW|NOVEMBER|\d|Page)", line):
                    e = bb.setdefault(bc._pkey(line), {"n": line, "cats": [], "people": []})
                    if "Registered credit union" not in e["cats"]:
                        e["cats"].append("Registered credit union")
    for name, sec, assoc in bb.pop("__people", []):
        SH.person(C, {"n": name, "r": f"{sec} (FSC Barbados list, 30 November 2026)", "co": assoc or "Financial Services Commission (register)", "x": "https://www.fsc.gov.bb/regulated-entities"})
    for k, e in bb.items():
        rid = "BBFS" + H(k)
        SH.company(C, {"id": rid, "n": e["n"], "e": "Entity regulated by the FSC Barbados", "s": "Regulated by the Financial Services Commission (Barbados): " + "; ".join(e["cats"]), "o": "; ".join(e["people"])[:400],
                       "x": "https://www.fsc.gov.bb/regulated-entities", "src": "FSC Barbados: lists of registered and licensed entities (insurance sections as they read in the PDF)", "et": "finance"})
        SH.detail(C, rid, {"kv": [["Categories", "; ".join(e["cats"])]] + ([["Registered brokers and traders (as listed)", "; ".join(e["people"])]] if e["people"] else [])})
    COUNTS["Barbados entities regulated by the FSC"] = len(bb)
    # Jamaica
    C = "Jamaica"
    jm = {}
    for i in ("", "1", "2"):
        d = _jl(folder, f"jm_fsc_entities__pdf{i}")
        if not d:
            continue
        txt = "\n".join(d["pages"])
        m = re.search(r"Licensed ([A-Za-z &]+?) \(\d+\)", txt)
        label = ("Licensed " + m.group(1).strip()) if m else "Licensed service provider"
        for line in txt.split("\n"):
            line = clean(line)
            if not line or line.startswith("Financial Services Commission") or re.search(r"\(\d+\)\s*$", line):
                continue
            e = jm.setdefault(bc._pkey(line), {"n": line, "cats": []})
            if label not in e["cats"]:
                e["cats"].append(label)
    for k, e in jm.items():
        rid = "JMFS" + H(k)
        SH.company(C, {"id": rid, "n": e["n"], "e": "Entity licensed by the FSC Jamaica", "s": "Licensed by the Financial Services Commission (Jamaica): " + "; ".join(e["cats"]), "x": "https://www.fscjamaica.org/regulated-entities-individuals/", "src": "FSC Jamaica: lists of licensed trust and corporate service providers", "et": "finance"})
        SH.detail(C, rid, {"kv": [["Categories", "; ".join(e["cats"])]]})
    COUNTS["Jamaica trust and corporate service providers licensed by the FSC"] = len(jm)


# ---- Turks and Caicos, Belize, Haiti: regulators' lists (tables, headings or body text lines) ----
TC_PAGES = {"tc_fsc_banks_licensed_banks": "Licensed bank", "tc_fsc_company_managers_company_managers_agents": "Company manager or agent", "tc_fsc_domestic_insurance_insurance_agents": "Insurance agent",
            "tc_fsc_domestic_insurance_insurance_brokers": "Insurance broker", "tc_fsc_domestic_insurance_insurance_companies": "Domestic insurance company", "tc_fsc_domestic_insurance_insurance_sub_agents": "Insurance sub-agent",
            "tc_fsc_international_insurance_insurance_managers": "Insurance manager", "tc_fsc_international_insurance_non_us_direct_writers": "International insurer (non-US direct writer)",
            "tc_fsc_investment_dealers_investment_dealers_and_advisors": "Investment dealer or adviser", "tc_fsc_investments_mutual_funds_exempt_mutual_funds": "Exempt mutual fund",
            "tc_fsc_investments_mutual_funds_mutual_fund_administrators": "Mutual fund administrator", "tc_fsc_money_transmitters_licensed_money_transmitters": "Licensed money transmitter", "tc_fsc_trust_companies_licensed_trust_companies": "Licensed trust company"}
BZ_PAGES = {"bz_cbb_domestic_banks": "Domestic bank", "bz_cbb_international_banks": "International bank", "bz_cbb_credit_unions": "Credit union", "bz_cbb_moneylenders": "Moneylender or pawnbroker",
            "bz_cbb_other_fi": "Other licensed financial institution", "bz_cbb_psp": "Payment service provider or agent", "bz_cbb_remittance": "Remittance service provider or agent"}
HT_PAGES = {"ht_brh_banks": "Bank", "ht_brh_transfer": "Money transfer house", "ht_brh_exchange": "Bureau de change", "ht_brh_psp": "Electronic payment service provider"}
NAV_WORDS = re.compile(r"(?i)^(get to know|related content|prudential supervision|quick links|affiliate sites|sectors|about the|overview|legislation|policies|notices|forms|fee schedule|faq|how to apply|\w+ act$|actualit|la direction|le fmi|procédure|cartographie|banque de la république|liste des|bureaux de|maisons de|fournisseur|\d)")


TC_SUBSEC = re.compile(r"^(Life Insurance|Non-Life Insurance|Composite|Fund Managers|Execution Only Investment Dealer|Mutual Funds|Exempt Mutual Funds|Licensed [A-Z][a-z]+( [A-Z][a-z]+)*|Investment Dealers and Advisers|Insurance (Agents|Brokers|Sub-Agents|Companies|Managers)|Non \u2013 US Direct Writers|Mutual Fund Administrators)$")


def _tc_lines(d):
    """TCI list pages: the body text between the last nav 'FAQs' and the cookie notice; address/contact lines dropped."""
    L = d.get("lines") or []
    try:
        i = max(i for i, x in enumerate(L) if x == "FAQs"); j = L.index("We Use Cookies")
    except ValueError:
        return []
    out, sec, skip = [], "", False
    for x in L[i + 1:j]:
        if re.fullmatch(r"(Address|Tel|Fax|Contact Persons|Email|Website|Telephone):?", x):
            skip = True; continue
        if skip:
            skip = False; continue
        if TC_SUBSEC.match(x) or x in ("Domestic Insurance", "International Insurance"):
            sec = x if not x.startswith("Licensed") and x not in ("Insurance Agents", "Insurance Brokers", "Insurance Sub-Agents", "Insurance Companies", "Insurance Managers", "Mutual Fund Administrators", "Investment Dealers and Advisers", "Domestic Insurance", "International Insurance") else ""; continue
        if re.search(r"@|^\+?[\d() -]{7,}$|^www\.", x):
            continue
        out.append((x, sec))
    return out


def _ht_lines(d, marker):
    L = d.get("lines") or []
    idx = [i for i, x in enumerate(L) if x == marker]
    if not idx:
        return []
    out = []
    for x in L[idx[-1] + 1:]:
        if re.match(r"\d{1,2} \w+ \d{4}$|^\d", x) or x.startswith("Adresse") or x.startswith("www.") or "." in x and " " not in x:
            if re.match(r"\d{1,2} \w+ \d{4}$", x):
                break
            continue
        out.append((x, ""))
    # a trade name on the line after the legal name: keep the legal name only when the next line has no legal-form word
    return [(n, s) for n, s in out if re.search(r"\b(S\.?A\.?|Inc\.?|S\.A|Ltd|Bureau|Maison|Group|Holding|Telecom|Services|Transfer|Transf)", n) or n == out[0][0]]


def _list_entries(d, after=None):
    """names from a page's headings (Belize, Haiti) or its body text lines (TCI lists without tables), as published."""
    if d["id"].startswith("tc_fsc_"):
        return _tc_lines(d)
    if d["id"] in ("ht_brh_transfer", "ht_brh_exchange", "ht_brh_psp"):
        return _ht_lines(d, {"ht_brh_transfer": "Maisons de Transfert", "ht_brh_exchange": "Bureaux de Change", "ht_brh_psp": "Fournisseur de Services de paiement \u00e9lectronique (FSP)"}[d["id"]])
    out, src = [], d.get("headings") or []
    sec = ""
    for h in src:
        h = clean(h)
        if not h or NAV_WORDS.search(h) or len(h) < 3:
            continue
        if re.fullmatch(r"(Licensed |Domestic |International |Exempt )?(Banks|Insurance Companies|Insurance Agents|Insurance Brokers|Insurance Sub-Agents|Insurance Managers|Investment Dealers and Advisers|Mutual Funds|Mutual Fund Administrators|Money Transmitters|Trust Companies|Company Managers & Agents)", h):
            continue
        if re.fullmatch(r"(Single Store|Master Agent) (Moneylenders|Pawnbrokers)|International Banks with [AB] Class[^$]*|Life Insurance|Non-Life Insurance|Composite|Fund Managers|Execution Only Investment Dealer|Mutual Funds|Domestic Insurance|International Insurance|Non – US Direct Writers|Credit Unions|Domestic Banks|International Banks|Moneylenders|Payment Service Providers|Remittance Service Providers|Other Licensed Financial Institution|Other Financial Institutions", h):
            sec = h; continue
        out.append((h, sec))
    return out


def cb_regs2(folder):
    for C, pages, X, SRC, pre in (("Turks and Caicos Islands", TC_PAGES, "https://www.tcifsc.tc/", "Turks and Caicos Islands Financial Services Commission: licensed and regulated entities", "TCFS"),
                                   ("Belize", BZ_PAGES, "https://www.centralbank.org.bz/home/core-functions/prudential-supervision", "Central Bank of Belize: licensed institutions", "BZCB"),
                                   ("Haiti", HT_PAGES, "https://www.brh.ht/supervision-bancaire/", "Banque de la République d'Haïti: supervised institutions", "HTBR")):
        ents = {}
        for pid, label in pages.items():
            d = _jl(folder, pid)
            if not d:
                continue
            rows = []
            t = max(d["tables"], key=len) if d.get("tables") else None
            if t and len(t) > 1:
                head = [c["t"].lower() for c in t[0]]
                for r in t[1:]:
                    cells = [c["t"] for c in r] + [""] * 4
                    name = cells[0]
                    if not name:
                        continue
                    kv = []
                    for i, hname in enumerate(head[1:], 1):
                        v = cells[i] if i < len(cells) else ""
                        if v:
                            kv.append([hname.title(), re.sub(r"Tele:.*$", "", v).strip()])
                    rows.append((name, label, kv))
            else:
                for name, sec in _list_entries(d):
                    rows.append((name, label + (f" ({sec})" if sec else ""), []))
            for name, lab, kv in rows:
                base = re.sub(r"\s*\([^)]*\)\s*$", "", name) if C == "Belize" and re.search(r"\((Belmopan|Orange Walk|Cayo|Corozal|Dangriga|Independence|Punta Gorda|San Ignacio|Santa Elena|San Pedro|Belize City|Ladyville|Benque Viejo|Pound Yard|Corozal Town)\)$", name) else name
                e = ents.setdefault(bc._pkey(base), {"n": base, "cats": [], "kv": [], "branches": [], "url": d["url"]})
                if lab not in e["cats"]:
                    e["cats"].append(lab)
                for x in kv:
                    if x not in e["kv"]:
                        e["kv"].append(x)
                if base != name:
                    e["branches"].append(name[len(base):].strip(" ()"))
        for k, e in ents.items():
            rid = pre + H(k)
            cats = "; ".join(e["cats"])
            SH.company(C, {"id": rid, "n": e["n"], "e": "Entity regulated by the financial regulator", "s": f"{SRC.split(':')[0]}: {cats}" + (f"; branches or outlets: {', '.join(e['branches'][:6])}" if e["branches"] else ""),
                           "a": next((v for k2, v in e["kv"] if "address" in k2.lower()), "")[:200], "x": e["url"], "src": SRC, "et": "finance"})
            SH.detail(C, rid, {"kv": [["Categories", cats]] + e["kv"] + ([["Branches or outlets listed", ", ".join(e["branches"])]] if e["branches"] else [])})
        COUNTS[f"{C} entities licensed by the financial regulator"] = len(ents)


def ve_regs(folder):
    C = "Venezuela"
    X = "https://sudeban.gob.ve/index.php/bancario/"
    n = 0
    for pid, note in (("ve_sudeban_banks", ""), ("ve_sudeban_liquidation", "in liquidation")):
        for r in _tbl(_jl(folder, pid)):
            name = clean(r.get("NOMBRE", ""))
            if not name:
                continue
            rid = "VESB" + H(bc._pkey(name))
            officers = [[clean(r.get(k, "")), lab] for k, lab in (("PRESIDENTE", "President"), ("PRESIDENTE EJECUTIVO", "Executive president"), ("PRESIDENTE DE LA JUNTA DIRECTIVA", "Chair of the board")) if clean(r.get(k, ""))]
            SH.company(C, {"id": rid, "n": name, "e": "Bank supervised by SUDEBAN", "s": ("Bank in liquidation (SUDEBAN): " if note else "Bank supervised by SUDEBAN: ") + clean(r.get("TIPO_ENTIDAD", "")).lower(),
                           "o": "; ".join(f"{o[0]} ({o[1]})" for o in officers), "a": clean(r.get("DIRECCION", ""))[:200], "x": X, "src": "SUDEBAN: supervised banking institutions" + (" (in liquidation)" if note else ""), "et": "finance"})
            SH.detail(C, rid, {"kv": [["Type", clean(r.get("TIPO_ENTIDAD", ""))], ["Status", note or "supervised"], ["Address", clean(r.get("DIRECCION", ""))]], "of": [[o[0], o[1], "", ""] for o in officers]})
            for o in officers:
                for nm in re.split(r"\s+Y/O\s+", o[0]):
                    SH.person(C, {"n": nm.strip(), "r": o[1], "co": name, "x": X})
            n += 1
    m = 0
    for r in _tbl(_jl(folder, "ve_sudeban_pos_providers")):
        name = clean(r.get("Nombre de la empresa", ""))
        if not name:
            continue
        rid = "VEPV" + H(bc._pkey(name))
        SH.company(C, {"id": rid, "n": name, "e": "Company", "s": "Registered point-of-sale (POS) provider for the banking sector (SUDEBAN registration " + clean(r.get("N\u00b0 de Registro", "")) + ")", "a": clean(r.get("Direcci\u00f3n", ""))[:200],
                       "x": "https://sudeban.gob.ve/index.php/registro-proveedores-puntos-de-venta/", "src": "SUDEBAN: register of point-of-sale providers", "et": "finance"})
        SH.detail(C, rid, {"kv": [["Registration", clean(r.get("N\u00b0 de Registro", ""))], ["Address", clean(r.get("Direcci\u00f3n", ""))]]})
        m += 1
    COUNTS["Venezuela banks supervised by SUDEBAN"] = n
    COUNTS["Venezuela point-of-sale providers registered with SUDEBAN"] = m

CA_META = {"sn": {"title": "Sanctions by the regulator", "src": "SUGEF (Costa Rica) and SIBOIF (Nicaragua) lists of sanctions imposed", "cols": ["Final / date", "Regulator's act", "Confirming resolution", "Sanction", "Amount", "Rules"]},
           "cg": {"title": "Financial conglomerate", "src": "SUGEF list of supervised entities: conglomerates and their member entities with share of aggregated assets", "cols": ["Conglomerate / entity", "Domicile", "Supervisor", "Share of assets"]}}
META = {"Costa Rica": dict(CA_META), "Nicaragua": dict(CA_META),
        "Venezuela": {"of": {"title": "Officers", "src": "SUDEBAN list of supervised institutions", "cols": ["Name", "Post", "", ""]}},
        "Honduras": {**CA_META, "of": {"title": "Officers and directors", "src": "CNBS registration card (Departamento de Registros P\u00fablicos); identity numbers, phones and emails left out", "cols": ["Name", "Post", "Nationality", "Since"]},
                     "hs": {"title": "Shareholders", "src": "CNBS registration card, section Participaci\u00f3n accionaria", "cols": ["Shareholder", "Stake", "Amount (L.)", "Nationality", "Since"]}},
        "Dominican Republic": {"mt": {"title": "Mining rights and applications", "src": "Dirección General de Minería: general list of mining rights and applications entered in the public register; Ministerio de Energía y Minas: concessions 1958 on (datos.gob.do)",
                                       "cols": ["Code", "Name", "Type", "Minerals", "Status", "Applied / changed", "Granted", "Expires", "Area (ha)", "Provinces", "Municipalities", "Source list"]}},
        "Ecuador": {"xp": {"title": "Products offered for export", "src": "PRO ECUADOR exporter directory: products listed by the exporter", "cols": ["Product"]}},
        "Guyana": {"gl": {"title": "Government crude oil lifts", "src": "Ministry of Natural Resources press releases on government entitlement lifts and payments into the Natural Resources Fund", "cols": ["Bill of lading date", "FPSO", "Barrels", "Value (USD)", "Press release"]},
                   "gp": {"title": "Press releases on lifts", "src": "Ministry of Natural Resources (mnr.gov.gy)", "cols": ["Date", "Title", "Link"]}},
        "Mexico": {"pd": {"title": "Sanctions (PDN Sistema 3)", "src": "Plataforma Digital Nacional, Sistema 3 v2: sanctions reported by federal and state anticorruption secretariats; the links open the resolution where the provider published one", "cols": ["Resolved", "Kind", "Offence", "Public body where committed", "Resolving authority", "Sanction", "Rules infringed", "Facts (as published)", "Resolution", "File", "Reported by"]},
                   "ps2": {"title": "Sector registrations", "src": "SAT: Padrón de Importadores de Sectores Específicos and Padrón de Exportadores Sectorial (sector number and description, registration date)", "cols": ["Register", "Sector", "Sector no.", "Registered"]},
                   "sx": {"src": "SAT: taxpayers suspended from the import/export registers (causal under rule 1.3.3 of the Reglas Generales de Comercio Exterior, date, type)", "cols": ["Date", "", "Suspension", "", ""]}},
        "Panama": {"sv": {"title": "Registered shares and participation units", "src": "SMV: issuers with registered shares, year by year (datosabiertos.gob.pa)", "cols": ["Year", "Type", "Registration resolution", "Registered amount (USD)"]},
                   "ep": {"title": "Generation concessions and licences", "src": "ASEP: hydro and other generation concessions in operation, granted and in process; generation licences in commercial operation or test, month by month; provisional solar licences (datosabiertos.gob.pa)", "cols": ["Project", "Resource / technology", "MW", "Province", "District", "Corregimiento", "Start of operation", "Condition", "List"]},
                   "bc": {"title": "Broadcasting concessions", "src": "ASEP: concessionaires of open radio (services 801, 901) and television (802, 902)", "cols": ["Service", "Frequency / channel", "Band / format", "Brand", "Coverage area"]}}}


def main():
    out = pathlib.Path(sys.argv[1])
    inputs = dict(a.split("=", 1) for a in sys.argv[2:])
    errors = []
    for fn, key in ((do_mining, "do_regs"), (pa_smv, "pa_regs"), (pa_asep, "pa_regs"), (pa_broadcast, "pa_regs"), (mx_padron, "mx_padron"), (gy_lifts, "gy_mnr"), (ec_exporters, "ec_proecuador"), (mx_pdn, "mx_pdn_s3"), (ca_regs, "ca_regs"), (hn_cnbs, "ca_regs"), (cb_regs, "cb_regs"), (cb_regs2, "cb_regs"), (ve_regs, "ve_regs")):
        if key in inputs:
            try:
                fn(inputs[key])
            except Exception as ex:
                errors.append(f"{fn.__name__}: {ex!r}"[:300])
    bc.DT_META.clear(); bc.DT_META.update(META); bc.DT_RAW = 2_000_000
    shards = bc.write(SH, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("rg_" + x["zip"])); x["zip"], x["set"] = "rg_" + x["zip"], "regs"
    (out / "regs.json").write_text(json.dumps({"counts": dict(COUNTS), "errors": errors, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"counts": COUNTS, "errors": errors, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
