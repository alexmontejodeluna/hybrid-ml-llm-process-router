"""One ticket, one daily decision. Read UCI 498 without retaining raw identifiers."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import urllib.request
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = ("https://archive.ics.uci.edu/static/public/498/"
       "incident+management+process+enriched+event+log.zip")
DAY = timedelta(days=1)
DONE = {"resolved", "closed"}
READY = {"active", "new"}
FORMAT = "%d/%m/%Y %H:%M"


@dataclass(frozen=True)
class Event:
    at: datetime
    opened: datetime
    version: int
    state: str
    active: bool
    priority: str
    group: str
    category: str
    channel: str
    transfers: int

    @classmethod
    def parse(cls, row):
        # No caller, analyst, location, free text, SLA outcome or final timestamps.
        return cls(datetime.strptime(row["sys_updated_at"].strip(), FORMAT),
                   datetime.strptime(row["opened_at"].strip(), FORMAT),
                   int(row["sys_mod_count"]), row["incident_state"].strip().lower(),
                   row["active"].strip().lower() == "true",
                   row["priority"].split()[0], row["assignment_group"],
                   row["category"], row["contact_type"], int(row["reassignment_count"]))


def download():
    local = HERE / "incident_event_log.csv"
    if local.is_file():
        return local.read_bytes()
    with urllib.request.urlopen(URL, timeout=60) as response:
        payload = response.read(12_000_000)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        member, = [f for f in archive.infolist()
                   if Path(f.filename).name == local.name and not f.is_dir()]
        if member.file_size > 60_000_000:
            raise ValueError("Unexpected CSV size")
        return archive.read(member)


def review_time(opened):
    cut = opened.replace(hour=8, minute=0, second=0, microsecond=0)
    return cut if opened <= cut else cut + DAY


def to_snapshot(events, cut):
    """The operational path only consumes the prefix through the cutoff."""
    prefix = sorted((e for e in events if e.at <= cut), key=lambda e: (e.at, e.version))
    if not prefix:
        return None, "not_visible"
    last = prefix[-1]
    if last.opened > cut or last.opened <= cut - DAY:
        return None, "opening_outside_window"
    if not last.active or last.state not in READY:
        return None, "not_actionable"
    if last.priority != "3":
        return None, "not_p3"
    if last.opened > prefix[0].at or any(e.opened != last.opened for e in prefix):
        return None, "inconsistent_open"
    age = (cut - last.opened).total_seconds() / 3600
    idle = (cut - last.at).total_seconds() / 3600
    return dict(age=age, idle=idle, transfers=last.transfers, updates=last.version,
                state=last.state, category=last.category, group=last.group,
                channel=last.channel, weekday=cut.strftime("%w")), "eligible"


def target(events, cut):
    """1 means no recorded resolution or closure in the next 24 hours."""
    return int(not any(cut < e.at <= cut + DAY and e.state in DONE for e in events))


def build(raw):
    groups = defaultdict(list)
    states, priorities = Counter(), Counter()
    end = datetime.min
    count = 0
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        e = Event.parse(row)
        groups[row["number"]].append(e)
        states[e.state] += 1
        priorities[e.priority] += 1
        count += 1
        end = max(end, e.at)
    reasons = Counter()
    batches = defaultdict(list)
    for events in groups.values():
        first = min(events, key=lambda e: (e.at, e.version))
        cut = review_time(first.opened)
        if cut + DAY > end:
            reasons["short_follow_up"] += 1
            continue
        x, reason = to_snapshot(events, cut)
        reasons[reason] += 1
        if x is not None:
            batches[cut].append((x, target(events, cut)))
    report = dict(sha256=hashlib.sha256(raw).hexdigest(), events=count, tickets=len(groups),
                  reasons=dict(reasons), states=dict(states), priorities=dict(priorities),
                  days=len(batches), last_event=str(end), months=dict(sorted(Counter(
                    dt.strftime("%Y-%m") for dt in batches).items())))
    if sum(reasons.values()) != len(groups):
        raise AssertionError("Cohort accounting error")
    return dict(sorted(batches.items())), report


if __name__ == "__main__":
    batches, report = build(download())
    print("AUDIT", json.dumps(report, sort_keys=True))
    print("CHECK", json.dumps({str(cut.date()): len(b) for cut, b in batches.items()}))
