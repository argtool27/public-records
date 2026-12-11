"""Court records: judgments and case summaries from official open sources, with the original files where public.

Usage: python3 courts.py <source_id>

  br_stj     Brazil, Superior Tribunal de Justiça: every "espelho de acórdão" (the court's own structured summary of a
             judgment: class, case number, rapporteur, chamber, dates, headnote, decision, statutes and precedents cited)
             from the STJ open-data portal, monthly files per chamber since 2023. Raw monthly files kept as published.
  co_cc      Colombia, Corte Constitucional: the court's register of every judgment (since 1992), and for judgments
             from 2023 on the judgment's full text from the court's relatoria (original page kept).
  co_registers Colombia: other court registers on datos.gov.co (Council of State loss of office, JEP, police cases).
  ar_saij    Argentina, SAIJ (Ministry of Justice legal information system): court rulings (fallos) and rulings'
             summaries of federal and provincial courts incl. the Supreme Court (CSJN), newest first, back to 2023.
  br_tcu     Brazil, Tribunal de Contas da União: audit-court rulings (acórdãos) naming the large corruption and
             corporate cases (Lava Jato companies, Petrobras works, Americanas, Banco Master, INSS and others).
  bz_courts  Belize, Judiciary: judgments and rulings (PDFs) of the Senior Courts, from the judiciary's own site.
  gt_cc      Guatemala, Corte de Constitucionalidad: documents published on its site (PDFs).
  cl_tdlc    Chile, competition tribunal (TDLC): judgments, resolutions and settlements (PDFs).
  pe_oece    Peru, procurement tribunal (OECE/OSCE): sanction and appeal resolutions (PDFs).
  uy_casacion Uruguay, Supreme Court: cassation judgments with text and PDFs.
  ky_courts  Cayman Islands, Judicial Administration: published judgments, lists and notices (PDFs).
  jm_supreme Jamaica, Supreme Court: judgments list (case number, parties, judge, date) and each judgment's PDF.
  pr_tspr    Puerto Rico, Supreme Court: opinions (TSPR) from 2010, with PDFs.
  sv_corrupcion El Salvador: judgments on corruption offences (2020 on), with PDFs.
  us_doj     US Department of Justice press releases on the region's corruption cases, with attached plea agreements and DPAs.
  us_courts  United States federal dockets naming Latin American companies and people (CourtListener). Its API needs a
             token for use from servers, so this is not scheduled; the records are gathered with the CourtListener connector.

Every field a source publishes is kept ("fields"). Nothing a source masked is unmasked. Polite: a pause between
requests, time budget, stops when a site asks. Records: release courts-files, <source_id>.jsonl.gz (merged each run);
originals: release courts-<source_id>, monthly zip files.
"""
import gzip
import hashlib
import html
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile

from common import DATA, Stop, get, load, now, save, store_release

REL, REL_TITLE = "courts-files", "Court records (judgments and case summaries), one file per source"
TMP = pathlib.Path("/tmp/courts")
TMP.mkdir(parents=True, exist_ok=True)
TEXT_MAX = 40000
SINCE = "2023-01-01"
DEADLINE = time.time() + 60 * float(os.environ.get("MINUTES", "45"))


def left():
    return DEADLINE - time.time()


def flat(text):
    return re.sub(r"[ \t\r\f\v]+", " ", text or "").strip()


def strip_html(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h or "")
    h = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|</li>|</tr>", "\n", h)
    return re.sub(r"\n\s*\n+", "\n\n", flat(html.unescape(re.sub(r"<[^>]+>", " ", h))))


def pdf_text(b):
    try:
        import pypdf
        return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(b)).pages[:80])
    except Exception:
        return ""


def gh(*args, check=False):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


OPEN = []  # stores not yet written back: saved even if the source fails part-way


class Store:
    """Records of one source: loaded from the release file, merged by id, written back at the end."""

    def __init__(self, sid):
        self.sid, self.recs, self.new, self.closed = sid, {}, 0, False
        OPEN.append(self)
        self.path = TMP / f"{sid}.jsonl.gz"
        r = gh("release", "download", REL, "-p", self.path.name, "-O", str(self.path), "--clobber")
        if r.returncode == 0 and self.path.exists():
            with gzip.open(self.path, "rt", encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        x = json.loads(line)
                        self.recs[x["id"]] = x
        print(sid, "records held before this run:", len(self.recs))
        self.zips = {}

    def has(self, rid):
        return rid in self.recs

    def put(self, rec):
        rec.setdefault("collected", now())
        if rec["id"] not in self.recs:
            self.new += 1
        old = self.recs.get(rec["id"], {})
        for k in ("archive", "text") :  # keep what an earlier run fetched if this run did not fetch it again
            if old.get(k) and not rec.get(k):
                rec[k] = old[k]
        self.recs[rec["id"]] = {**old, **rec}

    def original(self, month, name, data):
        """Keep an original file (PDF, page) in the month's zip of this source's originals release."""
        z = self.zips.get(month)
        if z is None:
            p = TMP / f"{self.sid}_{month}.zip"
            if not p.exists():
                gh("release", "download", f"courts-{self.sid}", "-p", p.name, "-O", str(p), "--clobber")
            z = self.zips[month] = p
        with zipfile.ZipFile(z, "a", compression=zipfile.ZIP_DEFLATED) as zh:
            if name not in zh.namelist():
                zh.writestr(name, data)
        return f"https://github.com/argtool27/public-records/releases/download/courts-{self.sid}/{z.name}#{name}"

    def close(self, extra=None):
        if self.closed:
            return
        self.closed = True
        with gzip.open(self.path, "wt", encoding="utf-8") as fh:
            for r in sorted(self.recs.values(), key=lambda x: x.get("date") or "", reverse=True):
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        def up(tag, title, path):
            for i in range(8):  # GitHub's API limit can be used up by other jobs: wait it out rather than lose the run's records
                if gh("release", "view", tag).returncode != 0:
                    gh("release", "create", tag, "--title", title, "--notes", "Court records collected by courts.py; replaced on each run.")
                r = gh("release", "upload", tag, str(path), "--clobber")
                if r.returncode == 0:
                    try:
                        import b2
                        b2.upload(str(path), f"public-records/{tag}/{pathlib.Path(path).name}")
                    except Exception as e:
                        print("B2 copy skipped:", str(e)[:120])
                    return True
                print("upload failed, waiting:", (r.stderr or "")[:160])
                time.sleep(90 * (i + 1))
            return False
        ok = up(REL, REL_TITLE, self.path)
        for p in self.zips.values():
            up(f"courts-{self.sid}", f"Court records, originals: {self.sid}", p)
        man = load(f"courts/{self.sid}.json", {})
        man.update(extra or {})
        man.update({"source": self.sid, "records": len(self.recs), "new_last_run": self.new, "last_run": now(), "uploaded": ok,
                    "newest": max((r.get("date") or "" for r in self.recs.values()), default=""),
                    "oldest": min((r.get("date") or "9" for r in self.recs.values()), default="")})
        save(f"courts/{self.sid}.json", man)
        print(self.sid, "records:", len(self.recs), "new:", self.new)


def jget(url, **kw):
    return json.loads(get(url, headers={"Accept": "application/json"}, **kw) or b"null")


# ---------------------------------------------------------------- Brazil, STJ


def stj_date(v):
    v = str(v or "")
    m = re.match(r"(\d{4})-?(\d\d)-?(\d\d)", v) or re.match(r"(\d\d)/(\d\d)/(\d{4})", v)
    if not m:
        return ""
    a, b, c = m.groups()
    return f"{c}-{b}-{a}" if len(c) == 4 else f"{a}-{b}-{c}"


STJ_SITE = "https://dadosabertos.web.stj.jus.br"
STJ_PAUSE = 10  # the portal's robots.txt asks for 10 seconds between requests and excludes /api/: dataset pages only


def br_stj():
    st = Store("br_stj")
    man = load("courts/br_stj.json", {})
    done = set(man.get("files_done", []))
    listing = get(f"{STJ_SITE}/dataset/?q=espelhos-de-acordaos", pause=STJ_PAUSE).decode("utf-8", "replace")
    pkgs = sorted(set(re.findall(r'href="/dataset/(espelhos-de-acordaos-[a-z-]+)"', listing)))
    for pk in pkgs:
        organ = pk.replace("espelhos-de-acordaos-", "").replace("-", " ").title()
        page = get(f"{STJ_SITE}/dataset/{pk}", pause=STJ_PAUSE).decode("utf-8", "replace")
        files = sorted(set(re.findall(r'href="(https?://[^"]+/download/(20\d{6})\.json)"', page)), key=lambda x: x[1], reverse=True)
        for url, stamp in files:
            name = stamp + ".json"
            if stamp < SINCE.replace("-", "") or f"{pk}/{name}" in done:
                continue
            if left() < 300:
                break
            raw = get(url, timeout=600, pause=STJ_PAUSE)
            try:
                rows = json.loads(raw)
            except Exception as e:
                print("stj bad json", pk, name, e); continue
            st.original(stamp[:4] + "-" + stamp[4:6], f"{pk}_{name}.gz", gzip.compress(raw))  # the published file itself
            for x in rows if isinstance(rows, list) else rows.get("documentos", rows.get("data", [])):
                rid = "STJ" + str(x.get("id") or x.get("numeroRegistro") or hash(json.dumps(x, sort_keys=True)))
                cls = x.get("siglaClasse") or x.get("descricaoClasse") or ""
                case = x.get("numeroProcesso") or x.get("processo") or ""
                date = stj_date(x.get("dataDecisao") or x.get("dataJulgamento")) or stj_date(x.get("dataPublicacao"))
                ementa = flat(x.get("ementa") or "")
                st.put({"id": rid, "country": "Brazil", "court": "Superior Tribunal de Justiça (STJ)", "chamber": x.get("nomeOrgaoJulgador") or organ,
                        "kind": "Judgment summary (espelho do acórdão)", "date": date, "case": f"{cls} {case}".strip(),
                        "title": f"STJ {cls} {case}: {ementa[:200]}".strip(), "judge": x.get("ministroRelator") or "",
                        "summary": ementa[:1200], "url": f"https://scon.stj.jus.br/SCON/pesquisar.jsp?b=ACOR&livre={urllib.parse.quote(str(x.get('numeroRegistro') or case))}",
                        "fields": x})
            done.add(f"{pk}/{name}")
            print("stj", pk, name, len(rows) if isinstance(rows, list) else "?")
    st.close({"files_done": sorted(done)})


# ---------------------------------------------------------------- Colombia, Corte Constitucional
def co_cc():
    st = Store("co_cc")
    off = 0
    while left() > 600:
        rows = jget(f"https://www.datos.gov.co/resource/v2k4-2t8s.json?$limit=5000&$offset={off}&$order=:id")
        if not rows:
            break
        for x in rows:
            s = x.get("sentencia", "")
            rid = "COCC" + re.sub(r"[^A-Za-z0-9]", "", s)
            date = (x.get("fecha_sentencia") or "")[:10]
            m = re.match(r"([A-Z]+(?:-[A-Z]+)?)-?(\d+[A-Z]?)/(\d\d)", s.replace(" ", ""))
            slug = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else s.replace("/", "-")
            year = date[:4]
            page = f"https://www.corteconstitucional.gov.co/relatoria/{year}/{slug}.htm"
            st.put({"id": rid, "country": "Colombia", "court": "Corte Constitucional", "chamber": x.get("sala", ""), "kind": f"Judgment ({x.get('proceso', '')})",
                    "date": date, "case": s, "judge": x.get("magistrado_a", ""), "title": f"Constitutional Court judgment {s} ({x.get('proceso', '')}), rapporteur {x.get('magistrado_a', '')}",
                    "url": page, "fields": x})
        off += len(rows)
        if len(rows) < 5000:
            break
    # full text of judgments from 2023 on, newest first, a batch per run
    todo = [r for r in st.recs.values() if (r.get("date") or "") >= SINCE and not r.get("text") and not r.get("text_error")]
    todo.sort(key=lambda r: r["date"], reverse=True)
    got = 0
    for r in todo:
        if left() < 240:
            break
        try:
            b = get(r["url"], timeout=90, pause=1.5)
        except Stop:
            break
        except Exception as e:
            r["text_error"] = str(e)[:120]; continue
        t = b.decode("cp1252", "replace") if b"charset=windows-1252" in b[:3000].lower() or b"charset=windows-1252" in b.lower()[:6000] else b.decode("utf-8", "replace")
        text = strip_html(t)
        r["text"] = text[:TEXT_MAX]
        r["text_chars"] = len(text)
        r["archive"] = st.original(r["date"][:7], r["url"].rsplit("/", 1)[-1] + ".gz", gzip.compress(b))
        # the opening paragraphs say what the case was about: parties and the right claimed
        r["summary"] = flat(re.sub(r"(?s)^.*?(Referencia|Expediente|Asunto)", r"\1", text[:6000]))[:1200]
        got += 1
    print("co_cc full texts this run:", got, "left to fetch:", max(0, len(todo) - got))
    st.close()


# ---------------------------------------------------------------- Colombia, other court registers on datos.gov.co (Socrata)
CO_SETS = {  # dataset id: (court, kind, date field candidates, title fields, since)
    "r6w4-eyn9": ("Consejo de Estado", "Loss-of-office ruling against a member of Congress (pérdida de investidura)", ("fecha", "a_o_de_la_decisi_n", "ano_de_la_decision"), ("cargo_del_investigado", "decisi_n", "decision"), "1991"),
    "pywa-cq2f": ("Consejo de Estado", "Loss-of-office case (pérdida de investidura)", ("fecha", "a_o_de_la_decisi_n", "ano_de_la_decision"), ("cargo_del_investigado", "instancia", "causales"), "1991"),
    "du48-9apm": ("Jurisdicción Especial para la Paz (JEP)", "JEP ruling (providencia)", ("fecha_providencia",), ("asunto", "tipo_documento", "macro_caso"), "2018"),
    "evke-icdm": ("Consejo de Estado", "Immediate legality review of an emergency measure", ("fecha",), ("acto_demandado", "autoridad_orden_nacional"), "2020"),
    "7r8m-evfz": ("Colombian courts (cases against the National Police)", "Judgment in a case against the National Police", ("fecha_fallo_judicial",), ("tipo_de_demanda", "despacho_judicial", "cerrado_por"), "2015"),
}


def co_registers():
    """Colombian court registers published as open data: Council of State rulings removing members of Congress from office,
    JEP rulings, immediate legality reviews, judgments against the National Police. Every field kept."""
    st = Store("co_registers")
    for ds, (court, kind, dfs, tfs, since) in CO_SETS.items():
        off, n = 0, 0
        while left() > 240:
            try:
                rows = jget(f"https://www.datos.gov.co/resource/{ds}.json?$limit=5000&$offset={off}", timeout=120)
            except Stop:
                break
            except Exception as e:
                print("co", ds, str(e)[:120]); break
            if not rows:
                break
            for i, x in enumerate(rows):
                keys = {re.sub(r"[^a-z0-9]+", "_", k.lower()).strip("_"): v for k, v in x.items()}
                date = ""
                for f in dfs:
                    v = str(keys.get(f) or "")
                    m = re.search(r"(\d{4})-(\d\d)-(\d\d)", v) or re.search(r"(\d\d)[/-](\d\d)[/-](\d{4})", v)
                    if m:
                        date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if len(m.group(1)) == 4 else f"{m.group(3)}-{m.group(2)}-{m.group(1)}"; break
                    if re.fullmatch(r"\d{4}", v):
                        date = v + "-01-01"; break
                if date and date < since:
                    continue
                rad = next((str(keys[k]) for k in keys if re.search(r"radic|numero_de_proceso|no_", k) and keys[k]), "")
                parts = [flat(str(keys.get(f) or ""))[:120] for f in tfs if keys.get(f)]
                rid = "COR" + ds.replace("-", "") + "-" + hashlib.sha1(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
                st.put({"id": rid, "country": "Colombia", "court": court, "kind": kind, "date": date, "case": rad, "title": f"{court}: {kind}" + (f" ({rad})" if rad else "") + (": " + "; ".join(parts) if parts else ""),
                        "summary": "; ".join(f"{k}: {flat(str(v))[:200]}" for k, v in x.items() if v not in (None, ""))[:1500], "url": f"https://www.datos.gov.co/d/{ds}", "fields": x})
                n += 1
            off += len(rows)
            if len(rows) < 5000:
                break
        print("co", ds, n)
    st.close()


# ---------------------------------------------------------------- Argentina, SAIJ
SAIJ = "https://www.saij.gob.ar/busqueda?o={o}&p={p}&f={f}&s=fecha-rango%7CDESC&v=colapsada"


def saij_rows(facet, o, p=50):
    j = jget(SAIJ.format(o=o, p=p, f=urllib.parse.quote(facet)), timeout=90)
    out = []
    for d in (j.get("searchResults") or {}).get("documentResultList") or []:
        try:
            a = json.loads(d.get("documentAbstract") or "{}").get("document", {})
        except Exception:
            continue
        out.append((d.get("uuid"), a))
    return out


def saij_rec(uuid, a, kind):
    md, c = a.get("metadata", {}), a.get("content", {})
    fu = md.get("friendly-url") or {}
    def s(v):
        return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    date = ""
    for k in ("fecha", "fecha-rango", "fecha-umod"):
        m = re.search(r"(\d{4})-?(\d\d)-?(\d\d)", s(c.get(k, "")))
        if m:
            date = "-".join(m.groups()); break
    court = s(c.get("tribunal") or c.get("organismo") or "")
    title = flat(" ".join(s(c.get(k, "")) for k in ("actor", "demandado", "sobre") if c.get(k))) or flat(s(c.get("titulo", "")))
    text = flat(s(c.get("texto", "")))
    return {"id": "SAIJ" + uuid, "country": "Argentina", "court": court or "Argentine court", "kind": kind, "date": date,
            "case": s(c.get("numero-fallo") or c.get("numero-sumario") or c.get("expediente") or ""),
            "title": (f"{court}: {title}" if title else f"{court}: {text[:160]}")[:300], "summary": text[:1200],
            "url": f"https://www.saij.gob.ar/{fu.get('description', '')}" if fu.get("description") else "https://www.saij.gob.ar/",
            "fields": {"metadata": md, "content": c}}


def saij_total(f):
    j = jget(SAIJ.format(o=0, p=1, f=urllib.parse.quote(f)), timeout=90)
    cats = (j.get("searchResults") or {}).get("categoriesResultList") or []
    return next((c["facetChildren"][0]["facetHits"] for c in cats if c.get("facetName") == "Total" and c.get("facetChildren")), 0)


def saij_slice(st, f, kind):
    """Every record of one facet slice (kept under SAIJ's 1,000-result paging limit)."""
    o, got = 0, 0
    while left() > 300:
        rows = saij_rows(f, o)
        if not rows:
            break
        for u, a in rows:
            st.put(saij_rec(u, a, kind)); got += 1
        o += len(rows)
        if o >= 1000:
            break
    return got


def ar_saij():
    """Rulings by month (by day where a month holds more than SAIJ pages through), newest month first and re-read each run
    for the last three months; plus every Supreme Court (CSJN) ruling from 2000 on, by year and month."""
    st = Store("ar_saij")
    man = load("courts/ar_saij.json", {})
    done = set(man.get("slices_done", []))
    today = now()[:10]
    months = []
    for y in range(int(today[:4]), 2022, -1):
        for m in range(12, 0, -1):
            if f"{y}-{m:02d}" <= today[:7]:
                months.append((y, m))
    recent = {f"{y}-{m:02d}" for y, m in months[:3]}
    plan = [("Total|Tipo de Documento/Jurisprudencia/Fallo", "Ruling (fallo)", months, "fallo")]
    csjn = [(y, m) for y in range(int(today[:4]), 1999, -1) for m in range(12, 0, -1) if f"{y}-{m:02d}" <= today[:7]]
    plan.append(("Total|Tipo de Documento/Jurisprudencia/Fallo|Tribunal/CORTE SUPREMA DE JUSTICIA DE LA NACION", "Supreme Court ruling (CSJN)", csjn, "csjn"))
    for base, kind, ms, tag in plan:
        for y, m in ms:
            key = f"{tag}:{y}-{m:02d}"
            if left() < 300:
                break
            if key in done and f"{y}-{m:02d}" not in recent:
                continue
            f = f"{base}|Fecha/{y}/{m:02d}"
            try:
                n = saij_total(f)
                if n <= 1000:
                    saij_slice(st, f, kind)
                else:
                    for d in range(1, 32):
                        saij_slice(st, f"{f}/{d:02d}", kind)
                done.add(key)
                print("saij", key, n)
            except Stop:
                break
            except Exception as e:
                print("saij", key, "error", str(e)[:160])
    st.close({"slices_done": sorted(done)})


# ---------------------------------------------------------------- Brazil, TCU
TCU_TERMS = ["Odebrecht", "Novonor", "Braskem", "Lava Jato", "Operação Lava Jato", "Andrade Gutierrez", "Camargo Corrêa", "Construtora OAS", "UTC Engenharia",
             "Queiroz Galvão", "Engevix", "Mendes Júnior", "Galvão Engenharia", "Eletronuclear", "Angra 3", "Abreu e Lima", "Comperj", "Sete Brasil", "Keppel Fels",
             "Samsung Heavy", "SBM Offshore", "Rolls-Royce", "J&F", "JBS", "Americanas", "Banco Master", "Vorcaro", "Reag Investimentos", "INSS descontos",
             "acordo de leniência", "Valec", "Belo Monte", "Transpetro"]
TCU = "https://pesquisa.apps.tcu.gov.br/rest/publico/base/acordao-completo/documentosResumidos?termo={t}&ordenacao=DTRELEVANCIA%20desc&quantidade=100&inicio={i}"


def br_tcu():
    st = Store("br_tcu")
    if load("courts/br_tcu.json", {}).get("query") != "phrase-v2":  # the first run matched words separately: start again
        st.recs.clear()
    for term in TCU_TERMS:
        i = 0
        must = re.compile(re.escape(term).replace("\\ ", r"\W+"), re.I)
        while left() > 240 and i < 3000:
            j = jget(TCU.format(t=urllib.parse.quote(f'"{term}"'), i=i), timeout=90)
            docs = (j or {}).get("documentos") or []
            for x in docs:
                seen = re.sub(r"</?em>", "", " ".join(str(x.get(k) or "") for k in ("SUMARIO", "FRAGMENTO1", "FRAGMENTO2", "FRAGMENTO3", "TITULO")))
                if not must.search(seen):
                    continue  # the search also returns rulings that hold the words apart
                d = re.match(r"(\d\d)/(\d\d)/(\d{4})", x.get("DATASESSAO") or "")
                date = f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else ""
                num = f"{x.get('NUMACORDAO')}/{x.get('ANOACORDAO')}"
                rid = "TCU" + (x.get("KEY") or num)
                old = st.recs.get(rid, {})
                terms = sorted(set(old.get("matched_terms", [])) | {term})
                st.put({"id": rid, "country": "Brazil", "court": "Tribunal de Contas da União (TCU)", "chamber": x.get("COLEGIADO", ""), "kind": "Audit-court ruling (acórdão)",
                        "date": date, "case": f"Acórdão {num}; processo TC {x.get('PROC', '')}", "judge": x.get("RELATOR", ""),
                        "title": f"TCU Acórdão {num} ({x.get('COLEGIADO', '')}): {flat(x.get('SUMARIO') or '')[:220]}",
                        "summary": flat(x.get("SUMARIO") or "")[:1500], "matched_terms": terms,
                        "url": "https://pesquisa.apps.tcu.gov.br/pesquisa/acordao-completo?termo=" + urllib.parse.quote(f"NUMACORDAO:{x.get('NUMACORDAO')} ANOACORDAO:{x.get('ANOACORDAO')}"),
                        "fields": {k: re.sub(r"</?em>", "", v) if isinstance(v, str) else v for k, v in x.items()}})
            i += len(docs)
            if len(docs) < 100:
                break
        print("tcu", term, i)
    st.close({"query": "phrase-v2"})


# ---------------------------------------------------------------- WordPress court libraries (PDFs)
WP = {"cl_tdlc": ("https://www.tdlc.cl", "Chile", "Tribunal de Defensa de la Libre Competencia (TDLC)"),
      "bz_courts": ("https://www.belizejudiciary.org", "Belize", "Senior Courts of Belize"),
      "gt_cc": ("https://www.cc.gob.gt", "Guatemala", "Corte de Constitucionalidad"),
      "ky_courts": ("https://judicial.ky", "Cayman Islands", "Judicial Administration of the Cayman Islands")}


def wp_pdfs(sid):
    base, country, court = WP[sid]
    st = Store(sid)
    page = 1
    while left() > 300:
        try:
            items = jget(f"{base}/wp-json/wp/v2/media?mime_type=application/pdf&per_page=100&page={page}&orderby=date&order=desc", timeout=90)
        except Exception as e:
            print(sid, "page", page, str(e)[:120]); break
        if not items:
            break
        fresh = 0
        for it in items:
            rid = f"{sid}-{it['id']}"
            prev = st.recs.get(rid, {})
            if prev.get("archive") or "403" in (prev.get("fetch_error") or ""):
                continue  # held, or the site refuses the file to automated requests: not retried (open the original)
            fresh += 1
            url = it.get("source_url") or ""
            title = flat(html.unescape(re.sub(r"<[^>]+>", "", (it.get("title") or {}).get("rendered", "")))) or url.rsplit("/", 1)[-1]
            date = (it.get("date") or "")[:10]
            rec = {"id": rid, "country": country, "court": court, "kind": "Court document (PDF)", "date": date, "title": title, "url": url, "pdf": url,
                   "page": it.get("link", ""), "fields": {k: it.get(k) for k in ("id", "date", "modified", "slug", "link", "source_url", "mime_type", "media_details", "caption", "description", "alt_text") if it.get(k) not in (None, "")}}
            m = re.search(r"(?i)\b(claim|appeal|indictment|case|expediente|cause|petition)\b.{0,40}?\b(no\.?|n[úu]mero)?\s*([A-Z0-9][\w/.-]*)", title)
            if m:
                rec["case"] = m.group(0)[:80]
            try:
                b = get(url, timeout=90, pause=1.5)
                if b[:4] == b"%PDF" and len(b) < 60_000_000:
                    t = pdf_text(b)
                    rec["text"] = flat(t)[:TEXT_MAX]
                    rec["summary"] = flat(t)[:1200]
                    rec["archive"] = st.original(date[:7] or "undated", url.rsplit("/", 1)[-1][:150], b)
                    if not rec["text"]:
                        rec["note"] = "scanned PDF without a text layer: open the original"
            except Stop:
                st.put(rec); st.close(); return
            except Exception as e:
                rec["fetch_error"] = str(e)[:120]
                if "403" in rec["fetch_error"]:
                    rec["note"] = "The court's server refuses automated downloads of this file: open the original."
            st.put(rec)
        page += 1
        if not fresh and page > 3 and load(f"courts/{sid}.json", {}).get("complete"):
            break
    extra = {"complete": True} if left() > 300 else {}
    st.close(extra)


# ---------------------------------------------------------------- Jamaica, Supreme Court
JM = "https://supremecourt.gov.jm"


def jm_supreme():
    """Supreme Court of Jamaica judgments list (case number, parties, presiding judge, delivery date), each judgment's PDF from
    its page, with text; originals archived. Names are as the court publishes them (family cases are anonymised by the court)."""
    st = Store("jm_supreme")
    man = load("courts/jm_supreme.json", {})
    done = set(man.get("years_done", []))
    first = get(f"{JM}/content/judgments", timeout=90).decode("utf-8", "replace")
    sel = re.search(r'(?s)<select[^>]+name="tid".*?</select>', first)
    years = sorted(((v, y) for v, y in re.findall(r'<option value="(\d+)"[^>]*>(\d{4})</option>', sel.group(0) if sel else "") if int(y) >= 2010), key=lambda x: x[1], reverse=True)
    this = now()[:4]
    for tid, year in years or [("All", this)]:
        if year in done and year < str(int(this) - 1):
            continue
        if left() < 600:
            break
        if jm_year(st, tid):
            done.add(year)
        print("jm", year, len(st.recs))
    man["years_done"] = sorted(done)
    jm_pdfs(st)
    st.close({"years_done": sorted(done)})


def jm_year(st, tid):
    page, empty = 0, 0
    while left() > 300 and page < 200:
        try:
            h = get(f"{JM}/content/judgments?tid={tid}&page={page}", timeout=90).decode("utf-8", "replace")
        except Stop:
            break
        except Exception as e:
            print("jm page", page, str(e)[:120]); break
        rows = [r for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", h) if "views-field-field-case-number" in r]
        if not rows:
            break
        fresh = 0
        for r in rows:
            cell = lambda name: flat(html.unescape(re.sub(r"<[^>]+>", " ", (re.search(r'(?s)class="views-field views-field-' + name + r'"[^>]*>(.*?)</td>', r) or [None, ""])[1])))
            node = re.search(r'href="(/node/\d+)"', r)
            if not node:
                continue
            rid = "JM" + node.group(1).rsplit("/", 1)[-1]
            title, case, judge, date = cell("title"), cell("field-case-number"), cell("field-presiding"), cell("field-date-of-delivery")[:10]
            if not st.has(rid):
                fresh += 1
            st.put({"id": rid, "country": "Jamaica", "court": "Supreme Court of Judicature of Jamaica", "kind": "Judgment", "date": date, "case": case, "judge": judge,
                    "title": f"{title} ({case})" if case else title, "url": JM + node.group(1), "fields": {"case_number": case, "title": title, "presiding_judge": judge, "date_of_delivery": date, "node": node.group(1)}})
        page += 1
    return left() > 300


def jm_pdfs(st):
    # each judgment's PDF, newest first, a batch per run
    for r in sorted((x for x in st.recs.values() if not x.get("archive") and (x.get("fetch_error") or "") in ("", "no PDF on the page")), key=lambda x: x.get("date") or "", reverse=True):
        if left() < 240:
            break
        r.pop("fetch_error", None)
        try:
            h = get(r["url"], timeout=90).decode("utf-8", "replace")
            pdfs = list(dict.fromkeys(re.findall(r'href="([^"]+\.pdf)"', h)))
            pdfs = [u if u.startswith("http") else JM + u for u in pdfs if "Proc.-Judicature" not in u and "NOTICE" not in u]
            if not pdfs:
                r["fetch_error"] = "no PDF on the judgment page"; continue
            b = get(pdfs[0], timeout=180)
            r["pdf"] = pdfs[0]
            if b[:4] == b"%PDF":
                tx = flat(pdf_text(b))
                r["text"], r["summary"] = tx[:TEXT_MAX], tx[:1200]
                r["archive"] = st.original((r.get("date") or "undated")[:7], pdfs[0].rsplit("/", 1)[-1][:150], b)
        except Stop:
            break
        except Exception as e:
            r["fetch_error"] = str(e)[:120]


# ---------------------------------------------------------------- Puerto Rico, Supreme Court
PR = "https://poderjudicial.pr/tribunal-supremo/decisiones-del-tribunal-supremo/decisiones-del-tribunal-supremo-{y}/"


def pr_header(text):
    """Parties, case number, date and subject from the fixed opening of a Puerto Rico Supreme Court opinion."""
    head = (text or "")[:2500]
    m = re.search(r"(?s)PUERTO RICO\s*(.*?)\s*\d{4} TSPR \d+", head)
    out = {}
    if m:
        parts = re.sub(r"\b(Peticionari[oa]s?|Recurrid[oa]s?|Apelad[oa]s?|Apelantes?|Demandad[oa]s?|Demandantes?|Querellad[oa]s?|Querellantes?|Certiorari|Certificación|Apelación|Mandamus|Recurso gubernativo)\b", " ", m.group(1))
        out["parties"] = re.sub(r"\s+", " ", parts).strip(" ,")
    for k, pat in (("case_number", r"Número del Caso:\s*([^\n]+)"), ("subject", r"Materia:\s*([^\n]+)"), ("lower_court", r"Tribunal de Apelaciones:\s*([^\n]+)")):
        mm = re.search(pat, head)
        if mm:
            out[k] = mm.group(1).strip()
    return out


def pr_tspr():
    """Supreme Court of Puerto Rico opinions (TSPR), from the judiciary's yearly lists, with each opinion's PDF and text;
    originals archived. 2010 on; the current and previous year are re-read each run."""
    st = Store("pr_tspr")
    man = load("courts/pr_tspr.json", {})
    done = set(man.get("years_done", []))
    this = int(now()[:4])
    for y in range(this, 2009, -1):
        if left() < 300:
            break
        if str(y) in done and y < this - 1:
            continue
        try:
            h = get(PR.format(y=y) if y > 2020 else PR.format(y=y).replace("poderjudicial.pr/", "poderjudicial.pr/index.php/"), timeout=90).decode("utf-8", "replace")
        except Stop:
            break
        except Exception as e:
            print("pr", y, str(e)[:120]); continue
        for href, label in re.findall(r'<a[^>]+href="(https?://dts\.poderjudicial\.pr/ts/\d{4}/[^"]+\.pdf)"[^>]*>(.*?)</a>', h, re.S):
            label = flat(html.unescape(re.sub(r"<[^>]+>", " ", label)))
            m = re.search(r"(\d{4})tspr(\d+)", href, re.I)
            rid = f"PR{m.group(1)}-{int(m.group(2)):03d}" if m else "PR" + re.sub(r"\W", "", href)[-30:]
            # the list line often carries the case name and date next to the citation
            ctx = flat(html.unescape(re.sub(r"<[^>]+>", " ", h[max(0, h.find(href) - 600):h.find(href) + 600])))
            st.put({"id": rid, "country": "Puerto Rico", "court": "Tribunal Supremo de Puerto Rico", "kind": "Opinion", "case": label or rid,
                    "title": f"{label or rid}: Supreme Court of Puerto Rico opinion", "url": href, "pdf": href,
                    "date": st.recs.get(rid, {}).get("date") or f"{y}-01-01", "fields": {"citation": label, "year": y, "pdf": href, "list_context": ctx[:400]}})
        done.add(str(y))
    # each opinion's PDF, newest first, a batch per run; the opinion's own date is read from its first page
    for r in sorted((x for x in st.recs.values() if not x.get("archive") and "403" not in (x.get("fetch_error") or "")), key=lambda x: x["id"], reverse=True):
        if left() < 240:
            break
        try:
            b = get(r["pdf"], timeout=180)
            if b[:4] != b"%PDF":
                r["fetch_error"] = "not a PDF"; continue
            tx = flat(pdf_text(b))
            r["text"], r["summary"] = tx[:TEXT_MAX], tx[:1200]
            months = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
            dm = re.search(r"(\d{1,2}) de (" + "|".join(months) + r") de (\d{4})", tx[:4000], re.I)
            if dm:
                r["date"] = f"{dm.group(3)}-{months[dm.group(2).lower()]:02d}-{int(dm.group(1)):02d}"
            r["archive"] = st.original(r["date"][:7], r["pdf"].rsplit("/", 1)[-1], b)
        except Stop:
            break
        except Exception as e:
            r["fetch_error"] = str(e)[:120]
    for r in st.recs.values():  # parties, case number and subject read from each opinion's opening
        h = pr_header(r.get("text"))
        if h.get("parties"):
            r["title"] = f"{r['case']}: {h['parties'][:220]}" + (f" ({h['subject'][:80]})" if h.get("subject") else "")
            r["parties"] = h["parties"]
        if h.get("case_number"):
            r["docket"] = h["case_number"]
        r.setdefault("fields", {}).update(h)
    st.close({"years_done": sorted(done)})


# ---------------------------------------------------------------- El Salvador, judgments on corruption offences
SV = "https://www.jurisprudencia.gob.sv/ddj/consulta-de-sentencias-delitos-de-corrupcion/"


def sv_corrupcion():
    """El Salvador's judiciary documentation department: published judgments on corruption offences (peculado, cohecho,
    enriquecimiento ilícito and others), 2020 on, by offence and year, with each judgment's PDF and text; originals archived."""
    st = Store("sv_corrupcion")
    form = get(SV, timeout=90).decode("utf-8", "replace")
    sel = re.search(r'(?s)<select id="s_del".*?</select>', form)
    offences = [html.unescape(v) for v in re.findall(r'<option value="([^"]+)"', sel.group(0))] if sel else []
    this = int(now()[:4])
    for off in offences:
        for y in range(this, 2019, -1):
            if left() < 300:
                break
            try:
                h = get(SV + "?" + urllib.parse.urlencode({"s_del": off, "s_anio": y}), timeout=90).decode("utf-8", "replace")
            except Stop:
                break
            except Exception as e:
                print("sv", off, y, str(e)[:100]); continue
            for row in re.findall(r'(?s)<tr style="border-bottom[^>]*>(.*?)</tr>', h):
                cells = [flat(html.unescape(re.sub(r"<[^>]+>", " ", c))) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]
                pdf = re.search(r'href="([^"]+\.(?:PDF|pdf))"', row)
                if not cells:
                    continue
                ref = cells[0]
                d = re.match(r"(\d\d)/(\d\d)/(\d{4})", cells[1] if len(cells) > 1 else "")
                date = f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else f"{y}-01-01"
                rid = "SV" + re.sub(r"\W", "", ref)
                old = st.recs.get(rid, {})
                offs = sorted(set(old.get("offences", [])) | {off})
                court = cells[2] if len(cells) > 2 else ""
                st.put({"id": rid, "country": "El Salvador", "court": court, "kind": "Judgment (corruption offence)", "date": date, "case": ref,
                        "title": f"{court}: judgment {ref} ({', '.join(offs).lower()})", "offences": offs, "url": pdf.group(1) if pdf else SV, "pdf": pdf.group(1) if pdf else "",
                        "fields": {"referencia": ref, "fecha": cells[1] if len(cells) > 1 else "", "tribunal": court, "otros": cells[3:], "delitos_consultados": offs, "pdf": pdf.group(1) if pdf else ""}})
    for r in sorted((x for x in st.recs.values() if x.get("pdf") and not x.get("archive") and "403" not in (x.get("fetch_error") or "")), key=lambda x: x["date"], reverse=True):
        if left() < 240:
            break
        try:
            b = get(r["pdf"], timeout=180)
            if b[:4] == b"%PDF":
                tx = flat(pdf_text(b))
                r["text"], r["summary"] = tx[:TEXT_MAX], tx[:1200]
                if not tx:
                    r["note"] = "scanned PDF without a text layer: open the original"
                r["archive"] = st.original(r["date"][:7], r["pdf"].rsplit("/", 1)[-1], b)
        except Stop:
            break
        except Exception as e:
            r["fetch_error"] = str(e)[:120]
    st.close()


# ---------------------------------------------------------------- Peru, public-procurement tribunal (OECE, formerly OSCE)
PE_OECE = "https://www.gob.pe/institucion/oece/colecciones/716-resoluciones-del-tribunal-de-contrataciones-del-estado"


def pe_oece():
    """Resolutions of Peru's public-procurement tribunal (Tribunal de Contrataciones del Estado): sanctions on suppliers and
    appeals, from the gob.pe collection pages, each resolution's PDF with its text; originals archived."""
    st = Store("pe_oece")
    page = 1
    while left() > 300 and page < 400:
        try:
            h = get(f"{PE_OECE}?sheet={page}", timeout=90).decode("utf-8", "replace")
        except Stop:
            break
        except Exception as e:
            print("oece page", page, str(e)[:120]); break
        items = re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h)
        fresh = 0
        for href, inner in items:
            txt = flat(html.unescape(re.sub(r"<[^>]+>", " ", inner)))
            if not re.search(r"(?i)resoluci[oó]n", txt) or "/institucion/oece/" not in href and "/rails/active_storage/" not in href:
                continue
            url = href if href.startswith("http") else "https://www.gob.pe" + href
            rid = "OECE" + hashlib.sha1(url.encode()).hexdigest()[:14]
            if st.has(rid):
                continue
            fresh += 1
            d = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", txt) or re.search(r"(\d{4})-(\d\d)-(\d\d)", txt)
            months = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
            date = (f"{d.group(3)}-{months.get(d.group(2).lower(), 1):02d}-{int(d.group(1)):02d}" if d and d.group(2).isalpha() else d.group(0) if d else "")
            st.put({"id": rid, "country": "Peru", "court": "Tribunal de Contrataciones del Estado (OECE)", "kind": "Procurement tribunal resolution", "date": date, "title": txt[:300], "url": url, "fields": {"listing": txt, "href": href}})
        if not fresh and page > 2 and load("courts/pe_oece.json", {}).get("complete"):
            break
        if not items or "sheet=" + str(page + 1) not in h:
            break
        page += 1
    for r in sorted((x for x in st.recs.values() if not x.get("archive") and (x.get("fetch_error") or "") in ("", "no PDF on the page")), key=lambda x: x.get("date") or "", reverse=True):
        if left() < 240:
            break
        r.pop("fetch_error", None)
        try:
            h = get(r["url"], timeout=90).decode("utf-8", "replace")
            pdfs = list(dict.fromkeys(u if u.startswith("http") else "https://www.gob.pe" + u for u in re.findall(r'href="([^"]*(?:/rails/active_storage/[^"]+|cdn\.www\.gob\.pe/uploads/[^"]+\.pdf[^"]*|\.pdf))"', h)))
            main = re.search(r"(?s)<main.*?</main>", h)
            page_text = strip_html(re.sub(r"(?s)<svg.*?</svg>", "", main.group(0) if main else h))
            page_text = re.sub(r"(?s)\s*(Imprimir|Compartir)\s.*$", "", page_text)
            mm = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", page_text)
            months = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
            if mm and mm.group(2).lower() in months:
                r["date"] = f"{mm.group(3)}-{months[mm.group(2).lower()]:02d}-{int(mm.group(1)):02d}"
            # the page's one-line description of the resolution (who appealed or was sanctioned, against what)
            desc = re.search(r"\d{4}\s+(.{20,600}?)\s+Esta norma pertenece", page_text)
            if desc:
                r["summary"] = flat(desc.group(1))
                r["title"] = f"{r['fields'].get('listing', r['title'])[:80]}: {flat(desc.group(1))[:200]}"
            else:
                r["summary"] = page_text[:1200]
            r["fields"]["page_text"] = page_text[:3000]
            if pdfs:
                b = get(pdfs[0], timeout=180)
                if b[:4] == b"%PDF":
                    tx = flat(pdf_text(b))
                    r["pdf"] = pdfs[0]
                    r["text"] = tx[:TEXT_MAX]
                    r["archive"] = st.original((r.get("date") or "undated")[:7], r["id"] + ".pdf", b)
                    m = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", tx[:3000])
                    if m and not r.get("date"):
                        r["date"] = f"{m.group(3)}-{ {'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5, 'junio': 6, 'julio': 7, 'agosto': 8, 'septiembre': 9, 'setiembre': 9, 'octubre': 10, 'noviembre': 11, 'diciembre': 12}.get(m.group(2).lower(), 1):02d}-{int(m.group(1)):02d}"
            else:
                r["text"] = page_text[:TEXT_MAX]
                r["fetch_error"] = "no PDF on the page"
        except Stop:
            break
        except Exception as e:
            r["fetch_error"] = str(e)[:120]
    st.close({"complete": True} if left() > 300 else {})


# ---------------------------------------------------------------- Uruguay, Supreme Court cassation judgments
UY = "https://www.poderjudicial.gub.uy"


def uy_casacion():
    """Uruguay's Supreme Court of Justice: cassation judgments listed on the judiciary's site (date, case caption, IUE number),
    each judgment's page text and any attached PDF; originals archived. Party names are as the court publishes them (it
    anonymises many as AA, BB)."""
    st = Store("uy_casacion")
    page, empty = 0, 0
    while left() > 300 and page < 300:
        try:
            h = get(f"{UY}/sentencias-de-casacion?page={page}", timeout=90).decode("utf-8", "replace")
        except Stop:
            break
        except Exception as e:
            print("uy page", page, str(e)[:120]); break
        rows = re.findall(r'<td class="views-field views-field-title"><a href="(/sentencias-de-casacion/[^"]+)"[^>]*>(.*?)</a>', h, re.S)
        if not rows:
            break
        fresh = 0
        for href, inner in rows:
            title = flat(html.unescape(re.sub(r"<[^>]+>", " ", inner)))
            rid = "UY" + hashlib.sha1(href.encode()).hexdigest()[:14]
            if not st.has(rid):
                fresh += 1
            d = re.match(r"(\d\d)/(\d\d)/?(\d{4})?", title) if re.match(r"\d\d/\d\d", title) else None
            if d and not d.group(3):  # a listing like "13/08“AA ..." carries no year: the year is in the page address (ddmmyyyy)
                y = re.match(r"/sentencias-de-casacion/\d{4}(\d{4})", href)
                d = re.match(r"(\d\d)/(\d\d)/(\d{4})", f"{d.group(1)}/{d.group(2)}/{y.group(1)}") if y else None
            date = f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else ""
            iue = re.search(r"IUE:?\s*([\d\-/]+)", title)
            st.put({"id": rid, "country": "Uruguay", "court": "Suprema Corte de Justicia", "kind": "Cassation judgment", "date": date, "case": iue.group(1) if iue else "",
                    "title": re.sub(r"^\d\d/\d\d(/\d{4})?\s*-?\s*", "", title)[:300] or title, "url": UY + href, "fields": {"listing": title, "path": href}})
        empty = empty + 1 if not fresh else 0
        if empty >= 3 and load("courts/uy_casacion.json", {}).get("complete"):
            break
        page += 1
    for r in sorted((x for x in st.recs.values() if not x.get("text") and not x.get("fetch_error")), key=lambda x: x.get("date") or "", reverse=True):
        if left() < 240:
            break
        try:
            h = get(r["url"], timeout=90).decode("utf-8", "replace")
            m = re.search(r'(?s)<div[^>]+class="[^"]*node__content[^"]*"[^>]*>(.*?)<footer|<article.*?</article>', h)
            body = strip_html(m.group(0) if m else h)
            r["text"], r["summary"] = body[:TEXT_MAX], body[:1200]
            pdfs = [u if u.startswith("http") else UY + u for u in re.findall(r'href="([^"]+\.pdf)"', h)]
            if pdfs:
                r["pdf"] = pdfs[0]
                b = get(pdfs[0], timeout=180)
                if b[:4] == b"%PDF":
                    tx = flat(pdf_text(b))
                    if len(tx) > len(r["text"]):
                        r["text"] = tx[:TEXT_MAX]
                    r["archive"] = st.original((r.get("date") or "undated")[:7], pdfs[0].rsplit("/", 1)[-1][:150], b)
            if not r.get("archive"):
                r["archive"] = st.original((r.get("date") or "undated")[:7], r["id"] + ".html.gz", gzip.compress(h.encode("utf-8")))
        except Stop:
            break
        except Exception as e:
            r["fetch_error"] = str(e)[:120]
    st.close({"complete": True} if left() > 300 else {})


# ---------------------------------------------------------------- United States, DOJ press releases and released case documents
DOJ_TERMS = ["Odebrecht", "Braskem", "Petrobras", "Petroleo Brasileiro", "PDVSA", "Petroleos de Venezuela", "Petroecuador", "Pemex", "Petroleos Mexicanos",
             "Ecopetrol", "Embraer", "Vitol", "Trafigura", "Gunvor", "Glencore Brazil", "Sargeant Marine", "Freepoint", "Stericycle Latin America",
             "Corficolombiana", "Grupo Aval", "Alex Saab", "Saab Moran", "Banco Master", "Lava Jato", "Martinelli", "Honduras bribery", "Guatemala bribery",
             "Ecuador bribery", "Mexico bribery", "Venezuela bribery", "Brazil bribery", "Colombia bribery", "Panama bribery", "Peru bribery", "Bolivia bribery",
             "Dominican Republic bribery", "Garcia Luna", "Juan Orlando Hernandez", "Telefonica Venezolana", "Millicom Guatemala", "Tigo Guatemala"]


def us_doj():
    """US Department of Justice press releases on corruption cases tied to Latin America and the Caribbean (justice.gov's public
    press-release API), with the documents attached to them (plea agreements, informations, deferred prosecution agreements,
    statements of facts) and their text; originals archived."""
    st = Store("us_doj")
    if load("courts/us_doj.json", {}).get("query") != "title-v3":  # the first run's keyword parameter was ignored by the API: start again
        st.recs.clear()
    for term in DOJ_TERMS:
        page = 0
        word = term.replace(" bribery", "")
        must = re.compile(re.escape(word).replace("\\ ", r"\W+"), re.I)
        while left() > 300 and page < 6:
            try:
                # the API filters by title only (parameters[title]); every result is then checked to name the term
                j = jget(f"https://www.justice.gov/api/v1/press_releases.json?parameters%5Btitle%5D={urllib.parse.quote(word)}&sort=created&direction=DESC&pagesize=50&page={page}", timeout=90, pause=1)
            except Stop:
                break
            except Exception as e:
                print("doj", term, str(e)[:150]); break
            res = (j or {}).get("results") or []
            for x in res:
                url = x.get("url") or ""
                if not must.search(f"{x.get('title', '')} {x.get('body', '')}"):
                    continue
                topics = " ".join(c.get("name", "") for c in (x.get("topic") or []) if isinstance(c, dict))
                if term.endswith(" bribery") and not (re.search(r"Corruption|Foreign Corrupt", topics) or re.search(r"(?i)brib|corrupt|FCPA|kickback", x.get("title", ""))):
                    continue  # a country search keeps only releases DOJ tags as corruption, or whose title says so
                rid = "DOJ" + str(x.get("uuid") or re.sub(r"\W", "", url)[-40:])
                body = x.get("body") or ""
                ts = x.get("date") or x.get("created")
                try:
                    date = __import__("datetime").datetime.utcfromtimestamp(int(ts)).date().isoformat()
                except Exception:
                    date = str(ts or "")[:10]
                links = [l if l.startswith("http") else "https://www.justice.gov" + l for l in re.findall(r'href="([^"]+(?:/file/\d+/dl[^"]*|/dl\?inline|\.pdf))"', body)]
                # documents attached to the release (plea agreements, informations, DPAs): file ids, served at /media/<id>/dl
                links += [f"https://www.justice.gov/media/{a['file']['id']}/dl" for a in (x.get("attachment") or []) if isinstance(a, dict) and (a.get("file") or {}).get("id")]
                links = list(dict.fromkeys(links))
                old = st.recs.get(rid, {})
                text = strip_html(body)
                st.put({"id": rid, "country": "United States", "court": ", ".join(c.get("name", "") for c in (x.get("component") or []) if isinstance(c, dict)) or "U.S. Department of Justice",
                        "kind": "DOJ press release", "date": date, "title": flat(x.get("title") or ""), "summary": text[:1200], "text": text[:TEXT_MAX], "url": url,
                        "matched_terms": sorted(set(old.get("matched_terms", [])) | {term}), "attachments": links,
                        "fields": {k: v for k, v in x.items() if k not in ("body",)}})
            page += 1
            if len(res) < 50:
                break
        print("doj", term, page)
    # documents attached to the releases (plea agreements, DPAs, charging documents), a batch per run
    docs = 0
    for r in sorted(st.recs.values(), key=lambda x: x.get("date") or "", reverse=True):
        if left() < 240 or docs > 400:
            break
        have = {a.get("url") for a in r.get("documents", [])}
        for u in r.get("attachments", []):
            if u in have or left() < 240:
                continue
            try:
                try:
                    b = get(u, timeout=180)
                except Exception:
                    m = re.search(r"/media/(\d+)/dl", u)
                    if not m:
                        raise
                    b = get(f"https://www.justice.gov/opa/press-release/file/{m.group(1)}/dl", timeout=180)  # older address of the same file
                d = {"url": u}
                if b[:4] == b"%PDF":
                    tx = flat(pdf_text(b))
                    d.update({"text": tx[:TEXT_MAX], "chars": len(tx), "archive": st.original((r.get("date") or "undated")[:7], re.sub(r"\W+", "_", u.split("justice.gov", 1)[-1])[-120:] + ".pdf", b)})
                r.setdefault("documents", []).append(d); docs += 1
            except Stop:
                break
            except Exception as e:
                r.setdefault("documents", []).append({"url": u, "error": str(e)[:120]})
        if r.get("documents"):
            r["text"] = (r.get("text") or "")[:TEXT_MAX // 2] + "".join(f"\n\nAttached document ({d['url']}):\n{d.get('text', '')[:TEXT_MAX // 2]}" for d in r["documents"] if d.get("text"))[:TEXT_MAX]
            r["archive"] = next((d["archive"] for d in r["documents"] if d.get("archive")), r.get("archive", ""))
    st.close({"query": "title-v3"})


# ---------------------------------------------------------------- United States, federal courts (CourtListener / RECAP)
US_QUERIES = ["Odebrecht", "Novonor", "Braskem", "Petrobras", "Petroleo Brasileiro", "Americanas", "Banco Master", "Vorcaro", "Saab Moran", "Petroleos de Venezuela",
              "PDVSA", "Citgo", "Crystallex", "Pemex", "Petroleos Mexicanos", "Garcia Luna", "Embraer", "Eletrobras", "JBS", "J&F Investimentos", "Vale S.A.",
              "Oi S.A.", "LATAM Airlines", "Aeromexico", "Ecopetrol", "Petroecuador", "Vitol", "Trafigura", "Gunvor", "Glencore", "Lava Jato", "FIFA",
              "Republica Argentina", "Argentine Republic", "YPF", "Republic of Peru", "Republic of Colombia", "Bolivarian Republic of Venezuela", "Republic of Guatemala",
              "Republic of Honduras", "Hernandez Alvarado", "Republic of Panama", "Dominican Republic", "Republic of Ecuador", "Grupo Televisa", "Banco do Brasil",
              "Itau", "Bradesco", "Cemex", "Grupo Mexico", "Sinaloa", "Cartel", "Mossack Fonseca"]
CL = "https://www.courtlistener.com/api/rest/v4/search/?type=d&case_name={q}&order_by=dateFiled%20desc&filed_after=2010-01-01"


def us_courts():
    """From the seed kept in the repository (gathered with the CourtListener connector): the API refuses servers without a token."""
    seed = DATA / "us_courts_seed.jsonl"
    if seed.exists():
        import us_courts_seed
        st = Store("us_courts")
        tmp = TMP / "us_seed.jsonl.gz"
        us_courts_seed.main(str(seed), str(tmp))
        with gzip.open(tmp, "rt", encoding="utf-8") as fh:
            for line in fh:
                st.put(json.loads(line))
        st.close()
        return
    us_courts_api()


def us_courts_api():
    st = Store("us_courts")
    for q in US_QUERIES:
        url = CL.format(q=urllib.parse.quote(f'"{q}"'))
        pages = 0
        while url and pages < 5 and left() > 240:
            try:
                j = jget(url, timeout=90, pause=13)  # anonymous use: stay well under the free rate limit
            except Stop:
                break
            except Exception as e:
                print("courtlistener", q, str(e)[:200]); break
            for x in j.get("results") or []:
                did = x.get("docket_id")
                rid = f"CL{did}"
                old = st.recs.get(rid, {})
                parties = x.get("party") or []
                st.put({"id": rid, "country": "United States", "court": x.get("court") or x.get("court_id", ""), "kind": "Federal court case (docket)",
                        "date": x.get("dateFiled") or "", "case": x.get("docketNumber", ""), "judge": x.get("assignedTo") or "",
                        "title": f"{x.get('caseName', '')} ({x.get('court_citation_string') or x.get('court_id', '')} {x.get('docketNumber', '')})",
                        "summary": "; ".join(s for s in [f"Filed {x.get('dateFiled')}" if x.get("dateFiled") else "", f"terminated {x.get('dateTerminated')}" if x.get("dateTerminated") else "open",
                                                        x.get("cause") or "", x.get("suitNature") or "", ("Parties: " + ", ".join(parties[:20])) if parties else ""] if s),
                        "url": "https://www.courtlistener.com" + (x.get("docket_absolute_url") or f"/docket/{did}/docket/"),
                        "matched_terms": sorted(set(old.get("matched_terms", [])) | {q}), "fields": {k: v for k, v in x.items() if k != "recap_documents"},
                        "documents": [{k: d.get(k) for k in ("description", "short_description", "document_number", "entry_date_filed", "absolute_url", "is_available", "page_count") if d.get(k) not in (None, "")}
                                      for d in (x.get("recap_documents") or [])][:50]})
            url = j.get("next")
            pages += 1
        print("courtlistener", q, pages, "pages")
    st.close()


if __name__ == "__main__":
    sid = sys.argv[1]
    fn = {"br_stj": br_stj, "co_cc": co_cc, "ar_saij": ar_saij, "br_tcu": br_tcu, "us_courts": us_courts, "jm_supreme": jm_supreme, "pr_tspr": pr_tspr, "sv_corrupcion": sv_corrupcion, "us_doj": us_doj, "co_registers": co_registers, "pe_oece": pe_oece, "uy_casacion": uy_casacion}.get(sid)
    try:
        fn() if fn else wp_pdfs(sid)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("stopped early:", repr(e)[:300])
    finally:
        for st in OPEN:
            st.close()
