"""Build a compact search index for the records app from the output of build_app.py.

The records app used to download the full text of every record before a search could find anything. This index lets
it download only what a search needs:

  ix__<key>__<n>.zip   word index for one dataset: {word: "postings"}, postings are the record numbers (newest record = 0)
                       as base-36 gaps joined by commas. Words are bucketed by their first two letters (three for very
                       common two-letter starts) into files of roughly BUCKET bytes.
  im__<key>__<n>.zip   result summaries for one dataset, CHUNK records per file, newest first:
                       [id, date, title, lead, month] per record (month says which month file holds its full text).

  python3 build_index.py <build_app output dir>
Writes <dir>/ix/*.zip and <dir>/ix.json (merged into manifest.json as "ix").
"""
import array
import hashlib
import json
import pathlib
import re
import sys
import unicodedata
import zipfile

CHUNK = 5000          # records per summary file
BUCKET = 700_000     # raw bytes of word index per file (about 200 KB zipped)
SPLIT = 2_000_000     # a two-letter start bigger than this is split by its first three letters
LEAD = 140


def norm(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


WORD = re.compile(r"[a-z0-9]{2,}")


def b36(n):
    if n == 0:
        return "0"
    out = ""
    while n:
        n, r = divmod(n, 36)
        out = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + out
    return out


def zipjson(path, name, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(name, raw)
    return hashlib.sha256(raw).hexdigest()[:16]


def load_sets(out):
    """Yield (key, month, docs, text_by_doc) for every month file, plus the always-loaded set."""
    for f in sorted((out / "p").glob("*/*.json")):
        b = json.loads(f.read_text(encoding="utf-8"))
        text = {}
        for p in b["passages"]:
            text.setdefault(p["d"], []).append(p["t"])
        yield f.parent.name, f.stem, b["docs"], text
    a, d = out / "always.json", out / "docs.json"
    if a.exists() and d.exists():
        docs = json.loads(d.read_text(encoding="utf-8"))
        text = {}
        for p in json.loads(a.read_text(encoding="utf-8")).get("passages", []):
            text.setdefault(p["d"], []).append(p["t"])
        yield "always", "", docs, text


def main():
    out = pathlib.Path(sys.argv[1])
    ixdir = out / "ix"
    ixdir.mkdir(parents=True, exist_ok=True)
    per = {}  # key -> list of (date, id, title, lead, month, words)
    for key, month, docs, text in load_sets(out):
        for d in docs:
            t = "\n".join(text.get(d["id"], []))
            words = set(WORD.findall(norm(" ".join([d.get("title", ""), d.get("org", ""), d.get("kind", ""), t]))))
            lead = re.sub(r"\s+", " ", d.get("lead") or t[:400]).strip()[:LEAD]
            k = key if key != "always" else "always"
            per.setdefault(k, []).append((d.get("date", ""), d["id"], d.get("title", ""), lead, month, d.get("src", ""), words))
    manifest = {}
    for key, rows in per.items():
        rows.sort(key=lambda r: (r[0], r[1]), reverse=True)  # newest first: record number 0 is the newest
        n = len(rows)
        srcs = sorted({r[5] for r in rows})
        months = {}
        for i, r in enumerate(rows):
            m = r[0][:7]
            a = months.setdefault(m, [i, i + 1])
            a[1] = i + 1
        meta = []
        for c in range(0, n, CHUNK):
            part = [[r[1], r[0], r[2], r[3], r[4]] + ([srcs.index(r[5])] if len(srcs) > 1 else []) for r in rows[c:c + CHUNK]]
            z = ixdir / f"im__{key}__{c // CHUNK}.zip"
            meta.append({"zip": z.name, "sha": zipjson(z, z.stem + ".json", part), "bytes": z.stat().st_size})
        post = {}
        for i, r in enumerate(rows):
            for w in r[6]:
                a = post.get(w)
                if a is None:
                    a = post[w] = array.array("I")
                a.append(i)
        common = sorted(w for w, a in post.items() if n > 5000 and len(a) > n * 0.6)  # in most records: matches nearly everything, skip
        for w in common:
            del post[w]
        enc = {}
        for w, a in post.items():
            prev, parts = 0, []
            for i in a:
                parts.append(b36(i - prev))
                prev = i
            enc[w] = ",".join(parts)
        del post
        size2 = {}
        for w, s in enc.items():
            size2[w[:2]] = size2.get(w[:2], 0) + len(w) + len(s) + 6
        split = sorted(p for p, s in size2.items() if s > SPLIT)
        keyof = lambda w: w[:3] if w[:2] in split else w[:2]
        sizes = {}
        for w, s in enc.items():
            sizes[keyof(w)] = sizes.get(keyof(w), 0) + len(w) + len(s) + 6
        buckets, cur, cs = [], [], 0
        for k in sorted(sizes):
            if cur and cs + sizes[k] > BUCKET:
                buckets.append(cur)
                cur, cs = [], 0
            cur.append(k)
            cs += sizes[k]
        if cur:
            buckets.append(cur)
        where = {k: bi for bi, ks in enumerate(buckets) for k in ks}
        files = [{} for _ in buckets]
        for w, s in enc.items():
            files[where[keyof(w)]][w] = s
        shards = []
        for bi, ks in enumerate(buckets):
            z = ixdir / f"ix__{key}__{bi}.zip"
            shards.append({"zip": z.name, "sha": zipjson(z, z.stem + ".json", files[bi]), "bytes": z.stat().st_size, "keys": ks})
        manifest[key] = {"n": n, "srcs": srcs, "months": months, "chunk": CHUNK, "split": split, "common": common[:400],
                         "meta": meta, "shards": shards}
        print(key, n, "records,", len(shards), "index files", sum(s["bytes"] for s in shards) // 1024, "KB,",
              len(meta), "summary files", sum(m["bytes"] for m in meta) // 1024, "KB", flush=True)
    (out / "ix.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mf = out / "manifest.json"
    if mf.exists():
        man = json.loads(mf.read_text(encoding="utf-8"))
        man["ix"] = manifest
        mf.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
