"""Look at the structure of a CNV public filing page (manual run)."""
import json
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"
H = "https://aif2.cnv.gov.ar"


def get(url, data=None, headers=None, timeout=20):
    h = {"User-Agent": UA}
    h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout) as r:
        return r.status, dict(r.headers), r.read()


s, h, b = get(f"{H}/presentations/publicview/ab50ac0b-d61f-4536-9eae-7195f8ff44bb")
t = b.decode("utf-8", "replace")
guids = list(dict.fromkeys(re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", t)))
print("GUIDS", guids[:20])
for g in guids[:5]:
    i = t.find(g)
    print("CTX", g, "::", re.sub(r"\s+", " ", t[max(0, i - 500):i + 150]))
for m in re.findall(r".{0,150}(?:ValetKey|blob|Blob|download|Download)[^\n]{0,250}", t)[:12]:
    print("JS", re.sub(r"\s+", " ", m)[:450])
print("SCRIPTS", re.findall(r'<script[^>]+src="([^"]+)"', t))
fi = re.search(r"Fecha.{0,300}", t, re.S)
print("FECHA", re.sub(r"\s+", " ", fi.group(0))[:400] if fi else None)
for g in guids[1:4]:
    try:
        s2, h2, b2 = get(f"{H}/api/ValetKeyProvider/GetPublicValetKey/{g}?operation=DownloadBlob")
        print("VALET", g, s2, h2.get("Content-Type"), b2[:400])
    except Exception as e:
        print("VALETERR", g, e)
sys.exit(0)
