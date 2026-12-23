#!/usr/bin/env python3
"""GAP B07 - integer-line / push structure (read-only; nba_research.x_gap_b07_*).
Finding to verify: legs_graded holds NO integer-line legs for any app; UD/Sleeper/Fliff boards carry none; PP carries some. So: quantify, grade PP integer legs from board_outcomes, and price the push effect analytically."""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

def main():
    c = conn()
    A = q(c, """select bookmaker app, case when game_date>=date '2026-07-01' then '26/27' else '25/26' end s, (line%1=0) integer_line, count(*) rows_, count(distinct (game_date, player, market_key, line)) legs, count(distinct game_date) days
        from nba_market.board_snapshots where snapshot_label='window' and bookmaker in ('underdog','prizepicks','sleeper','fliff','betr','betr_us_dfs','pick6') and game_date>=date '2025-11-01'
          and market_key in ('player_points','player_rebounds','player_assists','player_threes','player_points_rebounds_assists','player_points_rebounds','player_points_assists','player_rebounds_assists','player_steals','player_blocks','player_blocks_steals','player_turnovers') group by 1,2,3 order by 1,2,3""")
    pr(A, "A. board presence of integer lines by app/season (window snapshots, main markets)")
    G = q(c, "select app, (line%1=0) il, count(*) n from nba_research.legs_graded where game_date>=date '2025-11-01' group by 1,2 order by 1,2"); pr(G, "B. legs_graded integer-line legs by app (0 => the builder never sees them)")
    # PP integer legs graded via board_outcomes (deduped key outcome)
    O = q(c, """with pp as (select distinct game_date d, player, market_key mk, side, line::float line from nba_market.board_snapshots where snapshot_label='window' and bookmaker='prizepicks' and game_date>=date '2025-11-01' and line%1=0),
        o as (select game_date d, player, market_key mk, side, line::float line, (array_agg(leg_result order by graded_at desc))[1] res from nba_market.board_outcomes where game_date>=date '2025-11-01' and line%1=0 group by 1,2,3,4,5)
        select case when pp.d>=date '2026-07-01' then '26/27' else '25/26' end s, pp.mk, pp.side, o.res, count(*) n from pp left join o on o.d=pp.d and o.player=pp.player and o.mk=pp.mk and o.side=pp.side and o.line=pp.line group by 1,2,3,4 order by 1,2,3,4""")
    pr(O, "C. PrizePicks integer-line legs outcomes (board_outcomes join)")
    O["win"] = np.where(O.res.isin(["over_win"]) & (O.side.str.lower().str.startswith("o")) | (O.res == "under_win") & ~O.side.str.lower().str.startswith("o"), O.n, 0)
    T = O[O.res.isin(["over_win", "under_win", "push"])].copy(); T["w"] = np.where(((T.res == "over_win") & T.side.str.lower().str.startswith("o")) | ((T.res == "under_win") & ~T.side.str.lower().str.startswith("o")), T.n, 0)
    T["p"] = np.where(T.res == "push", T.n, 0)
    S = T.groupby(["s", "mk", "side"]).agg(n=("n", "sum"), win=("w", "sum"), push=("p", "sum")).reset_index(); S["lose"] = S.n - S.win - S.push; S["win_ex_push"] = S.win / (S.win + S.lose); S["push_rate"] = S.push / S.n
    pr(S[S.n >= 100], "D. PP integer legs: win rate excl push / push rate by season, market, side (n>=100)", 4)
    TT = S.groupby("s").agg(n=("n", "sum"), win=("win", "sum"), lose=("lose", "sum"), push=("push", "sum")).reset_index(); TT["win_ex_push"] = TT.win / (TT.win + TT.lose); TT["push_rate"] = TT.push / TT.n; pr(TT, "E. totals", 4)
    # F analytic: EV of PP flex slips (all legs p=0.56 win-prob among half-lines; integer leg: push prob pi, win prob (1-pi)*w)
    rows = []
    for n, flex in [(3, True), (4, True), (5, True), (6, True), (2, False), (3, False), (4, False), (5, False), (6, False)]:
        for pi in [0.0, 0.05, 0.10, 0.15]:
            for k in [1, 2]:
                if k > n: continue
                p = 0.56; legs = [("n", p)] * (n - k) + [("i", p)] * k; ev = 0.0
                for outs in itertools.product(*[(["w", "l"] if t == "n" else ["w", "l", "p"]) for t, _ in legs]):
                    pr_ = 1.0
                    for (t, pp_), o in zip(legs, outs): pr_ *= (pp_ * (1 - (pi if t == "i" else 0)) if o == "w" else ((1 - pp_) * (1 - (pi if t == "i" else 0)) if o == "l" else pi))
                    nn = n - outs.count("p")
                    if nn < 2: pay_ = 1.0 if nn >= 0 else 0.0   # slip refunded when fewer than 2 legs remain
                    else:
                        h = outs.count("w")
                        pay_ = (PPF[nn].get(h, 0.0) if (flex and nn >= 3) else (PPP[nn] if h == nn else 0.0)) if not (flex and nn == 2) else (PPP[2] if h == 2 else 0.0)
                    ev += pr_ * pay_
                base = None
                rows.append(dict(struct=f"{n}{'F' if flex else 'P'}", k_integer_legs=k, push_prob=pi, ev_per_unit=ev))
    F = pd.DataFrame(rows); F0 = F[F.push_prob == 0][["struct", "k_integer_legs", "ev_per_unit"]].rename(columns={"ev_per_unit": "ev0"}); F = F.merge(F0, on=["struct", "k_integer_legs"]); F["ev_vs_nopush_pct"] = 100 * (F.ev_per_unit - F.ev0)
    pr(F[F.k_integer_legs == 1], "F. analytic: PP slip EV (per 1u, all legs 56% win-given-no-push) with 1 integer-line leg vs push prob (PP n-1 rule, PP tables)", 4)
    for nm, df in [("presence", A), ("graded", G), ("pp_outcomes", S), ("pp_totals", TT), ("analytic", F)]:
        try: save_table(c, f"b07_{nm}", df.astype({k: str for k in df.columns if df[k].dtype == object}))
        except Exception as e: P("save fail", nm, e)
    P("DONE B07")
if __name__ == "__main__": main()
