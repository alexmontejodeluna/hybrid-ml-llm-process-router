"""Read the public call-count grid, retaining the actual dates and full half-hours."""
from datetime import datetime
import hashlib
from pathlib import Path
from urllib.request import urlopen

import numpy as np

HERE = Path(__file__).resolve().parent
URL = "https://robjhyndman.com/data/callcenter.txt"
DIGEST = "824679737a3df270ff45f9f6acf910edc9a99dcb71f0131afeb1ddb69f2d0b09"


def clock(index, step=30):
    minutes = 7 * 60 + step * index
    return f"{minutes // 60:02}:{minutes % 60:02}"


def parse(text):
    rows = [line.split() for line in text.splitlines() if line.strip()]
    # Some delimited exports use a label in the upper-left corner.
    if rows and len(rows[0]) == 165 and "/" not in rows[0][0]:
        rows[0] = rows[0][1:]
    if len(rows) != 170 or len(rows[0]) != 164:
        shape = [len(row) for row in rows[:3]]
        raise ValueError(f"Expected 164 dates and 169 five-minute rows. "
                         f"Found {len(rows)} rows, initial widths {shape}, "
                         f"prefix {text[:50]!r}")
    days = [datetime.strptime(s, "%d/%m/%Y").date() for s in rows[0]]
    if days != sorted(set(days)) or any(d.weekday() > 4 for d in days):
        raise ValueError("Expected distinct increasing weekday dates")
    samples = []
    for i, row in enumerate(rows[1:]):
        if len(row) != 165 or row[0].zfill(5) != clock(i, 5):
            raise ValueError(f"Unexpected time or missing cell at row {i+1}")
        counts = list(map(int, row[1:]))
        if min(counts) < 0:
            raise ValueError("Negative count")
        samples.append(counts)
    # Normalize whitespace only. Pin the source before aggregating any values.
    canonical = "".join("\t".join(row) + "\n" for row in rows)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    if digest != DIGEST:
        raise ValueError(f"Unexpected source SHA-256: {digest}")
    return days, aggregate(np.array(samples, dtype=int).T)


def aggregate(grid):
    if grid.ndim != 2 or grid.shape[1] != 169:
        raise ValueError("Expected 169 samples per day")
    # [07:00,21:00). The final 21:00–21:05 bucket cannot form a full half-hour.
    return grid[:, :168].reshape(len(grid), 28, 6).sum(axis=2)


def load_data():
    raw = HERE / "callcenter.txt"
    if raw.exists():
        return parse(raw.read_text(encoding="utf-8-sig"))
    with urlopen(URL, timeout=30) as reply:
        return parse(reply.read(500000).decode("utf-8-sig"))
