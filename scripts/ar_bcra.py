"""Argentina: the central bank's public pages on each financial institution (BCRA, Entidades Financieras):
shareholders with their share of capital and votes, directors and officers, external auditors and the officers
responsible for customer service. One record per institution, stored as ar_bcra_entidades.jsonl.gz."""
import gzip, html, json, pathlib, re, time, urllib.parse, urllib.request
from common import now, store_release

SID, TITLE = "ar_bcra", "Argentina: financial institutions, their shareholders, directors and auditors (BCRA)"
B = "https://www.bcra.gob.ar/"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
PAGES = {"shareholders": "entidades-financieras-accionistas", "directors": "entidades-financieras-directivos", "auditors": "entidades-financieras-auditores",
         "customer_officers": "entidades-financieras-responsables"}


def get(u):
    for i in range(3):
        try:
            time.sleep(1.0)
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read().decode("utf-8", "replace")
        except Exception as e:
            if getattr(e, "code", 0) in (403, 429):
                raise
            time.sleep(5 * (i + 1))
    return ""


cell = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def tables(h):
    out = []
    for t in re.findall(r"(?is)<table.*?</table>", h):
        rows = [[cell(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?is)<tr.*?</tr>", t)]
        rows = [r for r in rows if any(r)]
        if len(rows) > 1:
            out.append(rows)
    return out


def main():
    h = get(B + "entidades-financieras/")
    sel = re.search(r"""(?is)<select[^>]*(?:name|id)=["']?bco\b.*?</select>""", h)
    ents = [(v, cell(n)) for v, n in re.findall(r"""(?is)<option[^>]*value=["']?(\d{3,6})["']?[^>]*>(.*?)(?:</option>|(?=<option)|$)""", sel.group(0) if sel else h)]
    ents = list(dict.fromkeys(ents))
    if not ents:
        i = h.find("bco"); print("no options; context:", re.sub(r"\s+", " ", h[max(0, i - 200):i + 600]))
    print(len(ents), "institutions listed; page bytes", len(h))
    rows = []
    for code, name in ents:
        r = {"code": code, "name": name, "url": f"{B}entidades-financieras/?bco={code}", "fetched": now()}
        for key, page in PAGES.items():
            q = urllib.parse.urlencode({("entidad" if key == "customer_officers" else "bco"): code, "nom": name})
            hh = get(f"{B}{page}/?{q}")
            r[key] = tables(hh)
            m = re.search(r"Informaci[oó]n actualizada a[^<]{0,60}", hh)
            if m:
                r["as_of"] = cell(m.group(0))
        main_page = get(r["url"])
        r["facts"] = [t for t in tables(main_page)][:4]
        rows.append(r)
    p = pathlib.Path("/tmp/ar_bcra_entidades.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if rows:
        store_release(f"{SID}-files", TITLE, p)
    print(len(rows), "institutions;", sum(1 for r in rows if r["shareholders"]), "with shareholders;", sum(1 for r in rows if r["directors"]), "with directors")
    if rows:
        print(json.dumps({k: (v[:1] if isinstance(v, list) else v) for k, v in rows[0].items()}, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
