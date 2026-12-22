"""LATE LINE VERIFY (round 6, task 3): read-only check of builder slips' legs against the NEWEST raw pull of the leg's own app (nba_market.board_snapshots).
Status per leg: ok (exact player/market/side/line still listed), moved (listed at other line(s) only; near = closest), gone (player/market/side not listed),
unverifiable (no pull rows for that app/date). Writes nba_research.x_extra_line_verify (own table, rows for the date replaced). Never edits slips.
Env: DATE (default today PT), ASOF (timestamp: only pulls at or before it, for tests), DRY=1.
Intended use: called by the health workflow (TOOL=lineverify) right before the T-60/T-30 re-check slots, or by a later re-check version as a flag source."""
import os, re, json, collections, datetime
import psycopg
PM = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "steals": "player_steals", "blocks": "player_blocks",
      "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists",
      "reb_ast": "player_rebounds_assists", "fantasy_score": "player_fantasy_points"}
nz = lambda s: re.sub(r"[^a-z]", "", str(s or "").lower())
CAND_RE = r"^(UD2|UD4|PP5|SL5|FL5)_[0-9]+$"
c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0")
today = c.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
d = datetime.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else today
asof = os.environ.get("ASOF")
names = {pid: nm for pid, nm in c.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
S = c.execute("select app, cand, legs from nba_score.final_slips where game_date=%s and cand ~ %s order by 1,2", (d, CAND_RE)).fetchall()
BOOK = {"underdog": "underdog", "prizepicks": "prizepicks", "sleeper": "sleeper", "fliff": "fliff"}
snap = {}
for app in {a for a, _, _ in S}:
    q = "select player, market_key, side, line, snapshot_ts from nba_market.board_snapshots where bookmaker=%s and game_date=%s" + (" and snapshot_ts<=%s" if asof else "") + " order by snapshot_ts"
    rows = c.execute(q, (BOOK[app], d) + ((asof,) if asof else ())).fetchall()
    last = max((r[4] for r in rows), default=None)
    ix = collections.defaultdict(dict)
    for p, mk, sd, ln, ts in rows:
        if ts == last or True: ix[(nz(p), mk.replace("_alternate", ""), sd)][float(ln)] = ts   # lines ever listed; freshness handled below
    # keep only lines from the newest pull cluster per app: those with ts >= last - 30 min
    ix2 = collections.defaultdict(dict)
    for p, mk, sd, ln, ts in rows:
        if last and (last - ts).total_seconds() <= (14400 if app == 'prizepicks' else 1800): ix2[(nz(p), mk.replace("_alternate", ""), sd)][float(ln)] = ts
    snap[app] = (ix2, last, len(rows))
out = []; cnt = collections.Counter()
for app, cand, legs in S:
    ix, last, n = snap[app]
    for l in legs:
        nm = nz(l.get("player") or names.get(l["pid"])); mk = PM.get(l["prop"])
        if not n or mk is None: st, near = "unverifiable", None
        else:
            cl = ix.get((nm, mk, l["side"]), {})
            if not cl: st, near = "gone", None
            elif float(l["line"]) in cl: st, near = "ok", float(l["line"])
            else: st, near = "moved", min(cl, key=lambda x: (abs(x - float(l["line"])), x))
        cnt[(app, st)] += 1
        out.append((d, app, cand, l["pid"], l["prop"], l["side"], float(l["line"]), l.get("line_type") or l.get("lt"), st, near, last))
print(f"LINEVERIFY|{d}|slips={len(S)}|legs={len(out)}|asof={asof}|newest pulls " + ", ".join(f"{a}={v[1]}" for a, v in snap.items()))
for (app, st), n in sorted(cnt.items()): print(f"LINEVERIFY|{app}|{st}|{n}")
bad = [o for o in out if o[8] in ("moved", "gone")]
for o in bad[:30]: print(f"LINEVERIFY|FLAG|{o[1]}|{o[2]}|{names.get(o[3])} {o[4]} {o[5]} {o[6]} -> {o[8]} near={o[9]}")
if not os.environ.get("DRY"):
    c.execute("""create table if not exists nba_research.x_extra_line_verify(game_date date, app text, cand text, pid text, prop text, side text, line double precision, line_type text,
        status text, near double precision, newest_pull timestamptz, checked_at timestamptz default now())""")
    c.execute("delete from nba_research.x_extra_line_verify where game_date=%s", (d,))   # own table only
    for o in out: c.execute("insert into nba_research.x_extra_line_verify(game_date,app,cand,pid,prop,side,line,line_type,status,near,newest_pull) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", o)
