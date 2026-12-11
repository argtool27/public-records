# public-records

Record archives: copies of records that Latin American governments publish openly (open-data files,
official gazettes, procurement and transparency portals), kept so they stay available if the original is
changed or removed.

- `data/<source>/manifest.json`: what was collected, when, with checksums.
- Releases `<source>-…`: the original files, exactly as published.
- `data/<source>/…`: extracted text where the source is a web page (for example an official gazette).

Collected hourly, politely (a few seconds between requests, pausing when a site asks), with an honest
user agent. Nothing is ever deleted; changed files are kept as new versions.

| Source | Country | What |
|---|---|---|
| cl_infolobby | Chile | Lobbying meetings, travel and gifts of officials (InfoLobby) |
| br_eagendas | Brazil | Diaries of federal executive officials (e-Agendas) |
| co_secop2_contracts | Colombia | SECOP II public contracts |
| py_dncp | Paraguay | Public procurement (open contracting) |
| mx_dof | Mexico | Diario Oficial de la Federación, full text |
| gy_petroleum | Guyana | Petroleum agreements, licences and reports (Ministry of Natural Resources) |
| br_congress | Brazil | Chamber of Deputies events and Senate committee agendas |
| ar_igj | Argentina | IGJ entities and their directors and officers; National Companies Register |
| pe_sunat_ruc | Peru | SUNAT taxpayer register (every RUC: name, status, address) |
| courts (courts.py) | Brazil | STJ judgment summaries (espelhos, 2023 on); TCU audit-court rulings naming major cases |
| courts (courts.py) | Colombia | Constitutional Court: register of every judgment, full text from 2023 |
| courts (courts.py) | Argentina | SAIJ court rulings (2023 on) and every CSJN ruling since 2000 |
| courts (courts.py) | Caribbean | Belize Senior Courts, Cayman courts, Jamaica Supreme Court, Puerto Rico Supreme Court, ECSC (ecsc.py) |
| courts (courts.py) | Central America | Guatemala Constitutional Court (list only: files refused), El Salvador judgments on corruption offences |
| courts (courts.py) | United States | Federal dockets on the region (CourtListener connector seed); DOJ releases with plea agreements and DPAs |
| br_cases | Brazil | Americanas and Banco Master: central bank, Chamber, Senate, CVM, MPF documents; MPF Lava Jato pages |
| leak_catalogue | Region | Catalogue of hacked and leaked datasets: descriptions only, never the data |

Court records: release `courts-files` (one merged file per source) and `courts-<source>` (originals: PDFs and pages, monthly zips).
Not collected (refused, login, or crawling disallowed; never worked around): STF portal and DJEN, SCJN, Peru Poder Judicial and
TC database, Chile judgment search (robots.txt), CCJ, Bolivia TCP API, Ecuador SACC, Costa Rica Nexus, Honduras, Venezuela TSJ.
The records app is built by `build-records.yml` (hourly and after each collection); `build-app.yml` builds the company registers.
