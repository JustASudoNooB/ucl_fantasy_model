"""What does this football-data.org key's plan give? Prints one line per resource (status, size,
sample), never the key. Run by the manual workflow 'probe-football-data'."""
from __future__ import annotations

import json
import os
import time

import httpx

BASE = "https://api.football-data.org/v4"
KEY = os.environ.get("UFE_FOOTBALL_DATA_KEY", "")


def get(path: str):
    r = httpx.get(BASE + path, headers={"X-Auth-Token": KEY}, timeout=30)
    time.sleep(6.5)                                   # free plan: 10 requests a minute
    try:
        body = r.json()
    except Exception:  # noqa: BLE001
        body = {}
    return r.status_code, body


def note(msg: str) -> None:
    print(f"::notice::{msg[:900]}")


def main() -> None:
    if not KEY:
        note("no UFE_FOOTBALL_DATA_KEY secret")
        return
    s, b = get("/competitions")
    note(f"competitions {s}: " + ", ".join(f"{c.get('code')}({c.get('plan')})" for c in b.get("competitions", [])))
    for code in ("PL", "PD", "BL1", "SA", "FL1", "CL"):
        s, b = get(f"/competitions/{code}/scorers?limit=100")
        sc = b.get("scorers", [])
        sample = "; ".join(f"{x['player']['name']} ({x['team'].get('tla')}) g{x.get('goals')} a{x.get('assists')} pk{x.get('penalties')} m{x.get('playedMatches')}" for x in sc[:3])
        note(f"scorers {code} {s}: n={len(sc)} season={b.get('season', {}).get('startDate')} | {sample} | {b.get('message', '')}")
    s, b = get("/competitions/CL/matches?status=FINISHED")
    ms = b.get("matches", [])
    note(f"CL finished matches {s}: n={len(ms)} {b.get('message', '')}")
    if ms:
        mid = ms[-1]["id"]
        s, m = get(f"/matches/{mid}")
        keys = sorted(m.keys())
        lu = (m.get("homeTeam") or {}).get("lineup")
        note(f"match {mid} {s}: keys={keys} | homeTeam keys={sorted((m.get('homeTeam') or {}).keys())} | lineup={'yes ' + str(len(lu)) if lu else 'no'} | goals={len(m.get('goals') or [])}")
        tid = ms[-1]["homeTeam"]["id"]
        s, t = get(f"/teams/{tid}")
        note(f"team {tid} {s}: squad={len(t.get('squad') or [])} {t.get('message', '')}")


if __name__ == "__main__":
    main()
