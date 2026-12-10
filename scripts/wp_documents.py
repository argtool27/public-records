"""Keep every document a government WordPress site publishes in its media library (PDFs and office files).

Uses the site's public WordPress API (wp-json/wp/v2/media). New documents are stored as release files and
listed in a manifest; nothing is ever deleted. Usage: python3 wp_documents.py <source_id>
"""
import json
import pathlib
import re
import sys
import urllib.parse

from common import Stop, download, get, load, now, save, store_release

SOURCES = {
    "gy_petroleum": ("https://petroleum.gov.gy", "Guyana: Ministry of Natural Resources, Petroleum Management (agreements, licences, reports)"),
    "gy_eiti": ("https://eiti.gy", "Guyana: EITI reports and open data (extractive companies, payments, licences, beneficial owners)"),
    "gy_forestry": ("https://forestry.gov.gy", "Guyana: Forestry Commission (concessions, licences, notices)"),
    "gy_ggmc": ("https://www.ggmc.gov.gy/ggmc_web", "Guyana: Geology and Mines Commission (mining licences, claims gazettes, notices)"),
    "gt_cicig": ("https://www.cicig.org", "Guatemala: CICIG documents (case summaries, indictment presentations, annual and thematic reports, 2007-2019)"),
    "sr_rechtspraak": ("https://rechtspraak.sr", "Suriname: Judiciary of Suriname (court rulings and notices)"),
}
KEEP = re.compile(r"\.(pdf|docx?|xlsx?|csv|zip)$", re.I)


def main(sid):
    base, title = SOURCES[sid]
    man = load(f"{sid}/manifest.json", {"source": title, "documents": {}})
    tmp = pathlib.Path("/tmp") / sid
    tmp.mkdir(parents=True, exist_ok=True)
    added, page = 0, 1
    try:
        while True:
            q = {"per_page": 100, "page": page, "orderby": "date", "order": "desc"}
            try:
                items = json.loads(get(f"{base}/wp-json/wp/v2/media?" + urllib.parse.urlencode(q)))
            except Exception:
                break
            if not items:
                break
            for it in items:
                url = (it.get("source_url") or (it.get("guid") or {}).get("rendered") or "")
                if not KEEP.search(url) or str(it["id"]) in man["documents"]:
                    continue
                name = re.sub(r"[^A-Za-z0-9._-]+", "_", url.rsplit("/", 1)[-1])[:150]
                f = tmp / f"{it.get('date', '')[:10]}_{it['id']}_{name}"
                sha = download(url, f)
                ok = store_release(f"{sid}-documents", title, f)
                man["documents"][str(it["id"])] = {"title": re.sub(r"<[^>]+>", "", (it.get("title") or {}).get("rendered", "")),
                                                   "date": it.get("date"), "url": url, "page": it.get("link"), "sha256": sha,
                                                   "bytes": f.stat().st_size, "asset": f.name, "stored": ok, "fetched": now()}
                f.unlink()
                added += 1
            page += 1
    except Stop:
        pass
    man["last_run"] = now()
    save(f"{sid}/manifest.json", man)
    print(f"{sid}: {added} new documents, {len(man['documents'])} total")


if __name__ == "__main__":
    main(sys.argv[1])
