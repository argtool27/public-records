"""Manual probe: fetch a few public pages and print status, headers and the start of the body, to see how a source works."""
import re
import socket
import urllib.request

_orig = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [x for x in _orig(*a, **k) if x[0] == socket.AF_INET] or _orig(*a, **k)  # IPv4 only
print('dns', [x[4][0] for x in _orig('psm.economia.gob.mx', 443)])

URLS = ["https://psm.economia.gob.mx/PSM/", "https://psm.economia.gob.mx/PSM/consultaPublicaciones.do",
        "https://psm.economia.gob.mx/PSM/resources/Manual_Usuario_PSM.pdf"]
UA = "public-records-archive (open data collection; https://github.com/argtool27/public-records)"
for u in URLS:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40)
        b = r.read(400000)
        print("==", u, r.status, r.headers.get("content-type"), len(b))
        t = b.decode("utf-8", "replace")
        print(re.sub(r"\s+", " ", t[:3000]))
        print("LINKS:", sorted(set(re.findall(r'(?:href|src|action)="([^"#]+)"', t)))[:80])
    except Exception as e:
        print("==", u, "ERROR", e)
