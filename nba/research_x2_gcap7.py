#!/usr/bin/env python3
"""X2 GCAP7: cross-app exposure caps for the election options of X2_SLATE7 (one game across apps). Research only, paper only, NBA.
Reuses research_x2_slate7 (extracts, pools, set definitions, settlement, metrics; imported, not edited). Writes only nba_research.x2_gcap7_out.
Run: nba-research-run.yml script=research_x2_gcap7.py. Local replay: DATA_DIR=<folder of extracts>, DUMP=<file>."""
import json, os, sys, time, hashlib
from collections import Counter, defaultdict
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as B  # noqa: E402

S, END, GP = B.S, B.END, int(os.environ.get("GP", "30"))
NPROC = int(os.environ.get("NPROC", str(os.cpu_count() or 2)))
T0 = time.time()
EXTRA_Q = {
    "env": (f"""WITH a AS (SELECT t.game_date::date d, t.game_id, sum(t.pts) pts, count(*) n, avg(ad.pace) pace FROM nba_team.team_game_log t
 LEFT JOIN nba_team.team_game_log_advanced ad ON ad.team_id=t.team_id AND ad.game_id=t.game_id WHERE t.game_date::date>='2024-10-01'
 AND t.game_date::date<='{END}' GROUP BY 1,2), ad AS (SELECT d, avg(pts) pts, avg(pace) pace, count(*) g FROM a WHERE n=2 GROUP BY 1),
 p AS (SELECT d, avg(tl) tl FROM (SELECT game_date d, game_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY total) tl FROM {S}x2_legs
 WHERE total IS NOT NULL AND game_date<='{END}' GROUP BY 1,2) z GROUP BY 1), t AS (SELECT p.d, p.tl, ad.pts, ad.pace, ad.g FROM p LEFT JOIN ad USING (d))""",
            "d,round(tl::numeric,2),coalesce(round(pts::numeric,2)::text,''),coalesce(round(pace::numeric,2)::text,''),coalesce(g::text,'')"),
    "udover": (f"""WITH t AS (SELECT l.game_date d, l.name_key nk, l.prop, l.line, round(l.mult::numeric,3) m, l.team, l.game_id, s.status FROM {S}x2_legs l
 JOIN {S}x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
 WHERE l.game_date>='2026-10-01' AND l.game_date<='{END}' AND s.game_date>='2026-10-01' AND l.app='underdog' AND s.app='underdog' AND l.side='O'
 AND l.is_alt IS NOT TRUE AND l.line_type IN ('regular','lower_payout','higher_payout') AND l.playable IS NOT FALSE
 AND l.prediction_market IS NOT TRUE AND l.side_status=1 AND l.special=0 AND l.line>0 AND s.status<>'N')""",
               "d,nk,prop,line,m,coalesce(team,''),coalesce(game_id,''),status"),
    "f21o": (f"""WITH t AS (SELECT s.game_date d, n.name_key nk, p.prop, s.line, s.p_win pw FROM {S}x2_final2_scores s JOIN {S}x2_final2_names n USING (nk_id)
 JOIN {S}x2_final2_props p USING (prop_id) WHERE s.app=1 AND s.side='O' AND s.game_date>='2026-10-01' AND s.game_date<='{END}' AND s.p_win>0.45)""",
             "d,nk,prop,line,round(pw::numeric,4)"),
}
G_ = {}          # shared with forked workers
PR = {a: i for i, a in enumerate(B.PRIORITY)}


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def fam(p):
    base = p.split("_q1")[0].split("_h1")[0]
    if base in ("pra", "pts_reb", "pts_ast", "reb_ast"):
        return "combos"
    for k, v in (("points", "points"), ("fg", "points"), ("ft", "points"), ("two_", "points"), ("threes", "threes"), ("rebounds", "rebounds"),
                 ("assists", "assists"), ("steals", "defense"), ("blocks", "defense"), ("stocks", "defense"), ("turnovers", "defense"),
                 ("personal", "defense"), ("fantasy", "fantasy")):
        if base.startswith(k):
            return v
    return "other"


# ------------------------------------------------------------------ builder: rank, cap, substitute, pair
def natural_size(sets, d, pools):
    return sum(min(sd.n, len(pools[sd.pool].get(d, []))) * sd.uses // sd.k * B.STAKE[sd.app] for _, sd in sets)


def one_build(sets, d, pools, seed, cfg, cap_usd, acap):
    """sets already in app priority order. -> list of (set, app, legs, ranks)."""
    P, LU, D = cfg["P"], cfg["LU"], cfg["D"]
    tot, legn, gst, tst, apg, app_pl, out = Counter(), Counter(), Counter(), Counter(), Counter(), Counter(), []
    rng = np.random.default_rng(seed)

    def gen(name, sd):
        app, stake = sd.app, B.STAKE[sd.app]
        uses = min(sd.uses, LU)
        legs = pools[sd.pool].get(d, [])
        if sd.exclude:
            ex = {l.nk for l in pools[sd.exclude[0]].get(d, [])[:sd.exclude[1]]}
            legs = [l for l in legs if l.nk not in ex]
        rank = {id(l): i + 1 for i, l in enumerate(legs)}
        perm = rng.permutation(min(sd.n, len(legs)))
        free = [l for i, l in enumerate(legs) if (not D or i < D * sd.n) and app_pl[app, l.nk] < uses and tot[l.nk] < P and legn[l.key] < LU]
        core, res = free[:sd.n], free[sd.n:]
        target = min(sd.n, len(legs)) * uses // sd.k
        if sd.pair == "rank":
            order = core
        else:
            order = [core[i] for i in perm if i < len(core)] + core[len(perm):]
        used, seen, made = Counter(), set(), 0
        blocked = [len(free) < len(legs[:sd.n])]

        def ok(l, slip):
            if used[l.nk] >= uses or app_pl[app, l.nk] >= uses or tot[l.nk] >= P or legn[l.key] >= LU:
                blocked[0] |= used[l.nk] < uses
                return False
            if any(x.nk == l.nk or x.team == l.team or x.game == l.game for x in slip):
                return False
            if apg[app, l.game] >= acap.get(app, 10 ** 9):
                blocked[0] = True
                return False
            if cap_usd is not None:
                if (gst[l.game] and gst[l.game] + stake > cap_usd + 1e-9) or (tst[l.team] and tst[l.team] + stake > cap_usd / 2 + 1e-9):
                    blocked[0] = True
                    return False
            return True

        for _ in range(uses):
            anchors = sorted(order, key=lambda l: used[l.nk])
            i = 0
            while made < target:
                if i >= len(anchors):
                    break
                a = anchors[i]; i += 1
                if i == len(anchors) and blocked[0] and res and anchors[-1] not in res:
                    anchors = anchors + res          # substitutes may anchor once a cap has blocked something
                if not ok(a, []):
                    continue
                slip = [a]
                for pos, c in enumerate(order):
                    if len(slip) == sd.k:
                        break
                    if ok(c, slip):
                        slip.append(c)
                if len(slip) < sd.k and blocked[0]:
                    for c in res:
                        if len(slip) == sd.k:
                            break
                        if ok(c, slip):
                            slip.append(c)
                if len(slip) < sd.k:
                    continue
                key = frozenset(x.key for x in slip)
                if key in seen:
                    continue
                seen.add(key); made += 1
                out.append((name, app, slip, [rank[id(x)] for x in slip]))
                for x in slip:
                    used[x.nk] += 1; app_pl[app, x.nk] += 1; tot[x.nk] += 1; legn[x.key] += 1
                    gst[x.game] += stake; tst[x.team] += stake; apg[app, x.game] += 1
                yield True

    gens = [gen(n, sd) for n, sd in sets]
    if cfg["order"] == "rr":
        while gens:
            gens = [g for g in gens if next(g, False)]
    else:
        for g in gens:
            for _ in g:
                pass
    return out


def build_s7(sets, d, n_games, pools, seed, cfg):
    """the slate7 builder itself (election wiring as written): per-app caps, player 2 across apps."""
    rng, state, out = np.random.default_rng(seed), {}, []
    for app in B.PRIORITY:
        mine = [(n, sd) for n, sd in sets if sd.app == app and d in pools.get(sd.pool, {})]
        if mine:
            for name, legs in B.build_app(app, mine, d, n_games, pools, rng, state, .34, 2):
                sd = dict(mine)[name]
                lg = pools[sd.pool][d]
                if sd.exclude:
                    ex = {l.nk for l in pools[sd.exclude[0]].get(d, [])[:sd.exclude[1]]}
                    lg = [l for l in lg if l.nk not in ex]
                rank = {l.key: i + 1 for i, l in enumerate(lg)}
                out.append((name, app, legs, [rank[l.key] for l in legs]))
    return out, None


def build_day(sets, d, n_games, pools, seed, cfg):
    if cfg.get("s7"):
        return build_s7(sets, d, n_games, pools, seed, cfg)
    share = cfg["per_app"]
    acap = {}
    if share and n_games >= 3:
        intended = Counter()
        for _, sd in sets:
            intended[sd.app] += min(sd.n, len(pools[sd.pool].get(d, []))) * min(sd.uses, cfg["LU"]) // sd.k
        acap = {a: max(1, int(share * v)) for a, v in intended.items()}
    G = cfg["G"] if (cfg["G"] and n_games >= 3) else None
    geff = None
    if G:
        natural = natural_size(sets, d, pools)
        if not natural:
            return [], None
        kbar = sum(sd.k * min(sd.n, len(pools[sd.pool].get(d, []))) * sd.uses // sd.k * B.STAKE[sd.app] for _, sd in sets) / natural
        geff = max(G, kbar / n_games)
    T = sum(B.STAKE[x[1]] for x in one_build(sets, d, pools, seed, cfg, None, dict(acap))) if G else 0    # size without the cross-app cap
    for it in range(8):
        cap_usd = geff * T if G else (cfg.get("usd") if n_games >= 3 else None)      # usd = flat dollars per game, all apps
        out = one_build(sets, d, pools, seed, cfg, cap_usd, acap)
        again = False
        if acap:
            cnt = Counter(x[1] for x in out)
            for a in acap:
                want = max(1, int(share * cnt[a]))
                if cnt[a] and want < acap[a]:
                    acap[a] = want; again = True
        if G and out and not cfg["soft"] and it < 6:
            st = [B.STAKE[x[1]] for x in out]
            gst = Counter()
            for x, s in zip(out, st):
                for l in x[2]:
                    gst[l.game] += s
            Tn = sum(st)
            if max(gst.values()) > geff * Tn + max(st) / 2 and Tn < T - 1e-9:
                T = Tn; again = True
        if not again:
            break
    return out, geff


# ------------------------------------------------------------------ one configuration -> matrices, concentration, legs used
KINDS = ("game", "team", "player", "fam")


def simulate(job):
    tag, keys, uses, cfg = job
    pools, slate, days = G_["pools"], G_["slate"], G_["days"]
    D = B.defs(uses)
    D["UOV"] = B.SetDef("UOV", 10, 2, "standard", "underdog", pair="rank")       # positive-value Underdog Overs (part 4)
    sets = sorted([(k, D[k]) for k in keys], key=lambda x: PR[x[1].app])
    if cfg.get("random"):
        sets = [(k, B.SetDef("R_" + sd.pool, sd.n, sd.k, sd.structure, sd.app, sd.uses,
                             ("R_" + sd.exclude[0], sd.exclude[1]) if sd.exclude else None, sd.pair)) for k, sd in sets]
    names = [k for k, _ in sets]
    sdm = dict(sets)
    nd = len(days)
    Z = {e: {x: np.zeros((len(names), GP, nd), np.float32) for x in "SNCWL"} for e in ("today", "paid")}
    conc = np.zeros((GP, nd, len(KINDS) + 2), np.float32)      # max share: game, team, player, prop family; under share; all-under slip share
    loss = np.zeros((GP, nd, len(KINDS) + 1), np.float32)      # worst realised loss by one game/team/player/family; Under-side losses
    lost_share = np.full((GP, nd), np.nan, np.float32)
    nslip = np.zeros((GP, nd), np.int16)
    geffs = np.full(nd, np.nan, np.float32)
    used = defaultdict(list)     # (g, j) -> [(set, key, rank, st, m, substitute)]
    for j, d in enumerate(days):
        if not any(d in pools.get(sd.pool, {}) for _, sd in sets):
            continue
        for g in range(GP):
            out, geff = build_day(sets, d, slate.get(d, 0), pools, [7, g, int(d.replace("-", ""))], cfg)
            if geff:
                geffs[j] = geff
            if not out:
                continue
            tot = 0.0; under = 0.0; allu = 0.0; uloss = 0.0
            stk = [defaultdict(float) for _ in KINDS]; lss = [defaultdict(float) for _ in KINDS]
            for name, app, legs, ranks in out:
                i = names.index(name); s = B.STAKE[app]
                for e in ("today", "paid"):
                    v = B.settle(app, sdm[name].structure, legs, d, e)
                    z = Z[e]
                    z["S"][i, g, j] += s; z["N"][i, g, j] += s * (v - 1); z["C"][i, g, j] += 1; z["W"][i, g, j] += v > 1 + 1e-9; z["L"][i, g, j] += v < 1 - 1e-9
                    if e == "today":
                        net = s * (v - 1)
                tot += s
                under += s * sum(l.side == "U" for l in legs) / len(legs)
                allu += s * all(l.side == "U" for l in legs)
                if net < -1e-9:
                    if any(l.st == "L" and l.side == "U" for l in legs):
                        uloss += net
                for q, f in enumerate((lambda l: l.game, lambda l: l.team, lambda l: l.nk, lambda l: fam(l.prop))):
                    for key in {f(l) for l in legs}:
                        stk[q][key] += s
                    if net < -1e-9:
                        for key in {f(l) for l in legs if l.st == "L"}:
                            lss[q][key] += net
                for l, r in zip(legs, ranks):
                    used[g, j].append((name, l.key, r, l.st, l.m, r > sdm[name].n))
            conc[g, j] = [max(x.values()) / tot for x in stk] + [under / tot, allu / tot]
            loss[g, j] = [min(x.values()) if x else 0 for x in lss] + [uloss]
            lost_share[g, j] = sum(Z["today"]["L"][:, g, j]) / len(out)          # share of the day's SLIPS that lost money
            nslip[g, j] = len(out)
    return tag, names, Z, conc, loss, lost_share, nslip, geffs, dict(used)


# ------------------------------------------------------------------ main
def load():
    pools, slate, conn = B.load()
    E = {}
    for k, (w, cols) in EXTRA_Q.items():
        B.QUERIES[k] = (w, cols)
        E[k] = B.extract(k, conn)
    env = {r[0]: (float(r[1]), B.num(r[2]), B.num(r[3])) for r in E["env"]}
    f21o = {(r[0], r[1], r[2], round(float(r[3]), 2)): float(r[4]) for r in E["f21o"]}
    R = {}
    for d, nk, prop, line, m, team, game, st in E["udover"]:
        pw = f21o.get((d, nk, prop, round(float(line), 2)))
        m = float(m)
        if pw is None:
            continue
        e = pw - .5345 / m
        if e > .03:
            R.setdefault(d, []).append((-e, B.Leg("underdog", d, nk, prop, line, "O", m, team, game, st)))
    pools["UOV"] = {d: B.one_per_player(v) for d, v in R.items()}
    for name in [p for p in list(pools) if not p.startswith("R_")]:       # random-leg control: same eligible pool, random order
        pools["R_" + name] = {d: sorted(v, key=lambda l: hashlib.md5((d + l.nk + l.prop + l.side + "g7").encode()).hexdigest())
                              for d, v in pools[name].items()}
    return pools, slate, env, conn


def q(a, x):
    return float(np.quantile(a, x)) if len(a) else None


BUCKETS = (("1-2", 1, 2), ("3", 3, 3), ("2-3", 2, 3), ("4-6", 4, 6), ("7+", 7, 99), ("3+", 3, 99), ("all", 1, 99))


def cfg_name(c):
    if c.get("s7"):
        return "Gnone S7-as-wired"
    s = f"G{int(round(c['G']*100)) if c['G'] else 'none'} P{c['P']} L{c['LU']}"
    if c.get("usd"):
        s += f" ${c['usd']}"
    if c["D"] != 2:
        s += f" D{c['D'] or 'all'}"
    if c["order"] == "rr":
        s += " rr"
    if not c["per_app"]:
        s += " noapp"
    if c["soft"]:
        s += " soft"
    if c.get("random"):
        s += " RANDOM"
    return s


def mk(G=None, P=2, LU=1, D=2, order="prio", per_app=.34, soft=False, random=False):
    return dict(G=G, P=P, LU=LU, D=D, order=order, per_app=per_app, soft=soft, random=random)


def jobs():
    J = []
    for label, keys, uses in B.PORTS:
        base = dict(mk(None, 2, uses), s7=True)
        J.append(((label, cfg_name(base), True), keys, uses, base))
        variants = [(1, 1), (2, 1)] + ([(2, 2)] if uses == 2 else [])
        for G in (None, .50, .40, .34, .25):
            for P, LU in variants:
                c = mk(G, P, LU)
                if True:
                    J.append(((label, cfg_name(c), False), keys, uses if LU == 2 else 1, c))
        for G in (.50, .34):
            for kw in (dict(D=3), dict(D=0), dict(order="rr"), dict(per_app=None), dict(soft=True), dict(random=True)):
                c = mk(G, 2, uses, **kw)
                J.append(((label, cfg_name(c), False), keys, uses, c))
        for G, P in ((.50, 1), (.40, 2), (.40, 1), (.34, 1), (.25, 2), (.25, 1)):
            c = mk(G, P, 1, soft=True)
            J.append(((label, cfg_name(c), False), keys, 1, c))
        for usd in (10, 20, 30, 40):                    # flat dollar cap per game across apps (reaches the Fliff stake too)
            c = dict(mk(None, 1, 1), usd=usd)
            J.append(((label, cfg_name(c), False), keys, 1, c))
        for kw in (dict(random=True),):
            c = mk(None, 2, uses, **kw)
            J.append(((label, cfg_name(c), False), keys, uses, c))
    return J


def metrics(res, days, slate, base, out_label, cfg, base_res):
    names, Z = res[1], res[2]
    conc, loss, lost, nslip, geffs, used = res[3], res[4], res[5], res[6], res[7], res[8]
    dd = np.array(days)
    ng = np.array([slate.get(d, 0) for d in days])
    onegame = ng <= 1
    out = []
    udx = [i for i, n in enumerate(names) if n in ("U1", "U2")]
    for variant, keep in (("all slates", np.ones(len(days), bool)), ("skip<3", ng >= 3)):
        for part, idx in (("option", list(range(len(names)))), ("underdog", udx)):
            if part == "underdog" and (variant != "all slates" or not udx):
                continue
            for era in ("today", "paid"):
                z = Z[era]
                S_, N_, C, W = (z[k][idx].astype(float).sum(0) for k in "SNCW")
                S_, N_, C, W = S_ * keep, N_ * keep, C * keep, W * keep
                if era == "paid" and np.allclose(N_, Z["today"]["N"][idx].sum(0) * keep):
                    continue
                for per, a, b in B.PER:
                    if (variant != "all slates" or part == "underdog") and per not in ("26-27", "pooled", "26a", "26b"):
                        continue
                    m = (dd >= a) & (dd <= b)
                    if not m.any() or not (S_[:, m] > 0).any():
                        continue
                    act = np.flatnonzero((Z[era]["S"][idx].sum(0) > 0).any(0))
                    m &= (np.arange(len(days)) >= act[0]) & (np.arange(len(days)) <= act[-1])
                    r = B.summarize(dd[m], onegame[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
                    if not r:
                        continue
                    r["slips_cal"] = float(C[:, m].sum(1).mean() / m.sum())
                    w = loss[:, m] * keep[m][None, :, None]
                    for k, nm in ((0, "game"), (2, "player"), (1, "team")):
                        v = w[:, :, k].min(1)
                        r[f"worst_{nm}"], r[f"worst_{nm}_abs"] = float(v.mean()), float(v.min())
                    if base_res is not None:       # control: the baseline portfolio, stake scaled down day by day to the same stake
                        Sb, Nb, Cb, Wb = (base_res[2][era][k][[i for i, n in enumerate(base_res[1]) if part == "option" or n in ("U1", "U2")]]
                                          .astype(float).sum(0) * keep for k in "SNCW")
                        f = np.divide(S_, Sb, out=np.zeros_like(S_), where=Sb > 0)
                        rc = B.summarize(dd[m], onegame[m], (Sb * f)[:, m], (Nb * f)[:, m], C[:, m], W[:, m])
                        if rc:
                            r.update(ctl_roi=rc["roi"], ctl_mdd=rc["mdd"], ctl_worst=rc["worst_day"])
                    out.append(("port", dict(name=out_label, cfg=cfg, variant=variant, part=part, era=era, period=per, base=base, **r)))
    # concentration by slate size
    for per, a, b in (("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
        for bk, lo, hi in BUCKETS:
            m = (dd >= a) & (dd <= b) & (ng >= lo) & (ng <= hi)
            sel = (nslip > 0) & m[None, :]
            if not sel.any():
                continue
            r = dict(name=out_label, cfg=cfg, period=per, bucket=bk, days=float(sel.sum(1).mean()), slips=float(nslip[sel].mean()),
                     stake=float(Z["today"]["S"].sum(0)[sel].mean()))
            for k, nm in enumerate(KINDS + ("under", "allunder")):
                v = conc[:, :, k][sel]
                r.update({f"sh_{nm}": float(v.mean()), f"sh_{nm}_p95": q(v, .95), f"sh_{nm}_max": float(v.max())})
            for k, nm in enumerate(KINDS + ("under",)):
                v = loss[:, :, k][sel]
                r.update({f"l_{nm}": float(v.mean()), f"l_{nm}_p5": q(v, .05), f"l_{nm}_min": float(v.min()),
                          f"lf_{nm}": float((-v / Z["today"]["S"].sum(0)[sel]).mean())})
            gm = geffs[m]
            r["floor_binds"] = float(np.mean(gm[~np.isnan(gm)] > (cfgG(cfg) or 0) + 1e-6)) if (~np.isnan(gm)).any() else None
            if cfgG(cfg):
                sh, ge = conc[:, :, 0], np.where(np.isnan(geffs), 9, geffs)[None, :]
                r["over_cap"] = float((sh[sel] > np.broadcast_to(ge, sh.shape)[sel] + 1e-6).mean())
            out.append(("conc", r))
    return out


def cfgG(c):
    if not c.startswith("G"):
        return None
    x = c.split()[0][1:]
    return None if x == "none" else int(x) / 100


def subst(res, base_res, days, label, cfg):
    """legs used by the capped build against the baseline build, same grouping and day."""
    U, V = res[8], base_res[8]
    out = []
    dd = np.array(days)
    for per, a, b in (("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
        agg = {k: [0, 0, 0, 0.0] for k in ("all", "core", "sub", "added", "removed", "base")}   # legs, W, L, sum of multiplier on winners
        ranks = []

        def put(k, st, m):
            x = agg[k]; x[0] += 1; x[1] += st == "W"; x[2] += st == "L"; x[3] += m if st == "W" else 0
        for key in set(U) | set(V):
            if not a <= days[key[1]] <= b:
                continue
            new, old = U.get(key, []), V.get(key, [])
            for n, k, r, st, m, sub in new:
                put("all", st, m); put("sub" if sub else "core", st, m); ranks.append(r)
            for x in old:
                put("base", x[3], x[4])
            cn, co = Counter((x[0], x[1]) for x in new), Counter((x[0], x[1]) for x in old)
            info = {(x[0], x[1]): (x[3], x[4]) for x in new + old}
            for k, c in (cn - co).items():
                for _ in range(c):
                    put("added", *info[k])
            for k, c in (co - cn).items():
                for _ in range(c):
                    put("removed", *info[k])
        r = dict(name=label, cfg=cfg, period=per, rank_p50=q(ranks, .5), rank_p90=q(ranks, .9), rank_p99=q(ranks, .99), rank_max=max(ranks) if ranks else None)
        for k, (n, w, l, ret) in agg.items():
            r.update({f"n_{k}": n / GP, f"hit_{k}": w / (w + l) if w + l else None, f"ret_{k}": ret / (w + l) if w + l else None})
        out.append(("subst", r))
    return out


# ------------------------------------------------------------------ part 4: direction
def direction(results, pools, slate, env, days):
    out = []
    dd = np.array(days)
    ng = np.array([slate.get(d, 0) for d in days])
    tl = {d: v[0] for d, v in env.items()}
    hist = sorted(tl)
    pct = {}                                   # pre-game percentile of the slate's mean total against all EARLIER days (at least 30)
    seen = []
    for d in hist:
        if len(seen) >= 30:
            pct[d] = float(np.mean(np.array(seen) < tl[d]))
        seen.append(tl[d])
    # (a) league level: hit rate of every Under leg in the ranked pools (top 40 per app-day) by environment
    for per, a, b in (("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
        rows = []
        for d in days:
            if not a <= d <= b or d not in env:
                continue
            legs = {}
            for nm in ("U1", "PPW", "BE"):
                for l in pools.get(nm, {}).get(d, []):
                    if l.st in ("W", "L"):
                        legs[l.key] = l
            if len(legs) < 8:
                continue
            w = sum(l.st == "W" for l in legs.values())
            rows.append((d, w, len(legs), env[d][0], env[d][1], env[d][2]))
        if len(rows) < 10:
            continue
        hit = np.array([w / n for _, w, n, *_ in rows])
        surprise = np.array([(x[4] - x[3]) if x[4] is not None else np.nan for x in rows])
        ok = ~np.isnan(surprise)
        r = dict(period=per, days=len(rows), hit=float(sum(x[1] for x in rows) / sum(x[2] for x in rows)),
                 hit_sd=float(hit.std()), hit_sd_indep=float(np.sqrt(np.mean([.25 / x[2] for x in rows]))),
                 corr_line=float(np.corrcoef(hit, [x[3] for x in rows])[0, 1]),
                 corr_actual_minus_line=float(np.corrcoef(hit[ok], surprise[ok])[0, 1]) if ok.sum() > 10 else None)
        for nm, f in (("top_decile", lambda p: p >= .9), ("top_quintile", lambda p: p >= .8), ("mid", lambda p: .2 <= p < .8), ("bottom_quintile", lambda p: p < .2)):
            sel = [x for x in rows if x[0] in pct and f(pct[x[0]])]
            r[nm + "_days"] = len(sel)
            r[nm + "_hit"] = float(sum(x[1] for x in sel) / sum(x[2] for x in sel)) if sel else None
        # worst league-wide Under days (bottom decile of hit rate): what did totals look like
        cut = np.quantile(hit, .1)
        bad = [x for x, h in zip(rows, hit) if h <= cut]
        for nm, sel in (("bad10", bad), ("other", [x for x in rows if x not in bad])):
            r[nm + "_line"] = float(np.mean([x[3] for x in sel]))
            v = [x[4] - x[3] for x in sel if x[4] is not None]
            r[nm + "_actual_minus_line"] = float(np.mean(v)) if v else None
            v = [x[5] for x in sel if x[5] is not None]
            r[nm + "_pace"] = float(np.mean(v)) if v else None
            r[nm + "_toppct"] = float(np.mean([pct[x[0]] >= .8 for x in sel if x[0] in pct]))
        out.append(("league", r))
    # (b) portfolio days with >70% of the day's slips lost, against the same number of slips per set losing independently at that set's loss rate
    for (label, cfg, _), res in results.items():
        names, Z, lost, nslip = res[1], res[2], res[5], res[6]
        S_ = Z["today"]["S"].astype(float); N_ = Z["today"]["N"].astype(float); C = Z["today"]["C"]; L = Z["today"]["L"]
        for per, a, b in (("26-27", "2026-07-01", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
            m = (dd >= a) & (dd <= b)
            sel = (nslip >= 5) & m[None, :]
            if not sel.any():
                continue
            obs = float((lost[sel] > .7).mean())
            rng = np.random.default_rng(5)
            p = [float(L[i][:, m].sum() / max(C[i][:, m].sum(), 1)) for i in range(len(names))]
            exp = []
            for g, j in zip(*np.nonzero(sel)):
                lst, tot = np.zeros(400), 0
                for i in range(len(names)):
                    c = int(C[i, g, j])
                    if c:
                        lst += rng.binomial(c, p[i], 400); tot += c
                exp.append(float((lst / tot > .7).mean()))
            bad = sel & (np.nan_to_num(lost) > .7)
            jj = np.nonzero(bad)[1]
            al = np.nonzero(sel)[1]

            def envm(idx, k):
                v = []
                for j in idx:
                    e = env.get(days[j])
                    if not e:
                        continue
                    if k == "line":
                        v.append(e[0])
                    elif k == "surp" and e[1] is not None:
                        v.append(e[1] - e[0])
                    elif k == "pace" and e[2] is not None:
                        v.append(e[2])
                    elif k == "top" and days[j] in pct:
                        v.append(pct[days[j]] >= .8)
                return float(np.mean(v)) if v else None
            r = dict(name=label, cfg=cfg, period=per, days=float(sel.sum(1).mean()), bad=float(bad.sum(1).mean()), obs=obs, expected=float(np.mean(exp)),
                     games_bad=float(ng[jj].mean()) if len(jj) else None, games_all=float(ng[al].mean()))
            for k in ("line", "surp", "pace", "top"):
                r[k + "_bad"], r[k + "_all"] = envm(jj, k), envm(al, k)
            out.append(("bad70", r))
    # (c) pre-game guards: scale the day's stake
    guards = {"half stake, total top decile": lambda p: .5 if p >= .9 else 1, "skip, total top decile": lambda p: 0 if p >= .9 else 1,
              "half stake, total top quintile": lambda p: .5 if p >= .8 else 1, "skip, total top quintile": lambda p: 0 if p >= .8 else 1,
              "skip, total bottom quintile": lambda p: 0 if p < .2 else 1, "half stake, total bottom quintile": lambda p: .5 if p < .2 else 1}
    onegame = ng <= 1
    for (label, cfg, _), res in results.items():
        Z = res[2]
        S_, N_, C, W = (Z["today"][k].astype(float).sum(0) for k in "SNCW")
        for gname, f in guards.items():
            fac = np.array([f(pct[d]) if d in pct else 1 for d in days])
            for per, a, b in B.PER:
                m = (dd >= a) & (dd <= b)
                if not m.any() or not (S_[:, m] > 0).any():
                    continue
                r = B.summarize(dd[m], onegame[m], (S_ * fac)[:, m], (N_ * fac)[:, m], (C * (fac > 0))[:, m], (W * (fac > 0))[:, m])
                if r:
                    hit = float(np.mean([fac[j] < 1 for j in np.flatnonzero(m & (S_.sum(0) > 0))]))
                    out.append(("guard", dict(name=label, cfg=cfg, guard=gname, period=per, days_hit=hit, **r)))
    return out


def main():
    pools, slate, env, conn = load()
    days = B.season_days(slate)
    G_.update(pools=pools, slate=slate, days=days)
    OUT = []
    J = jobs()
    log("configs", len(J), "GP", GP, "procs", NPROC, "UOV days", len(pools["UOV"]))
    results, base = {}, {}
    with Pool(NPROC) as p:
        for k, res in enumerate(p.imap(simulate, J)):
            label, cfg, isbase = res[0]
            if isbase:
                base[label] = res
            br = base[label]
            OUT.extend(metrics(res, days, slate, isbase, label, cfg, None if isbase else br))
            if not isbase:
                OUT.extend(subst(res, br, days, label, cfg))
            if isbase or cfg.split(" ", 1)[0] in ("G50", "Gnone", "G34") and cfg.split()[1:] in (["P2", "L1"], ["P2", "L2"], ["P1", "L1"]):
                results[res[0]] = res
            log(k + 1, "/", len(J), label, cfg)
        # mixing Over legs: positive-value Underdog Overs (f2.1 - 0.5345/m > 0.03), standalone and next to U1+U2
        extra = [(("UOV", "Overs only", True), ["UOV"], 1, mk(None, 2, 1)), (("U1U2", "base", False), ["U1", "U2"], 1, mk(None, 2, 1)),
                 (("U1U2+UOV", "with Overs", False), ["U1", "U2", "UOV"], 1, mk(None, 2, 1)), (("E10+UOV", "with Overs", False), ["F2", "F3", "U1", "U2", "UOV"], 1, mk(None, 2, 1)),
                 (("E10", "Gnone P2 L1 ref", False), ["F2", "F3", "U1", "U2"], 1, mk(None, 2, 1))]
        for res in p.imap(simulate, extra):
            label, cfg, _ = res[0]
            OUT.extend(metrics(res, days, slate, False, label, cfg, None))
            results[res[0]] = res
            log("over", label)
    OUT.extend(direction(results, pools, slate, env, days))
    # hand-check rows: three capped days of E10 G50 P2 with raw legs
    D = B.defs(1)
    sets = sorted([(k, D[k]) for k in ("F2", "F3", "U1", "U2")], key=lambda x: PR[x[1].app])
    for d in ("2026-11-25", "2026-12-01", "2026-12-15"):
        sl, geff = build_day(sets, d, slate.get(d, 0), pools, [7, 0, int(d.replace("-", ""))], mk(.50, 2, 1))
        OUT.append(("spot", dict(d=d, games=slate.get(d), geff=geff, slips=[[n, B.STAKE[a], B.settle(a, D[n].structure, legs, d),
                                 [[x.nk, x.prop, x.line, x.side, x.m, x.st, x.team, x.game, r] for x, r in zip(legs, rk)]] for n, a, legs, rk in sl])))
    rows = [(s, json.dumps(B.clean(r))) for s, r in OUT]
    if conn is not None:
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c2, c2.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {S}x2_gcap7_out")
            cur.execute(f"CREATE TABLE {S}x2_gcap7_out (id serial, section text, data jsonb)")
            with cur.copy(f"COPY {S}x2_gcap7_out (section, data) FROM STDIN") as cp:
                for r in rows:
                    cp.write_row(r)
    if os.environ.get("DUMP"):
        with open(os.environ["DUMP"], "w") as f:
            for s, js in rows:
                f.write(s + "\t" + js + "\n")
    log("DONE rows", len(rows))


if __name__ == "__main__":
    main()
