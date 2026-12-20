import requests, json
S = requests.Session(); S.headers["User-Agent"] = "sports-calendar/1.0 (personal iCal feed; github.com/schneij/sports-calendar)"
def wt(page):
    r = S.get("https://en.wikipedia.org/w/api.php", params=dict(action="parse", page=page, prop="wikitext", format="json", formatversion=2, redirects=1), timeout=30)
    d = r.json(); print("##", page, r.status_code, d.get("error", {}).get("code"))
    return d.get("parse", {}).get("wikitext", "")
for p in ["2027 Tour de France", "2026 Giro d'Italia", "2026 Paris–Nice", "2026 Tour Down Under"]:
    w = wt(p); i = w.find("Route and stages"); i = w.find("{|", i if i > 0 else 0); print(w[i:i+3000]); print("=====")
