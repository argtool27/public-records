import io, os, sys, time, urllib.request, zipfile, resource
from xlsx_stream import rows
B = "https://www.dian.gov.co/dian/cifras/"
for u in os.environ.get("URLS", "").split() or sys.argv[1:]:
    t = time.time()
    try:
        raw = urllib.request.urlopen(urllib.request.Request(B + u, headers={"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}), timeout=1200).read()
    except Exception as e:
        print(u, "ERR", e, flush=True); continue
    z = zipfile.ZipFile(io.BytesIO(raw))
    print(u, len(raw), [(i.filename, i.file_size) for i in z.infolist()], "dl s", int(time.time() - t), flush=True)
    inner = z.read(z.infolist()[0])
    n = 0
    for r in rows(io.BytesIO(inner)):
        n += 1
        if n <= 3:
            print("ROW", " | ".join(str(v)[:50] for v in r)[:9000], flush=True)
    print("rows", n, "s", int(time.time() - t), "maxrss MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, flush=True)
