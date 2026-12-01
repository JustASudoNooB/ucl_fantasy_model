from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
MATCHES = ROOT / "data" / "matches"
ODDS = ROOT / "data" / "odds"
LEDGER = ROOT / "ledger" / "predictions.csv"
PICKS = ROOT / "picks" / "zero.csv"
REPORTS = ROOT / "reports"

# openfootball code -> (name, football-data.co.uk division, local time zone of the kick-off times)
LEAGUES = {
    "en.1": ("Premier League", "E0", ZoneInfo("Europe/London")),
    "es.1": ("La Liga", "SP1", ZoneInfo("Europe/Madrid")),
    "de.1": ("Bundesliga", "D1", ZoneInfo("Europe/Berlin")),
    "it.1": ("Serie A", "I1", ZoneInfo("Europe/Rome")),
    "fr.1": ("Ligue 1", "F1", ZoneInfo("Europe/Paris")),
}
SECOND = {"en.1": "en.2", "es.1": "es.2", "de.1": "de.2", "it.1": "it.2", "fr.1": "fr.2"}
SECOND_DIV = {"en.2": "E1", "es.2": "SP2", "de.2": "D2", "it.2": "I2", "fr.2": "F2"}
SEASON = "2026-27"
