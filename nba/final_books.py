#!/usr/bin/env python3
"""FINAL BOOKS (2026-12-22): UD P4 k.5 book, UD count caps 6 / 10 and the PP core 4F/5F book (P6L5G12), built by the RESEARCH ENGINE
itself (research_structure_r17 -> r6, imported unchanged) with the build day's legs taken from the live board (nba_score.board_roi).
Read-only on production: prints BOOK| lines (one JSON per slip); writes nothing to nba_score.
Env: DATABASE_URL, D=YYYY-MM-DD (build day), REF=1 -> no as-of patch, print the engine's own slips for DATES=d1,d2 (parity reference),
LIVE=1 -> also remove availability-vetoed players from today's rows before ranking."""
import os, sys, json, collections, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REF = bool(os.environ.get("REF")); LIVE = bool(os.environ.get("LIVE"))
DATES = [x for x in (os.environ.get("DATES") or os.environ.get("D", "")).split(",") if x]
os.environ["DEND"] = max(DATES) if REF else os.environ["D"]
import research_structure_r17 as Z

X, R14, R13, R12, R8, R6 = Z.X, Z.R14, Z.R13, Z.R12, Z.R8, Z.R6
R7 = R8.R7
for m in (Z, X, Z.R15, R14, R13): m.save_series = lambda *a, **k: None; m.save_cell = lambda *a, **k: None
D = None if REF else dt.date.fromisoformat(os.environ["D"])


def board_rows(conn, app, lts):
    """the build day's board in the engine's raw-row shape (ungraded = void flag, exactly how load_raw8 reads an ungraded board)."""
    lt = "" if not lts else " and line_type = any(%s)"
    rows = conn.execute(f"""select distinct on (replace(player_id,'nba_',''), prop, side, line_type, line) game_date, side, prop, line_type, mult, hit_rate_est, hit_rate_d,
        replace(player_id,'nba_',''), roi_floor, score_roi, line, score_certified from nba_score.board_roi
        where app=%s and game_date=%s and hit_rate_est is not null and mult is not null{lt}
        order by replace(player_id,'nba_',''), prop, side, line_type, line, built_at desc""", [app, D] + ([list(lts)] if lts else [])).fetchall()
    # only props the grading pipeline grades (quarter / half / fantasy / double-double lines are on the board but not in the research history)
    graded = {r[0] for r in conn.execute("""select distinct prop from nba_research.legs_graded_live where app=%s and game_date<%s and game_date>=%s::date - 14""", (app, D, D)).fetchall()}
    # build days before the live grading table existed (historical parity runs only): the base table's last 3 days
    if not graded: graded = {r[0] for r in conn.execute("""select distinct prop from nba_research.legs_graded where app=%s and game_date<%s and game_date>=%s::date - 3""", (app, D, D)).fetchall()}
    rows = [r for r in rows if r[2] in graded]
    if LIVE:   # still offered: only lines on the latest board build
        cur = {(x[0], x[1], x[2], x[3], float(x[4])) for x in conn.execute("""select replace(player_id,'nba_',''), prop, side, line_type, line from nba_score.board_roi
            where app=%s and game_date=%s and built_at=(select max(built_at) from nba_score.board_roi where app=%s and game_date=%s)""", (app, D, app, D)).fetchall()}
        rows = [r for r in rows if (r[7], r[2], r[1], r[3], float(r[10])) in cur]
    f = lambda x: None if x is None else float(x)
    if LIVE:
        import final_slips_build as B
        av = B.avail_veto(conn, D); names = B.names_map(conn)
        veto = set(str(x) for x in av) if not isinstance(av, dict) else set(str(k) for k in av)
        n0 = len(rows); rows = [r for r in rows if r[7] not in veto and B.norm(names.get(r[7])) not in veto]
        print(f"BOOKINFO|avail veto removed {n0 - len(rows)} {app} rows", flush=True)
    return [(d, s, p, l, None, float(m), float(h), f(hd), pid, f(rf), f(sr), True, float(ln), f(ce)) for d, s, p, l, m, h, hd, pid, rf, sr, ln, ce in rows]


if not REF:
    _load, _team, _gmap = R8.load_raw8, R7.load_team7, R7.load_game_map

    def load_asof(conn, app, lts, d0="2025-07-01"):
        raw, _ = _load(conn, app, lts, d0)
        raw = [r for r in raw if r[0] < D] + board_rows(conn, app, lts)
        return raw, sum(1 for r in raw if r[11])

    def team_asof(conn):
        ex, per = _team(conn)
        ex = {k: v for k, v in ex.items() if k[1] < D}
        out = {}
        for p, (ds, ts) in per.items():
            keep = [(a, b) for a, b in zip(ds, ts) if a < D]
            if keep: out[p] = ([a for a, _ in keep], [b for _, b in keep])
        return ex, out

    def gmap_asof(conn):
        _gmap(conn)
        for k in [k for k in R7.GAME if k[1] >= D]: del R7.GAME[k]
        games = {}
        for h, a, g in conn.execute("select home_team_id, away_team_id, game_id from nba_calendar.games where game_date=%s", (D,)): games[h] = g; games[a] = g
        for p, (ds, ts) in R6.TEAM["per"].items():
            if ts and ts[-1] in games: R7.GAME[(p, D)] = games[ts[-1]]

    R8.load_raw8, R7.load_team7, R7.load_game_map = load_asof, team_asof, gmap_asof

PPW = {"PP4F59": 1, "PP4F57": .5, "PP5F57": .5, "PP5F59": .5}
PPSRC = collections.OrderedDict((n, (4 if "4F" in n else 5, .59 if "59" in n else .57)) for n in ("PP4F59", "PP4F57", "PP5F57", "PP5F59"))


def main():
    Z.setup(); Z.prepare_base()
    C = Z.CTX; slips = C["slips"]; nonpo = C["nonpo"]; G = list(R6.GDAYS); PW = Z.PW
    books = {}
    full = [x for x in Z.cap_select(slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]
    books["P4"] = [(x, PW[x["set"]]) for x in Z.neff_cap(full, lambda x: PW[x["set"]], .5)[0]]
    for N in (6, 10):
        byd = collections.defaultdict(list)
        for x in C["base"]: byd[x["di"]].append(x)
        # owner rule applied BEFORE the cap so N is filled with compliant slips (same as the common yardstick run fc1)
        kept = []
        for L in byd.values():
            acc = []
            for x in sorted(L, key=lambda z: (z["prio"], z["seq"])):
                ps = set(l[0] for l in x["legs"])
                if len(ps) < 2 or any(len(ps & a) > 1 for a in acc): continue
                acc.append(ps); kept.append(x)
                if len(acc) == N: break
        books[f"CAP{N}"] = [(x, PW[x["set"]]) for x in kept]
    cfg = {k: ("pp_excl", [Z.S_(sz, "F", 3, T, 5, "hre", "b2", "none")], "chain", "PP") for k, (sz, T) in PPSRC.items()}
    res = R8.par8([Z.mk8(k, *cfg[k][:3]) for k in cfg]); byn = {c["name"]: r for c, r in res}
    srcs = [k for k in cfg if k in byn]
    sl = R14.collect2(byn, {k: cfg[k] for k in srcs}, srcs, R14.pr_scale("PP", 1.0))
    books["PPCORE"] = [(x, PPW[x["set"]]) for x in Z.cap_select(sl, set(srcs), (6, 5, 12)) if nonpo[x["di"]]]
    want = set(DATES)
    for b, L in books.items():
        per = collections.defaultdict(list)
        for x, w in L:
            d = str(G[x["di"]])
            if d in want: per[d].append((x, w))
        for d in sorted(want):
            rows = sorted(per.get(d, []), key=lambda z: (z[0]["prio"], z[0]["seq"]))
            if b == "P4":   # owner rule after the budget, as in the yardstick
                acc = []; out = []
                for x, w in rows:
                    ps = set(l[0] for l in x["legs"])
                    if len(ps) < 2 or any(len(ps & a) > 1 for a in acc): continue
                    acc.append(ps); out.append((x, w))
                rows = out
            print(f"BOOKN|{d}|{b}|{len(rows)}", flush=True)
            for k, (x, w) in enumerate(rows, 1):
                legs = [dict(pid=l[0], prop=l[1], side=l[2], line=l[3], team=l[4]) for l in x["legs"]]
                size = len(legs)
                kind = x.get("kind") or ("F" if size > 2 else "P")
                print("BOOK|" + json.dumps(dict(d=d, book=b, k=k, src=x["set"], w=w, size=size, kind=kind, legs=legs)), flush=True)


if __name__ == "__main__": main()
