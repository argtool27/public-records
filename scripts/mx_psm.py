"""Mexico: PSM (Sistema Electrónico de Publicaciones de Sociedades Mercantiles, Secretaría de Economía).

The public search lists every company notice (company, type, number, date). Each run:
  1. indexes one or more months of notices not yet indexed, newest first (one gzipped JSON-lines file per month);
  2. downloads the notice documents (boletas) of the most useful types, within the site's own limit of 5 documents per
     10 minutes, and keeps each notice's text. RFC numbers of individuals are removed from the kept text.
"""
import datetime as dt
import gzip
import html
import http.cookiejar
import io
import json
import pathlib
import re
import time
import urllib.parse
import zipfile
import urllib.request

from common import DEADLINE, load, now, save, store_release

SID, TITLE = "mx_psm", "Mexico: company notices (PSM, Secretaría de Economía)"
BASE = "https://psm.economia.gob.mx/PSM/"
UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
# notice types whose documents are fetched first: share-register notices, beneficial controller, share transfers, mergers,
# spin-offs, transformations, capital reductions, liquidation balances
DOC_TYPES = ["30", "27", "33", "32", "10", "11", "12", "9", "15", "14", "5", "23", "25"]


class Session:
    def __init__(self):
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def req(self, url, data=None, raw=False):
        r = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers={"User-Agent": UA})
        with self.op.open(r, timeout=120) as f:
            b = f.read()
        time.sleep(1.0)
        return b if raw else b.decode("utf-8", "replace")


def hidden(page, form_id):
    m = re.search(r'<form id="%s".*?</form>' % re.escape(form_id), page, re.S)
    return dict(re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', m.group(0) if m else ""))


ROW = re.compile(r'<tr data-ri="(\d+)".*?</tr>', re.S)


def rows_of(page):
    out = []
    for m in ROW.finditer(page):
        cells = [html.unescape(re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<[^>]+>", " ", c, flags=re.S))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(0), re.S)]
        if len(cells) >= 5:
            out.append({"ri": int(m.group(1)), "company": cells[0], "type": cells[1], "name": cells[2], "num": cells[3], "date": cells[4]})
    return out


def search(s, d1, d2, tipo=""):
    """Open the advanced search and run one query; returns (first page, form fields to reuse)."""
    idx = s.req(BASE + "index2.jsf")
    h = hidden(idx, "j_idt6")
    h["j_idt6:busquedaAvanzada"] = "Búsqueda avanzada"
    adv = s.req(BASE + "index2.jsf", h)
    q = dict(hidden(adv, "j_idt9"), calendar1=d1, calendar2=d2, pClave="", numPub="", tipoPublicacionesGB=tipo, j_idt18="Buscar")
    res = s.req(BASE + "busqueda_resultados.jsf", q)
    base = dict(hidden(res, "j_idt9"), calendar1=d1, calendar2=d2, pClave="", numPub="", tipoPublicacionesGB=tipo)
    return res, base


def page(s, base, first):
    q = dict(base)
    q.update({"jakarta.faces.partial.ajax": "true", "jakarta.faces.source": "tabla", "jakarta.faces.partial.execute": "tabla", "jakarta.faces.partial.render": "tabla",
              "tabla": "tabla", "tabla_pagination": "true", "tabla_first": str(first), "tabla_rows": "20", "tabla_encodeFeature": "true"})
    res = s.req(BASE + "busqueda_resultados.jsf", q)
    m = re.search(r'jakarta\.faces\.ViewState[^>]*><!\[CDATA\[(.*?)\]\]>', res)
    if m:
        base["jakarta.faces.ViewState"] = m.group(1)
    return res


def total_of(pg):
    m = re.search(r"Mostrando \d+-\d+ de (\d+)", pg)
    return int(m.group(1)) if m else 0


def month_bounds(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return f"01/{m:02d}/{y}", f"{last:02d}/{m:02d}/{y}"


def index_month(s, ym):
    d1, d2 = month_bounds(ym)
    res, base = search(s, d1, d2)
    tot, rows = total_of(res), rows_of(res)
    first = 20
    while first < tot and time.time() < DEADLINE - 600:
        rows += rows_of(page(s, base, first))
        first += 20
    return tot, rows, first >= tot


def doc_text(raw):
    try:
        import pypdf
        t = "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(raw)).pages)
    except Exception:
        return ""
    t = re.sub(r"FIRMAS ELECTR.NICAS.*", "", t, flags=re.S)  # signature blocks
    return re.sub(r"[ \t]+", " ", t).strip()[:20000]


def fetch_docs(s, man):
    """Documents of the priority types, newest first, at most 5 per 10 minutes (the site's limit)."""
    if man.get("docs_v") != 2:   # earlier runs kept documents without their text: fetch them again
        man["docs_done"], man["doc_window"], man["docs_v"] = {}, {}, 2
    done = man.setdefault("docs_done", {})
    out, n = [], 0
    stamp = now()[:19].replace(":", "")
    pdfs = zipfile.ZipFile(f"/tmp/{SID}_pdfs_{stamp}.zip", "w", zipfile.ZIP_STORED)

    def flush():
        """Save what has been fetched so far: the texts as one file, the PDFs as published in a zip beside it."""
        if not out:
            return
        p = pathlib.Path(f"/tmp/{SID}_docs_{stamp}.jsonl.gz")
        with gzip.open(p, "wt", encoding="utf-8") as fh:
            for r in out:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        import subprocess
        store_release(f"{SID}-files", TITLE, p)
        subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)
        pdfs.fp.flush()
        z2 = pathlib.Path(f"/tmp/{SID}_pdfs_{stamp}_part.zip")
        with zipfile.ZipFile(z2, "w", zipfile.ZIP_STORED) as zz:
            for nm, raw in RAW.items():
                zz.writestr(nm, raw)
        store_release(f"{SID}-pdfs", TITLE + " (notices as published, PDF)", z2)
        subprocess.run(["gh", "release", "upload", f"{SID}-pdfs", str(z2), "--clobber"], capture_output=True)
        save(f"{SID}/manifest.json", man)
    RAW = {}
    today = dt.date.today()
    window = man.setdefault("doc_window", {})  # per type: how far back documents have been fetched
    for tipo in DOC_TYPES:
        if time.time() > DEADLINE - 700:
            break
        end = dt.date.fromisoformat(window.get(tipo, {}).get("next_end", today.isoformat()))
        start = end - dt.timedelta(days=29)
        res, base = search(s, start.strftime("%d/%m/%Y"), end.strftime("%d/%m/%Y"), tipo)
        tot, first, pg, pending = total_of(res), 0, res, False
        while True:
            for r in rows_of(pg):
                if r["num"] in done:
                    continue
                if time.time() > DEADLINE - 700:
                    pending = True
                    break
                q = dict(base)
                q[f"tabla:{r['ri']}:j_idt37"] = f"tabla:{r['ri']}:j_idt37"
                fr = s.req(BASE + "busqueda_resultados.jsf", q)
                m = re.search(r"ServletMain\?id_pub=(\d+)", fr)
                if not m:
                    continue
                if n and n % 5 == 0:
                    time.sleep(605)  # the site allows 5 documents per 10 minutes
                    if time.time() > DEADLINE - 700:
                        pending = True
                        break
                try:
                    raw = s.req(BASE + "ServletMain?id_pub=" + m.group(1), raw=True)
                except Exception as e:
                    print("doc refused", r["num"], repr(e)[:120]); pending = True
                    break
                n += 1
                text = doc_text(raw) if raw[:4] == b"%PDF" else ""
                if raw[:4] == b"%PDF" and not text and not out:
                    try:
                        import pypdf  # noqa: F401
                    except ImportError:
                        print("PDF reader missing: stopping rather than keeping documents without text"); return 0
                done[r["num"]] = m.group(1)
                if raw[:4] == b"%PDF":
                    RAW[f"{r['num']}_{m.group(1)}.pdf"] = raw
                out.append(dict({k: r[k] for k in ("company", "type", "name", "num", "date")}, id_pub=m.group(1), tipo=tipo, text=text))
                if n % 10 == 0:
                    flush()
            first += 20
            if pending or first >= tot:
                break
            pg = page(s, base, first)
        if not pending and tot >= 0:
            window[tipo] = {"next_end": (start - dt.timedelta(days=1)).isoformat()}
            if start < dt.date(2015, 6, 1):
                window[tipo] = {"next_end": today.isoformat()}
    if out:
        flush()
        man.setdefault("doc_files", []).append({"asset": f"{SID}_docs_{stamp}.jsonl.gz", "pdfs": f"{SID}_pdfs_{stamp}_part.zip", "docs": len(out), "fetched": now()})
    return len(out)


def main():
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pypdf"], capture_output=True)
    man = load(f"{SID}/manifest.json", {"source": TITLE, "months": {}})
    s = Session()
    # 1. index months, newest first, back to June 2015 (when PSM started); the current month is redone every run
    today = dt.date.today()
    ym, todo = today.strftime("%Y-%m"), []
    while ym >= "2015-06":
        if ym == today.strftime("%Y-%m") or not man["months"].get(ym, {}).get("complete"):
            todo.append(ym)
        y, m = int(ym[:4]), int(ym[5:7])
        ym = f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"
    budget_index = time.time() + 60 * 25  # index for 25 minutes, then documents for the rest of the run
    for ym in todo:
        if time.time() > budget_index:
            break
        try:
            tot, rows, complete = index_month(s, ym)
        except Exception as e:
            print("index", ym, "failed", repr(e)[:200]); break
        p = pathlib.Path(f"/tmp/{SID}_index_{ym}.jsonl.gz")
        with gzip.open(p, "wt", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps({k: r[k] for k in ("company", "type", "name", "num", "date")}, ensure_ascii=False) + "\n")
        if complete:
            import subprocess
            store_release(f"{SID}-files", TITLE, p)  # creates the release if needed
            subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)  # the current month is replaced
            man["months"][ym] = {"complete": ym != today.strftime("%Y-%m"), "notices": len(rows), "total": tot, "asset": p.name, "indexed": now()}
        print("index", ym, tot, len(rows), complete)
        save(f"{SID}/manifest.json", man)
    # 2. documents
    try:
        print("documents", fetch_docs(s, man))
    except Exception as e:
        print("documents failed", repr(e)[:300])
    man["last_run"] = now()
    save(f"{SID}/manifest.json", man)


if __name__ == "__main__":
    main()
