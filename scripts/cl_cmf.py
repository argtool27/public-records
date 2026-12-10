"""Chile: CMF (Comisión para el Mercado Financiero) register of securities issuers: for each issuer, its directors and
executives (tab 2) and largest shareholders (tab 7), read from the public entity pages, one company at a time with a pause.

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
TABS = (2, 7)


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


def main():
    man = load(f"{SID}/manifest.json", {"source": "Chile: CMF issuers, directors and shareholders"})
    last = man.get("last_complete")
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
                rec["tabs"][str(tab)] = tables(pg.decode("utf-8", "replace") if isinstance(pg, bytes) else pg)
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
