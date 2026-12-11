"""Build the regional records app's data (run in GitHub Actions, where the original files are reachable).

Usage: python3 build_app.py <out_dir>
Writes docs.json (small, always loaded), p/<source>/<YYYY-MM>.json month files ({"docs": [...], "passages": [...]}),
and manifest.json listing months and their files. Only records from 2023 onwards.
"""
import urllib.parse
import csv
import html
import datetime as dt
import gzip
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys
import zipfile

from common import DATA

SINCE = "2023-01-01"
REPO = "https://github.com/argtool27/public-records"
csv.field_size_limit(10**8)
PASSAGE = 1400


def split(text):
    paras = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    out, cur = [], ""
    for p in paras:
        while len(p) > PASSAGE * 2:
            cut = p.rfind(". ", PASSAGE, PASSAGE * 2)
            cut = cut + 1 if cut > 0 else PASSAGE * 2
            if cur:
                out.append(cur)
                cur = ""
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if len(cur) + len(p) + 1 <= PASSAGE:
            cur = f"{cur}\n{p}" if cur else p
        else:
            if cur:
                out.append(cur)
            cur = p
    if cur:
        out.append(cur)
    return out


class Out:
    def __init__(self):
        self.months = {}   # (src_key, month) -> {"docs": [], "passages": []}
        self.always = {"docs": [], "passages": []}
        self.n = 0
        self.ids = set()

    def add(self, key, doc, text, always=False, since=None):
        if not doc.get("date") or doc["date"] < (since or SINCE):
            if not always:
                return
        self.n += 1
        prefix = {"cl_lobby": "CL", "br_agendas": "BA", "br_camara": "BC", "co_secop": "CO", "mx_dof": "MX", "gy_petro": "GY", "ve_armando": "VA", "gt_cicig": "GT", "br_lavajato": "LJ", "br_cgu_pj": "PJ", "br_americanas": "AM", "br_master": "BM", "br_stj": "SJ", "co_cc": "CC", "co_registers": "CR", "ar_saij": "AR", "br_tcu": "TU", "bz_courts": "BZ", "cl_tdlc": "TD", "uy_casacion": "UY", "pe_oece": "OE", "gt_cc": "GC", "ky_courts": "KY", "us_courts": "US", "jm_supreme": "JM", "pr_tspr": "PR", "sv_corrupcion": "SV", "us_doj": "DJ", "sr_courts": "SR", "lk_catalog": "LK", "br_lj_mpf": "LM"}.get(key, key[:2].upper())
        h = hashlib.sha1("|".join([key, doc.get("date", ""), doc.get("title", ""), doc.get("url", ""), (text or "")[:300]]).encode("utf-8")).hexdigest()
        doc["id"] = f"{prefix}{int(h[:12], 16) % 10**11}"  # stable across builds, so citations and files never get mixed up
        while doc["id"] in self.ids:
            doc["id"] += "1"
        self.ids.add(doc["id"])
        ps = split(text) or [doc.get("title", "")]
        doc["passages"] = doc["total_passages"] = len(ps)
        b = self.always if always else self.months.setdefault((key, doc["date"][:7]), {"docs": [], "passages": []})
        if not always:
            doc["file"] = f"p/{key}/{doc['date'][:7]}.json"
        b["docs"].append(doc)
        b["passages"].extend({"d": doc["id"], "i": i, "t": t} for i, t in enumerate(ps))


def release_assets(tag):
    r = subprocess.run(["gh", "release", "view", tag, "--json", "assets"], capture_output=True, text=True)
    return json.loads(r.stdout or "{}").get("assets", [])


def fetch(url, path):
    subprocess.run(["curl", "-sSL", "--retry", "3", "-o", str(path), url], check=True)
    return path


def latest(tag, contains):
    c = [a for a in release_assets(tag) if contains in a["name"]]
    return sorted(c, key=lambda a: a["name"])[-1] if c else None


def utf16_rows(path):
    raw = open(path, "rb").read(4)
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    with open(path, encoding=enc, newline="", errors="replace") as fh:
        yield from csv.DictReader(fh)


def mx_dof(o):
    for f in sorted((DATA / "mx_dof" / "notes").glob("*/*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                r = json.loads(line)
                o.add("mx_dof", {"src": "Mexico: official gazette (DOF)", "org": "Mexico", "kind": "Gazette notice", "date": r["date"],
                                 "title": r["title"][:220], "url": r["url"], "archive": f"{REPO}/blob/main/data/mx_dof/notes/{r['date'][:4]}/{r['date']}.jsonl.gz",
                                 "lead": re.sub(r"\s+", " ", r["text"][:400])[:220]}, r["text"])


def cl_infolobby(o, tmp):
    files = {}
    for name in ["audiencias.csv", "datosAudiencia.csv", "asistenciasPasivos.csv", "asistenciasActivos.csv", "otrosAsistentes.csv", "viajes.csv", "donativos.csv"]:
        a = latest("cl_infolobby-files", "_" + name)
        if a:
            files[name] = fetch(a["url"], tmp / name)
    if "audiencias.csv" not in files:
        return
    aud = {}
    for r in utf16_rows(files["audiencias.csv"]):
        d = (r.get("fechaEvento") or "")[:10]
        if d >= SINCE:
            aud[r["CodigoURI"]] = {"date": d, "org": r.get("organismo", ""), "uri": r.get("uriAudiencia", "")}
    for r in utf16_rows(files.get("datosAudiencia.csv", "/dev/null")) if "datosAudiencia.csv" in files else []:
        a = aud.get(r.get("CodigoURI"))
        if a:
            a["materia"], a["desc"], a["obs"] = r.get("materia", ""), r.get("descripcion", ""), r.get("observaciones", "")
    for key, name, fields in [("pas", "asistenciasPasivos.csv", ("pasivo", "cargo")), ("act", "asistenciasActivos.csv", ("activo", "empresaLobby", "representado", "giroRepresentado")), ("otr", "otrosAsistentes.csv", ("asistente",))]:
        if name not in files:
            continue
        for r in utf16_rows(files[name]):
            a = aud.get(r.get("codigoAudiencia"))
            if a:
                a.setdefault(key, []).append(" / ".join(r.get(f, "") for f in fields if r.get(f)))
    for code, a in aud.items():
        reps = sorted({x.split(" / ")[2] for x in a.get("act", []) if len(x.split(" / ")) > 2} - {""})
        title = f"{a['org']}: {('meeting with ' + ', '.join(reps[:3])) if reps else 'lobbying meeting'}"
        text = (f"Lobbying meeting (Chile, InfoLobby) on {a['date']} at {a['org']}.\nOfficials: {'; '.join(a.get('pas', [])) or 'not listed'}\n"
                f"Lobbyists and interest representatives (name / firm / represented / sector): {'; '.join(a.get('act', [])) or 'not listed'}\n"
                f"Other attendees: {'; '.join(a.get('otr', [])) or 'none'}\nSubject: {a.get('materia', '')}\nDescription: {a.get('desc', '')}\n{a.get('obs', '')}")
        o.add("cl_lobby", {"src": "Chile: lobbying meetings (InfoLobby)", "org": "Chile", "kind": "Lobbying meeting", "date": a["date"], "title": title[:220],
                           "url": a.get("uri") or "https://www.infolobby.cl/", "archive": f"{REPO}/releases/tag/cl_infolobby-files", "lead": (a.get("materia", "") + " — " + a.get("desc", ""))[:220]}, text)
    for name, kind, dfield in [("viajes.csv", "Official trip", "fechaInicio"), ("donativos.csv", "Gift to an official", "fechaDonativo")]:
        if name not in files:
            continue
        for r in utf16_rows(files[name]):
            d = (r.get(dfield) or "")[:10]
            if d < SINCE:
                continue
            text = "\n".join(f"{k}: {v}" for k, v in r.items() if k and v)
            o.add("cl_lobby", {"src": "Chile: lobbying meetings (InfoLobby)", "org": "Chile", "kind": kind, "date": d,
                               "title": f"{kind}: {r.get('pasivo', '')}, {r.get('organismo', '')}"[:220], "url": "https://www.infolobby.cl/",
                               "archive": f"{REPO}/releases/tag/cl_infolobby-files", "lead": (r.get("descripcion") or r.get("destino") or "")[:220]}, text)


def br_eagendas(o, tmp):
    a = latest("br_eagendas-files", "dados_e-agendas")
    if not a:
        return
    z = zipfile.ZipFile(fetch(a["url"], tmp / "eagendas.zip"))
    for n in z.namelist():
        if not n.endswith(".csv") or n[:7] < SINCE[:7]:
            continue
        with z.open(n) as fh:
            for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace")):
                parts = r.get("Participantes", "") or ""
                if "||" not in parts and not re.search(r"(?i)representantes? de|particular", parts):
                    continue  # keep only appointments with people from outside government
                ds = r.get("Data de início", "")
                try:
                    d = dt.datetime.strptime(ds, "%d-%m-%Y").date().isoformat()
                except ValueError:
                    continue
                text = "\n".join(f"{k}: {v}" for k, v in r.items() if k and v and v != "ND")
                o.add("br_agendas", {"src": "Brazil: officials' diaries (e-Agendas)", "org": "Brazil", "kind": r.get("Tipo de registro", "Appointment"), "date": d,
                                     "title": f"{r.get('Nome', '')} ({r.get('Cargo/Função', '')}, {r.get('Órgão/Entidade', '')}): {r.get('Assunto do Compromisso', '')}"[:220],
                                     "url": "https://eagendas.cgu.gov.br/", "archive": f"{REPO}/releases/tag/br_eagendas-files", "lead": parts[:220]}, text)


def br_congress(o):
    for f in sorted((DATA / "br_congress").glob("*/*_camara_eventos.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for e in json.load(fh):
                d = (e.get("dataHoraInicio") or "")[:10]
                orgs = ", ".join(x.get("sigla", "") + " " + x.get("nome", "") for x in e.get("orgaos", []))
                text = f"{e.get('descricaoTipo', '')}: {e.get('descricao', '')}\nCommittees: {orgs}\nStatus: {e.get('situacao', '')}\nWhen: {e.get('dataHoraInicio', '')}"
                o.add("br_camara", {"src": "Brazil: Chamber of Deputies hearings", "org": "Brazil", "kind": e.get("descricaoTipo", "Event"), "date": d,
                                    "title": f"{e.get('descricaoTipo', '')}: {e.get('descricao', '')}"[:220], "url": f"https://www.camara.leg.br/evento-legislativo/{e.get('id')}",
                                    "archive": f"{REPO}/tree/main/data/br_congress", "lead": orgs[:220]}, text)


OCR_BUDGET = [360.0]  # seconds of new OCR per build; the rest wait for later builds (results are cached between builds)


def ocr_pdf(path, pages=12):
    """Text from a scanned PDF (no text layer): first pages only, with Tesseract if it is installed. Cached by file hash."""
    import shutil
    import time as _t
    cache = pathlib.Path("/tmp/ocrcache")
    cache.mkdir(exist_ok=True)
    key = cache / (hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()[:24] + ".txt")
    if key.exists():
        return key.read_text()
    if OCR_BUDGET[0] <= 0:
        return ""
    started = _t.time()
    try:
        return _ocr(path, pages, key)
    finally:
        OCR_BUDGET[0] -= _t.time() - started


def _ocr(path, pages, key):
    import shutil
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return ""
    out = []
    d = pathlib.Path(str(path) + "_ocr")
    d.mkdir(exist_ok=True)
    subprocess.run(["pdftoppm", "-r", "150", "-l", str(pages), "-png", str(path), str(d / "p")], capture_output=True, timeout=300)
    for img in sorted(d.glob("p*.png")):
        r = subprocess.run(["tesseract", str(img), "-", "-l", "eng"], capture_output=True, text=True, timeout=300)
        out.append(r.stdout)
        img.unlink()
    text = "\n\n".join(out)
    key.write_text(text)
    return text


def lead_from(text, title):
    """A short description from the document itself: the sentence naming the parties if there is one, else its opening."""
    flat = re.sub(r"\s+", " ", text or "").strip()
    if not flat or flat == title:
        return ""
    m = re.search(r"[^.]{0,200}\b(?:between|entered into|is made|by and among|granted to|issued to)\b[^.]{20,300}\.?", flat, re.I)
    lead = (m.group(0) if m else flat[:400]).strip(" .;,:")
    return (lead[:397] + "…") if len(lead) > 400 else lead


def gy_petroleum(o, tmp):
    man = DATA / "gy_petroleum" / "manifest.json"
    if not man.exists():
        return
    try:
        import pypdf
    except ImportError:
        pypdf = None
    assets = {a["name"]: a["url"] for a in release_assets("gy_petroleum-documents")}
    for k, d in json.loads(man.read_text()).get("documents", {}).items():
        title = html.unescape(d.get("title") or d.get("asset", "")).strip()
        text = title
        url = assets.get(d.get("asset", ""))
        note = ""
        if url and d.get("asset", "").lower().endswith(".pdf") and d.get("bytes", 0) < 40_000_000:
            try:
                p = fetch(url, tmp / "gy.pdf")
                got = ""
                if pypdf:
                    got = "\n\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(str(p)).pages)[:600000]
                if len(re.sub(r"\s+", "", got)) < 300:  # a scan: read the first pages with OCR
                    got = ocr_pdf(p) or got
                    note = " (text read from a scan of the first pages)" if got else " (scanned document: open the original)"
                text = got or text
            except Exception:
                pass
        lead = lead_from(text, title) or f"{title}: document published by Guyana's Ministry of Natural Resources{note}."
        o.add("gy_petro", {"src": "Guyana: petroleum agreements and licences", "org": "Guyana", "kind": "Ministry document", "date": (d.get("date") or "")[:10],
                           "title": title, "url": d.get("page") or d.get("url"), "archive": url or "", "lead": lead}, text, always=True)


def br_lavajato(o, tmp):
    """Brazil, Lava Jato and anti-corruption: CGU leniency agreements (signed agreements and annexes, full text) and the CGU
    register of corporate liability proceedings (PAR) under the Anti-Corruption Law."""
    try:
        import pypdf
    except ImportError:
        pypdf = None
    man = DATA / "br_leniencia" / "manifest.json"
    if man.exists():
        assets = {a["name"]: a["url"] for a in release_assets("br_leniencia-files")}
        for page, d in json.loads(man.read_text()).get("files", {}).items():
            v = (d.get("versions") or [{}])[-1]
            url = assets.get(v.get("asset", ""))
            name = urllib.parse.unquote(page.rsplit("/", 1)[-1])[:-4]
            title = re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name))).strip()
            text, note = title, ""
            if url and v.get("bytes", 0) < 40_000_000:
                try:
                    p = fetch(url, tmp / "lj.pdf")
                    got = "\n\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(str(p)).pages)[:600000] if pypdf else ""
                    if len(re.sub(r"\s+", "", got)) < 300:
                        got = ocr_pdf(p) or got
                        note = " (text read from a scan of the first pages)" if got else " (scanned document: open the original)"
                    text = got or text
                except Exception:
                    pass
            lead = lead_from(text, title) or f"{title}: leniency agreement document published by Brazil's Controladoria-Geral da União{note}."
            o.add("br_lavajato", {"src": "Brazil: Lava Jato and leniency agreements (CGU)", "org": "Brazil", "kind": "Leniency agreement", "date": (v.get("fetched") or "")[:10],
                                  "title": "Leniency agreement: " + title, "url": page, "archive": url or "", "lead": lead}, text, always=True)
    a = latest("br_cgu_pj-files", "CGUPJ")
    if a:
        p = fetch(a["url"], tmp / "cgupj.csv")
        procs = {}
        with open(p, encoding="latin-1", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                k = r.get("Numero Processo", "").strip()
                if not k:
                    continue
                e = procs.setdefault(k, {"r": r, "subj": []})
                if r.get("Assunto") and r["Assunto"] not in e["subj"]:
                    e["subj"].append(r["Assunto"].strip())
        for k, e in procs.items():
            r = e["r"]
            d0 = (r.get("Data de instauracao") or "")[:10].replace("/", "-")
            ph = (r.get("Fase atual") or "").strip()
            title = f"Corporate liability case {k}: {r.get('Entidade', '').strip()} ({ph})"
            body = "; ".join(f"{c}: {r.get(c, '').strip()}" for c in ("Tipo do processo", "Pasta", "Entidade", "Estado", "Cidade", "Fase atual", "Data da fase atual",
                                                                          "Investigados", "Quantidade de sancoes que impedem contratacao", "Outras", "Multas") if (r.get(c) or "").strip())
            text = f"{title}. Subjects: {'; '.join(e['subj'])}. {body}"
            o.add("br_cgu_pj", {"src": "Brazil: corporate liability cases under the Anti-Corruption Law (CGU)", "org": "Brazil", "kind": "Corporate liability case (PAR)",
                                "date": d0, "title": title, "url": "https://portaldatransparencia.gov.br/download-de-dados/cgu-pj", "archive": a["url"],
                                "lead": f"Opened {d0} at {r.get('Entidade', '').strip()}; phase: {ph}. Subjects: {'; '.join(e['subj'])[:300]}."}, text, always=True)


def br_cases(o, tmp):
    """Brazil: official documents on the Americanas accounting fraud and the Banco Master liquidation (central bank acts,
    Chamber of Deputies requests, reports and committee meetings, CVM notices and decisions), each with its text."""
    a = latest("br_cases-files", "br_cases_documents")
    if not a:
        return
    import gzip
    p = fetch(a["url"], tmp / "br_cases.jsonl.gz")
    for line in gzip.open(p, "rt", encoding="utf-8"):
        r = json.loads(line)
        key, src = {"Americanas": ("br_americanas", "Brazil: Americanas case (CVM, Congress inquiry)"),
                    "Lava Jato": ("br_lj_mpf", "Brazil: Lava Jato prosecutors' releases, charges and agreements (MPF)")}.get(
            r["case"], ("br_master", "Brazil: Banco Master case (central bank, Congress, CVM)"))
        body = r.get("text") or r["title"]
        # every field the collector kept, at the top of the text, so it is searchable and shown with the record
        head = "\n".join(f"{k}: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}" for k, v in r.items() if k not in ("text",) and v not in (None, "", [], {}))
        text = f"{head}\n\n{body}"
        lead = lead_from(body, r["title"]) or r["title"]
        o.add(key, {"src": src, "org": "Brazil", "agency": r["source"], "kind": r.get("kind") or "Document", "date": r.get("date") or "", "title": r["title"][:300],
                    "url": r["url"], "archive": r.get("file") or "", "lead": f"{r['source']}: {lead}"[:420], **({"status": r["status"]} if r.get("status") else {})}, text[:600000], always=True)


COURTS = {  # source id -> (app key, label, kept whole (all years) or by month from 2023)
    "br_stj": ("br_stj", "Brazil: Superior Court of Justice (STJ) judgments", False),
    "co_cc": ("co_cc", "Colombia: Constitutional Court judgments", False),
    "co_registers": ("co_registers", "Colombia: Council of State, JEP and other court registers", False),
    "ar_saij": ("ar_saij", "Argentina: court rulings (SAIJ, incl. the Supreme Court)", False),
    "br_tcu": ("br_tcu", "Brazil: Federal Audit Court (TCU) rulings on major cases", False),
    "cl_tdlc": ("cl_tdlc", "Chile: competition tribunal (TDLC) judgments and resolutions", False),
    "pe_oece": ("pe_oece", "Peru: procurement tribunal (OECE) resolutions", False),
    "uy_casacion": ("uy_casacion", "Uruguay: Supreme Court cassation judgments", False),
    "bz_courts": ("bz_courts", "Belize: Senior Courts judgments", False),
    "gt_cc": ("gt_cc", "Guatemala: Constitutional Court documents", False),
    "ky_courts": ("ky_courts", "Cayman Islands: court judgments and notices", False),
    "jm_supreme": ("jm_supreme", "Jamaica: Supreme Court judgments", False),
    "pr_tspr": ("pr_tspr", "Puerto Rico: Supreme Court opinions", False),
    "us_doj": ("us_doj", "United States: Justice Department corruption cases tied to Latin America (releases and plea agreements)", True),
    "sv_corrupcion": ("sv_corrupcion", "El Salvador: judgments on corruption offences", True),
    "us_courts": ("us_courts", "United States: federal court cases on Latin American companies and people (CourtListener)", True),
}


# per source in the app's search: (from date, text characters, field characters). The archive file keeps everything.
APP_LIMITS = {"co_registers": ("2022-01-01", 0, 2500), "br_tcu": ("2014-01-01", 0, 3000), "br_stj": ("2025-01-01", 0, 1500), "co_cc": (SINCE, 8000, 2000), "ar_saij": (SINCE, 4000, 2500)}


def field_lines(d, cap=6000):
    out = []
    for k, v in (d or {}).items():
        if v in (None, "", [], {}):
            continue
        out.append(f"{k}: {v if isinstance(v, (str, int, float)) else json.dumps(v, ensure_ascii=False)}")
    return "\n".join(out)[:cap]


def courts(o, tmp):
    """Court records collected by courts.py (one release file per source): judgments and case summaries, with links to the
    official page or PDF and to the archived original."""
    have = {a["name"]: a["url"] for a in release_assets("courts-files")}
    for sid, (key, label, whole) in COURTS.items():
        url = have.get(f"{sid}.jsonl.gz")
        if not url:
            continue
        p = fetch(url, tmp / f"courts_{sid}.jsonl.gz")
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                since, cap, fcap = APP_LIMITS.get(sid, (SINCE, 15000, 6000))
                if not whole and (r.get("date") or "") < since and "Loss-of-office" not in (r.get("kind") or ""):
                    continue  # older judgments stay in the archive file (the app's storage is finite)
                head = "\n".join(x for x in [r.get("title", ""), f"Court: {r.get('court', '')}" + (f", {r['chamber']}" if r.get("chamber") else ""),
                                             f"Case: {r['case']}" if r.get("case") else "", f"Judge / rapporteur: {r['judge']}" if r.get("judge") else "",
                                             f"Date: {r.get('date', '')}", r.get("summary", "")] if x)
                text = head + "\n\n" + (r.get("text") or "")[:cap] + "\n\nFields published by the source:\n" + field_lines(r.get("fields"), fcap)
                lead = (r.get("summary") or r.get("title") or "")[:400]
                doc = {"src": label, "org": r.get("country", ""), "kind": r.get("kind", "Judgment"), "date": r.get("date", ""), "title": (r.get("title") or "")[:300],
                       "url": r.get("url") or r.get("pdf") or "", "archive": r.get("archive", ""), "lead": lead, "court": r.get("court", "")}
                for k in ("case", "judge", "pdf", "note"):
                    if r.get(k):
                        doc[k] = r[k]
                o.add(key, doc, text, always=whole, since=since)


def doc_library(o, tmp, sid, key, label, country, kind, publisher):
    """A document library collected by wp_documents.py (PDFs in a release), with each PDF's text."""
    man = DATA / sid / "manifest.json"
    if not man.exists():
        return
    try:
        import pypdf
    except ImportError:
        pypdf = None
    assets = {a["name"]: a["url"] for a in release_assets(f"{sid}-documents")}
    for k, d in json.loads(man.read_text()).get("documents", {}).items():
        title = html.unescape(d.get("title") or d.get("asset", "")).strip()
        url, text, note = assets.get(d.get("asset", "")), title, ""
        if url and d.get("asset", "").lower().endswith(".pdf") and d.get("bytes", 0) < 40_000_000:
            try:
                p = fetch(url, tmp / f"{sid}.pdf")
                got = "\n\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(str(p)).pages)[:300000] if pypdf else ""
                if len(re.sub(r"\s+", "", got)) < 300:
                    got = ocr_pdf(p) or got
                    note = " (text read from a scan of the first pages)" if got else " (scanned document: open the original)"
                text = got or text
            except Exception:
                pass
        lead = lead_from(text, title) or f"{title}: published by {publisher}{note}."
        o.add(key, {"src": label, "org": country, "kind": kind, "date": (d.get("date") or "")[:10], "title": title, "url": d.get("page") or d.get("url"),
                    "archive": url or "", "lead": lead, "pdf": d.get("url", "")}, text, always=True)


def leak_catalogue(o):
    """Catalogue of hacked and leaked datasets bearing on the region: descriptions only, never the data itself."""
    path = DATA / "leak_catalogue.json"
    if not path.exists():
        return
    cat = json.loads(path.read_text(encoding="utf-8"))
    for e in cat["entries"]:
        text = "\n".join(f"{k.replace('_', ' ').capitalize()}: {', '.join(v) if isinstance(v, list) else v}" for k, v in e.items() if k != "id" and v)
        o.add("lk_catalog", {"src": "Leaks: catalogue of hacked and leaked datasets (descriptions only)", "org": "Leaks (catalogue)", "kind": e.get("type", "Leak"),
                             "date": (re.findall(r"\d{4}", e.get("year", "")) or [""])[0] + "-01-01" if re.findall(r"\d{4}", e.get("year", "")) else "",
                             "title": e["name"], "url": (e.get("reporting") or [""])[0], "lead": e.get("contents", "")[:400]},
              cat["about"] + "\n\n" + text, always=True)


def co_secop(o, tmp):
    man = DATA / "co_secop2_contracts" / "manifest.json"
    if not man.exists():
        return
    assets = {a["name"]: a["url"] for a in release_assets("co_secop2_contracts-2026") + release_assets("co_secop2_contracts-2025") + release_assets("co_secop2_contracts-2024") + release_assets("co_secop2_contracts-2023")}
    for month, m in json.loads(man.read_text()).get("months", {}).items():
        url = assets.get(m.get("asset", ""))
        if not url:
            continue
        p = fetch(url, tmp / "co.csv.gz")
        with gzip.open(p, "rt", encoding="utf-8", errors="replace") as fh:
            for r in csv.DictReader(fh):
                try:
                    val = float(r.get("valor_del_contrato") or 0)
                except ValueError:
                    val = 0
                if val < 2_000_000_000:  # contracts of 2 billion pesos (about USD 500,000) or more
                    continue
                d = (r.get("fecha_de_firma") or "")[:10]
                text = "\n".join(f"{k}: {v}" for k, v in r.items() if k and v and len(v) < 2000)
                o.add("co_secop", {"src": "Colombia: large public contracts (SECOP II)", "org": "Colombia", "kind": "Public contract", "date": d,
                                   "title": f"{r.get('nombre_entidad', '')} → {r.get('proveedor_adjudicado', '')}: COP {val:,.0f}"[:220],
                                   "url": (r.get("urlproceso") or "").replace('{"url": "', "").rstrip('"}') or "https://www.colombiacompra.gov.co/",
                                   "archive": f"{REPO}/releases", "lead": (r.get("descripcion_del_proceso") or r.get("objeto_del_contrato") or "")[:220]}, text)


def gt_cicig(o):
    """Guatemala: CICIG (2007-2019) case pages, press releases and reports, in full text: who was charged in each case,
    with which companies and institutions. CICIG's own words; outcomes may have changed since (check the courts)."""
    path = DATA / "gt_cicig" / "posts.jsonl.gz"
    if not path.exists():
        return
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if not (r.get("text") or "").strip() or len(r["text"]) < 200:
                continue
            kind = "Case" if "/casos/" in r.get("link", "") or "caso" in (r.get("title") or "").lower() else ("Press release" if "comunicado" in r.get("link", "") else "Page")
            doc = {"src": "Guatemala: CICIG cases and press releases", "org": "Guatemala", "kind": kind, "date": r.get("date", ""),
                   "title": r.get("title") or r.get("link"), "url": r.get("link"), "lead": r["text"][:400]}
            o.add("gt_cicig", doc, r["title"] + "\n\n" + r["text"], always=True)


def ve_armando(o):
    """Armando.info (Venezuela): an index of its investigations and its profiles of people, searchable by person,
    company and subject; the articles themselves are on the publisher's site."""
    path = DATA / "ve_armando" / "posts.jsonl.gz"
    if not path.exists():
        return
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            t = r.get("terms") or {}
            names = sorted({x for k, v in t.items() for x in v if k not in ("category",)})
            subj = ", ".join(t.get("category", []))
            text = "\n".join(x for x in [r["title"], r.get("excerpt", ""), ("Named and tagged: " + "; ".join(names)) if names else "", ("Sections: " + subj) if subj else ""] if x)
            doc = {"src": "Venezuela: Armando.info investigations", "org": "Venezuela", "kind": "Investigation" if r["kind"] == "article" else "Profile of a person or company",
                   "date": r.get("date", ""), "title": r["title"], "url": r.get("url"), "lead": r.get("excerpt", "")[:400]}
            o.add("ve_armando", doc, text, always=True)  # small index: kept whole, all years


TERRITORIES = ("British Virgin Islands", "Virgin Islands", "Anguilla", "Antigua and Barbuda", "Commonwealth of Dominica", "Dominica", "Grenada",
               "Montserrat", "Saint Christopher and Nevis", "St Christopher and Nevis", "St. Kitts and Nevis", "Saint Lucia", "St Lucia",
               "Saint Vincent and the Grenadines", "St Vincent and the Grenadines")


def cb_ecsc(o):
    """Eastern Caribbean Supreme Court judgments (BVI incl. the Commercial Court, Anguilla, Antigua, Dominica, Grenada,
    Montserrat, St Kitts and Nevis, St Lucia, St Vincent): title, claim number, judge, date, court, territory."""
    path = DATA / "ecsc" / "judgments.jsonl.gz"
    if not path.exists():
        return
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            terms = [t for t in r.get("terms", []) if t and not t.isdigit() and t not in ("Years", "Judgments")]
            terr = next((t for t in terms if any(t.lower().startswith(x.lower()[:8]) for x in TERRITORIES)), "") or r.get("territory", "")
            court = next((t for t in terms if "Court" in t or "Judgments" in t), "")
            text = "\n".join(x for x in [r["title"], r.get("excerpt", ""), ("Territory: " + terr) if terr else "", ("Court: " + court) if court else "",
                                         ("Tags: " + ", ".join(terms)) if terms else "", ("Judgment PDF: " + " ".join(r["pdfs"])) if r.get("pdfs") else "",
                                         r.get("text", "")] if x)
            doc = {"src": "Caribbean: Eastern Caribbean Supreme Court judgments", "org": terr or "Eastern Caribbean", "kind": court or "Judgment",
                   "date": r.get("date", ""), "title": r["title"], "url": (r.get("pdfs") or [None])[0] or r.get("url"), "lead": (r.get("excerpt") or "")[:400]}
            o.add("cb_ecsc", doc, text)


def main():
    out = pathlib.Path(sys.argv[1])
    tmp = pathlib.Path("/tmp/buildsrc")
    tmp.mkdir(parents=True, exist_ok=True)
    o = Out()
    errors = []
    for fn in [lambda: mx_dof(o), lambda: cl_infolobby(o, tmp), lambda: br_eagendas(o, tmp), lambda: br_congress(o), lambda: gy_petroleum(o, tmp), lambda: co_secop(o, tmp), lambda: ve_armando(o), lambda: gt_cicig(o), lambda: cb_ecsc(o), lambda: br_lavajato(o, tmp), lambda: br_cases(o, tmp), lambda: courts(o, tmp),
               lambda: doc_library(o, tmp, "sr_rechtspraak", "sr_courts", "Suriname: court rulings (Judiciary of Suriname)", "Suriname", "Court ruling or notice", "the Judiciary of Suriname"), lambda: leak_catalogue(o)]:
        try:
            fn()
        except Exception as e:
            errors.append(repr(e)[:300])
    (out / "p").mkdir(parents=True, exist_ok=True)
    months = {}
    import hashlib
    import zipfile as zf
    for (key, m), b in o.months.items():
        f = out / "p" / key / f"{m}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(b, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        f.write_bytes(raw)
        z = out / "z" / f"{key}__{m}.zip"
        z.parent.mkdir(parents=True, exist_ok=True)
        with zf.ZipFile(z, "w", compression=zf.ZIP_DEFLATED, compresslevel=9) as zh:
            zh.writestr(f"{key}__{m}.json", raw)
        e = months.setdefault(m, {"month": m, "files": [], "parts": [], "bytes": 0, "docs": 0})
        e["files"].append(f"p/{key}/{m}.json")
        e["parts"].append({"zip": z.name, "sha": hashlib.sha256(raw).hexdigest()[:16], "bytes": z.stat().st_size})
        e["bytes"] += z.stat().st_size
        e["docs"] += len(b["docs"])
    (out / "always.json").write_text(json.dumps({"docs": [], "passages": o.always["passages"]}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "docs.json").write_text(json.dumps(o.always["docs"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    by_src, newest = {}, {}
    today = dt.date.today().isoformat()
    for b in list(o.months.values()) + [o.always]:
        for d in b["docs"]:
            by_src[d["src"]] = by_src.get(d["src"], 0) + 1
            if (d.get("date") or "") > newest.get(d["src"], "") and d["date"] <= today:
                newest[d["src"]] = d["date"]
    dates = [m for m in months]
    man = {"built_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"), "documents": o.n,
           "by_source": by_src, "newest_by_source": newest, "always": ["always.json"], "months": sorted(months.values(), key=lambda e: e["month"], reverse=True),
           "oldest": (min(dates) + "-01") if dates else "", "newest": dt.date.today().isoformat(), "errors": errors}
    (out / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in man.items() if k != "months"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
