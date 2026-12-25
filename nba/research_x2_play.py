#!/usr/bin/env python3
"""X2 PLAY: was each stored leg-side of nba_research.x2_legs offered and selectable at capture? (research only, NBA)
Evidence: 2026-27 the app board files committed in git at the capture time (history is read inside the research runner only);
2024-26 the third-party aggregator rows (no side status). Writes ONLY nba_research.x2_play_legs and nba_research.x2_play_out.
Run: nba-research-run.yml script=research_x2_play.py env MODE=all|measure"""
import contextlib, io, json, os, subprocess, sys, time, traceback
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import psycopg
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nba_names as NN
import research_x2_legs_build as B
import archive_live_boards as AB

T0 = time.time()
MODE = os.environ.get("MODE", "all")
ET = ZoneInfo("America/New_York")
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
CONN.execute("SET statement_timeout='1500s'")


def q(sql, name=""):
    buf = io.BytesIO()
    with CONN.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(bytes(c))
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False, keep_default_na=False, na_values=[""])
    if name:
        log("loaded", name, len(df))
    return df


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def emit(section, **r):
    CONN.execute("INSERT INTO nba_research.x2_play_out(section,data) VALUES (%s,%s::jsonb)", (section, json.dumps(clean(r))))


def lk(s):
    return np.round(s.astype(float) * 100).astype(np.int64)


# ===================================================================== probability
def arr(s, n):
    return np.array([np.fromstring(str(x)[1:-1].replace("NULL", "nan"), sep=",") for x in s], dtype=float).reshape(len(s), n)


LEG2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl",
        "blocks": "blk", "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a",
        "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf",
        "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "stocks": "stocks", "fantasy_points": "fantasy",
        "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1", "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1",
        "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1", "1h_pts_+_rebs_+_asts": "pra_h1"}
COMBO = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
         "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1}}
AVX = {"pts": "x_pts", "reb": "x_reb", "ast": "x_ast", "fg3m": "x_fg3m", "fga": "x_fga", "fta": "x_fta", "tov": "x_tov"}


def cdf(isg, mu, phi, k):
    out = np.zeros(len(mu))
    g = isg
    if g.any():
        out[g] = np.where(k[g] <= 0, 0., st.gamma.cdf(np.maximum(k[g], 0), np.maximum(mu[g], .003) / phi[g], scale=phi[g]))
    n = ~g
    if n.any():
        ph = np.maximum(phi[n], 1.02)
        m = np.maximum(mu[n], .01)
        out[n] = np.where(k[n] < 0, 0., st.nbinom.cdf(np.floor(np.maximum(k[n], 0) + 1e-9), m / (ph - 1), 1 / ph))
    return out


def gmap(u, G):
    x = np.clip(u, 0, 1) * 50
    i = np.minimum(x.astype(int), 49)
    f = x - i
    r = np.arange(len(u))
    return G[r, i] * (1 - f) + G[r, i + 1] * f


def probs(isg, mu, phi, line, G):
    """(P(under | no push), P(push))."""
    k = np.floor(line + 1e-6)
    Fk = gmap(cdf(isg, mu, phi, k), G)
    whole = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    Fl = np.where(whole, gmap(cdf(isg, mu, phi, k - 1), G), Fk)
    over = 1 - Fk
    pu = 1 - np.clip(over / np.maximum(over + Fl, 1e-6), .001, .999)
    return pu, np.clip(Fk - Fl, 0, 1)


def add_probs(L):
    pr = q("SELECT prop_id, prop, dist FROM nba_research.x2_base2_props ORDER BY prop_id")
    n = len(pr)
    b = q("SELECT game_date::text d, player_id pid, exp_min, mean, phi FROM nba_research.x2_base2", "base2")
    b = b.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    cal = q("SELECT prop_id, month::text AS month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal")
    av = q("SELECT game_date::text d, player_id pid, e_min, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM nba_research.x2_avail_minutes WHERE cut=2", "avail")
    av = av.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    M, P = arr(b["mean"], n), arr(b.phi, n)
    pc = {p: i for i, p in enumerate(pr.prop)}
    isg_of = np.array([d == "gamma" for d in pr.dist])
    bp = L.prop.map(LEG2)
    pi = bp.map(pc)
    bi = pd.MultiIndex.from_arrays([b.d, b.pid.astype(int)]).get_indexer(pd.MultiIndex.from_arrays([L.d, L.pid]))
    idx = np.flatnonzero((bi >= 0) & pi.notna().to_numpy())
    j = pi.to_numpy()[idx].astype(int)
    mu, phi = M[bi[idx], j], P[bi[idx], j]
    ok = np.isfinite(mu) & np.isfinite(phi)
    idx, j, mu, phi = idx[ok], j[ok], mu[ok], phi[ok]
    line = L.line.to_numpy(float)[idx]
    isg = isg_of[j]
    G = np.tile(np.linspace(0, 1, 51), (len(idx), 1))
    cg = {}
    for (a, m), v in cal.groupby(["prop_id", "month"]):
        v = v.sort_values("mu_bin")
        cg[(int(a), str(m)[:7])] = (v.mu_from.to_numpy(float), arr(v.g, 51))
    months = L.d.str[:7].to_numpy()[idx]
    for (a, m), ix in pd.DataFrame({"p": j, "m": months}).groupby(["p", "m"]).indices.items():
        if (a, m) in cg:
            fr, maps = cg[(a, m)]
            G[ix] = maps[np.clip(np.searchsorted(fr, mu[ix], side="right") - 1, 0, len(fr) - 1)]
    pu, push = probs(isg, mu, phi, line, G)
    ai = pd.MultiIndex.from_arrays([av.d, av.pid.astype(int)]).get_indexer(
        pd.MultiIndex.from_arrays([L.d.to_numpy()[idx], L.pid.to_numpy()[idx]]))
    adj = mu.copy()
    ha = np.flatnonzero(ai >= 0)
    rows = bi[idx[ha]]
    ratio = np.clip(av.e_min.to_numpy(float)[ai[ha]] / np.maximum(b.exp_min.to_numpy(float)[rows], 1.), .5, 1.8)
    x = np.ones(len(ha))
    bps = bp.to_numpy()[idx[ha]].astype(str)
    for p in np.unique(bps):
        s = bps == p
        if p in AVX:
            x[s] = av[AVX[p]].to_numpy(float)[ai[ha][s]]
            continue
        parts = COMBO.get(p)
        if parts is None and p.startswith("pra_"):
            parts = {f"{t}_{p[4:]}": 1 for t in ("pts", "reb", "ast")}
        parts = parts or {p: 1}
        num = den = 0.
        for t, w in parts.items():
            base = t.split("_")[0]
            mk = M[rows[s], pc[t]] if t in pc else 0.
            xx = av[AVX[base]].to_numpy(float)[ai[ha][s]] if base in AVX else 1.
            num = num + w * mk * xx
            den = den + w * mk
        x[s] = np.where(np.abs(den) > 1e-6, num / np.where(den == 0, 1, den), 1.)
    v = mu[ha] * ratio * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4)
    adj[ha] = np.where(np.isfinite(v), v, mu[ha])
    pa, pusha = probs(isg, adj, phi, line, G)
    for c, val in (("p_core", pu), ("p_adj", pa), ("push", pusha), ("push_core", push), ("mu_adj", adj)):
        a = np.full(len(L), np.nan)
        a[idx] = val
        L[c] = a
    return L


# ===================================================================== raw board files from git history
def git(*a, inp=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True, check=True, cwd=os.path.dirname(HERE)).stdout


def fetch_blobs(oids):
    if oids:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin", "--no-tags", "--no-write-fetch-head",
            "--recurse-submodules=no", "--filter=blob:none", "--stdin", inp=("\n".join(oids) + "\n").encode())


def blob(oid):
    return git("cat-file", "blob", oid)


def commits_of(app):
    """[(commit, meta_oid, board_oid)] for every commit that changed the app's meta file."""
    m, b = f"boards/{app}_nba_current_meta.json", f"boards/{app}_nba_current.json"
    out = git("log", "--raw", "--no-abbrev", "--no-renames", "--format=C %H", "HEAD", "--", m, b).decode()
    res, cur, row = [], None, {}
    for ln in out.splitlines() + ["C end"]:
        if ln.startswith("C "):
            if cur and (m in row):
                res.append((cur, row[m], row.get(b)))
            cur, row = ln[2:], {}
        elif ln.startswith(":"):
            parts = ln.split("\t")
            row[parts[-1]] = parts[0].split()[3]
    return res


def parse_ts(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def index_captures(app):
    cs = commits_of(app)
    fetch_blobs(list({x[1] for x in cs if x[1] and set(x[1]) != {"0"}}))
    res = []
    for c, mo, bo in cs:
        try:
            meta = json.loads(blob(mo))
        except Exception:
            continue
        t = parse_ts(meta.get("fetched_at"))
        if t is None:
            continue
        if not bo:
            try:
                bo = git("rev-parse", f"{c}:boards/{app}_nba_current.json").decode().strip()
            except Exception:
                continue
        res.append((t.timestamp(), bo, c))
    res.sort()
    log(app, "board commits indexed", len(res))
    return res


def et_date(v):
    if not v:
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000.0, tz=timezone.utc).astimezone(ET).date().isoformat()
    if len(str(v)) == 10:
        return str(v)
    t = parse_ts(v)
    return t.astimezone(ET).date().isoformat() if t else None


def quiet(fn, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a)


def keyed(row):
    mk = row[5]
    prop = B.prop_of(B.base_market(mk))
    promo = mk.endswith("_promo") or row[4] == "prizepicks_promo"
    return (NN.norm_name(row[6]), prop, int(round(float(row[8]) * 100))), ("O" if row[7] == "Over" else "U"), mk.endswith("_alternate"), promo


def extract(app, doc, gd, RS):
    """yields (key3, side, is_alt, promo, status, reason) for every side of every raw item of game date gd; closed sides included (status N)."""
    out = []

    def add(rows, status_of, start):
        d = et_date(start)
        if d and d != gd:
            return
        seen = {}
        for r in rows:
            k, s, alt, promo = keyed(r)
            seen.setdefault((k, alt, promo), set()).add(s)
        for (k, alt, promo), sides in seen.items():
            for s in ("O", "U"):
                st, why = status_of(s, s in sides, alt, promo)
                out.append((k, s, alt, promo, st, why))

    if app == "prizepicks":
        inc = {i["id"]: i for i in doc.get("included", []) if i.get("type") == "new_player"}
        for p in doc.get("data", []):
            a = dict(p.get("attributes") or {})
            rel = ((p.get("relationships") or {}).get("new_player") or {}).get("data") or {}
            if a.get("line_score") is None or rel.get("id") not in inc:
                continue
            if et_date(a.get("start_time")) not in (None, gd):
                continue
            live = bool(a.get("is_live") or a.get("in_game")) or str(a.get("status") or "pre_game") != "pre_game"
            a2 = dict(a, is_live=False, in_game=False)
            rows = quiet(AB.rows_prizepicks, {"data": [dict(p, attributes=a2)], "included": [inc[rel["id"]]]}, gd, "window")
            ot = str(a.get("odds_type") or "standard").lower()
            allowed = str(a.get("allowed_wager_types") or "").lower()
            flash = bool(a.get("is_promo")) or a.get("flash_sale_line_score") is not None
            adj = bool(a.get("adjusted_odds"))
            if ot == "standard":
                RS["pp_std"] += 1
                RS["pp_std_adjusted"] += adj
                RS["pp_std_flash"] += flash
                RS["pp_std_more_only"] += allowed == "over"
                RS["pp_std_no_allowed_field"] += not allowed

            def st_of(s, open_, alt, promo, ot=ot, allowed=allowed, flash=flash, adj=adj, live=live):
                if promo:
                    return ("S", "pp_promo") if open_ else ("N", "pp_promo_more_only")
                if live:
                    return "N", "not_pregame"
                if not open_:
                    return "N", "side_closed"
                if ot in ("goblin", "demon"):
                    return "S", "pp_" + ot
                if flash:
                    return "S", "pp_std_flash_sale"
                if adj:
                    return "S", "pp_std_adjusted_odds"
                if not allowed:
                    return "U", "pp_no_allowed_field"
                return "P", "open"
            add(rows, st_of, a.get("start_time"))
    elif app == "underdog":
        by_line = {r.get("id"): r for r in doc.get("raw_lines") or []}
        by_ou = {}
        for r in doc.get("raw_lines") or []:
            ou = (r.get("over_under") or {}).get("id")
            if ou:
                by_ou[ou] = r
        games = doc.get("games") or {}
        for l in (doc.get("legs") or []) + (doc.get("ladder") or []):
            if l.get("line") is None or not l.get("player"):
                continue
            raw = by_line.get(l.get("line_id")) or by_ou.get(l.get("over_under_id")) or {}
            ou = raw.get("over_under") or {}
            g = games.get(str(l.get("game_id"))) or {}
            start = l.get("game_start") or l.get("event_start_utc") or g.get("scheduled_at")
            if et_date(start) not in (None, gd):
                continue
            mini = {"legs": [l], "games": games, "meta": doc.get("meta") or {}, "raw_lines": [raw] if raw else []}
            stripped = dict(l, higher_status=None, lower_status=None)
            rows_all = quiet(AB.rows_underdog, dict(mini, legs=[stripped]), gd, "window")
            rows_ok = quiet(AB.rows_underdog, mini, gd, "window")
            if not rows_all:
                continue
            okset = {keyed(r)[1] for r in rows_ok}
            main = l.get("is_main") is not False
            pred = bool(ou.get("prediction_market"))
            disc = raw.get("non_discounted_stat_value") is not None or bool(ou.get("boost")) or bool(ou.get("supercharge_type")) or \
                str(raw.get("line_type") or "balanced") != "balanced"
            live = bool(l.get("live") or raw.get("live_event"))
            if main and raw:
                RS["ud_main_lines"] += 1
                RS["ud_main_prediction"] += pred
                RS["ud_main_discount"] += disc
                odds = sorted({k for o in raw.get("options") or [] for k, v in (o.get("odds") or {}).items() if v})
                RS[f"ud_odds|pred={int(pred)}|{'+'.join(odds)}|{raw.get('provider_type')}"] += 1
            mods = {"O": l.get("higher_payout_modifier"), "U": l.get("lower_payout_modifier")}

            def st_of(s, open_, alt, promo, main=main, pred=pred, disc=disc, live=live, mods=mods):
                if live:
                    return "N", "not_pregame"
                if s not in okset:
                    return "N", "side_closed"
                if not main:
                    return ("N", "ud_hidden_alt_of_prediction") if pred else ("S", "ud_alt")
                if pred:
                    return "S", "ud_prediction"
                if disc:
                    return "S", "ud_discount"
                m = mods.get(s)
                try:
                    m = float(m)
                except (TypeError, ValueError):
                    m = None
                if m is None:
                    return "P", "open_mult_unknown"
                return "P", ("open" if abs(m - 1) < .005 else ("open_below_1x" if m < 1 else "open_above_1x"))
            add(rows_all, st_of, start)
    elif app == "betr":
        for l in doc.get("legs") or []:
            if l.get("line") is None or not l.get("player") or et_date(l.get("start_time")) not in (None, gd):
                continue
            tier = str(l.get("tier") or "REGULAR").upper()
            alt_ = bool(l.get("alt"))
            opened = l.get("status") in (None, "OPENED")
            nopt = not alt_ and not l.get("over") and not l.get("under")
            rows = quiet(AB.rows_betr, {"legs": [dict(l, status="OPENED", over=True, under=True)], "meta": doc.get("meta") or {}}, gd, "window")

            def st_of(s, open_, alt, promo, tier=tier, alt_=alt_, opened=opened, nopt=nopt, ov=bool(l.get("over")), un=bool(l.get("under"))):
                if not opened:
                    return "N", "market_closed"
                if nopt:
                    return "U", "betr_no_options_field"
                if not (ov if s == "O" else un) and not (alt_ and s == "O"):
                    return "N", "side_closed"
                if alt_ or tier != "REGULAR":
                    return "S", "betr_tier_" + tier
                return "P", "open"
            add(rows, st_of, l.get("start_time"))
    elif app == "sleeper":
        for l in doc.get("legs") or []:
            if l.get("line") is None or not l.get("player") or (l.get("game_date") and str(l.get("game_date"))[:10] != gd):
                continue
            mini = {"legs": [dict(l, over_status=None, under_status=None)], "meta": doc.get("meta") or {}}
            rows = quiet(AB.rows_sleeper, mini, gd, "window")
            ost, ust = l.get("over_status"), l.get("under_status")
            lst = str(l.get("line_status") or "active").lower()
            gst = str(l.get("game_status") or "pre_game").lower()
            isalt = bool(l.get("alt")) or str(l.get("line_type", "")).startswith("alt")
            ispromo = bool(l.get("promo")) or l.get("line_type") == "line_promotion"

            def st_of(s, open_, alt, promo, ost=ost, ust=ust, lst=lst, gst=gst, isalt=isalt, ispromo=ispromo):
                if gst != "pre_game":
                    return "N", "not_pregame"
                v = ost if s == "O" else ust
                if not open_ or lst != "active" or (v is not None and str(v).lower() != "active"):
                    return "N", "side_closed"
                if isalt:
                    return "S", "sl_alt"
                if ispromo:
                    return "S", "sl_promo"
                return "P", "open"
            add(rows, st_of, l.get("game_date"))
    return out


RANK = {"P": 0, "S": 1, "U": 2, "N": 3}


def classify_raw(A, RS):
    """A: 2026-27 legs of prizepicks/underdog/betr/sleeper. Fills A.st / A.why / A.src where a board file of the capture exists."""
    lag = []
    git("fetch", "--filter=blob:none", "--shallow-since=2026-09-29", "origin", "main")
    for app in ("prizepicks", "underdog", "betr", "sleeper"):
        caps = index_captures(app)
        ts_ = np.array([c[0] for c in caps])
        V = A[A.app == app]
        want = {}
        for (d, snap), ix in V.groupby(["d", "snap"]).indices.items():
            if app in ("prizepicks", "betr"):  # betr snapshot_ts is the archive time, not the board file's fetched_at
                i = np.searchsorted(ts_, snap + 1, side="right") - 1
                ok = i >= 0 and snap - ts_[i] <= 6 * 3600
            else:
                i = int(np.argmin(np.abs(ts_ - snap))) if len(ts_) else -1
                ok = i >= 0 and abs(snap - ts_[i]) <= 3
            if ok:
                want[(d, snap)] = (caps[i][1], V.index[ix])
                lag.append((app, d, snap - ts_[i], len(ix)))
            else:
                RS[f"nomatch|{app}|{d}"] += len(ix)
        oids = list({v[0] for v in want.values()})
        for i in range(0, len(oids), 40):
            fetch_blobs(oids[i:i + 40])
        log(app, "captures to verify", len(want), "of", V.groupby(["d", "snap"]).ngroups, "boards", len(oids))
        cache = {}
        for (d, snap), (oid, idx) in sorted(want.items()):
            if oid not in cache:
                cache = {oid: json.loads(blob(oid))}
            try:
                ents = extract(app, cache[oid], d, RS)
            except Exception as e:
                log("EXTRACT FAIL", app, d, type(e).__name__, str(e)[:200])
                continue
            by, anyk = {}, set()
            for k, s, alt, promo, st, why in ents:
                anyk.add(k)
                by.setdefault((k, s), []).append((alt, promo, st, why))
            sts, whys = [], []
            for r in A.loc[idx, ["nk", "prop", "lk", "side", "alt"]].itertuples(index=False):
                k = (r.nk, r.prop, int(r.lk))
                c = by.get((k, r.side))
                if c:
                    c = sorted(c, key=lambda e: (e[0] != r.alt, e[1], RANK[e[2]]))[0]
                    sts.append(c[2]); whys.append(c[3])
                else:
                    sts.append("U"); whys.append("not_in_board_file")
            A.loc[idx, "st"] = sts
            A.loc[idx, "why"] = whys
            A.loc[idx, "src"] = "raw"
        log(app, "verified rows", int((A[A.app == app].src == "raw").sum()), "of", int((A.app == app).sum()))
    L = pd.DataFrame(lag, columns=["app", "d", "lag", "n"])
    emit("betr_lags", rows=L[L.app == "betr"][["d", "lag", "n"]].to_dict("records"))
    for app, g in L.groupby("app"):
        emit("capture_match", app=app, captures=len(g), legs=int(g.n.sum()), median_lag_s=float(g.lag.median()), max_lag_s=float(g.lag.max()),
             captures_lag_over_1h=int((g.lag > 3600).sum()))


# ===================================================================== build
def load_legs():
    cols = ("game_date::text d, season, app, player_id pid, name_key nk, prop, line, side, line_type ltype, is_alt, playable, mult, game_id, "
            "extract(epoch FROM snapshot_ts) snap, extract(epoch FROM commence_time) tip")
    A = q(f"SELECT {cols} FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog','betr','sleeper','fliff')", "legs")
    A["lk"] = lk(A.line)
    A["alt"] = A.is_alt.astype(str).str.lower().isin(["t", "true"])
    A["hidden"] = A.playable.astype(str).str.lower().isin(["f", "false"])
    return A


def build():
    A = load_legs()
    RS = __import__("collections").Counter()
    A["st"], A["why"], A["src"] = None, None, None
    cur = A.season == "2026-27"
    is_altline = A.alt | A.ltype.isin(["goblin", "demon", "alternate", "promo"]) | ((A.app == "underdog") & (A.season != "2026-27") & (A.ltype != "regular"))
    # history: aggregator rows, no side status
    h = ~cur
    A.loc[h, "src"] = "hist"
    A.loc[h & ~is_altline, ["st", "why"]] = ["U", "hist_listed_no_status"]
    A.loc[h & is_altline, ["st", "why"]] = ["S", "hist_alt_or_special"]
    f = cur & (A.app == "fliff")
    A.loc[f, ["st", "why", "src"]] = ["P", "fliff_status_open", "fliff_table"]
    A2 = A[cur & (A.app != "fliff")].copy()
    try:
        classify_raw(A2, RS)
    except subprocess.CalledProcessError as e:
        log("GIT FAIL", e.cmd[:3], (e.stderr or b"")[-500:])
        raise
    A.loc[A2.index, ["st", "why", "src"]] = A2[["st", "why", "src"]]
    # current season without a board file: the archived row itself (the archiver writes a side only when the app flag says open)
    m = cur & A.st.isna()
    A.loc[m, "src"] = "archive_row"
    A.loc[m & is_altline, ["st", "why"]] = ["S", "arch_alt_or_special"]
    A.loc[m & ~is_altline, ["st", "why"]] = ["P", "arch_row_open"]
    A.loc[m & ~is_altline & (A.app == "underdog") & (A.d < "2026-10-30"), ["st", "why"]] = ["U", "arch_no_option_status_filter"]
    # Underdog prediction flag from the archive for rows without a board file
    fl = q("SELECT game_date::text d, player, market_key, line::float8 line FROM nba_market.ud_line_flags WHERE snapshot_label='window' AND prediction_market")
    if len(fl):
        pred = {(r.d, NN.norm_name(r.player), B.prop_of(B.base_market(r.market_key)), int(round(r.line * 100))) for r in fl.itertuples(index=False)}
        A["flag_pred"] = [a == "underdog" and (d, n, p, k) in pred for a, d, n, p, k in zip(A.app, A.d, A.nk, A.prop, A.lk)]
    else:
        A["flag_pred"] = False
    m = (A.src == "archive_row") & A.flag_pred & ~is_altline
    A.loc[m, ["st", "why"]] = ["S", "ud_prediction"]
    emit("flag_vs_raw", rows=A[(A.app == "underdog") & (A.src == "raw") & ~A.alt].groupby(["flag_pred", "why"]).size().reset_index(name="n").to_dict("records"))
    A.loc[A.hidden, ["st", "why"]] = ["N", "ud_hidden_rung"]
    # started at capture, by the calendar tip of the game
    cal = q("SELECT game_id, extract(epoch FROM game_datetime_utc) t FROM nba_calendar.games WHERE game_date >= '2024-10-01'")
    tipm = {str(int(float(g))).zfill(10): t for g, t in zip(cal.game_id, cal.t) if t == t}
    gid = A.game_id.map(lambda x: None if x != x else str(int(float(x))).zfill(10))
    tip = gid.map(tipm)
    tip = tip.fillna(A.tip)
    started = (A.snap >= tip)
    emit("started", by=A[started].groupby(["app", "season", "ltype", "side"]).size().reset_index(name="n").to_dict("records"),
         total=int(started.sum()), lt10min=int(((tip - A.snap > 0) & (tip - A.snap < 600)).sum()), no_tip=int(tip.isna().sum()))
    A.loc[started, ["st", "why"]] = ["N", "started_at_capture"]
    emit("raw_stats", **{k: int(v) for k, v in RS.items() if not k.startswith("nomatch")})
    emit("nomatch", rows={k[8:]: int(v) for k, v in RS.items() if k.startswith("nomatch")})
    P = A[["d", "app", "nk", "prop", "line", "side", "st", "why", "src"]].copy()
    store(A)
    return P


def store(A):
    """Compact form: only the legs whose status differs from what x2_legs columns already imply are stored (x2_play_legs, smallint codes);
    nba_research.x2_play_v derives the rest. Dates after the audited range read as UNKNOWN, never as playable."""
    cut = str(A.d.max())
    alt = A.alt | A.ltype.isin(["goblin", "demon", "alternate", "promo"])
    hist = A.d < "2026-07-01"
    d_why = np.select([A.hidden, hist & (alt | ((A.app == "underdog") & (A.ltype != "regular"))), hist, alt],
                      ["ud_hidden_rung", "hist_alt_or_special", "hist_listed_no_status", "alt_line_type"], "open")
    d_st = np.select([A.hidden, hist & (alt | ((A.app == "underdog") & (A.ltype != "regular"))), hist, alt], ["N", "S", "U", "S"], "P")
    d_src = np.select([hist, A.app == "fliff"], ["hist", "fliff_table"], "raw")
    exc = (A.st.to_numpy() != d_st) | (A.src.to_numpy() != d_src)
    whys = {("P", "open"), ("S", "alt_line_type"), ("S", "hist_alt_or_special"), ("U", "hist_listed_no_status"), ("N", "ud_hidden_rung"),
            ("U", "not_audited")}
    whys |= set(map(tuple, A.loc[exc, ["st", "why"]].drop_duplicates().to_numpy().tolist()))
    whys = sorted(whys)
    code = {w: i + 1 for i, w in enumerate(whys)}
    srcs = {"hist": 1, "raw": 2, "fliff_table": 3, "archive_row": 4}
    CONN.execute("DROP VIEW IF EXISTS nba_research.x2_play_v")
    CONN.execute("DROP TABLE IF EXISTS nba_research.x2_play_legs")
    CONN.execute("DROP TABLE IF EXISTS nba_research.x2_play_codes")
    CONN.execute("CREATE TABLE nba_research.x2_play_codes (kind text NOT NULL, code smallint NOT NULL, status \"char\", meaning text NOT NULL)")
    with CONN.cursor() as cur, cur.copy("COPY nba_research.x2_play_codes FROM STDIN") as cp:
        for (st_, why), i in code.items():
            cp.write_row(("reason", i, st_, why))
        for nm, i in srcs.items():
            cp.write_row(("src", i, None, nm))
    CONN.execute("CREATE TABLE nba_research.x2_play_legs AS SELECT game_date, app, name_key, prop, line, side FROM nba_research.x2_legs WHERE false")
    CONN.execute("ALTER TABLE nba_research.x2_play_legs ADD COLUMN rsn smallint NOT NULL, ADD COLUMN src smallint NOT NULL")
    E = A.loc[exc, ["d", "app", "nk", "prop", "line", "side", "st", "why", "src"]]
    with CONN.cursor() as cur, cur.copy("COPY nba_research.x2_play_legs FROM STDIN") as cp:
        for r in E.itertuples(index=False, name=None):
            cp.write_row(r[:6] + (code[(r[6], r[7])], srcs[r[8]]))
    CONN.execute("CREATE UNIQUE INDEX x2_play_legs_k ON nba_research.x2_play_legs (app, game_date, name_key, prop, line, side)")
    CONN.execute("ANALYZE nba_research.x2_play_legs")
    alt_sql = "(l.is_alt IS TRUE OR l.line_type IN ('goblin','demon','alternate','promo'))"
    hsp = f"({alt_sql} OR (l.app='underdog' AND l.line_type<>'regular'))"
    default = (f"CASE WHEN l.game_date > DATE '{cut}' THEN {code[('U', 'not_audited')]} WHEN l.playable IS FALSE THEN {code[('N', 'ud_hidden_rung')]} "
               f"WHEN l.game_date < DATE '2026-07-01' THEN CASE WHEN {hsp} THEN {code[('S', 'hist_alt_or_special')]} ELSE {code[('U', 'hist_listed_no_status')]} END "
               f"WHEN {alt_sql} THEN {code[('S', 'alt_line_type')]} ELSE {code[('P', 'open')]} END")
    CONN.execute("CREATE VIEW nba_research.x2_play_v AS SELECT z.game_date, z.app, z.name_key, z.prop, z.line, z.side, c.status, (c.status='P') AS playable, "
                 "c.meaning AS reason, s.meaning AS src FROM (SELECT l.game_date, l.app, l.name_key, l.prop, l.line, l.side, "
                 f"COALESCE(e.rsn, ({default})::smallint) AS rsn, COALESCE(e.src, (CASE WHEN l.game_date < DATE '2026-07-01' THEN 1 WHEN l.app='fliff' THEN 3 ELSE 2 END)::smallint) AS src "
                 "FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_play_legs e ON e.app=l.app AND e.game_date=l.game_date AND e.name_key=l.name_key "
                 "AND e.prop=l.prop AND e.line=l.line AND e.side=l.side WHERE l.app IN ('prizepicks','underdog','betr','sleeper','fliff')) z "
                 "JOIN nba_research.x2_play_codes c ON c.kind='reason' AND c.code=z.rsn JOIN nba_research.x2_play_codes s ON s.kind='src' AND s.code=z.src")
    sizes = {t: int(CONN.execute(f"SELECT pg_total_relation_size('nba_research.{t}')").fetchone()[0]) for t in ("x2_play_legs", "x2_play_codes", "x2_play_out")}
    log("exceptions written", len(E), "of", len(A), sizes)
    emit("storage", exceptions=len(E), legs=len(A), audited_to=cut, bytes=sizes)
    try:
        V = q("SELECT app, status::text st, count(*) n FROM nba_research.x2_play_v GROUP BY 1,2", "view check")
        m = A.groupby(["app", "st"]).size().reset_index(name="mem").merge(V, on=["app", "st"], how="outer").fillna(0)
        emit("view_check", rows=m.to_dict("records"), mismatch=int((m.mem - m.n).abs().sum()))
    except Exception as e:
        emit("view_check", error=str(e)[:200])


# ===================================================================== measure
BE3 = 6 ** (-1 / 3)


def boot(w, be, d, B_=4000):
    if not len(w):
        return {}
    g = pd.DataFrame(dict(d=d, p=w / be - 1, n=1.)).groupby("d").sum()
    rng = np.random.default_rng(1)
    p, n = g.p.to_numpy(), g.n.to_numpy()
    ix = rng.integers(0, len(p), (B_, len(p)))
    v = p[ix].sum(1) / n[ix].sum(1) * 100
    return dict(lo=float(np.percentile(v, 2.5)), hi=float(np.percentile(v, 97.5)))


def stats(X, days, ci=True):
    G = X[X.status.isin(["W", "L"])]
    if not len(G):
        return dict(n=0, legs=len(X), days=days)
    w = (G.status == "W").to_numpy(float)
    be = G.be.to_numpy(float)
    r = dict(n=len(G), legs=len(X), days=days, legs_per_day=len(X) / max(days, 1), hit=float(w.mean()), roi=float((w / be).mean() * 100 - 100),
             unknown=int((X.st == "U").sum()), unknown_won=int(((G.st == "U") & (G.status == "W")).sum()))
    if ci:
        r.update(boot(w, be, G.d.to_numpy()))
    # bounds for UNKNOWN legs: best = all open (the figure above); worst = every unknown winner was not selectable
    keep = ~((G.st == "U") & (G.status == "W")).to_numpy()
    r["roi_worst"] = float((w[keep] / be[keep]).mean() * 100 - 100) if keep.any() else None
    # share of the legs that, if closed AND all winners, would take ROI to zero
    b = float(be.mean())
    r["closed_winners_to_zero"] = max(float((w.mean() - b) / (1 - b)), 0.0)
    return r


def select(X, key, N, half=False):
    X = X[np.isfinite(X[key].to_numpy(float))]
    if half:
        X = X[X.half]
    X = X.sort_values(["d", key, "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    X = X.assign(rk=X.groupby("d").cumcount() + 1)
    return X[X.rk <= N]


RULES = [("R48 PP U top10", "prizepicks", "U", 10, "R48"), ("R13 PP U top20", "prizepicks", "U", 20, ""),
         ("R32 PP U half-line top10", "prizepicks", "U", 10, "half"), ("R30 PP U top20 drop-whole", "prizepicks", "U", 20, "dropwhole"),
         ("R49 UD U top10", "underdog", "U", 10, ""), ("R50 Betr U top10", "betr", "U", 10, ""), ("Betr U top5", "betr", "U", 5, ""),
         ("R51 Betr O top5", "betr", "O", 5, "")]
PERIODS = [("2024-25", "2024-07-01", "2025-07-01"), ("2025-26", "2025-07-01", "2026-07-01"), ("2026-27", "2026-07-01", "2027-07-01"),
           ("2026-10", "2026-10-01", "2026-11-01"), ("2026-11", "2026-11-01", "2026-12-01"), ("2026-12", "2026-12-01", "2027-01-01"),
           ("all", "2000-01-01", "2100-01-01")]


def season_of(d):
    d = np.asarray(d, dtype=str)
    return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))


def measure(P_):
    A = q("SELECT l.game_date::text d, l.season, l.app, l.player_id pid, l.name_key nk, l.prop, l.line, l.side, l.line_type ltype, l.mult, "
          "s.status::text status FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_settle_legs s ON s.app=l.app AND "
          "s.game_date=l.game_date AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side "
          "WHERE l.app IN ('prizepicks','underdog','betr') AND l.line_type='regular' AND l.is_alt IS NOT TRUE AND l.playable IS NOT FALSE "
          "AND l.player_id IS NOT NULL", "regular pool")
    A["lk"] = lk(A.line)
    if P_ is None:
        P_ = q("SELECT game_date::text d, app, name_key nk, prop, line, side, status::text st, reason why, src FROM nba_research.x2_play_v", "playability")
    PL = P_[P_.app.isin(["prizepicks", "underdog", "betr"])].copy()
    PL["lk"] = lk(PL.line)
    keys = ["d", "app", "nk", "prop", "lk", "side"]
    A = A.merge(PL.drop(columns="line").drop_duplicates(keys), on=keys, how="left")
    log("pool without playability row", int(A.st.isna().sum()))
    A["st"], A["why"], A["src"] = A.st.fillna("U"), A.why.fillna("no_play_row"), A.src.fillna("none")
    del PL
    A = A.drop_duplicates(["d", "app", "nk", "prop", "line", "side"]).reset_index(drop=True)
    A["status"] = A.status.fillna("N")
    A["pid"] = A.pid.astype(int)
    A = A.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    A = add_probs(A)
    A["half"] = np.abs(A.line.astype(float) - np.round(A.line.astype(float))) > 1e-6
    A["score"] = np.where(A.side == "O", 1 - A.p_adj, A.p_adj)
    m = pd.to_numeric(A.mult, errors="coerce").fillna(1.0)
    A["be"] = np.where(A.app == "underdog", 6.5 ** (-1 / 3) / m, BE3)
    # old / new prop: new = the app had 100+ regular Under rows of it only in 2026-27
    c = A[A.side == "U"].groupby(["app", "prop", "season"]).size()
    have = {(a, p, s) for (a, p, s), n in c.items() if n >= 100}
    A["cls"] = ["old" if ((a, p, "2024-25") in have or (a, p, "2025-26") in have) else "new" for a, p in zip(A.app, A["prop"])]
    for name, app, side, N, flag in RULES:
        V = A[(A.app == app) & (A.side == side)]
        half = flag == "half"
        sel = select(V, "score", N, half)
        if flag == "dropwhole":
            sel = sel[sel.half]
        sets = [("strict", ["P"], False), ("lenient", ["P", "U"], False)]
        if app == "underdog":
            sets += [("strict+prediction", ["P"], True), ("lenient+prediction", ["P", "U"], True)]
        arms = [("as_stored", sel)]
        for tag, ok, pred in sets:
            okm = sel.st.isin(ok) | (pred & (sel.why == "ud_prediction"))
            arms.append((f"a_drop_{tag}", sel[okm]))
            W = V[V.st.isin(ok) | (pred & (V.why == "ud_prediction"))]
            s2 = select(W, "score", N, half)
            if flag == "dropwhole":
                s2 = s2[s2.half]
            arms.append((f"b_refill_{tag}", s2))
        for arm, X in arms:
            for per, lo, hi in PERIODS:
                days = int(V[(V.d >= lo) & (V.d < hi)].d.nunique())
                if not days:
                    continue
                Y = X[(X.d >= lo) & (X.d < hi)]
                for cls in ("all", "old", "new"):
                    Z = Y if cls == "all" else Y[Y.cls == cls]
                    if cls != "all" and (not len(Z) or per in ("2024-25", "2025-26", "all")):
                        continue
                    emit("result", rule=name, arm=arm, period=per, cls=cls, **stats(Z, days, ci=cls == "all" or per == "2026-27"))
        for per, lo, hi in PERIODS:
            Y = sel[(sel.d >= lo) & (sel.d < hi)]
            if len(Y):
                for cls, Z in Y.groupby("cls"):
                    emit("selected_evidence", rule=name, period=per, cls=cls, n=len(Z), counts=Z.groupby(["st", "why", "src"]).size().reset_index(name="n").to_dict("records"),
                         below_1x=int((pd.to_numeric(Z.mult, errors="coerce") < .995).sum()), whole=int((~Z.half).sum()))
        if app == "underdog":
            for per, lo, hi in PERIODS[2:]:
                Y = sel[(sel.d >= lo) & (sel.d < hi)]
                for nm, Z in (("prediction", Y[Y.why == "ud_prediction"]), ("not_prediction", Y[Y.why != "ud_prediction"])):
                    emit("ud_pred_split", period=per, group=nm, **stats(Z, int(Y.d.nunique()), ci=per == "2026-27"))
        log("measured", name)
    # More-only share: regular keys with a More row and no Less row
    P = q("SELECT app, season, to_char(game_date,'YYYY-MM') mon, prop, o, u, count(*) n FROM (SELECT app, season, game_date, name_key, prop, line, "
          "bool_or(side='O') o, bool_or(side='U') u FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog','betr','sleeper') AND "
          "line_type='regular' AND is_alt IS NOT TRUE GROUP BY 1,2,3,4,5,6) z GROUP BY 1,2,3,4,5,6")
    cls = {(a, p): x for a, p, x in zip(A.app, A["prop"], A.cls)}
    P["cls"] = [cls.get((a, p), "old") for a, p in zip(P.app, P["prop"])]
    P["o"] = P.o.astype(str).str.startswith("t")
    P["u"] = P.u.astype(str).str.startswith("t")
    P["kind"] = np.where(P.o & P.u, "both", np.where(P.o, "more_only", "less_only"))
    for (a, s, c_), g in P.groupby(["app", "season", "cls"]):
        t = g.groupby("kind").n.sum()
        emit("more_only", app=a, season=s, cls=c_, n=int(t.sum()), more_only=float(t.get("more_only", 0) / t.sum()), less_only=float(t.get("less_only", 0) / t.sum()))
    # Fliff / Sleeper price-aware picks (stored outputs of X2_FS_R1)
    F = q("SELECT variant, app, d::text d, rk, name_key nk, prop, line, side, mult, status FROM nba_research.x2_fs_picks", "fs picks")
    F["lk"] = lk(F.line)
    FP = P_[P_.app.isin(["fliff", "sleeper"])][["d", "app", "nk", "prop", "line", "side", "st", "why"]].copy()
    FP["lk"] = lk(FP.line)
    F = F.merge(FP.drop(columns="line").drop_duplicates(keys), on=keys, how="left")
    F["st"], F["why"] = F.st.fillna("U"), F.why.fillna("no_leg")
    F["be"] = 1 / F.mult.astype(float)
    for (v, a), g in F.groupby(["variant", "app"]):
        for tag, X in (("top10", g[g.rk <= 10]), ("top5", g[g.rk <= 5]),
                       ("fantasyU_mid_of_top30", g[(g["prop"] == "fantasy_points") & (g.side == "U") & (g.mult > 1.7401) & (g.mult <= 2.1301)])):
            if not len(X):
                continue
            days = int(X.d.nunique())
            emit("fs", variant=v, app=a, sel=tag, arm="as_stored", reasons=X.groupby(["st", "why"]).size().reset_index(name="n").to_dict("records"), **stats(X, days))
            emit("fs", variant=v, app=a, sel=tag, arm="a_drop_strict", **stats(X[X.st == "P"], days))
    # counts
    C = P_.assign(season=season_of(P_.d)).groupby(["app", "season", "side", "st", "why", "src", "prop"]).size().reset_index(name="n")
    C["cls"] = [cls.get((a, p), "not_in_regular_pool") for a, p in zip(C.app, C["prop"])]
    C["grp"] = [prop_group(p) for p in C["prop"]]
    for keys, sec in ((["app", "season", "side", "st"], "counts"), (["app", "season", "side", "grp", "cls", "st"], "counts_prop"),
                      (["app", "season", "st", "why", "src"], "counts_reason")):
        emit(sec, rows=C.groupby(keys).n.sum().reset_index().to_dict("records"))


def prop_group(p):
    if p.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")):
        return "period"
    if p in ("points", "rebounds", "assists", "threes_made"):
        return "core"
    if p in ("pra", "pts_reb", "pts_ast", "reb_ast"):
        return "combo"
    if p in ("steals", "blocks", "stocks", "turnovers"):
        return "defense_tov"
    if p == "fantasy_points":
        return "fantasy"
    return "attempts_splits_other"


def main():
    CONN.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_play_out (id bigserial PRIMARY KEY, section text, data jsonb, at timestamptz default now())")
    if MODE == "all":
        CONN.execute("TRUNCATE nba_research.x2_play_out")
        P_ = build()
    else:
        P_ = None
        CONN.execute("DELETE FROM nba_research.x2_play_out WHERE section NOT IN ('capture_match','raw_stats','nomatch','started','flag_vs_raw','betr_lags','storage','view_check')")
    measure(P_)
    emit("done", seconds=time.time() - T0)
    log("DONE")


if __name__ == "__main__":
    main()
