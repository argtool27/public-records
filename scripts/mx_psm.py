"""Mexico: PSM (Publicaciones de Sociedades Mercantiles, Secretaría de Economía). Explore the document servlet."""
import pathlib, sys, urllib.request

from common import now, store_release

UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
for i in (426591, 426590, 426000, 300000, 100000, 1000):
    try:
        r = urllib.request.Request(f"https://psm.economia.gob.mx/PSM/ServletMain?id_pub={i}", headers={"User-Agent": UA})
        with urllib.request.urlopen(r, timeout=120) as f:
            raw = f.read(); ct = f.headers.get("Content-Type", "")
        p = pathlib.Path(f"/tmp/mx_psm_doc_{i}" + (".pdf" if b"%PDF" in raw[:8] else ".html"))
        p.write_bytes(raw); store_release("mx_psm-debug", "debug", p); print("doc", i, ct, len(raw), raw[:8])
    except Exception as e:
        print("doc", i, "failed", repr(e)[:200])
