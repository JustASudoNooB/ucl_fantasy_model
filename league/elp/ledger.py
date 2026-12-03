"""The prediction record. Append-only: a (match, source) pair is written once, before kick-off, and
never changed. Sources: "model" (this engine), "zero" (Zero's own picks, from picks/zero.csv) and
"market" (bookmakers' average odds when the forecast was made, overround removed)."""
from __future__ import annotations

import csv
import subprocess
from datetime import datetime, timezone

from .config import LEDGER, PICKS, ROOT

FIELDS = ["id", "league", "season", "round", "date", "time", "home", "away", "source", "made_at",
          "p_home", "p_draw", "p_away", "pick", "xg_home", "xg_away", "p_over25", "p_btts", "top_score",
          "score_pick", "scorer_pick", "note", "version"]


def read() -> list[dict]:
    if not LEDGER.exists():
        return []
    with open(LEDGER, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append(rows: list[dict]) -> int:
    """Write rows whose (match, source) is not already recorded. A match counts as recorded when the
    same fixture was frozen under another date (it moved), so a rescheduled match is forecast once."""
    from .data import same_fixture
    have: dict[str, list[str]] = {}
    for r in read():
        have.setdefault(r["source"], []).append(r["id"])
    new = [r for r in rows if not any(same_fixture(r["id"], x) for x in have.get(r["source"], []))]
    if not new:
        return 0
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    first = not LEDGER.exists()
    with open(LEDGER, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if first:
            w.writeheader()
        for r in new:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
    return len(new)


def now() -> datetime:
    return datetime.now(timezone.utc)


def _line_times() -> dict[int, datetime]:
    """When each line of picks/zero.csv was committed (git blame), so a pick counts from the moment
    it was saved to GitHub, not from when a scheduled run happened to read it."""
    try:
        out = subprocess.run(["git", "blame", "--line-porcelain", str(PICKS.relative_to(ROOT))], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    except Exception:  # noqa: BLE001  (not committed yet, or no git): use the current time
        return {}
    times, line = {}, None
    for ln in out.splitlines():
        parts = ln.split()
        if len(parts) >= 3 and len(parts[0]) == 40 and parts[1].isdigit():
            line = int(parts[2])
        elif ln.startswith("committer-time ") and line is not None:
            times[line] = datetime.fromtimestamp(int(ln.split()[1]), timezone.utc)
    return times


def zero_picks() -> list[dict]:
    """Rows of picks/zero.csv with a pick filled in, each with the time it was committed."""
    if not PICKS.exists():
        return []
    times = _line_times()
    with open(PICKS, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for i, r in enumerate(rows, start=2):           # line 1 is the header
        pick = (r.get("pick") or "").strip().upper()
        if pick not in ("H", "D", "A"):
            continue
        r["pick"] = pick
        r["committed"] = times.get(i)
        out.append(r)
    return out
