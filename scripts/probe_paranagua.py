"""Probe 2: Paraná ports line-up listings, APPA web line-up, Santos operations pages."""
import io, re, html, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
B = "https://www.portosdoparana.pr.gov.br"
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
            return r.status, r.read()
    except Exception as e:
        return str(e)[:120], b""
first = None
for pg in ["Atas-do-Line", "Atas-do-Corredor-de-Exportacao", "Atas-de-Fertilizantes", "Graneis-de-Importacao-e-Carga-Geral", "Navios-Finalizados",
           "Ranking-de-Exportadores-Corredor-de-Exportacoes", "Resumo-da-Programacao", "Agentes-Maritimos", "Operadores-Portuarios"]:
    s, b = get(B + "/Operacional/Pagina/" + pg)
    t = b.decode("utf-8", "replace")
    fl = list(dict.fromkeys(re.findall(r'href="([^"]+\.(?:pdf|xlsx?|csv|ods)[^"]*)"', t, re.I)))
    print("==", pg, s, len(b), "files", len(fl))
    for h in fl[:6] + fl[-3:]: print("  ", h[:200])
    if pg == "Atas-do-Line" and fl: first = fl[0]
    if pg in ("Navios-Finalizados", "Agentes-Maritimos", "Resumo-da-Programacao"):
        m = re.search(r'<main.*?</main>', t, re.S) or re.search(r'id="content".*', t, re.S)
        x = re.sub(r"<script.*?</script>|<style.*?</style>", "", m.group(0) if m else t, flags=re.S)
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " | ", x)))
        print("   TEXT:", x[:1500])
        for h in re.findall(r'(?:src|href)="(http[^"]*appa[^"]*)"', t)[:8]: print("   link", h[:200])
if first:
    u = first if first.startswith("http") else B + first
    s, b = get(u.replace(" ", "%20"))
    print("== PDF", u, s, len(b))
    if b[:4] == b"%PDF":
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(b)); print("pages", len(r.pages))
        for i, p in enumerate(r.pages[:2]):
            print("--- page", i); print("\n".join(p.extract_text().splitlines()[:110]))
for u in ["http://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo",
          "http://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relEmitirLineUpCorex&Criterio=PageSize%3D20&sqlFLG_STATUS=0"]:
    s, b = get(u); t = b.decode("latin-1", "replace")
    print("== APPA", u[-60:], s, len(b))
    for m in re.findall(r"<(?:input|select|form)[^>]*>", t)[:25]: print("   ", m[:160])
    x = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    x = re.sub(r"[ \t\r\n]+", " ", html.unescape(re.sub(r"</tr>", "\n", x)))
    rows = [re.sub(r"\s*<[^>]+>\s*", " | ", r).strip() for r in x.split("\n")]
    rows = [r for r in rows if len(r) > 30]
    print("   rows", len(rows))
    for r in rows[:45]: print("   R", r[:330])
s, b = get("https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/"); t = b.decode("utf-8", "replace")
print("== santos", s, len(b))
for h, x in dict.fromkeys(re.findall(r'href="(https://www\.portodesantos\.com\.br/informacoes-operacionais/operacoes-portuarias/[^"]+)"[^>]*>([^<]{0,70})', t)): print("  ", h, "|", x.strip())
