"""Peru: SUNAT's weekly customs databases (definitive import and export regimes), published under the transparency law
at aduanet.gob.pe and kept online for about two months. Each weekly file is stored as published, and summarised per
importer or exporter: declarations, FOB value, weight, products (with the trade description), countries, ports, foreign
suppliers where SUNAT gives them, and fuel and energy products month by month."""
import collections, gzip, io, json, pathlib, re, struct, subprocess, time, urllib.request, zipfile
from common import DEADLINE, load, now, save, store_release

SID, TITLE = "pe_aduanas", "Peru: customs declarations by importer and exporter (SUNAT weekly databases)"
B = "http://www.aduanet.gob.pe"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}


def g(u):
    for i in range(3):
        try:
            time.sleep(1)
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
        except Exception as e:
            if getattr(e, "code", 0) in (403, 404):
                return b""
            time.sleep(10 * (i + 1))
    return b""


def dbf(b):
    n, hl, rl = struct.unpack("<IHH", b[4:12]); f = []; p = 32
    while b[p] != 0x0D:
        f.append((b[p:p + 11].split(b"\0")[0].decode(), b[p + 16])); p += 32
    for i in range(n):
        rec = b[hl + i * rl: hl + (i + 1) * rl]
        if not rec or rec[:1] == b"*":
            continue
        q, row = 1, {}
        for nm, ln in f:
            row[nm] = rec[q:q + ln].decode("latin-1").strip(); q += ln
        yield row


def num(x):
    try:
        return float(x or 0)
    except ValueError:
        return 0.0


def week(tag, files):
    """One week's summary: imports from the 'ma' file (suppliers from 'mb'), exports from 'x'."""
    agg = {}
    def ent(doc, tdoc, name, flow):
        k = (doc or name.upper(), flow)
        a = agg.get(k)
        if a is None:
            a = agg[k] = {"name": name, "doc": doc, "doc_type": tdoc, "flow": flow, "decl": set(), "items": 0, "fob": 0.0, "kg": 0.0, "ncm": collections.Counter(), "desc": {}, "country": collections.Counter(),
                          "port": collections.Counter(), "sup": collections.Counter(), "energy": {}, "office": collections.Counter()}
        return a
    sup = collections.defaultdict(collections.Counter)
    if "mb" in files:
        for r in dbf(files["mb"]):
            nm = r.get("NOMB_PROVE", "")
            if nm and not nm.lower().startswith("no dispon"):
                sup[(r["CODI_ADUAN"], r["ANO_PRESE"], r["NUME_CORRE"])][nm] += num(r.get("VFOB_ITEM"))
    for r in dbf(files.get("ma", b"")) if "ma" in files else []:
        name = r["DNOMBRE"]
        if not name:
            continue
        a = ent(r["LIBR_TRIBU"], r["TIPO_DOCUM"], name, "I"); key = (r["CODI_ADUAN"], r["ANO_PRESE"], r["NUME_CORRE"])
        v, kg, ncm = num(r["FOB_DOLPOL"]), num(r["PESO_NETO"]), r["PART_NANDI"][:8]
        a["decl"].add(key); a["items"] += 1; a["fob"] += v; a["kg"] += kg; a["ncm"][ncm] += v; a["desc"].setdefault(ncm, r["DESC_COMER"][:70]); a["country"][r["PAIS_ORIGE"]] += v
        a["port"][r["PUER_EMBAR"]] += v; a["office"][r["CODI_ADUAN"]] += 1
        for nm, sv in sup.pop(key, {}).items():
            a["sup"][(nm, r["PAIS_ORIGE"])] += sv   # the supplier with the country of origin on the same declaration
        if ncm[:2] == "27":
            e = a["energy"].setdefault((r["FECH_INGSI"][:6], ncm[:6], r["PAIS_ORIGE"]), [0.0, 0.0]); e[0] += v; e[1] += kg
    for r in dbf(files.get("x", b"")) if "x" in files else []:
        name = r.get("DNOMPRO") or r["DNOMBRE"].strip('"')
        if not name:
            continue
        a = ent(r["NDOC"], r["TDOC"], name, "E"); key = (r["CADU"], r["FANO"], r["NDCL"])
        v, kg, ncm = num(r["VFOBSERDOL"]), num(r["VPESNET"]), r["PART_NANDI"].zfill(10)[:8]
        a["decl"].add(key); a["items"] += 1; a["fob"] += v; a["kg"] += kg; a["ncm"][ncm] += v; a["desc"].setdefault(ncm, r["DCOM"][:70]); a["country"][r["CPAIDES"]] += v; a["port"][r["CPUEDES"]] += v; a["office"][r["CADU"]] += 1
        if r.get("DNOMCON"):
            a["sup"][(r["DNOMCON"], r["CPAIDES"])] += v
        if ncm[:2] == "27":
            e = a["energy"].setdefault((r["FNUM"][:6], ncm[:6], r["CPAIDES"]), [0.0, 0.0]); e[0] += v; e[1] += kg
    p = pathlib.Path(f"/tmp/{SID}_{tag}.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for a in agg.values():
            top = lambda c, n=8: [[k, round(v)] for k, v in c.most_common(n) if k]
            fh.write(json.dumps({"week": tag, "name": a["name"], "doc": a["doc"], "doc_type": a["doc_type"], "flow": a["flow"], "declarations": len(a["decl"]), "items": a["items"], "fob": round(a["fob"]), "kg": round(a["kg"]),
                                 "ncm": [[k, round(v), a["desc"].get(k, "")] for k, v in a["ncm"].most_common(12)], "countries": top(a["country"]), "ports": top(a["port"], 5), "offices": top(a["office"], 4), "partners": [[k[0], round(v2), k[1]] for k, v2 in a["sup"].most_common(10) if k[0]],
                                 **({"energy": [[m, h, c, round(x[0]), round(x[1])] for (m, h, c), x in sorted(a["energy"].items())]} if a["energy"] else {})}, ensure_ascii=False) + "\n")
    return p, len(agg)


def main():
    """Weeks are independent: each is one file in the release, pe_aduanas2_<week>. The weeks linked on SUNAT's page come
    first; then, with YEARS=a-b, every Monday-to-Sunday week of those years is tried at the same public address (SUNAT
    leaves older weekly files there after it drops them from the page). A week already in the release is skipped."""
    import datetime as dt, os
    have = set(subprocess.run(["gh", "release", "view", f"{SID}-files", "--json", "assets", "-q", ".assets[].name"], capture_output=True, text=True).stdout.split())
    h = g(B + "/aduanas/informae/presentacion_bases_web.htm").decode("latin-1")
    weeks = collections.defaultdict(dict)
    for u in re.findall(r'href="([^"]+\.zip)"', h, re.I):
        m = re.search(r"[\\/](x|ma|mb)(\d{8})\.zip$", u, re.I)
        if m:
            weeks[m.group(2)][m.group(1).lower()] = u.replace("\\", "/")
    listed = set(weeks)
    yrs = os.environ.get("YEARS", "")
    if yrs:
        lo, hi = (int(x) for x in yrs.split("-"))
        d = dt.date(hi, 12, 31)
        d -= dt.timedelta(days=d.weekday())           # the Monday of that week
        while d.year >= lo:
            e = d + dt.timedelta(days=6)
            tag = f"{d.day:02d}{e.day:02d}{e.month:02d}{e.year % 100:02d}"
            if e <= dt.date.today() and tag not in weeks:
                weeks[tag] = {k: f"/aduanas/informae/{k}{tag}.zip" for k in ("ma", "mb", "x")}
            d -= dt.timedelta(days=7)
    key = lambda t: t[6:8] + t[4:6] + t[2:4]
    misses = 0
    for tag, us in sorted(weeks.items(), key=lambda kv: key(kv[0]), reverse=True):
        if yrs and not (lo <= 2000 + int(tag[6:8]) <= hi):
            continue
        if f"{SID}2_{tag}.jsonl.gz" in have or time.time() > DEADLINE:
            continue
        files = {}
        for k, u in us.items():
            raw = g(B + u)
            if raw[:2] != b"PK":
                continue
            if tag in listed:   # the files still on SUNAT's page are also kept as published
                orig = pathlib.Path(f"/tmp/{SID}_orig_{k}{tag}.zip"); orig.write_bytes(raw)
                store_release(f"{SID}-originals", TITLE + " (files as published)", orig)
            z = zipfile.ZipFile(io.BytesIO(raw)); files[k] = z.read(z.namelist()[0])
        if "ma" not in files and "x" not in files:
            misses += 1
            if misses > 20:
                print("no files for 20 weeks in a row: stopping at", tag); break
            continue
        misses = 0
        p, n = week(tag, files)
        p2 = p.with_name(f"{SID}2_{tag}.jsonl.gz"); p.rename(p2)
        store_release(f"{SID}-files", TITLE, p2)
        subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p2), "--clobber"], capture_output=True)
        print(tag, n)


if __name__ == "__main__":
    main()
