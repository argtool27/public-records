"""Manual probe (round 2): data shapes of the court sources that answered from GitHub's servers. Read-only."""
import json
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=400000):
    time.sleep(1)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json, text/html, */*"}), timeout=60)
    return r.read(n).decode("utf-8", "replace")


def show(label, f):
    print("=====", label)
    try:
        f()
    except Exception as e:
        print("ERROR", str(e)[:300])


def stj():
    names = json.loads(g("https://dadosabertos.web.stj.jus.br/api/3/action/package_list"))["result"]
    print(names)
    for n in names:
        if re.search(r"integra|espelho|acord|decis|jurisp", n):
            p = json.loads(g(f"https://dadosabertos.web.stj.jus.br/api/3/action/package_show?id={n}"))["result"]
            rs = p.get("resources", [])
            print("--", n, len(rs), "resources;", (p.get("notes") or "")[:200].replace("\n", " "))
            for r in rs[:3] + rs[-2:]:
                print("    ", r.get("name"), r.get("format"), r.get("url"), r.get("size"))


def co():
    print(g("https://www.datos.gov.co/resource/v2k4-2t8s.json?$limit=2&$order=:id")[:1500])
    print(g("https://www.datos.gov.co/resource/v2k4-2t8s.json?$select=count(*)"))


def saij():
    j = json.loads(g("https://www.saij.gob.ar/busqueda?o=0&p=2&f=Total%7CTipo+de+Documento%2FJurisprudencia&s=fecha-rango%7CDESC&v=colapsada"))
    sr = j["searchResults"]
    print(json.dumps({k: v for k, v in sr.items() if k != "documentResultList"}, ensure_ascii=False)[:1500])
    for d in sr.get("documentResultList", [])[:2]:
        print(json.dumps(d, ensure_ascii=False)[:1500])


def tcu():
    j = json.loads(g("https://pesquisa.apps.tcu.gov.br/rest/publico/base/acordao-completo/documentosResumidos?termo=Banco%20Master&ordenacao=DTRELEVANCIA%20desc&quantidade=2&inicio=0"))
    print(j.get("quantidadeEncontrada"), json.dumps(j["documentos"][:1], ensure_ascii=False)[:2000])


def wp():
    for base in ("https://www.belizejudiciary.org", "https://judicial.ky", "https://www.cc.gob.gt", "https://www.courts.bs"):
        for typ in ("media?mime_type=application/pdf&per_page=3", "types"):
            try:
                t = g(f"{base}/wp-json/wp/v2/{typ}")
                if typ == "types":
                    print(base, "types:", list(json.loads(t).keys()))
                else:
                    print(base, [(m.get("date"), m.get("title", {}).get("rendered"), m.get("source_url")) for m in json.loads(t)])
            except Exception as e:
                print(base, typ, "ERROR", str(e)[:120])


def pages():
    for u in ("https://supremecourt.gov.jm/judgments", "https://poderjudicial.pr/tribunal-supremo/decisiones-del-tribunal-supremo/", "https://www.tc.gob.pe/jurisprudencia/",
              "https://www.jurisprudencia.gob.sv/", "https://www.csj.gov.py/jurisprudencia/", "https://sjconsulta.csjn.gov.ar/sjconsulta/"):
        try:
            t = g(u)
            links = sorted(set(re.findall(r'(?:href|src|action)="([^"#]+)"', t)))
            print("--", u, len(t), [l for l in links if re.search(r"pdf|judg|sent|fallo|decis|api|json|busca|consulta|page=", l, re.I)][:40])
        except Exception as e:
            print("--", u, "ERROR", str(e)[:120])


def datajud():
    t = g("https://datajud-wiki.cnj.jus.br/api-publica/acesso")
    print("wiki mentions APIKey:", "APIKey" in t, "| endpoint list:", sorted(set(re.findall(r"api_publica_[a-z0-9]+", g("https://datajud-wiki.cnj.jus.br/api-publica/endpoints"))))[:20])


def senado():
    t = g("https://legis.senado.leg.br/dadosabertos/comissao/lista/colegiados", 2000000)
    for m in re.finditer(r'\{[^{}]*"(?:SiglaColegiado|Sigla)"[^{}]*\}', t):
        s = m.group(0)
        if re.search(r"CPI|CPMI", s):
            print(s[:300])


for k, f in [("stj", stj), ("co", co), ("saij", saij), ("tcu", tcu), ("wp", wp), ("pages", pages), ("datajud", datajud), ("senado", senado)]:
    show(k, f)
