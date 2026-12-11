"""Keep the text of every post and page a WordPress site publishes (press releases, case pages), through its public
WordPress API (wp-json/wp/v2/posts and pages). Stores data/<source>/posts.jsonl.gz: id, type, date, link, title, text
(HTML removed), categories. Re-read in full each run; posts no longer online are kept. Usage: python3 wp_posts.py <source_id>
"""
import gzip
import html
import json
import re
import sys
import urllib.parse

from common import DATA, Stop, get, load, now, save

SOURCES = {
    "gt_cicig": ("https://www.cicig.org", "Guatemala: CICIG (International Commission against Impunity in Guatemala, 2007-2019) case pages, press releases and reports"),
    "gy_mnr": ("https://mnr.gov.gy", "Guyana: Ministry of Natural Resources press releases and pages (crude oil lifts and payments, licences, Stabroek Block)"),
}


def text_of(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h or "")
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</tr>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", t)).strip()


def main(sid):
    base, title = SOURCES[sid]
    man = load(f"{sid}/manifest.json", {"source": title})
    path = DATA / sid / "posts.jsonl.gz"
    have = {}
    if path.exists():
        for line in gzip.open(path, "rt", encoding="utf-8"):
            r = json.loads(line); have[f"{r['type']}:{r['id']}"] = r
    cats = {}
    try:
        for page in range(1, 20):
            items = json.loads(get(f"{base}/wp-json/wp/v2/categories?" + urllib.parse.urlencode({"per_page": 100, "page": page})))
            if not items:
                break
            cats.update({c["id"]: html.unescape(c.get("name") or "") for c in items})
    except Exception as e:
        print("categories", e)
    n = 0
    try:
        for kind in ("posts", "pages"):
            for page in range(1, 200):
                q = {"per_page": 100, "page": page, "orderby": "date", "order": "desc"}
                try:
                    items = json.loads(get(f"{base}/wp-json/wp/v2/{kind}?" + urllib.parse.urlencode(q), timeout=120))
                except Stop:
                    raise
                except Exception as e:
                    print(kind, page, str(e)[:120]); break
                if not items:
                    break
                for it in items:
                    r = {"id": it["id"], "type": kind[:-1], "date": (it.get("date") or "")[:10], "link": it.get("link") or "",
                         "title": html.unescape(re.sub(r"<[^>]+>", "", (it.get("title") or {}).get("rendered") or "")).strip(),
                         "text": text_of((it.get("content") or {}).get("rendered") or ""),
                         "categories": [cats.get(c, str(c)) for c in it.get("categories") or []], "fetched": now()}
                    have[f"{r['type']}:{r['id']}"] = r; n += 1
                if len(items) < 100:
                    break
    except Stop:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in sorted(have.values(), key=lambda r: (r["date"], r["id"]), reverse=True):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    man.update({"last_run": now(), "items": len(have)})
    save(f"{sid}/manifest.json", man)
    print(f"{sid}: {n} posts and pages read, {len(have)} held")


if __name__ == "__main__":
    main(sys.argv[1])
