"""Check how company and gazette sources publish (manual run)."""
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def show("PY dncp api", "https://www.contrataciones.gov.py/datos/api/v3/doc/", r'href="([^"]*)"')
show("PY dncp proveedores", "https://www.contrataciones.gov.py/datos/api/v3/doc/search/proveedores?q=petropar", raw=1500)
show("PY dncp datos", "https://www.contrataciones.gov.py/datos/data", r'href="([^"]*(?:proveedor|supplier|zip|csv)[^"]*)"')
show("PY dncp bulk", "https://www.contrataciones.gov.py/datos/descargas", r'href="([^"]*(?:proveedor|zip|csv|json)[^"]*)"')
show("PY ocds parties", "https://www.contrataciones.gov.py/datos/api/v3/doc/ocds/releases?q=petropar&items_per_page=1", raw=1500)
show("PY beneficiarios", "https://www.economia.gov.py/index.php/registro-de-beneficiarios-finales", r'href="([^"]*)"')
show("PY rapejbf", "https://rapejbf.economia.gov.py/", raw=600)
show("PY datos abiertos", "https://www.datos.gov.py/api/3/action/package_search?q=empresas&rows=10", r'"url": "([^"]+)"')
show("PY datos sociedades", "https://www.datos.gov.py/api/3/action/package_search?q=sociedades&rows=10", r'"title": "([^"]+)"')
show("PY gaceta", "https://www.gacetaoficial.gov.py/", r'href="([^"]*)"')
show("PY seprelad", "https://www.seprelad.gov.py/", r'href="([^"]*(?:beneficiari|registro)[^"]*)"')
show("PY dnit datos", "https://www.dnit.gov.py/web/portal-institucional/datos-abiertos", r'href="([^"]*)"')
