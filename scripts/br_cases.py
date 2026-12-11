"""Brazil: official documents on two corporate cases, kept with their text.

Americanas S.A. (accounting fraud disclosed January 2023): the Chamber of Deputies' inquiry committee (CPIAMERI: requests,
reports, meeting records) and the securities regulator's published decisions, settlement opinions and notices.
Banco Master (liquidated by the central bank, November 2025): central bank acts and communiqués, and bills, requests and
oversight proposals in the Chamber of Deputies.
"""
import gzip, html, io, json, pathlib, re, subprocess, sys, time, urllib.parse, urllib.request
from common import DEADLINE, load, now, save, store_release

SID, TITLE = "br_cases", "Brazil: Americanas and Banco Master case documents (CVM, central bank, Congress)"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)", "Accept": "application/json, text/html, */*"}
CAM = "https://dadosabertos.camara.leg.br/api/v2"
MASTER = ["Banco Master", "Vorcaro", "Will Financeira", "Letsbank", "Master Corretora", "Reag", "Banco Pleno", "Compliance Zero"]


def get(u, raw=False, tries=3):
    for i in range(tries):
        try:
            time.sleep(0.6)
            b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
            return b if raw else b.decode("utf-8", "replace")
        except Exception as e:
            if getattr(e, "code", 0) in (403, 404, 429):
                return b"" if raw else ""
            time.sleep(4 * (i + 1))
    return b"" if raw else ""


def strip(h):
    return re.sub(r"[ \t\r\f]+", " ", html.unescape(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", h or "", flags=re.S))).strip()


def pdf_text(u):
    b = get(u, raw=True)
    if b[:4] != b"%PDF":
        return ""
    try:
        import pypdf
        return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(b)).pages)[:400000]
    except Exception:
        return ""


def bcb(out):
    seen = set()
    for term in MASTER:
        start = 0
        while True:
            q = urllib.parse.quote(f'ContentType:normativo AND contentSource:normativos AND "{term}"')
            j = json.loads(get(f"https://www.bcb.gov.br/api/search/app/normativos/buscanormativos?querytext={q}&rowlimit=50&startrow={start}&sortlist=Data1OWSDATE:descending") or "{}")
            rows = j.get("Rows") or []
            for r in rows:
                tipo, num = r.get("TipodoNormativoOWSCHCS", ""), str(int(float(r.get("NumeroOWSNMBR") or 0)))
                if (tipo, num) in seen:
                    continue
                seen.add((tipo, num))
                c = {}
                for ep, t in (("exibenormativo", tipo), ("exibeoutrasnormas", tipo.upper()), ("exibeoutrasnormas", tipo)):
                    d = json.loads(get(f"https://www.bcb.gov.br/api/conteudo/app/normativos/{ep}?p1={urllib.parse.quote(t)}&p2={num}") or "{}")
                    if d.get("conteudo"):
                        c = d["conteudo"][0]; break
                text = strip(c.get("Texto") or "") or strip(r.get("AssuntoNormativoOWSMTXT", ""))
                out.append({"case": "Banco Master", "source": "Banco Central do Brasil", "kind": tipo, "date": (r.get("data") or "")[:10], "title": f"{r.get('title', '')}: {strip(r.get('AssuntoNormativoOWSMTXT', ''))[:240]}",
                            "url": f"https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo={urllib.parse.quote(tipo)}&numero={num}", "text": text, "term": term})
            start += 50
            if len(rows) < 50 or start > 400:
                break
    print("bcb", len(out))


def camara_props(out, case, keywords, years, extra=None):
    ids = {}
    for kw in keywords:
        for y in years:
            page = 1
            while page < 30:
                j = json.loads(get(f"{CAM}/proposicoes?keywords={urllib.parse.quote(kw)}&ano={y}&itens=100&pagina={page}&ordem=ASC&ordenarPor=id") or "{}")
                for p in j.get("dados") or []:
                    ids[p["id"]] = p
                if not any(l.get("rel") == "next" for l in j.get("links") or []):
                    break
                page += 1
    for pid, p in (extra or {}).items():
        ids.setdefault(pid, p)
    n = 0
    for pid, p in ids.items():
        if time.time() > DEADLINE:
            break
        em = p.get("ementa") or ""
        if case == "Americanas" and not re.search(r"Americanas S\.?\s?/?A|CPIAMERI|lojas americanas|empresa Americanas", em, re.I) and pid not in (extra or {}):
            continue
        d = (json.loads(get(f"{CAM}/proposicoes/{pid}") or "{}").get("dados")) or {}
        u = d.get("urlInteiroTeor") or ""
        text = pdf_text(u) if u else ""
        out.append({"case": case, "source": "Câmara dos Deputados", "kind": d.get("descricaoTipo") or p.get("siglaTipo", ""), "date": (p.get("dataApresentacao") or "")[:10],
                    "title": f"{p.get('siglaTipo', '')} {p.get('numero', '')}/{p.get('ano', '')}: {em[:260]}", "url": f"https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao={pid}", "file": u,
                    "text": (em + "\n\n" + text).strip(), "status": ((d.get("statusProposicao") or {}).get("descricaoSituacao") or "")})
        n += 1
    print("camara", case, n)


def cpi_events(out):
    """Meetings of the Americanas inquiry committee, with the requests on each agenda."""
    extra = {}
    j = json.loads(get(f"{CAM}/orgaos/539426/eventos?dataInicio=2023-01-01&dataFim=2024-06-30&itens=100") or "{}")
    for ev in j.get("dados") or []:
        pauta = (json.loads(get(f"{CAM}/eventos/{ev['id']}/pauta") or "{}").get("dados")) or []
        items = []
        for it in pauta:
            pr = it.get("proposicao_") or {}
            if pr.get("id"):
                extra[pr["id"]] = {"id": pr["id"], "siglaTipo": pr.get("siglaTipo", ""), "numero": pr.get("numero", ""), "ano": pr.get("ano", ""), "ementa": pr.get("ementa", ""), "dataApresentacao": ev.get("dataHoraInicio", "")}
            items.append(f"{it.get('titulo', '')}: {pr.get('ementa', '')} [{it.get('situacaoItem', '')}]")
        out.append({"case": "Americanas", "source": "Câmara dos Deputados", "kind": "Inquiry committee meeting", "date": (ev.get("dataHoraInicio") or "")[:10],
                    "title": f"CPI Americanas, {(ev.get('dataHoraInicio') or '')[:10]}: {(ev.get('descricao') or '')[:220]}", "url": f"https://www.camara.leg.br/evento-legislativo/{ev['id']}",
                    "text": (ev.get("descricao") or "") + "\n\n" + "\n".join(items)})
    print("cpi events", len(j.get("dados") or []), "agenda proposals", len(extra))
    return extra


def cvm(out, terms):
    """Minutes of the CVM board's decisions (conteudo.cvm.gov.br/decisoes) that name a case, with their annexed documents."""
    B = "https://conteudo.cvm.gov.br"
    idx = get(B + "/decisoes/index.html")
    pages = set(re.findall(r'href="(/decisoes/20\d\d/\d{8}_R\d+\.html)"', idx))
    for y in dict.fromkeys(re.findall(r'href="(/decisoes/[^"]*?(?:202[3-6])[^"]*?\.html)"', idx)):
        if not re.search(r"\d{8}_R", y):
            pages |= set(re.findall(r'href="(/decisoes/20\d\d/\d{8}_R\d+\.html)"', get(B + y)))
    for y in (2023, 2024, 2025, 2026):
        for u in (f"/decisoes/{y}/index.html", f"/decisoes/index.html?ano={y}", f"/decisoes/pesquisa/pesquisa.html?ano={y}"):
            pages |= set(re.findall(r'href="(/decisoes/20\d\d/\d{8}_R\d+\.html)"', get(B + u)))
    n = 0
    print("cvm meeting pages", len(pages))
    for pg in sorted(pages, reverse=True):
        if time.time() > DEADLINE:
            break
        h = get(B + pg)
        txt = strip(h)
        d = re.search(r"/(\d{4})(\d\d)(\d\d)_R", pg); date = f"{d.group(1)}-{d.group(2)}-{d.group(3)}" if d else ""
        for case, pat in terms.items():
            if not re.search(pat, txt, re.I):
                continue
            # the items of the meeting that name the case, and the annexes linked from them
            parts = [x for x in re.split(r"(?=<h[1-4][^>]*>)", h) if re.search(pat, strip(x), re.I)] or [h]
            body = "\n\n".join(strip(x) for x in parts)[:300000]
            out.append({"case": case, "source": "CVM", "kind": "CVM board decision (meeting minutes)", "date": date, "title": f"CVM board meeting of {date}: items naming {case}", "url": B + pg, "text": body}); n += 1
            for a in dict.fromkeys(re.findall(r'href="([^"]+\.pdf)"', "".join(parts))):
                au = a if a.startswith("http") else B + (a if a.startswith("/") else "/decisoes/" + a)
                t = pdf_text(au)
                if t:
                    out.append({"case": case, "source": "CVM", "kind": "CVM document annexed to a board decision", "date": date, "title": f"{urllib.parse.unquote(au.rsplit('/', 1)[-1])[:140]} (CVM board meeting {date})", "url": au, "text": t}); n += 1
    print("cvm", n)


def cvm_site(out, terms):
    """CVM's own site search (gov.br/cvm, the site's JSON interface): notices and published files that name a case."""
    n = 0
    hdr = dict(UA, Accept="application/json")
    for case, (q, pat) in terms.items():
        seen, start = set(), 0
        while start < 1500 and time.time() < DEADLINE:
            try:
                time.sleep(0.6)
                j = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://www.gov.br/cvm/pt-br/++api++/@search?SearchableText={urllib.parse.quote(q)}&b_size=100&b_start={start}&sort_on=effective&sort_order=descending&metadata_fields=effective", headers=hdr), timeout=60).read())
            except Exception as e:
                print("cvm search", case, repr(e)[:160]); break
            items = j.get("items") or []
            for it in items:
                u = it.get("@id", "")
                if not u or u in seen:
                    continue
                seen.add(u)
                title, desc, typ, date = it.get("title") or "", it.get("description") or "", it.get("@type") or "", (it.get("effective") or "")[:10]
                if typ == "File" or u.lower().endswith(".pdf"):
                    text = pdf_text(u if u.lower().endswith(".pdf") and "/@@" in u else u + "/@@download/file") or pdf_text(u)
                    kind = "CVM document"
                else:
                    text = strip(get(u))[:200000]; kind = "CVM notice"
                if re.search(pat, f"{title} {desc} {text}", re.I):
                    out.append({"case": case, "source": "CVM", "kind": kind, "date": date, "title": (title or u.rsplit("/", 1)[-1])[:300], "url": u, "text": (desc + "\n\n" + text).strip()}); n += 1
            start += 100
            if len(items) < 100:
                break
        print("cvm site", case, len(seen))
    # documents known from the regulator's own notices (settlement-committee opinions and a board decision on Americanas)
    for u, title, date in (("https://www.gov.br/cvm/pt-br/assuntos/noticias/anexos/2026/20261027-pas-cvm-19957-017900-2024-09-parecer-comite-termo-de-compromisso.pdf", "CVM settlement committee opinion, PAS 19957.017900/2024-09 (former Americanas employee, insider trading)", "2026-10-27"),
                           ("https://www.gov.br/cvm/pt-br/assuntos/noticias/anexos/2026/20260623-pas-cvm-19957-000946-2023-08-parecer-do-comite-de-termo-de-compromisso.pdf", "CVM settlement committee opinion, PAS 19957.000946/2023-08 (Americanas share sales by insiders)", "2026-06-23"),
                           ("https://www.gov.br/cvm/pt-br/assuntos/noticias/anexos/2024/20240326_PAS_CVM_19957_003980_2023_26_parecer_do_comite_de_termo_de_compromisso.pdf", "CVM settlement committee opinion, PAS 19957.003980/2023-26 (Americanas: former CEO and investor-relations director)", "2024-03-26"),
                           ("https://conteudo.cvm.gov.br/export/sites/cvm/decisoes/anexos/2025/20250617/3244_25.pdf", "CVM board decision annex 3244/25 (auditors' appeal on access to the Americanas sanctioning cases)", "2025-06-17")):
        if not any(r["url"] == u for r in out):
            t = pdf_text(u)
            if t:
                out.append({"case": "Americanas", "source": "CVM", "kind": "CVM document", "date": date, "title": title, "url": u, "text": t}); n += 1
    print("cvm site kept", n)


def senado(out, case, terms, pat):
    """Senate bills, requests and other processes that name a case (Senate open data, process search), with full text."""
    seen, n = set(), 0
    for term in terms:
        rows = json.loads(get(f"https://legis.senado.leg.br/dadosabertos/processo?termo={urllib.parse.quote(term)}") or "[]")
        for r in rows if isinstance(rows, list) else []:
            if r.get("id") in seen or not re.search(pat, json.dumps(r, ensure_ascii=False), re.I):
                continue
            seen.add(r.get("id"))
            u = r.get("urlDocumento") or r.get("urlInteiroTeor") or ""
            text = pdf_text(u) if u.lower().endswith(".pdf") or "sdleg-getter" in u else ""
            out.append({"case": case, "source": "Senado Federal", "kind": r.get("tipoDocumento") or "Process", "date": (r.get("dataApresentacao") or "")[:10],
                        "title": f"{r.get('identificacao', '')}: {(r.get('ementa') or '')[:260]}", "file": u,
                        "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{r.get('codigoMateria')}" if r.get("codigoMateria") else "https://www25.senado.leg.br/",
                        "text": ((r.get("ementa") or "") + "\n\n" + text).strip(), "status": r.get("situacaoAtual") or "", "author": r.get("autoria") or "",
                        "fields": {k: v for k, v in r.items() if k != "ementa"}})
            n += 1
    print("senado", case, n)


def plone(out, base, source, case, queries, pat, limit=600):
    """A government Plone site's own search (its JSON interface): pages and files that name a case, with their text."""
    hdr = dict(UA, Accept="application/json")
    seen, n = set(), 0
    for q in queries:
        start = 0
        while start < limit and time.time() < DEADLINE:
            try:
                time.sleep(0.8)
                j = json.loads(urllib.request.urlopen(urllib.request.Request(f"{base}/++api++/@search?SearchableText={urllib.parse.quote(q)}&b_size=50&b_start={start}&sort_on=effective&sort_order=descending&metadata_fields=effective&metadata_fields=Subject", headers=hdr), timeout=60).read())
            except Exception as e:
                print(source, "search", q, repr(e)[:160]); break
            items = j.get("items") or []
            for it in items:
                u = it.get("@id", "")
                if not u or u in seen:
                    continue
                seen.add(u)
                title, desc, typ, date = it.get("title") or "", it.get("description") or "", it.get("@type") or "", (it.get("effective") or "")[:10]
                if typ == "File" or u.lower().endswith(".pdf"):
                    text, kind = pdf_text(u + "/@@download/file") or pdf_text(u), f"{source} document"
                else:
                    text, kind = strip(get(u))[:200000], f"{source} page"
                if re.search(pat, f"{title} {desc} {text}", re.I):
                    out.append({"case": case, "source": source, "kind": kind, "date": date, "title": (title or u.rsplit("/", 1)[-1])[:300], "url": u,
                                "text": (desc + "\n\n" + text).strip(), "subjects": it.get("Subject") or []})
                    n += 1
            start += 50
            if len(items) < 50:
                break
    print(source, case, "kept", n, "of", len(seen))


def main():
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pypdf"], capture_output=True)
    out = []
    for fn in (lambda: bcb(out), lambda: camara_props(out, "Americanas", ["Americanas"], [2023, 2024, 2025, 2026], cpi_events(out)), lambda: camara_props(out, "Banco Master", ["Banco Master", "Vorcaro"], [2025, 2026]),
               lambda: cvm_site(out, {"Americanas": ("Americanas", r"Americanas"), "Banco Master": ("Banco Master", r"Banco Master|Vorcaro")}),
               lambda: cvm(out, {"Americanas": r"Americanas S\.?\s?/?A|Lojas Americanas", "Banco Master": r"Banco Master|Vorcaro"}),
               lambda: senado(out, "Banco Master", ["Banco Master", "Vorcaro", "Will Financeira", "Compliance Zero"], r"Banco Master|Vorcaro|Will Financeira|Compliance Zero"),
               lambda: senado(out, "Americanas", ["Americanas"], r"Americanas S\.?\s?/?A|Lojas Americanas|empresa Americanas"),
               lambda: plone(out, "https://www.mpf.mp.br", "Ministério Público Federal", "Banco Master", ["Banco Master", "Vorcaro", "Compliance Zero"], r"Banco Master|Vorcaro|Compliance Zero"),
               lambda: plone(out, "https://www.mpf.mp.br", "Ministério Público Federal", "Lava Jato", ["Lava Jato denúncia", "Lava Jato acordo de colaboração", "Lava Jato acordo de leniência", "Odebrecht", "Lava Jato sentença", "Lava Jato devolução recursos Petrobras"], r"Lava Jato|Odebrecht|Petrobras", limit=1500)):
        try:
            fn()
        except Exception as e:
            print("failed", repr(e)[:300])
    p = pathlib.Path(f"/tmp/{SID}_documents.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    store_release(f"{SID}-files", TITLE, p)
    subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)
    import collections
    c = collections.Counter((r["case"], r["source"]) for r in out)
    save(f"{SID}/manifest.json", {"source": TITLE, "documents": len(out), "by": {f"{a} / {b}": n for (a, b), n in c.items()}, "with_text": sum(1 for r in out if len(r["text"]) > 500), "asset": p.name, "last_run": now()})
    print(c)


if __name__ == "__main__":
    main()
