# Work queue

Principle: the app is a one-stop shop, not a jumping-off point. Every field an official source publishes about a company
or person is kept and shown in the app itself; links to the original are for verification only.

Standing priority: the fullest possible profile of every company in the app, with its directors, officers, legal
representatives and shareholders wherever an official source publishes them, linked both ways (company to people,
person to companies), searchable in the app and summarisable.

## Companies, directors and shareholders (in order)
1. Peru: legal representatives and shareholders from the OSCE supplier register (RNP); appointments, formations and
   bankruptcies from El Peruano; branches (padrón local anexo) and SUNAT special registers into each profile;
   district names for ubigeo codes.
2. Argentina: IGJ officers and partners (done, in build); add Boletín Oficial second-section notices (formations,
   director appointments) linked by company name/CUIT; CNV-listed companies.
3. Brazil: CNPJ partners and shareholders (in build once download completes); establishments (addresses, status,
   activity) for kept companies.
4. Chile: SII company lists (activity, size band, address, start date); Diario Oficial company extracts
   (constitutions and amendments name partners); InfoLobby representatives linked to companies.
5. Colombia: RUES with every field incl. legal representative (done); CIIU activity names; establishments; SECOP II
   supplier records.
6. Paraguay: RUC (done); DNCP supplier records (representatives, ownership declarations) - DNCP refuses connections from
   GitHub's servers, find another route; Gaceta Oficial company notices; beneficial-owner register (MEF) if published.
7. Mexico: PSM commercial notices, DENUE, IMPI trademark owners.
8. Ecuador: Supercias directory, shareholders and rankings where reachable.
9. Panama: company formations and changes from the Gaceta Oficial; PanamaCompra.
10. Guyana and Suriname: gazette company notices, regulator licence holders, EITI beneficial owners, court rulings.
11. Costa Rica: SICOP procurement suppliers; Hacienda taxpayer status by ID for companies already known; La Gaceta and
    Boletín Judicial notices (formations, appointments, edicts).
12. Guatemala: Guatecompras supplier register (NIT, names, representatives where published); Diario de Centro América
    notices; Registro Mercantil only if it publishes data openly.
13. Ecuador: Supercias company directory (bulk); Uruguay: RUPE state-supplier register and IMPO gazette; Honduras:
    ONCAE suppliers and La Gaceta; Panama: PanamaCompra suppliers and Gaceta Oficial company notices; Mexico: DENUE
    (legal names of every business), CompraNet suppliers, PSM notices; Venezuela and Nicaragua: gazette notices only.
14. Belize: Belize Gazette notices, court judgments (the companies registry site does not resolve). El Salvador: Diario
    Oficial notices, Transparencia portal; COMPRASAL has a captcha, CNR registry refuses automated access.
15. Brazil case files ("Special collections"): Banco Master (STF case unsealed 10 Sep 2026; PF Operação Compliance Zero;
    BCB liquidation acts; Senate CPI do Crime Organizado and CPMI do INSS documents lists, hearings and reports; TCU) and
    Lava Jato (MPF case pages, charges, leniency and plea agreements made public, JFPR/STF decisions), with every person
    and company named linked to the registers.
16. Cross-source name matching: one company or person shown once, with every record that names them.

## Legal records (as comprehensive as possible, every country; shown in each company's and person's profile)
Matched by tax ID where the source has one, otherwise by exact name with the match shown as "name match".
Only official sources; no captcha or login circumvention (where a court search is captcha-protected, use published
judgments, gazette edicts and official bulletins instead).
- Brazil: DataJud (CNJ) case metadata; national court communications bulletin (Comunica/DJEN, searchable by party);
  CEIS, CNEP and CEPIM sanctions registers; TCU disqualified bidders; CADE decisions.
- Mexico: DOF edicts and concursos mercantiles; SAT 69-B (fake invoicing) and Article 69 lists; SCJN judgments;
  public-procurement sanctioned suppliers (Función Pública).
- Colombia: Supersociedades insolvency and liquidation lists; SECOP fines and sanctions; Constitutional Court and other
  high-court judgments; national process search (CPNU) if automated access is allowed; SIC competition sanctions.
- Argentina: Boletín Oficial edicts, bankruptcies and insolvency (second section); CSJN judgments; CNV sanctions;
  procurement sanctions (ONC); BCRA sanctions.
- Peru: OSCE Tribunal sanctions and debarred suppliers; INDECOPI insolvency and competition decisions; El Peruano
  judicial edicts; SUNAFIL sanctions; Constitutional Tribunal and Supreme Court judgments.
- Chile: Superintendencia de Insolvencia bulletin (liquidations, reorganisations); CMF sanctions; published court
  judgments; Tribunal de Contratación Pública; TDLC competition rulings.
- Paraguay: CSJ judgments; DNCP sanctions; gazette edicts.
- Ecuador: SATJE case search if automated access is allowed; Supercias interventions and liquidations; SERCOP
  sanctions; Constitutional Court judgments.
- Panama, Uruguay, Honduras, Nicaragua, Venezuela: gazette edicts, published judgments, procurement sanctions.
- Guyana and Suriname: court judgments (Suriname collecting), gazette notices, regulator enforcement notices.

## Further categories (approved 2026-12-10; room comes from splitting into several apps)
In order. Every item is official public data that links to a company or a person.
1. Securities regulators (listed and regulated companies: directors, major shareholders, filings): Brazil CVM open
   data (administrators, shareholders, FRE/ITR/DFP); Chile CMF (owners, directors, filings); Argentina CNV (AIF filings,
   directors); Peru SMV; Colombia SFC/RNVE; Mexico CNBV/BMV issuers.
2. Political finance: campaign donations and spending, and candidates' declared assets. Brazil TSE; Chile Servel;
   Colombia Cuentas Claras; Peru ONPE Claridad; Mexico INE; Argentina CNE.
3. Officials' asset and interest declarations: Chile InfoProbidad (collected); Argentina Oficina Anticorrupción;
   Peru Contraloría; Colombia Ley 2013 (SIGEP); Brazil candidate assets (TSE); Paraguay Contraloría.
4. Public procurement for every country, joined to the supplier's company profile: Brazil PNCP and Portal da
   Transparência; Chile Mercado Público; Mexico CompraNet; Peru SEACE; Argentina COMPR.AR; Paraguay DNCP (collected);
   Ecuador SERCOP; Uruguay ARCE; Colombia SECOP (collected).
5. Government payments and grants by recipient: Brazil Portal da Transparência; Chile; Mexico; Colombia.
6. Tax and regulatory debtor and blacklists: Brazil PGFN dívida ativa; Peru SUNAT coactive debtors; Mexico SAT 69/69-B;
   Brazil "lista suja" (forced labour); Brazil IBAMA fines and embargoes; Chile SMA sanctions; Peru OEFA; Colombia ANLA.
7. Natural resources: mining concessions and titles (Brazil ANM SIGMINE, Peru INGEMMET, Chile Sernageomin, Colombia ANM,
   Ecuador ARCOM, Mexico, Guyana GGMC collected); oil and gas contracts and production by operator (ANP, ANH,
   Perupetro, CNH, Argentina Energy Secretariat).
8. Aircraft and vessel registers with owners and operators: Brazil ANAC RAB; Argentina ANAC; others where published.
9. Lobbying and visitor logs for every country: Peru visitor registers; Colombia; Mexico; (Chile, Argentina, Brazil
   collected).
10. Congress: bills, votes, members' interests, hearings; and official gazettes for every country (Brazil DOU, Peru
    El Peruano, Colombia Diario Oficial, Chile Diario Oficial including company extracts, Ecuador Registro Oficial).
11. Nonprofit and foundation registers; public-sector payrolls where published by name.

## Energy, mining, metals, commodities, trade and shipping (every country; 'Energy, mining and trade' on each country page)
1. Mining rights and holders: Brazil ANM SIGMINE, Peru INGEMMET, Chile Sernageomin, Colombia ANM titles, Ecuador ARCOM, Mexico concessions.
2. Royalties and production by company: Brazil CFEM, Peru MINEM, Colombia ANM royalties, Chile Cochilco.
3. Oil and gas production by operator/field/well: Argentina Energy Secretariat (by well), Brazil ANP, Colombia ANH, Mexico CNH;
   contracts and rounds: ANP, ANH, Perupetro, CNH, Staatsolie; Brazil fuel import/distribution authorisations; ANEEL and CNE generation.
4. EITI company payments: Colombia, Peru, Argentina, Ecuador, Guyana, Suriname, Trinidad and Tobago, Dominican Republic.
5. Customs declarations naming companies: Ecuador SENAE, Peru SUNAT exporters, Paraguay, Chile (check); Brazil exporting-company lists.
6. Ports and shipping: Brazil ANTAQ, Chile DIRECTEMAR, Peru APN, Panama Canal statistics; vessel registers.

## Caribbean (in the Mexico, Central America and Caribbean app)
- Dominican Republic: DGII full RNC list (bulk download), DGII list of debtors with final debts, DGCP procurement
  suppliers and contracts, Tribunal Constitucional and Supreme Court judgments.
- Puerto Rico: federal District Court dockets and parties (CourtListener), Supreme Court of Puerto Rico decisions,
  Comptroller's government-contracts register; Department of State corporations registry looked up per company.
- BVI, Anguilla, Antigua, St Kitts, St Lucia, Grenada, Dominica, St Vincent: Eastern Caribbean Supreme Court
  judgments (incl. BVI Commercial Court). BVI company register is paid per search: not bulk.
- Cayman, Bahamas, Jamaica, Trinidad and Tobago, Barbados, Curaçao, Aruba, Haiti: published court judgments, gazettes,
  free company-register searches where they exist (Jamaica, Trinidad) - check each.
- Political finance for Central America and the Caribbean where published (Guatemala TSE campaign reports 2019, 2023).

## App
- Full company page: every field from every source, people linked, related records, Summarise.
- Person page: every company a person is linked to, with roles and dates.
- "Legal and sanctions" section on each company and person page, included in Summarise.

## Other
- Boletín Oficial archive: fix plan for the throttled collection.

## Back of the queue: leak-based collections (a separate area of the app, clearly apart from the country pages)
- "Offshore leaks (ICIJ)": the ICIJ Offshore Leaks database (Panama, Pandora, Paradise Papers, Bahamas Leaks, Offshore
  Leaks), filtered to Latin American companies, people and intermediaries first; linked to the company and person
  search with a clear "leak-sourced" label. Data is already being collected (icij_offshore).
- "Reporting on leaks": published journalism built on hacked or leaked material (e.g. Guacamaya leaks coverage in
  Mexico, Chile, Peru, Colombia), linked to the companies and people named. Reporting only: never the raw stolen dumps.


## North lane audit (Mexico, Colombia, Andes, Central America, Caribbean), 2026-12-11
Collecting or loaded now: Colombia PEPs, SIRI, Superfinanciera entities and officers, conflict declarations, ANH contracts,
top 10,000, SECOP II suppliers and consortia, chamber boards, fiscal findings (sets copeople, cosecop); DIAN customs 2001 on
(co_dian, trade set); co_regs (SECOP II fines, SIC sanctions, sanctioned accountants, asset declarations, Cuentas Claras 2019,
ANH production and royalties by field and operator, Supersociedades NIIF filings, Fogacoop, biofuel producers).
Overlooked registers still to collect, in order:
1. Mexico: Directorio de Proveedores y Contratistas Sancionados (Secretaría Anticorrupción); PDN S3 sanctioned public servants and
   individuals (plataformadigitalnacional.org is reachable from GitHub); CNE/CRE fuel permits (datos.gob.mx dataset "petroliferos")
   and hydrocarbon import/export permits (dataset comercio_exterior_hidrocarburos_importaciones_exportaciones_2026); mining
   concessions (Cartografía Minera); CNBV Padrón de Entidades Supervisadas and CNBV sanctions; CONDUSEF SIPRES; IFECOM concursos.
   Blocker: datos.gob.mx, cre.gob.mx, funcionpublica and economia.gob.mx refuse or time out from GitHub's runners (403 / no answer);
   do not route around it: use only hosts that answer, or files the user downloads.
2. Dominican Republic (datos.gob.do answers): DGCP Proveedores del Estado 2005-2026 and Proveedores Inhabilitados 2010-2026;
   DGM Listado General de Derechos Mineros and Registro Público de Derechos Mineros; MEM concessions 1958-2026; Superintendencia
   de Bancos sanctions statistics; MICM certified MSMEs.
3. Panama (datosabiertos.gob.pa answers): SMV investment companies and registered entities; ASEP concessions (in operation,
   granted, in process).
4. Colombia, more: Supersociedades full NIIF statements (cash flow, OCI), MinTrabajo sanctions, SIMIT (no: individuals' traffic fines).
5. Ecuador, Guatemala (catalogue APIs refuse GitHub: 403), Costa Rica (522), Honduras (timeout), El Salvador (no DNS): check
   each regulator's own site case by case. Done 2026-12-11: SUGEF (entities, conglomerates, sanctions), SIBOIF (institutions,
   sanctions), CNBS (remittance companies with directors and shareholders, adjusters) loaded (set regs, ca_regs collector,
   weekly). Refuse or time out from GitHub: all gob.ec sites but Supercias (SERCOP, Superbancos, ARCERNNR), Guatecompras,
   SIB and MEM Guatemala, Honducompras, SISCAE/NicaraguaCompra, SSF El Salvador. CNBS registrospublicos grids need a login
   Procurement rechecked 13:25: COMPRASAL (El Salvador) serves only a JavaScript shell (no OCDS, /api/ocds 404);
   transparencia.gob.sv/institutions/dgcp answers but lists only document downloads, no supplier or sanction tables;
   NicaraguaCompra/ocds.ni, Belize and Guyana open-data portals do not answer; dgcp.gob.do answers 403 and its
   inhabilitados subdomain does not answer (DGCP API contratos works; proveedores endpoint returns 500 server side).
   (not used). SUGEVAL RNVI (issuers, disciplinary measures) sits behind F5 bot defence (TSPD challenge): not used. Mexico PDN Sistema 3 v2 loaded (16
   companies, 1,408 named servants/individuals; older v1 records are not exposed by the PDN site).
6. Peru (rechecked 13:20): smv.gob.pe and datosabiertos.gob.pe answer 418 (bot block), sbs.gob.pe serves a script challenge,
   osinergmin 403, minem/ingemmet/indecopi/sunafil/contraloria apps do not answer; only gob.pe pages, portal.ingemmet (empty
   shell) and OEFA's site answer and hold no company lists. Not routed around; ask the user for SMV/SBS files.
   Earlier note: SMV publishes board composition and material events on datosabiertos.gob.pe (group superintendencia-del-mercado-de-valores-smv),
   but that portal answers 418 (bot block) to GitHub's runners, and geocatmin.ingemmet.gob.pe and osinergmin.gob.pe do not answer:
   not to be routed around; ask the user for the files, or use the SMV's own site (smv.gob.pe/SIMV) if it allows automated access.
Verified 2026-12-11 (item 7): no open declaration-level customs data with trader names for Ecuador (SENAE: paid request only),
   Mexico (pedimentos not public; SAT padrón lists collected as mx_padron), Dominican Republic (ONE microdata and DGA files have no
   importer; DGA/ONE catalogue blocks GitHub), Argentina (ARCA aggregates only; register suspensions in the Boletín Oficial).
   Caribbean and Guianas regulators 2026-12-11 (set regs, cb_regs/ve_regs collectors, weekly): Bermuda BMA, Barbados FSC, Jamaica FSC
   (trust/corporate providers only; entity pages are script-driven), St Kitts and Nevis FSRC, Turks and Caicos FSC, Belize Central
   Bank, Haiti BRH, Venezuela SUDEBAN loaded. Refuse GitHub: BVI FSC, Trinidad and Tobago SEC/Central Bank, Suriname CBvS,
   Curaçao CBCS, ECCB/ECSRC; no answer: Antigua, St Vincent, Grenada, Anguilla, Sint Maarten regulators, Guyana BoG and Belize
   FSC pages (script-driven), Cayman CIMA (search form only), Bahamas SCB (fee pages only; licensee search is a form).
   Mirror-trade view built from DIAN and SUNAT counterparties (build_mirror.py; both name the foreign supplier or consignee
   with its country). 13:40: the DIAN side had never matched (country names in capitals) - fixed; 26,000 mirror entities,
   Venezuela 611, Guyana 54, Suriname 13.
   Checked 07:40 on their own sites: Panama ANA (no statistics page), Nicaragua DGA (bare page), Belize Customs (no statistics),
   DR datos.gob.do DGA sets (aggregates by chapter, regime and trade agreement 2017-2026: no importer), COCATRAM (regional port
   aggregates), Panama Canal (aggregates), Panama AMP (ship registry is a per-vessel query: to check whether it allows a listing);
   Costa Rica PROCOMER directory (404), Guatemala export.gov.gt, Peru APN, Ecuador port authorities, Guyana MARAD, Suriname MAS
   (no answer). Found: Ecuador PRO ECUADOR exporter directory (ec_proecuador, collecting), Guyana petroleum agreements and
   licences (gy_petroleum documents, Records app), Staatsolie site answers (reports only).
   Ports rechecked 14:05: Panama AMP open data (353 datasets) holds only monthly port aggregates (containers, vehicles, fuel,
   fish landings, registry document counts); its ship-registry page is a fee table and the licence-cancellation list names
   seafarers (individuals, not taken). Suriname MAS answers: nautical shipping notices and a river marking list only.
   Guyana MARAD answers but its site has no vessel or agent lists. Bolipuertos SROP is a login-only operator register.
   Contecon, DP World Posorja, Cartagena and Buenaventura terminals: no DNS, 404 or empty page; APG Ecuador times out.
   No open port vessel-call list exists for these countries; the mirror-trade view is the trade coverage.
7. (added 05:24/05:26) Customs and trade, remaining countries. Verify declaration-level data for Ecuador (SENAE: check
   whether the importer RUC/name is published), Mexico (importer/exporter registers), Dominican Republic (DGA), Costa Rica,
   Panama, Guatemala, Bolivia, Honduras, El Salvador, Nicaragua, Belize, Argentina. Load what exists. For the rest (and for
   Venezuela, Guyana, Suriname, where none is known) build a "mirror trade" view: every counterparty located in those countries
   that is named in the Peru, Colombia, Uruguay and Brazil customs records held, plus exporter directories, port vessel-call lists
   and Guyana's published crude lift records.
