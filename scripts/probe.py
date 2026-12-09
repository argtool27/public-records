"""Look at the structure of a CNV public filing page (manual run)."""
import json
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"
H = "https://aif2.cnv.gov.ar"


def get(url, data=None, headers=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=60) as r:
        return r.status, dict(r.headers), r.read()


s, h, b = get(f"{H}/presentations/publicview/ab50ac0b-d61f-4536-9eae-7195f8ff44bb")
t = b.decode("utf-8", "replace")
guids = list(dict.fromkeys(re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", t)))
print("GUIDS", guids[:20])
for g in guids[:6]:
    i = t.find(g)
    print("CTX", g, "::", re.sub(r"\s+", " ", t[max(0, i - 400):i + 200]))
for m in re.findall(r".{0,200}(?:ValetKey|blobHost|DownloadBlob|apiUrl|baseUrl)[^\n]{0,300}", t)[:10]:
    print("JS", re.sub(r"\s+", " ", m)[:500])
for src in re.findall(r'<script[^>]+src="(/[^"]+)"', t):
    if "lib/" in src:
        continue
    try:
        _, _, js = get(H + src)
        js = js.decode("utf-8", "replace")
        for m in re.findall(r".{0,200}(?:ValetKey|DownloadBlob|blob)[^\n]{0,300}", js)[:8]:
            print("JSF", src, "::", re.sub(r"\s+", " ", m)[:600])
    except Exception as e:
        print("ERR", src, e)
fi = re.search(r"Fecha.{0,400}", t, re.S)
print("FECHA", re.sub(r"\s+", " ", fi.group(0))[:500] if fi else None)
sys.exit(0)
