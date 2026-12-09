"""LL0 history replay + validation. Default = DRY RUN: applies baseline_mix_layer.apply_ll0 to nba_score.baseline_history_v2 (period FULL) per prop and prints the log-loss delta
(x1e-4, negative = better) per season for rungs |offset|<=2 (must equal the grid study) and for far rungs |offset|>2, both sides. outcome = stat > line from the game log.
BM_APPLY=1 writes: adds column p_pre_ll0 (the untouched value, set once) and updates p_more / p_less in place for rows of the listed props (only rows whose month has coefficients).
BM_INVERT=1 restores p_more/p_less from p_pre_ll0 and clears it (exact undo). env BM_PROPS."""
import os, sys, time, numpy as np, pandas as pd, psycopg
sys.path.insert(0, "nba")
import baseline_mix_layer as L

PROPS = [p for p in os.environ.get("BM_PROPS", "blocks").split(",") if p in L.COL or p in L.COMP]
APPLY = os.environ.get("BM_APPLY", "0") == "1"; INVERT = os.environ.get("BM_INVERT", "0") == "1"
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
gl = L.load_log(conn)


def llv(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


if INVERT:
    with conn.cursor() as cc:
        for prop in PROPS:
            cc.execute("UPDATE nba_score.baseline_history_v2 SET p_more=p_pre_ll0, p_less=1-p_pre_ll0, p_pre_ll0=NULL WHERE prop=%s AND p_pre_ll0 IS NOT NULL", (prop,))
            print("BMA|%s|restored %d" % (prop, cc.rowcount), flush=True)
    print("BMA|DONE"); sys.exit(0)

for prop in PROPS:
    tp = time.time()
    if prop in L.COMP:
        gl["_stat"] = L.COMP[prop][1](gl); stat = "_stat"
    else:
        stat = L.COL[prop]
    df = pd.read_sql("select player_id::text player_id, game_id::text game_id, game_date::date game_date, prop, ladder_offset, line::float line, anchor::float anchor, proj_min::float proj_min, rate36::float rate36, p_more::float p_more from nba_score.baseline_history_v2 where period='FULL' and prop=%s and p_more is not null" + ("" if prop in L.COMP else " and proj_min is not null and rate36 is not null"), conn, params=(prop,))
    # always start from the UNLAYERED value (p_pre_ll0 if a previous apply stored it)
    try:
        pre = pd.read_sql("select player_id::text player_id, game_id::text game_id, ladder_offset, p_pre_ll0::float p0 from nba_score.baseline_history_v2 where period='FULL' and prop=%s and p_pre_ll0 is not null", conn, params=(prop,))
        if len(pre):
            df = df.merge(pre, on=["player_id", "game_id", "ladder_offset"], how="left"); df["p_more"] = df["p0"].fillna(df["p_more"]); df = df.drop(columns=["p0"])
    except Exception: pass
    ctx = None
    if prop in L.COMP:
        cps = [c for c, _m in L.COMP[prop][0]]
        ctx = pd.read_sql("select prop, player_id::text player_id, game_id::text game_id, proj_min::float proj_min, rate36::float rate36 from nba_score.baseline_history_v2 where period='FULL' and ladder_offset=0 and prop = any(%s) and proj_min is not null and rate36 is not null", conn, params=(cps,))
    new = L.apply_ll0(df, conn, gl, ctx=ctx)
    y = gl[["pid", "gid", stat]].rename(columns={"pid": "player_id", "gid": "game_id", stat: "y"})
    m = df[["player_id", "game_id"]].assign(i=np.arange(len(df))).merge(y, on=["player_id", "game_id"], how="left")
    yv = m.sort_values("i")["y"].values
    ok = ~np.isnan(yv) & ~np.isnan(new["ll0_x"].values)
    ov = (yv > df["line"].values).astype(float)
    gd = df["game_date"].astype(str).values; seas = np.where(gd < "2025-09-01", 0, np.where(gd < "2026-09-01", 1, 2))
    near = np.abs(df["ladder_offset"].values) <= 2
    def delta(mask):
        r = []
        for s in range(3):
            k = mask & ok & (seas == s)
            if k.sum() < 500: r.append(float("nan")); continue
            p0 = df["p_more"].values[k]; p1 = new["p_more"].values[k]; o = ov[k]
            l0 = np.concatenate([llv(p0, o), llv(1 - p0, 1 - o)]).mean(); l1 = np.concatenate([llv(p1, o), llv(1 - p1, 1 - o)]).mean()
            r.append((l1 - l0) * 1e4)
        return r
    a = delta(near); b = delta(~near)
    # DIAGNOSTIC vs grid: restrict to legs of games that have an offset-0 row (grid universe) and, separately, to the complement
    k0set = set(zip(df.loc[df["ladder_offset"] == 0, "player_id"], df.loc[df["ladder_offset"] == 0, "game_id"]))
    has0 = np.array([(a_, b_) in k0set for a_, b_ in zip(df["player_id"], df["game_id"])])
    a0 = delta(near & has0); a1 = delta(near & ~has0)
    print("BMA|%s|DIAG near&has0: %+.2f %+.2f %+.2f (n=%d) | near&no0: %+.2f %+.2f %+.2f (n=%d)" % (prop, *a0, int((near & has0 & ok).sum()), *a1, int((near & ~has0 & ok).sum())), flush=True)
    print("BMA|%s|near(|off|<=2) 24-25=%+.2f 25-26=%+.2f 26-27=%+.2f|far(|off|>2) 24-25=%+.2f 25-26=%+.2f 26-27=%+.2f|rows=%d changed=%d|%ds" % (prop, *a, *b, len(df), int(ok.sum()), time.time() - tp), flush=True)
    if APPLY:
        chg = new[~np.isnan(new["ll0_x"])]
        with conn.cursor() as cc:
            cc.execute("ALTER TABLE nba_score.baseline_history_v2 ADD COLUMN IF NOT EXISTS p_pre_ll0 float8")
            cc.execute("CREATE TEMP TABLE _ll0 (player_id text, game_id text, ladder_offset int, p_new float8, p_old float8) ON COMMIT PRESERVE ROWS")
            with cc.copy("COPY _ll0 FROM STDIN") as cp:
                for r in zip(chg["player_id"], chg["game_id"], chg["ladder_offset"], chg["p_more"], df.loc[chg.index, "p_more"]): cp.write_row(r)
            cc.execute("UPDATE nba_score.baseline_history_v2 b SET p_pre_ll0=COALESCE(b.p_pre_ll0, t.p_old), p_more=t.p_new, p_less=1-t.p_new FROM _ll0 t WHERE b.prop=%s AND b.period='FULL' AND b.player_id::text=t.player_id AND b.game_id::text=t.game_id AND b.ladder_offset=t.ladder_offset", (prop,))
            print("BMA|%s|updated %d" % (prop, cc.rowcount), flush=True)
            cc.execute("DROP TABLE _ll0")
print("BMA|DONE", flush=True)
