"""Men's UCI WorldTour calendar from Wikipedia, with stage-by-stage detail where a race page lists its stages.

Race start times are rarely published until race week, so everything here is an all-day event.
"""
from __future__ import annotations

import re
import time
from datetime import date, timedelta

import requests

from ics import Event

API = "https://en.wikipedia.org/w/api.php"
_s = requests.Session()
_s.headers["User-Agent"] = "sports-calendar/1.0 (personal iCal feed; github.com/schneij/sports-calendar)"

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}
GRAND_TOURS = {"Giro d'Italia", "Tour de France", "Vuelta a España"}
MONUMENTS = {"Milan–San Remo", "Tour of Flanders", "Paris–Roubaix", "Liège–Bastogne–Liège", "Il Lombardia"}
STAGE_TYPES = [("team time trial", "TTT"), ("individual time trial", "ITT"), ("time trial", "ITT"),
               ("medium mountain", "Medium mountain"), ("mountain", "Mountain"), ("hilly", "Hilly"),
               ("flat", "Flat"), ("cobble", "Cobbles"), ("gravel", "Gravel")]


def wikitext(page: str) -> str:
    for attempt in range(4):
        try:
            r = _s.get(API, params=dict(action="parse", page=page, prop="wikitext", format="json",
                                        formatversion=2, redirects=1), timeout=30)
            if r.status_code == 200:
                d = r.json()
                return d.get("parse", {}).get("wikitext", "")  # "" when the page doesn't exist yet
            if r.status_code == 429:
                time.sleep(min(int(r.headers.get("Retry-After", "10") or 10), 60))
                continue
        except (requests.RequestException, ValueError):
            pass
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Wikipedia unavailable for {page}")


def clean(text: str) -> str:
    text = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"<s>.*?</s>", "", text, flags=re.S)                       # struck-out (changed) values
    text = re.sub(r"\{\{convert\|([\d.,]+)\|(\w+)[^}]*\}\}", r"\1 \2", text)
    text = re.sub(r"\[\[File:[^\]]*\]\]", "", text)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"<[^>]+>|'{2,}", "", text)
    return re.sub(r"\s+", " ", text).strip()


def cell_value(cell: str) -> str:
    """Drop a leading attribute block such as 'style="text-align:right" |'."""
    if re.match(r'^\s*(?:scope|style|colspan|rowspan|class|align)\s*=', cell) and "|" in cell:
        cell = cell.split("|", 1)[1]
    return cell.strip()


def parse_day(text: str, year: int) -> date | None:
    m = re.search(r"(\d{1,2})\s+([A-Z][a-z]+)", text)
    if m and m.group(2) in MONTHS:
        return date(year, MONTHS[m.group(2)], int(m.group(1)))
    return None


def parse_range(text: str, year: int) -> tuple[date, date] | None:
    """'19–24 January', '27 April – 2 May', '31 January'."""
    t = clean(text).replace("—", "–").replace("-", "–")
    m = re.match(r"(\d{1,2})\s*–\s*(\d{1,2})\s+([A-Z][a-z]+)", t)
    if m and m.group(3) in MONTHS:
        mo = MONTHS[m.group(3)]
        return date(year, mo, int(m.group(1))), date(year, mo, int(m.group(2)))
    parts = [p.strip() for p in t.split("–")]
    days = [parse_day(p, year) for p in parts]
    days = [d for d in days if d]
    if days:
        return days[0], days[-1]
    return None


def table_rows(table: str) -> list[list[str]]:
    rows = []
    for raw in re.split(r"\n\|-[^\n]*", table)[1:]:
        cells = []
        for line in raw.strip().split("\n"):
            line = line.strip()
            if line.startswith("|}") or line.startswith("|+"):
                continue
            if line.startswith("!") or line.startswith("|"):
                cells += [cell_value(c) for c in re.split(r"\|\||!!", line[1:])]
            elif cells:
                cells[-1] += " " + line
        rows.append(cells)
    return rows


def worldtour_races(year: int) -> list[dict]:
    w = wikitext(f"{year} UCI World Tour")
    start = w.find("{|")
    table = w[start:w.find("|}", start)]
    races = []
    for cells in table_rows(table):
        if len(cells) < 2:
            continue
        link = re.search(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", cells[0])
        if not link:
            continue
        rng = parse_range(cells[1], year)
        if not rng:
            continue
        races.append({"page": link.group(1), "name": link.group(2) or link.group(1).removeprefix(f"{year} "),
                      "start": rng[0], "end": rng[1]})
    return races


def stages(page: str, year: int) -> list[dict]:
    w = wikitext(page)
    for m in re.finditer(r"\{\|", w):
        table = w[m.start():w.find("\n|}", m.start())]
        header = table[:600]
        if "Stage" not in header or "Course" not in header:
            continue
        out = []
        for cells in table_rows(table):
            if len(cells) < 4 or re.search(r"rest day", " ".join(cells), re.I):
                continue
            num = re.search(r"(?:\|)?\s*([0-9]+[a-z]?|P|Prologue)\s*\]*\s*$", clean(cells[0]) or cells[0])
            day = parse_day(clean(cells[1]), year)
            if not (num and day):
                continue
            joined = clean(" ".join(cells[4:])).lower()
            stype = next((label for key, label in STAGE_TYPES if key in joined), "")
            out.append({"num": num.group(1), "date": day, "course": clean(cells[2]),
                        "distance": clean(cells[3]), "type": stype})
        if out:
            return out
    return []


def build(years: list[int], today: date | None = None) -> list[Event]:
    today = today or date.today()
    events = []
    for year in years:
        for race in worldtour_races(year):
            if race["end"] < today - timedelta(days=7):
                continue
            name = race["name"]
            star = "🏆 " if name in GRAND_TOURS or name in MONUMENTS else ""
            race_stages = []
            if race["end"] > race["start"]:
                try:
                    race_stages = stages(race["page"], year)
                except RuntimeError as exc:  # fall back to a single block for this race
                    print(f"  cycling: {exc}; using race dates only")
                time.sleep(1.5)  # be polite to Wikipedia
            url = "https://en.wikipedia.org/wiki/" + race["page"].replace(" ", "_")
            if race_stages:
                for st in race_stages:
                    label = "Prologue" if st["num"] in ("P", "Prologue") else f"Stage {st['num']}"
                    kind = f" ({st['type']})" if st["type"] else ""
                    events.append(Event(
                        uid_seed=f"cycling-{race['page']}-{st['num']}",
                        summary=f"🚴 {star}{name} · {label}{kind}",
                        start=st["date"],
                        description=f"{st['course']}\n{st['distance']}".strip(),
                        location=st["course"], url=url, categories=["Cycling"]))
            else:
                days = (race["end"] - race["start"]).days + 1
                suffix = f" ({days} days)" if days > 1 else ""
                events.append(Event(
                    uid_seed=f"cycling-{race['page']}",
                    summary=f"🚴 {star}{name}{suffix}",
                    start=race["start"], end=race["end"], url=url, categories=["Cycling"],
                    description="Stage details will appear once the route is published." if days > 1 else ""))
    return events
