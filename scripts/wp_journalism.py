"""Investigative journalism sites built on WordPress (first: armando.info, Venezuela).

Keeps an index of every article: title, date, authors, sections, tags and the people and companies it names, plus the
publisher's own excerpt and the link. The articles themselves stay on the publisher's site (they are copyrighted);
the app searches this index by person, company and subject and links to the article. Also keeps the site's profiles of
people ("personajes"). Runs incrementally: new and changed posts only.
"""
import gzip
import html
import json
import re
import sys
import urllib.parse

from common import DATA, Stop, get, load, now, save

SITES = {"ve_armando": ("https://armando.info", "Venezuela: Armando.info investigations")}
TAG = re.compile(r"<[^>]+>")


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", s or ""))).strip()


def fetch_all(base, kind, since, fields):
    out, page = [], 1
    while True:
        q = {"per_page": 100, "page": page, "orderby": "modified", "order": "asc", "_fields": fields, "_embed": "wp:term"}
        if since:
            q["modified_after"] = since
        try:
            batch = json.loads(get(f"{base}/wp-json/wp/v2/{kind}?" + urllib.parse.urlencode(q), timeout=120, pause=1.0))
        except Stop:
            raise
        except Exception as e:
            if "400" in str(e):  # past the last page
                break
            raise
        if not batch:
            break
        out.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return out


def terms(p):
    t = {}
    for group in (p.get("_embedded") or {}).get("wp:term") or []:
        for x in group:
            t.setdefault(x.get("taxonomy", "term"), []).append(clean(x.get("name")))
    return t


def main(sid):
    base, title = SITES[sid]
    man = load(f"{sid}/manifest.json", {"source": title, "site": base, "posts": 0, "people": 0})
    path = DATA / sid / "posts.jsonl.gz"
    items = {}
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                items[r["key"]] = r
    for kind, label in (("posts", "article"), ("personajes", "profile")):
        try:
            got = fetch_all(base, kind, man.get(f"since_{kind}"), "id,date,modified,link,title,excerpt,author,type,_links,_embedded")
        except Stop:
            break
        except Exception as e:
            man.setdefault("errors", []).append(f"{now()} {kind}: {e!r}"[:300])
            continue
        for p in got:
            items[f"{kind}:{p['id']}"] = {"key": f"{kind}:{p['id']}", "kind": label, "date": (p.get("date") or "")[:10], "modified": p.get("modified"),
                                          "title": clean((p.get("title") or {}).get("rendered")), "excerpt": clean((p.get("excerpt") or {}).get("rendered"))[:600],
                                          "url": p.get("link"), "terms": terms(p)}
            man[f"since_{kind}"] = max(man.get(f"since_{kind}") or "", p.get("modified") or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in sorted(items.values(), key=lambda r: r["date"]):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    man["posts"] = sum(1 for r in items.values() if r["kind"] == "article")
    man["people"] = sum(1 for r in items.values() if r["kind"] == "profile")
    man["last_run"] = now()
    save(f"{sid}/manifest.json", man)
    print(sid, man["posts"], "articles", man["people"], "profiles")


if __name__ == "__main__":
    main(sys.argv[1])
