"""Keep the tables and lists published on regulators' web pages (Central America financial regulators: Costa Rica SUGEF,
Honduras CNBS, Nicaragua SIBOIF). Each page is fetched as published and its <table> elements (rows of cell texts, with
any link in a cell) and its lists of links are stored in data/<set>/<page_id>.json, with the fetch time. Re-read in full
each run. Usage: python3 html_tables.py <set>
"""
import html
import json
import re
import sys
from html.parser import HTMLParser

from common import DATA, Stop, get, load, now, save

SETS = {
    "cb_regs": ("Caribbean: financial regulators' registers of licensed and regulated entities (Bermuda BMA, St Kitts and Nevis FSRC, Bahamas Central Bank and SCB, Barbados FSC, Jamaica FSC, Cayman CIMA)", {
        "bm_bma_entities": "https://www.bma.bm/regulated-entities",
        "kn_fsrc_entities": "https://www.fsrc.kn/regulated-entities",
        "kn_fsrc_credit_unions": "https://www.fsrc.kn/regulated-entities/credit-unions",
        "kn_fsrc_development_bank": "https://www.fsrc.kn/regulated-entities/development-bank",
        "kn_fsrc_insurance_agents": "https://www.fsrc.kn/regulated-entities/domestic-insurance/insurance-agents",
        "kn_fsrc_insurance_brokers": "https://www.fsrc.kn/regulated-entities/domestic-insurance/insurance-brokers",
        "kn_fsrc_insurance_companies": "https://www.fsrc.kn/regulated-entities/domestic-insurance/insurance-companies",
        "kn_fsrc_escrow_agents": "https://www.fsrc.kn/regulated-entities/escrow-agents",
        "kn_fsrc_casinos": "https://www.fsrc.kn/regulated-entities/gaming-entities/casinos",
        "kn_fsrc_distributor": "https://www.fsrc.kn/regulated-entities/gaming-entities/distributor",
        "kn_fsrc_internet_gaming": "https://www.fsrc.kn/regulated-entities/gaming-entities/internet-gaming",
        "kn_fsrc_lottery": "https://www.fsrc.kn/regulated-entities/gaming-entities/lottery",
        "kn_fsrc_lottery_agents": "https://www.fsrc.kn/regulated-entities/gaming-entities/lottery-agents",
        "kn_fsrc_slot_operator": "https://www.fsrc.kn/regulated-entities/gaming-entities/slot-operator",
        "kn_fsrc_slot_parlour": "https://www.fsrc.kn/regulated-entities/gaming-entities/slot-parlour",
        "kn_fsrc_supplier": "https://www.fsrc.kn/regulated-entities/gaming-entities/supplier",
        "kn_fsrc_money_services_businesses": "https://www.fsrc.kn/regulated-entities/money-services-businesses",
        "bs_cbb_banks": "https://www.centralbankbahamas.com/bank-supervision/all-banks",
        "bs_cbb_bank_trust": "https://www.centralbankbahamas.com/bank-supervision/bank-and-trust-companies",
        "bs_cbb_credit_unions": "https://www.centralbankbahamas.com/bank-supervision/co-operative-credit-unions",
        "bs_cbb_money_transmission": "https://www.centralbankbahamas.com/bank-supervision/money-transmission-business",
        "bs_cbb_mt_providers": "https://www.centralbankbahamas.com/bank-supervision/money-transmission-service-providers",
        "bs_cbb_payment_providers": "https://www.centralbankbahamas.com/bank-supervision/payment-providers",
        "bs_scb_securities_firms": "https://scb.gov.bs/supervision/securities-industry-act/securities-firms/",
        "bs_scb_public_issuers": "https://scb.gov.bs/supervision/securities-industry-act/public-issuers/",
        "bs_scb_marketplaces": "https://scb.gov.bs/supervision/securities-industry-act/market-places-and-clearing-facilities/",
        "bs_scb_fund_administrators": "https://scb.gov.bs/supervision/investment-funds-act/fund-administrators/",
        "bs_scb_fund_managers": "https://scb.gov.bs/supervision/investment-funds-act/fund-managers/",
        "bs_scb_investment_funds": "https://scb.gov.bs/supervision/investment-funds-act/investment-funds/",
        "bs_scb_fcsp": "https://scb.gov.bs/supervision/financial-and-corporate-services-providers/financial-and-corporate-services/",
        "bb_fsc_entities": "https://www.fsc.gov.bb/regulated-entities",
        "jm_fsc_entities": "https://www.fscjamaica.org/regulated-entities-individuals/",
        "tc_fsc_banks_licensed_banks": "https://www.tcifsc.tc/banks-licensed-banks",
        "tc_fsc_company_managers_company_managers_agents": "https://www.tcifsc.tc/company-managers-company-managers-agents",
        "tc_fsc_domestic_insurance_insurance_agents": "https://www.tcifsc.tc/domestic-insurance-insurance-agents",
        "tc_fsc_domestic_insurance_insurance_brokers": "https://www.tcifsc.tc/domestic-insurance-insurance-brokers",
        "tc_fsc_domestic_insurance_insurance_companies": "https://www.tcifsc.tc/domestic-insurance-insurance-companies",
        "tc_fsc_domestic_insurance_insurance_sub_agents": "https://www.tcifsc.tc/domestic-insurance-insurance-sub-agents",
        "tc_fsc_international_insurance_insurance_managers": "https://www.tcifsc.tc/international-insurance-insurance-managers",
        "tc_fsc_international_insurance_non_us_direct_writers": "https://www.tcifsc.tc/international-insurance-non-us-direct-writers",
        "tc_fsc_investment_dealers_investment_dealers_and_advisors": "https://www.tcifsc.tc/investment-dealers-investment-dealers-and-advisors",
        "tc_fsc_investments_mutual_funds_exempt_mutual_funds": "https://www.tcifsc.tc/investments-mutual-funds-exempt-mutual-funds",
        "tc_fsc_investments_mutual_funds_mutual_fund_administrators": "https://www.tcifsc.tc/investments-mutual-funds-mutual-fund-administrators",
        "tc_fsc_money_transmitters_licensed_money_transmitters": "https://www.tcifsc.tc/money-transmitters-licensed-money-transmitters",
        "tc_fsc_trust_companies_licensed_trust_companies": "https://www.tcifsc.tc/trust-companies-licensed-trust-companies",
        "bz_cbb_domestic_banks": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/domestic-banks",
        "bz_cbb_international_banks": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/international-banks",
        "bz_cbb_credit_unions": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/credit-unions",
        "bz_cbb_moneylenders": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/moneylenders",
        "bz_cbb_other_fi": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/other-financial-institutions",
        "bz_cbb_psp": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/payment-service-providers",
        "bz_cbb_remittance": "https://www.centralbank.org.bz/home/core-functions/prudential-supervision/remittance-service-providers",
        "ht_brh_banks": "https://www.brh.ht/supervision-bancaire/liste-des-banques/",
        "ht_brh_transfer": "https://www.brh.ht/supervision/maisons-de-transfert/",
        "ht_brh_exchange": "https://www.brh.ht/supervision/agents-de-change-2/",
        "ht_brh_psp": "https://www.brh.ht/supervision/fournisseur-de-services-de-paiement-electronique-fspe/",
        "jm_fsc_insurance_companies": "https://www.fscjamaica.org/entity/insurance-companies/",
        "jm_fsc_insurance_intermediaries": "https://www.fscjamaica.org/entity/insurance-intermediaries/",
        "jm_fsc_investment_managers": "https://www.fscjamaica.org/entity/licensed-investment-managers/",
        "jm_fsc_pension_administrators": "https://www.fscjamaica.org/entity/licensed-pension-administrators/",
        "jm_fsc_retirement_schemes": "https://www.fscjamaica.org/entity/registered-retirement-schemes/",
        "jm_fsc_company_dealers": "https://www.fscjamaica.org/entity/company-dealers-and-investment-advisors/",
        "jm_fsc_individual_dealers": "https://www.fscjamaica.org/entity/individual-dealers-and-investment-advisors/",
    }),
    "ve_regs": ("Venezuela: SUDEBAN register of banks, entities in liquidation, bank directors and external professionals", {
        "ve_sudeban_banks": "https://sudeban.gob.ve/index.php/bancario/",
        "ve_sudeban_liquidation": "https://sudeban.gob.ve/index.php/entidad-en-proceso-de-liquidacion/",
        "ve_sudeban_directors": "https://sudeban.gob.ve/index.php/personal-directivo/",
        "ve_sudeban_professionals": "https://sudeban.gob.ve/index.php/registro-de-profesionales-externos/",
        "ve_sudeban_pos_providers": "https://sudeban.gob.ve/index.php/registro-proveedores-puntos-de-venta/",
    }),
    "ca_regs": ("Central America: financial regulators' registers of supervised institutions and sanctions (SUGEF, CNBS, SIBOIF)", {
        "cr_sugef_entidades": "https://www.sugef.fi.cr/entidades_supervisadas/lista_entidades_supervisadas_por_SUGEF.aspx",
        "cr_sugef_sanciones": "https://www.sugef.fi.cr/informacion_relevante/Sanciones/index.aspx",
        "cr_rnvi_todosparticipantes": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/TodosParticipantes",
        "cr_rnvi_emisores": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/Emisores",
        "cr_rnvi_puestosbolsa": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/PuestosBolsa",
        "cr_rnvi_safi": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/SAFI",
        "cr_rnvi_gruposfinancieros": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/GruposFinancieros",
        "cr_rnvi_custodios": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/Custodios",
        "cr_rnvi_calificadoras": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/Calificadoras",
        "cr_rnvi_auditoresexternos": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/AuditoresExternos",
        "cr_rnvi_agentescorredores": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/AgentesCorredores",
        "cr_rnvi_sociedadesfiduciarias": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/SociedadesFiduciarias",
        "cr_rnvi_sociedadestitularizadoras": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/SociedadesTitularizadoras",
        "cr_rnvi_proveedoresprecios": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/ProveedoresPrecios",
        "cr_rnvi_otrosparticipantes": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/Participantes/OtrosParticipantes",
        "cr_rnvi_medidas": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/MenuPrincipal/MedidasDisciplinarias",
        "cr_rnvi_opas": "https://serviciosexternos.sugeval.fi.cr/RNVIWeb/MenuPrincipal/Opas",
        "ni_siboif_bancos": "https://www.superintendencia.gob.ni/supervision/intendencia-bancos/instituciones",
        "ni_siboif_bancos_representacion": "https://www.superintendencia.gob.ni/supervision/intendencia-bancos/instituciones/oficinas-representacion",
        "ni_siboif_bancos_auditores": "https://www.superintendencia.gob.ni/supervision/intendencia-bancos/instituciones/auditores-externos",
        "ni_siboif_bancos_centrales_riesgo": "https://www.superintendencia.gob.ni/supervision/intendencia-bancos/instituciones/centrales-riesgos-privadas",
        "ni_siboif_tarjetas": "https://www.superintendencia.gob.ni/supervision/intendencia-bancos/emisores-tarjetas-no-bancarios",
        "ni_siboif_seguros": "https://www.superintendencia.gob.ni/supervision/intendencia-seguros/instituciones",
        "ni_siboif_seguros_comercializadores": "https://www.superintendencia.gob.ni/supervision/intendencia-seguros/instituciones-comercializadores-seguros",
        "ni_siboif_seguros_auxiliares": "https://www.superintendencia.gob.ni/supervision/intendencia-seguros/instituciones-auxiliares-seguros-externos",
        "ni_siboif_reaseguro_corredores": "https://www.superintendencia.gob.ni/supervision/intendencia-seguros/instituciones-sociedades-corredores-reaseguro/corredores-reaseguro",
        "ni_siboif_reaseguro_sociedades": "https://www.superintendencia.gob.ni/supervision/intendencia-seguros/instituciones-sociedades-corredores-reaseguro/sociedades-reaseguro",
        "ni_siboif_valores_emisores": "https://www.superintendencia.gob.ni/supervision/intendencia-valores/emisores",
        "ni_siboif_valores_instituciones": "https://www.superintendencia.gob.ni/supervision/intendencia-valores/instituciones",
        "ni_siboif_almacenes": "https://www.superintendencia.gob.ni/supervision/intendencia-almacenes/instituciones",
        "hn_cnbs_auditores": "https://www.cnbs.gob.hn/registros-publicos/registro-de-auditores-externos/",
        "hn_cnbs_remesadoras": "https://www.cnbs.gob.hn/registros-publicos/registro-de-sociedades-remesadoras/",
        "hn_cnbs_actuarios": "https://www.cnbs.gob.hn/registros-publicos/registro-de-actuarios/",
        "hn_cnbs_ajustadores": "https://www.cnbs.gob.hn/registros-publicos/registro-de-ajustadores-de-perdidas-y-auxiliares-de-seguros/",
        "hn_cnbs_supervisadas": "https://www.cnbs.gob.hn/instituciones-supervisadas/",
        "hn_cnbs_rp_auditores": "https://registrospublicos.cnbs.gob.hn/AuditoresExternos/Home",
        "ni_siboif_instituciones": "https://www.superintendencia.gob.ni/consultas/instituciones",
        "ni_siboif_sanciones": "https://www.superintendencia.gob.ni/nosotros/informacion-publica/sanciones",
        "ni_siboif_peritos": "https://www.superintendencia.gob.ni/noticias/registro-de-peritos-valuadores-repev-siboif",
    }),
}


# pages whose current list is a PDF linked from the first table: the newest link matching the pattern is fetched and its text kept
PDF_LATEST = {"cr_sugef_entidades": r"entidades_fiscalizadas/actual/\d{4}_\d{2}\.pdf$", "hn_cnbs_remesadoras": r"RegistroRemesadoras", "hn_cnbs_actuarios": r"GPUF-REGISTRO-ACTUARIOS",
              "hn_cnbs_ajustadores": r"AUXILIARES-SEGUROS-INSCRITOS", "hn_cnbs_auditores": r"RAE_Inscritos_[AB]"}
PDF_LATEST.update({"ht_brh_banks": r"\.pdf", "ve_sudeban_directors": r"\.pdf", "ve_sudeban_professionals": r"\.(pdf|xls)", "ve_sudeban_pos_providers": r"\.(pdf|xls)", "ve_sudeban_liquidation": r"\.pdf",
                   "bs_cbb_bank_trust": r"\.pdf", "bs_cbb_credit_unions": r"\.pdf", "bs_cbb_money_transmission": r"\.pdf", "bs_cbb_mt_providers": r"\.pdf", "bs_cbb_payment_providers": r"\.pdf",
                   "bb_fsc_entities": r"viewPDF/documents/", "jm_fsc_entities": r"List-of-(CSPs|TSPs|TCSPs)"})
PDF_ALL = {"hn_cnbs_auditores", "bb_fsc_entities", "jm_fsc_entities"}   # every matching link, not only the newest
PDF_FIRST = {"bs_cbb_bank_trust", "bs_cbb_credit_unions", "bs_cbb_money_transmission", "bs_cbb_mt_providers", "bs_cbb_payment_providers"}   # the first listed document (newest)


def pdf_text(raw):
    import io
    import pypdf
    r = pypdf.PdfReader(io.BytesIO(raw))
    return [(pg.extract_text() or "") for pg in r.pages]


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.stack, self.links, self.headings = [], [], [], []
        self.cell, self.href, self.in_a, self.a_text, self.h = None, None, False, "", None
        self.skip = 0
        self.items, self.li = [], None
        self.lines, self.nav = [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in ("nav", "header", "footer"):
            self.nav += 1
        elif tag == "table":
            self.stack.append([])
        elif tag == "tr" and self.stack:
            self.stack[-1].append([])
        elif tag in ("td", "th") and self.stack and self.stack[-1]:
            self.cell = {"t": "", "h": tag == "th", "l": None}
        elif tag == "a":
            self.in_a, self.a_text, self.href = True, "", a.get("href")
            if self.cell is not None and self.href:
                self.cell["l"] = self.href
        elif tag in ("h1", "h2", "h3", "h4"):
            self.h = ""
        elif tag == "br" and self.cell is not None:
            self.cell["t"] += " "
        elif tag in ("li", "p", "dd", "dt") and self.cell is None:
            self.li = ""

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("nav", "header", "footer"):
            self.nav = max(0, self.nav - 1)
        elif tag in ("td", "th") and self.cell is not None:
            if self.stack and self.stack[-1]:
                self.stack[-1][-1].append(self.cell)
            self.cell = None
        elif tag == "table" and self.stack:
            t = self.stack.pop()
            rows = [[{"t": re.sub(r"\s+", " ", c["t"]).strip(), **({"h": True} if c["h"] else {}), **({"l": c["l"]} if c["l"] else {})} for c in r] for r in t if r]
            if rows:
                self.tables.append(rows)
        elif tag == "a" and self.in_a:
            self.in_a = False
            t = re.sub(r"\s+", " ", self.a_text).strip()
            if self.href and t:
                self.links.append({"t": t, "l": self.href})
        elif tag in ("h1", "h2", "h3", "h4") and self.h is not None:
            self.headings.append(re.sub(r"\s+", " ", self.h).strip()); self.h = None
        elif tag in ("li", "p", "dd", "dt") and self.li is not None:
            t = re.sub(r"\s+", " ", self.li).strip()
            if t and len(self.items) < 5000:
                self.items.append(t)
            self.li = None

    def handle_data(self, d):
        if self.skip:
            return
        if not self.nav and len(self.lines) < 8000:
            t = re.sub(r"\s+", " ", d).strip()
            if len(t) >= 2:
                self.lines.append(t)
        if self.cell is not None:
            self.cell["t"] += d
        if self.in_a:
            self.a_text += d
        if self.h is not None:
            self.h += d
        if self.li is not None:
            self.li += d


def main(sid):
    title, pages = SETS[sid]
    man = load(f"{sid}/manifest.json", {"source": title})
    n = 0
    try:
        for pid, url in pages.items():
            try:
                raw = get(url, pause=3, timeout=120)
            except Stop:
                raise
            except Exception as e:
                print(pid, "failed", str(e)[:120]); continue
            try:
                txt = raw.decode("utf-8")
            except UnicodeDecodeError:
                txt = raw.decode("latin-1")
            p = P()
            p.feed(txt)
            out = {"id": pid, "url": url, "fetched": now(), "headings": p.headings[:200], "items": p.items, "lines": p.lines, "tables": p.tables, "links": p.links[:2000], "title": (re.search(r"<title>(.*?)</title>", txt, re.S | re.I) or [None, ""])[1].strip()}
            (DATA / sid).mkdir(parents=True, exist_ok=True)
            (DATA / sid / f"{pid}.json").write_text(json.dumps(out, ensure_ascii=False))
            print(f"{pid}: {len(p.tables)} tables ({sum(len(t) for t in p.tables)} rows), {len(p.links)} links")
            n += 1
            if pid in PDF_LATEST:
                import urllib.parse
                ordered = [c["l"] for t in p.tables for r in t for c in r if c.get("l") and re.search(PDF_LATEST[pid], c["l"])] + [l["l"] for l in p.links if re.search(PDF_LATEST[pid], l["l"])]
                if pid in PDF_FIRST:   # the row with the newest "Date Issued"
                    dated = [(max([c["t"] for c in r if re.fullmatch(r"\d{4}-\d\d-\d\d", c["t"])] or [""]), next((c["l"] for c in r if c.get("l") and re.search(PDF_LATEST[pid], c["l"])), None)) for t in p.tables for r in t]
                    dated = [x for x in dated if x[1]]
                    cands = [max(dated)[1]] if dated else ordered[:1]
                else:
                    cands = sorted(set(ordered)) if pid in PDF_ALL else sorted(set(ordered))[-1:]
                for i, c in enumerate(cands):
                    u = urllib.parse.urljoin(url, c)
                    try:
                        pages = pdf_text(get(u, pause=3, timeout=300))
                        (DATA / sid / f"{pid}__pdf{i or ''}.json").write_text(json.dumps({"id": pid, "pdf_url": u, "fetched": now(), "pages": pages}, ensure_ascii=False))
                        print(f"{pid}: pdf {u[-40:]}: {len(pages)} pages, {sum(len(x) for x in pages)} chars")
                    except Stop:
                        raise
                    except Exception as e:
                        print(pid, "pdf failed", str(e)[:120])
    except Stop as e:
        print("stopped:", e)
    man.update({"last_run": now(), "pages": n})
    save(f"{sid}/manifest.json", man)


if __name__ == "__main__":
    main(sys.argv[1])
