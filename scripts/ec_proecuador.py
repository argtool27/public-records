"""Ecuador: PRO ECUADOR exporter directory ("MIPYME al mundo", sgrn.proecuadorb2b.com.ec), the public catalogue of
Ecuadorian exporters published by the export promotion institute: RUC, legal name, trade name, company type, size,
province, city, website, social networks, sectors and the products each exporter lists. Contact details (the site
offers a message form only) are not collected. Stores data/ec_proecuador/exporters.jsonl.gz; every exporter ever seen
is kept with the date it was last seen. Usage: python3 ec_proecuador.py
"""
import gzip
import html
import json
import re
import sys

from common import DATA, Stop, get, load, now, save

BASE = "http://sgrn.proecuadorb2b.com.ec"
SID = "ec_proecuador"
LABELS = {"RUC": "ruc", "RAZÓN SOCIAL": "name", "NOMBRE COMERCIAL": "trade_name", "TIPO DE EMPRESA": "type",
          "TAMAÑO": "size", "PROVINCIA": "province", "CIUDAD": "city", "PÁGINA WEB": "web", "REDES SOCIALES": "social"}


def clean(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


def listing():
    """Every exporter card: (id, name, brand, subsectors). Follows page links if the site paginates."""
    seen, out, urls, done = set(), [], [BASE + "/MIPYME/Exportador/SearchResults"], set()
    while urls:
        u = urls.pop(0)
        if u in done:
            continue
        done.add(u)
        page = get(u, pause=2).decode("utf-8", "replace")
        n = 0
        for card in re.findall(r'(?s)<div class="resultado".*?ver mas', page):
            m = re.search(r'Exportador/Details/([^"]+)">([^<]*)</a>', card)
            if not m or m[1] in seen:
                continue
            seen.add(m[1]); n += 1
            brand = re.search(r'font-size:12px;">([^<]*)</p>', card)
            sub = re.search(r'class="subsector">([^<]*)</p>', card)
            out.append({"id": m[1], "name": clean(m[2]), "brand": clean(brand[1]) if brand else "",
                        "subsectors": [s.strip() for s in clean(sub[1]).split(",") if s.strip()] if sub else []})
        for link in re.findall(r'href="([^"]*SearchResults[^"]*(?:page|Page|pagina)[^"]*)"', page):
            urls.append(html.unescape(link if link.startswith("http") else BASE + link))
        print(f"{u[-60:]}: {n} new cards, {len(out)} so far")
    return out


def details(eid):
    page = get(f"{BASE}/MIPYME/Exportador/Details/{eid}", pause=1.5).decode("utf-8", "replace")
    r = {}
    for lab, key in LABELS.items():
        m = re.search(r'<td><strong>' + re.escape(lab) + r'</strong></td>\s*<td>(.*?)</td>', page, re.S)
        if m:
            v = clean(m[1])
            if key == "social":
                v = sorted(set(re.findall(r'href="(https?://[^"]+)"', m[1]))) or ([v] if v else [])
            elif key == "web":
                w = re.search(r'href="([^"]+)"', m[1])
                v = w[1] if w else v
            r[key] = v
    r["products"] = []
    for pid, pname in re.findall(r'Producto/Details/([^"]+)">([^<]*)</a>', page):
        name = clean(pname)
        if name and name not in r["products"]:
            r["products"].append(name)
    return r


def main():
    man = load(f"{SID}/manifest.json", {"source": "Ecuador: PRO ECUADOR exporter directory (MIPYME al mundo)", "url": BASE + "/MIPYME/Exportador/Index"})
    path = DATA / SID / "exporters.jsonl.gz"
    have = {}
    if path.exists():
        for line in gzip.open(path, "rt", encoding="utf-8"):
            r = json.loads(line); have[r["id"]] = r
    cards = listing()
    print(f"{len(cards)} exporters listed")
    today = now()[:10]
    n = 0
    try:
        # details for new exporters first, then refresh the oldest
        order = sorted(cards, key=lambda c: (c["id"] in have, have.get(c["id"], {}).get("fetched", "")))
        for c in order:
            r = dict(have.get(c["id"], {}))
            r.update(c)
            try:
                r.update(details(c["id"]))
            except Stop:
                raise
            except Exception as e:
                print("details", c["id"], str(e)[:100]); continue
            r["url"] = f"{BASE}/MIPYME/Exportador/Details/{c['id']}"
            r["fetched"] = now(); r["last_seen"] = today
            have[c["id"]] = r; n += 1
    except Stop as e:
        print("stopped:", e)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in sorted(have.values(), key=lambda r: r["name"]):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    man.update({"last_run": now(), "items": len(have), "listed": len(cards)})
    save(f"{SID}/manifest.json", man)
    print(f"{SID}: {n} detail pages read, {len(have)} exporters held")


if __name__ == "__main__":
    main()
