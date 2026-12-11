import json, uy_bcu
for n in (7202, 1128, 5, 3506):
    r = uy_bcu.institution(n)
    print("=====", n, json.dumps(r, ensure_ascii=False)[:3500] if r else None)
