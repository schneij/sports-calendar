"""Build every .ics feed into docs/. Run: python src/build.py"""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from pathlib import Path

import cycling
import ics
import sources as s

OUT = Path(__file__).resolve().parent.parent / "docs"

MAN_UTD = 360
NATIONAL_TEAMS = {660: "🇺🇸", 448: "🏴󠁧󠁢󠁥󠁮󠁧󠁿"}            # USMNT, England
BIG_SIX = {359, 363, 364, 382, 360, 367}                     # ARS, CHE, LIV, MCI, MUN, TOT
KEEP_PAST_DAYS = 45                                          # recent results stay visible


def build_f1() -> list[ics.Event]:
    y = date.today().year
    return [e for e in s.f1([y, y + 1])
            if (e.start if isinstance(e.start, date) and not isinstance(e.start, datetime) else e.start.date())
            >= date.today().replace(day=1)]


def build_man_utd() -> list[ics.Event]:
    return [s.soccer_event(ev, "🔴", tag="Man Utd")
            for ev in s.team_schedule(MAN_UTD) if s.recent(ev, KEEP_PAST_DAYS)]


def build_big_games() -> list[ics.Event]:
    months = s.months_ahead(date.today(), 8)
    out = []

    # Premier League: Big Six vs Big Six (United games live in their own calendar)
    for ev in s.league_month_events("eng.1", months):
        ids = {int(c["team"]["id"]) for c in ev["competitions"][0]["competitors"]}
        if ids <= BIG_SIX and MAN_UTD not in ids and s.recent(ev, KEEP_PAST_DAYS):
            out.append(s.soccer_event(ev, "⚽", "eng.1", tag="Big Games"))

    # Champions League: knockout rounds only (fixtures appear once each draw is made)
    for ev in s.league_month_events("uefa.champions", months):
        ids = {int(c["team"]["id"]) for c in ev["competitions"][0]["competitors"]}
        if (ev.get("season", {}).get("slug") != "league-phase" and MAN_UTD not in ids
                and s.recent(ev, KEEP_PAST_DAYS)):
            out.append(s.soccer_event(ev, "⭐", "uefa.champions", tag="Big Games"))

    # USMNT and England, all competitions
    for team_id, flag in NATIONAL_TEAMS.items():
        for ev in s.team_schedule(team_id):
            if s.recent(ev, KEEP_PAST_DAYS):
                out.append(s.soccer_event(ev, flag, tag="Internationals"))
    return out


def build_cycling() -> list[ics.Event]:
    y = date.today().year
    return cycling.build([y, y + 1])


FEEDS = [
    ("f1.ics", "F1", "Every Formula 1 session: practice, sprint, qualifying and race", "#E10600", build_f1),
    ("man-utd.ics", "Man Utd", "Manchester United, every competition", "#DA291C", build_man_utd),
    ("big-games.ics", "Big Games", "Premier League Big Six clashes, Champions League knockouts, USMNT and England",
     "#3D195B", build_big_games),
    ("cycling.ics", "Cycling", "Men's UCI WorldTour: one-day races, plus stage races stage by stage once routes are published",
     "#FFD200", build_cycling),
]


def main() -> int:
    OUT.mkdir(exist_ok=True)
    failures = 0
    for filename, name, desc, color, fn in FEEDS:
        try:
            events = fn()
        except Exception as exc:  # keep the previous file rather than publish an empty calendar
            print(f"!! {filename}: {exc}", file=sys.stderr)
            failures += 1
            continue
        if not events:
            print(f"!! {filename}: no events returned; keeping previous file", file=sys.stderr)
            continue
        (OUT / filename).write_text(ics.render(name, desc, events, color), encoding="utf-8", newline="")
        print(f"{filename}: {len(events)} events")
    (OUT / "updated.txt").write_text(datetime.now(timezone.utc).isoformat(timespec="seconds") + "\n")
    return 1 if failures == len(FEEDS) else 0


if __name__ == "__main__":
    sys.exit(main())
