"""Download whole datos.gov.co (Socrata) datasets as gzipped CSV into a release, one file per dataset.

  python3 socrata_sets.py co_rucom   -> Colombia ANM mining registers (RUCOM, title annotations, royalties)
"""
import gzip
import pathlib
import sys

from common import get, now, store_release

SETS = {
    "co_rucom": ("Colombia: ANM mining registers (RUCOM, titles, royalties)", {
        "titulos": "42ha-fhvj",          # RUCOM: authorised operators holding a mining title
        "comercializadores": "xjzv-xx6n",  # RUCOM: certified traders and consumers of minerals
        "plantas": "74ct-m5y8",          # RUCOM: certified processing plants
        "subcontratos": "xzu3-gnau",     # RUCOM: formalisation subcontracts on titles
        "legalizacion": "7amp-4swy",     # RUCOM: legalisation / formalisation requests
        "reserva_especial": "f385-sqmw",  # RUCOM: special reserve area beneficiaries
        "anotaciones": "si2v-pbq5",      # National Mining Register annotations on titles
        "regalias": "r85m-vv6c",         # royalties paid and volumes by project
    }),
    "co_people": ("Colombia: PEPs, disciplinary sanctions, supervised entities, directors, declarations (datos.gov.co)", {
        "pep": "3qxn-uc22",              # politically exposed persons (Función Pública)
        "siri": "iaeu-rcn6",             # Procuraduría SIRI: disciplinary and criminal sanctions on individuals
        "sfc_entidades": "sr9n-792w",    # entities supervised by the Superfinanciera, with legal representative
        "sfc_directivos": "h44k-fvv7",   # directors of public entities supervised by the Superfinanciera
        "conflictos": "83qu-fqy5",       # conflict-of-interest declarations of officials
        "hidrocarburos": "2tv8-sxwz",    # ANH hydrocarbon contracts: contractor, operator, basin, stage
        "top10000": "6cat-2gcs",         # Supersociedades: the 10,000 largest companies
        "secop_proveedores": "qmzu-gj57",  # SECOP II registered suppliers with legal representative
        "secop_grupos": "ceth-n4bn",     # SECOP II supplier groups (consortia) and their members
        "juntas_1": "pfx5-fg9b",         # chamber of commerce: cancelled registrations and boards
        "juntas_2": "n7wu-anhk",         # Aguachica chamber: boards
        "juntas_3": "uqv9-4rwc",         # Oriente Antioqueño chamber: boards
        "resp_fiscal": "jr8e-e8tu",      # fiscal liability findings
    }),
    "co_regs": ("Colombia: sanctions, declarations, campaign finance, oil and gas production, regulated entities (datos.gov.co)", {
        "secop2_multas": "it5q-hg94",    # SECOP II fines and sanctions on contractors
        "sic_sanciones": "73dx-n59j",    # final sanctions imposed by the Superintendencia de Industria y Comercio
        "contadores": "fs36-azrv",       # Junta Central de Contadores: sanctioned accountants and statutory auditors
        "declaraciones_bienes": "8tz7-h3eu",  # asset declarations of public servants (Función Pública)
        "cuentas_claras_2019": "jgra-rz2t",   # CNE Cuentas Claras: campaign income 2019 (donors and candidates)
        "anh_crudo": "fdvb-hsrf",        # ANH crude production by field and operator
        "anh_gas": "5dux-bfvx",          # ANH gas production by field and operator
        "anh_regalias": "j7js-yk74",     # ANH royalties by field
        "anh_derechos": "55hp-hhm9",     # ANH economic rights collected, by contract
        "supersoc_obligados": "dd55-74ss",  # companies required to report to Supersociedades
        "supersoc_caratula": "6hqw-m3dm",   # Supersociedades NIIF filings: cover sheet (company, period, auditor)
        "supersoc_balance": "pfdp-zks5",    # NIIF statement of financial position
        "supersoc_resultados": "prwj-nzxa", # NIIF income statement
        "sic_fabricantes_importadores": "xtay-ctbb",  # SIC register of manufacturers, importers and service providers
        "fogacoop": "atd2-5jyz",         # cooperatives registered with Fogacoop
        "biocombustibles": "macx-96u2",  # producers of biodiesel and fuel ethanol (MinEnergía)
    }),
    "co_sanciones": ("Colombia: fines and sanctions on state contractors (SECOP)", {
        "multas_secop1": "4n4q-k399",   # fines and sanctions imposed on contractors, SECOP I
    }),
    "co_normas": ("Colombia: national legislation indexes (Presidencia, SUIN-Juriscol)", {
        "presidencia": "88h2-dykw",      # laws, decrees and other national norms published by the Presidency
        "suin": "fiev-nid6",             # norms loaded in SUIN-Juriscol (Ministry of Justice)
    }),
}


def ckan_latest(sid, title, api, pkg, pat):
    """The newest resource of a CKAN dataset whose name matches pat, stored gzipped."""
    import json, re
    import subprocess
    res = json.loads(subprocess.run(["curl", "-sSL", "--retry", "3", "--max-time", "120", f"{api}/api/3/action/package_show?id={pkg}"], capture_output=True, check=True).stdout)["result"]["resources"]
    res = [r for r in res if re.search(pat, r.get("url", "") or "", re.I)]
    res.sort(key=lambda r: r.get("created") or "", reverse=True)
    if not res:
        print(sid, "no resource"); return
    url = res[0]["url"]
    raw = pathlib.Path(f"/tmp/{sid}_{pathlib.Path(url).name}")
    subprocess.run(["curl", "-sSL", "--retry", "3", "--max-time", "3000", "-o", str(raw), url], check=True)
    p = pathlib.Path(str(raw) + ".gz")
    subprocess.run(["gzip", "-9", "-f", str(raw)], check=True)
    data = p.read_bytes()
    store_release(f"{sid}-files", title, p)
    print(sid, url, len(data), "bytes")


CKAN = {"br_rntrc": ("Brazil: road cargo carriers register (ANTT RNTRC)", "https://dados.antt.gov.br", "rntrc", r"transportadores_rntrc_\d+_\d+\.csv$")}


CKANQ = {
    "ar_justicia": ("Argentina: national company register (all provinces), officials' asset and prior-activity declarations (datos.jus.gob.ar)", "https://datos.jus.gob.ar", [
        ("Registro Nacional de Sociedades", r"\.(zip|csv)$", 3),
        ("Declaraciones Juradas Patrimoniales Integrales de carácter público", r"\.(zip|csv)$", 14),
        ("Declaraciones Juradas de actividades anteriores y posteriores a la función pública", r"\.(zip|csv)$", 8),
        ("Magistrados de la Justicia Federal y de la Justicia Nacional", r"\.(zip|csv)$", 2)]),
    "br_aneel": ("Brazil: ANEEL power sector: generation plants and their owners, sector agents and shareholdings (dadosabertos.aneel.gov.br)", "https://dadosabertos.aneel.gov.br", [
        ("SIGA - Sistema de Informações de Geração da ANEEL", r"\.csv$", 2),
        ("Agentes do Setor Elétrico", r"\.csv$", 3),
        ("Participação Acionária", r"\.csv$", 3),
        ("Composição Societária", r"\.csv$", 3)]),
    "ar_energia": ("Argentina: energy secretariat open data: oil and gas concessions and permits, operating companies, fuel outlets (datos.energia.gob.ar)", "http://datos.energia.gob.ar", [
        ("concesiones de explotación", r"\.csv$", 2), ("permisos de exploración", r"\.csv$", 2), ("empresas", r"\.csv$", 2), ("bocas de expendio", r"\.csv$", 2), ("regalías", r"\.csv$", 2), ("registro", r"\.csv$", 2), ("operadores", r"\.csv$", 2)]),
    "uy_recursos": ("Uruguay: mining titles, energy generators, fuel outlets, fishing and forestry permits (open data catalogue)", "https://catalogodatos.gub.uy", [
        ("títulos mineros", r"\.csv$", 2), ("minería", r"\.csv$", 2), ("generadores", r"\.csv$", 2), ("estaciones de servicio", r"\.csv$", 2), ("permisos de pesca", r"\.csv$", 2), ("zonas francas", r"\.csv$", 2), ("registro de empresas", r"\.csv$", 2), ("proveedores", r"\.csv$", 2)]),
    "ar_puertos": ("Argentina: vessel entries and departures at the Port of Buenos Aires and port registers (datos.transporte.gob.ar)", "https://datos.transporte.gob.ar", [
        ("Detalle de entrada y salida de buques", r"\.csv$", 12), ("buques", r"\.csv$", 6), ("puertos", r"\.csv$", 4), ("cargas", r"\.csv$", 4), ("contenedores", r"\.csv$", 4)]),
    "br_bndes": ("Brazil: BNDES development bank financing operations by client company (dadosabertos.bndes.gov.br)", "https://dadosabertos.bndes.gov.br", [
        ("Operações de financiamento", r"\.csv$", 3), ("Operações não automáticas", r"\.csv$", 2), ("Operações indiretas automáticas", r"\.csv$", 2), ("Operações de exportação", r"\.csv$", 3), ("Participações acionárias", r"\.csv$", 3), ("Renda variável", r"\.csv$", 3)]),
    "uy_empresas": ("Uruguay: companies created through Empresa en el Día, broadcasting licence holders (open data catalogue)", "https://catalogodatos.gub.uy", [
        ("Creación de Empresas a través de Empresa en el Dia", r"\.csv$", 100),
        ("Titularidad de servicios de difusión de contenido audiovisual", r"\.csv$", 2)]),
}


def ckan_query(sid, title, api, wants):
    """Resolve each dataset by its title, then store its newest matching resources."""
    import json, re, subprocess, urllib.parse
    urls = []
    for name, pat, most in wants:
        out = subprocess.run(["curl", "-sSL", "--retry", "3", "--max-time", "120", "-A", "Mozilla/5.0 (public-records archive)", f"{api}/api/3/action/package_search?rows=10&q=" + urllib.parse.quote(name)], capture_output=True).stdout
        try:
            hits = json.loads(out)["result"]["results"]
        except Exception:
            print(sid, name, "search failed"); continue
        hit = next((h for h in hits if (h.get("title") or "").strip().lower().startswith(name.lower()[:40])), None)
        if not hit:
            print(sid, name, "not found among", [(h.get("title") or "")[:70] for h in hits][:10]); continue
        res = [r for r in hit["resources"] if re.search(pat, (r.get("url") or "").split("?")[0], re.I)]
        res.sort(key=lambda r: r.get("created") or r.get("last_modified") or "", reverse=True)
        for r in res[:most]:
            print(sid, "resource", (r.get("name") or "")[:70], "|", r.get("size"), "|", r["url"][-90:])
            urls.append(r["url"])
    direct(sid, title, urls)


DIRECT = {"br_anp": ("Brazil: ANP authorised fuel distributors and gas facilities", [
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/dcl/planilha-aea-filiais.csv",
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/dcl/ce-cr.csv",
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/autorizacoes-gas-natural/autorizacoes-construcao-operacao-gas-natural.csv"]),
          "icij_fincen": ("ICIJ FinCEN Files: transactions flagged in US suspicious-activity reports (published dataset)", [
    "https://media.icij.org/uploads/2020/09/download_data_fincen_files.zip"]),
          "sanctions": ("Sanctions lists: US Treasury OFAC (SDN and consolidated), United Nations Security Council, UK consolidated list", [
    "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML",
    "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONSOLIDATED.XML",
    "https://scsanctions.un.org/resources/xml/en/consolidated.xml",
    "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.xml",
    "https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw"]),
          "br_sancoes": ("Brazil: debarred and sanctioned companies and people (CEIS, CNEP, CEPIM) and leniency agreements (CGU)", [
    "https://portaldatransparencia.gov.br/download-de-dados/ceis/20261210", "https://portaldatransparencia.gov.br/download-de-dados/ceis/20261209", "https://portaldatransparencia.gov.br/download-de-dados/ceis/20261208", "https://portaldatransparencia.gov.br/download-de-dados/cnep/20261210", "https://portaldatransparencia.gov.br/download-de-dados/cnep/20261209", "https://portaldatransparencia.gov.br/download-de-dados/cnep/20261208", "https://portaldatransparencia.gov.br/download-de-dados/cepim/20261210", "https://portaldatransparencia.gov.br/download-de-dados/cepim/20261209", "https://portaldatransparencia.gov.br/download-de-dados/cepim/20261208", "https://portaldatransparencia.gov.br/download-de-dados/acordos-leniencia/20261210", "https://portaldatransparencia.gov.br/download-de-dados/acordos-leniencia/20261209", "https://portaldatransparencia.gov.br/download-de-dados/acordos-leniencia/20261208", "https://portaldatransparencia.gov.br/download-de-dados/ceaf/20261211", "https://portaldatransparencia.gov.br/download-de-dados/ceaf/20261210", "https://portaldatransparencia.gov.br/download-de-dados/ceaf/20261209"]),
          "ar_lineup": ("Argentina: grain vessels loaded and announced by port and terminal (line-up, Secretaría de Agricultura) - dated snapshots", [
    "https://www.magyp.gob.ar/sitio/areas/ss_mercados_agropecuarios/logistica/_archivos/000022_Posici%C3%B3n%20de%20Buques%20en%20Puertos%20y%20Anunciados%20(Line%20up)/buques_cargados_y_anunciados.xlsx",
    "https://www.magyp.gob.ar/sitio/areas/ss_mercados_agropecuarios/logistica/_archivos/000022_Posici%C3%B3n%20de%20Buques%20en%20Puertos%20y%20Anunciados%20(Line%20up)/000053_Movimientos%20Portuarios%20Internos%20-%20Actual.pdf"]),
          "pa_agentes": ("Panama: shipping agencies authorised by the Panama Canal Authority (ACP list)", [
    "https://pancanal.com/wp-content/uploads/2026/08/Listado-de-Agencias-Navieras-actualizado-aug-2026.pdf"]),
          "py_sanciones": ("Paraguay: sanctions on state suppliers, current and historical (DNCP)", [
    "https://www.contrataciones.gov.py/buscador/sanciones.csv?incluir_no_vigentes=1"]),
          "cl_sma": ("Chile: environmental sanction proceedings (Superintendencia del Medio Ambiente, SNIFA open data)", [
    "https://drive.google.com/uc?export=download&id=1hPEwmUFZpmD7xFbJy-kjhhzjplnUB1mH"]),
          "br_cvm_extra": ("Brazil: CVM sanction proceedings and registers of portfolio managers, auditors, advisers and funds (dados.cvm.gov.br)", [
    "https://dados.cvm.gov.br/dados/PROCESSO/SANCIONADOR/DADOS/processo_sancionador.zip",
    "https://dados.cvm.gov.br/dados/ADM_CART/CAD/DADOS/cad_adm_cart.zip",
    "https://dados.cvm.gov.br/dados/AUDITOR/CAD/DADOS/cad_auditor.zip",
    "https://dados.cvm.gov.br/dados/AGENTE_AUTON/CAD/DADOS/cad_agente_auton.zip",
    "https://dados.cvm.gov.br/dados/CONSULTOR_VLMOB/CAD/DADOS/cad_consultor_vlmob.zip",
    "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/cad_fi.csv",
    "https://dados.cvm.gov.br/dados/INTERMED/CAD/DADOS/cad_intermed.zip"]),
          "br_pep": ("Brazil: politically exposed persons (CGU, Portal da Transparência)", [
    "https://portaldatransparencia.gov.br/download-de-dados/pep/202611", "https://portaldatransparencia.gov.br/download-de-dados/pep/202610"]),
          "uy_open": ("Uruguay: sanctions on companies, politically exposed persons, industrial companies, state-enterprise companies (open data catalogue)", [
    "https://catalogodatos.gub.uy/dataset/85e54885-c53d-45b5-893c-02471cb0f44d/resource/fcdb2d2b-eecb-44c1-a079-92b79c2fefcb/download/datos_sanciones_2017_2025.csv",
    "https://catalogodatos.gub.uy/dataset/8fa60d47-b81e-4780-86dc-8985ab3589d7/resource/4c6cf3a6-488a-41a7-a7e3-4061f682d2eb/download/registro-de-sanciones-marzo-2025.csv",
    "https://catalogodatos.gub.uy/dataset/bcf06dc6-c41e-4307-b466-8168e7556542/resource/fdb17214-13a8-4604-acec-b11a1c612957/download/lista-actualizada-de-pep.csv",
    "https://catalogodatos.gub.uy/dataset/575ccb87-ae74-4dcd-ba4b-cf050bd8e08a/resource/e56d1949-3e94-42a9-801f-c6d2523b185d/download/empresasdei_20230330.csv",
    "https://transparenciapresupuestaria.opp.gub.uy/sites/default/files/datos-abiertos/eepp_SociedadesAnonimas2018.csv"])}


def direct(sid, title, urls):
    import subprocess
    for url in urls:
        import re as _re, urllib.parse as _up
        u = _up.urlparse(url)
        name = pathlib.Path(u.path).name if "?" not in url else u.netloc.split(".")[-3] + "_" + pathlib.Path(u.path).parent.name
        if name.isdigit() and sid != "br_pep":
            name = pathlib.Path(u.path).parent.name + "_" + name
        raw = pathlib.Path(f"/tmp/{sid}_{now()[:10]}_{u.netloc.split('.')[-2]}_{_re.sub(r'[^A-Za-z0-9._-]', '_', name)}")
        r = subprocess.run(["curl", "-sSL", "--retry", "3", "--max-time", "900", "-A", "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)", "-o", str(raw), url])
        if r.returncode or not raw.exists() or raw.stat().st_size < 200:
            print(sid, url, "failed"); continue
        subprocess.run(["gzip", "-9", "-f", str(raw)], check=True)
        store_release(f"{sid}-files", title, pathlib.Path(str(raw) + ".gz"))
        print(sid, url, "stored")


def main(sid):
    if sid in DIRECT:
        return direct(sid, *DIRECT[sid])
    if sid in CKANQ:
        return ckan_query(sid, *CKANQ[sid])
    if sid in CKAN:
        return ckan_latest(sid, *CKAN[sid])
    title, sets = SETS[sid]
    for name, ds in sets.items():
        try:
            raw = get(f"https://www.datos.gov.co/api/views/{ds}/rows.csv?accessType=DOWNLOAD", timeout=600)
        except Exception as e:
            print(sid, name, "failed", repr(e)[:200]); continue
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        p = pathlib.Path(f"/tmp/{sid}_{name}_{now()[:10]}.csv.gz")
        with gzip.open(p, "wb") as fh:
            fh.write(data)
        store_release(f"{sid}-files", title, p)
        print(sid, name, len(data), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
