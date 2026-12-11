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


def wp_fallback(have):
    """The judgments site (judgments.eccourts.org) is WordPress: its public posts list, newest first, when the API times out."""
    for page in range(1, 400):
        try:
            rows = json.loads(get(f"https://judgments.eccourts.org/wp-json/wp/v2/posts?per_page=100&page={page}&_fields=id,date,slug,title,excerpt,link", timeout=120) or "[]")
        except Stop:
            return
        except Exception as e:
            print("wp fallback", page, str(e)[:120]); return
        if not rows:
            return
        for r in rows:
            rid = r.get("id")
            if rid in have:
                continue
            slug = r.get("slug", "")
            terr = next((n for k, n in (("bvi", "British Virgin Islands"), ("anguilla", "Anguilla"), ("antigua", "Antigua and Barbuda"), ("dominica", "Commonwealth of Dominica"), ("grenada", "Grenada"), ("montserrat", "Montserrat"),
                                       ("kitts", "Saint Christopher and Nevis"), ("nevis", "Saint Christopher and Nevis"), ("lucia", "Saint Lucia"), ("vincent", "Saint Vincent and the Grenadines")) if k in slug.lower()), "")
            have[rid] = {"id": rid, "date": (r.get("date") or "")[:10], "title": _h.unescape(re.sub(r"<[^>]+>", "", (r.get("title") or {}).get("rendered", ""))), "territory": terr,
                         "excerpt": _h.unescape(re.sub(r"<[^>]+>", " ", (r.get("excerpt") or {}).get("rendered", ""))).strip(), "slug": r.get("slug", ""),
                         "terms": [], "url": r.get("link") or LINK.format(r.get("slug", ""))}
        print("wp fallback page", page, len(have))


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
    fails = 0
    for page in pages:
        try:
            rows = json.loads(get(API.format(page), timeout=300) or "[]")
            fails = 0
        except Stop:
            break
        except Exception as e:
            print(f"page {page}: {e}")
            fails += 1
            if fails >= 3:  # the court's API is timing out: stop asking, try the judgments site's own listing instead
                wp_fallback(have)
                break
            continue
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
            r["detail"] = "error"
            budget += 50  # each failure uses up a share of this run's detail budget, so a timing-out API is not asked hundreds of times
            continue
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
