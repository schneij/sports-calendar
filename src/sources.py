"""Schedule fetchers. ESPN's public site API is the main source; Jolpica is the F1 fallback."""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta, timezone

import requests

from ics import Event

ESPN = "https://site.api.espn.com/apis/site/v2/sports"
JOLPICA = "https://api.jolpi.ca/ergast/f1"
UA = {"User-Agent": "sports-calendar/1.0 (personal iCal feed)"}

_session = requests.Session()
_session.headers.update(UA)


def get_json(url: str, tries: int = 4) -> dict:
    for attempt in range(tries):
        try:
            r = _session.get(url, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return {}
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError(f"failed to fetch {url}")


def parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def months_ahead(start: date, n: int) -> list[str]:
    out, y, m = [], start.year, start.month
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---------------------------------------------------------------- F1

F1_SESSIONS = {  # ESPN abbreviation -> (label, minutes)
    "FP1": ("Practice 1", 60), "FP2": ("Practice 2", 60), "FP3": ("Practice 3", 60),
    "SS": ("Sprint Qualifying", 45), "SR": ("Sprint", 60),
    "Qual": ("Qualifying", 60), "Race": ("Grand Prix", 120),
}
_SPONSOR_GP = re.compile(r"((?:Abu Dhabi|Las Vegas|Mexico City|São Paulo|United States|Emilia Romagna|Saudi Arabian|"
                         r"[A-Z][a-zé]+)) Grand Prix")


def short_gp(name: str) -> str:
    """'Gulf Air Bahrain Grand Prix' -> 'Bahrain GP'."""
    m = _SPONSOR_GP.search(name)
    return f"{m.group(1)} GP" if m else name


def f1_espn(year: int) -> list[Event]:
    d = get_json(f"{ESPN}/racing/f1/scoreboard?dates={year}")
    events = []
    for ev in d.get("events", []):
        gp = short_gp(ev["name"])
        venue = ev["competitions"][0].get("venue") or ev.get("circuit") or {}
        where = ", ".join(x for x in [venue.get("fullName", ""), venue.get("address", {}).get("city", ""),
                                      venue.get("address", {}).get("country", "")] if x)
        for c in ev["competitions"]:
            abbr = c.get("type", {}).get("abbreviation", "")
            label, mins = F1_SESSIONS.get(abbr, (abbr, 60))
            start = parse_dt(c["date"])
            events.append(Event(
                uid_seed=f"f1-{year}-{ev['id']}-{abbr}",
                summary=f"🏎️ {gp} – {label}" if abbr != "Race" else f"🏁 {gp}",
                start=start, end=start + timedelta(minutes=mins),
                location=where, description=f"{ev['name']}\n{label}",
                categories=["F1"],
            ))
    return events


def f1_jolpica(year: int) -> list[Event]:
    d = get_json(f"{JOLPICA}/{year}.json")
    keys = {"FirstPractice": ("FP1",), "SecondPractice": ("FP2",), "ThirdPractice": ("FP3",),
            "SprintQualifying": ("SS",), "Sprint": ("SR",), "Qualifying": ("Qual",)}
    events = []
    for race in d.get("MRData", {}).get("RaceTable", {}).get("Races", []):
        gp = race["raceName"].replace("Grand Prix", "GP")
        loc = race["Circuit"]
        where = f"{loc['circuitName']}, {loc['Location']['locality']}, {loc['Location']['country']}"
        sessions = [(abbr, race[k]) for k, (abbr,) in keys.items() if k in race]
        sessions.append(("Race", {"date": race["date"], "time": race.get("time", "")}))
        for abbr, s in sessions:
            label, mins = F1_SESSIONS[abbr]
            if s.get("time"):
                start = parse_dt(f"{s['date']}T{s['time']}")
                ev = Event(f"f1-{year}-r{race['round']}-{abbr}",
                           f"🏎️ {gp} – {label}" if abbr != "Race" else f"🏁 {gp}",
                           start, start + timedelta(minutes=mins), location=where, categories=["F1"])
            else:
                ev = Event(f"f1-{year}-r{race['round']}-{abbr}", f"🏎️ {gp} – {label} (time TBC)",
                           date.fromisoformat(s["date"]), location=where, categories=["F1"])
            events.append(ev)
    return events


def f1(years: list[int]) -> list[Event]:
    out = []
    for y in years:
        evs = f1_espn(y)
        if not evs:
            evs = f1_jolpica(y)
        out += evs
    return out


# ---------------------------------------------------------------- soccer

COMP = {
    "eng.1": "PL", "eng.fa": "FA Cup", "eng.league_cup": "Carabao Cup", "eng.charity": "Community Shield",
    "uefa.champions": "UCL", "uefa.europa": "UEL", "uefa.europa.conf": "UECL",
    "uefa.nations": "Nations League", "concacaf.nations.league": "Nations League",
    "fifa.friendly": "Friendly", "club.friendly": "Friendly", "fifa.world": "World Cup", "uefa.euro": "Euros",
    "fifa.worldq.uefa": "WC Qualifier", "fifa.worldq.concacaf": "WC Qualifier",
    "concacaf.gold": "Gold Cup", "uefa.euroq": "Euro Qualifier",
}
SHORT = {"Manchester United": "Man Utd", "Manchester City": "Man City", "Tottenham Hotspur": "Spurs",
         "Nottingham Forest": "Nottm Forest", "Newcastle United": "Newcastle", "Wolverhampton Wanderers": "Wolves",
         "Brighton & Hove Albion": "Brighton", "United States": "USA"}


def _name(team: dict) -> str:
    n = team.get("displayName", "?")
    return SHORT.get(n, n)


def soccer_event(ev: dict, emoji: str, comp_slug: str = "", tag: str = "") -> Event:
    c = ev["competitions"][0]
    home = next(x for x in c["competitors"] if x["homeAway"] == "home")
    away = next(x for x in c["competitors"] if x["homeAway"] == "away")
    slug = comp_slug or (ev.get("league") or {}).get("slug", "")
    comp = COMP.get(slug) or (ev.get("league") or {}).get("abbreviation") or ""
    notes = [n["headline"] for n in c.get("notes", []) if n.get("headline")]
    rnd = " · ".join(h.split(" - ")[0] for h in notes if "leg" in h.lower() or " - " in h)
    label = " · ".join(x for x in [comp, rnd] if x)

    status = (ev.get("status") or c.get("status") or {}).get("type", {})
    score = ""
    if status.get("completed"):
        def sc(t):
            s = t.get("score")
            return s.get("displayValue") if isinstance(s, dict) else s
        score = f" ({sc(home)}–{sc(away)})"

    title = f"{emoji} {_name(home['team'])} vs {_name(away['team'])}{score}"
    if label:
        title += f" [{label}]"
    venue = c.get("venue") or {}
    where = ", ".join(x for x in [venue.get("fullName", ""), venue.get("address", {}).get("city", "")] if x)
    start = parse_dt(ev["date"])
    time_ok = ev.get("timeValid", c.get("timeValid", True))
    if not time_ok:
        return Event(f"soccer-{ev['id']}", title + " (time TBC)", start.date(), location=where,
                     categories=[tag or "Soccer"])
    return Event(f"soccer-{ev['id']}", title, start, start + timedelta(minutes=115), location=where,
                 description="\n".join([ev.get("name", "")] + notes), categories=[tag or "Soccer"])


def team_schedule(team_id: int) -> list[dict]:
    """Results so far this season plus upcoming fixtures, all competitions."""
    seen, out = set(), []
    for q in ("", "?fixture=true"):
        for ev in get_json(f"{ESPN}/soccer/all/teams/{team_id}/schedule{q}").get("events", []):
            if ev["id"] not in seen:
                seen.add(ev["id"])
                out.append(ev)
    return out


def league_month_events(slug: str, months: list[str]) -> list[dict]:
    out = []
    for m in months:
        out += get_json(f"{ESPN}/soccer/{slug}/scoreboard?dates={m}&limit=500").get("events", [])
    return out


def recent(ev: dict, keep_days: int) -> bool:
    return parse_dt(ev["date"]) >= datetime.now(timezone.utc) - timedelta(days=keep_days)
