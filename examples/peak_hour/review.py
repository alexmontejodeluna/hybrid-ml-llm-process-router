"""Local review boundary for historical schedule exports. Standard library only."""
import argparse
from contextlib import closing
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sqlite3

REPORT = Path(__file__).with_name("results.json")
HEADER = ["service_date", "local_start", "local_end", "method"]
DURATIONS = (30, 60, 90)


def clock(i):
    return f"{7 + i // 2:02d}:{(i % 2) * 30:02d}"


def reference(method, minutes):
    """Use only the selected start times from this study's historical replay."""
    if method not in ("weekday", "median4", "fixed", "ridge") or minutes not in DURATIONS:
        raise ValueError("Unsupported method or duration")
    rows = []
    for day in json.loads(REPORT.read_text(encoding="utf-8"))["days"]:
        i = day["picks"][str(minutes)][method][0]
        rows.append([day["date"], clock(i), clock(i + minutes // 30), method])
    return rows


def validate(stream, minutes):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("Unexpected columns")
    rows = []
    for row in reader:
        if len(row) != 4 or len(rows) == 40:
            raise ValueError("Unexpected export shape")
        rows.append(row)
    rows.sort()
    if len(rows) != 40 or rows != reference(rows[0][3], minutes):
        raise ValueError("Expected one matching slot per service date for a single method")
    return rows


def initialize(db, minutes):
    weekly = reference("weekday", minutes)
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS schedule(
            day TEXT PRIMARY KEY, start TEXT NOT NULL, stop TEXT NOT NULL,
            minutes INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 1)""")
        db.execute("""CREATE TABLE IF NOT EXISTS changes(
            token TEXT PRIMARY KEY, day TEXT NOT NULL, version INTEGER NOT NULL,
            old_start TEXT, old_stop TEXT, new_start TEXT, new_stop TEXT,
            method TEXT, status TEXT NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending','approved','rejected','stale')))""")
        existing = db.execute("SELECT day, minutes FROM schedule ORDER BY day").fetchall()
        if existing and existing != [(day, minutes) for day, *_ in weekly]:
            raise ValueError("Different plan or duration. Use a separate database.")
        if not existing:
            db.executemany("INSERT INTO schedule(day,start,stop,minutes) VALUES(?,?,?,?)",
                           [(d, start, stop, minutes) for d, start, stop, _ in weekly])


def stage(db, stream, minutes=60):
    rows = validate(stream, minutes)
    counts = dict(unchanged=0, created=0, known=0)
    with db:
        db.execute("BEGIN IMMEDIATE")
        for day, new_start, new_stop, method in rows:
            current = db.execute(
                "SELECT version,start,stop FROM schedule WHERE day=? AND minutes=?",
                (day, minutes)).fetchone()
            if current is None:
                raise ValueError("Missing or incompatible schedule")
            version, start, stop = current
            if (start, stop) == (new_start, new_stop):
                counts["unchanged"] += 1
                continue
            fields = (day, version, start, stop, new_start, new_stop, method)
            token = sha256(json.dumps(fields).encode()).hexdigest()
            added = db.execute("""INSERT INTO changes
                (token,day,version,old_start,old_stop,new_start,new_stop,method)
                VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(token) DO NOTHING""",
                (token, *fields)).rowcount
            counts["created" if added else "known"] += 1
    return counts


def decide(db, token, approve):
    """Apply at most one decision against the version presented to the reviewer."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        proposal = db.execute("""SELECT day,version,old_start,old_stop,new_start,new_stop,
            status FROM changes WHERE token=?""", (token,)).fetchone()
        if not proposal:
            raise ValueError("Unknown change ID")
        day, version, start, stop, new_start, new_stop, status = proposal
        if status != "pending":
            return status
        current = db.execute("SELECT version,start,stop FROM schedule WHERE day=?",
                             (day,)).fetchone()
        if current != (version, start, stop):
            status = "stale"
        elif not approve:
            status = "rejected"
        else:
            changed = db.execute("""UPDATE schedule SET start=?,stop=?,version=version+1
                WHERE day=? AND version=? AND start=? AND stop=?""",
                (new_start, new_stop, day, version, start, stop)).rowcount
            if changed != 1:
                raise RuntimeError("Approval lost its version match")
            status = "approved"
            db.execute("""UPDATE changes SET status='stale' WHERE day=?
                AND version=? AND token<>? AND status='pending'""", (day, version, token))
        db.execute("UPDATE changes SET status=? WHERE token=?", (status, token))
    return status


def demo(db, minutes):
    initialize(db, minutes)
    stream = StringIO()
    csv.writer(stream).writerows([HEADER, *reference("ridge", minutes)])
    for label in ("first", "replay"):
        stream.seek(0)
        print(label, stage(db, stream, minutes))
    print("changed shifts", db.execute(
        "SELECT count(*) FROM schedule WHERE version>1").fetchone()[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path)
    parser.add_argument("--minutes", type=int, choices=DURATIONS, default=60)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("demo")
    commands.add_parser("list")
    commands.add_parser("stage").add_argument("csv_file", type=Path)
    for name in ("approve", "reject"):
        commands.add_parser(name).add_argument("token")
    args = parser.parse_args()
    if (args.action == "demo") != (args.db is None):
        parser.error("Use demo without --db. Other commands require --db.")
    if args.action in ("list", "approve", "reject") and not args.db.is_file():
        parser.error("Stage an export first.")
    if args.action == "stage":
        with args.csv_file.open(encoding="utf-8-sig", newline="") as stream:
            content = stream.read(32769)
        if len(content) > 32768:
            parser.error("Unexpected export size")
        validate(StringIO(content), args.minutes)
    with closing(sqlite3.connect(args.db or ":memory:")) as db:
        if args.action == "demo":
            demo(db, args.minutes)
        elif args.action == "stage":
            initialize(db, args.minutes)
            print(stage(db, StringIO(content), args.minutes))
        elif args.action == "list":
            for row in db.execute("""SELECT day,old_start,old_stop,new_start,new_stop,
                    method,status,token FROM changes ORDER BY day,version,method"""):
                print(*row)
        else:
            print(decide(db, args.token, args.action == "approve"))


if __name__ == "__main__":
    main()
