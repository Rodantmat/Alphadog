#!/usr/bin/env python3
"""
X2 BASELINE V2 runner. One code path (x2_bv2_core) for history and live. Writes ONLY nba_research.x2_baseline_v2* objects.
env STAGE = history  rebuild every date with the current formula version (staged, then swapped in one transaction)
            auto     what the workflow runs: decides by itself what is due (CORE, DAY, catch-up of missing days) and exits in seconds when nothing is
            live     DATE=YYYY-MM-DD LAYER=C|D|CD, exactly the auto build for one date; DRY=1 compares with the stored rows and writes nothing
            refit_check  MONTH=YYYY-MM, fits that month's bundle again without any later data and compares it with the stored one
    PURGE=1 (with DRY=1): every result dated on or after DATE is deleted from the inputs in memory before anything is computed (leak test)
"""
import json, os, sys, time, traceback
import numpy as np, pandas as pd
import x2_bv2_core as X

E = os.environ.get; STAGE = E("STAGE", "auto"); T = "nba_research.x2_baseline_v2"; R = T + "_rows"; SHA = (E("GITHUB_SHA") or "")[:12]
NEED = pd.Timestamp("2024-10-01"); M0 = pd.Period("2023-12", "M")

DDL = f"""
CREATE TABLE IF NOT EXISTS {R} (game_date date NOT NULL, layer "char" NOT NULL, player_id int NOT NULL, game_id int NOT NULL, team_id int NOT NULL, opp_id int NOT NULL, home boolean, src smallint, status "char",
  exp_out boolean, missed smallint, p_play real, exp_min real, min_q10 real, min_q90 real, min_sd real, mean real[] NOT NULL, phi smallint[] NOT NULL, formula_version text NOT NULL, cut_at timestamptz, built_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (game_date, layer, player_id, game_id));
CREATE TABLE IF NOT EXISTS {T}_models (formula_version text, month date, bundle bytea NOT NULL, n_train int, fitted_at timestamptz DEFAULT now(), code_sha text, PRIMARY KEY (formula_version, month));
CREATE TABLE IF NOT EXISTS {T}_maps (formula_version text, month date, layer "char", prop_id smallint, cuts real[], g real[], PRIMARY KEY (formula_version, month, layer, prop_id));
CREATE TABLE IF NOT EXISTS {T}_props (prop_id smallint PRIMARY KEY, prop text UNIQUE, stat text, period text, dist text);
CREATE TABLE IF NOT EXISTS {T}_alias (app_prop text PRIMARY KEY, prop text NOT NULL);
CREATE TABLE IF NOT EXISTS {T}_listing (game_date date, team_id int, player_id int, status "char", report_ts timestamptz, PRIMARY KEY (game_date, team_id, player_id));
CREATE TABLE IF NOT EXISTS {T}_runs (run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, started_at timestamptz DEFAULT now(), game_date date, stage text, trigger text, status text, rows int, duration_s real, formula_version text, cut_at timestamptz,
  report_ts timestamptz, info jsonb, error text, github_run_id text);
"""
FN = r"""
CREATE OR REPLACE FUNCTION nba_research.x2_bv2_gammp(a float8, x float8) RETURNS float8 LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE AS $f$
DECLARE s float8; d float8; ap float8; b float8; c float8; h float8; an float8; i int;
BEGIN
  IF x <= 0 THEN RETURN 0; END IF;
  IF x < a + 1 THEN ap := a; s := 1/a; d := s;
    FOR i IN 1..2000 LOOP ap := ap + 1; d := d * x / ap; s := s + d; EXIT WHEN abs(d) < abs(s) * 1e-15; END LOOP; RETURN s * exp(-x + a * ln(x) - lgamma(a));
  END IF;
  b := x + 1 - a; c := 1e300; d := 1 / b; h := d;
  FOR i IN 1..2000 LOOP an := -i * (i - a); b := b + 2; d := an * d + b; IF abs(d) < 1e-300 THEN d := 1e-300; END IF; c := b + an / c; IF abs(c) < 1e-300 THEN c := 1e-300; END IF; d := 1 / d; h := h * d * c; EXIT WHEN abs(d * c - 1) < 1e-15; END LOOP;
  RETURN 1 - exp(-x + a * ln(x) - lgamma(a)) * h;
END $f$;
CREATE OR REPLACE FUNCTION nba_research.x2_bv2_gmap(u float8, g real[]) RETURNS float8 LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $f$
  SELECT CASE WHEN g IS NULL THEN least(greatest(u,0),1) ELSE (SELECT g[i+1]::float8 * (1 - (x - i)) + g[i+2]::float8 * (x - i) FROM (SELECT x, least(floor(x)::int, 49) i FROM (SELECT least(greatest(u,0),1) * 50 x) a) b) END $f$;
-- probabilities at ANY line: array {over, under, push}. dist nb = negative binomial (mean, variance/mean), gamma, bern = Bernoulli, bb4 = beta-binomial over 4 quarters. g = 51-point calibration map
CREATE OR REPLACE FUNCTION nba_research.x2_bv2_px(dist text, mean float8, phi float8, line float8, g real[]) RETURNS float8[] LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE AS $f$
DECLARE k int; j int; r float8; ph float8; t float8; f float8 := 0; f1 float8 := 0; mu float8 := greatest(mean, 0.003); whole boolean; a float8; b float8; s float8;
BEGIN
  IF mean IS NULL OR line IS NULL THEN RETURN NULL; END IF;
  IF dist = 'gamma' THEN f := CASE WHEN line <= 0 THEN 0 ELSE nba_research.x2_bv2_gammp(mu / phi, line / phi) END; f := nba_research.x2_bv2_gmap(f, g); RETURN ARRAY[1 - f, f, 0]; END IF;
  whole := abs(line - round(line::numeric)::float8) < 1e-6; k := floor(line + 1e-6)::int;
  IF dist = 'bern' THEN f := CASE WHEN k < 0 THEN 0 WHEN k >= 1 THEN 1 ELSE 1 - least(mu, 0.999) END; f1 := CASE WHEN k - 1 < 0 THEN 0 WHEN k - 1 >= 1 THEN 1 ELSE 1 - least(mu, 0.999) END; IF NOT whole THEN f1 := f; END IF; RETURN ARRAY[1 - f, f1, f - f1]; END IF;
  IF dist = 'bb4' THEN
    a := least(greatest(mu / 4, 0.002), 0.998); s := 1 / least(greatest(phi, 0.01), 0.95) - 1; b := (1 - a) * s; a := a * s;
    t := (b * (b+1) * (b+2) * (b+3)) / (s * (s+1) * (s+2) * (s+3));
    FOR j IN 0..least(k, 4) LOOP f1 := f; f := f + t; t := t * (4 - j) / (j + 1) * (a + j) / nullif(b + 3 - j, 0); END LOOP; IF k >= 4 THEN f := 1; END IF; IF k > 4 THEN f1 := 1; END IF; IF k < 0 THEN f := 0; END IF;
  ELSE
    ph := greatest(phi, 1.02); r := mu / (ph - 1); t := exp(-r * ln(ph));
    FOR j IN 0..k LOOP f1 := f; f := f + t; t := t * (j + r) / (j + 1) * (1 - 1 / ph); END LOOP;
  END IF;
  f := nba_research.x2_bv2_gmap(f, g); f1 := CASE WHEN whole THEN nba_research.x2_bv2_gmap(f1, g) ELSE f END; RETURN ARRAY[1 - f, f1, f - f1];
END $f$;
CREATE OR REPLACE VIEW nba_research.x2_baseline_v2_v AS
SELECT b.game_date, b.layer, b.player_id, b.game_id, b.team_id, b.opp_id, b.home, b.status, b.exp_out, b.src, b.missed, b.p_play, b.exp_min, b.min_q10, b.min_q90, p.prop_id, p.prop, p.stat, p.period, p.dist, b.mean[p.prop_id + 1] AS mean, b.phi[p.prop_id + 1] / 1000.0::float8 AS phi,
  c.g[1 + 51 * ((b.mean[p.prop_id + 1] > c.cuts[1])::int + (b.mean[p.prop_id + 1] > c.cuts[2])::int + (b.mean[p.prop_id + 1] > c.cuts[3])::int + (b.mean[p.prop_id + 1] > c.cuts[4])::int) : 51 * (1 + (b.mean[p.prop_id + 1] > c.cuts[1])::int + (b.mean[p.prop_id + 1] > c.cuts[2])::int + (b.mean[p.prop_id + 1] > c.cuts[3])::int + (b.mean[p.prop_id + 1] > c.cuts[4])::int)] AS g,
  b.formula_version, b.cut_at, b.built_at
FROM nba_research.x2_baseline_v2_rows b CROSS JOIN nba_research.x2_baseline_v2_props p
LEFT JOIN nba_research.x2_baseline_v2_maps c ON c.formula_version = b.formula_version AND c.month = date_trunc('month', b.game_date)::date AND c.layer = b.layer AND c.prop_id = p.prop_id;
-- compatibility views in the layout of the prototype (x2_base2 / x2_base2_cal), CORE layer; abs_* = DAY layer. Read by nba/research_x2_forward.py
CREATE OR REPLACE FUNCTION nba_research.x2_bv2_phi(p smallint[]) RETURNS real[] LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $f$ SELECT array_agg((v / 1000.0)::real ORDER BY o) FROM unnest(p) WITH ORDINALITY z(v, o) $f$;
CREATE OR REPLACE VIEW nba_research.x2_baseline_v2 AS
SELECT b.game_date, b.player_id, b.game_id, b.src <> 3 AS asof_universe, b.exp_min, b.mean, nba_research.x2_bv2_phi(b.phi) AS phi, a.exp_min AS abs_exp_min, a.mean AS abs_mean, nba_research.x2_bv2_phi(a.phi) AS abs_phi, a.exp_out, b.formula_version, b.built_at
FROM nba_research.x2_baseline_v2_rows b LEFT JOIN nba_research.x2_baseline_v2_rows a ON a.game_date = b.game_date AND a.layer = 'D' AND a.player_id = b.player_id AND a.game_id = b.game_id WHERE b.layer = 'C';
CREATE OR REPLACE VIEW nba_research.x2_baseline_v2_cal AS
SELECT prop_id, to_char(month, 'YYYY-MM') AS month, k::smallint AS mu_bin, CASE WHEN k = 0 THEN 0::real ELSE cuts[k] END AS mu_from, g[51 * k + 1 : 51 * k + 51] AS g FROM nba_research.x2_baseline_v2_maps CROSS JOIN generate_series(0, 4) k
WHERE layer = 'C' AND formula_version = (SELECT formula_version FROM nba_research.x2_baseline_v2_rows LIMIT 1);
-- price one board line. p_prop = our prop name or any app name in x2_baseline_v2_alias
CREATE OR REPLACE FUNCTION nba_research.x2_bv2_price(p_date date, p_layer "char", p_player int, p_prop text, p_line float8) RETURNS TABLE (p_over float8, p_under float8, p_push float8, mean real, exp_min real, exp_out boolean) LANGUAGE sql STABLE AS $f$
  SELECT x[1], x[2], x[3], mean, exp_min, exp_out FROM (SELECT nba_research.x2_bv2_px(v.dist, v.mean::float8, v.phi, p_line, v.g) x, v.mean, v.exp_min, v.exp_out FROM nba_research.x2_baseline_v2_v v
    WHERE v.game_date = p_date AND v.layer = p_layer AND v.player_id = p_player AND v.prop = coalesce((SELECT a.prop FROM nba_research.x2_baseline_v2_alias a WHERE a.app_prop = p_prop), p_prop) ORDER BY (coalesce(v.status, '') = 'X') LIMIT 1) z $f$;   -- one row: a player listed by a new team today is priced for the new team
"""
AL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl", "blocks": "blk", "turnovers": "tov", "two_pointers_attempted": "fg2a", "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m",
      "personal_fouls": "pf", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "fantasy_points": "fantasy", "fantasy_score": "fantasy", "double_double": "dd", "to_record_a_double_double": "dd", "triple_double": "td", "to_record_a_triple_double": "td",
      "quarters_with_3+_points": "qtr3", "quarters_with_5+_points": "qtr5", "1h_pts_+_rebs_+_asts": "pra_h1"}

def setup(c):
    for z in DDL.split(";\n"):
        if z.strip(): c.execute(z)
    c.execute(FN)
    if c.execute(f"SELECT count(*) FROM {T}_props").fetchone()[0] != len(X.PROPS):
        with c.transaction(), c.cursor() as cur:
            cur.execute(f"DELETE FROM {T}_props"); cur.execute(f"DELETE FROM {T}_alias")
            for p, i in X.PID.items(): st, _, pe = p.partition("_"); cur.execute(f"INSERT INTO {T}_props VALUES (%s,%s,%s,%s,%s)", (i, p, st, pe or "full", X.DIST[p]))
            a = dict(AL)
            for k, v in list(a.items()):
                if v in X.BASE + list(X.CW): a.update({f"{k}_{q}": f"{v}_{q}" for q in X.PERIODS})
            for k, v in a.items(): cur.execute(f"INSERT INTO {T}_alias VALUES (%s,%s) ON CONFLICT DO NOTHING", (k, v))

def note(c, **k):
    k = dict(formula_version=X.VERSION, github_run_id=E("GITHUB_RUN_ID"), trigger=E("TRIGGER", "manual"), **k); k["info"] = json.dumps(k.get("info") or {}, default=str)
    c.execute(f"INSERT INTO {T}_runs ({','.join(k)}) VALUES ({','.join(['%s'] * len(k))})", list(k.values())); X.log("RUN LOG", {a: b for a, b in k.items() if a != "error"})

# ------------------------------------------------------------------ store
def cols(rows, layer, o, PH, b, fx, status, cuts):
    lo, hi, sd = X.minq(b["Cd" if layer == "C" else "Dd"], fx, o["mp"]); f = lambda v: np.asarray(v, np.float32)
    return dict(d=rows.d.values, layer=layer, pid=rows.pid.values, gid=rows.gid.values, tid=rows.tid.values, opp=rows.opp.values, home=rows.home.values, src=rows.src.values, status=np.where(status == "", "-", status) if layer == "D" else None,
                missed=np.minimum(np.nan_to_num(fx["F"].missed.values, nan=-1), 99).astype(int), nums=np.column_stack([f(o["pp"]), f(o["mp"]), f(lo), f(hi), f(sd)]), mean=np.column_stack([f(o["MU"][s]) for s in X.PROPS]), phi=np.column_stack([np.round(X.q3(PH[s]) * 1000) for s in X.PROPS]).astype(int), cuts=cuts)
def keep(z):
    """CORE stores src 1, 2, 4; DAY also 5 (first listed today). Helper rows (9) are never stored."""
    m = np.isin(z["src"], [1, 2, 4] if z["layer"] == "C" else [1, 2, 4, 5]); return {k: v[m] if isinstance(v, np.ndarray) else v for k, v in z.items()}
def check(z):
    bad = int((~np.isfinite(z["mean"])).sum() + (~np.isfinite(z["nums"])).sum()); assert bad == 0, f"{bad} non-finite values"; assert (z["mean"] >= 0).all()
def write(c, z, table):
    check(z); D = pd.to_datetime(pd.Series(z["d"])).dt.strftime("%Y-%m-%d").values; n = len(D)
    with c.cursor() as cur, cur.copy(f"COPY {table} (game_date,layer,player_id,game_id,team_id,opp_id,home,src,status,exp_out,missed,p_play,exp_min,min_q10,min_q90,min_sd,mean,phi,formula_version,cut_at) FROM STDIN") as cp:
        for i in range(n):
            s = z["status"][i] if z["status"] is not None else None; cut = z["cuts"].get(pd.Timestamp(z["d"][i])) if z["layer"] == "D" else None
            cp.write("\t".join([D[i], z["layer"], str(z["pid"][i]), str(z["gid"][i]), str(z["tid"][i]), str(z["opp"][i]), "t" if z["home"][i] else "f", str(z["src"][i]), s or "\\N", "\\N" if s is None else "t" if s in "ODX" else "f", str(z["missed"][i]),
                *[f"{v:.9g}" for v in z["nums"][i]], "{" + ",".join(f"{v:.9g}" for v in z["mean"][i]) + "}", "{" + ",".join(map(str, z["phi"][i])) + "}", X.VERSION, cut.isoformat() if cut is not None else "\\N"]) + "\n")
    return n
def save_bundle(c, m, b, n):
    m = str(m.start_time.date())
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"INSERT INTO {T}_models (formula_version,month,bundle,n_train,code_sha) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (formula_version,month) DO UPDATE SET bundle=EXCLUDED.bundle,n_train=EXCLUDED.n_train,code_sha=EXCLUDED.code_sha,fitted_at=now()", (X.VERSION, m, X.pack(b), n, SHA))
        cur.execute(f"DELETE FROM {T}_maps WHERE formula_version=%s AND month=%s", (X.VERSION, m))
        with cur.copy(f"COPY {T}_maps FROM STDIN") as cp:
            for l, k in (("C", "Cd"), ("D", "Dd")):
                for s, v in b[k]["cal"].items():
                    if v: cp.write_row((X.VERSION, m, l, X.PID[s], "{" + ",".join(f"{x:.9g}" for x in v[0]) + "}", "{" + ",".join(f"{x:.9g}" for r in v[1] for x in r) + "}"))
def bundles(c, months=None):
    w = "" if months is None else " AND month IN (" + ",".join(f"'{m.start_time.date()}'" for m in months) + ")"
    return {pd.Period(str(m)[:7], "M"): X.unpack(b) for m, b in c.execute(f"SELECT month, bundle FROM {T}_models WHERE formula_version=%s{w} ORDER BY month", (X.VERSION,)).fetchall()}

def get_listings(c, raw, upto, today=None, extra=None, rebuild=False, store=True):
    """injury-report lines as of each cut-off for every slate date before `upto` (and for `today` when given, always read again from the reports). Dates already worked out come from {T}_listing."""
    dts = sorted({pd.Timestamp(d) for d in list(raw["t"].d) + list(raw["s"].d) if NEED <= d < upto}); cuts = X.cutoffs(raw, dts + ([today] if today is not None else []))
    z = pd.DataFrame(c.execute(f"SELECT game_date, team_id, player_id, status::text, report_ts FROM {T}_listing WHERE game_date < %s", (upto,)).fetchall() if not rebuild else [], columns=["d", "tid", "pid", "s", "ts"]); z["d"] = pd.to_datetime(z.d); z["ts"] = pd.to_datetime(z.ts, utc=True)
    have = set(z.d); need = [d for d in dts if d not in have] + ([today] if today is not None else []); names = X.load_names(c) if need else {}; L = [z]
    for m in sorted({d.to_period("M") for d in need}):
        k = [d for d in need if d.to_period("M") == m]; n = X.listings(X.load_reports(c, min(k), max(k), extra), {d: cuts[d] for d in k}, names)
        if len(n):
            L.append(n)
            if store:
                with c.transaction(), c.cursor() as cur:
                    cur.execute(f"DELETE FROM {T}_listing WHERE game_date = ANY(%s)", ([d.date() for d in sorted(set(n.d))],))
                    with cur.copy(f"COPY {T}_listing FROM STDIN") as cp:
                        for a in n.itertuples(index=False): cp.write_row((a.d.date(), int(a.tid), int(a.pid), a.s, a.ts.to_pydatetime()))
    z = pd.concat([x for x in L if len(x)] or [z], ignore_index=True).sort_values(["d", "tid", "pid"]).reset_index(drop=True); return z.astype({"tid": "int64", "pid": "int64"}), cuts
def day_status(rows, played, lst):
    """report status of every row since 2024-10. 2023-24 has no reports: blank (those rows never train the DAY layer)"""
    s = X.statuses(rows, lst); s[(rows.d < NEED).values] = ""; return s

# ------------------------------------------------------------------ history
def history(c):
    raw = X.load(c); X.log("loaded"); end = raw["t"].d.max() + pd.Timedelta(days=1); lst, cuts = get_listings(c, raw, end, rebuild=True); used = set(lst.d[lst.s == "T"]); X.log("report lines", len(lst), "dates", len(used)); h, t, rows, y, played, FX = X.assemble(raw, lst); stt = day_status(rows, played, lst); X.log("assembled", len(rows), rows.groupby("src").size().to_dict())
    ym = rows.d.dt.to_period("M"); months = [m for m in sorted(ym.unique()) if m >= M0]; B = bundles(c); X.log("bundles already stored", len(B)); S = T + "_stage"
    c.execute(f"DROP TABLE IF EXISTS {S}"); c.execute(f"CREATE TABLE {S} (LIKE {R} INCLUDING DEFAULTS)"); tot = [0]
    def om(m, te, C, Y):
        if m.start_time < NEED: return
        fx = X.sub(FX, te); r = rows[te].reset_index(drop=True); g = lambda P: dict(mp=P["mp"][te], pp=P["pp"][te], MU={s: v[te] for s, v in P["MU"].items()})
        for l, P in (("C", C), ("D", Y)): tot[0] += write(c, keep(cols(r, l, g(P), {s: v[te] for s, v in P["PH"].items()}, B[m], fx, stt[te], cuts)), S)
        X.log("stored", m, tot[0])
    X.walk(rows, y, played, FX, stt, months, B, on_fit=lambda m, b: save_bundle(c, m, b, int((played & (rows.d < m.start_time).values).sum())), on_month=om)
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"TRUNCATE {R}"); cur.execute(f"INSERT INTO {R} SELECT * FROM {S} ORDER BY game_date, layer, team_id, player_id"); cur.execute(f"DELETE FROM {T}_models WHERE formula_version<>%s", (X.VERSION,)); cur.execute(f"DELETE FROM {T}_maps WHERE formula_version<>%s", (X.VERSION,))
    c.execute(f"DROP TABLE {S}"); c.execute(f"ANALYZE {R}"); note(c, stage="history", status="ok", rows=tot[0], duration_s=time.time() - X.T0, info={"months": len(months), "dates": int(rows.d[rows.d >= NEED].nunique()), "report_dates": len(used)})

# ------------------------------------------------------------------ live (also used to replay a past date)
def fresh_reports(D, cut, have):
    """newest report at or before the cut-off straight from the league's PDF archive (P3 loads the database only later). Uses the project's own parser, unchanged."""
    from datetime import timedelta
    from curl_cffi import requests
    import scrape_nba_injury_report as I
    sess = requests.Session(); et = cut.tz_convert("America/New_York").to_pydatetime(); slots = [et.replace(minute=et.minute // 15 * 15, second=0) - timedelta(minutes=15 * i) for i in range(28)]; L = []; sub = set(); need = None
    for s in slots:
        r = I.fetch_snapshot(sess, s.date(), s.hour, s.minute)
        if not r: continue
        z = pd.DataFrame(I.parse_report(I.extract_text(r[1]), "x"))
        if not len(z): continue
        z = z[z.game_date == str(D.date())]; f = r[0].split("Report_")[1]; X.log("report", f, len(z), "rows for", D.date())
        if not len(z): continue
        L.append(pd.DataFrame({"d": z.game_date, "team": z.team, "nm": z.player_name, "s": z.status.str[0], "f": f})); n = set(z.team[z.status == "NOT_YET_SUBMITTED"]); sub |= set(z.team[z.status != "NOT_YET_SUBMITTED"])
        need = n if need is None else need
        if not (need - sub): break
    return pd.concat(L, ignore_index=True) if L else None

def live(c, raw, D, layers, dry=False, trigger_fetch=True):
    t0 = time.time(); D = pd.Timestamp(D); mth = D.to_period("M")
    if E("PURGE") == "1": n0 = len(raw["h"]); gids = set(raw["h"].gid[raw["h"].d >= D]); raw = {**raw, "h": raw["h"][raw["h"].d < D], "p": raw["p"][~raw["p"].gid.isin(gids)]}; X.log("PURGE: removed", n0 - len(raw["h"]), "player-games dated on or after", D.date())
    cut = X.cutoffs(raw, [D])[D]; extra = None
    if "D" in layers:
        got = X.load_reports(c, D, D); got = got[got.ts <= cut] if len(got) else got; age = (cut - got.ts.max()).total_seconds() / 60 if len(got) else 9e9
        if (age > 40 and trigger_fetch and pd.Timestamp.now(tz="UTC") - cut < pd.Timedelta(days=3)) or E("FETCH") == "1": extra = fresh_reports(D, cut, got)
        if E("FETCH") == "1":      # test of the archive path: the lines of the fetched reports alone against the lines from the database
            nm = X.load_names(c); a, b = (X.listings(z, {D: cut}, nm) for z in (X.load_reports(c, "2023-01-01", "2023-01-01", extra), X.load_reports(c, D, D))); sa, sb = (set(zip(z.tid, z.pid, z.s, z.ts.astype(str))) for z in (a, b))
            note(c, game_date=D, stage="fetch_check", status="ok" if sa == sb else "DIFF", rows=len(a), cut_at=cut, info={"fetched": len(a), "database": len(b), "only_fetched": [str(q) for q in sorted(sa - sb)][:10], "only_database": [str(q) for q in sorted(sb - sa)][:10]})
    lst, _ = get_listings(c, raw, D, today=D if "D" in layers else None, extra=extra, store=not dry); cuts = {D: cut}; used = dict(zip(lst.d[lst.s == "T"], lst.ts[lst.s == "T"]))
    if "D" in layers: assert D in used, f"no injury report at or before the cut-off {cut} - DAY not built"
    h, t, rows, y, played, FX = X.assemble(raw, lst, before=D); m = (rows.d == D).values
    if not m.any(): note(c, game_date=D, stage="live-" + layers, status="no_games", rows=0, duration_s=time.time() - t0); return 0
    lag = {"box_last": str(h.d.max().date()), "quarters_last": str(h.d[h.min_q1.notna()].max().date()), "dunks_last": str(h.d[h.dunks.notna()].max().date())}
    B = bundles(c, [mth]); refit = mth not in B; stt = day_status(rows, played, lst)
    if refit:      # first run of a month: fit its bundle with the same walk the history uses
        X.log("no bundle for", mth, "- fitting it"); allB = bundles(c); past = [x for x in sorted(rows.d.dt.to_period("M").unique()) if x >= M0 and x <= mth]
        assert all(x in allB for x in past[:-1]), "earlier bundles are missing: run STAGE=history"
        X.walk(rows, y, played, FX, stt, past, allB, on_fit=lambda a, b: None if dry else save_bundle(c, a, b, int(played.sum()))); B = allB
    fx = X.sub(FX, m); r = rows[m].reset_index(drop=True); stt = stt[m]
    o, ph, od, phd, _ = X.month_predict(B[mth], r, fx, stt, layers); n = 0; res = {}
    for l, a, p in (("C", o, ph), ("D", od, phd)):
        if l not in layers: continue
        z = keep(cols(r, l, a, p, B[mth], fx, stt, cuts)); check(z); assert len(r) >= 9 * r.tid.nunique(), f"only {len(r)} players for {r.tid.nunique()} teams"
        if dry: res[l] = compare(c, D, l, z); n += len(z["pid"]); continue
        with c.transaction(): c.execute(f"DELETE FROM {R} WHERE game_date=%s AND layer=%s", (D, l)); n += write(c, z, R)
    note(c, game_date=D, stage=("replay-" if dry else "live-") + layers, status="ok" if all(v.get("max_abs_diff", 0) == 0 and v.get("rows_only_live", 0) == 0 and v.get("rows_only_stored", 0) == 0 and v.get("status_diff", 0) == 0 for v in res.values()) else "DIFF", rows=n, duration_s=time.time() - t0, cut_at=cuts[D] if "D" in layers else None, report_ts=used.get(D), info={**lag, "refit": refit, "purged": E("PURGE") == "1", "compare": res, "teams": int(r.tid.nunique()), "out": int(np.isin(stt, ["O", "D", "X"]).sum()), "status_counts": pd.Series(stt).value_counts().to_dict()})
    return n

def compare(c, D, l, z):
    s = c.execute(f"SELECT player_id, game_id, src, status, p_play, exp_min, min_q10, min_q90, min_sd, mean, phi FROM {R} WHERE game_date=%s AND layer=%s", (D, l)).fetchall(); S = {(a[0], a[1]): a for a in s}; mx = 0.; nv = 0; ds = 0; miss = 0
    for i in range(len(z["pid"])):
        a = S.pop((int(z["pid"][i]), int(z["gid"][i])), None)
        if a is None: miss += 1; continue
        A = np.concatenate([np.array(a[4:9], np.float32), np.array(a[9], np.float32), np.array(a[10], np.float32)]); B_ = np.concatenate([z["nums"][i], z["mean"][i], z["phi"][i].astype(np.float32)]).astype(np.float32); mx = max(mx, float(np.abs(A.astype(float) - B_.astype(float)).max())); nv += len(A); ds += int(z["status"] is not None and a[3] != z["status"][i])
    return {"rows": len(z["pid"]), "values": nv, "max_abs_diff": mx, "status_diff": ds, "rows_only_live": miss, "rows_only_stored": len(S)}

def refit_check(c, M):
    """fit the bundle of month M again from inputs that hold nothing dated in M or later, and compare it with the stored bundle: determinism and no look-ahead in the fitted part"""
    M = pd.Period(M, "M"); raw = X.load(c); D1 = min(d for d in list(raw["t"].d) + list(raw["s"].d) if d >= M.start_time); g = set(raw["h"].gid[raw["h"].d >= D1]); raw = {**raw, "h": raw["h"][raw["h"].d < D1], "p": raw["p"][~raw["p"].gid.isin(g)]}
    lst, _ = get_listings(c, raw, D1); h, t, rows, y, played, FX = X.assemble(raw, lst, before=D1); stt = day_status(rows, played, lst); B = bundles(c); old = B.pop(M); past = [m for m in sorted(rows.d.dt.to_period("M").unique()) if M0 <= m <= M]; X.walk(rows, y, played, FX, stt, past, B); new = B[M]; diff = []
    def cmp(a, b, p):
        if isinstance(a, dict): [cmp(a[k], b.get(k), p + "/" + k) for k in a]
        elif a != b: diff.append(p)
    for k in ("C", "Cd", "D", "Dd"): cmp(old[k], new[k], k)
    note(c, game_date=D1, stage="refit_check", status="ok" if not diff else "DIFF", rows=len(rows), duration_s=time.time() - X.T0, info={"month": str(M), "last_input_date": str(h.d.max().date()), "parts_that_differ": diff[:40], "n_differ": len(diff)})

# ------------------------------------------------------------------ auto: what is due now
def auto(c):
    now = pd.Timestamp(E("NOW"), tz="UTC") if E("NOW") else pd.Timestamp.now(tz="UTC"); D = pd.Timestamp(now.tz_convert("America/Los_Angeles").date()); done = {(str(a), b) for a, b in c.execute(f"SELECT game_date, layer::text FROM {R} WHERE game_date > %s::date - 9 AND formula_version=%s GROUP BY 1,2", (D, X.VERSION)).fetchall()}
    busy = c.execute("SELECT string_agg(pipeline,',') FROM nba_control.pipeline_runs WHERE status='claimed' AND finished_at IS NULL AND claimed_at > now() - interval '3 hours'").fetchone()[0]
    sl = X.q(c, f"SELECT game_date d, game_id::bigint gid, game_datetime_utc tip FROM nba_calendar.slate_games WHERE game_date BETWEEN '{D.date()}'::date - 8 AND '{D.date()}'::date + 8"); sl["d"] = pd.to_datetime(sl.d); cut = X.cutoffs({"s": sl, "t": pd.DataFrame({"gid": [], "d": pd.to_datetime([])}), "sg": pd.DataFrame({"gid": [], "tip": []})}, sorted(sl.d.unique()))
    boxed = {a for a, in c.execute("SELECT DISTINCT game_id::bigint FROM nba_team.team_game_log WHERE game_date > %s::date - 9", (D,)).fetchall()} | {a for a, in c.execute("SELECT DISTINCT game_id::bigint FROM nba_team.team_game_log_postseason WHERE game_date > %s::date - 9", (D,)).fetchall()}
    p3 = c.execute("SELECT max(p3) FROM nba_control.scheduler_plan WHERE run_key=%s", (D,)).fetchone()[0]; p3 = pd.Timestamp(p3) if p3 else None; p3done = c.execute("SELECT count(*) FROM nba_control.pipeline_runs WHERE pipeline='P3' AND run_key=%s AND finished_at IS NOT NULL", (D,)).fetchone()[0] > 0
    # CORE of the next slate is due as soon as no game is left to be played before it (off days, and the night before an early tip once every game is final)
    nxt = sl.d[sl.d > D].min(); left = sl[(sl.d <= D) & ~sl.gid.isin(boxed)]; sl = sl[(sl.d <= D) | ((sl.d == nxt) & (len(left) == 0))]; first = sl.groupby("d").tip.min(); due = []
    for d in sorted(sl.d.unique()):
        d = pd.Timestamp(d); L = "".join(l for l in "CD" if (str(d.date()), l) not in done and (l == "C" or now >= cut[d]))
        if L: due.append((d, L))
    info = {"due": [(str(a.date()), b) for a, b in due], "busy": busy, "games_today": int((sl.d == D).sum()), "p3": str(p3), "first_tips": {str(a.date()): str(b) for a, b in first.items() if a >= D}}; X.log(info)
    if not due: X.log("nothing due" if (sl.d == D).any() else "no games today"); note(c, game_date=D, stage="auto", status="nothing_due" if (sl.d >= D).any() else "no_games", rows=0, duration_s=time.time() - X.T0, info=info); return
    t1 = time.time(); q_ = "SELECT string_agg(pipeline,',') FROM nba_control.pipeline_runs WHERE status='claimed' AND finished_at IS NULL AND claimed_at > now() - interval '3 hours'"
    late = lambda: p3 is not None and not p3done and pd.Timedelta(0) <= p3 - pd.Timestamp.now(tz="UTC") < pd.Timedelta(minutes=4)
    while busy and time.time() - t1 < 900 and not late() and not E("NOW"): X.log("waiting for", busy); time.sleep(45); busy = c.execute(q_).fetchone()[0]     # early slates: P2B may still be running when the DAY cut-off passes
    now = now if E("NOW") else pd.Timestamp.now(tz="UTC")
    if busy: note(c, game_date=D, stage="auto", status="deferred_pipeline_running", rows=0, duration_s=time.time() - X.T0, info=info); return
    if p3 is not None and not p3done and pd.Timedelta(0) <= p3 - now < pd.Timedelta(minutes=4): note(c, game_date=D, stage="auto", status="deferred_p3_about_to_start", rows=0, duration_s=time.time() - X.T0, info=info); return
    miss = sl[(sl.d < D) & ~sl.gid.isin(boxed)]
    if len(miss): note(c, game_date=D, stage="auto", status="deferred_box_scores_missing", rows=0, duration_s=time.time() - X.T0, info={**info, "missing_games": miss.gid.tolist()[:20]}); raise SystemExit(f"box scores missing for {len(miss)} finished games - CORE would not be as good as history; nothing written")
    raw = X.load(c); X.log("loaded")
    for d, L in due[-4:]: live(c, raw, d, L)
    ys = [pd.Timestamp(d) for d in sorted(sl.d.unique()) if pd.Timestamp(d) < D and (str(pd.Timestamp(d).date()), "C") in done]
    if "C" in due[-1][1] and ys:     # morning: replay the previous slate from today's inputs and log any drift (stat corrections, late reports)
        try: live(c, raw, ys[-1], "CD" if (str(ys[-1].date()), "D") in done else "C", dry=True, trigger_fetch=False)
        except Exception as e: note(c, game_date=ys[-1], stage="replay", status="error", error=repr(e)[:500])

if __name__ == "__main__":
    c = X.conn(); setup(c); d = E("DATE") or None
    try:
        if STAGE == "history": history(c)
        elif STAGE == "live":
            raw = X.load(c); X.log("loaded")
            for z in d.split(","): live(c, raw, z, E("LAYER", "CD"), dry=E("DRY") == "1")
        elif STAGE == "refit_check": refit_check(c, E("MONTH"))
        else: auto(c)
    except SystemExit: raise
    except BaseException as e:
        note(c, game_date=d.split(",")[0] if d else None, stage=STAGE, status="error", duration_s=time.time() - X.T0, error="".join(traceback.format_exception(e))[-3000:]); raise
    X.log("DONE")
