"""The learned model and the blend: no forecast sees its own result, and the per-model grids are consistent."""
import numpy as np
import pandas as pd

from elp import ensemble, learn


def _toy():
    rows = []
    clubs = ["A FC", "B FC", "C FC", "D FC"]
    d = pd.Timestamp("2025-08-01")
    for k in range(30):
        h, a = clubs[k % 4], clubs[(k + 1 + k // 4) % 4]
        if h == a:
            continue
        rows.append(dict(league="en.1", season="2025-26", date=str((d + pd.Timedelta(days=7 * k)).date()), home=h, away=a,
                         hg=float(k % 3), ag=float((k + 1) % 2), hs=10.0, as_=8.0, hst=4.0, ast=3.0, hc=5.0, ac=4.0))
    t = pd.DataFrame(rows)
    t["id"] = t.league + "|" + t.date + "|" + t.home + "|" + t.away
    return t


def test_features_never_see_their_own_result():
    t = _toy()
    f1 = learn.features(t)
    t2 = t.copy()
    t2.loc[t2.index[-1], ["hg", "ag"]] = [9.0, 0.0]                 # change the last result only
    f2 = learn.features(t2)
    cols = [c for c in learn.FEATURES if c != "lg"]
    pd.testing.assert_frame_equal(f1[cols], f2[cols])               # its own row is unchanged
    t3 = t.copy()
    t3.loc[t3.index[0], ["hg", "ag"]] = [9.0, 0.0]                 # an earlier result does move later rows
    f3 = learn.features(t3)
    assert not np.allclose(f1[cols].iloc[-1].astype(float).fillna(0), f3[cols].iloc[-1].astype(float).fillna(0))


def test_reweight_hits_target_and_keeps_shape():
    g = learn.grid(1.6, 1.1)
    q = np.array([0.5, 0.3, 0.2])
    r = ensemble.reweight(g, q)
    assert np.allclose(ensemble.hda(r), q, atol=1e-9)
    lo = np.tril(np.ones_like(g), -1).astype(bool)                  # inside the home-win region, ratios unchanged
    assert np.allclose((r[lo] / g[lo]) / (r[lo] / g[lo])[0], 1)


def test_pool_weights():
    ps = {"stat": [0.5, 0.3, 0.2], "trees": [0.4, 0.3, 0.3], "market": None}
    assert np.allclose(ensemble.pool(ps, {"stat": 1.0, "trees": 0.0}), ps["stat"])
    p = ensemble.pool(ps, {"stat": 0.5, "trees": 0.5})
    assert abs(p.sum() - 1) < 1e-12 and ps["trees"][0] < p[0] < ps["stat"][0]


def test_fpl_display_names():
    from elp.fpl import display
    assert display("Bukayo Saka", "Saka") == "Bukayo Saka"
    assert display("Gabriel dos Santos Magalhães", "Gabriel") == "Gabriel"
    assert display("Bruno Borges Fernandes", "B.Fernandes") == "Bruno Fernandes"
