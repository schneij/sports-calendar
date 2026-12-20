import requests, re, json
S = requests.Session(); S.headers["User-Agent"] = "sports-calendar/1.0 (personal iCal feed; github.com/schneij/sports-calendar)"
def wt(page):
    r = S.get("https://en.wikipedia.org/w/api.php", params=dict(action="parse", page=page, prop="wikitext", format="json", formatversion=2), timeout=30)
    print(page, r.status_code)
    d = r.json()
    return d.get("parse", {}).get("wikitext", "") or json.dumps(d)[:300]
w = wt("2027 UCI World Tour"); print(len(w)); i = w.find("{|"); print(w[i:i+6000])
for p in ["2027 Tour de France", "2027 Giro d'Italia", "2027 Vuelta a España"]:
    w = wt(p); print(len(w)); i = w.find("Stage"); print(w[i:i+2500]); print("=====")
