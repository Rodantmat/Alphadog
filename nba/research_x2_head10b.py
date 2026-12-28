#!/usr/bin/env python3
"""X2 HEAD10 final run: research_x2_head10 (imported) with product scope, PrizePicks 26-27 special=3 main lines, a minutes-information
ladder, and the Underdog pool built from the already loaded universe (the slate8 udv join takes minutes per month).
Research only. HINDSIGHT ORACLES ARE DIAGNOSTICS. Writes only nba_research.x2_head10_out."""
import os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_head10 as H  # noqa: E402

_q = H.q
MIN = ("(nba_research.x2_bv2_px(dist,mean*least(greatest((exp_min+{r}*(am-exp_min)+sqrt({r}*(1-{r}))*msd*z)/exp_min,0.05),2.5),phi,line,g))[1:2]")


def q2(sql):
    """PrizePicks 2026-27 main lines carry special=3 (adjusted odds) and unknown status: slate7's own pool rule.
    Baseline price also with a PARTIAL minutes signal that explains 5/10/25% of the minutes error (simulated, seeded per player-day)."""
    if "FROM nba_research.x2_legs WHERE app IN" in sql:
        old = "(side_status=1 AND special=0 AND prediction_market IS NOT TRUE)"
        assert old in sql
        sql = sql.replace(old, "(prediction_market IS NOT TRUE AND ((app='prizepicks' AND side_status IN (1,2) AND special IN (0,3))"
                               " OR (app<>'prizepicks' AND side_status=1 AND special=0)))")
    if "j AS (SELECT DISTINCT ON (k.d,k.pid,k.prop,k.line)" in sql:
        u = "(abs(('x'||substr(md5(k.d::text||k.pid::text),{a},7))::bit(28)::int){p})/{n}"
        old = "v.dist, v.mean::float8 mean, v.phi, v.g"
        assert old in sql and "END p2 FROM j" in sql
        sql = sql.replace(old, old + ", greatest((v.min_q90-v.min_q10)::float8/2.563,1.0) msd, sqrt(-2*ln(" + u.format(a=1, p="+1", n="268435457.0")
                          + "))*cos(6.283185307*" + u.format(a=9, p="", n="268435456.0") + ") z")
        more = "".join(", CASE WHEN am>0 AND exp_min>0 THEN " + MIN.format(r=r) + f" END {c}" for c, r in (("p3", "0.05"), ("p4", "0.10"), ("p5", "0.25")))
        sql = sql.replace("END p2 FROM j", "END p2" + more + " FROM j")
    return _q(sql)


H.q = q2
_build, _oracles, _ceil, _loss, _cal, _be, _depth = H.build_universe, H.add_oracles, H.ceilings, H.elected, H.calibration, H.breakeven, H.depth


def scope(U):
    under = U.side == "U"
    return (((U.app.isin(["underdog", "betr"])) & under) | ((U.app == "fliff") & under & (U.m > 1) & (U.m < 1.5))
            | ((U.app == "sleeper") & under & (U.m > 1) & (U.m < 2.2)) | ((U.app == "prizepicks") & ((U.line % 1).abs() > .25)))


def build():
    U = _build()
    for c, src in (("m05", "p3"), ("m10", "p4"), ("m25", "p5")):
        U[c] = [np.nan if not isinstance(v, list) else float(v[0] if s == "O" else v[1]) for v, s in zip(U[src], U.side)]
    U = U.drop(columns=["p3", "p4", "p5"])
    U["scope"] = scope(U)
    return U


def oracles(U):
    U = _oracles(U)
    for c in ("m05", "m10", "m25"):
        U["o_" + c] = H.il(H.lg(U.p_win) + H.lg(U[c]) - H.lg(U.pb))
    S = U[U.scope]                                  # hindsight calibration cells inside the product scope only
    base = S.groupby(["app", "side", "season"]).y.transform("mean")
    dec = S.groupby(["app", "side", "season"]).p_win.transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False))
    S = S.assign(dec=dec)
    od = H.cellrate(S, ["app", "side", "season", "dec"], base)
    oc = H.cellrate(S, ["app", "side", "season", "prop", "ltier", "dec"], od)
    U.loc[S.index, "o_dec"] = od
    U.loc[S.index, "o_cell"] = oc
    return U


for n, c in (("minutes info 5%", "o_m05"), ("minutes info 10%", "o_m10"), ("minutes info 25%", "o_m25")):
    H.RANKERS.append((n, c, "min", True))
    H.PAIR[n] = "ours, DNP known"

_udv = {}


def elected(U):
    T = U[(U.app == "underdog") & (U.side == "U")]
    _udv["rows"] = [[d, nk, prop, line, m, team, game if isinstance(game, str) else "", st, pw]
                    for d, nk, prop, line, m, team, game, st, pw in zip(T.d, T.nk, T["prop"], T.line, T.m, T.team, T.game_id, T.st, T.p_win)]
    H.S8.raw_udv = lambda conn: _udv["rows"]
    _loss(U)


def calibration(U):
    _cal(U.assign(m=U.m.where(U.scope, 0.0)))      # "played" = top 20 by value inside the product scope


H.build_universe, H.add_oracles = build, oracles
H.ceilings, H.elected, H.calibration = lambda U: _ceil(U[U.scope]), elected, calibration
H.breakeven, H.depth = lambda U: _be(U[U.scope]), lambda U: _depth(U[U.scope])

if __name__ == "__main__":
    H.main()
