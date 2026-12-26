#!/usr/bin/env python3
"""X2 PMKT7: Kalshi / Polymarket NBA player-prop prices as a free price anchor.
Reads nba_research.x2_* (read only) and public no-key endpoints. Writes ONLY nba_research.x2_pmkt7_*.
MODE=probe (list markets, 5 dates, Polymarket check) | backfill (all dates, resumable) | eval | all. DATES=d1,d2 optional."""
import bisect, io, json, math, os, re, sys, threading, time, unicodedata, urllib.parse, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import psycopg
from scipy.stats import norm
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MODE = os.environ.get("MODE", "probe")
BUDGET = float(os.environ.get("BUDGET_MIN", "300")) * 60
RPS = float(os.environ.get("RPS", "12"))
BOOT = int(os.environ.get("BOOT", "2000"))
T0 = time.time()
K = "https://api.elections.kalshi.com/trade-api/v2"
PX, RES = "nba_research.x2_pmkt7_px", "nba_research.x2_pmkt7_res"
SERIES = {"KXNBAPTS": "points", "KXNBAREB": "rebounds", "KXNBAAST": "assists", "KXNBA3PT": "threes_made",
          "KXNBASTL": "steals", "KXNBABLK": "blocks", "KXNBASTOCKS": "stocks", "KXNBASTOCK": "stocks",
          "KXNBAPRA": "pra", "KXNBAPR": "pts_reb", "KXNBAPA": "pts_ast", "KXNBARA": "reb_ast"}
PROPS = sorted(set(SERIES.values()))
APPS = ("prizepicks", "underdog", "sleeper", "fliff", "betr")
PROBE_DATES = ["2026-01-15", "2026-03-10", "2026-11-05", "2026-12-03", "2026-12-10"]


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


# ---------------------------------------------------------------- http (polite, global rate, 429 backoff)
_lock, _next = threading.Lock(), [0.0]
HTTP = Counter()


def get(url, params=None, tries=6):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        with _lock:
            now = time.time()
            w = max(0.0, _next[0] - now)
            _next[0] = max(now, _next[0]) + 1.0 / RPS
        if w:
            time.sleep(w)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-client/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                HTTP["ok"] += 1
                return json.load(r)
        except urllib.error.HTTPError as e:
            HTTP[str(e.code)] += 1
            if e.code == 404 or (e.code == 400):
                return None
            time.sleep(min(30, 2 ** i))
        except Exception as e:  # noqa
            HTTP[type(e).__name__] += 1
            time.sleep(min(30, 2 ** i))
    HTTP["gave_up"] += 1
    return None


def nk(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub("[^a-z]", "", s)


def names_of(title_name):
    a = nk(title_name)
    b = nk(re.sub(r"\s+(jr\.?|sr\.?|ii|iii|iv|v)$", "", title_name.strip(), flags=re.I))
    return [a] if a == b else [a, b]


MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ev_date(event_ticker):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", event_ticker or "")
    if not m or m.group(2) not in MON:
        return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def fl(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def list_markets():
    """(date, name_key, prop) -> {strike: (series, ticker, open_ts, is_hist, final_volume)}"""
    M = defaultdict(dict)
    bymonth = Counter()
    vol = defaultdict(list)

    def one(series):
        prop = SERIES[series]
        n = 0
        for hist in (True, False):
            cur = ""
            while True:
                p = {"series_ticker": series, "limit": 1000}
                if cur:
                    p["cursor"] = cur
                j = get(K + ("/historical/markets" if hist else "/markets"), p)
                if not j:
                    break
                for m in j.get("markets", []):
                    d = ev_date(m.get("event_ticker"))
                    t = m.get("title") or m.get("yes_sub_title") or ""
                    s = m.get("floor_strike")
                    if d is None or s is None or ":" not in t:
                        continue
                    v = fl(m.get("volume_fp", m.get("volume"))) or 0.0
                    for name in names_of(t.split(":")[0]):
                        M[(d, name, prop)][float(s)] = (series, m["ticker"], iso(m.get("open_time")) or 0, hist, v)
                    bymonth[(prop, d[:7])] += 1
                    vol[(prop, d[:7])].append(v)
                    n += 1
                cur = j.get("cursor")
                if not cur:
                    break
        log("listed", series, n)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, SERIES))
    for k in sorted(bymonth):
        v = np.array(vol[k])
        log(f"MKTS,{k[0]},{k[1]},markets={bymonth[k]},median_vol={np.median(v):.0f},share_traded={np.mean(v > 0):.2f}")
    return M


# ---------------------------------------------------------------- database
def conn():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='900s'")
    return c


def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp:
            b.write(x)
    b.seek(0)
    return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])


def ensure(c):
    c.execute(f"""CREATE TABLE IF NOT EXISTS {PX} (game_date date, name_key text, prop text, strike real, board_ts int,
      bid real, ask real, bid_board real, ask_board real, quote_age_min int, trade_age_min int, volume real)""")
    c.execute(f"CREATE TABLE IF NOT EXISTS {RES} (run_ts timestamptz default now(), section text, data jsonb)")


LEGWHERE = ("app IN ('prizepicks','underdog','sleeper','fliff','betr') AND NOT coalesce(is_alt,false) "
            "AND coalesce(special,0) NOT IN (1,2,4,5) AND line_type IS DISTINCT FROM 'promo'")


def slate(c, d):
    """legs of one date: (name,prop) -> lines; plus the board time and each player's tip-off."""
    rows = c.execute(f"""SELECT name_key, prop, line, extract(epoch from snapshot_ts), extract(epoch from commence_time)
      FROM nba_research.x2_legs WHERE game_date=%s AND {LEGWHERE} AND prop = ANY(%s)""", (d, PROPS)).fetchall()
    if not rows:
        return {}, None, {}
    snaps = sorted(float(r[3]) for r in rows if r[3] is not None)
    board = snaps[len(snaps) // 2]
    L, tip = defaultdict(set), {}
    for name, prop, line, _, com in rows:
        L[(name, prop)].add(float(line))
        if com is not None:
            tip[name] = min(float(com), tip.get(name, 9e18))
    return L, board, tip


def wanted(strikes, lines, full):
    if full:
        return set(strikes)
    s = sorted(strikes)
    out = set()
    for L in lines:
        ts = [L] if (L * 2) % 2 == 1 else [L - .5, L + .5]
        for t in ts:
            if t in strikes:
                out.add(t)
                continue
            i = bisect.bisect_left(s, t)
            if i > 0 and i < len(s):          # bracket only: no extrapolation
                out.update((s[i - 1], s[i]))
    return out


def candle_quote(mk, board, cut):
    """standing bid / ask at min(board+10, tip) and at board, last trade, volume - from 1-minute candles up to cut."""
    series, ticker, open_ts, hist, _ = mk
    if open_ts and open_ts > cut:
        return None
    start, end = int(cut - 30 * 3600), int(cut)
    start = max(start, int(open_ts) - 60 if open_ts else start)
    paths = [f"{K}/historical/markets/{ticker}/candlesticks", f"{K}/series/{series}/markets/{ticker}/candlesticks"]
    if not hist:
        paths.reverse()
    cs = []
    for path in paths:
        allc, a, ok = [], start, False
        while a < end:
            b = min(end, a + 4000 * 60)
            j = get(path, {"start_ts": a, "end_ts": b, "period_interval": 1})
            if j is None:
                break
            ok = True
            allc += j.get("candlesticks", [])
            a = b
        if ok and allc:
            cs = allc
            break
    if not cs:
        return None

    def px(c, side):
        o = c.get(side) or {}
        return fl(o.get("close_dollars", o.get("close")))

    bid = ask = bidb = askb = None
    qts = tts = None
    vol = 0.0
    for c in sorted(cs, key=lambda c: c["end_period_ts"]):
        ts = c["end_period_ts"]
        if ts > cut:
            continue
        b, a = px(c, "yes_bid"), px(c, "yes_ask")
        v = fl(c.get("volume_fp", c.get("volume"))) or 0.0
        if b is not None and a is not None:
            bid, ask, qts = b, a, ts
            if ts <= board:
                bidb, askb = b, a
        if v > 0:
            vol += v
            tts = ts
    if bid is None:
        return None
    age = lambda t: None if t is None else int((cut - t) // 60)
    return (bid, ask, bidb, askb, age(qts), age(tts), vol)


def backfill(c, M, dates, deadline):
    done = {str(r[0]) for r in c.execute(f"SELECT DISTINCT game_date FROM {PX}").fetchall()}
    days_with_markets = {k[0] for k in M}
    for d in dates:
        if d in done or d not in days_with_markets:
            continue
        if time.time() > deadline:
            log("budget reached; rerun to resume, next date", d)
            return False
        L, board, tip = slate(c, d)
        jobs = []
        matched = 0
        for (name, prop), lines in L.items():
            st = M.get((d, name, prop))
            if not st:
                continue
            matched += 1
            full = (hash_(d + name + prop) % 100) < 8            # 8% full ladders for interpolation validation
            cut = min(board + 600, tip.get(name, 9e18) - 60)
            for s in wanted(st, lines, full):
                jobs.append((name, prop, s, st[s], cut))
        t = time.time()
        with ThreadPoolExecutor(10) as ex:
            got = list(ex.map(lambda j: (j, candle_quote(j[3], board, j[4])), jobs))
        rows = [(d, j[0], j[1], j[2], int(board)) + r for j, r in got if r]
        with c.cursor() as cur:
            cur.execute(f"DELETE FROM {PX} WHERE game_date=%s", (d,))
            if rows:
                with cur.copy(f"COPY {PX} FROM STDIN") as cp:
                    for r in rows:
                        cp.write_row(r)
        log(f"BF,{d},board={datetime.fromtimestamp(board, timezone.utc):%H:%M}Z,playerprops={len(L)},matched={matched},"
            f"requests={len(jobs)},quotes={len(rows)},sec={time.time() - t:.0f},http={dict(HTTP)}")
        if c.execute(f"SELECT pg_total_relation_size('{PX}')").fetchone()[0] > 45e6:
            log("size cap 45 MB reached")
            return False
    return True


def hash_(s):
    import zlib
    return zlib.crc32(s.encode())


# ---------------------------------------------------------------- Polymarket probe
def polymarket_probe(c):
    G, CLOB = "https://gamma-api.polymarket.com", "https://clob.polymarket.com"
    types = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made",
             "steals": "steals", "blocks": "blocks"}
    ev, off = [], 0
    while off < 6000:
        j = get(G + "/events", {"series_id": 10345, "limit": 20, "offset": off, "order": "startDate", "ascending": "false"})
        if not j:
            break
        for e in j:
            m = re.search(r"(\d{4}-\d\d-\d\d)$", e.get("slug", ""))
            if not m:
                continue
            mk = [x for x in e.get("markets", []) if x.get("sportsMarketType") in types]
            if mk:
                ev.append((m.group(1), mk))
        off += 20
    log("PM events with player props", len(ev))
    mon = defaultdict(list)
    for d, mk in ev:
        mon[d[:7]] += [fl(x.get("volume")) or 0.0 for x in mk]
    for m in sorted(mon):
        v = np.array(mon[m])
        log(f"PM,{m},prop_markets={len(v)},median_vol={np.median(v):.1f},p90_vol={np.quantile(v, .9):.1f},share_over_500={np.mean(v > 500):.3f}")
    for d in PROBE_DATES:
        L, board, tip = slate(c, d)
        if not L:
            continue
        cands = []
        for dd, mk in ev:
            if dd != d:
                continue
            for x in mk:
                name = names_of(str(x.get("question", "")).split(":")[0])
                prop = types[x["sportsMarketType"]]
                for n in name:
                    if (n, prop) in L and fl(x.get("line")) in L[(n, prop)]:
                        cands.append((n, x))
                        break
        legs = sum(len(v) for v in L.values())
        n_hist = n_recent = 0
        for n, x in cands[:250]:
            tok = json.loads(x.get("clobTokenIds") or "[]")
            if not tok:
                continue
            cut = int(min(board + 600, tip.get(n, 9e18) - 60))
            j = get(CLOB + "/prices-history", {"market": tok[0], "startTs": cut - 86400, "endTs": cut, "fidelity": 10})
            h = (j or {}).get("history", [])
            if h:
                n_hist += 1
                if cut - h[-1]["t"] <= 3600:
                    n_recent += 1
        log(f"PMCOV,{d},our_player_prop_lines={legs},exact_line_markets={len(cands)},checked={min(250, len(cands))},"
            f"with_history_before_cut={n_hist},within_60min={n_recent}")
        by = [fl(x.get("volume")) or 0.0 for _, x in cands]
        if by:
            log(f"PMVOL,{d},matched_median_vol={np.median(by):.1f},share_over_500={np.mean(np.array(by) > 500):.3f}")


# ---------------------------------------------------------------- anchor at a line
def interp(ladder, t, how="lin"):
    """P(X > t) from {strike: mid}; exact or between two strikes (probit scale). None if not bracketed."""
    if t in ladder:
        return ladder[t], 1, 0.0
    s = sorted(ladder)
    i = bisect.bisect_left(s, t)
    if i == 0 or i == len(s):
        return None
    a, b = s[i - 1], s[i]
    za, zb = norm.ppf(np.clip(ladder[a], .01, .99)), norm.ppf(np.clip(ladder[b], .01, .99))
    if how == "sqrt":
        f = (math.sqrt(t + .5) - math.sqrt(a + .5)) / (math.sqrt(b + .5) - math.sqrt(a + .5))
    else:
        f = (t - a) / (b - a)
    return float(norm.cdf(za + f * (zb - za))), 0, b - a


GAPMAX = {"points": 5.0, "pra": 6.0, "pts_reb": 6.0, "pts_ast": 6.0}


def at_line(ladder, line, prop, how="lin"):
    """probability of OVER at our line (conditional on no push for whole lines), exact flag."""
    lim = GAPMAX.get(prop, 3.0)
    if (line * 2) % 2 == 1:
        r = interp(ladder, line, how)
        if r is None or r[2] > lim:
            return None
        return r[0], r[1]
    a, b = interp(ladder, line + .5, how), interp(ladder, line - .5, how)
    if a is None or b is None or a[2] > lim or b[2] > lim:
        return None
    po, pu = a[0], 1 - b[0]
    if po + pu <= 0:
        return None
    return po / (po + pu), int(a[1] and b[1])


def ladders(px, spread_max, col=("bid", "ask")):
    D = defaultdict(dict)
    META = defaultdict(dict)
    for r in px.itertuples():
        b, a = getattr(r, col[0]), getattr(r, col[1])
        if not (b == b and a == a) or b <= 0 or a >= 1 or a < b or a - b > spread_max + 1e-6:
            continue
        k = (r.d, r.nk, r.prop)
        D[k][float(r.strike)] = (a + b) / 2
        META[k][float(r.strike)] = (a - b, r.quote_age_min, r.trade_age_min, r.volume)
    return D, META


def validate(c, D, out):
    """leave one strike out on the full ladders: interpolation error against the market's own quote."""
    err = defaultdict(list)
    for (d, n, prop), lad in D.items():
        s = sorted(lad)
        for i in range(1, len(s) - 1):
            rest = {k: v for k, v in lad.items() if k != s[i]}
            for how in ("lin", "sqrt"):
                r = interp(rest, s[i], how)
                if r and .15 <= lad[s[i]] <= .85:
                    err[(prop, how, int(round(s[i + 1] - s[i - 1])))].append(r[0] - lad[s[i]])
    for k in sorted(err):
        e = np.array(err[k])
        if len(e) >= 30:
            out("interp_loo", prop=k[0], how=k[1], gap_between_neighbours=k[2], n=len(e), bias=float(e.mean()),
                mae=float(np.abs(e).mean()), p90=float(np.quantile(np.abs(e), .9)))


# ---------------------------------------------------------------- evaluation
def be_flat(app, mult):
    m = np.where(np.isfinite(mult) & (mult > 0), mult, np.nan)
    u3 = 6.5 ** (-1 / 3)
    return np.select([app == "prizepicks", app == "betr", app == "underdog"],
                     [6 ** (-1 / 3), 6 ** (-1 / 3), u3 / np.where(np.isfinite(m), m, 1.0)], 1 / m)


def season(d):
    return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))


def boot(days, num, den, seed=3):
    """ratio of day sums with a day-clustered bootstrap."""
    t = pd.DataFrame({"d": days, "n": num, "w": den}).groupby("d").sum()
    if len(t) == 0 or t.w.sum() == 0:
        return (np.nan, np.nan, np.nan, 0)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(t), (BOOT, len(t)))
    n, w = t.n.values[ix].sum(1), t.w.values[ix].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = n / w
    return (float(t.n.sum() / t.w.sum()), float(np.nanquantile(r, .025)), float(np.nanquantile(r, .975)), int(len(t)))


def logit(p):
    p = np.clip(p, .02, .98)
    return np.log(p / (1 - p))


def fit_logit(X, y):
    X = np.column_stack([np.ones(len(X)), X])

    def f(b):
        z = X @ b
        return np.sum(np.logaddexp(0, z) - y * z) + 1e-3 * np.sum(b[1:] ** 2), X.T @ (1 / (1 + np.exp(-z)) - y) + np.r_[0, 2e-3 * b[1:]]
    return minimize(f, np.zeros(X.shape[1]), jac=True, method="BFGS").x


def apply_logit(b, X):
    return 1 / (1 + np.exp(-(b[0] + X @ b[1:])))


def load_eval(c, out):
    px = q(c, f"SELECT game_date d, name_key nk, prop, strike, bid, ask, bid_board, ask_board, quote_age_min, trade_age_min, volume FROM {PX}")
    px["d"] = px.d.astype(str)
    pxd = set(px.d)
    ds = ",".join(f"'{d}'" for d in sorted(pxd))
    keys = "game_date d, app, name_key nk, prop, line, side"
    L = q(c, f"""SELECT {keys}, team, opp, game_id, mult, p_mkt, coalesce(special,0) special, side_status,
          coalesce(prediction_market,false)::int pm, extract(epoch from commence_time) tip, extract(epoch from snapshot_ts) snap
        FROM nba_research.x2_legs WHERE game_date IN ({ds}) AND {LEGWHERE}""")
    S = q(c, f"SELECT {keys}, status::text status FROM nba_research.x2_settle_legs WHERE game_date IN ({ds})")
    F = q(c, f"SELECT {keys}, p_win, break_even FROM nba_research.x2_final2_v WHERE game_date IN ({ds})")
    P = q(c, f"SELECT {keys}, p_strict FROM nba_research.x2_strict_price WHERE game_date IN ({ds})")
    k = ["d", "app", "nk", "prop", "line", "side"]
    for t in (L, S, F, P):
        t["d"] = t.d.astype(str)
        t["line"] = t.line.astype(float).round(2)
    L = L.drop_duplicates(k).merge(S.drop_duplicates(k), on=k, how="left").merge(F.drop_duplicates(k), on=k, how="left")
    L = L.merge(P.drop_duplicates(k), on=k, how="left")
    L["season"] = season(L.d.values)
    # playable: evidence exists in 2026-27 (open); earlier seasons "not recorded"
    L = L[np.where(L.season == "2026-27", L.side_status == 1, L.side_status.isna() | (L.side_status == 1))]
    L = L[(L.status.isin(["W", "L", "T", "V"])) & L.tip.notna() & (L.tip > L.snap)]
    L["book"] = L.p_strict.where(L.p_strict.notna(), L.p_mkt)
    L["be"] = be_flat(L.app.values, L.mult.values.astype(float))
    L = L[np.isfinite(L.be)].copy()
    L["half"] = ((L.line % 1) - .5).abs() < 1e-6
    L["y"] = np.where(L.status == "W", 1.0, np.where(L.status == "L", 0.0, np.nan))
    L["ret"] = np.where(L.status == "W", 1 / L.be - 1, np.where(L.status == "L", -1.0, 0.0))
    return px, L


def attach(L, px, spread_max, col=("bid", "ask"), how="lin"):
    D, META = ladders(px, spread_max, col)
    cache = {}
    pa, ex, sp, qa, ta, vo = [], [], [], [], [], []
    for r in L.itertuples():
        key = (r.d, r.nk, r.prop, r.line)
        v = cache.get(key)
        if v is None:
            lad = D.get((r.d, r.nk, r.prop))
            a = at_line(lad, r.line, r.prop, how) if lad else None
            if a is None:
                v = (np.nan, np.nan, np.nan, np.nan, np.nan, np.nan)
            else:
                s = min(lad, key=lambda x: abs(x - r.line))
                m = META[(r.d, r.nk, r.prop)][s]
                v = (a[0], a[1], m[0], m[1], m[2], m[3])
            cache[key] = v
        pa.append(v[0] if r.side == "O" else 1 - v[0]); ex.append(v[1]); sp.append(v[2]); qa.append(v[3]); ta.append(v[4]); vo.append(v[5])
    return L.assign(kal=pa, exact=ex, spread=sp, qage=qa, tage=ta, vol=vo)


def coverage(A, out):
    for (se, app), g in A.groupby(["season", "app"]):
        h = g.kal.notna()
        out("cover", season=se, app=app, days=int(g.d.nunique()), leg_sides=len(g), with_price=float(h.mean()),
            exact_line=float((g.exact == 1).mean()), ladder=float((g.exact == 0).mean()),
            traded_before_cut=float((h & g.tage.notna()).mean()), median_spread=float(g.spread[h].median()) if h.any() else None,
            median_quote_age_min=float(g.qage[h].median()) if h.any() else None,
            median_trade_age_min=float(g.tage[h].median()) if h.any() else None,
            median_volume=float(g.vol[h].median()) if h.any() else None)
    for (se, prop), g in A.groupby(["season", "prop"]):
        out("cover_prop", season=se, prop=prop, leg_sides=len(g), with_price=float(g.kal.notna().mean()), exact_line=float((g.exact == 1).mean()),
            median_spread=float(g.spread.median()) if g.kal.notna().any() else None)


def calibrate(A, out):
    U = A[(A.side == "O") & A.y.notna() & A.kal.notna() & A.book.notna()].drop_duplicates(["d", "nk", "prop", "line"])
    dates = sorted(A.d.unique())
    half = dates[len(dates) // 2]
    models = {"kalshi_raw": ["kal"], "book_raw": ["book"], "f21_raw": ["p_win"]}
    fits = {"kal_recal": ["kal"], "book_recal": ["book"], "book+kal": ["book", "kal"], "f21_recal": ["p_win"],
            "f21+kal": ["p_win", "kal"], "f21+book+kal": ["p_win", "book", "kal"]}
    W = U[U.p_win.notna()]
    tr, te = W[W.d < half], W[W.d >= half]
    P = {}
    for n, c in models.items():
        P[n] = te[c[0]].values.astype(float)
    for n, cols in fits.items():
        if len(tr) > 200:
            b = fit_logit(np.column_stack([logit(tr[x].values) for x in cols]), tr.y.values)
            P[n] = apply_logit(b, np.column_stack([logit(te[x].values) for x in cols]))
            out("blend_coef", model=n, intercept=float(b[0]), coefs={x: float(v) for x, v in zip(cols, b[1:])}, n_train=len(tr), split_date=half)
    y = te.y.values
    ll = {n: -(y * np.log(np.clip(p, .02, .98)) + (1 - y) * np.log(1 - np.clip(p, .02, .98))) for n, p in P.items()}
    for n in ll:
        d = boot(te.d.values, ll[n] - ll["book_raw"], np.ones(len(te)))
        d2 = boot(te.d.values, ll[n] - ll["f21_raw"], np.ones(len(te)))
        out("calib_test", model=n, n=len(te), logloss=float(ll[n].mean()), brier=float(np.mean((P[n] - y) ** 2)),
            d_vs_book=d[:3], d_vs_f21=d2[:3])
    for label, g in (("all_dates", U), ):
        for se, s in g.groupby("season"):
            for col in ("kal", "book", "p_win"):
                t = s[s[col].notna()]
                p = np.clip(t[col].values.astype(float), .02, .98)
                out("calib_season", season=se, src=col, n=len(t), mean_p=float(p.mean()), hit=float(t.y.mean()),
                    logloss=float(np.mean(-(t.y * np.log(p) + (1 - t.y) * np.log(1 - p)))))
        for col in ("kal", "book"):
            b = pd.cut(g[col], [0, .1, .2, .3, .4, .45, .5, .55, .6, .7, .8, .9, 1])
            for iv, t in g.groupby(b, observed=True):
                out("reliab", src=col, bin=str(iv), n=len(t), mean_p=float(t[col].mean()), hit=float(t.y.mean()))
    for ex, t in U.groupby("exact"):
        for col in ("kal", "book"):
            p = np.clip(t[col].values, .02, .98)
            out("exact_vs_ladder", exact=int(ex), src=col, n=len(t), logloss=float(np.mean(-(t.y * np.log(p) + (1 - t.y) * np.log(1 - p)))))
    # disagreement: when kalshi and book differ, who is right
    U = U.assign(gap=U.kal - U.book)
    for lo, hi in ((-1, -.08), (-.08, -.04), (-.04, 0), (0, .04), (.04, .08), (.08, 1)):
        t = U[(U.gap >= lo) & (U.gap < hi)]
        if len(t):
            out("disagree_over", gap_lo=lo, gap_hi=hi, n=len(t), book=float(t.book.mean()), kalshi=float(t.kal.mean()), hit=float(t.y.mean()))
    return half, fits


def add_blends(A, half, fits, out):
    """blend fitted on the first half of dates (one row per player-prop-line, over side); applied to every leg."""
    U = A[(A.side == "O") & A.y.notna() & A.kal.notna() & A.book.notna() & A.p_win.notna() & (A.d < half)].drop_duplicates(["d", "nk", "prop", "line"])
    cols = ["p_win", "book", "kal"]
    A["blend"] = np.nan
    if len(U) > 200:
        b = fit_logit(np.column_stack([logit(U[x].values) for x in cols]), U.y.values)
        m = A[cols].notna().all(axis=1)
        p = apply_logit(b, np.column_stack([logit(A.loc[m, x].values) for x in cols]))
        # symmetric over / under: average with the mirrored fit
        pm = 1 - apply_logit(b, np.column_stack([logit(1 - A.loc[m, x].values) for x in cols]))
        A.loc[m, "blend"] = (p + pm) / 2
    return A


RANKERS = {"kalshi": "kal", "book": "book", "f21": "p_win", "blend": "blend"}


def topn(G, col, n):
    s = G.assign(edge=G[col] - G.be).sort_values(["d", "edge", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    s = s.drop_duplicates(["d", "nk"])
    return s[s.groupby("d").cumcount() < n]


def app_pool(A, app, variant):
    g = A[(A.app == app) & A.kal.notna()]
    if app == "prizepicks":
        g = g[g.half]
        if variant == "reg_only":
            g = g[g.special == 0]
    if app == "underdog" and variant != "with_pm":
        g = g[g.pm == 0]
    return g


def variants_for(app):
    return {"prizepicks": ["main", "reg_only"], "underdog": ["main", "with_pm"]}.get(app, ["main"])


def flat_eval(A, half, out, tag):
    for app in APPS:
        for var in variants_for(app):
            base = app_pool(A, app, var)
            if not len(base):
                continue
            base = base[base.book.notna() & base.p_win.notna()]          # same legs for every ranker
            for side, G in (("both", base), ("MORE", base[base.side == "O"]), ("LESS", base[base.side == "U"])):
                if side != "both" and tag != "main":
                    continue
                for se, S in G.groupby("season"):
                    r = boot(S.d.values, S.ret.values, np.ones(len(S)))
                    out("flat", tag=tag, app=app, var=var, side=side, season=se, ranker="random", n=0, part="all", legs=len(S), days=r[3], roi=r[0], lo=r[1], hi=r[2])
                for rk, col in RANKERS.items():
                    for n in (5, 10, 20):
                        T = topn(G[G[col].notna()], col, n)
                        parts = [("all", T), ("test_half", T[T.d >= half])]
                        parts += [("m" + m, t) for m, t in T.groupby(T.d.str[:7])] if (n == 10 and side == "both" and tag == "main") else []
                        parts += [("edge_pos", T[T.edge > 0])]
                        for pn, P in parts:
                            for se, t in P.groupby("season"):
                                r = boot(t.d.values, t.ret.values, np.ones(len(t)))
                                out("flat", tag=tag, app=app, var=var, side=side, season=se, ranker=rk, n=n, part=pn, legs=len(t), days=r[3],
                                    roi=r[0], lo=r[1], hi=r[2], hit=float(t.y.mean()) if t.y.notna().any() else None)
                    if side == "both" and tag == "main" and rk != "kalshi":
                        for n in (5, 10, 20):
                            a, b = topn(G[G.blend.notna()], "kal", n), topn(G[G.blend.notna()], col, n)
                            for se in sorted(a.season.unique()):
                                x, z = a[a.season == se], b[b.season == se]
                                da = x.groupby("d").ret.mean() - z.groupby("d").ret.mean()
                                da = da.dropna()
                                r = boot(da.index.values, da.values, np.ones(len(da)))
                                out("paired", app=app, var=var, season=se, n=n, kalshi_minus=rk, diff=r[0], lo=r[1], hi=r[2], days=r[3])


# ---------------------------------------------------------------- slips
STRUCT = {"prizepicks": [("power", 2), ("power", 3), ("power", 4), ("flex", 3), ("flex", 4)],
          "underdog": [("power", 2), ("flex", 3), ("flex", 4)],
          "sleeper": [("power", 2), ("power", 3), ("power", 4), ("flex", 3), ("flex", 4)],
          "fliff": [("power", 2), ("power", 3), ("power", 4)],
          "betr": [("power", 2), ("power", 3), ("power", 4), ("flex", 3), ("flex", 4)]}
STAKE = {"prizepicks": 5, "underdog": 2, "sleeper": 5, "fliff": 10, "betr": 2}


def game_of(r):
    t, o = str(r.team), str(r.opp)
    if t not in ("nan", "") and o not in ("nan", ""):
        return "-".join(sorted((t, o)))
    return str(r.game_id) if str(r.game_id) != "nan" else "x" + r.nk


def pick(rows, n):
    """first n legs, one per player and one per game (no same-game pricing)."""
    sel, games, players = [], set(), set()
    for r in rows:
        g = game_of(r)
        if g in games or r.nk in players:
            continue
        sel.append((r, g))
        games.add(g); players.add(r.nk)
        if len(sel) == n:
            return sel
    return None


def pay(app, st, sel, SL):
    legs = [{"status": r.status, "line_type": "standard", "side": "less" if r.side == "U" else "more", "game_id": g,
             "team": str(r.team) if str(r.team) != "nan" else "x" + r.nk, "player": r.nk,
             "mult": float(r.mult) if app in ("underdog", "sleeper", "fliff") and r.mult == r.mult else 1.0} for r, g in sel]
    return SL.settle_slip(app, st, legs)


def risk(days, pnl, stake_day):
    cum = np.cumsum(pnl)
    peak = np.maximum.accumulate(np.r_[0, cum])[1:]
    run = best = 0
    for x in pnl:
        run = run + 1 if x < -1e-9 else 0
        best = max(best, run)
    dr = dbest = 0
    for w in stake_day:
        dr = 0 if w else dr + 1
        dbest = max(dbest, dr)
    return dict(profit=float(cum[-1]), max_dd=float((peak - cum).max()), losing_run=best, drought_days=dbest,
                losing_days=float(np.mean(pnl < -1e-9)))


def slips(A, half, out):
    import research_x2_settle as SL
    rng = np.random.default_rng(5)
    combined = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, False]))
    bad = Counter()
    for app in APPS:
        base = app_pool(A, app, "main")
        base = base[base.book.notna() & base.p_win.notna()]
        if not len(base):
            continue
        byday = {d: list(g.itertuples()) for d, g in base.groupby("d")}
        order = {rk: {d: sorted([r for r in rows if getattr(r, col) == getattr(r, col)], key=lambda r: (-(getattr(r, col) - r.be), r.nk, r.prop, r.line))
                      for d, rows in byday.items()} for rk, col in RANKERS.items()}
        for st, n in STRUCT[app]:
            for rk in list(RANKERS) + ["random"]:
                res = defaultdict(list)                        # season -> (day, payout multiple or mean of draws)
                for d in sorted(byday):
                    se = byday[d][0].season
                    try:
                        if rk == "random":
                            vals = []
                            for _ in range(60):
                                rows = byday[d]
                                sel = pick((rows[i] for i in rng.permutation(len(rows))), n)
                                if sel:
                                    vals.append(pay(app, st, sel, SL))
                            if vals:
                                res[se].append((d, float(np.mean(vals))))
                        else:
                            sel = pick(order[rk][d], n)
                            if sel:
                                m = pay(app, st, sel, SL)
                                res[se].append((d, m))
                                c = combined[(st, n, rk, se)][d]
                                c[0] += STAKE[app] * (m - 1); c[1] += STAKE[app]; c[2] = c[2] or m > 1
                    except Exception as e:  # noqa
                        bad[(app, st, n, type(e).__name__, str(e)[:80])] += 1
                for se, v in res.items():
                    days = np.array([x[0] for x in v])
                    mlt = np.array([x[1] for x in v])
                    for part, m in (("all", np.ones(len(v), bool)), ("test_half", days >= half)):
                        if not m.any():
                            continue
                        r = boot(days[m], mlt[m] - 1, np.ones(m.sum()))
                        extra = {} if rk == "random" else risk(days[m], STAKE[app] * (mlt[m] - 1), mlt[m] > 1)
                        out("slip", app=app, structure=st, legs=n, ranker=rk, season=se, part=part, slips=int(m.sum()), roi=r[0], lo=r[1], hi=r[2], **extra)
    for (st, n, rk, se), D in combined.items():
        days = np.array(sorted(D))
        pnl = np.array([D[d][0] for d in days]); stake = np.array([D[d][1] for d in days]); win = np.array([D[d][2] for d in days])
        for part, m in (("all", np.ones(len(days), bool)), ("test_half", days >= half)):
            if m.any():
                r = boot(days[m], pnl[m], stake[m])
                out("slip", app="combined", structure=st, legs=n, ranker=rk, season=se, part=part, slips=int(m.sum()), roi=r[0], lo=r[1], hi=r[2],
                    **risk(days[m], pnl[m], win[m]))
    for k, v in bad.items():
        out("slip_refused", app=k[0], structure=k[1], legs=k[2], error=k[3], msg=k[4], n=v)


def evaluate(c):
    rows = []

    def out(section, **r):
        r = {k: (None if isinstance(v, float) and v != v else (round(v, 5) if isinstance(v, float) else v)) for k, v in r.items()}
        rows.append((section, json.dumps(r, default=lambda x: x.item() if isinstance(x, np.generic) else str(x))))
        if section in ("cover", "calib_test", "blend_coef", "interp_loo"):
            log(section, rows[-1][1])

    px, L = load_eval(c, out)
    log(f"eval: {len(px)} quotes, {len(L)} legs, {L.d.nunique()} days")
    D, _ = ladders(px, .20)
    validate(c, D, out)
    half = None
    # main = sqrt-scale interpolation (leave-one-strike-out MAE about 1 point, against 2 for linear); "linear" kept as a check
    for tag, sm, col, how in (("main", .20, ("bid", "ask"), "sqrt"), ("spread10", .10, ("bid", "ask"), "sqrt"),
                              ("at_board", .20, ("bid_board", "ask_board"), "sqrt"), ("exact_only", .20, ("bid", "ask"), "sqrt"),
                              ("linear", .20, ("bid", "ask"), "lin")):
        A = attach(L, px, sm, col, how)
        if tag == "exact_only":
            A.loc[A.exact != 1, "kal"] = np.nan
        if tag == "main":
            coverage(A, out)
            half, fits = calibrate(A, out)
        A = add_blends(A, half, {}, out)
        flat_eval(A, half, out, tag)
        if tag == "main":
            slips(A, half, out)
            sample = A[(A.app == "prizepicks") & A.kal.notna() & (A.side == "O")]
            sample = sample.sample(min(3, len(sample)), random_state=1)
            for r in sample.itertuples():
                out("spot", d=r.d, app=r.app, nk=r.nk, prop=r.prop, line=float(r.line), kal=float(r.kal), exact=float(r.exact), status=r.status,
                    strikes={str(k): round(v, 3) for k, v in D.get((r.d, r.nk, r.prop), {}).items()})
        log("eval tag done", tag, "rows", len(rows))
    c.execute(f"DELETE FROM {RES}")
    with c.cursor() as cur, cur.copy(f"COPY {RES} (section, data) FROM STDIN") as cp:
        for r in rows:
            cp.write_row(r)
    log("results rows", len(rows))


def main():
    c = conn()
    ensure(c)
    if MODE in ("probe", "backfill", "all"):
        M = list_markets()
        log("player-prop-days with markets", len(M), "http", dict(HTTP))
        all_dates = [str(r[0]) for r in c.execute("SELECT DISTINCT game_date FROM nba_research.x2_legs WHERE game_date>='2025-10-01' ORDER BY 1 DESC").fetchall()]
        have = {k[0] for k in M}
        log("our leg dates with any kalshi prop market", sum(d in have for d in all_dates), "of", len(all_dates),
            "first", min((d for d in all_dates if d in have), default=None))
        if os.environ.get("DATES"):
            dates = os.environ["DATES"].split(",")
        elif MODE == "probe":
            dates = [d for d in PROBE_DATES if d in have] or [d for d in all_dates if d in have][:5]
        else:
            dates = all_dates
        backfill(c, M, dates, T0 + BUDGET)
        log("size", c.execute(f"SELECT pg_size_pretty(pg_total_relation_size('{PX}')), count(*), count(distinct game_date) FROM {PX}").fetchone())
    if MODE == "probe":
        polymarket_probe(c)
    if MODE in ("eval", "all", "probe"):
        evaluate(c)
    log("http", dict(HTTP))


if __name__ == "__main__":
    main()
