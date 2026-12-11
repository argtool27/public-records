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
            if 400 <= getattr(e, "code", 0) < 500:
                return ""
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


def js(u):
    try:
        return json.loads(get(u) or "{}")
    except ValueError:
        return {}


def main():
    A = B + "api/endpoints/"
    lst = js(A + "entidades-financieras.php?action=list")
    ents = [(e.get("codigo"), e.get("nombre")) for e in lst.get("entidades") or [] if e.get("codigo")]
    print(len(ents), "institutions listed;", (lst.get("fecha_actualizacion") or {}).get("texto"))
    rows = []
    for code, name in ents:
        r = {"code": code, "name": name, "url": f"{B}entidades-financieras/?bco={code}", "fetched": now(), "as_of": (lst.get("fecha_actualizacion") or {}).get("texto"),
             "detail": js(f"{A}entidades-financieras.php?action=detail&bco={code}").get("entidad") or {}}
        for key, page in (("shareholders", "accionistas"), ("directors", "directivos"), ("auditors", "auditores"), ("customer_officers", "responsables")):
            d = js(f"{A}entidades-financieras-{page}.php?bco={code}")
            if not d.get("success"):
                d = js(f"{A}entidades-financieras-{page}.php?entidad={code}")
            r[key] = d.get(page) if isinstance(d.get(page), list) else {k: v for k, v in d.items() if k not in ("success", "valido", "tipo", "codigo")}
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
