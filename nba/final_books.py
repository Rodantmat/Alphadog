#!/usr/bin/env python3
"""FINAL BOOKS (2026-12-22): UD P4 k.5 book, UD count caps 6 / 10 and the PP core 4F/5F book (P6L5G12), built by the RESEARCH ENGINE
itself (research_structure_r17 -> r6, imported unchanged) with the build day's legs taken from the live board (nba_score.board_roi).
Read-only on production: prints BOOK| lines (one JSON per slip); writes nothing to nba_score.
Env: DATABASE_URL, D=YYYY-MM-DD (build day), REF=1 -> no as-of patch, print the engine's own slips for DATES=d1,d2 (parity reference),
LIVE=1 -> also remove availability-vetoed players and hidden / prediction UD lines from today's rows before ranking,
WRITE=1 -> build today's books (D defaults to today PT, LIVE implied) and INSERT them into nba_score.final_slips AFTER the builder; first snapshot
wins, today only, builder guards apply. DRY=1 (with WRITE=1) prints the rows instead (FORCE=1 allows a past date)."""
import os, sys, json, collections, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REF = bool(os.environ.get("REF")); WRITE = bool(os.environ.get("WRITE")); DRY = bool(os.environ.get("DRY")); LIVE = bool(os.environ.get("LIVE")) or WRITE
if WRITE:
    if os.environ.get("MODE", "both") not in ("snapshot", "both"): print("BOOKW|not a snapshot run"); sys.exit(0)
    import psycopg
    D0 = os.environ.get("DATE") or os.environ.get("D")
    with psycopg.connect(os.environ["DATABASE_URL"]) as _c:
        if not D0: D0 = str(_c.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0])
        if not _c.execute("select 1 from nba_score.board_roi where game_date=%s limit 1", (D0,)).fetchone(): print(f"BOOKW|{D0}|no board"); sys.exit(0)
    os.environ["D"] = D0; os.environ.pop("DATES", None)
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
    f = lambda x: None if x is None else float(x)
    if LIVE:
        import final_slips_build as B
        av = B.avail_veto(conn, D) or {}; names = B.names_map(conn)
        n0 = len(rows); rows = [r for r in rows if B.norm(names.get(r[7])) not in av]
        print(f"BOOKINFO|avail veto removed {n0 - len(rows)} {app} rows", flush=True)
        if app == "prizepicks":   # a goblin / demon filed as a regular line never enters the pool: regular rows must be 'standard' on PP's own board
            bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (D,)).fetchone()[0]
            ppr, _ = B.pp_run(conn, bt); n0 = len(rows)
            rows = [r for r in rows if r[3] != "regular" or (ppr and B.pp_kind(ppr, names.get(r[7]), r[2], r[10]) == "standard")]
            print(f"BOOKINFO|PP regular rows not 'standard' on PP board removed {n0 - len(rows)}", flush=True)
        if app == "underdog":   # builder hygiene 1: hidden / Prediction lines are removed before ranking
            n0 = len(rows); rows = [r for r in rows if not B.ud_bad_mult(r[3], r[4])]
            print(f"BOOKINFO|UD mispriced rows removed {n0 - len(rows)}", flush=True)
            flags = B.ud_flags(conn, D); n0 = len(rows); rows = [r for r in rows if not B.ud_reason(flags, names.get(r[7]), r[2], r[10])]
            print(f"BOOKINFO|UD hidden/prediction removed {n0 - len(rows)} rows", flush=True)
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


PP_PLAYER_CAP = 2   # owner rule (2026-11-23): a player in at most 2 PrizePicks slips; applied across all four PP core sources


def pp_recs(cfg, keys):
    """PP core slips with the player cap shared by the four sources: a capped player is skipped and the next qualifying leg is taken,
    so there may be fewer slips. Same pools, ranking, per-source share rule and record shape as R8.eval8."""
    GD = R6.GDAYS; recs = {k: [] for k in keys}
    pools = {k: R6.pool(cfg[k][0], s["T"], s["RK"], s.get("veto", "b2"), s.get("excl", "none")) for k in keys for s in cfg[k][1]}
    for i, d in enumerate(GD):
        used = collections.Counter(); seen = set()
        for k in keys:
            s = cfg[k][1][0]; C = pools[k].get(d)
            if not C: continue
            Cs = R6.fill_order(C, s["key"]); shared = []
            for _ in range(s["n"]):
                got = R8.build_set8(Cs, s["size"], 1, set(), dict(used), shared)
                if not got: break
                cur = got[0]; sig = tuple(sorted((c["pid"], c["prop"], c["side"]) for c in cur))
                if sig in seen: continue
                seen.add(sig); used.update(c["pid"] for c in cur)
                recs[k].append((i, 0, s["size"], s["kind"], tuple(c["won"] for c in cur), tuple(bool(c["void"]) for c in cur), tuple(c["mm"] for c in cur),
                                (None,) * len(cur), tuple(c["side"] for c in cur), tuple((c["pid"], c["prop"], c["side"], c["line"], c["team"], c["void"]) for c in cur)))
    return {k: dict(recs=v) for k, v in recs.items()}


def pp_cfg():
    return {k: ("pp_excl", [Z.S_(sz, "F", 3, T, 5, "hre", "b2", "none")], "chain", "PP") for k, (sz, T) in PPSRC.items()}


def pp_slips(byn, cfg, pcap):
    srcs = [k for k in cfg if k in byn]
    sl = R14.collect2(byn, {k: cfg[k] for k in srcs}, srcs, R14.pr_scale("PP", 1.0))
    return Z.cap_select(sl, set(srcs), (pcap, 5, 12))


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
    cfg = pp_cfg()
    books["PPCORE"] = [(x, PPW[x["set"]]) for x in pp_slips(pp_recs(cfg, list(cfg)), cfg, PP_PLAYER_CAP) if nonpo[x["di"]]]
    want = set(DATES); built = collections.OrderedDict()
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
                built.setdefault(b, []).append(dict(w=w, size=size, kind=kind, legs=legs))
                print("BOOK|" + json.dumps(dict(d=d, book=b, k=k, src=x["set"], w=w, size=size, kind=kind, legs=legs)), flush=True)
    if WRITE: write(built)


UD_BOOKS_HOLD = True   # 2026-12-22: Underdog lower_payout history was mispriced (SEASON_BAR_P4); no UD book is written until re-graded on clean prices
UD_DAY_SLIPS, UD_UNIT, PP_STAKE = 5, 0.3, 0.1   # day cap 5 slips = the earlier 1.5u at 0.3u a slip ($10 at the $2 flat stake)
def lkey(legs): return tuple(sorted((str(l["pid"]), l["prop"], l["side"], float(l["line"])) for l in legs))


def write(built):
    import psycopg
    import final_slips_build as B
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    d = D; today = B.pt_today(conn)
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    why = B.guards(conn, d, bt, today)
    age = conn.execute("select extract(epoch from (now()-%s))/3600", (bt,)).fetchone()[0]
    if age > float(os.environ.get("MAXAGEH", "6")): why.append(f"board stale age_h={age:.1f}")
    if why and not (DRY and os.environ.get("FORCE")):   # books are never backfilled
        print(f"BOOKW|{d}|SKIP guard: " + "; ".join(why)); return
    have = conn.execute("select app, cand, legs, stake, payout_note from nba_score.final_slips where game_date=%s", (d,)).fetchall()
    if any(r[1].startswith("BK") for r in have) and not DRY: print(f"BOOKW|{d}|books already logged (first snapshot wins)"); return
    prim = [(r[1], r[2], float(r[3])) for r in have if r[0] == "underdog" and str(r[4]).startswith("PRIMARY") and not r[1].startswith("X2_")]
    if not prim:   # nothing stored (dry date / builder made none): the builder's own plan, so the cap and the share rule see the same primary slips
        rows, _ = B.plan(conn, d, bt, log=lambda *a: None)
        prim = [(c, legs, float(st)) for n, app, c, sk, legs, note, st in rows if app == "underdog" and note.startswith("PRIMARY")]
    pk = {}
    for c, legs, st in prim: pk.setdefault(lkey(legs), (set(str(l["pid"]) for l in legs), st, c))
    names = B.names_map(conn); ev = B.event_index(conn, d); ppr, _ = B.pp_run(conn, bt)
    info = {}
    for app in ("underdog", "prizepicks"):
        for pid, prop, side, line, lt, mult, hre in conn.execute("""select distinct on (replace(player_id,'nba_',''), prop, side, line) replace(player_id,'nba_',''), prop, side, line, line_type, mult, hit_rate_est
                from nba_score.board_roi where app=%s and game_date=%s order by replace(player_id,'nba_',''), prop, side, line, (line_type='regular') desc, built_at desc""", (app, d)).fetchall():
            info[(app, pid, prop, side, float(line))] = (lt, None if mult is None else float(mult), None if hre is None else float(hre))
    st = collections.Counter()

    def legs_of(app, s):
        out = []
        for l in s["legs"]:
            lt, mult, hre = info[(app, str(l["pid"]), l["prop"], l["side"], float(l["line"]))]
            out.append(dict(l, pid=str(l["pid"]), lt=lt, mult=mult, hre=hre))
        if len({l["team"] for l in out}) < 2: st[f"{app}_dropped_one_team"] += 1; return None
        if any(l["lt"] in ("goblin", "demon") for l in out): st[f"{app}_dropped_goblin_demon"] += 1; return None
        return out

    uniq = collections.OrderedDict()
    for b in ("P4", "CAP6", "CAP10"):
        for s in built.get(b, []):
            u = uniq.setdefault(lkey(s["legs"]), dict(s, books=[], w=0)); u["books"].append(b); u["w"] = max(u["w"], s["w"])
    acc = [v[0] for v in pk.values()]; keep = []
    for key, s in uniq.items():
        if key in pk: st["ud_same_as_primary"] += 1; print(f"BOOKW|{d}|same slip as primary {pk[key][2]} (books {'+'.join(s['books'])}), not written twice"); continue
        ps = set(str(l["pid"]) for l in s["legs"])
        if any(len(ps & a) > 1 for a in acc): st["ud_dropped_share2"] += 1; continue
        legs = legs_of("underdog", s)
        if legs is None: continue
        acc.append(ps); keep.append((s, legs))
    if UD_BOOKS_HOLD:
        print(f"BOOKW|{d}|UD books HELD until re-graded on clean prices: {len(keep)} slips not written"); st["ud_held"] = len(keep); keep = []
    room = max(0, UD_DAY_SLIPS - len(pk))
    print(f"BOOKW|{d}|UD day cap {UD_DAY_SLIPS} slips: primary {len(pk)}, room {room}, compliant book slips {len(keep)}")
    out = []
    for i, (s, legs) in enumerate(keep):
        if i >= room: st["ud_no_room_under_cap"] += 1; print(f"BOOKW|{d}|over the UD cap, not written: books={'+'.join(s['books'])} " + ",".join(f"{l['side']}.{l['prop']}:{l['pid']}@{l['line']}" for l in legs)); continue
        out.append(("underdog", f"BKUD_{len(out) + 1}", s, legs, round(UD_UNIT * s["w"], 3), s["books"]))
    n = 0; used = collections.Counter()
    for s in built.get("PPCORE", []):
        legs = legs_of("prizepicks", s)
        if legs is None: continue
        if not ppr or any(l["lt"] != "regular" or B.pp_kind(ppr, names.get(l["pid"]), l["prop"], l["line"]) != "standard" for l in legs): st["pp_dropped_not_standard_on_pp_board"] += 1; continue
        if any(used[l["pid"]] >= PP_PLAYER_CAP for l in legs): st["pp_dropped_player_cap"] += 1; continue
        used.update(l["pid"] for l in legs)
        n += 1; out.append(("prizepicks", f"BKPP_{n}", s, legs, PP_STAKE, ["PPCORE"]))
    if not DRY: B.ensure(conn)
    for app, cand, s, legs, stake, bk in out:
        for l in legs: B.enrich(l, app, d, names, ev, ppr)
        struct = ("F" if s["kind"] == "F" else "S") + str(len(legs))
        note = f"PLAY/BOOK books={'+'.join(bk)} w={s['w']}" + (" BACKFILL" if d != today else "")
        ins = "DRY" if DRY else "logged=" + str(conn.execute("""insert into nba_score.final_slips(game_date,app,cand,structure,legs,payout_note,board_built_at,stake)
            values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", (d, app, cand, struct, json.dumps(legs), note, bt, stake)).rowcount)
        print(f"BOOKW|{d}|{app}|{cand}|{struct}|{'+'.join(bk)}|stake={stake}|{ins}|" + ",".join(f"{l['side']}.{l['prop']}:{l['pid']}@{l['line']}" for l in legs))
    print(f"BOOKW|{d}|per_book_built=" + json.dumps({b: len(v) for b, v in built.items()}))
    print(f"BOOKW|{d}|written=" + json.dumps(dict(collections.Counter(o[0] for o in out))) + f"|dry={int(DRY)}|notes={json.dumps(dict(st))}")


if __name__ == "__main__": main()
