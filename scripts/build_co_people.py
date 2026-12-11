"""Build Colombia's people and regulated-company set ("copeople") for the Andes, Central America, Mexico & Caribbean app,
from the datos.gov.co files collected in the co_people-files release:

  pep             politically exposed persons (Función Pública / SIGEP)
  siri            Procuraduría SIRI: disciplinary sanctions and disqualifications of individuals
  sfc_entidades   entities supervised by the Superintendencia Financiera, with their legal representative
  sfc_directivos  legal representatives, board members, statutory auditors and compliance officers of those entities
  conflictos      conflict-of-interest declarations of officials and state contractors (Ley 2013 de 2019)
  hidrocarburos   ANH hydrocarbon contracts: contractors with their shares, operator, basin, stage
  top10000        Supersociedades: the 10,000 largest companies, five years of headline accounts
  secop_proveedores  SECOP II registered suppliers with their legal representative (when collected)

Every field each source publishes is kept, with ID numbers as published. Each politically exposed person is checked
against the SIRI file (same ID number: a firm match), the ICIJ Offshore Leaks officers linked to Colombia and the
sanctions lists (same full name in any order: a name match to verify, not proof).

Usage: python3 build_co_people.py OUT_DIR CO_PEOPLE_DIR [ICIJ_DIR] [SANCTIONS_DIR]"""
import collections, csv, glob, gzip, hashlib, json, os, pathlib, re, sys, unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

C = "Colombia"
DS = "https://www.datos.gov.co/d/"
csv.field_size_limit(10**9)
H = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]


def toks(s):
    return sorted(re.sub(r"[^A-Z ]", " ", unicodedata.normalize("NFKD", (s or "").upper()).encode("ascii", "ignore").decode()).split())


def nkey(s):
    t = toks(s)
    return " ".join(t) if len(t) >= 3 else ""


def clean(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    return "" if s.upper() in ("NULL", "NA", "N/A", "NODISPONIBLE EN LA FUENTE", "PENDIENTE", "PENDIENTE PENDIENTE") else s


def day(s):
    s = clean(s)
    m = re.match(r"(\d{4}-\d\d-\d\d)", s)
    if m:
        return m.group(1)
    m = re.match(r"(\d\d)/(\d\d)/(\d{4})", s)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else s


def rows(folder, kind):
    f = sorted(glob.glob(os.path.join(folder, f"co_people_{kind}_*.csv.gz")))
    if not f:
        return []
    head = gzip.open(f[-1], "rb").read(1 << 20)
    try:
        head.decode("utf-8")
        enc = "utf-8-sig"
    except UnicodeDecodeError as ex:
        enc = "utf-8-sig" if ex.start > len(head) - 4 else "latin-1"
    return csv.DictReader(gzip.open(f[-1], "rt", encoding=enc, errors="replace", newline=""))


def nit(d):
    d = re.sub(r"\D", "", d or "")
    return ("NIT " + d) if d else ""


SH = bc.Shards()
COUNTS = collections.Counter()
IDS = collections.defaultdict(list)   # ID number -> [(source label, short description)] for cross-references


def person(rec, doc="", label=""):
    SH.person(C, rec)
    if doc:
        IDS[doc].append((label, rec["r"][:160], rec.get("co", "")))


# ---- politically exposed persons ----
def pep(folder):
    out = collections.defaultdict(list)
    for r in rows(folder, "pep"):
        name, doc = clean(r.get("NOMBRE_PEP")), re.sub(r"\s", "", r.get("NUMERO_DOCUMENTO") or "")
        if not name:
            continue
        out[(doc, name)].append(r)
    for (doc, name), rs in out.items():
        for r in rs:
            d1, d2 = day(r.get("FECHA_VINCULACION")), day(r.get("FECHA_DESVINCULACION"))
            link = clean(r.get("ENLACE_HOJA_VIDA_SIGEP"))
            x = link if link and not link.endswith("/0-0-0") else DS + "3qxn-uc22"
            rr = "; ".join(x2 for x2 in ("Politically exposed person: " + clean(r.get("DENOMINACION_CARGO")).capitalize(),
                                          ("from " + d1 if d1 else "") + (" to " + d2 if d2 else (" (end date not available in the source)" if d1 else "")),
                                          ("cédula " + doc) if doc else "", ("SIGEP CV: " + link) if link and x != link else "") if x2)
            person({"n": name, "r": rr, "co": clean(r.get("NOMBRE_ENTIDAD")), "x": x}, doc, "PEP")
    COUNTS["Colombia politically exposed persons (Función Pública)"] = len(out)
    return out


# ---- SIRI disciplinary sanctions ----
def siri(folder):
    n = 0
    for r in rows(folder, "siri"):
        name = " ".join(clean(r.get(k)) for k in ("PRIMER_NOMBRE", "SEGUNDO_NOMBRE", "PRIMER_APELLIDO", "SEGUNDO_APELLIDO") if clean(r.get(k)))
        if not name:
            continue
        doc = re.sub(r"\s", "", r.get("NUMERO_IDENTIFICACION") or "")
        dur = ", ".join(f"{clean(r.get(k))} {u}" for k, u in (("DURACION_ANOS", "years"), ("DURACION_MES", "months"), ("DURACION_DIAS", "days")) if clean(r.get(k)) and clean(r.get(k)) != "0")
        place = ", ".join(x for x in (clean(r.get("LUGAR_HECHOS_MUNICIPIO")).title(), clean(r.get("LUGAR_HECHOS_DEPARTAMENTO")).title()) if x)
        ent_place = ", ".join(x for x in (clean(r.get("ENTIDAD_MUNICIPIO")).title(), clean(r.get("ENTIDAD_DEPARTAMENTO")).title()) if x)
        rr = "; ".join(x for x in (f"Sanctioned by the Procuraduría ({clean(r.get('TIPO_INHABILIDAD')).lower()}, SIRI {clean(r.get('NUMERO_SIRI'))}): {clean(r.get('SANCIONES'))}" + (f" for {dur}" if dur else ""),
                                   ("effective " + day(r.get("FECHA_EFECTOS_JURIDICOS"))) if clean(r.get("FECHA_EFECTOS_JURIDICOS")) else "",
                                   ("decision: " + clean(r.get("PROVIDENCIA")).lower() + " instance") if clean(r.get("PROVIDENCIA")) else "",
                                   ("authority: " + clean(r.get("AUTORIDAD"))) if clean(r.get("AUTORIDAD")) else "", ("case " + clean(r.get("NUMERO_PROCESO"))) if clean(r.get("NUMERO_PROCESO")) else "",
                                   ("as " + clean(r.get("CALIDAD_PERSONA")).lower() + (", " + clean(r.get("CARGO")).lower() if clean(r.get("CARGO")) and clean(r.get("CARGO")) != clean(r.get("CALIDAD_PERSONA")) else "")) if clean(r.get("CALIDAD_PERSONA")) else "",
                                   ("events in " + place) if place else "", ("entity in " + ent_place) if ent_place else "",
                                   (clean(r.get("NOMBRE_TIPO_IDENTIFICACION")).lower() + " " + doc) if doc else "") if x)
        person({"n": name, "r": rr, "co": clean(r.get("ENTIDAD_SANCIONADO")), "x": DS + "iaeu-rcn6"}, doc, "SIRI")
        n += 1
    COUNTS["Colombia individuals sanctioned by the Procuraduría (SIRI)"] = n


# ---- Superfinanciera entities and their officers ----
def sfc(folder):
    ents, types = {}, {}
    for r in rows(folder, "sfc_directivos"):
        types[clean(r.get("TIPO_ENTIDAD"))] = clean(r.get("NOMBRE_TIPO_ENTIDAD"))
    for r in rows(folder, "sfc_entidades"):
        k = (clean(r.get("TIPO_ENTIDAD")), clean(r.get("COD_ENTIDAD")))
        ents[k] = {"r": r, "n": clean(r.get("RAZON_SOCIAL")), "nit": re.sub(r"\D", "", r.get("NUMEROIDENTIFICACION") or ""), "off": []}
    for r in rows(folder, "sfc_directivos"):
        k = (clean(r.get("TIPO_ENTIDAD")), clean(r.get("CODIGO_ENTIDAD")))
        e = ents.setdefault(k, {"r": {}, "n": clean(r.get("NOMBRE_ENTIDAD")), "nit": "", "off": []})
        e["off"].append(r)
    x = DS + "sr9n-792w"
    for k, e in ents.items():
        r = e["r"]; rid = "COSF" + H("|".join(k))
        typ = types.get(k[0], "") or (f"entity type {k[0]}" if k[0] else "")
        rep = clean(r.get("REPRESENTANTE_LEGAL")); post = clean(r.get("NOMBREPUBLICOCARGO"))
        t = ("NIT " + e["nit"][:-1] + "-" + e["nit"][-1]) if len(e["nit"]) == 10 else nit(e["nit"])
        offs = sorted(e["off"], key=lambda o: (clean(o.get("FECHA_HASTA")) not in ("", "null"), -int(re.sub(r"\D", "", clean(o.get("FECHA_INICIO")) or "0")[:8] or 0)))
        cur = [o for o in offs if not clean(o.get("FECHA_HASTA"))]
        SH.company(C, {"id": rid, "n": e["n"], "t": t, "e": "Financial entity supervised by the Superfinanciera", "s": "Supervised by the Superintendencia Financiera" + (f": {typ}" if typ else "") + (f" (code {k[1]})" if k[1] else ""),
                       "k": ("Legal representative: " + rep + (f" ({post})" if post else "")) if rep else "", "a": ", ".join(x2 for x2 in (clean(r.get("DIRECCION")), clean(r.get("CIUDAD"))) if x2),
                       "o": "; ".join(f"{clean(o.get('NOMBRE_PERSONA'))} ({clean(o.get('NOMBRE_TIPO_CARGO')).lower()})" for o in cur[:25])[:900], "x": x, "src": "Superintendencia Financiera: supervised entities and their officers"})
        kv = [["Entity type", typ], ["Entity code", k[1]], ["Tax ID (NIT, as published)", e["nit"]], ["Address", clean(r.get("DIRECCION"))], ["City", clean(r.get("CIUDAD"))],
              ["Legal representative", rep], ["Legal representative's post", post], ["Email", clean(r.get("EMAILPRINCIPAL"))], ["Website", clean(r.get("URIPAGINAWEB"))]]
        SH.detail(C, rid, {"kv": [a for a in kv if a[1]], "sd": [[clean(o.get("NOMBRE_PERSONA")), clean(o.get("NOMBRE_TIPO_CARGO")).capitalize(), day(o.get("FECHA_INICIO")), day(o.get("FECHA_HASTA")) or "current",
                                                                 clean(o.get("NOMBRE_TIPO_IDENTIF")).lower(), clean(o.get("NUMERO_IDENTIFICACION"))] for o in offs]})
        if rep:
            person({"n": rep, "r": "Legal representative" + (f" ({post})" if post else "") + " of an entity supervised by the Superfinanciera", "co": e["n"], "t": t, "x": x})
        for o in offs:
            doc = re.sub(r"\D", "", o.get("NUMERO_IDENTIFICACION") or "")
            d1, d2 = day(o.get("FECHA_INICIO")), day(o.get("FECHA_HASTA"))
            person({"n": clean(o.get("NOMBRE_PERSONA")), "r": "; ".join(x2 for x2 in (clean(o.get("NOMBRE_TIPO_CARGO")).capitalize() + " (Superfinanciera register)", ("from " + d1 if d1 else "") + (" to " + d2 if d2 else " (current)"),
                                                                                   (clean(o.get("NOMBRE_TIPO_IDENTIF")).lower() + " " + doc) if doc else "") if x2),
                    "co": e["n"], "t": t, "x": DS + "h44k-fvv7"}, doc, "Superfinanciera officer")
    COUNTS["Colombia financial entities supervised by the Superfinanciera, with officers"] = len(ents)


# ---- conflict-of-interest declarations ----
CQ = [("TIENE_CONYUGE_COMPANERO_PERMANENTE", "has a spouse or permanent partner"), ("CONYUGE_COMPANERO_PERMANENTE_PODRIA_GENERAR_CONFLICTO_INTERES", "spouse or partner could create a conflict"),
      ("PARIENTES_CONFLICTOS_INTERES", "relatives could create a conflict"), ("INTERESES_DIRECTOS_ACTUACIONES_CI", "direct interests in their decisions"),
      ("FIDEICOMISOS_CONFLICTO_INTERES", "trusts (fideicomisos)"), ("OTRAS_INVERSIONES_CONFLICTO_INTERES", "other investments"), ("DONACIONES_CONFL_INTERES", "donations"),
      ("OTROS_POSIBLES_CONFLICTOS_INTERES", "other possible conflicts")]


def conflictos(folder):
    agg = {}
    for r in rows(folder, "conflictos"):
        doc = re.sub(r"\s", "", r.get("NUMERO_DOCUMENTO") or "")
        name = " ".join(clean(r.get(k)) for k in ("PRIMER_NOMBRE_DECLARANTE_PN", "SEGUNDO_NOMBRE_DECLARANTE_PN", "PRIMER_APELLIDO_DECLARANTE_PN", "SEGUNDO_APELLIDO_DECLARANTE_PN") if clean(r.get(k)))
        if not name:
            continue
        ent = clean(r.get("NOMBRE_ENTIDAD"))
        a = agg.setdefault((doc, ent), {"n": name, "dt": clean(r.get("TIPO_DOCUMENTO")).lower(), "decl": [], "yes": {}, "posts": [], "contr": set(), "desc": []})
        a["decl"].append((day(r.get("FECHA_PUBLICAC_DECLARAC")), clean(r.get("TIPO_DECLARACION")).lower(), clean(r.get("ANO_GRAVABLE_DECLARAC_IYR")), clean(r.get("NUMERO_FORMULARIO")), clean(r.get("ESTADO_DECLARACION")).lower()))
        p = clean(r.get("CARGO_DECLARANTE"))
        if p and p.upper() != "SIN CARGO REGISTRADO" and p not in a["posts"]:
            a["posts"].append(p)
        a["contr"].add(clean(r.get("DECLARANTE_ES_CONTRATISTA")))
        for k, lab in CQ:
            if clean(r.get(k)) == "SI":
                a["yes"].setdefault(lab, set()).add(clean(r.get("ANO_GRAVABLE_DECLARAC_IYR")))
        d = clean(r.get("DESCRIPC_OTROS_POSIBLES_CONFLICTOS_INTERES_INFO"))
        if d and d.upper() not in ("NO APLICA", "NINGUNO", "NINGUNA", "N/A", "NO") and d not in a["desc"]:
            a["desc"].append(d)
    for (doc, ent), a in agg.items():
        ds = sorted(a["decl"], reverse=True)
        decl = ", ".join(f"{t} {y or d[:4]}" + (f" (form {f})" if f else "") for d, t, y, f, s in ds[:6]) + (f" and {len(ds) - 6} more" if len(ds) > 6 else "")
        yes = "; ".join(f"{lab} ({', '.join(sorted(y for y in ys if y))})" if any(ys) else lab for lab, ys in a["yes"].items())
        role = "State contractor" if a["contr"] == {"SI"} else ("Official" if a["contr"] == {"NO"} else "Official / contractor")
        rr = "; ".join(x for x in (f"Conflict-of-interest declarations (Ley 2013): {role.lower()}" + (", " + "; ".join(a["posts"][:3]).lower() if a["posts"] else ""), "filed: " + decl,
                                   ("answered yes: " + yes) if yes else "answered no to every conflict question", ("described: " + " | ".join(a["desc"][:3]))[:500] if a["desc"] else "",
                                   (a["dt"] + " " + doc) if doc else "") if x)
        person({"n": a["n"], "r": rr[:1500], "co": ent, "x": DS + "83qu-fqy5"}, doc, "conflict-of-interest declaration")
    COUNTS["Colombia conflict-of-interest declarations of officials and contractors"] = len(agg)


# ---- ANH hydrocarbon contracts ----
def hidrocarburos(folder):
    ents = {}
    def ent(name):
        name = clean(name)
        k = bc._pkey(name)
        return ents.setdefault(k, {"n": name, "rows": [], "op": 0, "basins": collections.Counter()}) if k else None
    for r in rows(folder, "hidrocarburos"):
        parts = [(clean(m.group(1)), m.group(2)) for m in re.finditer(r"([^,(]+?)\s*\((\d+(?:[.,]\d+)?)\s*%\)", r.get("CONTRATISTA") or "")]
        if not parts and clean(r.get("CONTRATISTA")):
            parts = [(clean(x), "") for x in (r.get("CONTRATISTA") or "").split(",") if clean(x)]
        op = clean(r.get("OPERADOR"))
        base = [clean(r.get("CONTRATO")), clean(r.get("TIPO")), day(r.get("FECHA_FIRMA")), clean(r.get("ESTADO")), clean(r.get("ETAPA_ACTUAL")), clean(r.get("SUPERFICIE")), clean(r.get("CUENCA")).title()]
        allc = clean(r.get("CONTRATISTA"))
        seen = set()
        for nm, pct in parts:
            e = ent(nm)
            if e is None:
                continue
            seen.add(bc._pkey(nm))
            is_op = bc._pkey(nm) == bc._pkey(op)
            e["rows"].append(base + ["Contractor" + (f" ({pct}%)" if pct else "") + (" and operator" if is_op else ""), op, allc]); e["op"] += is_op; e["basins"][base[6]] += 1
        if op and bc._pkey(op) not in seen:
            e = ent(op)
            if e:
                e["rows"].append(base + ["Operator", op, allc]); e["op"] += 1; e["basins"][base[6]] += 1
    for k, e in ents.items():
        rid = "COHC" + H(k)
        live = sum(1 for x in e["rows"] if "ejecuci" in x[3].lower())
        SH.company(C, {"id": rid, "n": e["n"], "t": "", "e": "Company or organisation", "s": f"Party to {len(e['rows'])} ANH hydrocarbon contracts" + (f", operator of {e['op']}" if e["op"] else "") + (f" ({live} in execution)" if live else ""),
                       "k": "Basins: " + ", ".join(b for b, _ in e["basins"].most_common(4)), "x": DS + "2tv8-sxwz", "src": "ANH hydrocarbon contracts", "et": "crude,gas"})
        SH.detail(C, rid, {"kv": [["Contracts", str(len(e["rows"]))], ["As operator", str(e["op"])], ["In execution", str(live)], ["Basins", ", ".join(b for b, _ in e["basins"].most_common())]],
                           "hc": sorted(e["rows"], key=lambda x: x[2], reverse=True)})
    COUNTS["Colombia hydrocarbon contractors and operators (ANH)"] = len(ents)


# ---- Supersociedades 10,000 largest companies ----
TP = ["INGRESOS OPERACIONALES", "GANANCIA (PÉRDIDA)", "TOTAL ACTIVOS", "TOTAL PASIVOS", "TOTAL PATRIMONIO"]


def top10000(folder):
    ents = {}
    for r in rows(folder, "top10000"):
        d = re.sub(r"\D", "", r.get("NIT") or "")
        if not d:
            continue
        ents.setdefault(d, []).append(r)
    v = lambda s: clean(s).replace("$", "").replace(" ", "")
    for d, rs in ents.items():
        rs.sort(key=lambda r: r.get("Año de Corte", ""), reverse=True)
        r = rs[0]; rid = "COTP" + d
        SH.company(C, {"id": rid, "n": clean(r.get("RAZÓN SOCIAL")), "t": "NIT " + d, "e": "Company", "s": f"Among Colombia's 10,000 largest companies (Supersociedades), {len(rs)} of the years {rs[-1].get('Año de Corte')}–{r.get('Año de Corte')}: revenue COP {v(r.get('INGRESOS OPERACIONALES'))} trillion in {r.get('Año de Corte')}",
                       "k": "; ".join(x for x in (clean(r.get("MACROSECTOR")).capitalize(), "CIIU " + clean(r.get("CIIU")) if clean(r.get("CIIU")) else "", "supervisor " + clean(r.get("SUPERVISOR")).title() if clean(r.get("SUPERVISOR")) else "") if x),
                       "a": ", ".join(x for x in (clean(r.get("CIUDAD DOMICILIO")).title(), clean(r.get("DEPARTAMENTO DOMICILIO")).title(), clean(r.get("REGIÓN")).title()) if x),
                       "x": DS + "6cat-2gcs", "src": "Supersociedades: the 10,000 largest companies"})
        SH.detail(C, rid, {"kv": [[k, clean(r.get(k))] for k in ("SUPERVISOR", "REGIÓN", "DEPARTAMENTO DOMICILIO", "CIUDAD DOMICILIO", "CIIU", "MACROSECTOR") if clean(r.get(k))],
                           "tp": [[clean(x.get("Año de Corte")), clean(x.get("SUPERVISOR"))] + [v(x.get(k)) for k in TP] for x in rs]})
    COUNTS["Colombia's 10,000 largest companies (Supersociedades)"] = len(ents)


# ---- SECOP II suppliers with legal representative, and consortia with their members ----
NP = lambda x: clean(x).lower() in ("no provisto", "no definido", "no definida", "no aplica")
SKIP = re.compile(r"tel[eé]fono|fax|correo|email|e-mail", re.I)   # contact details are left out, as elsewhere in the app


def v(r, k):
    x = clean(r.get(k))
    return "" if NP(x) else x


def secop(folder):
    """Registered suppliers that are not individuals (individual suppliers are people, not companies, and number over a
    million: they are not loaded), with their legal representative."""
    n = 0
    for r in rows(folder, "secop_proveedores"):
        typ = v(r, "Tipo Empresa")
        if typ.startswith("Persona Natural") or not v(r, "Nombre"):
            continue
        name, doc = v(r, "Nombre"), re.sub(r"\D", "", v(r, "NIT"))
        rid = "COSP" + (v(r, "Codigo") or H(doc + name))
        rep, rdoc = v(r, "Nombre representante legal"), re.sub(r"\s", "", v(r, "Número doc representante legal"))
        place = ", ".join(x for x in (v(r, "Municipio"), v(r, "Departamento"), v(r, "Pais")) if x)
        SH.company(C, {"id": rid, "n": name, "t": ("NIT " + doc) if doc else "", "e": typ, "s": "Registered SECOP II supplier" + ("" if v(r, "Esta Activa") != "No" else " (inactive)") + (f" since {day(v(r, 'Fecha Creación'))[:10]}" if v(r, "Fecha Creación") else "")
                       + (f"; main category {v(r, 'Descripcion Categoria Principal')}" if v(r, "Descripcion Categoria Principal") else "") + ("; SME" if v(r, "EsPyme") == "SI" else ""),
                       "k": ("Legal representative: " + rep + (f" ({v(r, 'Tipo doc representante legal')} {rdoc})" if rdoc else "")) if rep else "", "a": ", ".join(x for x in (v(r, "Direccion"), place) if x),
                       "h": v(r, "Sitio web"), "x": DS + "qmzu-gj57", "src": "SECOP II registered suppliers (Colombia Compra Eficiente)"})
        if rep:
            person({"n": rep, "r": "Legal representative of a registered SECOP II supplier" + (f"; {v(r, 'Tipo doc representante legal').lower()} {rdoc}" if rdoc else ""), "co": name, "t": ("NIT " + doc) if doc else "", "x": DS + "qmzu-gj57"},
                   re.sub(r"\D", "", rdoc), "SECOP supplier representative")
        n += 1
    if n:
        COUNTS["Colombia SECOP II registered suppliers with legal representatives"] = n


def secop_grupos(folder):
    """Consortia and temporary unions registered in SECOP II, with each member and its share; each member company is also
    given the consortia it belongs to."""
    groups = {}
    for r in rows(folder, "secop_grupos"):
        g = groups.setdefault(v(r, "Codigo grupo"), {"r": r, "m": []})
        g["m"].append(r)
    for code, g in groups.items():
        r = g["r"]; name = v(r, "Nombre Grupo")
        if not name:
            continue
        rid = "COSG" + code
        mem = [(v(m, "Nombre Participante"), re.sub(r"\D", "", v(m, "NIT Participante")), v(m, "Participacion"), v(m, "Es Lider del Grupo") == "Verdadero", v(m, "Tipo Empresa Participante")) for m in g["m"] if v(m, "Nombre Participante")]
        rep = v(r, "Nombre representante legal grupo")
        SH.company(C, {"id": rid, "n": name, "t": ("NIT " + re.sub(r"\D", "", v(r, "NIT Grupo"))) if re.sub(r"\D", "", v(r, "NIT Grupo")) else "", "e": v(r, "Tipo Empresa Grupo") or "Consortium",
                       "s": f"{v(r, 'Tipo Empresa Grupo') or 'Group'} registered in SECOP II" + (f" on {day(v(r, 'Fecha Creación Grupo'))[:10]}" if v(r, "Fecha Creación Grupo") else "") + ("" if v(r, "Esta activo") != "No" else " (inactive)") + f": {len(mem)} members",
                       "k": ("Legal representative: " + rep) if rep else "", "a": ", ".join(x for x in (v(r, "Dirección grupo"), v(r, "Minucipio grupo"), v(r, "Departamento grupo")) if x),
                       "o": "; ".join(f"{nm} ({(p + '%') if p else 'member'}{', leader' if ld else ''})" for nm, d, p, ld, t in mem)[:900], "x": DS + "ceth-n4bn", "src": "SECOP II supplier groups (consortia and temporary unions)"})
        SH.detail(C, rid, {"gm": [[nm, ("NIT " + d) if d else "", t, (p + "%") if p else "", "Leader" if ld else ""] for nm, d, p, ld, t in mem]})
        if rep:
            rd = re.sub(r"\s", "", v(r, "Numero doc representante legal grupo"))
            person({"n": rep, "r": f"Legal representative of the {(v(r, 'Tipo Empresa Grupo') or 'group').lower()}" + (f"; {v(r, 'Tipo doc representante legal grupo').lower()} {rd}" if rd else ""), "co": name, "x": DS + "ceth-n4bn"})
        for nm, d, p, ld, t in mem:
            person({"n": nm, "r": f"Member of the {(v(r, 'Tipo Empresa Grupo') or 'group').lower()} {name}" + (f" ({p}%)" if p else "") + (", group leader" if ld else "") + (f"; NIT {d}" if d else ""), "co": name, "t": ("NIT " + d) if d else "", "x": DS + "ceth-n4bn"})
    COUNTS["Colombia SECOP II consortia and temporary unions, with members"] = len(groups)


def juntas(folder):
    """Boards and officers of companies whose registration was cancelled, published by three chambers of commerce."""
    n = 0
    for kind, x in (("juntas_1", "pfx5-fg9b"), ("juntas_2", "n7wu-anhk")):
        for r in rows(folder, kind):
            nm = v(r, "nombre")
            if not nm:
                continue
            person({"n": nm, "r": "; ".join(y for y in (v(r, "cargo").capitalize() + " (chamber of commerce register)", ("appointed " + day(v(r, "fecha"))) if v(r, "fecha") else "",
                                                       ("registration cancelled " + day(v(r, "feccancelacion"))) if v(r, "feccancelacion") else "", ("ID " + v(r, "numid")) if v(r, "numid") else "",
                                                       (f"book {v(r, 'idlibro')} no. {v(r, 'numreg')}" if v(r, "numreg") else ""), ("registration " + v(r, "matricula")) if v(r, "matricula") else "") if y),
                    "co": v(r, "razonsocial"), "x": DS + x}, re.sub(r"\D", "", v(r, "numid")), "company board (chamber of commerce)"); n += 1
    seen = {}
    for r in rows(folder, "juntas_3"):
        k = v(r, "matricula")
        e = seen.setdefault(k, {"r": r, "docs": []})
        if v(r, "origendocumento"): e["docs"].append(v(r, "origendocumento"))
    for k, e in seen.items():
        r = e["r"]; nid = re.sub(r"\D", "", v(r, "identificacion"))
        rid = "COCC" + H(k + nid)
        SH.company(C, {"id": rid, "n": v(r, "nombre"), "t": ("NIT " + nid) if nid else "", "s": "; ".join(y for y in (("registered " + day(v(r, "fecmatricula"))) if v(r, "fecmatricula") else "", ("constituted " + day(v(r, "fecconstitucion"))) if v(r, "fecconstitucion") else "",
                       ("dissolved " + day(v(r, "fecdisolucion"))) if v(r, "fecdisolucion") else "", ("liquidated " + day(v(r, "fecliquidacion"))) if v(r, "fecliquidacion") else "", ("cancelled " + day(v(r, "feccancelacion"))) if v(r, "feccancelacion") else "",
                       ("last renewed " + v(r, "ultanoren")) if v(r, "ultanoren") else "") if y), "k": "Documents registered: " + "; ".join(dict.fromkeys(e["docs"]))[:300], "a": v(r, "dircom"),
                       "x": DS + "uqv9-4rwc", "src": "Cámara de Comercio del Oriente Antioqueño: cancelled registrations"}); n += 1
    COUNTS["Colombia boards and cancelled registrations (chambers of commerce)"] = n


def resp_fiscal(folder):
    n = 0
    for r in rows(folder, "resp_fiscal"):
        nm = v(r, "Razón Social de la Entidad")
        if not nm:
            continue
        d = re.sub(r"\D", "", v(r, "Número de Identificación"))
        rid = "CORF" + H(d + nm + v(r, "Fecha de resolución de la sanción o decisión (acto administrativo)"))
        k = lambda s2: next((v(r, kk) for kk in r if kk and kk.strip().startswith(s2)), "")
        SH.company(C, {"id": rid, "n": nm, "t": (v(r, "Identificación") + " " + d) if d else "", "s": f"{k('Tipo de Sanción')}: {k('Monto de la multa')} ({day(k('Fecha de resolución de la sanción'))[:10]})",
                       "k": k("Descripción o detalle")[:220], "x": DS + "jr8e-e8tu", "src": "Fiscal liability findings (" + (k("Fuente") or "Contraloría") + ")"})
        SH.detail(C, rid, {"kv": [[kk.strip(), v(r, kk)] for kk in r if kk and v(r, kk)]})
        n += 1
    COUNTS["Colombia fiscal liability findings against companies"] = n


# ---- co_regs: sanctions, declarations, campaign finance, oil and gas, supervised companies ----
def regs_rows(folder, kind):
    f = sorted(glob.glob(os.path.join(folder, f"co_regs_{kind}_*.csv.gz")))
    if not f:
        return []
    return csv.DictReader(gzip.open(f[-1], "rt", encoding="utf-8-sig", errors="replace", newline=""))


def num_co(x):
    x = clean(x).replace("$", "").replace(" ", "")
    try:
        return float(x.replace(",", ""))
    except ValueError:
        return 0.0


def regs(folder):
    # SECOP II fines and SIC sanctions on companies
    ents = {}
    for r in regs_rows(folder, "secop2_multas"):
        nm = v(r, "Nombre Proveedor Objeto de la Multa")
        if not nm:
            continue
        e = ents.setdefault(("S", v(r, " Codigo Proveedor Objeto de la Multa") or v(r, "Codigo Proveedor Objeto de la Multa") or nm), {"n": nm, "rows": [], "src": "SECOP II fines and sanctions", "x": DS + "it5q-hg94"})
        e["rows"].append([day(v(r, "Fecha Evento")), v(r, "Nombre Entidad Creadora"), v(r, "Tipo de Sancion") + (f" ({v(r, 'Descripcion Otro Tipo De Sancion')})" if v(r, "Descripcion Otro Tipo De Sancion") else ""),
                          f"{num_co(v(r, 'Valor')):,.0f}", f"{num_co(v(r, 'Valor Pagado')):,.0f}", v(r, "Numero de Acto"), v(r, "ID Contrato") or v(r, "Referencia Proceso"), v(r, "Estado")])
    for r in regs_rows(folder, "sic_sanciones"):
        nm = v(r, "Multado")
        if not nm:
            continue
        e = ents.setdefault(("C", bc._pkey(nm)), {"n": nm, "rows": [], "src": "Superintendencia de Industria y Comercio: final sanctions", "x": DS + "73dx-n59j"})
        e["rows"].append([day(v(r, "Fecha Emitida")), "Superintendencia de Industria y Comercio", v(r, "Conducta") + (f" ({v(r, 'Sector')})" if v(r, "Sector") else ""), f"{num_co(v(r, 'Valor')):,.0f}", "",
                          "Resolution " + v(r, "Resolución Sanción"), "Filing " + v(r, "Radicado"), ""])
    for k, e in ents.items():
        rid = "COFS" + H("|".join(k))
        tot = sum(num_co(x[3]) for x in e["rows"])
        SH.company(C, {"id": rid, "n": e["n"], "s": f"{len(e['rows'])} sanctions or fines, COP {tot:,.0f} in all ({e['src']})", "k": "; ".join(dict.fromkeys(x[2] for x in e["rows"]))[:200],
                       "x": e["x"], "src": e["src"]})
        SH.detail(C, rid, {"sx2": sorted(e["rows"], reverse=True)})
    COUNTS["Colombia companies fined (SECOP II) or sanctioned by the SIC"] = len(ents)
    # sanctioned accountants
    n = 0
    for r in regs_rows(folder, "contadores"):
        nm = v(r, "Contador")
        if not nm:
            continue
        doc = re.sub(r"\D", "", v(r, "Cédula"))
        person({"n": nm, "r": "; ".join(x for x in (f"Accountant sanctioned by the Junta Central de Contadores: {v(r, 'Tipo').lower()}" + (f" for {v(r, 'Meses')} months" if v(r, "Meses") else ""),
                                                   ("from " + day(v(r, "Fecha Inicio"))[:10]) if v(r, "Fecha Inicio") else "", ("to " + day(v(r, "Fecha Fin"))[:10]) if v(r, "Fecha Fin") else "",
                                                   ("resolution " + v(r, "Resolución") + " of " + day(v(r, "Fecha Resolución"))[:10]) if v(r, "Resolución") else "", ("case " + v(r, "Proceso Jurídico")) if v(r, "Proceso Jurídico") else "",
                                                   ("cédula " + doc) if doc else "") if x), "co": "Junta Central de Contadores", "x": DS + "fs36-azrv"}, doc, "sanctioned accountant"); n += 1
    COUNTS["Colombia accountants and statutory auditors sanctioned (Junta Central de Contadores)"] = n
    # asset and income declarations of public servants
    QA = [("REPORTO_INGRESOS", "income"), ("CTAS_BANCARIAS_PN", "bank accounts"), ("BIENES_PATRIMONIALES_PN", "assets"), ("ACREENCIAS_OBLIGACIONES_PN", "debts"),
          ("PARTICIP_JUNTAS_CONSEJOS_DIRECT", "seats on boards or councils"), ("PARTICIP_CORP_SOCIED_ASOC", "holdings in companies or associations"), ("ACTIV_ECONOM_PRIVADAS", "private economic activities")]
    agg = {}
    for r in regs_rows(folder, "declaraciones_bienes"):
        doc = re.sub(r"\s", "", v(r, "NUMERO_DOCUMENTO"))
        nm = " ".join(v(r, k) for k in ("PRIMER_NOMBRE_DECLARANTE_PN", "SEGUNDO_NOMBRE_DECLARANTE_PN", "PRIMER_APELLIDO_DECLARANTE_PN", "SEGUNDO_APELLIDO_DECLARANTE_PN") if v(r, k))
        if not nm:
            continue
        a = agg.setdefault((doc, v(r, "NOMBRE_ENTIDAD")), {"n": nm, "dt": v(r, "TIPO_DOCUMENTO").lower(), "decl": [], "yes": {}, "posts": [], "contr": set()})
        a["decl"].append((v(r, "TIPO_DECLARACION").lower(), v(r, "ANO_GRAVABLE_DECLARAC_IYR"), v(r, "NUMERO_FORMULARIO")))
        p = v(r, "CARGO_DECLARANTE")
        if p and p.upper() not in ("NO APLICA", "SIN CARGO REGISTRADO") and p not in a["posts"]:
            a["posts"].append(p)
        a["contr"].add(v(r, "DECLARANTE_ES_CONTRATISTA"))
        for k, lab in QA:
            if v(r, k) == "SI":
                a["yes"].setdefault(lab, set()).add(v(r, "ANO_GRAVABLE_DECLARAC_IYR"))
    for (doc, ent), a in agg.items():
        decl = ", ".join(f"{t} {y}" + (f" (form {f})" if f else "") for t, y, f in sorted(a["decl"], key=lambda x: x[1], reverse=True)[:6])
        yes = "; ".join(f"{lab} ({', '.join(sorted(x for x in ys if x))})" for lab, ys in a["yes"].items())
        role = "state contractor" if a["contr"] == {"SI"} else "official"
        person({"n": a["n"], "r": "; ".join(x for x in (f"Asset and income declarations (Ley 2013): {role}" + (", " + "; ".join(a["posts"][:3]).lower() if a["posts"] else ""), "filed: " + decl,
                                                     ("declared: " + yes) if yes else "declared none of the items", (a["dt"] + " " + doc) if doc else "") if x)[:1200], "co": ent, "x": DS + "8tz7-h3eu"}, doc, "asset declaration")
    COUNTS["Colombia asset and income declarations of officials and contractors"] = len(agg)
    # Cuentas Claras 2019: campaign income by contributor
    n = 0
    cands = {}
    for r in regs_rows(folder, "cuentas_claras_2019"):
        cand = v(r, "NOMBRE_CANDIDATO"); who = v(r, "NOMBRE_PERSONA")
        if not cand:
            continue
        place = ", ".join(x for x in (v(r, "MUN_NOMBRE").title(), v(r, "DEP_NOMBRE").title()) if x and x.upper() != "NO APLICA")
        office = " ".join(x for x in (v(r, "CND_NOMBRE"), v(r, "CLA_NOMBRE").lower()) if x)
        camp = f"Campaign of {cand} ({office}, {place}, 2019, {v(r, 'ORG_NOMBRE')})"
        val = num_co(v(r, "ING_VALOR"))
        c = cands.setdefault((v(r, "CAN_IDENTIFICACION"), cand), {"camp": camp, "tot": 0, "n": 0, "concepts": collections.Counter()})
        c["tot"] += val; c["n"] += 1; c["concepts"][v(r, "TDO_NOMBRE")] += val
        if who:
            doc = re.sub(r"\D", "", v(r, "ING_IDENTIFICACION"))
            person({"n": who, "r": "; ".join(x for x in (f"Campaign income 2019 ({v(r, 'TDO_NOMBRE').lower() or 'contribution'}): COP {val:,.0f} to {cand}" + (" (own contribution)" if bc._pkey(who) == bc._pkey(cand) else ""),
                                                       ("concept: " + v(r, "ING_CONCEPTO").lower()[:160]) if v(r, "ING_CONCEPTO") else "", ("receipt " + v(r, "ING_COMPROBANTE") + " of " + day(v(r, "ING_FECHA_COMPROBANTE"))[:10]) if v(r, "ING_COMPROBANTE") else "",
                                                       f"{v(r, 'TPE_NOMBRE').lower()}" if v(r, "TPE_NOMBRE") else "", (v(r, "TID_NOMBRE").lower() + " " + doc) if doc else "") if x)[:900], "co": camp, "x": DS + "jgra-rz2t"}, doc, "campaign contributor 2019")
            n += 1
    for (cid, cand), c in cands.items():
        person({"n": cand, "r": f"Candidate 2019: campaign income COP {c['tot']:,.0f} in {c['n']} entries (" + "; ".join(f"{k.lower()} COP {x:,.0f}" for k, x in c["concepts"].most_common(4) if k) + ")" + (f"; cédula {cid}" if cid else ""),
                "co": c["camp"], "x": DS + "jgra-rz2t"}, cid, "candidate 2019")
    COUNTS["Colombia campaign income 2019 by contributor (Cuentas Claras, CNE)"] = n
    # ANH: production by operator, field and year; royalties by field
    ops = {}
    c2op = {}
    for kind, unit in (("anh_crudo", "ProduccionBls"), ("anh_gas", "ProduccionKpc")):
        for r in regs_rows(folder, kind):
            op = v(r, "Operadora")
            if not op:
                continue
            o = ops.setdefault(bc._pkey(op), {"n": op, "rows": collections.defaultdict(float), "fields": set(), "deps": collections.Counter()})
            key = (v(r, "Vigencia"), "Crude (barrels)" if kind == "anh_crudo" else "Gas (thousand cubic feet)", v(r, "Campo"), v(r, "Contrato"), v(r, "Municipio").title() + ", " + v(r, "Departamento").title())
            o["rows"][key] += num_co(v(r, unit)); o["fields"].add(v(r, "Campo")); o["deps"][v(r, "Departamento").title()] += 1
            c2op[v(r, "Contrato")] = bc._pkey(op)
    roy = collections.defaultdict(float)
    for r in regs_rows(folder, "anh_regalias"):
        k = c2op.get(v(r, "Contrato"))
        if k:
            roy[(k, v(r, "Año"), v(r, "Campo"))] += num_co(v(r, "RegaliasCOP"))
    for k, o in ops.items():
        rid = "COHP" + H(k)
        yrs = sorted({y for y, *_ in o["rows"]})
        SH.company(C, {"id": rid, "n": o["n"], "e": "Company or organisation", "s": f"Oil and gas operator: {len(o['fields'])} fields, production reported {yrs[0]}–{yrs[-1]} (ANH)" if yrs else "Oil and gas operator (ANH)",
                       "k": "Departments: " + ", ".join(d for d, _ in o["deps"].most_common(4)), "x": DS + "fdvb-hsrf", "src": "ANH: production by field and operator, royalties by field", "et": "crude,gas"})
        rows = [[y, prod, f, ct, place, f"{q:,.0f}", f"{roy.get((k, y, f), 0):,.0f}" if roy.get((k, y, f)) else ""] for (y, prod, f, ct, place), q in o["rows"].items()]
        SH.detail(C, rid, {"hp": sorted(rows, key=lambda x: (x[0], x[1], x[2]), reverse=True)[:400]})
    COUNTS["Colombia oil and gas operators: production and royalties by field (ANH)"] = len(ops)
    # Supersociedades: companies required to report
    sup = {}
    for r in regs_rows(folder, "supersoc_obligados"):
        d = re.sub(r"\D", "", v(r, "NIT"))
        if d:
            sup.setdefault(d, []).append(r)
    for d, rs in sup.items():
        rs.sort(key=lambda r: day(v(r, "FECHA DE CORTE")), reverse=True)
        r = rs[0]
        SH.company(C, {"id": "COSS" + d, "n": v(r, "RAZON SOCIAL"), "t": f"NIT {d}-{v(r, 'DV')}" if v(r, "DV") else "NIT " + d, "e": "Company",
                       "s": f"Reports to the Superintendencia de Sociedades: {v(r, 'ESTADO').lower()}" + ("; cut-off dates " + ", ".join(dict.fromkeys(day(v(x, "FECHA DE CORTE"))[:10] for x in rs))[:120]),
                       "a": ", ".join(x for x in (v(r, "DIRECCION JUDICIAL"), v(r, "CIUDAD JUDICIAL").title(), v(r, "DEPARTAMENTO JUDICIAL").title()) if x), "x": DS + "dd55-74ss", "src": "Supersociedades: companies required to report"})
    COUNTS["Colombia companies reporting to the Superintendencia de Sociedades"] = len(sup)



# ---- flags on politically exposed persons ----
def icij_officers(folder):
    """officers the leaked files link to Colombia: name key -> [(role, entity, jurisdiction, source)]"""
    if not folder or not (pathlib.Path(folder) / "nodes-officers.csv").exists():
        return {}
    folder = pathlib.Path(folder)
    hit = {}
    for r in csv.DictReader(open(folder / "nodes-officers.csv", encoding="utf-8")):
        if "COL" in (r.get("country_codes") or "").split(";"):
            k = nkey(r["name"])
            if k:
                hit[r["node_id"]] = (k, r["name"])
    rel = collections.defaultdict(list)
    for r in csv.DictReader(open(folder / "relationships.csv", encoding="utf-8")):
        if r["node_id_start"] in hit and r["rel_type"] != "registered_address":
            rel[r["node_id_end"]].append((r["node_id_start"], r["link"] or r["rel_type"], r["sourceID"]))
    out = collections.defaultdict(list)
    for f in ("nodes-entities.csv", "nodes-others.csv"):
        for r in csv.DictReader(open(folder / f, encoding="utf-8")):
            for oid, link, src in rel.get(r["node_id"], []):
                k, nm = hit[oid]
                out[k].append((nm, link, r["name"], r.get("jurisdiction_description") or r.get("countries") or "", src, r["node_id"]))
    return out


def sanction_names(folder):
    if not folder:
        return {}
    import importlib
    s = importlib.import_module("build_sanctions")
    for fn in (s.ofac, s.un, s.uk, s.eu):
        try:
            fn(folder)
        except Exception as ex:
            print("sanctions", fn.__name__, repr(ex)[:200])
    out = collections.defaultdict(list)
    for recs in s.sh.pe.values():
        for r in recs:
            k = nkey(r["n"])
            if k:
                out[k].append((r["n"], r["r"][:300], r.get("x", "")))
    return out


def flags(peps, icij_dir, sanc_dir):
    off, sn = icij_officers(icij_dir), sanction_names(sanc_dir)
    n = collections.Counter()
    for (doc, name), rs in peps.items():
        office = "; ".join(dict.fromkeys(f"{clean(r.get('DENOMINACION_CARGO')).capitalize()}, {clean(r.get('NOMBRE_ENTIDAD'))}" for r in rs))[:300]
        k = nkey(name)
        base = f"politically exposed person ({office}" + (f"; cédula {doc}" if doc else "") + ")"
        for src, desc, co in IDS.get(doc, []) if doc else []:
            if src != "SIRI":   # other same-ID records show on the person's page anyway; only a sanction is a flag
                continue
            person({"n": name, "r": f"FLAG (same ID number): {base} was also sanctioned by the Procuraduría: {desc}", "co": co, "x": DS + "3qxn-uc22#flags"}); n[src] += 1
        seen = set()
        for nm, link, ent, jur, src, nid in off.get(k, []):
            if (ent, link) in seen:
                continue
            seen.add((ent, link))
            person({"n": name, "r": f"FLAG (name match, verify): {base} has the same full name as {nm}, {link.strip()}{'' if link.strip().endswith(' of') else ' of'} {ent} ({'; '.join(x for x in (jur, src) if x)}; officer the files link to Colombia). Not proof it is the same person",
                    "co": ent, "x": f"https://offshoreleaks.icij.org/nodes/{nid}#flags"}); n["offshore leaks"] += 1
        for nm, desc, x in sn.get(k, [])[:5]:
            same = bool(doc) and re.search(r"(?<!\d)" + re.escape(doc) + r"(?!\d)", desc) is not None
            person({"n": name, "r": (f"FLAG (same name and same cédula number): {base} is {nm} on a sanctions list: {desc}" if same else f"FLAG (name match, verify): {base} has the same full name as {nm} on a sanctions list: {desc}. Not proof it is the same person"),
                    "co": "Sanctions lists", "x": (x or "") + "#flags"}); n["sanctions lists"] += 1
    COUNTS["Colombia politically exposed persons flagged in other records"] = sum(n.values())
    return dict(n)


META = {"sd": {"title": "Legal representatives, board, statutory auditors and compliance officers", "src": "Superintendencia Financiera: officers of supervised entities (datos.gov.co h44k-fvv7)", "cols": ["Name", "Post", "From", "To", "ID type", "ID number"]},
        "hc": {"title": "Hydrocarbon contracts", "src": "Agencia Nacional de Hidrocarburos: contracts with contractors' shares, operator, basin and stage (datos.gov.co 2tv8-sxwz)",
               "cols": ["Contract", "Type", "Signed", "Status", "Current stage", "Area", "Basin", "Role", "Operator", "All contractors (shares)"]},
        "sx2": {"title": "Fines and sanctions", "src": "SECOP II fines and sanctions (datos.gov.co it5q-hg94) and final sanctions of the Superintendencia de Industria y Comercio (73dx-n59j). Amounts in pesos", "cols": ["Date", "Imposed by", "Sanction or conduct", "Amount (COP)", "Paid (COP)", "Act", "Contract or filing", "Status"]},
        "hp": {"title": "Oil and gas production by field and year", "src": "Agencia Nacional de Hidrocarburos: monitored production by operator and field (fdvb-hsrf, 5dux-bfvx) and royalties by field (j7js-yk74, matched by contract)", "cols": ["Year", "Product", "Field", "Contract", "Municipality", "Production", "Royalties (COP)"]},
        "gm": {"title": "Members of the consortium or temporary union", "src": "SECOP II supplier groups (datos.gov.co ceth-n4bn)", "cols": ["Member", "Tax ID", "Type", "Share", "Leader"]},
        "tp": {"title": "Headline accounts (Supersociedades ranking of the 10,000 largest companies)", "src": "Supersociedades via datos.gov.co (6cat-2gcs). Figures in trillions of pesos (billones), as published",
               "cols": ["Year", "Supervisor", "Operating revenue", "Profit (loss)", "Total assets", "Total liabilities", "Equity"]}}


def main():
    out, folder = pathlib.Path(sys.argv[1]), sys.argv[2]
    icij_dir = sys.argv[3] if len(sys.argv) > 3 else ""
    sanc_dir = sys.argv[4] if len(sys.argv) > 4 else ""
    errors = []
    peps = {}
    part = os.environ.get("PART", "people")   # people: PEPs, sanctions, regulators, declarations; secop: SECOP suppliers and consortia
    regs_dir = os.environ.get("REGS_DIR", "")
    fns = (secop, secop_grupos, juntas, resp_fiscal) if part == "secop" else ((lambda f: regs(regs_dir or f)),) if part == "regs" else (pep, siri, sfc, hidrocarburos, top10000, conflictos)
    for fn in fns:
        try:
            r = fn(folder)
            if fn is pep:
                peps = r
        except Exception as ex:
            errors.append(f"{fn.__name__}: {ex!r}"[:300])
    fl = flags(peps, icij_dir, sanc_dir) if part == "people" else {}
    bc.DT_META.clear(); bc.DT_META.update({C: META}); bc.DT_RAW = 2_000_000
    shards = bc.write(SH, out)
    pre, setname = {"secop": ("cs_", "cosecop"), "regs": ("cr_", "coregs")}.get(part, ("cp_", "copeople"))
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / (pre + x["zip"])); x["zip"], x["set"] = pre + x["zip"], setname
    (out / f"{setname}.json").write_text(json.dumps({"counts": dict(COUNTS), "errors": errors, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"counts": COUNTS, "flags": fl, "errors": errors, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
