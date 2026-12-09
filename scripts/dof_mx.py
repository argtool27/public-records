"""Mexico: Diario Oficial de la Federación, every note from 2023 onwards, newest first.

For each day the edition index is read, then each note's page; title, organisation, link and full text are
saved as JSON lines per day (compressed) in git. Polite pace; resumes where it stopped.
"""
import datetime as dt
import gzip
import html
import json
import re

from common import DATA, Stop, get, load, now, save

BASE = "https://dof.gob.mx"
SID = "mx_dof"


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def notes_for(d):
    t = get(f"{BASE}/index_111.php?year={d.year}&month={d.month:02d}&day={d.day:02d}").decode("utf-8", "replace")
    found = {}
    for code, label in re.findall(r'href="/nota_detalle\.php\?codigo=(\d+)&(?:amp;)?fecha=' + d.strftime("%d/%m/%Y") + r'[^"]*"[^>]*>(.*?)</a>', t, re.S):
        found.setdefault(code, clean(label))
    return found


def main():
    man = load(f"{SID}/manifest.json", {"source": "Mexico: Diario Oficial de la Federación", "days": {}})
    today = dt.date.today()
    days = [today - dt.timedelta(days=i) for i in range((today - dt.date(2023, 1, 1)).days + 1)]
    try:
        for d in days:
            key = d.isoformat()
            if key in man["days"] and (today - d).days > 3:
                continue
            f = DATA / SID / "notes" / f"{d:%Y}" / f"{key}.jsonl.gz"
            have = set()
            if f.exists():
                with gzip.open(f, "rt", encoding="utf-8") as fh:
                    have = {json.loads(l)["code"] for l in fh if l.strip()}
            try:
                notes = notes_for(d)
            except Stop:
                raise
            except Exception as e:
                man.setdefault("errors", []).append(f"{key}: {str(e)[:160]}")
                man["errors"] = man["errors"][-30:]
                continue
            new = []
            for code, title in notes.items():
                if code in have:
                    continue
                page = get(f"{BASE}/nota_detalle.php?codigo={code}&fecha={d:%d/%m/%Y}").decode("utf-8", "replace")
                m = re.search(r'<div id="DivDetalleNota"[^>]*>(.*?)<div id="(?:DivFirma|pie)', page, re.S) or re.search(r'<div id="DivDetalleNota"[^>]*>(.*)', page, re.S)
                body = m.group(1) if m else page
                body = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", body)
                body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", body)
                text = re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))
                new.append({"code": code, "date": key, "title": title, "url": f"{BASE}/nota_detalle.php?codigo={code}&fecha={d:%d/%m/%Y}",
                            "text": re.sub(r"\n\s*\n+", "\n\n", text).strip()[:400000], "first_seen": now()})
            if new:
                f.parent.mkdir(parents=True, exist_ok=True)
                with gzip.open(f, "at", encoding="utf-8") as fh:
                    for r in new:
                        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            man["days"][key] = {"notes": len(have) + len(new), "fetched": now()}
    except Stop:
        pass
    man["last_run"] = now()
    save(f"{SID}/manifest.json", man)
    print(SID, len(man["days"]), "days,", sum(v["notes"] for v in man["days"].values()), "notes")


if __name__ == "__main__":
    main()
