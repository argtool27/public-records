"""Paraguay: company notices in the Gaceta Oficial (gacetaoficial.gov.py), section "Avisos y Anuncios".

Each gazette's notices section is one PDF: company formations, transfers of quotas, share issues, assemblies, changes of
statutes, dissolutions. The text of each is kept, by year, newest first; the build reads the people out of the notices.
"""
import gzip, html, io, json, pathlib, re, subprocess, sys, time, urllib.parse, urllib.request
import datetime as dt
from common import DEADLINE, load, now, save, store_release

SID, TITLE = "py_gaceta", "Paraguay: Gaceta Oficial, notices section (company notices)"
G = "https://www.gacetaoficial.gov.py"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}


def get(u, data=None, tries=3):
    for i in range(tries):
        try:
            time.sleep(1.0)
            r = urllib.request.urlopen(urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers=UA), timeout=120)
            return r.read()
        except Exception as e:
            code = getattr(e, "code", 0)
            if code in (403, 429):
                raise
            if code == 404:
                return b""
            time.sleep(5 * (i + 1))
    return b""


def gazettes(year):
    """Ids of every gazette of a year, from the site's own search by year."""
    ids, off = [], 0
    while True:
        b = get(f"{G}/index/buscarGacetas?offset={off}&max=10&numero=&fecha=&anho={year}").decode("utf-8", "replace")
        new = [int(x) for x in re.findall(r"/index/detalle_publicacion/(\d+)", b)]
        new = [x for x in dict.fromkeys(new) if x not in ids]
        if not new:
            return ids
        ids += new; off += 10
        if time.time() > DEADLINE:
            return None


def notices(gid):
    b = get(f"{G}/index/detalle_publicacion/{gid}").decode("utf-8", "replace")
    t = html.unescape(re.sub(r"<[^>]+>", " ", b))
    m = re.search(r"Gaceta N°\s*(\d+).{0,80}?(\d{2})/(\d{2})/(\d{4})", t, re.S)
    num, date = (m.group(1), f"{m.group(4)}-{m.group(3)}-{m.group(2)}") if m else ("", "")
    i = b.find('id="avisos"')
    docs = list(dict.fromkeys(re.findall(r"/index/getDocumento/(\d+)", b[i:] if i >= 0 else "")))
    out = []
    for d in docs:
        raw = get(f"{G}/index/getDocumento/{d}")
        if raw[:4] != b"%PDF":
            continue
        try:
            import pypdf
            txt = "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(raw)).pages)
        except Exception as e:
            txt = ""
        out.append({"gazette": gid, "num": num, "date": date, "doc": int(d), "url": f"{G}/index/getDocumento/{d}", "chars": len(txt), "text": txt})
    return out, date


def main():
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pypdf"], capture_output=True)
    man = load(f"{SID}/manifest.json", {"source": TITLE, "years": {}})
    for year in range(dt.date.today().year, 1989, -1):
        y = man["years"].setdefault(str(year), {})
        if y.get("v") != 2:   # earlier runs saved gazettes without their text
            y.clear()
        if y.get("complete") and year != dt.date.today().year:
            continue
        if time.time() > DEADLINE:
            break
        ids = gazettes(year)
        if ids is None:
            break
        p = pathlib.Path(f"/tmp/{SID}_{year}.jsonl.gz")
        rows = []
        if y.get("done"):
            subprocess.run(["gh", "release", "download", f"{SID}-files", "-p", p.name, "-D", "/tmp", "--clobber"], capture_output=True)
            if p.exists():
                rows = [json.loads(l) for l in gzip.open(p, "rt", encoding="utf-8")]
        done = set(y.get("done") or [])
        for gid in ids:
            if gid in done:
                continue
            if time.time() > DEADLINE:
                break
            try:
                got, _ = notices(gid)
            except Exception as e:
                print("stopped", year, gid, repr(e)[:200]); break
            if got and not any(r["chars"] for r in got):
                print("no text read from", gid, "- stopping (PDF reader missing?)"); break
            rows += got; done.add(gid)
        with gzip.open(p, "wt", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        store_release(f"{SID}-files", TITLE, p)
        subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)
        full = len(done) >= len(ids)
        man["years"][str(year)] = {"v": 2, "complete": full, "gazettes": len(ids), "done": sorted(done) if not full or year == dt.date.today().year else [], "with_text": sum(1 for r in rows if r["chars"] > 500), "asset": p.name, "updated": now()}
        save(f"{SID}/manifest.json", man)
        print(year, len(ids), len(done), len(rows), man["years"][str(year)]["with_text"])
        if not full:
            break
    man["last_run"] = now(); save(f"{SID}/manifest.json", man)


if __name__ == "__main__":
    main()
