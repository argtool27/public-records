"""Eastern Caribbean Supreme Court judgments (BVI, Anguilla, Antigua and Barbuda, Dominica, Grenada, Montserrat,
St Kitts and Nevis, St Lucia, St Vincent): the court's own judgments list (api.eccourts.org), page by page.

Keeps each judgment's title, claim number, judge, delivery date, court, territory and link. Re-reads the newest pages
every run and walks back through older pages until the whole list is held.
"""
import gzip
import json
import pathlib

from common import DATA, Stop, get, load, now, save, store_release

SID, TITLE = "ecsc", "Eastern Caribbean Supreme Court judgments (incl. BVI Commercial Court)"
API = "https://api.eccourts.org/v1/judgments/list?page={}"  # slow API: generous timeouts below
LINK = "https://judgments.eccourts.org/{}/"
DETAIL = "https://api.eccourts.org/v1/judgments/{}"
import html as _h
import re
import time


def slim(r):
    terms = [t.get("name") for ts in (r.get("terms") or {}).values() for t in (ts or []) if isinstance(t, dict)]
    return {"id": r.get("post_id"), "date": (r.get("post_date") or "")[:10], "title": r.get("post_title", ""),
            "excerpt": (r.get("post_excerpt") or "").replace("\r", ""), "slug": r.get("post_name", ""), "terms": terms,
            "url": LINK.format(r.get("post_name", ""))}


def main():
    man = load(f"{SID}/manifest.json", {"source": TITLE})
    path = DATA / SID / "judgments.jsonl.gz"
    have = {}
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line); have[r["id"]] = r
    page, new, back = 1, 0, man.get("back_page") or 1
    pages = list(range(1, 6)) + list(range(max(back, 6), max(back, 6) + 200))
    for page in pages:
        try:
            rows = json.loads(get(API.format(page), timeout=300) or "[]")
        except Stop:
            break
        except Exception as e:
            print(f"page {page}: {e}"); continue
        if not rows:
            if page > 5:
                man["complete"] = True
            break
        for r in rows:
            s = slim(r)
            if s["id"] not in have:
                new += 1
            have[s["id"]] = s
        if page > 5:
            man["back_page"] = page + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in sorted(have.values(), key=lambda x: x["date"], reverse=True):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    # details: the judgment's full text (first part kept for search) and any PDF attached to it, a batch per run
    budget = 0
    for r in sorted(have.values(), key=lambda x: x["date"], reverse=True):
        if r.get("detail") or budget >= 600:
            continue
        try:
            d = json.loads(get(DETAIL.format(r["slug"]), timeout=60) or "{}")
        except Stop:
            break
        except Exception as e:
            r["detail"] = "error"; continue
        body = (d.get("content") or {}).get("rendered", "")
        pdfs = list(dict.fromkeys(re.findall(r'https?://[^"\'\s<>]+\.pdf', json.dumps(d))))
        text = _h.unescape(re.sub(r"<[^>]+>", " ", body))
        r["text"] = re.sub(r"\s+", " ", text).strip()[:6000]
        r["pdfs"] = pdfs[:5]
        if d.get("link"):
            r["url"] = d["link"]
        r["detail"] = now()[:10]
        budget += 1
        time.sleep(0.3)
    man.update({"judgments": len(have), "with_text": sum(1 for x in have.values() if x.get("text")), "updated": now()})
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in sorted(have.values(), key=lambda x: x["date"], reverse=True):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    save(f"{SID}/manifest.json", man)
    print(f"ecsc: {len(have)} judgments ({new} new), next back page {man.get('back_page')}")


if __name__ == "__main__":
    main()
