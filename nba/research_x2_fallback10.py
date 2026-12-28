#!/usr/bin/env python3
"""X2 FALLBACK10: what to do when a leg of a built slip goes away (sub / shrink / drop / keep), per strategy. Research only, NBA.
Base = research_x2_slate8 / slate7 loaders, builder and settlement (imported, not edited). Reads nba_research / nba_market only;
writes only nba_research.x2_fallback10_out. Run: nba-research-run.yml script=research_x2_fallback10.py.
Parts: rates (real window->close events), drift (keep-or-swap on moved lines), stress (remove legs, replay each plan)."""
import json, math, os, re, sys, time, unicodedata
from datetime import datetime, timezone
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate8 as S8  # noqa: E402
S7 = S8.S7

T0 = time.time(); OUT = []
G = int(os.environ.get("G", "20"))
PARTS = os.environ.get("PARTS", "stress,rates").split(",")
BE = {"underdog": .5345, "fliff": 1.0, "sleeper": 1.0, "prizepicks": .55}
SETS = ["UV2", "UVF4r", "F2", "F3", "P5a", "P5b", "S1"]
CONN = None


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))


def flush_out():
    with CONN.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_fallback10_out (id serial, section text, data jsonb)")
        cur.execute("TRUNCATE nba_research.x2_fallback10_out")
        with cur.copy("COPY nba_research.x2_fallback10_out (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
    log("saved rows", len(OUT))


def q(sql):
    with CONN.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def nkeys(s):
    a = norm(s)
    b = re.sub(r"(jr|sr|iii|ii|iv)$", "", a)
    return (a, b) if a != b else (a,)


MK = {"pts_reb": "points_rebounds", "pts_ast": "points_assists", "pra": "points_rebounds_assists", "reb_ast": "rebounds_assists",
      "threes_made": "threes", "stocks": "blocks_steals"}
PPSTAT = {"points": "Points", "rebounds": "Rebounds", "assists": "Assists", "pra": "Pts+Rebs+Asts", "pts_reb": "Pts+Rebs", "pts_ast": "Pts+Asts",
          "reb_ast": "Rebs+Asts", "threes_made": "3-PT Made", "threes_attempted": "3-PT Attempted", "blocks": "Blocked Shots", "steals": "Steals",
          "stocks": "Blks+Stls", "turnovers": "Turnovers", "fga": "FG Attempted", "fgm": "FG Made", "fta": "Free Throws Attempted",
          "ftm": "Free Throws Made", "oreb": "Offensive Rebounds", "dreb": "Defensive Rebounds", "personal_fouls": "Personal Fouls",
          "two_pointers_attempted": "Two Pointers Attempted", "two_pointers_attempts": "Two Pointers Attempted", "two_pointers_made": "Two Pointers Made",
          "fantasy_points": "Fantasy Score", "dunks": "Dunks"}
PPREV = {v: k for k, v in PPSTAT.items()}


def mkey(prop):
    return "player_" + MK.get(prop, prop)


# ------------------------------------------------------------------ base data
def raw_udv_fast():
    """same rows as S8.raw_udv, joined in Python (the SQL join hit the 900 s statement timeout on a busy database)."""
    out = []
    for a, b in S8.month_starts():
        w = f"game_date>='{a}' AND game_date<'{b}'"
        legs = q(f"""SELECT game_date::text,name_key,prop,line::text,coalesce(mult,1)::text,coalesce(team,''),coalesce(game_id,'') FROM nba_research.x2_legs
            WHERE app='underdog' AND side='U' AND {w} AND playable IS NOT FALSE AND is_alt IS NOT TRUE AND line_type IN ('regular','lower_payout','higher_payout')
            AND line>0 AND (game_date<'2026-07-01' OR (side_status=1 AND special=0 AND prediction_market IS NOT TRUE))""")
        if not legs:
            continue
        st = {r[:4]: r[4] for r in q(f"""SELECT game_date::text,name_key,prop,line::text,coalesce(combo_status,status)::text FROM nba_research.x2_settle_legs
            WHERE app='underdog' AND side='U' AND {w}""")}
        pw = {r[:4]: r[4] for r in q(f"""SELECT f.game_date::text,n.name_key,p.prop,f.line::text,coalesce(round(f.p_win::numeric,6)::text,'')
            FROM nba_research.x2_final2_scores f JOIN nba_research.x2_final2_names n USING (nk_id) JOIN nba_research.x2_final2_props p USING (prop_id)
            WHERE f.app=1 AND f.side='U' AND f.{w.replace(' AND ', ' AND f.')}""")}
        for r in legs:
            k = r[:4]
            if k in st and k in pw and st[k] is not None:
                out.append([r[0], r[1], r[2], r[3], r[4], r[5], r[6], st[k].strip(), pw[k]])
        log("udv month", a, len(out))
    return out


def load_all():
    udv = raw_udv_fast()
    S8.GR.update(S8.raw_grades(CONN))
    pools, slate = S8.load("drop", CONN, udv)
    score = {}
    for d, nk, prop, line, m, team, game, st, pw in udv:
        if pw != "":
            score[("UV", d, nk, prop, float(line), "U")] = float(pw) * float(m or 1)
    for d, nk, prop, line, m, team, game, st, pu, pp in S7.extract("flfav", CONN):
        if pu != "":
            score[("FF", d, nk, prop, float(line), "U")] = float(pu) * float(m)
    for d, nk, prop, line, side, sp, team, game, sl, fl, st in S7.extract("anchor", CONN):
        v = [float(x) for x in (sl, fl) if x != ""]
        score[("ANH", d, nk, prop, float(line), side)] = sum(v) / len(v)
    for var, app, d, nk, prop, line, side, p, m in q("""SELECT variant,app,d::text,name_key,prop,line::float8,side,coalesce(p_pub_strict,p_pub)::float8,
            mult::float8 FROM nba_research.x2_fs_picks WHERE variant IN ('A_pub','A_pub_strict') AND rk<=30"""):
        if p is not None and m is not None:
            nm = {"fliff": "FL", "sleeper": "SL"}.get(app)
            if nm:
                score[(nm + ("_pub" if var == "A_pub" else "_strict"), d, nk, prop, round(line, 2), side)] = p * m
    return pools, slate, score


def sc(score, pool, l):
    return score.get((pool, l.d, l.nk, l.prop, l.line, l.side), score.get((pool, l.d, l.nk, l.prop, round(l.line, 2), l.side)))


FLOORS = {"UV": [.5345, .56, .58], "FF": [1.02, 1.05], "ANH": [.55, .57], "FL_pub": [1.0, 1.05], "SL_strict": [1.0, 1.05]}


# ------------------------------------------------------------------ stress replay
def settle(app, structure, legs, d):
    return S8.settle(app, structure, legs, d, "today", False)


def period_keys(d):
    k = ["all"]
    if d >= "2026-07-01":
        k += ["26-27", "26-27 H1" if d < "2026-11-20" else "26-27 H2"]
    elif d >= "2025-07-01":
        k += ["dev" if d <= "2026-01-31" else "val"]
    else:
        k += ["dev"]
    return k


class Acc:
    def __init__(s):
        s.a = {}

    def add(s, key, d, profit, stake):
        x = s.a.setdefault(key, {}).setdefault(d, [0.0, 0.0, 0])
        x[0] += profit; x[1] += stake; x[2] += 1

    def rows(s, section, names):
        rng = np.random.default_rng(5)
        for key, days in s.a.items():
            v = np.array([days[d] for d in sorted(days)], float)
            p, st, n = v[:, 0], v[:, 1], v[:, 2]
            ix = rng.integers(0, len(v), (2000, len(v)))
            den = st[ix].sum(1)
            bs = p[ix].sum(1) / np.where(den > 0, den, 1)
            r = dict(zip(names, key))
            emit(section, roi=float(p.sum() / st.sum()) if st.sum() else 0.0, lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
                 per_event=float(p.sum() / n.sum()), events=int(n.sum()), days=len(v), **r)


def day_build(name, sd, pools, slate, d):
    """slips of the day per seed, exactly as slate8 builds the set alone."""
    _, _, slips = S8.run([(name, sd)], pools, slate, G, [d], keep=True)
    by = {}
    for g, dd, nm, app, legs, net in slips:
        by.setdefault(g, []).append(legs)
    return by


def eligible(bank, rest, gone, crit, pool, score, floor=None):
    out = []
    for c in bank:
        if c.nk == gone.nk or any(c.nk == x.nk or c.team == x.team for x in rest):
            continue
        if crit != "same_game_ok" and any(c.game == x.game for x in rest):
            continue
        if crit == "same_stat" and c.prop != gone.prop:
            continue
        if crit == "same_side" and c.side != gone.side:
            continue
        if crit == "other_game_than_gone" and c.game == gone.game:
            continue
        if floor is not None:
            s = sc(score, pool, c)
            if s is None or s < floor:
                continue
        out.append(c)
        if len(out) == 30:
            break
    return out


def band_of(k):
    return "1" if k == 1 else "2" if k == 2 else "3" if k == 3 else "4-5" if k <= 5 else "6-10" if k <= 10 else "11-20" if k <= 20 else "21-30"


def stress(pools, slate, score):
    D = S8.sets()
    days = S7.season_days(slate)
    for name in SETS:
        sd = D[name]; app = sd.app; pool = sd.pool
        A, B, P = Acc(), Acc(), {}
        nslip = 0
        for d in days:
            if d not in pools.get(pool, {}):
                continue
            built = day_build(name, sd, pools, slate, d)
            if not built:
                continue
            ranked = pools[pool][d]
            pers = period_keys(d)
            rng = np.random.default_rng([99, int(d.replace("-", ""))])
            for g, slips in built.items():
                used = {l.nk for s in slips for l in s}
                unused = [l for l in ranked if l.nk not in used]
                for legs in slips:
                    nslip += 1
                    v0 = settle(app, sd.structure, legs, d)
                    for per in pers:
                        A.add((name, per, "original", "-", "-"), d, v0 - 1, 1)
                    for i, gone in enumerate(legs):
                        rest = [x for j, x in enumerate(legs) if j != i]
                        for per in pers:
                            A.add((name, per, "drop", "-", "-"), d, 0.0, 0.0)
                        if len(rest) >= 2:
                            alts = [("shrink_" + sd.structure, sd.structure)]
                            if app == "prizepicks" and len(rest) == 3:
                                alts = [("shrink_flex", "flex"), ("shrink_power", "power")]
                            if app == "prizepicks" and len(rest) == 2:
                                alts = [("shrink_power", "power")]
                            if app == "underdog" and len(rest) == 2:
                                alts = [("shrink_standard", "standard")]
                            for lab, st in alts:
                                v = settle(app, st, rest, d)
                                for per in pers:
                                    A.add((name, per, lab, "-", "-"), d, v - 1, 1)
                        crits = [("base", None, unused), ("same_game_ok", None, unused), ("same_stat", None, unused), ("same_side", None, unused),
                                 ("other_game_than_gone", None, unused), ("reuse_ok", None, ranked)]
                        crits += [("floor_%g" % f, f, unused) for f in FLOORS.get(pool, [])]
                        rnd = [unused[j] for j in rng.permutation(len(unused))]
                        crits.append(("random", None, rnd))
                        for crit, floor, bank in crits:
                            cands = eligible(bank, rest, gone, crit, pool, score, floor)
                            for k, c in enumerate(cands, 1):
                                try:
                                    v = settle(app, sd.structure, rest[:i] + [c] + rest[i:], d)
                                except Exception as ex:      # e.g. a same-game pair the app's pricing does not cover
                                    if type(ex).__name__ != "NotAllowed":
                                        raise
                                    continue
                                bd = band_of(k)
                                for per in pers:
                                    A.add((name, per, "sub", crit, bd), d, v - 1, 1)
                                if crit == "base":
                                    for per in pers:
                                        B.add((name, per, k), d, v - 1, 1)
                            for k in (1, 2, 3, 5, 10, 20, 30):     # availability of at least k candidates
                                x = P.setdefault((crit, k), [0, 0]); x[0] += len(cands) >= k; x[1] += 1
                    # two legs gone at once
                    n = len(legs)
                    small = "standard" if app == "underdog" else "power" if app == "prizepicks" else sd.structure
                    for i, j in [(a, b) for a in range(n) for b in range(a + 1, n)]:
                        rest = [x for t, x in enumerate(legs) if t not in (i, j)]
                        for per in pers:
                            A.add((name, per, "2gone_drop", "-", "-"), d, 0.0, 0.0)
                        if len(rest) >= 2:
                            v = settle(app, small, rest, d)
                            for per in pers:
                                A.add((name, per, "2gone_shrink", "-", "-"), d, v - 1, 1)
                        cur = list(rest); picked = []
                        for gone in (legs[i], legs[j]):
                            c = eligible([u for u in unused if u not in picked], cur, gone, "base", pool, score)
                            if c:
                                picked.append(c[0]); cur.append(c[0])
                        if len(cur) == n:
                            v = settle(app, sd.structure, cur, d)
                            for per in pers:
                                A.add((name, per, "2gone_sub_both", "base", "1"), d, v - 1, 1)
                        if picked and len(rest) >= 1:
                            one = rest + picked[:1]
                            if 2 <= len(one) < n:
                                v = settle(app, small, one, d)
                                for per in pers:
                                    A.add((name, per, "2gone_sub1_shrink", "base", "1"), d, v - 1, 1)
        A.rows("stress", ["set", "period", "plan", "crit", "band"])
        B.rows("depth", ["set", "period", "k"])
        for (crit, k), v in P.items():
            emit("avail", set=name, crit=crit, k=k, share=v[0] / v[1])
        log("stress", name, "slips", nslip)
        flush_out()


# ------------------------------------------------------------------ board history
def months():
    return [("2026-10-01", "2026-11-01"), ("2026-11-01", "2026-12-01"), ("2026-12-01", "2026-12-23")]


def load_board(a, b):
    """(app,date,label,nk,market) -> {(side,line): (mult, price)}; plus players seen (app,date,label)->{nk: (snapshot_ts, commence)}."""
    B, seen = {}, {}
    for app, d, lab, mk, pl, side, line, mult, price, ts, ct in q(f"""SELECT bookmaker,game_date::text,snapshot_label,market_key,player,side,line::float8,
            multiplier::float8,price,snapshot_ts,commence_time FROM nba_market.board_snapshots WHERE game_date>='{a}' AND game_date<'{b}'
            AND bookmaker IN ('underdog','prizepicks','sleeper','fliff') AND snapshot_label IN ('window','close')"""):
        if line is None:
            continue
        if ct is not None and ts is not None and ts >= ct:
            continue
        for nk in nkeys(pl):
            B.setdefault((app, d, lab, nk, mk), {})[(side[:1].upper(), round(line, 2))] = (mult, price)
            seen.setdefault((app, d, lab), {})[nk] = (ts, ct)
    return B, seen


def load_udflags(a, b):
    F = {}
    for d, lab, mk, pl, line, pm, hide in q(f"""SELECT game_date::text,snapshot_label,market_key,player,line::float8,prediction_market,hide
            FROM nba_market.ud_line_flags WHERE game_date>='{a}' AND game_date<'{b}' AND snapshot_label IN ('window','close')"""):
        if line is None:
            continue
        for nk in nkeys(pl):
            F[(d, lab, nk, mk, round(line, 2))] = (bool(pm), bool(hide))
    return F


def pp_files():
    out = {}
    for (f,) in q("""SELECT DISTINCT run_file FROM nba_market.pp_board_row WHERE run_file>='pp_payout_map_20261019'"""):
        m = re.search(r"(\d{8}T\d{6})Z", f)
        if m:
            out[f] = datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
    return out


def pp_rows(files, players):
    """rows of the given run files -> (file,nk,prop) -> [(line, odds)]; and the (file,nk) pairs present at all."""
    R, seen = {}, set()
    fl = "','".join(files)
    for f, pl, stat, line, odds in q(f"""SELECT run_file,player,stat,line::float8,odds FROM nba_market.pp_board_row
            WHERE run_file IN ('{fl}') AND league=7"""):
        prop = PPREV.get(stat)
        for nk in nkeys(pl):
            if nk in players:
                seen.add((f, nk))
                if prop and line is not None:
                    R.setdefault((f, nk, prop), []).append((round(line, 2), odds))
    return R, seen


def ranked_legs(pools):
    """legs that are elected (top N of a set) or in the bank (next 20)."""
    D = S8.sets(); out = {}
    for name in SETS:
        sd = D[name]
        top = 10
        for d, legs in pools.get(sd.pool, {}).items():
            if d < "2026-10-01":
                continue
            for r, l in enumerate(legs[:top + 20]):
                k = (sd.app, d, l.nk, l.prop, l.line, l.side)
                grp = "elected" if r < top else "bank"
                if k not in out or grp == "elected":
                    out[k] = (grp, l)
    return out


def xlegs(a, b):
    X = {}
    for app, d, nk, prop, line, side, mult, ts, ct, stat, lt, alt, sp, ss, void in q(f"""SELECT app,game_date::text,name_key,prop,line::float8,side,
            mult::float8,snapshot_ts,commence_time,stat_actual::float8,line_type,is_alt,special,side_status,void FROM nba_research.x2_legs
            WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('underdog','prizepicks','sleeper','fliff')"""):
        X[(app, d, nk, prop, round(line, 2), side)] = dict(m=mult, ts=ts, ct=ct, stat=stat, lt=lt, alt=alt, sp=sp, ss=ss, void=void)
    return X


def mins(a, b):
    return (b - a).total_seconds() / 60 if a and b else None


def won(stat, line, side):
    if stat is None or abs(stat - line) < 1e-9:
        return None
    return 1.0 if (stat > line) == (side == "O") else 0.0


def rates_and_drift(pools):
    RL = ranked_legs(pools)
    files = pp_files()
    C, GAP, D = {}, {}, {}

    def cnt(app, grp, ev):
        C[(app, grp, ev)] = C.get((app, grp, ev), 0) + 1

    def drift(app, scope, side, kind, won_old, won_new, m_old, m_new, d):
        x = D.setdefault((app, scope, side, kind), {})
        y = x.setdefault(d, [0, 0.0, 0.0, 0.0, 0.0])
        c = BE[app]
        y[0] += 1; y[1] += won_old; y[2] += won_new
        y[3] += (won_old * (m_old or 1) / c - 1); y[4] += (won_new * (m_new or m_old or 1) / c - 1)

    for a, b in months():
        X = xlegs(a, b)
        B, seen = load_board(a, b)
        F = load_udflags(a, b)
        keys = [k for k, x in X.items() if x["lt"] in ("regular", "standard", "lower_payout", "higher_payout", None) and not x["alt"]
                and (x["sp"] in (0, 3, None)) and (x["ss"] in (1, None))]
        ranked = {k: v for k, v in RL.items() if a <= k[1] < b}
        for k in set(keys) | set(ranked):
            app, d, nk, prop, line, side = k
            x = X.get(k)
            r = ranked.get(k)
            grp = r[0] if r else "other"
            if x is None:
                if r:
                    cnt(app, grp, "no_x2_row")
                continue
            cs = seen.get((app, d, "close"), {})
            alias = next((n for n in nkeys(nk) if n in cs), None)
            if r:
                cnt(app, grp, "total")
                ct = x["ct"].astimezone(timezone.utc) if x["ct"] else None
                if ct and ct.strftime("%Y-%m-%d") == d and ct.strftime("%H%M") < "2130":
                    cnt(app, grp, "tip_before_2130utc")
                if x["void"]:
                    cnt(app, grp, "void_dnp_at_settle")
                ws = seen.get((app, d, "window"), {})
                if nk in ws and (side, line) in B.get((app, d, "window", nk, mkey(prop)), {}):
                    cnt(app, grp, "check:matched_on_window_board")
            if not cs:
                if r:
                    cnt(app, grp, "no_close_capture_that_day")
                continue
            now = B.get((app, d, "close", alias, mkey(prop)), {}) if alias else {}
            if alias is None:
                if r:
                    cnt(app, grp, "player_absent_from_close(pulled_or_game_started)")
                    if x["void"]:
                        cnt(app, grp, "player_absent_and_dnp")
                continue
            if r:
                gap = mins(x["ts"], cs[alias][0]); mtt = mins(cs[alias][0], cs[alias][1])
                if gap is not None:
                    GAP.setdefault((app, "gap_window_to_close_min"), []).append(gap)
                if mtt is not None:
                    GAP.setdefault((app, "close_min_to_tip"), []).append(mtt)
            if app == "underdog" and r:
                fw = F.get((d, "window", nk, mkey(prop), line)); fc = F.get((d, "close", alias, mkey(prop), line))
                if fc:
                    cnt(app, grp, "flags_checked")
                    if fc[0] and not (fw and fw[0]):
                        cnt(app, grp, "turned_prediction_market")
                    if fc[1] and not (fw and fw[1]):
                        cnt(app, grp, "turned_hidden_flag")
            same = now.get((side, line))
            old = won(x["stat"], line, side)
            priced = app in ("underdog", "sleeper")
            if same is not None:
                m_new = same[0]; m_old = x["m"]
                rel = (m_new / m_old - 1) if (priced and m_new and m_old) else 0.0
                kind = ("same" if abs(rel) <= .005 else ("mult_down" if rel < 0 else "mult_up") + ("_<4" if abs(rel) <= .04 else "_4-10" if abs(rel) <= .10 else "_>10"))
                if r:
                    cnt(app, grp, "same_line:" + kind)
                if old is not None:
                    drift(app, "main", side, kind, old, old, m_old, (m_new if priced else m_old), d)
                    if r:
                        drift(app, "ranked", side, kind, old, old, m_old, (m_new if priced else m_old), d)
                continue
            alts = [(abs(ln - line), ln, v) for (s, ln), v in now.items() if s == side]
            if not alts:
                if r:
                    cnt(app, grp, "market_or_side_gone")
                    if x["void"]:
                        cnt(app, grp, "gone_and_dnp")
                continue
            _, ln, v = min(alts, key=lambda z: (z[0], z[1]))
            better = (ln > line) == (side == "U")
            step = abs(ln - line)
            kind = ("line_better_" if better else "line_worse_") + ("<=0.5" if step <= .5 else "<=1" if step <= 1 else ">1")
            if r:
                cnt(app, grp, "line_moved:" + kind)
            new = won(x["stat"], ln, side)
            if old is not None and new is not None:
                m_new = v[0] if priced and v[0] else x["m"]
                drift(app, "main", side, kind, old, new, x["m"], m_new, d)
                if r:
                    drift(app, "ranked", side, kind, old, new, x["m"], m_new, d)
        # ---------- PrizePicks intraday odds type (standard / demon / goblin)
        byd = {}
        for k, (grp, l) in ranked.items():
            if k[0] == "prizepicks" and k in X:
                byd.setdefault(k[1], []).append((k, grp))
        for d, items in byd.items():
            ts = X[items[0][0]]["ts"]
            later = sorted((t, f) for f, t in files.items() if 0 < (t - ts).total_seconds() < 6 * 3600)
            if not later:
                for k, grp in items:
                    cnt("prizepicks", grp, "intraday:no_later_file")
                continue
            players = {k[2] for k, _ in items}
            R, sn = pp_rows([f for _, f in later], players)
            for k, grp in items:
                _, _, nk, prop, line, side = k
                x = X[k]
                use = [(t, f) for t, f in later if (x["ct"] is None or t < x["ct"]) and (f, nk) in sn]
                if not use:
                    cnt("prizepicks", grp, "intraday:no_pretip_later_row")
                    continue
                t, f = use[-1]
                rows = R.get((f, nk, prop), [])
                at = {o for ln, o in rows if ln == line}
                cnt("prizepicks", grp, "intraday:checked")
                GAP.setdefault(("prizepicks", "intraday_gap_min"), []).append((t - ts).total_seconds() / 60)
                if "standard" in at:
                    cnt("prizepicks", grp, "intraday:still_standard")
                elif "demon" in at:
                    cnt("prizepicks", grp, "intraday:now_demon_same_line")
                elif "goblin" in at:
                    cnt("prizepicks", grp, "intraday:now_goblin_same_line")
                else:
                    std = [ln for ln, o in rows if o == "standard"]
                    if std:
                        ln = min(std, key=lambda z: abs(z - line))
                        cnt("prizepicks", grp, "intraday:standard_moved_" + ("better" if (ln > line) == (side == "U") else "worse"))
                    else:
                        cnt("prizepicks", grp, "intraday:prop_gone_or_no_standard")
        log("month", a, "board keys", len(B))
    for (app, grp, ev), n in sorted(C.items()):
        emit("event", app=app, group=grp, event=ev, n=n)
    for (app, what), v in GAP.items():
        v = np.array(v)
        emit("gap", app=app, what=what, n=len(v), p10=float(np.quantile(v, .1)), med=float(np.median(v)), p90=float(np.quantile(v, .9)))
    rng = np.random.default_rng(4)
    for (app, scope, side, kind), days in D.items():
        v = np.array(list(days.values()), float)
        n = v[:, 0].sum()
        ix = rng.integers(0, len(v), (2000, len(v)))
        bs = v[ix, 4].sum(1) / v[ix, 0].sum(1)
        emit("drift", app=app, scope=scope, side=side, kind=kind, n=int(n), days=len(v), hit_old=float(v[:, 1].sum() / n), hit_new=float(v[:, 2].sum() / n),
             idx_old=float(v[:, 3].sum() / n), idx_keep=float(v[:, 4].sum() / n), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)))
    flush_out()


def main():
    global CONN
    import psycopg
    CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    CONN.execute("SET statement_timeout = '900s'")
    CONN.execute("SET max_parallel_workers_per_gather = 0")
    pools, slate, score = load_all()
    log("loaded", {k: len(v) for k, v in pools.items()})
    if "rates" in PARTS:
        rates_and_drift(pools)
    if "stress" in PARTS:
        stress(pools, slate, score)
    emit("meta", G=G, parts=PARTS, secs=time.time() - T0)
    flush_out()
    log("DONE")


if __name__ == "__main__":
    main()
