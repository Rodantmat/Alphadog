#!/usr/bin/env python3
"""X2 BETRTAB8: which Betr payout table, and Betr re-priced. Research only, NBA, reads the DB, writes nothing to it.
Payout functions: A = standard table for every slip; B = standard unless every live leg is LESS, then the lower table
(server quotes of 2026-10-19 / 10-27 UTC). Settlement = research_x2_settle.settle_slip (imported). Risk rows =
research_x2_slate7.summarize. Run: nba-research-run.yml script=research_x2_betrtab8.py (env G=50 default).
Local replay: DATA_DIR = folder of <key>.txt extracts (one line per concat_ws row)."""
import hashlib, os, sys, time
from functools import lru_cache
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_settle as SE    # noqa: E402
import research_x2_slate7 as S7    # noqa: E402

T0 = time.time(); END = "2026-12-22"; G = int(os.environ.get("G", "50")); NULLS = int(os.environ.get("NULLS", "200"))
R = "nba_research."
S7.PER = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
          ("26a", "2026-07-01", "2026-11-08"), ("26b", "2026-11-09", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")]


def betr_sql(a, b):
    """Betr regular legs, both sides, candidate sets per day: baseline top 25, f2.1 top 25, market top 12, 25 hashed."""
    # UNION ALL + GROUP BY instead of joins: the planner picks nested loops for the four-way join and it does not finish
    return f"""WITH u AS (
 SELECT game_date d, name_key nk, prop, line::real line, side::text side, coalesce(team,'') tm, coalesce(game_id,'') gm, NULL::text st,
 p_mkt::real pm, NULL::real pw, NULL::int br, 1 isl FROM {R}x2_legs WHERE app='betr' AND game_date BETWEEN '{a}' AND '{b}'
 AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND line>0 AND prediction_market IS NOT TRUE
 AND coalesce(special,0)=0 AND (game_date<'2026-10-01' OR side_status=1)
 UNION ALL SELECT game_date, name_key, prop, line::real, side::text, NULL, NULL, status::text, NULL, NULL, NULL, 0
 FROM {R}x2_settle_legs WHERE app='betr' AND game_date BETWEEN '{a}' AND '{b}'
 UNION ALL SELECT s.game_date, n.name_key, p.prop, s.line::real, s.side::text, NULL, NULL, NULL, NULL, s.p_win::real, NULL, 0
 FROM {R}x2_final2_scores s JOIN {R}x2_final2_names n USING (nk_id) JOIN {R}x2_final2_props p USING (prop_id)
 WHERE s.app=3 AND s.game_date BETWEEN '{a}' AND '{b}'
 UNION ALL SELECT d, nk, prop, line::real, side::text, NULL, NULL, NULL, NULL, NULL, rank, 0 FROM {R}x2_port2_legs
 WHERE app='betr' AND d BETWEEN '{a}' AND '{b}'),
 b AS (SELECT d, nk, prop, line, side, max(tm) tm, max(gm) gm, max(st) status, max(pm) p_mkt, max(pw) pw, min(br) br
 FROM u GROUP BY 1,2,3,4,5 HAVING max(isl)=1 AND max(st) IS NOT NULL),
 j AS (SELECT b.*,
 row_number() OVER (PARTITION BY d,side ORDER BY pw DESC NULLS LAST, nk, prop, line) fr,
 row_number() OVER (PARTITION BY d,side ORDER BY p_mkt DESC NULLS LAST, nk, prop, line) mr,
 row_number() OVER (PARTITION BY d,side ORDER BY md5(d::text||nk||prop||side||line::text||'bt8')) rr FROM b)
 SELECT d::text||'#'||string_agg(concat_ws('|',side,coalesce(br::text,''),fr,mr,rr,nk,prop,line,tm,gm,status,
 coalesce(round(pw::numeric,4)::text,''),coalesce(round(p_mkt::numeric,3)::text,'')),';' ORDER BY side,fr) r
 FROM j WHERE br<=25 OR (fr<=25 AND pw IS NOT NULL) OR (mr<=12 AND p_mkt IS NOT NULL) OR rr<=25 GROUP BY d ORDER BY d"""

def der_sql(app, a, b):
    """derived Betr-like legs: PrizePicks / Underdog baseline-ranked lines, settled under their own app's grading."""
    return f"""SELECT d::text||'#'||string_agg(concat_ws('|',side,rank,nk,prop,line,coalesce(team,''),coalesce(game,''),coalesce(status,'')),';' ORDER BY side,rank)
 FROM {R}x2_port2_legs WHERE app='{app}' AND rank<=20 AND d BETWEEN '{a}' AND '{b}' AND line>0 GROUP BY d ORDER BY d"""


def der_over_sql(app, code, a, b):
    """top 8 regular MORE legs by f2.1 p_win for PrizePicks / Underdog (x2_port2_legs stores LESS only there)."""
    return f"""WITH u AS (
 SELECT game_date d, name_key nk, prop, line::real line, coalesce(team,'') tm, coalesce(game_id,'') gm, NULL::text st, NULL::real pw, 1 isl
 FROM {R}x2_legs WHERE app='{app}' AND side='O' AND game_date BETWEEN '{a}' AND '{b}' AND line_type='regular' AND is_alt IS NOT TRUE
 AND playable IS NOT FALSE AND line>0 AND prediction_market IS NOT TRUE AND coalesce(special,0)=0
 UNION ALL SELECT game_date, name_key, prop, line::real, NULL, NULL, status::text, NULL, 0 FROM {R}x2_settle_legs
 WHERE app='{app}' AND side='O' AND game_date BETWEEN '{a}' AND '{b}'
 UNION ALL SELECT s.game_date, n.name_key, p.prop, s.line::real, NULL, NULL, NULL, s.p_win::real, 0 FROM {R}x2_final2_scores s
 JOIN {R}x2_final2_names n USING (nk_id) JOIN {R}x2_final2_props p USING (prop_id) WHERE s.app={code} AND s.side='O'
 AND s.game_date BETWEEN '{a}' AND '{b}'),
 b AS (SELECT d, nk, prop, line, max(tm) tm, max(gm) gm, max(st) status, max(pw) pw FROM u GROUP BY 1,2,3,4
 HAVING max(isl)=1 AND max(st) IS NOT NULL AND max(pw) IS NOT NULL),
 j AS (SELECT b.*, row_number() OVER (PARTITION BY d ORDER BY pw DESC, nk, prop, line) fr FROM b)
 SELECT d::text||'~'||string_agg(concat_ws('|',fr,nk,prop,line,tm,gm,status,round(pw::numeric,4)),';' ORDER BY fr)
 FROM j WHERE fr<=8 GROUP BY d ORDER BY d"""


QUERIES = {"betr1": betr_sql("2025-10-01", "2026-02-15"), "betr2": betr_sql("2026-02-16", "2026-06-30"),
           "betr3": betr_sql("2026-10-01", END),
           "pp1": der_sql("prizepicks", "2024-10-01", "2025-06-30"), "pp2": der_sql("prizepicks", "2025-10-01", "2026-06-30"),
           "pp3": der_sql("prizepicks", "2026-10-01", END),
           "ud1": der_sql("underdog", "2024-10-01", "2025-06-30"), "ud2": der_sql("underdog", "2025-10-01", "2026-06-30"),
           "ud3": der_sql("underdog", "2026-10-01", END),
           "ppo1": der_over_sql("prizepicks", 0, "2024-10-01", "2025-06-30"), "udo1": der_over_sql("underdog", 1, "2024-10-01", "2025-06-30"),
           "slate": f"""SELECT game_date::text||'#'||count(DISTINCT game_id) FROM {R}x2_legs WHERE app IN ('underdog','prizepicks')
 AND game_date<='{END}' GROUP BY game_date""",
           "quotes": """SELECT concat_ws('|', (quoted_at AT TIME ZONE 'UTC')::date, game_mode, n_picks,
 (SELECT count(*) FROM jsonb_array_elements(picks) p WHERE p->>'outcome'='LESS'),
 coalesce(perfect_regular::text,''), coalesce(dynamic_multipliers::text,''), count(*)) FROM nba_market.betr_quote
 WHERE status='SUCCESS' AND game_mode IN ('PERFECT','DYNAMIC')
 AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(picks) p WHERE coalesce(p->>'tier','REGULAR')<>'REGULAR')
 GROUP BY (quoted_at AT TIME ZONE 'UTC')::date, game_mode, n_picks,
 (SELECT count(*) FROM jsonb_array_elements(picks) p WHERE p->>'outcome'='LESS'), perfect_regular, dynamic_multipliers ORDER BY 1"""}

def extract(key, conn):
    d = os.environ.get("DATA_DIR")
    if d:
        return [x for x in open(os.path.join(d, key + ".txt")).read().split("\n") if x]
    with conn.cursor() as cur:
        cur.execute(QUERIES[key]); return [r[0] for r in cur.fetchall()]


class Leg:
    __slots__ = ("d", "nk", "prop", "line", "side", "team", "game", "st", "br", "fr", "mr", "rr", "pw", "pm", "key")

    def __init__(s, d, nk, prop, line, side, team, game, st, br=999, fr=999, mr=999, rr=999, pw=None, pm=None):
        s.d, s.nk, s.prop, s.line, s.side, s.st = d, nk, prop, float(line), side, st
        s.team = team or "solo~" + nk
        s.game = S7.gid(game) or "solo~" + s.team
        s.br, s.fr, s.mr, s.rr, s.pw, s.pm = br, fr, mr, rr, pw, pm
        s.key = (nk, prop, s.line, side)


def one_per_player(legs, keyf):
    seen, out = set(), []
    for l in sorted(legs, key=lambda l: (keyf(l), l.nk, l.prop, l.line)):
        if l.nk not in seen:
            seen.add(l.nk); out.append(l)
    return out


def load():
    conn = None
    if not os.environ.get("DATA_DIR"):
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        conn.execute("SET statement_timeout = '900s'")
    E = {}
    for k in QUERIES:
        E[k] = extract(k, conn); print(f"[{time.time()-T0:5.0f}s] {k} {len(E[k])} rows", flush=True)
    slate = {r.split("#")[0]: int(r.split("#")[1]) for r in E["slate"]}
    B = {}       # d -> side -> legs
    for row in E["betr1"] + E["betr2"] + E["betr3"]:
        d, body = row.split("#", 1)
        for t in body.split(";"):
            side, br, fr, mr, rr, nk, prop, line, tm, gm, st, pw, pm = t.split("|")
            L = Leg(d, nk, prop, line, side, tm, gm, st, int(br or 999), int(fr) if pw else 999, int(mr) if pm else 999, int(rr),
                    float(pw) if pw else None, float(pm) if pm else None)
            B.setdefault(d, {"U": [], "O": []})[side].append(L)
    DER = {}
    for app, keys in (("pp", ("pp1", "pp2", "pp3")), ("ud", ("ud1", "ud2", "ud3"))):
        for row in E[keys[0]] + E[keys[1]] + E[keys[2]]:
            d, body = row.split("#", 1)
            for t in body.split(";"):
                side, rk, nk, prop, line, tm, gm, st = t.split("|")
                if st:
                    DER.setdefault(app, {}).setdefault(d, {"U": [], "O": []})[side].append(Leg(d, nk, prop, line, side, tm, gm, st, br=int(rk)))
    for app, key in (("pp", "ppo1"), ("ud", "udo1")):
        for row in E[key]:
            d, body = row.split("~", 1)
            if d in DER.get(app, {}):
                for t in body.split(";"):
                    fr, nk, prop, line, tm, gm, st, pw = t.split("|")
                    DER[app][d]["O"].append(Leg(d, nk, prop, line, "O", tm, gm, st, fr=int(fr), pw=float(pw)))
    return B, DER, slate, E["quotes"]


# ------------------------------------------------------------------ pools
def less_pool(legs, rank):
    if rank == "base":
        return one_per_player([l for l in legs if l.br < 999], lambda l: l.br)
    if rank == "f21":
        return one_per_player([l for l in legs if l.fr < 999], lambda l: l.fr)
    return one_per_player([l for l in legs if l.rr <= 25], lambda l: l.rr)          # random control


RULES = ["base1", "f21_1", "mkt1", "base5rnd", "f21_5rnd", "agree"]


def more_order(legs, rule, rng):
    base = one_per_player([l for l in legs if l.br < 999], lambda l: l.br)
    f21 = one_per_player([l for l in legs if l.fr < 999], lambda l: l.fr)
    if rule == "base1":
        return base
    if rule == "f21_1":
        return f21
    if rule == "mkt1":
        return one_per_player([l for l in legs if l.mr < 999], lambda l: l.mr)
    if rule in ("base5rnd", "f21_5rnd"):
        src = base if rule == "base5rnd" else f21
        return [src[:5][i] for i in rng.permutation(len(src[:5]))] + src[5:]
    if rule == "agree":                                  # baseline top 10 re-ordered by f2.1
        return sorted(base[:10], key=lambda l: (-(l.pw or 0), l.nk)) + base[10:]
    pool = [l for l in legs if l.rr <= 25]              # random MORE from the whole board
    pool = one_per_player(pool, lambda l: l.rr)
    return [pool[i] for i in rng.permutation(len(pool))]


# ------------------------------------------------------------------ builder
def build(lp, mp, k, rng, games, mode):
    """all-LESS = research_x2_slate7.build_app on the LESS top 10 (the election builder: one slip per player, different games and
    teams, game cap 34% of the day's slips when 3+ games, ranks 11-20 only when the cap blocks).
    'mix': the same number of slips, k-1 LESS + 1 MORE, LESS taken from the top (k-1)*slips.
    'mixwide': floor(10/(k-1)) slips, all top-10 LESS used, 1 MORE each."""
    if not lp:
        return []
    if mode == "allless":
        sd = S7.SetDef("x", 10, k, "flex", "betr")
        return [x[1] for x in S7.build_app("betr", [("x", sd)], "d", games, {"x": {"d": lp}}, rng, {}, .34, 2)]
    core = lp[:10]; nl = k - 1
    target = len(core) // nl if mode == "mixwide" else len(core) // k
    if not target:
        return []
    cap = max(1, int(.34 * target)) if games >= 3 else 10 ** 9
    take = core if mode == "mixwide" else core[:nl * target]
    base_order = [take[i] for i in rng.permutation(len(take))]
    base_order += [l for l in core if l not in take]          # spares inside the top 10, in rank order
    res = lp[10:20]
    while True:
        used, gn, out = set(), {}, []

        def ok(c, slip):
            if c.nk in used or any(c.nk == x.nk or c.team == x.team or c.game == x.game for x in slip):
                return False
            return gn.get(c.game, 0) < cap

        for a in base_order:
            if len(out) >= target:
                break
            if not ok(a, []):
                continue
            slip = [a]
            capped = any(gn.get(c.game, 0) >= cap and c.nk not in used for c in core)
            for c in base_order + (res if capped else []):
                if len(slip) == nl:
                    break
                if ok(c, slip):
                    slip.append(c)
            if len(slip) < nl:
                continue
            for m in mp:
                if ok(m, slip):
                    slip.append(m); break
            if len(slip) < k:
                continue
            out.append(slip)
            for x in slip:
                used.add(x.nk); gn[x.game] = gn.get(x.game, 0) + 1
        if not out or cap == 10 ** 9 or max(1, int(.34 * len(out))) >= cap:
            return out
        cap = max(1, int(.34 * len(out)))


@lru_cache(maxsize=None)
def settle_c(structure, sig):
    legs = [dict(status={"N": "V"}.get(st, st), team=t, game_id=g, side=side, player=i, line_type="standard")
            for i, (st, t, g, side) in enumerate(sig)]
    return float(SE.settle_slip("betr", structure, legs, mode="conservative"))


def pay(structure, slip, table):
    tm, gm = {}, {}
    sig = tuple((l.st, tm.setdefault(l.team, "t%d" % len(tm)), gm.setdefault(l.game, "g%d" % len(gm)),
                 "less" if (table == "B" and l.side == "U") else "more") for l in slip)
    return settle_c(structure, sig)


STRUCTS = [(s, k) for s in ("perfect", "flex") for k in (2, 3, 4, 5, 6)]
NAME = {"perfect": "P", "flex": "F"}


def run(days, pools, slate, lrank, rule, mode, structure, k, tables, g_n, keep=None):
    """-> {table: dict(S,N,C,W)} of shape (draws, days); stake $2."""
    nd = len(days)
    Z = {t: {z: np.zeros((g_n, nd)) for z in "SNCW"} for t in tables}
    for j, d in enumerate(days):
        legsU, legsO = pools[d]["U"], pools[d]["O"]
        lp = less_pool(legsU, lrank)
        for g in range(g_n):
            rng = np.random.default_rng([8, g, k, int(d.replace("-", ""))])
            mp = [] if mode == "allless" else more_order(legsO, rule, rng)
            for slip in build(lp, mp, k, rng, slate.get(d, 0), mode):
                for t in tables:
                    v = pay(structure, slip, t)
                    z = Z[t]
                    z["S"][g, j] += 2; z["N"][g, j] += 2 * (v - 1); z["C"][g, j] += 1; z["W"][g, j] += v > 1 + 1e-9
                if keep is not None and g == 0:
                    keep.append((d, slip))
    return Z


def table_rows(label, days, slate, z, onlyper=None):
    days = np.array(days); onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    out = {}
    for per, a, b in S7.PER:
        m = (days >= a) & (days <= b)
        if (onlyper and per not in onlyper) or not m.any() or not (z["S"][:, m] > 0).any():
            continue
        r = S7.summarize(days[m], onegame[m], *(z[x][:, m] for x in "SNCW"))
        if r:
            out[per] = r
            print(f"ROW|{label}|{per}|d={r['days']}|spd={r['spd']:.2f}|roi={100*r['roi']:.1f}|lo={100*r['lo']:.0f}|hi={100*r['hi']:.0f}"
                  f"|pnl={r['profit']:.0f}|dd={r['mdd']:.0f}|dd95={r['boot_dd95']:.0f}|run={r['l1']:.0f}/{r['l2']:.0f}"
                  f"|lose={100*r['lose_day']:.0f}|dr={r['drought']:.0f}/{r['drought_all']:.0f}|bank={r['bank']:.0f}", flush=True)
    return out


def roi(z, days, a, b):
    days = np.array(days); m = (days >= a) & (days <= b)
    s = z["S"][:, m].sum(1)
    return np.where(s > 0, z["N"][:, m].sum(1) / np.maximum(s, 1e-9), np.nan)


def main():
    B, DER, slate, quotes = load()
    print("QUOTE|date|mode|n|less|perfect|dynamic|rows")
    for q in quotes:
        print("QUOTE|" + q)
    days = sorted(d for d in B if B[d]["U"] and d <= END)
    print("DAYS", len(days), days[0], days[-1])
    spot, Zmix = [], {}
    for lrank in ("base", "f21"):
        for st, k in STRUCTS:
            z = run(days, B, slate, lrank, None, "allless", st, k, ("A", "B"), G, keep=spot if (lrank, st, k) == ("base", "flex", 4) else None)
            for t in ("A", "B"):
                table_rows(f"betr|{lrank}|allless|{NAME[st]}{k}|{t}", days, slate, z[t])
            for per, a, b in (("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
                m = (np.array(days) >= a) & (np.array(days) <= b)
                S_, N_ = z["A"]["S"][:, m].sum(), z["A"]["N"][:, m].sum()
                top = (SE.PR.BT_PERFECT[k] if st == "perfect" else SE.PR.BT_DYN[k][k])
                print(f"NEED|{lrank}|{NAME[st]}{k}|{per}|uniform multiplier factor to break even={S_/(S_+N_):.3f}|top screen multiplier needed={top*S_/(S_+N_):.2f}|standard={top}")
            for rule in RULES:
                zm = run(days, B, slate, lrank, rule, "mix", st, k, ("B",), G if rule.endswith("rnd") else max(10, G // 2))["B"]
                Zmix[(lrank, rule, st, k)] = zm
                table_rows(f"betr|{lrank}|mix:{rule}|{NAME[st]}{k}|B", days, slate, zm)
        print(f"[{time.time()-T0:5.0f}s] {lrank} done", flush=True)
    # random controls, same structures
    for st, k in STRUCTS:
        z = run(days, B, slate, "rnd", None, "allless", st, k, ("A", "B"), G)
        for t in ("A", "B"):
            table_rows(f"betr|CTLrandomLESS|allless|{NAME[st]}{k}|{t}", days, slate, z[t], ("25-26", "26-27", "pooled"))
    # MORE rule chosen on 2025-26 only (mean ROI over the ten structures), then read on 2026-27
    nullsum = {}
    for lrank in ("base", "f21"):
        sc = {r: np.nanmean([np.nanmean(roi(Zmix[(lrank, r, st, k)], days, "2025-07-01", "2026-06-30")) for st, k in STRUCTS]) for r in RULES}
        best = max(sc, key=sc.get)
        print(f"CHOICE|{lrank}|" + "|".join(f"{r}={100*v:.1f}" for r, v in sc.items()) + f"|chosen={best}")
        print(f"CHOICE26|{lrank}|" + "|".join(f"{r}={100*np.nanmean([np.nanmean(roi(Zmix[(lrank, r, st, k)], days, '2026-07-01', '2027-06-30')) for st, k in STRUCTS]):.1f}" for r in RULES))
        # null: the MORE leg is a random regular MORE; NULLS portfolios; max statistic over the ten structures
        nul = np.full((NULLS, len(STRUCTS)), np.nan)
        for i, (st, k) in enumerate(STRUCTS):
            z = run(days, B, slate, lrank, "random", "mix", st, k, ("B",), NULLS)["B"]
            nul[:, i] = roi(z, days, "2026-07-01", "2027-06-30")
            table_rows(f"betr|{lrank}|mix:CTLrandomMORE|{NAME[st]}{k}|B", days, slate, {x: z[x][:G] for x in "SNCW"}, ("25-26", "26-27", "pooled"))
        obs = np.array([np.nanmean(roi(Zmix[(lrank, best, st, k)], days, "2026-07-01", "2027-06-30")) for st, k in STRUCTS])
        for i, (st, k) in enumerate(STRUCTS):
            print(f"NULL|{lrank}|{NAME[st]}{k}|obs={100*obs[i]:.1f}|rnd_mean={100*nul[:, i].mean():.1f}|rnd_q95={100*np.quantile(nul[:, i], .95):.1f}|p={np.mean(nul[:, i] >= obs[i]):.3f}")
        print(f"NULLMAX|{lrank}|obs={100*np.nanmax(obs):.1f}|p={np.mean(np.nanmax(nul, 1) >= np.nanmax(obs)):.3f}|obs_mean={100*np.nanmean(obs):.1f}|p_mean={np.mean(np.nanmean(nul, 1) >= np.nanmean(obs)):.3f}")
        # second volume variant: all ten LESS used, one MORE each
        for st, k in STRUCTS:
            zw = run(days, B, slate, lrank, best, "mixwide", st, k, ("B",), max(10, G // 2))["B"]
            table_rows(f"betr|{lrank}|mixwide:{best}|{NAME[st]}{k}|B", days, slate, zw, ("25-26", "26-27", "26a", "26b", "pooled"))
    # derived: PrizePicks / Underdog lines priced as Betr legs
    for app, P in DER.items():
        dd = sorted(d for d in P if P[d]["U"] and d <= END)
        for st, k in STRUCTS:
            z = run(dd, P, slate, "base", None, "allless", st, k, ("A", "B"), G)
            for t in ("A", "B"):
                table_rows(f"der-{app}|base|allless|{NAME[st]}{k}|{t}", dd, slate, z[t])
            d24 = [d for d in dd if d < "2025-07-01" and P[d]["O"]]
            zm = run(d24, P, slate, "base", "f21_1", "mix", st, k, ("B",), 25)["B"]
            table_rows(f"der-{app}|base|mix:f21_1|{NAME[st]}{k}|B", d24, slate, zm, ("24-25",))
    # per-leg hit rates behind it all
    for lrank in ("base", "f21"):
        for side in ("U", "O"):
            for n in (1, 5, 10):
                for per, a, b in (("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30")):
                    ls = [l for d in days if a <= d <= b for l in less_pool(B[d][side], lrank)[:n] if l.st in "WL"]
                    if ls:
                        print(f"LEG|{lrank}|{side}|top{n}|{per}|n={len(ls)}|hit={100*np.mean([l.st == 'W' for l in ls]):.2f}")
    print("SPOT base 4F all-LESS, first pairing draw")
    for d, slip in [spot[0], spot[len(spot) // 2], spot[-1]]:
        print(f"SPOT|{d}|A={pay('flex', slip, 'A')}|B={pay('flex', slip, 'B')}|" + " ; ".join(f"{l.nk} {l.prop} {l.line} {l.side} {l.st}" for l in slip))
    print(f"[{time.time()-T0:5.0f}s] done", flush=True)


if __name__ == "__main__":
    main()
