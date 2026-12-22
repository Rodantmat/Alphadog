#!/usr/bin/env python3
"""RESEARCH round 6, task 3 - injury-aware AVAILABILITY LAYER for a future builder v3.7 (writes ONLY nba_research.x_online_avail and nba_research.x_online6_out; everything else read-only).

avail_asof(conn, d, asof) -> {norm_name: rec} : per (player, game date) the LATEST status at `asof` (the build moment), with timestamps:
   rec = dict(name, team, status (Out|Doubtful|Questionable|Probable|Available), reason_class, snapshot_ts (report publication time), age_min (asof - snapshot_ts),
              first_seen_ts (first report that listed him for that date), n_changes (status changes since first_seen), prev_status, espn_status, espn_ts)
   Source order: production archive nba_daily.injury_report_snapshots (15-minute official reports, complete history), then nba_research.x_online_inj_live (live PDF pulls), then
   ESPN (nba_research.x_online_status kind=injury) as an extra column only. A player absent from the reports is simply not in the dict (= available, "unlisted").
veto_class(rec) -> 'veto' (Out/Doubtful), 'flag' (Questionable), 'ok'.  A builder v3.7 would: skip veto legs, mark flag legs, using rec['age_min'] <= 150 as the staleness guard.

MODE=materialize  DATE=YYYY-MM-DD [ASOF=ts]   store the layer for one date at asof (default: that date's builder built_at, else 22:20Z) into nba_research.x_online_avail (insert-only)
MODE=eval         walk-forward-free diagnostic (the layer has no fitted parameters): who actually sat vs status at BUILD / T120 / T60 / T30, per season, precision / recall (player_game_log truth)
MODE=espn         agreement between the ESPN feed rows (x_online_status) and the official report at the same moment
Env: START END (eval), RUNTAG"""
import os, re, sys, unicodedata, collections, bisect, datetime as dt
import numpy as np, psycopg
import research_online5 as R5
UTC = dt.timezone.utc
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); OUT.append(s)
def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)
def flip(pl):   # "Brown,Jaylen" / "Brown, Jaylen" -> "Jaylen Brown"
    if not pl: return ""
    if "," in pl: a, b = pl.split(",", 1); return b.strip() + " " + a.strip()
    return pl
RANK = {"Out": 0, "Doubtful": 1, "Questionable": 2, "Probable": 3, "Available": 4}
def veto_class(rec): return "veto" if rec["status"] in ("Out", "Doubtful") else ("flag" if rec["status"] == "Questionable" else "ok")

def avail_asof(conn, d, asof):
    H = collections.defaultdict(list)    # norm -> [(snapshot_ts, status, team, name, reason_class)]
    for ts, team, nm, st, rc in conn.execute("""select snapshot_ts, team, player_name, status, reason_class from nba_daily.injury_report_snapshots
            where game_date=%s and snapshot_ts<=%s order by snapshot_ts""", (d, asof)):
        if not nm: continue          # team-level placeholder rows (NOT_YET_SUBMITTED) carry no player: see unsubmitted_teams()
        H[norm(flip(nm))].append((ts, st, team, flip(nm), rc))
    for ts, team, nm, st in conn.execute("select snapshot_ts, team, player, status from nba_research.x_online_inj_live where game_date=%s and snapshot_ts<=%s order by snapshot_ts", (d, asof)):
        k = norm(flip(nm)); 
        if not H[k] or H[k][-1][0] < ts: H[k].append((ts, st, team, flip(nm), None))
    ES = {}
    try:
        for ts, team, nm, st in conn.execute("select snapshot_ts, team, player, status from nba_research.x_online_status where kind='injury' and snapshot_ts<=%s and snapshot_ts>=%s - interval '1 day' order by snapshot_ts", (asof, asof)):
            ES[norm(nm)] = (st, ts)
    except Exception: pass
    out = {}
    for k, L in H.items():
        L.sort(key=lambda x: x[0]); last = L[-1]
        # the report lists a player on every snapshot while he stays listed; count status changes on the listed sequence
        ch = sum(1 for i in range(1, len(L)) if L[i][1] != L[i - 1][1]); prev = None
        for i in range(len(L) - 1, 0, -1):
            if L[i][1] != L[i - 1][1]: prev = L[i - 1][1]; break
        e = ES.get(k)
        out[k] = dict(name=last[3], team=last[2], status=last[1], reason_class=last[4], snapshot_ts=last[0], age_min=(asof - last[0]).total_seconds() / 60,
                      first_seen_ts=L[0][0], n_changes=ch, prev_status=prev, espn_status=e[0] if e else None, espn_ts=e[1] if e else None)
    return out

def unsubmitted_teams(conn, d, asof):
    """teams whose injury report was still NOT_YET_SUBMITTED in the latest report at asof: their availability is UNKNOWN, a builder must not treat 'unlisted' as available for them."""
    r = conn.execute("select max(snapshot_ts) from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts<=%s", (d, asof)).fetchone()[0]
    if r is None: return set()
    return {t for (t,) in conn.execute("select distinct team from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts=%s and status='NOT_YET_SUBMITTED'", (d, r))}

def materialize(conn):
    d = dt.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else conn.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
    asof = dt.datetime.fromisoformat(os.environ["ASOF"]) if os.environ.get("ASOF") else None
    if asof is None:
        r = conn.execute("select min(built_at) from nba_score.final_slips where game_date=%s", (d,)).fetchone()[0]
        if r is None: P(f"MATERIALIZE|{d}|no final_slips rows yet -> skipped (pass ASOF=... to force)"); return
        asof = r
    conn.execute("""create table if not exists nba_research.x_online_avail(game_date date not null, asof_ts timestamptz not null, norm_name text not null, player_name text, team text,
        status text, reason_class text, snapshot_ts timestamptz, age_min numeric, first_seen_ts timestamptz, n_changes int, prev_status text, espn_status text, espn_ts timestamptz,
        veto_class text, loaded timestamptz default now(), primary key (game_date, asof_ts, norm_name))""")
    A = avail_asof(conn, d, asof)
    rows = [(d, asof, k, r["name"], r["team"], r["status"], r["reason_class"], r["snapshot_ts"], round(r["age_min"], 1), r["first_seen_ts"], r["n_changes"], r["prev_status"], r["espn_status"], r["espn_ts"], veto_class(r)) for k, r in A.items()]
    with conn.cursor() as c:
        c.executemany("""insert into nba_research.x_online_avail(game_date,asof_ts,norm_name,player_name,team,status,reason_class,snapshot_ts,age_min,first_seen_ts,n_changes,prev_status,espn_status,espn_ts,veto_class)
            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", rows)
    conn.commit()
    c = collections.Counter(r["status"] for r in A.values())
    P(f"MATERIALIZE|{d}|asof={asof.isoformat()}|teams NOT_YET_SUBMITTED at asof={sorted(unsubmitted_teams(conn, d, asof))}")
    P(f"MATERIALIZE|{d}|asof={asof.isoformat()}|players={len(A)}|{dict(c)}|max_snapshot={max((r['snapshot_ts'] for r in A.values()), default=None)}")

def evaluate(conn):
    ids = {}
    for pid, fn in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players"): ids.setdefault(norm(fn), pid)
    G = collections.defaultdict(list); TD = collections.defaultdict(set); PLAYED = {}
    for pid, d, mi, mu in conn.execute("select replace(player_id,'nba_',''), game_date, coalesce(min,0), matchup from nba_stats.player_game_log where game_date>=date '2025-04-01' order by game_date"):
        ab = R5.ABB.get(mu.split()[0], mu.split()[0]); G[pid].append((d, float(mi), ab)); TD[d].add(ab); PLAYED[(pid, d)] = float(mi)
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    start = dt.date.fromisoformat(os.environ.get("START", "2025-10-21")); end = dt.date.fromisoformat(os.environ.get("END", "2026-12-21"))
    T = collections.defaultdict(lambda: collections.defaultdict(dict))    # anchor -> d -> norm -> status
    first = {}
    for d, a, nm, st, ft, asof in conn.execute("select game_date, anchor, player_name, status, first_tip_ts, asof_ts from nba_research.x_online_inj_t where game_date between %s and %s", (start, end)):
        T[a][d][norm(flip(nm))] = st; first[d] = ft
    P(f"EVAL|anchors: " + " ".join(f"{a}={len(v)}d" for a, v in T.items()))
    def l10(pid, d):
        gl = G.get(pid)
        if not gl: return None
        i = bisect.bisect_left(GD[pid], d); prev = gl[max(0, i - 10):i]
        return None if len(prev) < 5 else (sum(x[1] for x in prev) / len(prev), prev[-1][2], prev[-1][0])
    # universe: players of teams playing on d, last game <= 7 days ago, L10 >= 15
    U = collections.defaultdict(list)    # d -> [(pid, l10min, team, sat)]
    for d in sorted(TD):
        if not (start <= d <= end): continue
        if dt.date(2026, 4, 13) <= d <= dt.date(2026, 10, 19): continue      # playoffs / offseason excluded
        for pid, gl in G.items():
            r = l10(pid, d)
            if r is None or r[1] not in TD[d] or r[0] < 15 or (d - r[2]).days > 7: continue
            U[d].append((pid, r[0], r[1], PLAYED.get((pid, d), 0.0) <= 0.0))
    nm_of = {}
    for n, p in ids.items(): nm_of.setdefault(p, n)
    def season(d): return "25/26" if d < dt.date(2026, 7, 1) else "26/27"
    for stars in (False, True):
        for a in ("T120", "T60", "T30", "BUILD", "P3"):
            S = collections.defaultdict(lambda: collections.Counter()); tot = collections.Counter()
            for d, L in U.items():
                if d not in T[a] or (a in ("BUILD", "P3") and first[d] - dt.datetime(d.year, d.month, d.day, 22, 20 if a == "BUILD" else 21, 20 if a == "BUILD" else 20, tzinfo=UTC) < dt.timedelta(minutes=20)): continue
                for pid, m, tm, sat in L:
                    if stars and m < 24: continue
                    st = T[a][d].get(nm_of.get(pid, ""), "unlisted")
                    for k in (season(d), "both"):
                        S[k][(st, sat)] += 1
            for k in ("25/26", "26/27", "both"):
                c = S[k]; N = sum(c.values()); sats = sum(v for (s_, sat), v in c.items() if sat)
                if not N: continue
                cap = {s_: (c[(s_, True)] + c[(s_, False)], c[(s_, True)]) for s_ in ("Out", "Doubtful", "Questionable", "Probable", "Available", "unlisted")}
                vn = cap["Out"][0] + cap["Doubtful"][0]; vs = cap["Out"][1] + cap["Doubtful"][1]
                qn, qs = cap["Questionable"]
                P(f"EVAL|{'STAR>=24m' if stars else 'ROT>=15m'}|{a}|{k}|universe={N} sat={sats} ({100*sats/N:.1f}%)|veto(Out+Doubtful): n={vn} precision={100*vs/max(vn,1):.1f}% recall={100*vs/max(sats,1):.1f}%|"
                  f"Out n={cap['Out'][0]} sat={100*cap['Out'][1]/max(cap['Out'][0],1):.1f}%|Doubtful n={cap['Doubtful'][0]} sat={100*cap['Doubtful'][1]/max(cap['Doubtful'][0],1):.1f}%|"
                  f"Questionable n={qn} sat={100*qs/max(qn,1):.1f}% (share of all sats {100*qs/max(sats,1):.1f}%)|Probable n={cap['Probable'][0]} sat={100*cap['Probable'][1]/max(cap['Probable'][0],1):.1f}%|"
                  f"Available n={cap['Available'][0]} sat={100*cap['Available'][1]/max(cap['Available'][0],1):.1f}%|unlisted n={cap['unlisted'][0]} sat={100*cap['unlisted'][1]/max(cap['unlisted'][0],1):.2f}% (share of sats {100*cap['unlisted'][1]/max(sats,1):.1f}%)")
    # information arrival: of rotation players who sat, status listed at each anchor
    for a in ("T120", "T60", "T30", "BUILD", "P3"):
        n = o = q = u = 0
        for d, L in U.items():
            if d not in T[a] or (a in ("BUILD", "P3") and first[d] - dt.datetime(d.year, d.month, d.day, 22, 20 if a == "BUILD" else 21, 20 if a == "BUILD" else 20, tzinfo=UTC) < dt.timedelta(minutes=20)): continue
            for pid, m, tm, sat in L:
                if not sat: continue
                st = T[a][d].get(nm_of.get(pid, ""), "unlisted"); n += 1
                o += st in ("Out", "Doubtful"); q += st == "Questionable"; u += st == "unlisted"
        if n: P(f"ARRIVAL|{a}|rotation sat={n}|already Out/Doubtful {100*o/n:.1f}%|Questionable {100*q/n:.1f}%|other listed {100*(n-o-q-u)/n:.1f}%|unlisted {100*u/n:.1f}%")
    # status change T120 -> T30 on players who sat (late information)
    ch = collections.Counter()
    for d, L in U.items():
        if d not in T["T120"] or d not in T["T30"]: continue
        for pid, m, tm, sat in L:
            n_ = nm_of.get(pid, ""); a = T["T120"][d].get(n_, "unlisted"); b = T["T30"][d].get(n_, "unlisted")
            if a != b: ch[(a, b, sat)] += 1
    for (a, b, sat), v in sorted(ch.items(), key=lambda x: -x[1])[:14]: P(f"CHANGE|T120 {a} -> T30 {b}|sat={sat}|n={v}")

def espn_cmp(conn):
    ids = {}
    snaps = [r[0] for r in conn.execute("select distinct snapshot_ts from nba_research.x_online_status where kind='injury' order by 1")]
    for s in snaps:
        d = conn.execute("select (%s at time zone 'America/Los_Angeles')::date", (s,)).fetchone()[0]
        A = avail_asof(conn, d, s)
        E = {norm(nm): (st, team) for nm, team, st in conn.execute("select player, team, status from nba_research.x_online_status where kind='injury' and snapshot_ts=%s", (s,))}
        # only compare ESPN rows whose team plays today (official report lists today's teams only)
        tdy = {r["team"] for r in A.values()}; cc = collections.Counter(); ab = {v: k for k, v in R5.CANON.items()}
        for k, (st, team) in E.items():
            tn = ab.get(R5.ABB.get(team, team))
            if tn not in tdy and tn != "Los Angeles Clippers": continue
            o = A.get(k)
            cc[(st, o["status"] if o else "unlisted")] += 1
        P(f"ESPN|snapshot {s.isoformat()}|date {d}|official players listed={len(A)}|ESPN rows on playing teams={sum(cc.values())}|" + "; ".join(f"ESPN {a} / official {b}: {v}" for (a, b), v in sorted(cc.items(), key=lambda x: -x[1])))
        offo = sum(1 for r in A.values() if r["status"] in ("Out", "Doubtful")); both = sum(v for (a, b), v in cc.items() if a == "Out" and b in ("Out", "Doubtful"))
        P(f"ESPN|official Out/Doubtful={offo}|of which ESPN also Out={both} ({100*both/max(offo,1):.0f}%)")

if __name__ == "__main__":
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    mode = os.environ.get("MODE", "eval")
    if mode == "materialize": materialize(conn)
    elif mode == "espn": espn_cmp(conn)
    else: evaluate(conn)
    conn.execute("create table if not exists nba_research.x_online6_out(tag text, ts timestamptz default now(), line text)")
    with conn.cursor() as c: c.executemany("insert into nba_research.x_online6_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r6_" + mode), l[:3000]) for l in OUT])
    conn.commit(); print("SAVED", len(OUT))
