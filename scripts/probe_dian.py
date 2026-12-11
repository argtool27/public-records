import io, sys, urllib.request, zipfile
B = "https://www.dian.gov.co/dian/cifras/"
for u in ("Basesestadisticasimportaciones/09_Importaciones_2026_Septiembre.zip", "Basesestadisticasexportaciones/09_Exportaciones_2026_Septiembre.zip", "Basesestadisticasimportaciones/01_Importaciones_2012_Enero.zip"):
    try:
        raw = urllib.request.urlopen(urllib.request.Request(B + u, headers={"User-Agent": "Mozilla/5.0 public-records research"}), timeout=300).read()
        print(u, len(raw))
        z = zipfile.ZipFile(io.BytesIO(raw))
        for i in z.infolist():
            print(" ", i.filename, i.file_size)
            if i.filename.lower().endswith((".csv", ".txt")):
                with z.open(i) as f:
                    for k in range(4):
                        print("   ", f.readline()[:3000].decode("latin-1").rstrip())
    except Exception as e:
        print(u, "ERR", repr(e)[:300])
