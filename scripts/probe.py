"""Check how company and gazette sources publish (manual run)."""
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def show("MX denue", "https://www.inegi.org.mx/app/descarga/?ti=6", r'href="([^"]*denue[^"]*\.zip[^"]*)"')
show("MX denue direct", "https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_csv.zip", raw=4)
show("MX compranet", "https://upcp-compranet.buengobierno.gob.mx/", raw=200)
show("MX datos rupc", "https://www.datos.gob.mx/api/3/action/package_search?q=proveedores%20contratistas&rows=8", r'"url": "([^"]+)"')
show("EC supercias dir", "https://appscvsmovil.supercias.gob.ec/ranking/reporte.html", r'href="([^"]*)"')
show("EC supercias bd", "https://www.supercias.gob.ec/portalscvs/index.htm", r'href="([^"]*(?:directorio|xlsx|zip|csv)[^"]*)"')
show("EC datos", "https://www.datosabiertos.gob.ec/api/3/action/package_search?q=companias&rows=10", r'"url": "([^"]+)"')
show("CR sicop datos", "https://www.sicop.go.cr/moduloBid/common/index.jsp", raw=200)
show("CR datos", "https://datosabiertos.presidencia.go.cr/api/3/action/package_search?q=proveedores&rows=8", r'"url": "([^"]+)"')
show("CR hacienda api", "https://api.hacienda.go.cr/fe/ae?identificacion=3101005744", raw=600)
show("GT guatecompras datos", "https://datos.minfin.gob.gt/api/3/action/package_search?q=proveedores&rows=10", r'"url": "([^"]+)"')
show("GT guatecompras ocds", "https://ocds.guatecompras.gt/", raw=400)
show("GT gc proveedores", "https://www.guatecompras.gt/proveedores/consultaProveeAdj.aspx", raw=200)
show("PA panamacompra", "https://www.panamacompra.gob.pa/", raw=200)
show("PA datos", "https://www.datosabiertos.gob.pa/api/3/action/package_search?q=proveedores&rows=8", r'"url": "([^"]+)"')
show("UY rupe", "https://catalogodatos.gub.uy/api/3/action/package_search?q=rupe&rows=8", r'"url": "([^"]+)"')
show("UY arce ocds", "https://catalogodatos.gub.uy/api/3/action/package_search?q=compras%20estatales&rows=8", r'"url": "([^"]+)"')
show("HN oncae", "https://datosabiertos.oncae.gob.hn/datosabiertos", r'href="([^"]*(?:json|zip|csv)[^"]*)"')
show("HN ocds", "https://www.contratacionesabiertas.gob.hn/descargas/", r'href="([^"]*(?:json|zip|csv)[^"]*)"')
