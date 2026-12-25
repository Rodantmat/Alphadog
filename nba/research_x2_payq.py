#!/usr/bin/env python3
"""X2 PAYQ: what do the apps really pay for PrizePicks adjusted_odds lines and Underdog prediction_market legs? (research only, NBA)
Reads stored quote files nba/data/pp_payouts/*.json, board git history, nba_research.x2_*, nba_market.ud_*.
Writes ONLY nba_research.x2_payq_out. Run: nba-research-run.yml script=research_x2_payq.py"""
import glob, hashlib, json, math, os, sys, time
from collections import defaultdict, Counter
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import research_x2_play as XP

CONN, q, log, lk = XP.CONN, XP.q, XP.log, XP.lk
BE6, BEUD, SEEDS, NB = 6 ** (-1 / 3), 6.5 ** (-1 / 3), 200, 2000
FGRID = [1.0, .97, .95, .93, .90, .85, .80]
POW = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}
FLEX = {2: {2: 2.0, 1: .5}, 3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: .4}, 6: {6: 25.0, 5: 2.0, 4: .4}}


def emit(section, **r):
    CONN.execute("INSERT INTO nba_research.x2_payq_out(section,data) VALUES (%s,%s::jsonb)", (section, json.dumps(XP.clean(r))))


def guard(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        emit("error", where=fn.__name__, msg=f"{type(e).__name__}: {str(e)[:600]}")


def pct(v):
    v = np.asarray(v, float)
    return dict(n=len(v), mn=v.min(), p10=np.percentile(v, 10), med=np.median(v), p90=np.percentile(v, 90), mx=v.max(), mean=v.mean()) if len(v) else dict(n=0)


def norm(s):
    return XP.NN.norm_name(s or "")


# ------------------------------------------------------------------ PrizePicks quote files joined to their own board
def pp_files():
    board_seen = {}            # (pid, line) -> (month, stat, odds, adj, allow)
    slips = []                 # per ok quote
    meta = Counter()
    attrs = Counter()
    for f in sorted(glob.glob(os.path.join(HERE, "data", "pp_payouts", "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            meta["bad_file"] += 1
            continue
        meta["files"] += 1
        if str((d.get("meta") or {}).get("league") or "7") != "7":
            meta["non_nba_file"] += 1
            continue
        day = os.path.basename(f).split("_")[3][:8]
        bd = {}
        for r in d.get("board") or []:
            bd[str(r["id"])] = r
            board_seen[(str(r["id"]), r["line"])] = (day[:6], r.get("stat"), r.get("odds"), bool(r.get("adjusted_odds")), r.get("allow") or "")
            attrs.update(k for k in r if k not in ())
        for z in d.get("quotes") or []:
            meta["quotes"] += 1
            if str(z.get("status")) != "200" or not z.get("power"):
                meta["quote_not_ok"] += 1
                continue
            legs = []
            for l in z.get("legs") or []:
                b = bd.get(str(l.get("id")))
                if b is None:
                    meta["leg_not_on_board"] += 1
                    break
                legs.append((str(l["id"]), l.get("odds"), l.get("side"), bool(b.get("adjusted_odds")), b.get("allow") or "", l.get("stat"), float(l.get("line")),
                             norm(l.get("name")), str(l.get("game")), b.get("team")))
            else:
                n = len(legs)
                if not 2 <= n <= 6:
                    continue
                pw = (z["power"].get(str(n)) or {}).get(str(n))
                fx = (z.get("flex") or {}).get(str(n)) or {}
                if pw is None:
                    continue
                slips.append((day, z.get("section"), n, legs, float(pw), {int(k): float(v) for k, v in fx.items()}, bool(z.get("power_adj"))))
    return board_seen, slips, meta, attrs


def pp_quotes():
    global QUOTED
    board, slips, meta, attrs = pp_files()
    log("files", dict(meta))
    emit("pp_sources", meta=meta, board_fields=dict(attrs), board_leg_lines=len(board), ok_slips=len(slips))
    B = pd.DataFrame([(k[0], k[1], *v) for k, v in board.items()], columns=["pid", "line", "month", "stat", "odds", "adj", "allow"])
    g = B.groupby(["month", "odds"]).agg(n=("adj", "size"), adj=("adj", "mean")).reset_index()
    emit("pp_board_adj_month", rows=g.to_dict("records"))
    S = B[B.odds == "standard"]
    emit("pp_board_adj_stat", rows=S.groupby("stat").agg(n=("adj", "size"), adj=("adj", "mean")).reset_index().to_dict("records"))
    emit("pp_board_adj_allow", rows=B.groupby(["odds", "allow", "adj"]).size().reset_index(name="n").to_dict("records"))

    # A. all-standard slips against the standard tables
    groups = defaultdict(lambda: dict(q=0, pow_eq=0, flex_eq=0, rat=[], vals=Counter(), legs=set(), flag=0))
    perleg = defaultdict(set)
    legcount = Counter()
    for day, sec, n, legs, pw, fx, flag in slips:
        QUOTED.append((day, sec, n, legs, pw, fx, flag))
        for l in legs:
            legcount[(l[1], l[2], l[3], l[4] == "", )] += 1
        if any(l[1] != "standard" for l in legs):
            continue
        if len({l[7] for l in legs}) < n:
            continue
        diff = len({l[8] for l in legs}) == n
        na = sum(l[3] for l in legs)
        nau = sum(l[3] and l[2] == "under" for l in legs)
        nu = sum(l[2] == "under" for l in legs)
        G = groups[(diff, min(n, 6), min(na, 3), min(nau, 3), "all_under" if nu == n else ("no_under" if nu == 0 else "mixed"))]
        G["q"] += 1
        G["flag"] += flag
        pe = abs(pw - POW[n]) < 1e-9
        G["pow_eq"] += pe
        G["flex_eq"] += fx == FLEX[n]
        G["rat"].append(pw / POW[n])
        if not pe or fx != FLEX[n]:
            G["vals"][f"P{pw} F{fx}"] += 1
        for l in legs:
            if l[3]:
                G["legs"].add((l[0], l[2]))
                if diff:
                    perleg[(l[0], l[2], l[6], l[5])].add((n, na, round(pw / POW[n], 4), day))
    emit("pp_leg_quote_counts", rows=[dict(odds=k[0], side=k[1], adj=k[2], no_allowed_field=k[3], n=v) for k, v in legcount.items()])
    emit("pp_std_slips", rows=[dict(diff_games=k[0], n=k[1], n_adj=k[2], n_adj_under=k[3], sides=k[4], quotes=v["q"], power_eq_std=v["pow_eq"], flex_eq_std=v["flex_eq"],
                                    payout_flag_adjusted=v["flag"], distinct_adj_legs=len(v["legs"]), ratio=pct(v["rat"]), other=dict(v["vals"].most_common(6))) for k, v in sorted(groups.items())])
    OLD = ("Points", "Rebounds", "Assists", "Pts+Rebs+Asts", "Pts+Rebs", "Pts+Asts", "Rebs+Asts", "3-PT Made", "Steals", "Blocked Shots", "Blks+Stls", "Turnovers")
    c = Counter((k[1], "old" if k[3] in OLD else "new") for k in perleg)
    cs = Counter((k[1], k[3]) for k in perleg)
    emit("pp_adj_legs_quoted", by_side_class=[dict(side=a, cls=b, legs=v) for (a, b), v in c.items()], by_stat=[dict(side=a, stat=b, legs=v) for (a, b), v in cs.most_common(60)],
         distinct=len(perleg), factor_all=pct([r[2] for v in perleg.values() for r in v]))
    # B. 2-pick goblin/demon with a standard partner: does an adjusted partner pay less than an unadjusted one for the same alternate?
    pair = defaultdict(lambda: {True: [], False: []})
    for day, sec, n, legs, pw, fx, flag in slips:
        if n != 2:
            continue
        st_ = [l for l in legs if l[1] == "standard"]
        al = [l for l in legs if l[1] != "standard"]
        if len(st_) != 1 or len(al) != 1 or st_[0][8] == al[0][8]:
            continue
        pair[(day, al[0][0], al[0][2], al[0][6])][st_[0][3]].append((pw, st_[0][2]))
    r = defaultdict(list)
    for k, v in pair.items():
        for side in ("over", "under"):
            a = [p for p, s in v[True] if s == side]
            u = [p for p, s in v[False]]
            if a and u:
                r[side].append(np.median(a) / np.median(u))
    emit("pp_partner_test", rows={s: pct(v) for s, v in r.items()}, note="same day, same alternate leg: 2-pick payout with an adjusted standard partner / with an unadjusted one")


QUOTED = []


# ------------------------------------------------------------------ selections and re-pricing
def load_pool():
    A = q("SELECT l.game_date::text d, l.app, l.player_id pid, l.name_key nk, l.prop, l.line, l.side, l.line_type ltype, l.mult, l.game_id, l.team, "
          "s.status::text status FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_settle_legs s ON s.app=l.app AND "
          "s.game_date=l.game_date AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side "
          "WHERE l.app IN ('prizepicks','underdog') AND l.line_type='regular' AND l.is_alt IS NOT TRUE AND l.playable IS NOT FALSE "
          "AND l.player_id IS NOT NULL", "pool")
    A["lk"] = lk(A.line)
    P = q("SELECT game_date::text d, app, name_key nk, prop, line, side, status::text st, reason why FROM nba_research.x2_play_v WHERE app IN ('prizepicks','underdog')", "play")
    P["lk"] = lk(P.line)
    keys = ["d", "app", "nk", "prop", "lk", "side"]
    A = A.merge(P.drop(columns="line").drop_duplicates(keys), on=keys, how="left")
    A["st"], A["why"] = A.st.fillna("U"), A.why.fillna("no_play_row")
    A = A.drop_duplicates(["d", "app", "nk", "prop", "line", "side"]).reset_index(drop=True)
    A["status"] = A.status.fillna("N")
    A["pid"] = A.pid.astype(int)
    A = A.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    A = XP.add_probs(A)
    A["score"] = np.where(A.side == "O", 1 - A.p_adj, A.p_adj)
    c = A[A.side == "U"].groupby(["app", "prop", "d"]).size().reset_index()
    old = {(r.app, r.prop) for r in c[c.d < "2026-07-01"].itertuples()}
    A["cls"] = ["old" if (a, p) in old else "new" for a, p in zip(A.app, A["prop"])]
    return A


def boot(num, den):
    num, den = np.asarray(num, float), np.asarray(den, float)
    rng = np.random.default_rng(1)
    ix = rng.integers(0, len(num), (NB, len(num)))
    v = num[ix].sum(1) / den[ix].sum(1) * 100
    return dict(roi=num.sum() / den.sum() * 100, lo=np.percentile(v, 2.5), hi=np.percentile(v, 97.5))


def flat(X, be, f):
    G = X.assign(b=be, f=f)
    G = G[G.status.isin(["W", "L"])]
    if not len(G):
        return dict(n=0)
    G = G.assign(p=np.where(G.status == "W", G.f / G.b, 0.) - 1, one=1.)
    D = G.groupby("d")[["p", "one"]].sum()
    return dict(n=len(G), days=len(D), hit=(G.status == "W").mean(), legs_per_day=len(X) / X.d.nunique(), mean_be=(G.b / G.f).mean(), **boot(D.p, D.one))


def group_day(game, team, k, rng, one_game):
    left = list(rng.permutation(len(game)))
    out = []
    while len(left) >= k:
        cur, rest = [], []
        for i in left:
            bad = one_game and any(game[i] == game[j] for j in cur)
            if len(cur) < k and not bad:
                cur.append(i)
            else:
                rest.append(i)
        if len(cur) < k:
            break
        out.append(cur)
        left = rest
    return out


def slips_pp(X, k, kind, factors):
    """factors: list of per-leg factor columns. returns {col: roi dict}; same groupings for every scenario."""
    X = X[X.status.isin(["W", "L", "T", "V"])]
    days, acc = [], {c: [] for c in factors}
    cnt = []
    for d, g in X.groupby("d"):
        game, won, live = g.game_id.astype(str).to_numpy(), (g.status == "W").to_numpy(), g.status.isin(["W", "L"]).to_numpy()
        F = {c: g[c].to_numpy(float) for c in factors}
        tot = {c: 0. for c in factors}
        ns = 0
        for s in range(SEEDS):
            rng = np.random.default_rng(int(hashlib.md5(f"{d}|{s}".encode()).hexdigest()[:8], 16))
            for sl in group_day(game, None, k, rng, True):
                lv = [i for i in sl if live[i]]
                m, h = len(lv), int(sum(won[i] for i in lv))
                ns += 1
                for c in factors:
                    fp = float(np.prod(F[c][lv])) if lv else 1.
                    if m < 2:
                        pay = 1.0
                    elif kind == "power" or (kind == "flex" and m < 3):
                        pay = POW[m] * fp if h == m else 0.
                    else:
                        pay = FLEX[m].get(h, 0.) * fp
                    tot[c] += pay - 1
        if ns:
            days.append(d)
            cnt.append(ns / SEEDS)
            for c in factors:
                acc[c].append(tot[c] / SEEDS)
    if not days:
        return {}
    return {c: dict(days=len(days), slips_per_day=float(np.mean(cnt)), **boot(acc[c], cnt)) for c in factors}


def pp_reprice(A):
    V = A[(A.app == "prizepicks") & (A.side == "U")]
    sel = XP.select(V, "score", 10, False)
    sel = sel[sel.d >= "2026-07-01"].copy()
    sel["adj"] = (sel.why == "pp_std_adjusted_odds").astype(float)
    V = V[V.d >= "2026-07-01"].copy()
    V["adj"] = (V.why == "pp_std_adjusted_odds").astype(float)
    V["known"] = V.why.isin(["pp_std_adjusted_odds", "open", "pp_no_allowed_field"])
    V["dec"] = pd.qcut(V.p_adj.rank(method="first"), 10, labels=False)
    emit("pp_adj_vs_prob", rows=V[V.known].groupby(["cls", "dec"]).agg(n=("adj", "size"), adj=("adj", "mean"), p=("p_adj", "mean")).reset_index().to_dict("records"))
    emit("pp_sel_state", rows=sel.groupby(["cls", "why"]).size().reset_index(name="n").to_dict("records"), n=len(sel), days=sel.d.nunique())
    emit("pp_adj_hit", rows=sel[sel.status.isin(["W", "L"])].assign(w=lambda x: x.status == "W").groupby(["cls", "adj"]).agg(n=("w", "size"), hit=("w", "mean")).reset_index().to_dict("records"))
    # did we quote the very legs that were selected?
    idx = defaultdict(list)
    for day, sec, n, legs, pw, fx, flag in QUOTED:
        for l in legs:
            idx[(f"{day[:4]}-{day[4:6]}-{day[6:]}", l[7], l[6], l[2])].append((l, n, pw, fx, legs))
    hit_u, hit_o, ex = [], [], []
    for r in sel.itertuples():
        u = idx.get((r.d, norm(r.nk), float(r.line), "under"), [])
        o = idx.get((r.d, norm(r.nk), float(r.line), "over"), [])
        for side, lst, store in (("under", u, hit_u), ("over", o, hit_o)):
            std = [z for z in lst if z[0][1] == "standard" and all(x[1] == "standard" for x in z[4]) and len({x[8] for x in z[4]}) == z[1]]
            if std:
                eq = sum(abs(z[2] - POW[z[1]]) < 1e-9 and z[3] == FLEX[z[1]] for z in std)
                store.append(dict(adj=bool(r.adj), cls=r.cls, quotes=len(std), eq=eq))
    for nm, lst in (("under", hit_u), ("over", hit_o)):
        H = pd.DataFrame(lst)
        emit("pp_selected_quoted", side=nm, rows=[] if not len(H) else H.groupby(["adj", "cls"]).agg(legs=("quotes", "size"), quotes=("quotes", "sum"), eq_std=("eq", "sum")).reset_index().to_dict("records"),
             note="same date, player and line (stat not compared by key, so approximate)")
    cols = []
    for f in FGRID:
        c = f"f{int(f * 100)}"
        sel[c] = np.where(sel.adj == 1, f, 1.0)
        cols.append(c)
    per = [("2026-27", "2026-07-01", "2027-07-01"), ("2026-10", "2026-10-01", "2026-11-01"), ("2026-11", "2026-11-01", "2026-12-01"), ("2026-12", "2026-12-01", "2027-01-01")]
    for name, a, b in per:
        X = sel[(sel.d >= a) & (sel.d < b)]
        for c in cols:
            emit("pp_flat", period=name, cls="all", scen=c, **flat(X, BE6, X[c].to_numpy()))
            if name == "2026-27":
                for cl in ("old", "new"):
                    Y = X[X.cls == cl]
                    emit("pp_flat", period=name, cls=cl, scen=c, **flat(Y, BE6, Y[c].to_numpy()))
        if name == "2026-27":
            for k, kind in ((3, "power"), (4, "flex"), (5, "flex")):
                for c, v in slips_pp(X, k, kind, cols).items():
                    emit("pp_slip", struct=f"{k}{kind}", scen=c, universe="R48", **v)
                log("pp slips", k, kind)
    clean_ = sel[sel.adj == 0]
    emit("pp_flat", period="2026-27", cls="all", scen="drop_adjusted_no_refill", **flat(clean_, BE6, np.ones(len(clean_))))
    W = XP.select(V[V.adj == 0], "score", 10, False).copy()
    W["f100"] = 1.0
    emit("pp_flat", period="2026-27", cls="all", scen="unadjusted_refill", **flat(W, BE6, np.ones(len(W))))
    for k, kind in ((3, "power"), (4, "flex"), (5, "flex")):
        for c, v in slips_pp(W, k, kind, ["f100"]).items():
            emit("pp_slip", struct=f"{k}{kind}", scen="f100", universe="unadjusted_refill", **v)


def slips_ud2(X):
    X = X[X.status.isin(["W", "L", "T", "V"])]
    num, den = [], []
    for d, g in X.groupby("d"):
        game, won, live = g.game_id.astype(str).to_numpy(), (g.status == "W").to_numpy(), g.status.isin(["W", "L"]).to_numpy()
        m = pd.to_numeric(g.mult, errors="coerce").fillna(1.).to_numpy()
        tot, ns = 0., 0
        for s in range(SEEDS):
            rng = np.random.default_rng(int(hashlib.md5(f"{d}|{s}".encode()).hexdigest()[:8], 16))
            for i, j in group_day(game, None, 2, rng, True):
                ns += 1
                if not (live[i] and live[j]):
                    continue
                tot += (3.5 * m[i] * m[j] if won[i] and won[j] else 0.) - 1
        if ns:
            num.append(tot / SEEDS)
            den.append(ns / SEEDS)
    return dict(days=len(num), slips_per_day=float(np.mean(den)), **boot(num, den)) if num else dict(days=0)


def ud_reprice(A):
    V = A[(A.app == "underdog") & (A.side == "U") & (A.d >= "2026-07-01")].copy()
    m = pd.to_numeric(V.mult, errors="coerce").fillna(1.0)
    V["m1"] = np.abs(m - 1) < .005
    V["pred"] = V.why == "ud_prediction"
    stored = XP.select(V, "score", 10, False)
    one = V[V.m1]
    arms = [("R49_as_stored", stored), ("all_1x", XP.select(one, "score", 10, False)), ("no_prediction_refill", XP.select(one[~one.pred], "score", 10, False)),
            ("prediction_only_top10", XP.select(one[one.pred], "score", 10, False)), ("as_stored_prediction_legs", stored[stored.pred]),
            ("as_stored_other_legs", stored[~stored.pred])]
    for name, X in arms:
        for per, a, b in (("2026-27", "2026-07-01", "2027-07-01"), ("2026-10", "2026-10-01", "2026-11-01"), ("2026-11", "2026-11-01", "2026-12-01"), ("2026-12", "2026-12-01", "2027-01-01")):
            Y = X[(X.d >= a) & (X.d < b)]
            if not len(Y):
                continue
            be = BEUD / pd.to_numeric(Y.mult, errors="coerce").fillna(1.0).to_numpy()
            emit("ud_flat", arm=name, period=per, pred_share=Y.pred.mean(), **flat(Y, be, np.ones(len(Y))))
            if per == "2026-27":
                emit("ud_2pick", arm=name, **slips_ud2(Y))
        log("ud", name)
    emit("ud_hist_flag", rows=q("SELECT season, count(*) n, count(*) FILTER (WHERE why='ud_prediction') pred FROM (SELECT CASE WHEN game_date<'2025-07-01' THEN '2024-25' WHEN game_date<'2026-07-01' THEN '2025-26' ELSE '2026-27' END season, reason why FROM nba_research.x2_play_v WHERE app='underdog') z GROUP BY 1 ORDER BY 1").to_dict("records"))


# ------------------------------------------------------------------ Underdog raw payload (git history of the board file)
def ud_payload():
    XP.git("fetch", "--filter=blob:none", "--shallow-since=2026-10-19", "origin", "main")
    caps = XP.index_captures("underdog")
    bydate = {}
    for ts, oid, c in caps:
        t = time.gmtime(ts)
        if 20 <= t.tm_hour <= 23:                      # around the betting window (13:00-16:00 PT)
            bydate.setdefault(time.strftime("%Y-%m-%d", t), oid)
    days = sorted(bydate)[::4] + sorted(bydate)[-2:]
    XP.fetch_blobs([bydate[d] for d in days])
    agg = defaultdict(lambda: dict(n=0, price=defaultdict(list), mult=defaultdict(Counter), keys=Counter(), prov=Counter(), combo=Counter()))
    extra, sample = Counter(), {}
    for d in sorted(set(days)):
        doc = json.loads(XP.blob(bydate[d]))
        main = {l.get("line_id") for l in (doc.get("legs") or []) if l.get("is_main") is not False}
        for r in doc.get("raw_lines") or []:
            if r.get("id") not in main:
                continue
            ou = r.get("over_under") or {}
            pred = bool(ou.get("prediction_market"))
            G = agg[pred]
            G["n"] += 1
            G["prov"][str(r.get("provider_type"))] += 1
            G["combo"][str(sorted(k for k, v in (r.get("combinable_by") or ou.get("combinable_by") or {}).items() if v))] += 1
            for o in r.get("options") or []:
                side = o.get("choice")
                od = o.get("odds") or {}
                for k, v in od.items():
                    if v:
                        G["keys"][k] += 1
                        if isinstance(v, dict):
                            for kk in ("decimal_price", "decimal", "multiplier", "payout_multiplier"):
                                if v.get(kk) is not None:
                                    G["price"][f"{side}|{k}.{kk}"].append(float(v[kk]))
                for kk in ("decimal_price", "payout_multiplier"):
                    if o.get(kk) is not None:
                        G["mult"][f"{side}|{kk}"][round(float(o[kk]), 2)] += 1
            if pred not in sample:
                sample[pred] = {k: v for k, v in r.items() if k != "options"}
                sample[pred]["option0"] = (r.get("options") or [None])[0]
        extra.update(k for r in (doc.get("raw_lines") or [])[:50] for k in r)
    emit("ud_payload", captures=len(set(days)), rows=[dict(prediction=p, n=G["n"], provider_type=G["prov"], odds_keys=G["keys"], combinable=dict(G["combo"].most_common(5)),
                                                           price={k: pct(v) for k, v in G["price"].items()}, option_payout={k: dict(v.most_common(8)) for k, v in G["mult"].items()}) for p, G in agg.items()],
         line_keys=list(extra))
    emit("ud_payload_sample", rows={str(k): json.dumps(v, default=str)[:2500] for k, v in sample.items()})


def main():
    CONN.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_payq_out (id bigserial PRIMARY KEY, section text, data jsonb, at timestamptz default now())")
    CONN.execute("TRUNCATE nba_research.x2_payq_out")
    guard(pp_quotes)
    A = load_pool()
    guard(lambda: pp_reprice(A))
    guard(lambda: ud_reprice(A))
    guard(ud_payload)
    emit("done", seconds=time.time() - XP.T0)
    log("DONE")


# ------------------------------------------------------------------ second pass (MODE=extra): the thin cases
OLDSTAT = ("Points", "Rebounds", "Assists", "Pts+Rebs+Asts", "Pts+Rebs", "Pts+Asts", "Rebs+Asts", "3-PT Made", "Steals", "Blocked Shots", "Blks+Stls", "Turnovers")


def extra_pp():
    _, slips, _, _ = pp_files()
    res = defaultdict(lambda: dict(legs=set(), q=0, eq=0, two=[], days=set()))
    for day, sec, n, legs, pw, fx, flag in slips:
        if any(l[1] != "standard" for l in legs) or len({l[7] for l in legs}) < n or len({l[8] for l in legs}) < n:
            continue
        eq = abs(pw - POW[n]) < 1e-9 and fx == FLEX[n]
        na = sum(l[3] for l in legs)
        for l in legs:
            cls = "old" if l[5] in OLDSTAT else "new"
            key = (l[2], cls, bool(l[3]), l[4] == "", l[5] if cls == "new" else "")
            G = res[key]
            G["legs"].add((l[0], l[6]))
            G["q"] += 1
            G["eq"] += eq
            G["days"].add(day)
            if n == 2 and (na == 1 and l[3]):
                G["two"].append(pw / 3.0)
    emit("pp_thin", rows=[dict(side=k[0], cls=k[1], adj=k[2], no_allowed_field=k[3], stat=k[4], legs=len(v["legs"]), leg_quotes=v["q"], exact_std=v["eq"], days=len(v["days"]),
                               first=min(v["days"]), last=max(v["days"]), two_pick_factor=pct(v["two"])) for k, v in sorted(res.items())])


def extra_ud(A):
    V = A[(A.app == "underdog") & (A.side == "U") & (A.d >= "2026-07-01")].copy()
    V["pred"] = V.why == "ud_prediction"
    stored = XP.select(V, "score", 10, False)
    one = XP.select(V[V.pred], "score", 10, False)
    XP.git("fetch", "--filter=blob:none", "--shallow-since=2026-10-19", "origin", "main")
    caps = XP.index_captures("underdog")
    ts_ = np.array([c[0] for c in caps])
    snaps = q("SELECT game_date::text d, name_key nk, prop, line, extract(epoch FROM snapshot_ts) snap FROM nba_research.x2_legs WHERE app='underdog' AND side='U' "
              "AND line_type='regular' AND is_alt IS NOT TRUE AND game_date>='2026-10-19'", "ud snaps")
    snaps["lk"] = lk(snaps.line)
    cache = {}
    for name, X in (("R49_as_stored", stored), ("prediction_only_top10", one)):
        X = X.assign(lk=lk(X.line)).merge(snaps.drop(columns="line").drop_duplicates(["d", "nk", "prop", "lk"]), on=["d", "nk", "prop", "lk"], how="left")
        want = {}
        for i, r in X.iterrows():
            if pd.isna(r.snap):
                continue
            j = int(np.argmin(np.abs(ts_ - r.snap)))
            if abs(ts_[j] - r.snap) <= 3:
                want.setdefault((caps[j][1], r.d), []).append(i)
        XP.fetch_blobs(list({k[0] for k in want} - set(cache)))
        X["mod"], X["price"], X["kind"] = np.nan, np.nan, None
        for (oid, d), ids in want.items():
            if oid not in cache:
                cache[oid] = json.loads(XP.blob(oid))
            doc = cache[oid]
            raw = {r.get("id"): r for r in doc.get("raw_lines") or []}
            look = {}
            for l in (doc.get("legs") or []):
                if l.get("line") is None or not l.get("player") or l.get("is_main") is False:
                    continue
                rw = raw.get(l.get("line_id")) or {}
                for o in rw.get("options") or []:
                    if o.get("choice") != "lower":
                        continue
                    od = o.get("odds") or {}
                    kind = "prediction" if od.get("prediction") else "fantasy"
                    look.setdefault((norm(l.get("player")), int(round(float(l["line"]) * 100))), []).append(
                        (o.get("payout_multiplier"), (od.get(kind) or {}).get("decimal"), kind, l.get("lower_payout_modifier")))
            for i in ids:
                c = look.get((X.at[i, "nk"], int(X.at[i, "lk"])))
                if c:
                    pred = bool(X.at[i, "pred"])
                    c = sorted(c, key=lambda e: ((e[2] == "prediction") != pred, abs(float(e[0] or 9) - 1)))[0]
                    X.at[i, "mod"], X.at[i, "price"], X.at[i, "kind"] = float(c[0]) if c[0] is not None else np.nan, float(c[1]) if c[1] is not None else np.nan, c[2]
        for pred, G in X.groupby("pred"):
            emit("ud_sel_payload", arm=name, prediction=bool(pred), legs=len(G), matched=int(G.kind.notna().sum()), kinds=G.kind.value_counts().to_dict(),
                 mod=pct(G["mod"].dropna()), mod_below_1=int((G["mod"] < .995).sum()), mod_above_1=int((G["mod"] > 1.005).sum()), price=pct(G.price.dropna()))
        Y = X.copy()
        m = np.where(Y["mod"].notna(), Y["mod"], 1.0)
        emit("ud_flat_rawmod", arm=name, mean_mod=float(m.mean()), **flat(Y, BEUD / m, np.ones(len(Y))))
        Y["mult"] = m
        emit("ud_2pick_rawmod", arm=name, **slips_ud2(Y))


def main_extra():
    CONN.execute("DELETE FROM nba_research.x2_payq_out WHERE section IN ('pp_thin','ud_sel_payload','ud_flat_rawmod','ud_2pick_rawmod','error','done2')")
    guard(extra_pp)
    A = load_pool()
    guard(lambda: extra_ud(A))
    emit("done2", seconds=time.time() - XP.T0)


if __name__ == "__main__":
    main_extra() if os.environ.get("MODE") == "extra" else main()
