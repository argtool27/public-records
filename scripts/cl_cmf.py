"""Chile: CMF (Comisión para el Mercado Financiero) register of securities issuers, banks and insurers: for each entity,
its register of directors (tab 46), managers and principal executives (tab 47) and 12 largest shareholders (tab 5), read
from the public entity pages, one entity at a time with a pause. People's RUT numbers are dropped, not stored.

Stores data/cl_cmf/entities.jsonl.gz: {rut, name, url, tabs: {n: [[cell, ...], ...]}}. Re-read about once a week.
"""
import datetime as dt
import gzip
import html
import json
import re
import time

from common import DATA, Stop, get, load, now, save

SID = "cl_cmf"
BASE = "https://www.cmfchile.cl/institucional/mercados/"
LISTS = [("V", "RVEMI"), ("V", "RGEMI"), ("B", "BANCO"), ("S", "CSVID"), ("S", "CSGEN")]
TABS = (46, 47, 5)
VERSION = 2  # tabs changed: re-read everything once


def tables(t):
    out = []
    for tb in re.findall(r"<table.*?</table>", t, re.S | re.I):
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", tb, re.S | re.I):
            cells = [html.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
            cells = [re.sub(r"\s+", " ", c) for c in cells]
            if any(cells):
                rows.append(cells)
        if rows:
            out.append(rows)
    return out


def strip_ids(rows):
    """Drop the RUT column of tables of people: personal ID numbers are not kept."""
    if not rows:
        return rows
    head = [h.strip().lower() for h in rows[0]]
    drop = {i for i, h in enumerate(head) if h in ("rut", "r.u.t.", "rut/ruc")}
    return [[c for i, c in enumerate(r) if i not in drop] for r in rows]


def main():
    man = load(f"{SID}/manifest.json", {"source": "Chile: CMF issuers, directors and shareholders"})
    last = man.get("last_complete")
    if man.get("version") != VERSION:
        man.update({"version": VERSION, "pending": None, "last_complete": None}); last = None
        (DATA / SID / "entities.jsonl.gz").unlink(missing_ok=True)
    if last and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last)).days < 7 and not man.get("pending"):
        print("cl_cmf: refreshed within the week"); return
    path = DATA / SID / "entities.jsonl.gz"
    have = {}
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line); have[r["rut"]] = r
    todo = man.get("pending")
    if not todo:
        todo = []
        for mercado, tipo in LISTS:
            try:
                t = get(f"{BASE}consulta.php?mercado={mercado}&Estado=VI&entidad={tipo}", timeout=90)
                t = t.decode("utf-8", "replace") if isinstance(t, bytes) else t
            except Exception as e:
                print("list", tipo, e); continue
            for m in re.finditer(r'href="(entidad\.php\?[^"]*?rut=(\d+)[^"]*)"[^>]*>(.*?)</a>', t, re.S):
                u = html.unescape(m.group(1)); name = html.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip()
                if name and not name.isdigit():
                    todo.append({"rut": m.group(2), "name": name, "url": BASE + u})
        seen = set(); todo = [x for x in todo if not (x["rut"] in seen or seen.add(x["rut"]))]
        man["started"] = now()
    done = 0
    while todo:
        x = todo[0]
        rec = {"rut": x["rut"], "name": x["name"], "url": x["url"], "tabs": {}, "fetched": now()}
        try:
            for tab in TABS:
                u = re.sub(r"pestania=\d+", f"pestania={tab}", x["url"])
                pg = get(u, timeout=60)
                pg = pg.decode("utf-8", "replace") if isinstance(pg, bytes) else pg
                rec["tabs"][str(tab)] = [strip_ids(t) for t in tables(pg)]
                m = re.search(r'<h1 class="ntg-page-header">(.*?)</h1>', pg, re.S)
                if m and (not rec["name"] or rec["name"].replace("-", "").replace("K", "").isdigit()):
                    rec["name"] = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() or rec["name"]
                time.sleep(0.7)
        except Stop:
            break
        except Exception as e:
            print(x["rut"], e)
        have[x["rut"]] = rec
        todo.pop(0); done += 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in have.values():
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    man["pending"] = todo
    if not todo:
        man["last_complete"] = now()
    man["entities"] = len(have)
    save(f"{SID}/manifest.json", man)
    print(f"cl_cmf: {done} entities read this run, {len(todo)} left, {len(have)} held")


if __name__ == "__main__":
    main()
