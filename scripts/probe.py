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


show("GY egazette", "https://officialegazette.gov.gy/", r'href="([^"]+)"')
show("GY egazette wp", "https://officialegazette.gov.gy/wp-json/wp/v2/media?per_page=5&search=company", r'"source_url":"([^"]+)"')
show("GY egazette posts", "https://officialegazette.gov.gy/wp-json/wp/v2/posts?per_page=5", r'"link":"([^"]+)"')
show("GY eiti data", "https://eiti.gy/data-dissemination/data-from-gyeiti-reports/fy-2017-fy2023/", r'href="([^"]*\.(?:xlsx|csv)[^"]*)"')
show("GY ggmc", "https://ggmc.gov.gy/", r'href="([^"]*(?:licen|permit|claim|regist|pdf|xlsx)[^"]*)"')
show("GY gfc", "https://forestry.gov.gy/", r'href="([^"]*(?:concession|licen|pdf|xlsx)[^"]*)"')
show("SR eservices", "https://e-services.surinamechamber.com/", raw=800)
show("SR rechtspraak api", "https://rechtspraak.sr/wp-json/wp/v2/types", raw=600)
show("SR rechtspraak search", "https://rechtspraak.sr/wp-json/wp/v2/search?search=N.V.&per_page=5", raw=800)
show("SR rechtspraak media", "https://rechtspraak.sr/wp-json/wp/v2/media?per_page=3&search=N.V.", r'"source_url":"([^"]+)"')
show("EITI api", "https://eiti-database.eiti.org/", raw=300)
show("EITI api2", "https://eiti.org/api/v2.0/company?filter[country]=GY&limit=3", raw=600)
show("SR staatsolie", "https://www.staatsolie.com/en/", r'href="([^"]*(?:pdf|contract|block|psc)[^"]*)"')
show("SR natuurlijke hulpbronnen", "https://gov.sr/ministeries/ministerie-van-natuurlijke-hulpbronnen/", r'href="([^"]*(?:concess|pdf|vergun)[^"]*)"')
