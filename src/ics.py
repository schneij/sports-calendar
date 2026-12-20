"""Minimal iCalendar (RFC 5545) writer tuned for Apple Calendar subscriptions."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone


@dataclass
class Event:
    uid_seed: str                 # stable identity, so updates replace rather than duplicate
    summary: str
    start: datetime | date        # aware datetime (any tz) or a date for all-day events
    end: datetime | date | None = None
    description: str = ""
    location: str = ""
    categories: list[str] = field(default_factory=list)
    url: str = ""

    @property
    def all_day(self) -> bool:
        return not isinstance(self.start, datetime)


def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", r"\;")
                .replace(",", r"\,").replace("\r\n", r"\n").replace("\n", r"\n"))


def _fold(line: str) -> str:
    """Fold lines at 75 octets without splitting a UTF-8 character."""
    out, buf, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out.append(buf)
            buf, size = " " + ch, 1 + n
        else:
            buf += ch
            size += n
    out.append(buf)
    return "\r\n".join(out)


def _utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        raise ValueError(f"naive datetime not allowed: {dt}")
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def render(name: str, description: str, events: list[Event], color: str = "", alarm_minutes: int = 15) -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//sports-calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape(name)}",
        f"X-WR-CALDESC:{_escape(description)}",
        "REFRESH-INTERVAL;VALUE=DURATION:PT6H",
        "X-PUBLISHED-TTL:PT6H",
    ]
    if color:
        lines.append(f"X-APPLE-CALENDAR-COLOR:{color}")

    def sort_key(e: Event):
        s = e.start if isinstance(e.start, datetime) else datetime.combine(e.start, datetime.min.time(), timezone.utc)
        return (s, e.summary)

    seen: set[str] = set()
    for e in sorted(events, key=sort_key):
        uid = hashlib.sha1(e.uid_seed.encode()).hexdigest()[:20] + "@sports-calendar"
        if uid in seen:
            continue
        seen.add(uid)
        lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{now}"]
        if e.all_day:
            end = e.end or e.start
            lines.append(f"DTSTART;VALUE=DATE:{e.start:%Y%m%d}")
            lines.append(f"DTEND;VALUE=DATE:{end + timedelta(days=1):%Y%m%d}")  # DTEND is exclusive
            lines.append("TRANSP:TRANSPARENT")
        else:
            end = e.end or (e.start + timedelta(hours=2))
            lines.append(f"DTSTART:{_utc(e.start)}")
            lines.append(f"DTEND:{_utc(end)}")
            lines.append("TRANSP:TRANSPARENT")  # don't block the calendar as busy
        lines.append(f"SUMMARY:{_escape(e.summary)}")
        if e.description:
            lines.append(f"DESCRIPTION:{_escape(e.description)}")
        if e.location:
            lines.append(f"LOCATION:{_escape(e.location)}")
        if e.url:
            lines.append(f"URL:{e.url}")
        if e.categories:
            lines.append("CATEGORIES:" + ",".join(_escape(c) for c in e.categories))
        if alarm_minutes and not e.all_day:  # all-day events (cycling, TBC kickoffs) get no alert
            lines += ["BEGIN:VALARM", f"UID:{uid}-alarm", "ACTION:DISPLAY",
                      f"DESCRIPTION:{_escape(e.summary)}", f"TRIGGER:-PT{alarm_minutes}M", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"
