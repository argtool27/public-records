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
                d = json.loads(get(f"https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1={urllib.parse.quote(tipo)}&p2={num}") or "{}")
                c = (d.get("conteudo") or [{}])[0]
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


def cvm(out, term, case):
    seen, n = set(), 0
    for start in range(0, 400, 20):
        h = get(f"https://www.gov.br/cvm/pt-br/search?SearchableText={urllib.parse.quote(term)}&b_start:int={start}")
        links = [u for u in dict.fromkeys(re.findall(r'href="(https://www\.gov\.br/cvm/pt-br/[^"#?]+)"', h)) if "/assuntos/noticias/" in u and not u.endswith(("/noticias", "/noticias/"))]
        new = [u for u in links if u not in seen]
        if not new:
            break
        for u in new:
            seen.add(u)
            if time.time() > DEADLINE:
                return
            if u.lower().endswith(".pdf"):
                text = pdf_text(u); title = urllib.parse.unquote(u.rsplit("/", 1)[-1]); date = (re.search(r"/(20\d\d)(\d\d)(\d\d)", u) or [None, "", "", ""])
                date = "-".join(date[1:4]) if date[1] else ""
                kind = "CVM document"
            else:
                pg = get(u)
                m = re.search(r"<h1[^>]*>(.*?)</h1>", pg, re.S); title = strip(m.group(1)) if m else u.rsplit("/", 1)[-1]
                body = pg[pg.find('id="content-core"'):] if 'id="content-core"' in pg else pg
                text = strip(body[:200000]); dm = re.search(r"Publicado em\s*</span>\s*<span[^>]*>\s*(\d\d)/(\d\d)/(\d{4})", pg) or re.search(r"(\d\d)/(\d\d)/(\d{4})", strip(pg[:6000]))
                date = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}" if dm else ""
                kind = "CVM notice"
                for a in dict.fromkeys(re.findall(r'href="(https://www\.gov\.br/cvm/pt-br/[^"#?]+\.pdf)', body)):
                    if a not in seen:
                        seen.add(a); t = pdf_text(a)
                        if t and re.search(term, t, re.I):
                            out.append({"case": case, "source": "CVM", "kind": "CVM document", "date": date, "title": f"{title}: annex {urllib.parse.unquote(a.rsplit('/', 1)[-1])[:120]}", "url": a, "text": t}); n += 1
            if text and re.search(term, text + title, re.I):
                out.append({"case": case, "source": "CVM", "kind": kind, "date": date, "title": title[:300], "url": u, "text": text}); n += 1
    print("cvm", term, n)


def main():
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pypdf"], capture_output=True)
    out = []
    for fn in (lambda: bcb(out), lambda: camara_props(out, "Americanas", ["Americanas"], [2023, 2024, 2025, 2026], cpi_events(out)), lambda: camara_props(out, "Banco Master", ["Banco Master", "Vorcaro"], [2025, 2026]),
               lambda: cvm(out, "Americanas", "Americanas"), lambda: cvm(out, "Banco Master", "Banco Master")):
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
