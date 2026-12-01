"""Club-name matching between football-data.co.uk and openfootball. Adapted from the UCL engine
(ufe/names.py and ufe/ingest/football_data_uk.py) and kept as a copy so the two projects stay independent."""
from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

_CLUB_TOKENS = {
    "fc", "cf", "ac", "sc", "sk", "fk", "afc", "as", "ssc", "kv", "cp", "bc", "sl", "pae", "sfp",
    "rsc", "ogc", "rc", "club", "de", "the", "calcio", "sad", "cd", "ud", "sv", "ss", "osc", "losc",
    "balompie", "1907", "1899", "1909", "04", "05", "vfl", "vfb", "tsg", "bsc", "if", "bk", "ik",
}


def strip_accents(s: str) -> str:
    s = s.replace("ø", "o").replace("Ø", "O").replace("ß", "ss").replace("ł", "l").replace("Ł", "L")
    s = s.replace("ı", "i").replace("İ", "I").replace("đ", "d").replace("Đ", "D").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s: str) -> str:
    s = strip_accents(s).lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_YEAR = re.compile(r"^(18|19|20)\d\d$")          # founding years: "FC St. Pauli 1910" is "St Pauli"


def club_key(name: str) -> str:
    toks = [t for t in norm(name).split() if t not in _CLUB_TOKENS and not _YEAR.match(t)]
    return " ".join(toks) or norm(name)



ABBR = [  # applied to the club key (lower case, accents stripped) before fuzzy matching
    (r"^man ", "manchester "), (r"^nott m ", "nottingham "), (r"^ath madrid$", "atletico madrid"),
    (r"^ath bilbao$", "athletic bilbao"), (r"^sp lisbon$", "sporting clube de portugal"), (r"^sp gijon$", "sporting gijon"),
    (r"^ein frankfurt$", "eintracht frankfurt"), (r"^m gladbach$", "borussia monchengladbach"),
    (r"^paris sg$", "paris saint germain"), (r"^wolves$", "wolverhampton wanderers"),
    (r"^sheffield utd$", "sheffield united"), (r"^sheffield weds$", "sheffield wednesday"),
    (r"^qpr$", "queens park rangers"), (r"^fc koln$", "koln"), (r"^st pauli$", "fc st pauli"),
    (r"^vallecano$", "rayo vallecano"), (r"^espanol$", "espanyol"), (r"^sociedad$", "real sociedad"),
    (r"^celta$", "celta vigo"), (r"^st etienne$", "saint etienne"), (r"^st truiden$", "sint truidense"),
    (r"^rennes$", "stade rennais"), (r"^sp braga$", "sc braga"), (r"^west brom$", "west bromwich albion"),
    (r"^st gilloise$", "union saint gilloise"), (r"^hearts$", "heart of midlothian"), (r"^for sittard$", "fortuna sittard"),
    (r"^nijmegen$", "nec"), (r"^buyuksehyr$", "istanbul basaksehir"), (r"^ofi crete$", "ofi"),
    (r"^ad alcorcon$", "alcorcon"), (r"^austria vienna$", "austria wien"), (r"^rapid vienna$", "rapid wien"), (r"^mgladbach$", "borussia monchengladbach"),
]
RESERVE = re.compile(r"\b(b|ii|u19|u21|u23|reserves?)\b")

def _expand(name: str) -> str:
    k = club_key(name)
    for pat, rep in ABBR:
        k = re.sub(pat, rep, k)
    return k


def _prefix_score(e: str, cand: str) -> int:
    """92 when every word of the short name starts a different word of the candidate
    ("lyon" -> "olympique lyonnais", "west brom" -> "west bromwich albion"), else 0."""
    a, b = e.split(), cand.split()
    if not a or any(len(t) < 3 for t in a):
        return 0
    used = set()
    for t in a:
        j = next((j for j, u in enumerate(b) if j not in used and u.startswith(t)), None)
        if j is None:
            return 0
        used.add(j)
    return 92


def _best(e: str, keys: dict[str, str]) -> tuple[str | None, int]:
    if not keys:
        return None, 0
    scored = [(max(fuzz.token_set_ratio(e, k), _prefix_score(e, k)), k) for k in keys]
    scored.sort(reverse=True)
    top, k = scored[0]
    if len(scored) > 1 and scored[1][0] == top and top < 100:
        return None, 0                                   # two equally good candidates: do not guess
    return keys[k], top


UNMAPPED: list[str] = []


def name_map(fd_names: list[str], known: list[str], wider: list[str] | None = None) -> dict[str, str]:
    """football-data name -> openfootball name: exact or fuzzy within the league first, then the
    country's other tiers; the expanded name itself when nothing is close (recorded in UNMAPPED)."""
    keys = {club_key(n): n for n in known}
    more = {club_key(n): n for n in (wider or []) if club_key(n) not in keys and not RESERVE.search(club_key(n))}
    out = {}
    for n in fd_names:
        e = _expand(n)
        if e in keys:
            out[n] = keys[e]
            continue
        hit, sc = _best(e, keys)
        if hit is None or sc < 85:
            hit, sc = _best(e, more)
        if hit is not None and sc >= 85:
            out[n] = hit
        else:
            out[n] = e.title()
            if keys:
                UNMAPPED.append(n)
    return out
