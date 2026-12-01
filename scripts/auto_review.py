"""Write the post-matchday review for every manager file that records a matchday's deadline XI, once
the game has published that matchday's points and no review exists yet. Run by data-sync."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ufe.report import review  # noqa: E402


def main() -> None:
    pts = pd.read_csv(ROOT / "data/processed/feed_md_points.csv")
    done_mds = sorted(int(m) for m, g in pts.groupby("md") if (g.points != 0).sum() > 100)
    for f in sorted((ROOT / "data/managers").glob("*.yaml")):
        cfg = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        for md in done_mds:
            rec = cfg.get(f"md{md}") or {}
            out = ROOT / f"data/runs/md{md}/review_{f.stem}.md"
            if not rec.get("xi") or out.exists() or not (ROOT / f"data/runs/md{md}/snapshot.json").exists():
                continue
            try:
                print("review:", review.write(md, f.stem))
            except Exception as e:  # noqa: BLE001  (one bad record must not stop the others)
                print(f"::warning::MD{md} review for {f.stem} failed: {e}")


if __name__ == "__main__":
    main()
