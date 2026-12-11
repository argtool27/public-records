"""Build the Trade, Transport & Commodities app's search files: aircraft, ship and mining-title registers and lists of
exporters and importers, one record per owner, operator or holder (a company or a person), with the aircraft, vessels or
titles listed on its page. Same file format as the company apps (see build_companies.write).

ID numbers of individuals (CPF, DNI, RUT...) are never kept; company tax IDs are."""
import csv, hashlib, json, os, pathlib, re, sys
from collections import Counter as collections_Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_companies as bc  # noqa: E402

RAB_COLS = ["Registration", "Role", "Manufacturer", "Model", "Type (ICAO)", "Year built", "Registered", "Status / encumbrance", "Use"]


def _clean_rab_name(n):
    return re.sub(r"\s*R\d{6}$", "", re.sub(r"\s{2,}", " ", n or "")).strip()


def _cnpj(d):
    d = re.sub(r"\D", "", d or "")
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if len(d) == 14 else ""


def brazil_rab(sh, path):
    """Brazil: ANAC's Registro Aeronáutico Brasileiro (RAB) open data. One record per owner or operator, with every
    aircraft they hold. Company owners keep their CNPJ; CPF numbers of individual owners are dropped."""
    f = open(path, encoding="utf-8-sig", errors="replace")
    first = f.readline()
    if not first.startswith('"MARCAS"'):
        pass  # the first line is "Atualizado em: <date>"
    else:
        f.seek(0)
    updated = re.sub(r"[^0-9-]", "", first) if not first.startswith('"') else ""
    ents = {}
    for r in csv.DictReader(f, delimiter=";"):
        mark = (r.get("MARCAS") or "").strip()
        if not mark:
            continue
        reg = mark[:2] + "-" + mark[2:]
        status = "; ".join(x for x in ((r.get("DS_GRAVAME") or "").strip(), ("cancelled " + r["DT_CANC"].strip() + (" (" + r["DS_MOTIVO_CANC"].strip() + ")" if (r.get("DS_MOTIVO_CANC") or "").strip() else "")) if (r.get("DT_CANC") or "").strip() else "") if x)
        use = (r.get("NM_PROPOSITO_CAVE") or r.get("TP_OPERACAO") or "").strip().title()
        for col, role in (("PROPRIETARIOS", "Owner"), ("OPERADORES", "Operator")):
            try:
                people = json.loads(r.get(col) or "[]")
            except ValueError:
                continue
            for p in people:
                name = _clean_rab_name(p.get("NOME", ""))
                if not name or name.lower().startswith("indispon"):
                    continue
                doc = re.sub(r"\D", "", p.get("DOCUMENTO") or "")
                cn = _cnpj(doc)
                key = cn or ("P:" + bc._pkey(name))
                e = ents.get(key)
                if e is None:
                    e = ents[key] = {"n": name, "t": cn, "uf": {}, "rows": [], "own": 0, "op": 0, "models": {}}
                pct = (p.get("PERCENTUAL") or "").strip()
                rl = role + (f" ({pct.rstrip('0').rstrip('.')}%)" if role == "Owner" and pct and not pct.startswith("100") and pct[:1].isdigit() else "")
                e["own" if role == "Owner" else "op"] += 1
                uf = (p.get("UF") or "").strip()
                if uf and not uf.lower().startswith("indispon"):
                    e["uf"][uf] = e["uf"].get(uf, 0) + 1
                model = " ".join(x for x in ((r.get("NM_FABRICANTE") or "").strip(), (r.get("DS_MODELO") or "").strip()) if x)
                if model:
                    e["models"][model] = e["models"].get(model, 0) + 1
                e["rows"].append([reg, rl, (r.get("NM_FABRICANTE") or "").strip(), (r.get("DS_MODELO") or "").strip(), (r.get("CD_TIPO_ICAO") or "").strip(),
                                  (r.get("NR_ANO_FABRICACAO") or "").strip().lstrip("0"), (r.get("DT_MATRICULA") or "").strip()[:10], status, use])
    top = lambda d, n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])[:n]]
    for key, e in ents.items():
        rid = "BRAC" + hashlib.sha1(key.encode()).hexdigest()[:12]
        live = sum(1 for x in e["rows"] if "cancel" not in x[7].lower())
        parts = [f"{e['own']} aircraft owned" if e["own"] else "", f"{e['op']} operated" if e["op"] else ""]
        sh.company("Brazil", {"id": rid, "n": e["n"], "t": e["t"], "s": ", ".join(x for x in parts if x) + (f" ({live} not cancelled)" if live != len(e["rows"]) else ""),
                              "k": "; ".join(top(e["models"], 2))[:120], "a": ", ".join(top(e["uf"], 4)),
                              "x": "https://sistemas.anac.gov.br/aeronaves/cons_rab.asp", "src": "ANAC Registro Aeronáutico Brasileiro (RAB)"})
        rows = sorted(e["rows"], key=lambda x: ("cancel" in x[7].lower(), x[0]))
        kv = [["Aircraft as owner", str(e["own"])], ["Aircraft as operator", str(e["op"])], ["Not cancelled", str(live)],
              ["Most common types", "; ".join(top(e["models"], 5))], ["States (UF)", ", ".join(top(e["uf"], 6))],
              ["Register date", updated]]
        sh.detail("Brazil", rid, {"kv": [x for x in kv if x[1] and x[1] != "0"], "ac": rows[:200]})
    return len(ents)


def colombia_rucom(sh, folder):
    """Colombia: ANM's RUCOM register of authorised mining operators (title holders, formalisation subcontracts,
    legalisation requests, special reserve areas) and certified mineral traders, consumers and processing plants, with
    the latest National Mining Register annotations on each title. One record per holder or trader."""
    import gzip, glob
    def rows(kind):
        f = sorted(glob.glob(os.path.join(folder, f"co_rucom_{kind}_*.csv.gz")))
        return csv.DictReader(gzip.open(f[-1], "rt", encoding="utf-8", errors="replace")) if f else []
    ann = {}
    for r in rows("anotaciones"):
        c = (r.get("CODIGO_EXPEDIENTE") or "").strip()
        d = (r.get("FECHA_ANOTACION") or "").strip()
        ymd = (d[6:10] + "-" + d[0:2] + "-" + d[3:5]) if re.match(r"\d\d/\d\d/\d{4}$", d) else d
        e = ann.setdefault(c, {"n": 0, "last": ("", ""), "status": "", "mod": ""})
        e["n"] += 1; e["status"] = r.get("ESTADO_JURIDICO", "").strip(); e["mod"] = r.get("MODALIDAD", "").strip()
        if ymd > e["last"][0]:
            e["last"] = (ymd, (r.get("TIPO_DE_ANOTACION") or "").strip())
    ents = {}
    def ent(name):
        name = re.sub(r"\s+", " ", name or "").strip()
        if not name:
            return None
        k = bc._pkey(name)
        return ents.setdefault(k, {"n": name, "tit": {}, "rc": [], "min": {}, "dep": {}})
    for kind, role, codef in (("titulos", "Title holder", "CODIGO_EXPEDIENTE"), ("subcontratos", "Formalisation subcontract", "CODIGO_EXPEDIENTE"),
                              ("legalizacion", "Legalisation / formalisation request", "CODIGO_EXPEDIENTE"), ("reserva_especial", "Special reserve area beneficiary", "CODIGO_EXPEDIENTE")):
        for r in rows(kind):
            e = ent(r.get("NOMBRE_PERSONA"))
            if e is None:
                continue
            code = (r.get(codef) or "").strip()
            t = e["tit"].setdefault((code, role), {"min": [], "mun": set(), "dep": set(), "title": (r.get("TITULO_MINERO") or "").strip()})
            m = (r.get("MINERAL") or "").strip()
            if m and m not in t["min"]:
                t["min"].append(m)
            if r.get("MUNICIPIO"): t["mun"].add(r["MUNICIPIO"].strip().title())
            if r.get("DEPARTAMENTO"): t["dep"].add(r["DEPARTAMENTO"].strip().title()); e["dep"][r["DEPARTAMENTO"].strip().title()] = 1
            if m: e["min"][m] = e["min"].get(m, 0) + 1
    for kind, typ in (("comercializadores", "Certified trader / consumer"), ("plantas", "Certified processing plant")):
        seen = {}
        for r in rows(kind):
            e = ent(r.get("NOMBRE_PERSONA"))
            if e is None:
                continue
            k = (id(e), r.get("NUMERO_RADICADO", ""))
            m = (r.get("MINERAL") or "").strip()
            if k in seen:
                if m and m not in seen[k][2]:
                    seen[k][2] += "; " + m
                continue
            row = [r.get("NUMERO_RADICADO", "").strip(), typ, m, (r.get("ESTADO_SOLICITUD") or "").strip()]
            seen[k] = row; e["rc"].append(row)
            if m: e["min"][m] = e["min"].get(m, 0) + 1
    top = lambda d, n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])[:n]]
    for k, e in ents.items():
        rid = "COMN" + hashlib.sha1(k.encode()).hexdigest()[:12]
        tit = []
        for (code, role), t in sorted(e["tit"].items()):
            a = ann.get(t["title"] or code, {})
            last = a.get("last", ("", ""))
            tit.append([code, role + (f" (title {t['title']})" if t["title"] else ""), "; ".join(t["min"])[:200], ", ".join(sorted(t["mun"]))[:120], ", ".join(sorted(t["dep"])),
                        a.get("mod", ""), a.get("status", ""), (f"{last[1]} ({last[0]})" if last[0] else ""), str(a.get("n", "") or "")])
        roles = sorted({r for (_, r) in e["tit"]} | {x[1] for x in e["rc"]})
        sh.company("Colombia", {"id": rid, "n": e["n"], "t": "", "s": "; ".join(roles)[:160] + (f" · {len(e['tit'])} titles/areas" if e["tit"] else ""),
                                "k": "; ".join(top(e["min"], 2))[:120], "a": ", ".join(list(e["dep"])[:4]),
                                "x": "https://www.anm.gov.co/rucom", "src": "ANM RUCOM and National Mining Register"})
        kv = [["Roles", "; ".join(roles)], ["Minerals", "; ".join(top(e["min"], 8))], ["Departments", ", ".join(e["dep"])],
              ["Titles and areas", str(len(e["tit"]))], ["RUCOM certificates", str(len(e["rc"]))]]
        sh.detail("Colombia", rid, {"kv": [x for x in kv if x[1] and x[1] != "0"], "mt": tit[:200], "rc": e["rc"][:100]})
    return len(ents)


def brazil_anp(sh, folder):
    """Brazil: ANP's register of fuel distributors authorised to operate (with revoked and cancelled ones), the storage and
    loading contracts between them that ANP approved, and ANP authorisations to build and operate natural-gas facilities."""
    import gzip, glob, io
    def latest(pat):
        f = sorted(glob.glob(os.path.join(folder, pat)))
        return f[-1] if f else None
    ents = {}
    def ent(key, name, cnpj=""):
        e = ents.setdefault(key, {"n": name, "t": cnpj, "kv": {}, "cc": [], "gas": [], "role": set(), "uf": set()})
        return e
    f = latest("br_anp_*planilha-aea-filiais.csv.gz")
    if f:
        lines = gzip.open(f, "rt", encoding="latin-1").read().splitlines()
        i = next((k for k, l in enumerate(lines) if l.startswith("C\u00f3digo Agente") or l.startswith("Código Agente")), None)
        for r in (csv.DictReader(lines[i:], delimiter=";") if i is not None else []):
            cn = (r.get("CNPJ") or "").strip()
            if not cn:
                continue
            e = ent(cn, (r.get("Razão Social") or "").strip(), cn)
            e["role"].add("Fuel distributor (ANP)")
            e["uf"].add((r.get("UF") or "").strip())
            e["kv"].update({"ANP status": f"{(r.get('Situação') or '').strip()} since {(r.get('Início da Situação') or '').strip()}",
                            "Authorisation": " ".join(x for x in ((r.get("Tipo de Autorização") or r.get("Tipo de Ato") or "").strip(), "no. " + (r.get("Número da Autorização") or "").strip()) if x),
                            "Head office": ", ".join(x for x in ((r.get("Endereço da Matriz") or "").strip(), (r.get("Municipio") or "").strip(), (r.get("UF") or "").strip()) if x),
                            "Trade name": (r.get("Nome Reduzido") or "").strip()})
    f = latest("br_anp_*ce-cr.csv.gz")
    if f:
        raw = gzip.open(f, "rb").read()
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            txt = raw.decode("latin-1")
        for r in csv.DictReader(io.StringIO(txt.lstrip("\ufeff")), delimiter=";"):
            a = (r.get("RAZÃO SOCIAL DA CEDENTE") or "").strip(); acn = (r.get("CNPJ DA CEDENTE") or "").strip()
            b = (r.get("RAZÃO SOCIAL DA CESSIONÁRIA") or "").strip(); bcn = (r.get("CNPJ DA CESSIONÁRIA") or "").strip()
            row = lambda other, role: [(r.get("TIPO DE CONTRATO") or "").strip().title(), role, other, (r.get("MUNICÍPIO DA CEDENTE") or "").strip().title() + "/" + (r.get("UF DA CEDENTE") or "").strip(),
                                       (r.get("VOLUME (m³)") or "").strip(), (r.get("INÍCIO CONTRATO (ATO DE HOMOLOGAÇÃO)") or "").strip(), (r.get("PROCESSO") or "").strip()]
            if acn:
                e = ent(acn, a, acn); e["role"].add("Storage or loading provider (ANP contracts)"); e["cc"].append(row(b, "Provides space to"))
            if bcn:
                e = ent(bcn, b, bcn); e["role"].add("Storage or loading user (ANP contracts)"); e["cc"].append(row(a, "Uses space of"))
    f = latest("br_anp_*autorizacoes-construcao-operacao-gas-natural.csv.gz")
    if f:
        raw = gzip.open(f, "rb").read()
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            txt = raw.decode("latin-1")
        for r in csv.DictReader(io.StringIO(txt)):
            name = (r.get("Empresa") or "").strip()
            if not name:
                continue
            e = ent("G:" + bc._pkey(name), name)
            e["role"].add("Natural-gas facility authorisation (ANP)")
            e["gas"].append([(r.get("TipoDaAutorizacao") or "").strip(), (r.get("TipoDeInstalacao") or "").strip(), (r.get("NomeDaInstalacao") or "").strip(),
                             (r.get("Trecho") or "").strip(), (r.get("Capacidade") or r.get("Extensao") or "").strip(),
                             " ".join(x for x in ((r.get("TipoDoAto") or "").strip(), (r.get("NumeroDoAto") or "").strip().replace(".0", "")) if x), (r.get("DataDaOutorga") or "").strip()])
    for key, e in ents.items():
        rid = "BRANP" + hashlib.sha1(key.encode()).hexdigest()[:12]
        sh.company("Brazil", {"id": rid, "n": e["n"], "t": e["t"], "s": "; ".join(sorted(e["role"]))[:160], "k": e["kv"].get("ANP status", ""),
                              "a": ", ".join(sorted(x for x in e["uf"] if x)), "x": "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos", "src": "ANP open data"})
        sh.detail("Brazil", rid, {"kv": [[k, v] for k, v in e["kv"].items() if v], "cc": e["cc"][:200], "gas": e["gas"][:200]})
    return len(ents)


def brazil_rntrc(sh, folder):
    """Brazil: ANTT's register of road cargo carriers (RNTRC): transport companies and cooperatives only (ETC, CTC);
    self-employed truckers (TAC, identified by CPF) are left out."""
    import gzip, glob
    f = sorted(glob.glob(os.path.join(folder, "br_rntrc_*.csv.gz")))
    if not f:
        return 0
    n = 0
    for r in csv.DictReader(gzip.open(f[-1], "rt", encoding="utf-8", errors="replace"), delimiter=";"):
        if (r.get("categoria_transportador") or "").strip() not in ("ETC", "CTC"):
            continue
        cn = (r.get("cpfcnpjtransportador") or "").strip()
        if len(re.sub(r"\D", "", cn)) != 14:
            continue
        name = re.sub(r"^['\s]+|['\s]+$", "", r.get("nome_transportador") or "")
        cat = {"ETC": "Transport company", "CTC": "Transport cooperative"}[r["categoria_transportador"].strip()]
        sh.company("Brazil", {"id": "BRRT" + re.sub(r"\D", "", r.get("numero_rntrc") or cn), "n": name, "t": cn,
                              "s": f"RNTRC {r.get('numero_rntrc', '').strip()}: {(r.get('situacao_rntrc') or '').strip().title()} ({cat}, registered {(r.get('data_primeiro_cadastro') or '').strip()})",
                              "a": f"{(r.get('municipio') or '').strip().title()}/{(r.get('uf') or '').strip()}", "x": "https://consultapublica.antt.gov.br/Site/ConsultaRNTRC.aspx",
                              "src": "ANTT RNTRC road cargo carriers register"})
        n += 1
    return n


PSM_EN = {"Convocatoria para Asambleas Generales": "Shareholders' meeting called", "Estructura Accionaria": "Share-register notice (current share structure recorded)",
          "Identificación de la persona o grupo de personas consideradas como Beneficiario Controlador.": "Controlling beneficiary identified",
          "Informe anual sobre la situación financiera de SAS": "SAS annual financial report", "Balance (liquidación)": "Liquidation balance sheet",
          "Reducción del Capital Social": "Capital reduction", "Estados Financieros, Notas y Dictamen de los Comisarios": "Financial statements and statutory auditors' report",
          "Acuerdo de Transformación": "Change of company form", "Acuerdo de Asamblea Sobre Aumento de Capital Social": "Capital increase",
          "Acuerdos Sobre Fusión, Último Balance de Cada Sociedad, Sistema Establecido para la Extinción de su Pasivo": "Merger",
          "Aviso de suscripción y pago de la totalidad del capital social": "Capital fully subscribed and paid",
          "Transmisión de dominio o constitución de derechos sobre títulos representativos de partes sociales o acciones.": "Transfer of shares or rights over shares",
          "Resolución de Escisión": "Spin-off (escisión)", "Acuerdo sobre Distribución Parcial (liquidación)": "Partial distribution in liquidation"}


def mexico_psm(sh, folder):
    """Mexico: company notices published in the Secretaría de Economía's PSM system since 2015. One record per company with
    every notice it published (type, number, date) and, where the notice document has been fetched, its text (company RFC
    and the legal representative who filed it; individuals' RFC numbers are removed)."""
    import gzip, glob
    cos, docs = {}, {}
    for f in sorted(glob.glob(os.path.join(folder, "mx_psm_docs_*.jsonl.gz"))):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            d = json.loads(line)
            docs[d["num"]] = d
    for f in sorted(glob.glob(os.path.join(folder, "mx_psm_index_*.jsonl.gz"))):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            name = re.sub(r"\s+", " ", r.get("company") or "").strip()
            if len(name) < 3:
                continue
            e = cos.setdefault(bc._pkey(name), {"n": name, "rows": {}})
            d = r.get("date", "")
            ymd = f"{d[6:10]}-{d[3:5]}-{d[0:2]}" if len(d) >= 10 else d
            e["rows"][r["num"]] = [ymd, PSM_EN.get(r["type"], r["type"]), r["type"], r["num"]]
    for k, e in cos.items():
        rid = "MXP" + hashlib.sha1(k.encode()).hexdigest()[:12]
        rows = sorted(e["rows"].values(), reverse=True)
        kinds = {}
        for x in rows:
            kinds[x[1]] = kinds.get(x[1], 0) + 1
        rfc, reps, texts = "", [], []
        for x in rows:
            d = docs.get(x[3])
            if not d or not d.get("text"):
                continue
            t = d["text"]
            m = re.search(r"con RFC ([A-ZÑ&]{3}\d{6}[A-Z0-9]{3})\b", t)
            rfc = rfc or (m.group(1) if m else "")
            m = re.search(r"publicaci[oó]n realizada por ([A-ZÁÉÍÓÚÑ ,.'-]{5,80}?),? con RFC", t)
            if m and m.group(1).strip().title() not in reps:
                reps.append(m.group(1).strip().title())
            body = re.sub(r"\s+", " ", t.split("PUBLICACIÓN", 1)[-1]).strip()[:1500]
            texts.append([x[0], x[1], body])
        sh.company("Mexico", {"id": rid, "n": e["n"], "t": ("RFC " + rfc) if rfc else "", "s": f"{len(rows)} company notice{'s' if len(rows) != 1 else ''} in PSM, latest {rows[0][0]}",
                              "k": "; ".join(f"{k} ({v})" for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])[:3])[:160],
                              "o": "; ".join(f"{r} (Legal representative who filed a notice)" for r in reps[:6]),
                              "x": "https://psm.economia.gob.mx/PSM/", "src": "PSM company notices (Secretaría de Economía)"})
        sh.detail("Mexico", rid, {"kv": [["Notices published", str(len(rows))]] + ([["Legal representative(s) named in notices", "; ".join(reps)]] if reps else []),
                                  "nt": rows[:150], "ntx": texts[:20]})
        for r in reps[:6]:
            sh.person("Mexico", {"n": r, "co": e["n"], "r": "Legal representative (filed a PSM notice)", "t": ("RFC " + rfc) if rfc else "", "x": "https://psm.economia.gob.mx/PSM/",
                                 "src": "PSM company notices (Secretaría de Economía)"})
    return len(cos)


def colombia_fines(sh, folder):
    """Colombia: fines and penalties that public bodies imposed on their contractors (SECOP I register of 'multas y
    sanciones'). One record per contractor. ID numbers are kept only for companies (NIT); individuals' are dropped."""
    import gzip, glob
    f = sorted(glob.glob(os.path.join(folder, "co_sanciones_multas_secop1_*.csv.gz")))
    if not f:
        return 0
    ents = {}
    for r in csv.DictReader(gzip.open(f[-1], "rt", encoding="utf-8", errors="replace")):
        name = re.sub(r"\s+", " ", r.get("Nombre Contratista") or "").strip()
        if len(name) < 3:
            continue
        doc = re.sub(r"\D", "", r.get("Documento Contratista") or "")
        nit = doc if (len(doc) in (9, 10) and doc[0] in "89" and bc.CO_WORDS.search(name)) else ""
        e = ents.setdefault(nit or ("P:" + bc._pkey(name)), {"n": name, "t": nit, "rows": [], "sum": 0.0})
        d = (r.get("Fecha de Firmeza") or r.get("Fecha de Publicacion") or "")[:10]
        ymd = f"{d[6:10]}-{d[0:2]}-{d[3:5]}" if re.match(r"\d\d/\d\d/\d{4}", d) else d
        try:
            val = float(r.get("Valor Sancion") or 0)
        except ValueError:
            val = 0.0
        e["sum"] += val
        e["rows"].append([ymd, (r.get("Nombre Entidad") or "").strip(), f"{val:,.0f}", (r.get("Numero de Resolucion") or "").strip(), (r.get("Numero de Contrato") or "").strip(),
                          (r.get("Municipio") or "").strip(), (r.get("Ruta de Proceso") or "").strip()])
    for k, e in ents.items():
        rid = "COFN" + hashlib.sha1(k.encode()).hexdigest()[:12]
        rows = sorted(e["rows"], reverse=True)
        sh.company("Colombia", {"id": rid, "n": e["n"], "t": ("NIT " + e["t"]) if e["t"] else "", "s": f"{len(rows)} contract fine{'s' if len(rows) != 1 else ''} or penalt{'ies' if len(rows) != 1 else 'y'}, COP {e['sum']:,.0f} in total",
                                "k": f"Latest: {rows[0][1]} ({rows[0][0]})"[:140], "a": rows[0][5], "x": "https://www.colombiacompra.gov.co/", "src": "SECOP I fines and penalties on state contractors"})
        sh.detail("Colombia", rid, {"kv": [["Fines and penalties", str(len(rows))], ["Total (COP)", f"{e['sum']:,.0f}"]], "fn": rows[:100]})
    return len(ents)


HS = dict(zip([f"{i:02d}" for i in range(1, 98)], """Live animals|Meat|Fish and seafood|Dairy, eggs, honey|Other animal products|Live plants|Vegetables|Fruit and nuts|Coffee, tea, spices|Cereals|Milling products|Oil seeds (incl. soya)|Gums and resins|Vegetable plaiting materials|Fats and oils|Meat and fish preparations|Sugar|Cocoa|Cereal preparations|Vegetable and fruit preparations|Miscellaneous food|Beverages and spirits|Animal feed and food residues|Tobacco|Salt, stone, cement|Ores|Mineral fuels and oils|Inorganic chemicals|Organic chemicals|Pharmaceuticals|Fertilisers|Dyes and paints|Cosmetics and perfumery|Soaps and waxes|Glues and enzymes|Explosives|Photographic goods|Miscellaneous chemicals|Plastics|Rubber|Hides and leather|Leather goods and bags|Furs|Wood|Cork|Basketware|Wood pulp|Paper|Printed matter|Silk|Wool|Cotton|Other vegetable fibres|Man-made filaments|Man-made staple fibres|Wadding and rope|Carpets|Special fabrics|Coated textiles|Knitted fabrics|Knitted clothing|Woven clothing|Other textile articles|Footwear|Headgear|Umbrellas|Feathers|Stone and cement articles|Ceramics|Glass|Precious metals and stones (incl. gold)|Iron and steel|Iron and steel articles|Copper|Nickel|Aluminium|(reserved)|Lead|Zinc|Tin|Other base metals|Tools and cutlery|Miscellaneous metal articles|Machinery|Electrical and electronic equipment|Railway equipment|Vehicles|Aircraft|Ships and boats|Optical and medical instruments|Clocks and watches|Musical instruments|Arms and ammunition|Furniture|Toys and sports goods|Miscellaneous manufactures|Art and antiques""".split("|")))


EN = {"2701": "Coal", "2704": "Coke", "2709": "Crude oil", "2710": "Refined petroleum products (gasoline, diesel, fuel oil, lubricants)", "2711": "Petroleum gases (LNG, LPG, natural gas)", "2712": "Petroleum jelly and waxes",
      "2713": "Petroleum coke and bitumen", "2714": "Natural bitumen and asphalt", "2715": "Bituminous mixtures", "2716": "Electricity", "2707": "Coal-tar oils (benzene, toluene)", "2703": "Peat", "2702": "Lignite"}


ET = {"crude": "Crude oil", "gasoline": "Gasoline and light oils", "diesel": "Diesel, fuel oil, jet fuel and lubricants", "lng": "LNG (liquefied natural gas)", "lpg": "LPG (propane, butane)", "gas": "Natural gas (pipeline)",
      "power": "Electricity", "coal": "Coal and coke", "other": "Bitumen, petroleum coke and other"}


def energy_type(h):
    """The kind of energy product for a tariff code of chapter 27 (4 or 6 digits)."""
    h = (h + "00")[:6]
    if h[:4] == "2709": return "crude"
    if h[:4] == "2710": return "gasoline" if h[4:6] == "12" else "diesel"
    if h[:4] == "2711": return "lng" if h[4:6] == "11" else ("gas" if h[4:6] == "21" else ("lpg" if h[4] == "1" else "gas"))
    if h[:4] == "2716": return "power"
    if h[:4] in ("2701", "2702", "2703", "2704"): return "coal"
    return "other"


def energy_fields(rec, codes):
    """Marks a record that trades energy products: 'et' lists the kinds, and the summary line says so."""
    kinds = list(dict.fromkeys(energy_type(c) for c in codes))
    if kinds:
        rec["et"] = ",".join(kinds)
        rec["k"] = ("ENERGY: " + ", ".join(ET[k] for k in kinds) + ". " + rec.get("k", ""))[:220]


def uruguay_customs(sh, folder):
    """Uruguay: importers and exporters in the customs declarations (DUA) that the Dirección Nacional de Aduanas publishes
    daily under Ley 19.438 art. 43. One record per trader, with a row per year and flow. Document numbers are kept as customs publishes them."""
    import gzip, glob
    try:
        import pycountry
        cname = lambda c: (getattr(pycountry.countries.get(numeric=c.zfill(3)), "name", None) or c)
    except Exception:
        cname = lambda c: c
    flow = {"I": "Imports", "E": "Exports", "T": "Transit"}
    ents = {}
    best = {}
    for f in sorted(glob.glob(os.path.join(folder, "uy_dua[34]_*.jsonl.gz"))):   # the newest version of each year
        best[f[-13:-9]] = f
    for f in sorted(best.values()):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            name = r["name"].strip()
            if len(name) < 3:
                continue
            rut = r["doc"] if (str(r.get("doc_type")) == "4" and len(r["doc"]) == 12) else ""
            e = ents.setdefault(rut or ("N:" + bc._pkey(name)), {"n": name, "t": rut, "rows": [], "tot": {}})
            if not rut and r.get("doc") and not e.get("doc"):
                e["doc"] = f"document type {r.get('doc_type')}: {r['doc']}"   # as published by customs
            fl = flow.get(r["regime"], r["regime"] or "Other")
            e["tot"][fl] = e["tot"].get(fl, 0) + r["value"]
            e.setdefault("yv", {})[r["year"]] = e.setdefault("yv", {}).get(r["year"], 0) + r["value"]
            for k2, v2 in r["ncm"]:
                e.setdefault("ch", {})[k2[:2]] = e.setdefault("ch", {}).get(k2[:2], 0) + v2
            prods = "; ".join(f"{HS.get(k[:2], k[:2])} ({k}) {v:,}" for k, v in r["ncm"][:5])
            for m, h, c, v2, kg in r.get("energy", []):
                e.setdefault("en", []).append([f"{r['year']}-{m}", fl, f"{ET[energy_type(h)]} ({h})", cname(c), f"{kg:,}", f"{v2:,}"]); e.setdefault("ecodes", collections_Counter())[h] += v2
            e["rows"].append([str(r["year"]), fl, f"{r['declarations']:,}", f"{r['value']:,}", f"{r['kg']:,}", prods, "; ".join(f"{cname(k)} {v:,}" for k, v in r["countries"][:5])])
    for k, e in ents.items():
        rid = "UYCU" + hashlib.sha1(k.encode()).hexdigest()[:12]
        rows = sorted(e["rows"], key=lambda x: (x[0], x[1]), reverse=True)
        yrs = sorted({x[0] for x in rows})
        rec = {"id": rid, "n": e["n"], "t": ("RUT " + e["t"]) if e["t"] else (e.get("doc") or ""), "e": "Company or organisation" if bc.CO_WORDS.search(e["n"]) or re.search(r"\b(S\.?A\.?S?|S\.?R\.?L\.?|LTDA)\.?$", e["n"], re.I) else "",
                               "s": "; ".join(f"{fl} USD {v:,}" for fl, v in sorted(e["tot"].items(), key=lambda x: -x[1])) + f" ({yrs[0]}–{yrs[-1]})" if yrs else "",
                               "k": ("Latest year: " + rows[0][5])[:160] if rows else "", "x": "https://www.aduanas.gub.uy/", "src": "Uruguay customs declarations (DNA, DUA diarios)",
                               "g": ",".join(c for c, _ in sorted(e.get("ch", {}).items(), key=lambda x: -x[1])[:8] if c in HS), "v": sum(e["tot"].values()), "yv": ",".join(f"{y}:{v}" for y, v in sorted(e.get("yv", {}).items(), reverse=True))}
        energy_fields(rec, [c for c, _ in e["ecodes"].most_common()] if e.get("ecodes") else [])
        sh.company("Uruguay", rec)
        sh.detail("Uruguay", rid, {"kv": [[fl + " (customs value, USD)", f"{v:,}"] for fl, v in sorted(e["tot"].items(), key=lambda x: -x[1])] + [["Years with declarations", f"{yrs[0]}–{yrs[-1]} ({len(yrs)})"]], "cu": rows[:80], **({"en": sorted(e["en"], reverse=True)[:400]} if e.get("en") else {})})
    return len(ents)


def uruguay_bcu(sh, folder):
    """Uruguay: institutions in the registers of the financial regulator (BCU, Superintendencia de Servicios Financieros):
    shareholders with stakes, board, management, statutory auditors, activities, relevant events and filings."""
    import gzip, glob
    f = sorted(glob.glob(os.path.join(folder, "uy_bcu_institutions.jsonl.gz")))
    if not f:
        return 0
    FILE = "https://www.bcu.gub.uy/_layouts/15/BCU.Registros/handler/FilesHandler.ashx?op=GetDocumentFile&NombreArchivo="
    n = 0
    for line in gzip.open(f[-1], "rt", encoding="utf-8"):
        r = json.loads(line)
        sec, T = {}, r["tables"]
        for i, t in enumerate(T[:-1]):
            if len(t) == 1 and t[0] and isinstance(t[0][0], str) and not T[i + 1][0][0].startswith("No se encontraron"):
                sec[t[0][0]] = T[i + 1]
        split = lambda c: (re.match(r"(\d\d/\d\d/\d{4})\s+(.*)", c) or [None, "", c])
        def people(key):
            out = []
            for row in sec.get(key, []):
                m = split(row[0]); nm = re.sub(r"\s+N/A\b", "", m[2]).strip()
                if "," in nm:
                    a, b = nm.split(",", 1); nm = f"{b.strip()} {a.strip()}"
                d = m[1]; out.append([nm, row[1] if len(row) > 1 else "", f"{d[6:]}-{d[3:5]}-{d[:2]}" if d else ""])
            return out
        board, mgmt, synd = people("Directorio"), people("Administración"), people("Sindicatura")
        holders = [[x[0], x[1] if len(x) > 1 else ""] for x in sec.get("Accionistas o Socios", [])]
        acts = [re.sub(r"^\d+\s+\d+\s+", "", x[0]) + (f" (since {x[1]}, {x[2].lower()})" if len(x) > 2 else "") for x in sec.get("Actividades", [])]
        ev = [[f"{x[0][6:]}-{x[0][3:5]}-{x[0][:2]}", x[1], (FILE + x[-1]["file"]) if isinstance(x[-1], dict) else ""] for x in sec.get("Fecha de referencia", []) if len(x) >= 2]
        fil = [[f"{x[0][6:]}-{x[0][3:5]}-{x[0][:2]}", x[1], x[2] if len(x) > 2 and isinstance(x[2], str) else "", (FILE + x[-1]["file"]) if isinstance(x[-1], dict) else ""] for x in sec.get("Fecha", []) if len(x) >= 2]
        rid = f"UYBCU{r['id']}"
        offs = [f"{a} ({b})" for a, b, _ in board + synd] + [f"{a} ({b})" for a, b, _ in mgmt[:20]]
        sh.company("Uruguay", {"id": rid, "n": r["name"], "t": "", "e": "Company or organisation", "s": f"{r['status']}; " + "; ".join(acts[:2]) if acts else r["status"], "a": r["address"],
                               "k": ("Shareholders: " + "; ".join(f"{a} {b}" for a, b in holders[:6]))[:200] if holders else "", "o": "; ".join(offs)[:1500], "x": r["url"], "src": "BCU financial regulator registers"})
        kv = [[k, v] for k, v in (("Trade name", r["fantasy"]), ("Status", r["status"]), ("Website", r["web"]), ("External auditor", r["auditor"]), ("Activities registered", "; ".join(acts))) if v]
        d = {"kv": kv}
        if holders: d["hs"] = holders[:100]
        if board or synd: d["bd"] = (board + synd)[:100]
        if mgmt: d["mg"] = mgmt[:100]
        if ev: d["ev"] = sorted(ev, reverse=True)[:150]
        if fil: d["fl"] = sorted(fil, reverse=True)[:150]
        sh.detail("Uruguay", rid, d)
        for a, b, dt_ in board + synd + mgmt:
            sh.person("Uruguay", {"n": a, "r": b + (f" since {dt_}" if dt_ else ""), "co": r["name"], "x": r["url"]})
        for a, b in holders:
            sh.person("Uruguay", {"n": a, "r": f"Shareholder or partner, {b}" if b else "Shareholder or partner", "co": r["name"], "x": r["url"]})
        n += 1
    return n


def uruguay_open(sh, folder):
    """Uruguay open-data catalogue: sanctions on companies (consumer authority and the energy and water regulator URSEA),
    the official list of politically exposed persons (SENACLAFT) and the industrial companies directory (MIEM)."""
    import gzip, glob
    def rows(part, delim=","):
        f = sorted(glob.glob(os.path.join(folder, f"uy_open_*{part}*.csv.gz")))
        if not f:
            return []
        raw = gzip.open(f[-1], "rb").read()
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            txt = raw.decode("latin-1")
        return list(csv.DictReader(txt.splitlines(), delimiter=delim))
    n, ents = 0, {}
    for r in rows("datos_sanciones", ";"):
        nm = (r.get("razon_social") or "").strip()
        if len(nm) < 3:
            continue
        d = (r.get("fecha_resolucion") or "").split("/")
        e = ents.setdefault(bc._pkey(nm), {"n": nm, "alt": (r.get("nombre_comercial") or "").strip(), "a": (r.get("departamento") or "").title(), "rows": []})
        e["rows"].append([f"{d[2]}-{int(d[1]):02d}-{int(d[0]):02d}" if len(d) == 3 and d[2].isdigit() else "", "Consumer protection authority (Defensa del Consumidor)", (r.get("tipo_infraccion") or "").strip(), (r.get("tipo_sancion") or "").strip(),
                          ((r.get("monto_ur") or "0").strip() + " UR") if (r.get("monto_ur") or "0").strip() not in ("0", "") else ""])
    for r in rows("registro-de-sanciones"):
        nm = (r.get("Empresa") or "").strip()
        if len(nm) < 3:
            continue
        e = ents.setdefault(bc._pkey(nm), {"n": nm, "alt": "", "a": "", "rows": []})
        e["rows"].append([(r.get("Fecha") or "")[:10], "URSEA (energy and water regulator)", "; ".join(x for x in ((r.get("Sector") or "").strip(), (r.get("Motivo") or "").strip(), "resolution " + (r.get("Resolucion") or "").strip()) if x),
                          (r.get("Sancion aplicada") or "").strip(), " ".join(x for x in ((r.get("Importe ") or r.get("Importe") or "").strip(), (r.get("Moneda ") or r.get("Moneda") or "").strip()) if x)])
    for k, e in ents.items():
        rid = "UYSN" + hashlib.sha1(k.encode()).hexdigest()[:12]
        rs = sorted(e["rows"], reverse=True)
        sh.company("Uruguay", {"id": rid, "n": e["n"], "s": f"{len(rs)} sanction{'s' if len(rs) != 1 else ''} published, latest {rs[0][0]}", "k": f"{rs[0][1]}: {rs[0][3]} ({rs[0][2]})"[:160], "a": e["a"],
                               "h": ("Trades as " + e["alt"]) if e["alt"] and e["alt"].upper() != e["n"].upper() else "", "x": "https://catalogodatos.gub.uy/dataset?q=sanciones", "src": "Uruguay sanctions on companies (consumer authority, URSEA)"})
        sh.detail("Uruguay", rid, {"sq": rs[:150]}); n += 1
    for r in rows("empresasdei"):
        nm, rut = (r.get("Denominación Social") or "").strip(), re.sub(r"\D", "", r.get("RUT") or "")
        if len(nm) < 3:
            continue
        web = (r.get("Sitio web") or "").strip()
        sh.company("Uruguay", {"id": "UYDEI" + (rut or hashlib.sha1(nm.encode()).hexdigest()[:10]), "n": nm, "t": ("RUT " + rut) if len(rut) == 12 else "", "s": (r.get("Estado de la empresa") or "").strip() + "; registered " + (r.get("Fec. Registro") or "")[:10],
                               "k": (r.get("Descripción Código CIIU principal") or "").strip()[:140], "a": ", ".join(x for x in ((r.get("Dirección Estab. Principal ") or "").strip(), (r.get("Departamento Estab. Principal") or "").strip()) if x and x != "S/D"),
                               "h": "; ".join(x for x in (("Trades as " + (r.get("Nombre comercial") or "").strip()) if (r.get("Nombre comercial") or "").strip() not in ("", "S/D", nm) else "", ("Website " + web) if web not in ("", "S/D") else "") if x),
                               "x": "https://www.gub.uy/ministerio-industria-energia-mineria/dei", "src": "Uruguay industrial companies directory (MIEM DEI)"}); n += 1
    mp = os.path.join(folder, "icij_pep_matches.json")   # people on the list whose full name is an officer in the ICIJ Offshore Leaks data
    matches = json.load(open(mp)) if os.path.exists(mp) else {}
    for r in rows("lista-actualizada-de-pep"):
        nm = (r.get("NOMBRE") or "").strip()
        for m in matches.get(nm, []):
            sh.person("Uruguay", {"n": nm.title(), "r": f"FLAG, same full name in offshore leaks: {m['role']} {m['entity']} ({m['jur']}; {m['source']}; linked to {m['linked']}). A name match to verify, not proof",
                                  "co": m["entity"], "x": "https://www.gub.uy/secretaria-nacional-lucha-contra-lavado-activos-financiamiento-terrorismo/"}); n += 1
        if len(nm) > 3:
            sh.person("Uruguay", {"n": nm.title(), "r": "Politically exposed person: " + (r.get("CARGO") or "").strip().capitalize() + (f" (CI {r['CI'].strip()})" if (r.get("CI") or "").strip() else ""), "co": (r.get("ORGANISMO") or "").strip(),
                                  "x": "https://www.gub.uy/secretaria-nacional-lucha-contra-lavado-activos-financiamiento-terrorismo/"}); n += 1
    return n


def uruguay_empresas(sh, folder):
    """Uruguay open-data catalogue: companies registered through "Empresa en el Día" (RUT, name, legal form, by month)
    and the broadcasting regulator's list of licence holders with their members and each member's percentage."""
    import collections, csv, glob, gzip, io
    def read(f):
        raw = gzip.open(f, "rb").read()
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            txt = raw.decode("latin-1")
        d = ";" if txt[:400].count(";") > txt[:400].count(",") else ","
        return list(csv.reader(io.StringIO(txt), delimiter=d))
    n = 0; seen = set()
    X = "https://catalogodatos.gub.uy/dataset/creacion-de-empresas-a-traves-de-empresa-en-el-dia"
    for f in sorted(glob.glob(os.path.join(folder, "uy_empresas_*.csv.gz"))):
        if "concesiones-licencias" in f:
            continue
        rs = read(f)
        if not rs:
            continue
        head = [h.strip().lower() for h in rs[0]]
        ir = next((i for i, h in enumerate(head) if h.startswith("rut")), None); im = next((i for i, h in enumerate(head) if h.startswith("raz")), None); it = next((i for i, h in enumerate(head) if h.startswith("tipo")), None)
        if ir is None or im is None:
            continue
        when = re.sub(r"^.*?_gub_|\.csv\.gz$", "", os.path.basename(f)).replace("-", " ").replace("_", " ")
        for r in rs[1:]:
            if len(r) <= max(ir, im):
                continue
            rut, name = re.sub(r"\D", "", r[ir]), r[im].strip()
            if len(rut) != 12 or len(name) < 3 or rut in seen:
                continue
            seen.add(rut)
            sh.company("Uruguay", {"id": "UYED" + rut, "n": name, "t": "RUT " + rut, "e": (r[it].strip().capitalize() if it is not None and len(r) > it else ""), "s": "Registered through Empresa en el Día (" + when + ")", "x": X,
                                   "src": "Uruguay companies registered through Empresa en el Día"})
            n += 1
    XM = "https://catalogodatos.gub.uy/dataset/titularidad-de-servicios-de-difusion-de-contenido-audiovisual"
    by = collections.defaultdict(list)
    for f in glob.glob(os.path.join(folder, "uy_empresas_*concesiones-licencias*.csv.gz")):
        rs = read(f)
        head = [h.strip() for h in rs[0]]
        for r in rs[1:]:
            d = dict(zip(head, (x.strip() for x in r)))
            if len(d.get("Titular", "")) >= 3:
                by[d["Titular"]].append(d)
    nc = lambda v: v if v and v != "N/C" else ""
    for holder, ds in by.items():
        lic = list(dict.fromkeys("; ".join(x for x in (nc(d.get("Tipo de medio")), nc(d.get("Modo")), nc(d.get("Distintivo")), nc(d.get("Frecuencia")), ('"' + d["Nombre fantasia"] + '"') if nc(d.get("Nombre fantasia")) else "", ", ".join(x for x in (nc(d.get("Localidad")), nc(d.get("Departamento"))) if x),
                                                   ("resolution " + d["Nro Resolucion 1"]) if nc(d.get("Nro Resolucion 1")) else "") if x) for d in ds))
        mem = list(dict.fromkeys((d.get("Integrantes", ""), d.get("Porcentaje participacion", "")) for d in ds if nc(d.get("Integrantes"))))
        rid = "UYMED" + hashlib.sha1(holder.encode()).hexdigest()[:12]
        sh.company("Uruguay", {"id": rid, "n": holder, "e": nc(ds[0].get("Tipo de empresa")), "s": f"Broadcasting licence holder: {len(lic)} licence{'s' if len(lic) != 1 else ''}", "k": lic[0][:160], "o": "; ".join(f"{m} (member, {p}%)" if nc(p) else f"{m} (member)" for m, p in mem)[:900],
                               "x": nc(ds[0].get("Enlace resolucion 1")) or XM, "src": "Uruguay broadcasting licence holders and their members (URSEC)"})
        sh.detail("Uruguay", rid, {"kv": [["Licence", x] for x in lic[:40]] + [["Member", f"{m}: {p}%" if nc(p) else m] for m, p in mem[:60]]})
        for m, p in mem:
            sh.person("Uruguay", {"n": m, "r": f"Member of broadcasting licence holder" + (f", {p}%" if nc(p) else "") + f" ({lic[0][:120]})", "co": holder, "x": XM})
        n += 1
    return n


def peru_customs(sh, folder):
    """Peru: importers and exporters in SUNAT's weekly customs databases (definitive regimes), merged over the weeks
    collected: FOB value, products with their trade descriptions, countries, ports, foreign suppliers and consignees."""
    import gzip, glob, collections
    import pycountry
    cn = lambda c: getattr(pycountry.countries.get(alpha_2=c), "name", c) if c else ""
    ents = {}
    best = {}
    for f in sorted(glob.glob(os.path.join(folder, "pe_aduanas*_*.jsonl.gz"))):   # the newest version of each week
        best[f[-17:-9]] = f
    for f in sorted(best.values()):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            name = r["name"].strip()
            if len(name) < 3:
                continue
            e = ents.setdefault(r["doc"] or ("N:" + bc._pkey(name)), {"n": name, "doc": r["doc"], "dt": r.get("doc_type", ""), "tot": {}, "decl": {}, "kg": {}, "ncm": {}, "ctry": collections.Counter(), "port": collections.Counter(),
                                                                       "par": collections.Counter(), "en": [], "weeks": set(), "ch": collections.Counter()})
            fl = "Imports" if r["flow"] == "I" else "Exports"
            e.setdefault("yv", {})["20" + r["week"][6:8]] = e.setdefault("yv", {}).get("20" + r["week"][6:8], 0) + r["fob"]
            e["tot"][fl] = e["tot"].get(fl, 0) + r["fob"]; e["decl"][fl] = e["decl"].get(fl, 0) + r["declarations"]; e["kg"][fl] = e["kg"].get(fl, 0) + r["kg"]; e["weeks"].add(r["week"])
            for k, v, d in r["ncm"]:
                x = e["ncm"].setdefault((fl, k), [0, d]); x[0] += v; e["ch"][k[:2]] += v
            for k, v in r["countries"]:
                e["ctry"][(fl, k)] += v
            for k, v in r["ports"]:
                e["port"][(fl, k)] += v
            for k, v, *c in r["partners"]:   # newer weekly files carry the partner's country as a third item
                e["par"][(fl, k)] += v
            for m, h, c, v2, kg in r.get("energy", []):
                e["en"].append([f"{m[:4]}-{m[4:6]}", fl, f"{ET[energy_type(h)]} ({h})", cn(c), f"{kg:,}", f"{v2:,}"]); e.setdefault("ecodes", collections_Counter())[h] += v2
    wk = lambda w: f"20{w[6:8]}-{w[4:6]}-{w[2:4]}"
    for k, e in ents.items():
        rid = "PECU" + hashlib.sha1(k.encode()).hexdigest()[:12]
        ws = sorted(wk(w) for w in e["weeks"])
        doc = ("RUC " + e["doc"]) if str(e["dt"]) == "4" and e["doc"] else ((f"document type {e['dt']}: {e['doc']}") if e["doc"] else "")
        prods = sorted(e["ncm"].items(), key=lambda x: -x[1][0])
        rec = {"id": rid, "n": e["n"], "t": doc, "e": "Company or organisation" if e["doc"].startswith("20") else "",
                            "s": "; ".join(f"{fl} USD {v:,} FOB" for fl, v in sorted(e["tot"].items(), key=lambda x: -x[1])) + f" (weeks to {ws[0]}–{ws[-1]})",
                            "k": ("Main: " + "; ".join(f"{d or HS.get(c[:2], c)} ({c})" for (fl, c), (v, d) in prods[:3]))[:180], "x": "http://www.aduanet.gob.pe/aduanas/informae/presentacion_bases_web.htm",
                            "o": "; ".join(f"{nm} ({'supplier' if fl == 'Imports' else 'consignee'})" for (fl, nm), v in e["par"].most_common(12))[:900],
                            "src": "Peru customs declarations (SUNAT weekly databases)", "g": ",".join(c for c, _ in e["ch"].most_common(8) if c in HS), "v": sum(e["tot"].values()), "yv": ",".join(f"{y}:{v}" for y, v in sorted(e.get("yv", {}).items(), reverse=True))}
        energy_fields(rec, [c for c, _ in e["ecodes"].most_common()] if e.get("ecodes") else [])
        sh.company("Peru", rec)
        d = {"kv": [[f"{fl} (FOB, USD)", f"{v:,}"] for fl, v in e["tot"].items()] + [[f"{fl}: declarations", f"{v:,}"] for fl, v in e["decl"].items()] + [[f"{fl}: net weight (kg)", f"{v:,}"] for fl, v in e["kg"].items()]
                   + [["Weeks covered", f"{len(ws)} weekly files, {ws[0]} to {ws[-1]}"]],
             "pp": [[fl, c, d2 or "", HS.get(c[:2], ""), f"{v:,}"] for (fl, c), (v, d2) in prods[:60]],
             "pc": [[fl, cn(c), f"{v:,}"] for (fl, c), v in e["ctry"].most_common(30)]}
        if e["par"]: d["ps"] = [[("Supplier" if fl == "Imports" else "Consignee"), nm, f"{v:,}"] for (fl, nm), v in e["par"].most_common(40)]
        if e["port"]: d["pt"] = [[fl, c, f"{v:,}"] for (fl, c), v in e["port"].most_common(15)]
        if e["en"]: d["en"] = sorted(e["en"], reverse=True)[:300]
        sh.detail("Peru", rid, d)
        for (fl, nm), v in e["par"].most_common(40):
            sh.person("Peru", {"n": nm, "r": ("Foreign supplier to" if fl == "Imports" else "Foreign consignee of") + f" (USD {v:,} FOB)", "co": e["n"], "t": doc, "x": "http://www.aduanet.gob.pe/aduanas/informae/presentacion_bases_web.htm"})
    return len(ents)


def colombia_customs(sh, folder):
    """Colombia: importers and exporters in DIAN's monthly customs statistics files, merged over the months collected:
    FOB and CIF value, weight, duties and VAT paid, products with their descriptions, countries, customs offices, foreign
    suppliers and consignees, customs brokers, carriers, and fuel and energy products month by month. DIAN withholds the
    names of individuals ("PERSONA NATURAL"); those lines are not attributed to anyone."""
    import gzip, glob, collections
    ents = {}
    best = {}
    for f in sorted(glob.glob(os.path.join(folder, "co_dian_*_*.jsonl.gz"))):
        best[os.path.basename(f)] = f
    C = collections.Counter
    for f in sorted(best.values()):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            if "name" not in r:
                continue
            name = (r["name"] or "").strip()
            if len(name) < 3 and not r.get("doc"):
                continue
            doc = (r.get("doc") or "").lstrip("0")
            k = doc or ("N:" + bc._pkey(name))
            e = ents.get(k)
            if e is None:
                e = ents[k] = {"n": name, "doc": doc, "dt": r.get("doc_type", ""), "tot": C(), "cif": C(), "decl": C(), "kg": C(), "ncm": {}, "ctry": C(), "port": C(), "par": C(), "brk": C(), "car": C(), "mode": C(),
                               "reg": C(), "en": [], "months": set(), "ch": C(), "yr": {}, "duty": 0, "vat": 0, "addr": "", "city": "", "cls": ""}
            fl = "Imports" if r["flow"] == "I" else "Exports"
            y = r["ym"][:4]
            e["months"].add(r["ym"]); e["tot"][fl] += r["fob"]; e["cif"][fl] += r.get("cif", 0); e["decl"][fl] += r["declarations"]; e["kg"][fl] += r["kg"]
            yy = e["yr"].setdefault((y, fl), [0, 0, 0, 0]); yy[0] += r["declarations"]; yy[1] += r["fob"]; yy[2] += r.get("cif", 0); yy[3] += r["kg"]
            e["duty"] += r.get("duty_cop", 0); e["vat"] += r.get("vat_cop", 0)
            if r.get("address"): e["addr"] = r["address"]
            if r.get("city"): e["city"] = r["city"]
            if r.get("class"): e["cls"] = r["class"]
            if name and len(name) >= 3: e["n"] = name   # the newest name
            for c, v, d in r["ncm"]:
                x = e["ncm"].setdefault((fl, c), [0, d]); x[0] += v; e["ch"][c[:2]] += v
                if d and not x[1]: x[1] = d
            for key, src in (("ctry", "countries"), ("port", "ports"), ("par", "partners"), ("brk", "brokers"), ("car", "carriers"), ("mode", "modes"), ("reg", "regions")):
                for c, v in r.get(src, []):
                    e[key][(fl, c)] += v
            for m, h, c, v2, kg in r.get("energy", []):
                e["en"].append([f"{m[:4]}-{m[4:6]}", fl, f"{ET[energy_type(h)]} ({h})", c, f"{kg:,}", f"{v2:,}"]); e.setdefault("ecodes", collections_Counter())[h] += v2
            if len(e["ncm"]) > 400:   # keep the largest codes only, so a very diverse trader stays a reasonable size
                e["ncm"] = dict(sorted(e["ncm"].items(), key=lambda kv: -kv[1][0])[:200])
            for key in ("par", "ctry", "port", "brk", "car", "reg"):
                if len(e[key]) > 600:
                    e[key] = C(dict(e[key].most_common(300)))
    X = "https://www.dian.gov.co/dian/cifras/Paginas/Bases-Estadisticas-de-Comercio-Exterior-Importaciones-y-Exportaciones.aspx"
    n = 0
    for k, e in ents.items():
        if not e["tot"] and not e["decl"]:
            continue
        if len(e["n"]) < 3:   # older DIAN files give the tax ID only; no name was found in any later month
            e["n"] = f"NIT {e['doc']} (name not given in the customs files)"
        rid = "COCU" + hashlib.sha1(k.encode()).hexdigest()[:12]
        ms = sorted(e["months"])
        prods = sorted(e["ncm"].items(), key=lambda x: -x[1][0])
        doc = (("NIT " if str(e["dt"]) in ("", "31", "2", "NIT") or e["doc"][:1] in "89" else f"ID type {e['dt']}: ") + e["doc"]) if e["doc"] else ""
        yv = collections.Counter()
        for (y, fl), a in e["yr"].items():
            yv[y] += a[1]
        rec = {"id": rid, "n": e["n"], "t": doc, "e": "Company or organisation" if (len(e["doc"]) == 9 and e["doc"][:1] in "89") or bc.CO_WORDS.search(e["n"]) else "",
               "s": "; ".join(f"{fl} USD {v:,} FOB" for fl, v in sorted(e["tot"].items(), key=lambda x: -x[1])) + f" ({ms[0]} to {ms[-1]})",
               "k": ("Main: " + "; ".join(f"{HS.get(c[:2], c[:2])} ({c})" for (fl, c), (v, d) in prods[:3]))[:180], "a": ", ".join(x for x in (e["addr"], e["city"]) if x)[:200],
               "o": "; ".join(f"{nm} ({'supplier' if fl == 'Imports' else 'consignee'})" for (fl, nm), v in e["par"].most_common(12))[:900],
               "x": X, "src": "Colombia customs declarations (DIAN monthly statistics files)", "g": ",".join(c for c, _ in e["ch"].most_common(8) if c in HS), "v": sum(e["tot"].values()),
               "yv": ",".join(f"{y}:{v}" for y, v in sorted(yv.items(), reverse=True))}
        energy_fields(rec, [c for c, _ in e["ecodes"].most_common()] if e.get("ecodes") else [])
        sh.company("Colombia", rec); n += 1
        kv = [[f"{fl} (FOB, USD)", f"{v:,}"] for fl, v in e["tot"].items()] + [[f"{fl} (CIF, USD)", f"{v:,}"] for fl, v in e["cif"].items() if v] + [[f"{fl}: declarations", f"{v:,}"] for fl, v in e["decl"].items()]
        kv += [[f"{fl}: net weight (kg)", f"{v:,}"] for fl, v in e["kg"].items()] + [["Import duties paid (COP)", f"{e['duty']:,}"], ["Import VAT paid (COP)", f"{e['vat']:,}"], ["Importer class", e["cls"]],
               ["Address (latest declaration)", e["addr"]], ["City", e["city"]], ["Months covered", f"{len(ms)} months, {ms[0]} to {ms[-1]}"]]
        d = {"kv": [x for x in kv if x[1] and x[1] != "0"],
             "cuy": [[y, fl, f"{a[0]:,}", f"{a[1]:,}", f"{a[2]:,}" if a[2] else "", f"{a[3]:,}"] for (y, fl), a in sorted(e["yr"].items(), reverse=True)],
             "cup": [[fl, c, (d2 or "")[:70], HS.get(c[:2], ""), f"{v:,}"] for (fl, c), (v, d2) in prods[:50]],
             "cuc": [[fl, c, f"{v:,}"] for (fl, c), v in e["ctry"].most_common(30)]}
        if e["par"]: d["cus"] = [[("Supplier" if fl == "Imports" else "Consignee"), nm, f"{v:,}"] for (fl, nm), v in e["par"].most_common(40)]
        if e["port"]: d["cuo"] = [[fl, c, f"{v:,}"] for (fl, c), v in e["port"].most_common(15)]
        if e["brk"] or e["car"]: d["cub"] = [[fl, "Customs broker (declarant)", c, f"{v:,}"] for (fl, c), v in e["brk"].most_common(10)] + [[fl, "Carrier", c, f"{v:,}"] for (fl, c), v in e["car"].most_common(10)]
        if e["reg"]: d["cur"] = [[fl, c, f"{v:,}"] for (fl, c), v in e["reg"].most_common(10)]
        if e["en"]: d["en"] = sorted(e["en"], reverse=True)[:300]
        sh.detail("Colombia", rid, d)
        for (fl, nm), v in e["par"].most_common(25):
            sh.person("Colombia", {"n": nm, "r": ("Foreign supplier to" if fl == "Imports" else "Foreign consignee of") + f" (USD {v:,} FOB)", "co": e["n"], "t": doc, "x": X})
    return n


META = {"Brazil": {"ac": {"title": "Aircraft", "src": "ANAC Registro Aeronáutico Brasileiro (RAB) open data; owners' CPF numbers are not kept", "cols": RAB_COLS},
                   "cc": {"title": "Fuel storage and loading contracts approved by ANP", "src": "ANP: storage-space and loading contracts between distributors", "cols": ["Contract", "Role", "Counterparty", "Facility (municipality/state)", "Volume (m3)", "Approval act", "ANP process"]},
                   "gas": {"title": "Natural-gas facility authorisations", "src": "ANP: authorisations to build and operate natural-gas facilities", "cols": ["Authorisation", "Facility type", "Facility", "Section", "Capacity / length", "Act", "Granted"]}},
        "Mexico": {"nt": {"title": "Company notices published", "src": "PSM, Sistema Electrónico de Publicaciones de Sociedades Mercantiles (Secretaría de Economía); search the number at psm.economia.gob.mx to open the notice", "cols": ["Date", "Notice", "Type as published", "Publication number"]},
                   "ntx": {"title": "Notice texts collected so far", "src": "PSM notice documents; individuals' RFC numbers removed", "cols": ["Date", "Notice", "Text"]}},
        "Uruguay": {"sq": {"title": "Sanctions published", "src": "Uruguay open-data catalogue: Defensa del Consumidor sanctions 2017 on, and the URSEA register of sanctions", "cols": ["Date", "Authority", "Reason", "Sanction", "Amount"]},
                    "hs": {"title": "Shareholders or partners", "src": "BCU, Superintendencia de Servicios Financieros: register of the institution", "cols": ["Shareholder", "Stake"]},
                    "bd": {"title": "Board and statutory auditors", "src": "BCU register of the institution", "cols": ["Name", "Post", "Since"]},
                    "mg": {"title": "Management and responsible officers", "src": "BCU register of the institution", "cols": ["Name", "Post", "Since"]},
                    "ev": {"title": "Relevant events (including sanctions)", "src": "BCU register: hechos relevantes; the link opens the document on the BCU site", "cols": ["Date", "Summary", "Document"]},
                    "fl": {"title": "Periodic filings (financial statements and reports)", "src": "BCU register: información periódica; the link opens the filed document on the BCU site", "cols": ["Period", "Filing", "Product", "Document"]},
                    "en": {"title": "Fuel and energy products, month by month", "src": "Dirección Nacional de Aduanas daily DUA files: customs chapter 27 only, by month, product heading and country of origin (imports) or destination (exports). Net weight in kg; customs value in US dollars", "cols": ["Month", "Flow", "Product", "Country", "Net weight (kg)", "Customs value (USD)"]},
                    "cu": {"title": "Customs declarations by year", "src": "Dirección Nacional de Aduanas, daily DUA files published under Ley 19.438 art. 43. Values are customs values in US dollars; product names are the customs chapter, with the 8-digit NCM code", "cols": ["Year", "Flow", "Declarations", "Customs value (USD)", "Net weight (kg)", "Main products (value)", "Main countries of origin or destination (value)"]}},
        "Peru": {"pp": {"title": "Products traded", "src": "SUNAT weekly customs databases; the description is the trade description on one of the trader's declarations for that code", "cols": ["Flow", "Tariff code", "Description", "Category", "FOB (USD)"]},
                 "pc": {"title": "Countries of origin (imports) and destination (exports)", "src": "SUNAT weekly customs databases", "cols": ["Flow", "Country", "FOB (USD)"]},
                 "ps": {"title": "Foreign suppliers and consignees named on the declarations", "src": "SUNAT weekly customs databases (import 'ejemplar B' supplier field; export consignee field); SUNAT leaves many suppliers blank", "cols": ["Role", "Name", "FOB (USD)"]},
                 "pt": {"title": "Ports of loading or destination", "src": "SUNAT weekly customs databases; UN port codes", "cols": ["Flow", "Port", "FOB (USD)"]},
                 "en": {"title": "Fuel and energy products, month by month", "src": "SUNAT weekly customs databases: tariff chapter 27, by month, product heading and country", "cols": ["Month", "Flow", "Product", "Country", "Net weight (kg)", "FOB (USD)"]}},
        "Colombia": {"cuy": {"title": "Customs declarations by year", "src": "DIAN monthly customs statistics files (dian.gov.co/dian/cifras). FOB and CIF in US dollars", "cols": ["Year", "Flow", "Declarations", "FOB (USD)", "CIF (USD)", "Net weight (kg)"]},
                     "cup": {"title": "Products traded", "src": "DIAN monthly customs statistics files; the description is the goods description on one of the trader's declarations for that tariff code", "cols": ["Flow", "Tariff code", "Description", "Category", "FOB (USD)"]},
                     "cuc": {"title": "Countries of origin (imports) and final destination (exports)", "src": "DIAN monthly customs statistics files", "cols": ["Flow", "Country", "FOB (USD)"]},
                     "cus": {"title": "Foreign suppliers and consignees named on the declarations", "src": "DIAN monthly customs statistics files (imports: the exporter abroad and its country; exports: the consignee and its city)", "cols": ["Role", "Name", "FOB (USD)"]},
                     "cuo": {"title": "Customs offices", "src": "DIAN monthly customs statistics files", "cols": ["Flow", "Customs office", "FOB (USD)"]},
                     "cub": {"title": "Customs brokers and carriers", "src": "DIAN monthly customs statistics files: the declarant (customs agency) and the transport company", "cols": ["Flow", "Role", "Name", "FOB (USD)"]},
                     "cur": {"title": "Departments of destination (imports) or origin (exports)", "src": "DIAN monthly customs statistics files", "cols": ["Flow", "Department", "FOB (USD)"]},
                     "en": {"title": "Fuel and energy products, month by month", "src": "DIAN monthly customs statistics files: tariff chapter 27, by month, product heading and country", "cols": ["Month", "Flow", "Product", "Country", "Net weight (kg)", "FOB (USD)"]},
                     "fn": {"title": "Fines and penalties imposed by public bodies", "src": "SECOP I register of fines and sanctions on contractors (Colombia Compra Eficiente, via datos.gov.co). These are contract penalties by Colombian public bodies, not international sanctions", "cols": ["Final on", "Public body", "Amount (COP)", "Resolution", "Contract", "Municipality", "Process"]},
                     "mt": {"title": "Mining titles and areas", "src": "ANM RUCOM (authorised operators) and National Mining Register annotations, via datos.gov.co", "cols": ["File", "Role", "Minerals", "Municipalities", "Departments", "Modality", "Legal status", "Latest annotation", "Annotations"]},
                     "rc": {"title": "RUCOM certificates", "src": "ANM RUCOM: certified mineral traders, consumers and processing plants", "cols": ["Filing", "Type", "Minerals", "Status"]}}}


def main():
    out = pathlib.Path(sys.argv[1])
    inputs = dict(a.split("=", 1) for a in sys.argv[2:])
    sh, counts, errors = bc.Shards(), {}, []
    bc.DT_RAW = 4_000_000
    bc.DT_META.clear(); bc.DT_META.update(META)
    for label, key, fn in (("Brazil aircraft owners and operators (ANAC RAB)", "br_rab", brazil_rab), ("Colombia mining title holders and mineral traders (ANM RUCOM)", "co_rucom", colombia_rucom),
                           ("Brazil fuel distributors and gas facilities (ANP)", "br_anp", brazil_anp), ("Brazil road cargo transport companies (ANTT RNTRC)", "br_rntrc", brazil_rntrc),
                           ("Mexico companies with published notices (PSM)", "mx_psm", mexico_psm),
                           ("Colombia contractors fined or penalised by public bodies (SECOP)", "co_fines", colombia_fines),
                           ("Uruguay importers and exporters (customs declarations)", "uy_dua", uruguay_customs),
                           ("Uruguay financial institutions, issuers and state companies (BCU registers)", "uy_bcu", uruguay_bcu),
                           ("Uruguay sanctioned companies, industrial directory and politically exposed persons", "uy_open", uruguay_open),
                           ("Uruguay companies registered through Empresa en el Día and broadcasting licence holders", "uy_emp", uruguay_empresas),
                           ("Peru importers and exporters (customs declarations)", "pe_aduanas", peru_customs),
                           ("Colombia importers and exporters (customs declarations)", "co_dian", colombia_customs)):
        if key not in inputs:
            continue
        try:
            counts[label] = fn(sh, inputs[key])
        except Exception as e:
            errors.append(f"{label}: {e!r}"[:300])
    shards = bc.write(sh, out)
    for x in shards:  # these files sit in the company apps beside the company registers: their own names and set
        (out / "z" / x["zip"]).rename(out / "z" / ("tr_" + x["zip"]))
        x["zip"], x["set"] = "tr_" + x["zip"], "trade"
    man = {"counts": counts, "errors": errors, "shards": shards}
    (out / "trade.json").write_text(json.dumps(man, ensure_ascii=False))
    print(json.dumps({"counts": counts, "errors": errors, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
