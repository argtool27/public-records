"""Keep every version of the open-data files a government publishes on a download page.

For each configured page, all links to data files (csv, zip, json, xlsx, xml, rdf, ttl) are followed. A file
is stored again only when its content changes (by checksum); originals go to a release per source, and a
manifest with checksums, sizes and dates is kept in git. Nothing is ever deleted.
Usage: python3 scripts/files_from_pages.py <source_id>
"""
import html
import pathlib
import re
import sys
import urllib.parse

from common import DATA, Stop, download, get, load, now, save, store_release

SOURCES = {
    "cl_infolobby": {"title": "Chile: InfoLobby (lobbying meetings, travel and gifts of officials)",
                     "pages": ["https://www.infolobby.cl/DatosAbiertos/Catalogos", "https://www.infolobby.cl/DatosAbiertos"]},
    "cl_infoprobidad": {"title": "Chile: InfoProbidad (declarations of interests and assets)",
                        "pages": ["https://www.infoprobidad.cl/DatosAbiertos/DatosAbiertos"]},
    "br_eagendas": {"title": "Brazil: e-Agendas (diaries of federal executive officials)",
                    "pages": ["https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/agenda-de-autoridades"]},
}
EXT = re.compile(r"\.(csv|zip|json|xlsx?|xml|rdf|ttl|nt|gz)(\?|$)", re.I)


def main(sid):
    cfg = SOURCES[sid]
    man = load(f"{sid}/manifest.json", {"source": cfg["title"], "files": {}})
    tmp = pathlib.Path("/tmp") / sid
    tmp.mkdir(parents=True, exist_ok=True)
    links = []
    for page in cfg["pages"]:
        try:
            t = get(page).decode("utf-8", "replace")
        except Exception as e:
            man.setdefault("errors", []).append(f"{now()} {page}: {str(e)[:160]}")
            continue
        for href in re.findall(r'href="([^"]+)"', t):
            u = urllib.parse.urljoin(page, html.unescape(href))
            if EXT.search(u) and u not in links:
                links.append(u)
    man["links_seen"] = links
    added = 0
    import datetime as _dt
    for u in links:
        prev = man["files"].get(u, {})
        lc = prev.get("last_checked")
        if lc and (_dt.datetime.now(_dt.timezone.utc) - _dt.datetime.fromisoformat(lc)).total_seconds() < 20 * 3600:
            continue  # bulk files are re-checked once a day
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", urllib.parse.urlparse(u).path.rsplit("/", 1)[-1] or "file")[:120]
        f = tmp / name
        try:
            sha = download(u, f)
        except Stop:
            break
        except Exception as e:
            man.setdefault("errors", []).append(f"{now()} {u}: {str(e)[:160]}")
            continue
        entry = man["files"].setdefault(u, {"versions": []})
        if entry["versions"] and entry["versions"][-1]["sha256"] == sha:
            entry["last_checked"] = now()
            f.unlink()
            continue
        stamped = tmp / f"{now()[:10]}_{sha[:10]}_{name}"
        f.rename(stamped)
        ok = store_release(f"{sid}-files", cfg["title"], stamped)
        entry["versions"].append({"sha256": sha, "bytes": stamped.stat().st_size, "fetched": now(), "asset": stamped.name, "stored": ok})
        entry["last_checked"] = now()
        stamped.unlink()
        added += 1
    man["last_run"] = now()
    man["errors"] = man.get("errors", [])[-30:]
    save(f"{sid}/manifest.json", man)
    print(f"{sid}: {len(links)} files linked, {added} new versions stored")


if __name__ == "__main__":
    main(sys.argv[1])
