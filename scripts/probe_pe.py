import io, re, struct, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def g(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
B = "http://www.aduanet.gob.pe"
h = g(B + "/aduanas/informae/presentacion_bases_web.htm").decode("latin-1")
z = re.findall(r'href="([^"]+\.zip)"', h, re.I)
print("zips", len(z), z[:3], z[-6:])
t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)); print(t[:1500])
def dbf(b):
    n, hl, rl = struct.unpack("<IHH", b[4:12]); f = []; p = 32
    while b[p] != 0x0D:
        f.append((b[p:p+11].split(b"\0")[0].decode(), chr(b[p+11]), b[p+16])); p += 32
    rec = b[hl:hl+rl]; q = 1; row = {}
    for nm, ty, ln in f:
        row[nm] = rec[q:q+ln].decode("latin-1").strip(); q += ln
    return n, f, row
for pre in ("ma", "x", "mb", "idv", "mam"):
    u = [x for x in z if re.search(r"[\\/]" + pre + r"\d", x)][-1].replace("\\", "/")
    raw = g(B + u); zz = zipfile.ZipFile(io.BytesIO(raw)); print("==", pre, u, len(raw), zz.namelist())
    m = zz.namelist()[0]; b = zz.read(m)
    try:
        n, f, row = dbf(b); print(n, "records;", [x[0] for x in f]); print(row)
    except Exception as e:
        print("not dbf", repr(e)[:100], b[:300])
