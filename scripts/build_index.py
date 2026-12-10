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


def month_files(out):
    """{key: [(month, path)] newest first}; the always-loaded set is its own key."""
    keys = {}
    for f in (out / "p").glob("*/*.json"):
        keys.setdefault(f.parent.name, []).append((f.stem, f))
    for k in keys:
        keys[k].sort(reverse=True)
    return keys


def read_set(path, docs_path=None):
    b = json.loads(path.read_text(encoding="utf-8"))
    docs = json.loads(docs_path.read_text(encoding="utf-8")) if docs_path else b["docs"]
    text = {}
    for p in b.get("passages", []):
        text.setdefault(p["d"], []).append(p["t"])
    return docs, text


def build_key(key, sets, ixdir):
    """sets: iterable of (month, docs, text) newest month first. Streams: keeps only summaries and the word index."""
    meta_rows, srcs, months, post = [], [], {}, {}
    i = 0
    for month, docs, text in sets:
        docs = sorted(docs, key=lambda d: (d.get("date", ""), d["id"]), reverse=True)
        for d in docs:
            t = "\n".join(text.get(d["id"], []))
            src = d.get("src", "")
            if src not in srcs:
                srcs.append(src)
            m = (d.get("date") or "")[:7]
            a = months.setdefault(m, [i, i + 1])
            a[1] = i + 1
            lead = re.sub(r"\s+", " ", d.get("lead") or t[:400]).strip()[:LEAD]
            meta_rows.append([d["id"], d.get("date", ""), d.get("title", ""), lead, month, srcs.index(src)])
            for w in set(WORD.findall(norm(" ".join([d.get("title", ""), d.get("org", ""), d.get("kind", ""), t])))):
                a2 = post.get(w)
                if a2 is None:
                    a2 = post[w] = array.array("I")
                a2.append(i)
            i += 1
        del docs, text
    n = i
    if len(srcs) == 1:
        for r in meta_rows:
            r.pop()
    meta = []
    for c in range(0, n, CHUNK):
        z = ixdir / f"im__{key}__{c // CHUNK}.zip"
        meta.append({"zip": z.name, "sha": zipjson(z, z.stem + ".json", meta_rows[c:c + CHUNK]), "bytes": z.stat().st_size})
    del meta_rows
    common = sorted(w for w, a in post.items() if n > 5000 and len(a) > n * 0.6)  # in most records: matches nearly everything, skip
    for w in common:
        del post[w]
    size2 = {}
    for w, a in post.items():
        size2[w[:2]] = size2.get(w[:2], 0) + len(w) + 3 * len(a) + 6
    split = sorted(p for p, s in size2.items() if s > SPLIT)
    keyof = lambda w: w[:3] if w[:2] in split else w[:2]
    sizes = {}
    for w, a in post.items():
        sizes[keyof(w)] = sizes.get(keyof(w), 0) + len(w) + 3 * len(a) + 6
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
    by_bucket = {}
    for w in post:
        by_bucket.setdefault(where[keyof(w)], []).append(w)
    shards = []
    for bi, ks in enumerate(buckets):
        enc = {}
        for w in sorted(by_bucket.get(bi, [])):  # sorted: the same input gives the same file
            prev, parts = 0, []
            for x in post[w]:
                parts.append(b36(x - prev))
                prev = x
            enc[w] = ",".join(parts)
        z = ixdir / f"ix__{key}__{bi}.zip"
        shards.append({"zip": z.name, "sha": zipjson(z, z.stem + ".json", enc), "bytes": z.stat().st_size, "keys": ks})
    print(key, n, "records,", len(shards), "index files", sum(s["bytes"] for s in shards) // 1024, "KB,",
          len(meta), "summary files", sum(m["bytes"] for m in meta) // 1024, "KB", flush=True)
    return {"n": n, "srcs": srcs, "months": months, "chunk": CHUNK, "split": split, "common": common[:400], "meta": meta, "shards": shards}


def main():
    out = pathlib.Path(sys.argv[1])
    ixdir = out / "ix"
    ixdir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for key, files in sorted(month_files(out).items()):
        manifest[key] = build_key(key, ((m, *read_set(f)) for m, f in files), ixdir)
    a, d = out / "always.json", out / "docs.json"
    if a.exists() and d.exists():
        docs, text = read_set(a, d)
        if docs:
            manifest["always"] = build_key("always", [("", docs, text)], ixdir)
    (out / "ix.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mf = out / "manifest.json"
    if mf.exists():
        man = json.loads(mf.read_text(encoding="utf-8"))
        man["ix"] = manifest
        mf.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
