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
