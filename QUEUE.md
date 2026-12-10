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

