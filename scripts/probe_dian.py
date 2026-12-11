import io, subprocess, sys, time, urllib.request, zipfile
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"], capture_output=True)
import openpyxl
B = "https://www.dian.gov.co/dian/cifras/"
for u in ("Basesestadisticasexportaciones/09_Exportaciones_2026_Septiembre.zip", "Basesestadisticasimportaciones/09_Importaciones_2026_Septiembre.zip"):
    t = time.time()
    raw = urllib.request.urlopen(urllib.request.Request(B + u, headers={"User-Agent": "Mozilla/5.0 public-records research"}), timeout=900).read()
    z = zipfile.ZipFile(io.BytesIO(raw)); x = z.open(z.infolist()[0])
    print(u, len(raw), "download s", int(time.time() - t), flush=True)
    wb = openpyxl.load_workbook(x, read_only=True)
    print("sheets", wb.sheetnames, "open s", int(time.time() - t), flush=True)
    ws = wb[wb.sheetnames[0]]
    n = 0
    for row in ws.iter_rows(values_only=True):
        n += 1
        if n <= 3:
            print("ROW", n, " | ".join("" if v is None else str(v)[:60] for v in row)[:6000], flush=True)
        if n == 200000:
            print("200k rows s", int(time.time() - t), flush=True)
    print("rows", n, "total s", int(time.time() - t), flush=True)
