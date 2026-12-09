"""Check how company and gazette sources publish (manual run)."""
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def show(name, url, pat=None, raw=0):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25) as r:
            t = r.read(900000).decode("utf-8", "replace")
            out = f"OK {name} {r.status} len={len(t)} captcha={bool(re.search(r'(?i)captcha|turnstile|hcaptcha', t))}"
        if pat:
            m = list(dict.fromkeys(str(x)[:160] for x in re.findall(pat, t, re.S | re.I)))
            out += f" n={len(m)} :: " + " | ".join(m[:40])
        if raw:
            out += " RAW:: " + re.sub(r"\s+", " ", t[:raw])
        print(out[:3500])
    except Exception as e:
        print(f"ERR {name}: {type(e).__name__} {str(e)[:160]}")


show("GY gazette", "https://officialgazette.gov.gy/", r'href="([^"]*(?:gazette|pdf|legal|notice)[^"]*)"')
show("GY gazette legal", "https://officialgazette.gov.gy/index.php/gazettes/legal-supplements", r'href="([^"]*(?:pdf|download|supplement)[^"]*)"')
show("GY dcra", "https://dcra.gov.gy/", r'href="([^"]*(?:search|compan|business|registry|pdf)[^"]*)"')
show("GY dcra2", "https://www.dcra.gov.gy/", raw=400)
show("GY gra", "https://www.gra.gov.gy/", r'href="([^"]*(?:tin|compan|list|pdf|xlsx)[^"]*)"')
show("GY eiti", "https://gyeiti.org/", r'href="([^"]*(?:report|xlsx|csv|pdf)[^"]*)"')
show("GY nptab", "https://nptab.gov.gy/", r'href="([^"]*(?:award|contract|pdf|xlsx)[^"]*)"')
show("SR kkf", "https://www.kkf.sr/", r'href="([^"]*)"')
show("SR kkf zoek", "https://www.kkf.sr/zoeken/", raw=600)
show("SR dna advertentieblad", "https://www.dna.sr/wetgeving/surinaamse-wetten/", r'href="([^"]*(?:pdf|advertentie|staatsblad)[^"]*)"')
show("SR gov", "https://gov.sr/", r'href="([^"]*(?:concessie|vergunning|pdf|register)[^"]*)"')
show("SR gmd", "https://gmd.sr/", r'href="([^"]*(?:concess|pdf|register)[^"]*)"')
show("SR rechtspraak", "https://rechtspraak.sr/", r'href="([^"]*)"')
show("SR eiti", "https://www.eiti.org/countries/suriname", r'href="([^"]*(?:xlsx|csv|pdf|data)[^"]*)"')
show("OC sr", "https://api.opencorporates.com/v0.4/jurisdictions", raw=200)
