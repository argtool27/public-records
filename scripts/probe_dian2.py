import io, subprocess, sys, time, urllib.request, zipfile, resource
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "python-calamine"], capture_output=True)
from python_calamine import CalamineWorkbook
B = "https://www.dian.gov.co/dian/cifras/"
for u in ("Basesestadisticasexportaciones/09_Exportaciones_2026_Septiembre.zip",
          "Basesestadisticasimportaciones/09_Importaciones_2026_Septiembre.zip",
          "Basesestadisticasexportaciones/01_Exportaciones_2005_Enero.zip"):
    t = time.time()
    try:
        raw = urllib.request.urlopen(urllib.request.Request(B + u, headers={"User-Agent": "Mozilla/5.0 public-records research"}), timeout=900).read()
    except Exception as e:
        print(u, "ERR", e, flush=True); continue
    z = zipfile.ZipFile(io.BytesIO(raw))
    print(u, len(raw), [ (i.filename, i.file_size) for i in z.infolist()], "dl s", int(time.time()-t), flush=True)
    data = z.read(z.infolist()[0])
    wb = CalamineWorkbook.from_filelike(io.BytesIO(data))
    print("sheets", wb.sheet_names, flush=True)
    for sn in wb.sheet_names:
        rows = wb.get_sheet_by_name(sn).to_python()
        print("SHEET", sn, "rows", len(rows), "s", int(time.time()-t), "maxrss MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024, flush=True)
        for r in rows[:4]:
            print("ROW", " | ".join("" if v is None else str(v)[:50] for v in r)[:8000], flush=True)
        del rows
