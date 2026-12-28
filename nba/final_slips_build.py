"""FINAL SLIPS BUILDER v3.8-shadow-forward (v3.7-composition + SHADOW-only stake-0 forward-test sets; owner 2026-12-22: wire the final candidates; rule: positive in 2025-26 AND 2026-27).
v3.8 ADDS ONLY (every v3.7 set, leg, note, stake and summary line stays byte-identical; record: nba/research/AGENT_BUILDER_V38_LOG.md). SHADOW, stake 0, never placeable:
  UDG2 (2P x10) / UDG4 (4F x6) T.535 RK7 key hier:p player cap 10 = ROI r12 frozen gate tr10>=.6 (tr10 = mean of daily mean(won) of the same player/prop/side over the last 10 EARLIER appearance days,
  game_date < build date, any line_type, >=6 days else fail; applied after ranking/RK cut); UDG2N / UDG4N = ungated twins (tr10 only logged);
  UDB59/UDH59 (T.59 P3L2G6), UDB57/UDH57 (T.57 P4L3G8), UDBD/UDHD (depth-aware T .59/.57/.55, D=20, P4L3G8) = structure r13. New-set log fields: first_tip, pool_depth, T_used, depth_by_T, gated/ungated pool.
Builds daily slips from the LIVE board (nba_score.board_roi, built after the injury reports) into the NEW table
nba_score.final_slips only. First snapshot per (game_date, app, cand) wins. Grades after games from nba_stats.player_game_log.
POOL METHOD (research ADDENDUM72, evaluator nba/research_pool_slips.py): a bucket (side, prop, line_type, rank-in-day by
sort key K = hit_rate_est x MM for UD / hit_rate_est otherwise, <= RK) qualifies when pooled n>=60 and v=avg(won*MM) >= T over 2025-26 + 2026-27 and
2026-27 (n>=15) is not below T. Qualification is recomputed from nba_research.legs_graded at every build. Slips are filled greedily from qualified legs
(payout-aware key sr), distinct player + team inside a slip, player cap 2 per day, any two slips of one app share at most 1 player.
Sets (v3.7; evidence: nba/research/AGENT_STRUCTURE_LOG_R10.md + R9, AGENT_COMPOSITION_LOG_ENTRY7.md, AGENT_ROI_LOG_ENTRY7.md; table = SPECS below):
  PRIMARY (UD, stake 0.3u each, lines regular+lower_payout, placeable legs only, playoff days skipped, qualification without season veto, caps P3 L2 G6, <=1 shared player between ALL primary slips):
    UDBR  2-pick Standard x2 (T.55 RK5) + 4-pick Flex x1 (T.55 RK3), fill key sr (hre x MM)
    UDHR  same sets, fill key rav_hand_shr (rank-average of hand blend and shr = .4 pv + .3 + 1e-4 ev), built after UDBR so slips never share 2+ players
  SHADOW UD: UD4 Flex 4-pick x3 T.545 RK3 all line types 0.2u (composition r7) | UD2 Standard 2-pick x3 T.54 RK5 0.3u (kept) | UD4X2 Flex 4-pick x2 T.54 RK3 chained after UDBR 0.2u |
    UD2X6 Standard 2-pick x6 T.545 RK5 regular+lower 0.2u | UDTH threes 2-pick x2 T.55 RK5 0.1u | SHXH / SHXN = UDBR sets filled by hier:p (roi r7 calibrated key) / hier:p with Over legs dropped, 0.1u
  SHADOW PP: PP5 Flex 5-pick x3 T.54 RK4 0.4u | PP4F57 Flex 4-pick x3 T.57 RK5 0.1u | PP5F57 Flex 5-pick x3 T.57 RK5 0.1u (regular + standard only)
  SHADOW derived (UNCONFIRMED payouts, stake 0, tracked only): SL5 sleeper, FL5 fliff (Flex 5-pick x3 T.55 RK5, pool from UD regular legs on that app's board)
  Betr: no composition is positive in both seasons -> none.
AVAILABILITY LAYER v3.7: before ranking, legs whose player is Out/Doubtful on the latest official report (nba_research.x_online_avail veto_class=veto, fallback x_online_inj_live) are removed in EVERY pool; counts logged.
HYGIENE v3.6 (no change to thresholds, ranking keys, set definitions or stakes):
  1. UD pools (all structures, and the UD pool feeding SL5/FL5) remove legs whose LATEST nba_market.ud_line_flags row for
     (normalised player, base_market of the prop, line) has prediction_market or hide set BEFORE ranking (ranks are among placeable legs; qualify() history untouched).
  2. every leg stores player (nba_ref.players), tier (R; Betr REGULAR), factor (app's own board mult), line_type (never null), event_id (best effort).
  3. date guard: target = DATE or today PT; needs latest board date == target, board built on the target PT date, a same-slate injury snapshot
     within INJLAGH (3) hours before the board; otherwise skip unless FORCE=1; a forced / non-today run is flagged 'BACKFILL/' in payout_note.
  4. PP legs must be line_type regular AND standard in the newest pp_board_row run at or before the board build (goblin/demon/moved/missing dropped).
  5. MODE=selfcheck asserts the rules on a dry run + audits nba_score.final_slips (read only). DRY=1 runs snapshot without inserting.
Env: MODE=snapshot|grade|both|selfcheck  DATE=YYYY-MM-DD  MAXAGEH=6  FORCE=1  DRY=1  INJLAGH=3
"""
import os, re, sys, json, datetime, unicodedata, collections
import psycopg

MODE = os.environ.get("MODE", "both")
RL = ["regular", "lower_payout"]
# v3.7 specs. stages = (size, n slips, T, RK, fill key). caps = (player, leg(player,prop,side), game) per day inside the chain incl. 'prior' sets.
# 'prior' = sets whose slips count for caps and for the <=1 shared player rule (primary chain UDBR -> UDHR; UD4X2 chained after UDBR like the engine). veto = season veto in qualify().
# Research engine (research_structure_r8/r9/r10): UDBR/UDHR = udb_sets(.55, key) = [2P x2 T.55 RK5, 4F x1 T.55 RK3], excl higher_payout, veto none, placeable-rank universe, P3L2G6.
SPECS = [
    dict(name="UDBR", app="underdog", src="underdog", lts=RL, role="PRIMARY", stake=0.3, veto=False, caps=(2, 2, 6), prior=[], stages=[(2, 2, .55, 5, "sr"), (4, 1, .55, 3, "sr")]),
    dict(name="UDHR", app="underdog", src="underdog", lts=RL, role="PRIMARY", stake=0.3, veto=False, caps=(3, 2, 6), prior=["UDBR"], stages=[(2, 2, .55, 5, "rav_hand_shr"), (4, 1, .55, 3, "rav_hand_shr")]),
    dict(name="UD4", app="underdog", src="underdog", lts=None, role="SHADOW", stake=0.2, veto=True, caps=(2, 99, 99), prior=[], stages=[(4, 3, .545, 3, "sr")]),   # old primary, composition r7: T.545 RK3
    dict(name="UD2", app="underdog", src="underdog", lts=None, role="SHADOW", stake=0.3, veto=True, caps=(2, 99, 99), prior=[], stages=[(2, 3, .54, 5, "sr")]),     # kept: separate pool
    dict(name="UD4X2", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.2, veto=False, caps=(2, 2, 6), prior=["UDBR"], stages=[(4, 2, .54, 3, "sr")]),  # structure r10: 4Fx2 T.54 RK3 after UDBR
    dict(name="UD2X6", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.2, veto=True, caps=(2, 99, 99), prior=[], stages=[(2, 6, .545, 5, "sr")]),       # composition r7: UD2x6 Standard T.545 RK5
    dict(name="UDTH", app="underdog", src="underdog", lts=RL, props=["threes_made"], role="SHADOW", stake=0.1, veto=False, caps=(2, 2, 6), prior=[], stages=[(2, 2, .55, 5, "sr")]),  # structure r10: threes 2Px2 T.55
    dict(name="SHXH", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.1, veto=False, caps=(2, 2, 6), prior=[], stages=[(2, 2, .55, 5, "ph"), (4, 1, .55, 3, "ph")]),  # roi r7: hier:p fill
    dict(name="SHXN", app="underdog", src="underdog", lts=RL, over_drop=True, role="SHADOW", stake=0.1, veto=False, caps=(2, 2, 6), prior=[], stages=[(2, 2, .55, 5, "ph"), (4, 1, .55, 3, "ph")]),  # roi r7: hier:p + Over drop
    dict(name="PP5", app="prizepicks", src="prizepicks", lts=["regular"], role="SHADOW", stake=0.1, veto=True, caps=(2, 99, 99), prior=[], stages=[(5, 3, .54, 4, "sr")]),   # composition r7: T.54 RK4; stake 0.4->0.1 per composition r9 (nested PP5F -4.5)
    dict(name="PP4F57", app="prizepicks", src="prizepicks", lts=["regular"], role="SHADOW", stake=0.1, veto=True, caps=(2, 99, 99), prior=[], stages=[(4, 3, .57, 5, "sr")]),  # structure r10
    dict(name="PP5F57", app="prizepicks", src="prizepicks", lts=["regular"], role="SHADOW", stake=0.1, veto=True, caps=(2, 99, 99), prior=[], stages=[(5, 3, .57, 5, "sr")]),  # structure r10
    dict(name="SL5", app="sleeper", src="underdog", lts=["regular"], role="SHADOW", stake=0.0, veto=True, caps=(2, 99, 99), prior=[], stages=[(5, 3, .55, 5, "sr")]),   # tracked only: payouts unconfirmed
    dict(name="FL5", app="fliff", src="underdog", lts=["regular"], role="SHADOW", stake=0.0, veto=True, caps=(2, 99, 99), prior=[], stages=[(5, 3, .55, 5, "sr")]),     # tracked only: payouts unconfirmed
    # --- v3.8 SHADOW (stake 0): ROI r12 frozen tr10 gate (S1-S7)
    dict(name="UDG2", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(10, 99, 99), prior=[], gate=dict(w=10, minp=6, thr=.6, apply=True), stages=[(2, 10, .535, 7, "ph")]),
    dict(name="UDG4", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(10, 99, 99), prior=[], gate=dict(w=10, minp=6, thr=.6, apply=True), stages=[(4, 6, .535, 7, "ph")]),
    dict(name="UDG2N", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(10, 99, 99), prior=[], gate=dict(w=10, minp=6, thr=.6, apply=False), stages=[(2, 10, .535, 7, "ph")]),  # ungated twin
    dict(name="UDG4N", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(10, 99, 99), prior=[], gate=dict(w=10, minp=6, thr=.6, apply=False), stages=[(4, 6, .535, 7, "ph")]),   # ungated twin
    # --- structure r13 forward test (SPEC_STRUCTURE_R13_FORWARD.md)
    dict(name="UDB59", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(2, 2, 6), prior=[], stages=[(2, 2, .59, 5, "sr"), (4, 1, .59, 3, "sr")]),
    dict(name="UDH59", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(3, 2, 6), prior=["UDB59"], stages=[(2, 2, .59, 5, "rav_hand_shr"), (4, 1, .59, 3, "rav_hand_shr")]),
    dict(name="UDB57", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(3, 3, 8), prior=[], stages=[(2, 2, .57, 5, "sr"), (4, 1, .57, 3, "sr")]),
    dict(name="UDH57", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(4, 3, 8), prior=["UDB57"], stages=[(2, 2, .57, 5, "rav_hand_shr"), (4, 1, .57, 3, "rav_hand_shr")]),
    dict(name="UDBD", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(3, 3, 8), prior=[], stages=[(2, 2, .55, 5, "sr"), (4, 1, .55, 3, "sr")], tdepth=(20, [.59, .57, .55])),
    dict(name="UDHD", app="underdog", src="underdog", lts=RL, role="SHADOW", stake=0.0, veto=False, caps=(4, 3, 8), prior=["UDBD"], stages=[(2, 2, .55, 5, "rav_hand_shr"), (4, 1, .55, 3, "rav_hand_shr")], tdepth=(20, [.59, .57, .55])),
]
V38 = {"UDG2", "UDG4", "UDG2N", "UDG4N", "UDB59", "UDH59", "UDB57", "UDH57", "UDBD", "UDHD"}   # v3.8 shadow sets (own counters)
V38_CHAIN = {"UDH59": "UDB59", "UDH57": "UDB57", "UDHD": "UDBD"}
LAST38 = {}   # counters of the last plan() for the v3.8 sets
PAY = {("underdog", 2): ("S", {2: 3.5}), ("underdog", 4): ("F", {4: 7.2, 3: 1.5}),
       ("prizepicks", 4): ("F", {4: 6.0, 3: 1.5}),
       ("prizepicks", 5): ("F", {5: 10.0, 4: 2.0, 3: 0.4}), ("sleeper", 5): ("F", {5: 10.0, 4: 2.0, 3: 0.4}),
       ("fliff", 5): ("F", {5: 10.0, 4: 2.0, 3: 0.4})}
STAKE = {sp["name"]: sp["stake"] for sp in SPECS}  # units/slip (structure r10 final stake table; shadow 0.1-0.4, derived Sleeper/Fliff 0)
UNCONF = {"sleeper", "fliff"}
CAP, SHARE, N1, N2 = 2, 1, 60, 15


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS nba_score.final_slips(
        game_date date NOT NULL, app text NOT NULL, cand text NOT NULL, structure text NOT NULL, legs jsonb NOT NULL,
        stake double precision NOT NULL DEFAULT 1, payout_note text, board_built_at timestamptz,
        built_at timestamptz NOT NULL DEFAULT now(), status text NOT NULL DEFAULT 'pending', hits int, voids int,
        profit double precision, graded_at timestamptz, PRIMARY KEY (game_date, app, cand))""")


def team_map(conn, d):
    t = {}
    for pid, tid in conn.execute("""select distinct on (replace(player_id,'nba_','')) replace(player_id,'nba_',''), team_id
        from nba_stats.player_game_log where game_date<=%s order by 1, game_date desc""", (d,)):
        t[pid] = tid
    return t


_QC = {}  # per-process cache: graded history rows per app, rank aggregates per (app, line types, RK)


def ud_bad_mult(lt, mult):
    """Underdog pricing defect (SEASON_BAR_P4): a discounted or boosted line stored with a price it cannot pay, mostly the standard 1.7857 default."""
    if mult is None: return False
    return (lt == "lower_payout" and float(mult) >= 1.78) or (lt == "higher_payout" and float(mult) <= 1.79)


def qualify(conn, app, lts, T, RK):
    """buckets (side,prop,line_type) -> loosest qualifying rank (v3.6 behaviour, season veto on)."""
    return qualify_full(conn, app, lts, T, RK, True)[0]


def qualify_full(conn, app, lts, T, RK, veto=True):
    """(buckets (side,prop,line_type) -> loosest qualifying rank, pv {(bucket, rank): pooled v}) from legs_graded (2025-26 and 2026-27 blocks).
    veto=False = research engine veto 'none' (UDBR/UDHR/UD4X2/UDTH): pooled n>=60 and v>=T only."""
    # v3.8: history = legs_graded (pri 1) UNION legs_graded_live (pri 2, not voided / playoff / play-in), deduped on the leg key preferring legs_graded
    try:
        mx = conn.execute("select max(game_date) from nba_research.legs_graded_live").fetchone()[0]
        yst = (datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-8))) - datetime.timedelta(days=1)).date()
        if mx is None or (yst - mx).days > 2:
            print(f"WARNING: legs_graded_live max(game_date)={mx} is more than 2 days behind yesterday PT ({yst}); qualify() history is stale")
    except Exception as e:
        print(f"WARNING: legs_graded_live guard failed: {e}")
    if app not in _QC: _QC[app] = conn.execute("""select game_date, side, prop, line_type, won, mult, hr from (
        select distinct on (game_date, app, player_id, prop, line, side, line_type) game_date, side, prop, line_type, won, mult, coalesce(hit_rate_d, hit_rate_est) as hr from (
          select 1 as pri, game_date, app, player_id, prop, line, side, line_type, won, mult, hit_rate_d, hit_rate_est from nba_research.legs_graded
            where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null
          union all
          select 2 as pri, game_date, app, player_id, prop, line, side, line_type, won, mult, hit_rate_d, hit_rate_est from nba_research.legs_graded_live
            where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null
              and not coalesce(voided, false) and not coalesce(is_playoff, false) and not coalesce(is_playin, false)
        ) u order by game_date, app, player_id, prop, line, side, line_type, pri) d""", (app, app)).fetchall()
    rows = _QC[app]
    ck = (app, tuple(lts) if lts else None, RK); agg = _QC.get(ck)
    if agg is None:
        by = collections.defaultdict(list)
        for d, s, p, lt, w, m, h in rows:
            if lts and lt not in lts: continue
            if app == "underdog" and ud_bad_mult(lt, m): continue  # mispriced history never qualifies a bucket
            mm_ = float(m) / 1.7857 if app == "underdog" else 1.0
            by[(d, s, p, lt)].append((float(h or 0) * mm_, float(w), mm_))  # rank key K = hit_rate x MM (UD) / hit_rate (others)
        agg = collections.defaultdict(lambda: [0, 0.0])
        for (d, s, p, lt), L in by.items():
            L.sort(key=lambda x: -x[0]); blk = 2 if d >= __import__("datetime").date(2026, 7, 1) else 1
            for i, (h, w, mm) in enumerate(L[:RK]):
                for r in range(i + 1, RK + 1):
                    a = agg[((s, p, lt), r, blk)]; a[0] += 1; a[1] += w * mm
        _QC[ck] = agg
    qb = {}; pv = {}
    for (b, r, k), a in agg.items():
        if k != 1: continue
        a2 = agg.get((b, r, 2)) or [0, 0.0]
        n = a[0] + a2[0]; tot = a[1] + a2[1]
        # ranking-agent spec: pooled n>=60 and v>=T, veto when 2026-27 has n>=15 and v2<T
        if n >= N1 and tot / n >= T and not (veto and a2[0] >= N2 and a2[1] / a2[0] < T): qb[b] = max(qb.get(b, 0), r); pv[(b, r)] = tot / n
    return qb, pv


def board_legs(conn, d, app, lts, keep=None):
    rows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line_type, line, mult, hit_rate_est, score_roi, hit_rate_d, score_certified from nba_score.board_roi
        where game_date=%s and app=%s and hit_rate_est is not null""", (d, app)).fetchall()
    by = collections.defaultdict(list)
    for pid, prop, side, lt, line, mult, h, sr, hd, cert in rows:  # rank AND sort key K = hre x MM (UD) / hre (others); live score_roi is the unfitted hand blend, not used
        if lts and lt not in lts: continue
        if app == "underdog" and ud_bad_mult(lt, mult): continue  # mispriced row never enters selection
        if keep is not None and not keep(pid, prop, float(line)): continue  # v3.6: unplaceable legs are removed BEFORE ranking
        by[(side, prop, lt)].append(dict(pid=pid, prop=prop, side=side, lt=lt, line=float(line), mult=None if mult is None else float(mult), factor=None if mult is None else float(mult), hre=float(h), sr=float(h) * ((float(mult) / 1.7857) if (app == "underdog" and mult is not None) else 1.0),
                                                  ev=float(h) * ((float(mult) / 1.7857) if (app == "underdog" and mult is not None) else 1.0), hand=_hand(h, mult, hd, cert)))
    for L in by.values(): L.sort(key=lambda x: (-x["sr"], -x["hre"], x["pid"]))  # deterministic tie-break
    return by


def build(cands, size, ns, team):
    slips, pc = [], {}
    for _ in range(ns):
        cur, ts, ps = [], set(), set()
        for c in cands:
            if len(cur) == size: break
            t = team.get(c["pid"])
            if t is None or t in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
            if any(len((ps | {c["pid"]}) & {x["pid"] for x in S}) > SHARE for S in slips): continue
            cur.append(dict(c, team=t)); ts.add(t); ps.add(c["pid"])
        if len(cur) < size: break
        slips.append(cur)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
            "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals", "pra": "player_points_rebounds_assists",
            "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists",
            "points_q1": "player_points_q1", "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1",
            "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}
PP_STAT_PROP = {"Points": "points", "Rebounds": "rebounds", "Assists": "assists", "3-PT Made": "threes_made", "Blocked Shots": "blocks", "Steals": "steals",
                "Turnovers": "turnovers", "Blks+Stls": "stocks", "Pts+Rebs+Asts": "pra", "Pts+Rebs": "pts_reb", "Pts+Asts": "pts_ast", "Rebs+Asts": "reb_ast",
                "Personal Fouls": "personal_fouls", "Fantasy Score": "fantasy_score", "Double-Double": "double_double", "FG Made": "fgm", "FG Attempted": "fga",
                "Free Throws Made": "ftm", "Free Throws Attempted": "fta", "3-PT Attempted": "fg3a", "Offensive Rebounds": "oreb", "Defensive Rebounds": "dreb",
                "Triple-Double": "triple_double"}
PP_TS = re.compile(r"pp_payout_map_(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z")


def norm(n):
    """accent/punctuation/suffix-insensitive player key (same idea as the screen's normalised name)."""
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)


def names_map(conn):
    return {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}


def ud_flags(conn, d):
    """(norm player, base_market, line) -> (prediction_market, hide) from the LATEST snapshot row group of that key (several rows per key exist:
    one per snapshot and per alt/non-alt market_key; a naive join over all snapshots overstates the flags)."""
    rows = conn.execute("""select player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by player, base_market, line) mx
        from nba_market.ud_line_flags where game_date=%s) t where fetched_at=mx group by 1,2,3""", (d,)).fetchall()
    return {(norm(p), bm, round(float(l), 2)): (bool(pr), bool(h)) for p, bm, l, pr, h in rows}


def ud_reason(flags, name, prop, line):
    """'prediction' | 'hide' | '' (clean) | None (cannot be verified: prop has no UD market mapping or the key is not in ud_line_flags)."""
    bm = PROP2MKT.get(prop)
    if bm is None: return None
    f = flags.get((norm(name), bm, round(float(line), 2)))
    if f is None: return None
    return "prediction" if f[0] else ("hide" if f[1] else "")


def pp_run(conn, bt):
    """newest pp_board_row run at or before bt (bt None -> newest): {(norm player, prop): [(line, odds, game)]}, run_file."""
    runs = [r[0] for r in conn.execute("select distinct run_file from nba_market.pp_board_row order by 1 desc limit 400")]
    pick = None
    for rf in runs:
        m = PP_TS.search(rf or "")
        if not m: continue
        ts = datetime.datetime(*[int(x) for x in m.groups()], tzinfo=datetime.timezone.utc)
        if bt is None or ts <= bt: pick = rf; break
    if pick is None: return {}, None
    by = collections.defaultdict(list)
    for p, st, l, o, g in conn.execute("select player, stat, line, odds, game from nba_market.pp_board_row where run_file=%s", (pick,)):
        pr = PP_STAT_PROP.get(st)
        if pr: by[(norm(p), pr)].append((float(l), str(o or "").lower(), g))
    return by, pick


def pp_kind(run, name, prop, line):
    """'standard'|'goblin'|'demon'|'moved'|'missing' for that exact line in the PP run."""
    rs = run.get((norm(name), prop))
    if not rs: return "missing"
    for l, o, g in rs:
        if abs(l - float(line)) < 1e-9: return o or "unknown"
    return "moved"


def event_index(conn, d):
    ix = {}
    for src in ("select bookmaker, player, market_key, side, line, event_id from nba_market.board_snapshots where game_date=%s",
                "select bookmaker, player, market_key, side, line, event_id from nba_market.app_link_ids where game_date=%s"):
        for b, p, mk, sd, l, e in conn.execute(src, (d,)):
            if e and l is not None: ix[(b, norm(p), str(mk).replace("_alternate", ""), sd, round(float(l), 2))] = e
    return ix


def pt_today(conn):
    return conn.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]


def guards(conn, d, bt, today):
    """date/injury guard reasons (empty = ok). FORCE=1 bypasses and the run is then flagged BACKFILL."""
    why = []
    latest = conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0]
    if d != today: why.append(f"target {d} is not today PT {today}")
    if latest != d: why.append(f"latest board date {latest} != target {d}")
    if bt is not None:
        bpt = conn.execute("select (%s at time zone 'America/Los_Angeles')::date", (bt,)).fetchone()[0]
        if bpt != d: why.append(f"board built on PT date {bpt} != target {d}")
        lag = float(os.environ.get("INJLAGH", "3"))
        n = conn.execute("""select count(*), max(snapshot_ts) from nba_daily.injury_report_snapshots where game_date=%s
            and snapshot_ts<=%s and snapshot_ts>=%s - %s * interval '1 hour'""", (d, bt, bt, lag)).fetchone()
        if not n[0]: why.append(f"no injury snapshot for {d} within {lag:g}h before board_built_at {bt}")
    return why


def playoff_day(d):
    """playoff / play-in window (history and evidence are regular season only; research skips 04-14..06-30)."""
    return (d.month == 4 and d.day >= 14) or d.month in (5, 6)


def _hand(h, m, hd, cert):
    """ranking agent r5 'hand' blend (research_structure_r8.make_legs8): .55 certified score + .45 payout-aware roi score."""
    if m is None or h is None: return 0.0
    hq = float(hd) if hd is not None else float(h); m = float(m)
    roi = hq * m - 1.0; fl = roi - m * 0.0162; c0 = hq * 100.0 if cert is None else float(cert)
    return min(100.0, max(0.0, .55 * c0 + .45 * min(100.0, max(0.0, 60 + 300 * (.7 * roi + .3 * fl)))))


def fill(C, key):
    """fill order of a pool. Plain keys (sr, ph) descending; rav_hand_shr = rank-average of hand and shr (.4 pv + .3 + 1e-4 ev), research_structure_r6.fill_order."""
    if key.startswith("rav_"):
        a, b = key[4:].split("_")
        f = lambda c, k: (.4 * c["pv"] + .3 + 1e-4 * c["ev"]) if k == "shr" else c[k]
        def rk(xs):
            o = sorted(range(len(xs)), key=lambda i: (-xs[i], i)); r = [0] * len(xs)
            for p, i in enumerate(o): r[i] = p
            return r
        ra = rk([f(c, a) for c in C]); rb = rk([f(c, b) for c in C]); kv = [-(x + y) + 1e-6 * c["ev"] for x, y, c in zip(ra, rb, C)]
    else: kv = [c[key] for c in C]
    return [C[i] for i in sorted(range(len(C)), key=lambda i: (-kv[i], -C[i]["hre"], C[i]["pid"]))]


def avail_veto(conn, d):
    """normalised names of players Out/Doubtful on the latest official report for d: nba_research.x_online_avail (latest asof_ts per player, veto_class=veto or status Out/Doubtful);
    fallback nba_research.x_online_inj_live (latest snapshot per player). Empty dict when neither table has rows for d (e.g. historical dry dates)."""
    out = {}
    try:
        for nn, pn, stt, vc in conn.execute("""select distinct on (norm_name) norm_name, player_name, status, veto_class from nba_research.x_online_avail
            where game_date=%s order by norm_name, asof_ts desc""", (d,)).fetchall():
            if vc == "veto" or str(stt or "").strip().lower() in ("out", "doubtful"):
                out[norm(pn or nn)] = stt; out[norm(nn)] = stt
        if out: return out
        n_av = conn.execute("select count(*) from nba_research.x_online_avail where game_date=%s", (d,)).fetchone()[0]
        if n_av: return out
        for pl, stt in conn.execute("""select distinct on (player) player, status from nba_research.x_online_inj_live where game_date=%s order by player, snapshot_ts desc""", (d,)).fetchall():
            if str(stt or "").strip().lower() in ("out", "doubtful"):
                out[norm(pl)] = stt
                if "," in str(pl): ln_, fn_ = str(pl).split(",", 1); out[norm(fn_ + " " + ln_)] = stt
    except Exception as e:
        print(f"WARNING: availability layer unavailable: {e}")
    return out


# hier:p = research_roi_r7 hierarchical empirical-Bayes calibration of hit_rate_est (UD graded legs strictly before d): isotonic by prop family x side (n>=500),
# + shrunk residual by (family, side, line_type) k=150, + shrunk residual by (family, side, line_type, line tercile) k=150. Shadow fill key only (placebo 6-17/20).
FAMOF = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "tpm", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo", "reb_ast": "combo",
         "steals": "def", "blocks": "def", "stocks": "def"}
FAMI = {f: i for i, f in enumerate(["pts", "reb", "ast", "tpm", "combo", "def", "oth"])}
LTI = {"regular": 0, "lower_payout": 1, "higher_payout": 2}


def _pav(y, w):
    st = []
    for yi, wi in zip(y, w):
        st.append([yi, wi, 1])
        while len(st) > 1 and st[-2][0] > st[-1][0]:
            b = st.pop(); a = st[-1]; tw = a[1] + b[1]; a[0] = (a[0] * a[1] + b[0] * b[1]) / tw; a[1] = tw; a[2] += b[2]
    out = []
    for m, wt, c in st: out += [m] * c
    return out


def _wquant(vals, q):
    """linear-interpolated quantile of the sample expanded from sorted [(value, count)] (numpy default)."""
    N = sum(c for _, c in vals); pos = q * (N - 1); lo = int(pos); hi = min(lo + 1, N - 1); fr = pos - lo
    def at(k):
        s = 0
        for v, c in vals:
            s += c
            if k < s: return v
        return vals[-1][0]
    return at(lo) * (1 - fr) + at(hi) * fr


def _iso_fit(bins, nb=40):
    """bins [(hre, n, wins)] -> (xs, ys): nb equal-count chunks (array_split), chunk mean hre / win rate, PAV."""
    bins = sorted(bins); N = sum(b[1] for b in bins); sizes = [N // nb + (1 if i < N % nb else 0) for i in range(nb)]
    xs, ys, ws = [], [], []; bi = 0; used = 0
    for sz in sizes:
        need = sz; hs = 0.0; wn = 0.0; cnt = 0
        while need > 0 and bi < len(bins):
            h, n, sw = bins[bi]; take = min(n - used, need)
            hs += h * take; wn += sw * take / n; cnt += take; used += take; need -= take
            if used >= n: bi += 1; used = 0
        if cnt: xs.append(hs / cnt); ys.append(wn / cnt); ws.append(cnt)
    return xs, _pav(ys, ws)


def _interp(x, xs, ys):
    import bisect
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    j = bisect.bisect_right(xs, x)
    if xs[j] == xs[j - 1]: return ys[j]
    return ys[j - 1] + (ys[j] - ys[j - 1]) * (x - xs[j - 1]) / (xs[j] - xs[j - 1])


def hier_model(conn, d, k=150.0):
    """returns f(prop, side, line_type, line, hre) -> calibrated p (hier:p) fitted on UD graded legs before d."""
    pre = collections.defaultdict(list)
    for p, l, n in conn.execute("""select prop, line, count(*) from nba_research.legs_graded where app='underdog' and game_date<date '2026-01-01'
        and hit_rate_est is not null and won is not null and line is not null group by 1,2 order by 1,2"""):
        pre[p].append((float(l), int(n)))
    q = {p: (_wquant(v, 1 / 3), _wquant(v, 2 / 3)) for p, v in pre.items() if sum(n for _, n in v) >= 200}
    def lb(p, l):
        if p not in q or l is None: return 1
        return 0 if l <= q[p][0] else (2 if l > q[p][1] else 1)
    rows = conn.execute("""select prop, side, line_type, line, round(hit_rate_est::numeric, 3), count(*), sum(won) from (
        select prop, side, line_type, line, hit_rate_est, won from nba_research.legs_graded where app='underdog' and game_date<%s and hit_rate_est is not null and won is not null and line is not null
        union all
        select prop, side, line_type, line, hit_rate_est, won from nba_research.legs_graded_live where app='underdog' and game_date<%s and hit_rate_est is not null and won is not null and line is not null
          and not coalesce(voided, false) and not coalesce(is_playoff, false) and not coalesce(is_playin, false)) u group by 1,2,3,4,5""", (d, d)).fetchall()
    R = [(FAMI[FAMOF.get(p, "oth")], 1 if s == "Under" else 0, LTI.get(t, 0), lb(p, float(l)), float(h), int(n), float(sw)) for p, s, t, l, h, n, sw in rows]
    iso = {}
    for f in range(7):
        for s in (0, 1):
            bins = [(h, n, sw) for ff, ss, t, b, h, n, sw in R if ff == f and ss == s]
            if sum(n for _, n, _ in bins) >= 500: iso[(f, s)] = _iso_fit(bins)
    def p1(f, s, h):
        m = iso.get((f, s))
        return min(.98, max(.02, _interp(h, m[0], m[1]))) if m else h
    ca = collections.defaultdict(lambda: [0.0, 0.0]); cc = collections.defaultdict(lambda: [0.0, 0.0]); res = []
    for f, s, t, b, h, n, sw in R:
        r = sw - n * p1(f, s, h); res.append(r); a = ca[(f, s, t)]; a[0] += n; a[1] += r
    da = {key: v[1] / (v[0] + k) for key, v in ca.items()}
    for (f, s, t, b, h, n, sw), r in zip(R, res):
        c = cc[(f, s, t, b)]; c[0] += n; c[1] += r - n * da[(f, s, t)]
    dh = {key: v[1] / (v[0] + k) for key, v in cc.items()}
    def model(prop, side, lt, line, hre):
        f = FAMI[FAMOF.get(prop, "oth")]; s = 1 if side == "Under" else 0; t = LTI.get(lt, 0)
        return min(.98, max(.02, p1(f, s, hre) + da.get((f, s, t), 0.0) + dh.get((f, s, t, lb(prop, line)), 0.0)))
    print(f"FINAL|{d}|hier model rows={len(R)} iso_cells={len(iso)} da_cells={len(da)} dh_cells={len(dh)}")
    return model


# ---------------- v3.8 helpers: trailing hit-rate gate (ROI r12 S1), first tip, pool depth ----------------
_TR = {}   # per-process cache: build date -> {(pid, prop, side): [(game_date, daily mean won)] ascending}


def trail_index(conn, d):
    """per (player, prop, side): ascending [(game_date, mean won that day)] over UD graded legs STRICTLY BEFORE d (SQL predicate game_date < d: the build day or later never reaches the gate).
    History = legs_graded UNION legs_graded_live (qualify_full's dedupe), any line / line_type, non-null won, regular season only."""
    if d in _TR: return _TR[d]
    rows = conn.execute("""select game_date, pid, prop, side, avg(won::float8) from (
        select distinct on (game_date, player_id, prop, line, side, line_type) game_date, replace(player_id,'nba_','') as pid, prop, side, won from (
          select 1 as pri, game_date, player_id, prop, line, side, line_type, won from nba_research.legs_graded
            where app='underdog' and game_date>=date '2025-07-01' and game_date<%s and won is not null
          union all
          select 2 as pri, game_date, player_id, prop, line, side, line_type, won from nba_research.legs_graded_live
            where app='underdog' and game_date>=date '2025-07-01' and game_date<%s and won is not null
              and not coalesce(voided, false) and not coalesce(is_playoff, false) and not coalesce(is_playin, false)
        ) u order by game_date, player_id, prop, line, side, line_type, pri) x group by 1,2,3,4 order by 2,3,4,1""", (d, d)).fetchall()
    ix = collections.defaultdict(list)
    for gd, pid, prop, side, m in rows:
        if playoff_day(gd): continue
        ix[(pid, prop, side)].append((gd, float(m)))
    _TR[d] = ix
    return ix


def tr_value(ix, pid, prop, side, d, w=10, minp=6):
    """mean of the last w earlier appearance-day means (days < d only); None when fewer than minp (fails the gate). Same as research_atlas.roll_prior."""
    L = [m for gd, m in ix.get((pid, prop, side), ()) if gd < d]
    L = L[-w:]
    if len(L) < minp: return None
    return sum(L) / len(L)


def tips_for(conn, d):
    """team_id -> tip (UTC datetime) from nba_calendar.games; {} when unavailable (logging only, never affects a slip)."""
    t = {}
    try:
        for h, a, ts in conn.execute("select home_team_id, away_team_id, game_datetime_utc from nba_calendar.games where game_date=%s and game_datetime_utc is not null", (d,)):
            t[h] = ts; t[a] = ts
    except Exception as e:
        print(f"WARNING: tip times unavailable: {e}")
    return t


def plan(conn, d, bt, log=print):
    """pure planning step: returns [(name, app, cand, structure_key, legs, note, stake)] and counters. Writes nothing. SPECS; availability veto + UD flag removal BEFORE ranking; chains share caps / the <=1 shared player rule with prior sets."""
    team = team_map(conn, d); names = names_map(conn)
    flags = ud_flags(conn, d); ppr, ppf = pp_run(conn, bt); ev = event_index(conn, d)
    av = avail_veto(conn, d)
    st = collections.Counter(); out = []; made = {}; veto_seen = set(); hm = None
    st38 = collections.Counter(); veto38 = set(); LAST38.clear(); LAST38["st"] = st38; tips = None   # v3.8 sets: own counters
    log(f"FINAL|{d}|ud_flag_keys={len(flags)}|pp_run={ppf}|event_keys={len(ev)}|avail_veto_players={len(set(av.values())) if av else 0}|avail_keys={len(av)}")
    if playoff_day(d):
        log(f"FINAL|{d}|SKIP playoff / play-in window: no slips"); st["playoff_skip"] += 1; return out, st
    for sp in SPECS:
        name, app, src, lts, props = sp["name"], sp["app"], sp["src"], sp["lts"], sp.get("props")
        def keep(pid, prop, line, _n=name, _src=src):
            nm = names.get(pid)
            _st, _vs = (st38, veto38) if _n in V38 else (st, veto_seen)
            if av and nm and norm(nm) in av:  # AVAILABILITY LAYER: Out/Doubtful on the latest official report, removed BEFORE ranking
                _st[f"{_n}_avail_vetoed"] += 1; _vs.add((_src, pid, prop, round(float(line), 2))); return False
            if _src == "underdog":  # HYGIENE 1: Prediction / hidden UD legs are removed BEFORE ranking (RK cut and within-bucket rank are among placeable legs only);
                r = ud_reason(flags, nm, prop, line)  # qualify() history stays untouched; unverifiable legs are kept and counted
                if r: _st[f"{_n}_ud_{r}_removed"] += 1; return False
                if r is None: _st[f"{_n}_ud_unverified"] += 1
            return True
        by = board_legs(conn, d, src, lts, keep)
        prior = [S for pn in sp["prior"] for S in made.get(pn, [])]; mine = []
        multi = len(sp["stages"]) > 1
        for size, ns, T, RK, key in sp["stages"]:
            xinfo = {}   # v3.8 log fields (new sets only)
            if sp.get("tdepth"):  # r13 depth-aware T: first T (highest first) with stage pool >= D legs, else last
                D_, Ts_ = sp["tdepth"]; dep = {}
                for tt in Ts_:
                    qbt = qualify_full(conn, src, lts, tt, RK, sp["veto"])[0]
                    dep[tt] = sum(min(r, len(by.get(b, []))) for b, r in qbt.items())
                T = next((tt for tt in Ts_[:-1] if dep[tt] >= D_), Ts_[-1])
                xinfo["depth_by_T"] = "/".join(f"{tt:g}:{dep[tt]}" for tt in Ts_); xinfo["tdepth"] = f"D{D_}"
            qb, pv = qualify_full(conn, src, lts, T, RK, sp["veto"])
            if props: qb = {b: r for b, r in qb.items() if b[1] in props}
            cands = []
            for b, L in by.items():
                r = qb.get(b)
                if r:
                    for i, c in enumerate(L[:r]): cands.append(dict(c, rl=i + 1, pv=pv.get((b, min(i + 1, r)), pv.get((b, r), .5))))
            if sp.get("over_drop"): cands = [c for c in cands if c["side"] != "Over"]
            n0 = len(cands)
            if app == "prizepicks":  # HYGIENE 4: regular line_type AND standard in PrizePicks' own newest board
                kp = []
                for c in cands:
                    k = pp_kind(ppr, names.get(c["pid"]), c["prop"], c["line"]) if ppr else "no_pp_board"
                    if c["lt"] == "regular" and k == "standard": kp.append(c)
                    else: st[f"{name}_pp_{k}_dropped"] += 1; log(f"FINAL|{d}|{name}|DROP pp {k} lt={c['lt']}|{names.get(c['pid'])} {c['prop']} {c['side']} {c['line']}")
                cands = kp
            if app != src:  # derived: legs must exist on the app's own board, at the app's own line
                ab = board_legs(conn, d, app, lts); own = {(c["pid"], c["prop"], c["side"]): c for L in ab.values() for c in L}
                cands = [dict(c, line=own[(c["pid"], c["prop"], c["side"])]["line"], mult=None, factor=own[(c["pid"], c["prop"], c["side"])]["factor"],
                              lt=own[(c["pid"], c["prop"], c["side"])]["lt"]) for c in cands if (c["pid"], c["prop"], c["side"]) in own]
            if name in V38:
                xinfo["pool_depth"] = len(cands)   # qualified placeable pool at the T used, before any gate
            if sp.get("gate"):  # ROI r12 S1/S2 tr10 gate after ranking / RK cut; apply=False = twin, logs only
                gt = sp["gate"]; tix = trail_index(conn, d); kept = []
                for c in cands:
                    c["tr10"] = tr_value(tix, c["pid"], c["prop"], c["side"], d, gt["w"], gt["minp"])
                    if not gt["apply"] or (c["tr10"] is not None and c["tr10"] >= gt["thr"]): kept.append(c)
                xinfo["gate"] = f"tr{gt['w']}>={gt['thr']:g}/min{gt['minp']}" + ("" if gt["apply"] else "(log only)"); xinfo["ungated_pool"] = len(cands); xinfo["gated_pool"] = len(kept)
                cands = kept
            if key == "ph":  # roi r7 hier:p calibrated key
                if hm is None:
                    try: hm = hier_model(conn, d)
                    except Exception as e: hm = False; print(f"WARNING: hier model failed: {e}")
                if not hm: (st38 if name in V38 else st)[f"{name}_hier_unavailable"] += 1; continue
                for c in cands: c["ph"] = hm(c["prop"], c["side"], c["lt"], c["line"], c["hre"])
            for c in cands:  # event / game key before building (game cap), enrich again after
                enrich(c, app, d, names, ev, ppr); c["game"] = c.get("event_id") or f"{d}-{team.get(c['pid'])}"
            cs = fill(cands, key)
            slips = build_with_prior(cs, size, ns, team, prior + mine, sp["caps"])
            mine += slips
            sk = f"{PAY[(app, size)][0]}{size}"
            log(f"FINAL|{d}|{name}|{sk}|T={T} RK={RK} key={key}|qualified_buckets={len(qb)}|cands_pre_hygiene={n0}|cands={len(cands)}|slips={len(slips)}"
                + (("|" + "|".join(f"{k}={v}" for k, v in xinfo.items())) if name in V38 else ""))
            for i, legs in enumerate(slips, 1):
                for l in legs: enrich(l, app, d, names, ev, ppr)
                xnote = ""
                if name in V38:  # v3.8 log fields: first tip, pool depth, T used, gate; per-leg tr10 / tip
                    if tips is None: tips = tips_for(conn, d)
                    tl = [tips[l["team"]] for l in legs if l.get("team") in tips]
                    ft = min(tl).strftime("%Y-%m-%dT%H:%MZ") if tl else "na"
                    for l in legs:
                        l["tip_utc"] = tips[l["team"]].strftime("%Y-%m-%dT%H:%MZ") if l.get("team") in tips else None
                        if "tr10" in l: l["tr10"] = None if l["tr10"] is None else round(l["tr10"], 4)
                    xnote = f" T_used={T:g} first_tip={ft} " + " ".join(f"{k}={v}" for k, v in xinfo.items())
                desc = (f"{name} set={size}x{ns}@T{T:g}/RK{RK} key={key} lt={'+'.join(lts) if lts else 'all'} qual_veto={'season' if sp['veto'] else 'none'} caps=P{sp['caps'][0]}L{sp['caps'][1]}G{sp['caps'][2]}"
                        + (f" props={','.join(props)}" if props else "") + (" over_drop" if sp.get("over_drop") else "") + (f" prior={'+'.join(sp['prior'])}" if sp["prior"] else ""))
                note = f"{sp['role']}/" + ("UNCONFIRMED Flex pricing (PP table proxy) " if app in UNCONF else f"{PAY[(app, size)][0]} pool ") + desc + xnote
                out.append((name, app, f"{name}_{sk}_{i}" if multi else f"{name}_{i}", sk, legs, note, sp["stake"]))
        made[name] = mine
    st["avail_vetoed_unique_legs"] = len(veto_seen)
    st38["avail_vetoed_unique_legs"] = len(veto38)
    return out, st


def enrich(l, app, d, names, ev, ppr):
    """HYGIENE 2: player, tier, factor, line_type (never null), event_id on every leg; existing keys untouched."""
    l["player"] = names.get(l["pid"])
    l["tier"] = "REGULAR" if app == "betr" else "R"
    l["line_type"] = l.get("lt") or "unknown"
    l["factor"] = l.get("factor") if l.get("factor") is not None else 1.0
    e = None
    if app == "prizepicks" and ppr:
        for ln, o, g in ppr.get((norm(l["player"]), l["prop"]), []):
            if abs(ln - l["line"]) < 1e-9 and g: e = f"live-prizepicks-{d}-{g}"; break
    if e is None and l["prop"] in PROP2MKT:
        e = ev.get((app, norm(l["player"]), PROP2MKT[l["prop"]], l["side"], round(l["line"], 2)))
    l["event_id"] = e


def snapshot(conn):
    today = pt_today(conn)
    d = os.environ.get("DATE") or str(today)
    d = datetime.date.fromisoformat(d)
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    if bt is None: print(f"FINAL|{d}|no board"); return
    force = bool(os.environ.get("FORCE"))
    why = guards(conn, d, bt, today)
    age = conn.execute("select extract(epoch from (now()-%s))/3600", (bt,)).fetchone()[0]
    if age > float(os.environ.get("MAXAGEH", "6")): why.append(f"board stale age_h={age:.1f}")
    if why and not force:
        print(f"FINAL|{d}|SKIP guard: " + "; ".join(why)); return
    backfill = bool(why) or d != today
    if backfill: print(f"FINAL|{d}|BACKFILL (guards bypassed or non-today): " + "; ".join(why))
    dry = bool(os.environ.get("DRY"))
    rows, st = plan(conn, d, bt)
    total = 0; total38 = 0
    for name, app, cand, struct, legs, note, stake in rows:
        if backfill: note = "BACKFILL/" + note
        if dry:
            cur = None
        else:
            cur = conn.execute("""insert into nba_score.final_slips(game_date,app,cand,structure,legs,payout_note,board_built_at,stake)
                values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", (d, app, cand, struct, json.dumps(legs), note, bt, stake))
            if name in V38: total38 += cur.rowcount
            else: total += cur.rowcount
        print(f"FINAL|{d}|{app}|{cand}|{'DRY' if dry else 'logged=' + str(cur.rowcount)}|" + ",".join(f"{l['side']}.{l['prop']}.{l['line_type'][:1]}:{l['pid']}@{l['line']}" for l in legs))
    old_rows = [r for r in rows if r[0] not in V38]; new_rows = [r for r in rows if r[0] in V38]
    print(f"FINAL|{d}|hygiene={dict(st)}")   # v3.7 sets only
    print(f"FINAL|{d}|per_set_slips=" + json.dumps(dict(collections.Counter(r[0] for r in old_rows))))
    print(f"FINAL|{d}|inserted={total}{'|DRY' if dry else ''}|board_built={bt}")
    print(f"FINAL|{d}|v38_shadow_hygiene={dict(LAST38.get('st', {}))}")
    print(f"FINAL|{d}|v38_shadow_per_set_slips=" + json.dumps(dict(collections.Counter(r[0] for r in new_rows))))
    print(f"FINAL|{d}|v38_shadow_inserted={total38}{'|DRY' if dry else ''}")


# ---------------- selfcheck (MODE=selfcheck): rules asserted on a dry run, plus a read-only audit of final_slips ----------------
def _rule_violations(app, cand, d, legs, flags, ppr, names, need_fields=True, av=None, struct=None):
    v = []
    if len(legs) < 2: v.append("fewer than 2 legs")
    if struct and app == "underdog" and struct.startswith("S") and len(legs) > 2: v.append(f"UD Power/Standard with {len(legs)} picks")
    if av:
        for l in legs:
            if norm(names.get(l["pid"])) in av: v.append(f"availability veto (Out/Doubtful) leg: {names.get(l['pid'])} {l['prop']} {l['side']} {l['line']}")
    if len({l["pid"] for l in legs}) != len(legs): v.append("duplicate player in slip")
    for l in legs:
        tag = f"{names.get(l['pid'])} {l['prop']} {l['side']} {l['line']}"
        if need_fields:
            for k in ("player", "tier", "factor", "line_type"):
                if l.get(k) in (None, ""): v.append(f"missing {k}: {tag}")
            if "event_id" not in l: v.append(f"missing event_id key: {tag}")
        if app == "underdog" or (app in UNCONF and False):
            r = ud_reason(flags, names.get(l["pid"]), l["prop"], l["line"])
            if r: v.append(f"UD {r} leg: {tag}")
        if app == "prizepicks":
            lt = l.get("line_type") or l.get("lt")
            if lt != "regular": v.append(f"PP line_type {lt}: {tag}")
            if ppr is not None:
                k = pp_kind(ppr, names.get(l["pid"]), l["prop"], l["line"]) if ppr else "no_pp_board"
                if k != "standard": v.append(f"PP odds {k}: {tag}")
    return v


def selfcheck(conn):
    bad = 0
    # unit-style asserts on the pure helpers
    t = [(norm("Nikola Jokić Jr."), "nikolajokic"), (norm("Jaren Jackson Jr."), "jarenjackson"), (norm("O'Neal"), "oneal"),
         (ud_reason({("a", "player_points", 10.5): (True, False)}, "A", "points", 10.5), "prediction"),
         (ud_reason({("a", "player_points", 10.5): (False, True)}, "A", "points", 10.5), "hide"),
         (ud_reason({("a", "player_points", 10.5): (False, False)}, "A", "points", 10.5), ""),
         (ud_reason({}, "A", "points", 10.5), None), (ud_reason({}, "A", "oreb", 1.5), None),
         (pp_kind({("a", "points"): [(10.5, "goblin", "g")]}, "A", "points", 10.5), "goblin"),
         (pp_kind({("a", "points"): [(10.5, "standard", "g")]}, "A", "points", 11.5), "moved"),
         (pp_kind({}, "A", "points", 10.5), "missing")]
    for i, (got, want) in enumerate(t):
        if got != want: bad += 1; print(f"SELFCHECK|FAIL unit {i}: got {got!r} want {want!r}")
    print(f"SELFCHECK|unit asserts {len(t)} run, failures so far {bad}")
    today = pt_today(conn)
    d = datetime.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else conn.execute("select max(game_date) from nba_score.board_roi").fetchone()[0]
    bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    names = names_map(conn); flags = ud_flags(conn, d); ppr, ppf = pp_run(conn, bt)
    print(f"SELFCHECK|target={d}|today_pt={today}|board_built={bt}|ud_flag_keys={len(flags)}|pp_run={ppf}")
    g = guards(conn, d, bt, today)
    print(f"SELFCHECK|date guard on target: {'WOULD SKIP (needs FORCE, run flagged BACKFILL): ' + '; '.join(g) if g else 'pass'}")
    # known-bad 12-21 legs must be flagged (Kornet reb 6.5, Champagnie pts_reb 19.5, Rollins pts_reb 20.5, Dunn reb 2.5, Dieng reb 3.5)
    if str(d) == "2026-12-21":
        for nm, prop, line in [("Luke Kornet", "rebounds", 6.5), ("Julian Champagnie", "pts_reb", 19.5), ("Ryan Rollins", "pts_reb", 20.5),
                               ("Kris Dunn", "rebounds", 2.5), ("Ousmane Dieng", "rebounds", 3.5), ("Sharpe", "rebounds", 8.5)]:
            r = ud_reason(flags, nm, prop, line)
            ok = r in ("prediction", "hide")
            if not ok and nm != "Sharpe": bad += 1
            print(f"SELFCHECK|{'PASS' if ok else ('FAIL' if nm != 'Sharpe' else 'INFO')} known-flagged {nm} {prop} {line} -> {r!r}")
    # dry run of the builder output
    rows, st = plan(conn, d, bt, log=lambda s: None)
    rows38 = [r for r in rows if r[0] in V38]; st38 = dict(LAST38.get("st", {}))
    print(f"SELFCHECK|dry run slips={len([r for r in rows if r[0] not in V38])}|hygiene counters={dict(st)}")
    print(f"SELFCHECK|v3.8 shadow dry run slips={len(rows38)}|counters={st38}")
    av = avail_veto(conn, d)
    print(f"SELFCHECK|availability layer players={len(set(av.values())) if av else 0} keys={len(av)} unique vetoed legs={st.get('avail_vetoed_unique_legs', 0)}")
    cnt = collections.Counter(); grp = collections.defaultdict(list)
    for name, app, cand, struct, legs, note, stake in rows:
        v = _rule_violations(app, cand, d, legs, flags, ppr if app == "prizepicks" else None, names, av=av, struct=struct)
        if app in UNCONF:  # derived pools come from UD: re-check at the UD line is done in plan(); here only structure/field rules
            pass
        for x in v: bad += 1; print(f"SELFCHECK|VIOLATION dry {app} {cand}: {x}")
        cnt[(name, "PRIMARY" if note.startswith("PRIMARY") else "SHADOW", app)] += 1
        if app == "underdog": grp["PRIMARY" if note.startswith("PRIMARY") else V38_CHAIN.get(name, name)].append((cand, {l["pid"] for l in legs}))
    for g, L in grp.items():  # <=1 shared player between UD slips of one pool (primary = UDBR + UDHR together; every shadow set is its own pool)
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                sh = L[i][1] & L[j][1]
                if len(sh) > 1: bad += 1; print(f"SELFCHECK|VIOLATION UD pool {g}: {L[i][0]} and {L[j][0]} share {len(sh)} players {sorted(sh)}")
    for (name, role, app), n in sorted(cnt.items()): print(f"SELFCHECK|PERSET {name} {role} {app} slips={n}")
    print(f"SELFCHECK|dry run builder violations total={bad}")
    bad += selfcheck38(conn, d, bt, rows38, names, av)
    # read-only audit of what is already in nba_score.final_slips
    tot = collections.Counter(); shown = 0
    cache = {}
    for gd, app, cand, status, legs, bat, note in conn.execute("select game_date, app, cand, status, legs, built_at, payout_note from nba_score.final_slips order by 1,2,3").fetchall():
        c = cache.get(gd)
        if c is None: c = cache[gd] = (ud_flags(conn, gd), pp_run(conn, conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (gd,)).fetchone()[0])[0])
        tot["slips"] += 1
        v = _rule_violations(app, cand, gd, legs, c[0], c[1] if app == "prizepicks" else None, names, need_fields=False)
        miss = sorted({k for l in legs for k in ("player", "tier", "factor", "line_type", "event_id") if k not in l or l[k] in (None, "")})
        if miss: tot["slips_missing_fields"] += 1
        if not str(note or "").startswith("BACKFILL/") and bat is not None and conn.execute("select (%s at time zone 'America/Los_Angeles')::date", (bat,)).fetchone()[0] != gd: tot["built_after_slate_date_unflagged_backfill"] += 1
        if v:
            tot["slips_with_violations"] += 1
            for x in v:
                tot["violations"] += 1
                if shown < 80: shown += 1; print(f"AUDIT|{gd}|{app}|{cand}|{x}")
    print(f"AUDIT|summary {dict(tot)} (field-missing rows are expected for pre-v3.6 inserts)")
    print(f"SELFCHECK|RESULT {'FAIL' if bad else 'OK'} violations={bad}")
    return bad


def selfcheck38(conn, d, bt, rows38, names, av):
    """v3.8 asserts: stake 0 + SHADOW, UD only, gate (independent SQL tr10, game_date < d), no as-of leakage (poison test), depth-aware T, caps."""
    bad = 0
    by = collections.defaultdict(list)
    for r in rows38: by[r[0]].append(r)
    for name, app, cand, struct, legs, note, stake in rows38:
        if stake != 0 or not note.startswith("SHADOW/") or app != "underdog": bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: stake={stake} note={note[:20]!r} app={app}")
        if len(legs) < 2: bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: single-leg slip")
        if struct.startswith("S") and len(legs) > 2: bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: Power >2 picks")
        for l in legs:
            if "tip_utc" not in l: bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: missing tip_utc")
        if "first_tip=" not in note or "pool_depth=" not in note: bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: missing first_tip/pool_depth log fields")
    # gate legs re-verified by independent SQL
    nleg = nfail = 0
    for name in ("UDG2", "UDG4"):
        for _, app, cand, struct, legs, note, stake in by.get(name, []):
            for l in legs:
                nleg += 1
                v = tr_independent(conn, d, l["pid"], l["prop"], l["side"])
                if v is None or v < .6 - 1e-12 or l.get("tr10") is None or abs(round(v, 4) - l["tr10"]) > 1e-9:
                    nfail += 1; bad += 1; print(f"SELFCHECK|VIOLATION v38 gate {cand} {l['pid']} {l['prop']} {l['side']}: independent tr10={v} logged={l.get('tr10')}")
    print(f"SELFCHECK|v3.8 gate: {nleg} gated legs re-verified by independent SQL, failures={nfail}")
    # poison test: flipping all results on/after d must not move any tr10
    rawrows = conn.execute("""select game_date, replace(player_id,'nba_','') pid, prop, side, won from nba_research.legs_graded where app='underdog' and game_date>=date '2025-07-01' and won is not null
        union all select game_date, replace(player_id,'nba_','') pid, prop, side, won from nba_research.legs_graded_live where app='underdog' and game_date>=date '2025-07-01' and won is not null
        and not coalesce(voided,false) and not coalesce(is_playoff,false) and not coalesce(is_playin,false)""").fetchall()
    def mk(poison):
        dd = collections.defaultdict(lambda: collections.defaultdict(list))
        for gd, pid, prop, side, won in rawrows:
            if playoff_day(gd): continue
            w = float(won)
            if poison and gd >= d: w = 1.0 - w
            dd[(pid, prop, side)][gd].append(w)
        return {k: sorted((gd, sum(v) / len(v)) for gd, v in g.items()) for k, g in dd.items()}
    a, b = mk(False), mk(True)
    keys = {(l["pid"], l["prop"], l["side"]) for name in ("UDG2", "UDG4", "UDG2N", "UDG4N") for _, _, _, _, legs, _, _ in by.get(name, []) for l in legs}
    diff = [k for k in keys if tr_value(a, *[k[0], k[1], k[2]], d) != tr_value(b, k[0], k[1], k[2], d)]
    if diff: bad += 1; print(f"SELFCHECK|VIOLATION v38 leakage: {len(diff)} tr10 values changed when results on/after {d} are poisoned")
    n_future = sum(1 for k in keys for gd, _ in trail_index(conn, d).get(k, ()) if gd >= d)
    if n_future: bad += 1; print(f"SELFCHECK|VIOLATION v38 leakage: trail_index({d}) holds {n_future} rows on/after the build day")
    print(f"SELFCHECK|v3.8 leakage poison test on {len(keys)} leg keys: changed={len(diff)} future rows in index={n_future}")
    # depth-aware T re-derived from the logged depth_by_T
    for name in ("UDBD", "UDHD"):
        for _, app, cand, struct, legs, note, stake in by.get(name, []):
            m = re.search(r"depth_by_T=(\S+)", note); t = re.search(r"T_used=([0-9.]+)", note)
            if not m or not t: bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: no depth_by_T/T_used"); continue
            dep = [(float(x.split(":")[0]), int(x.split(":")[1])) for x in m.group(1).split("/")]
            want = next((tt for tt, n in dep[:-1] if n >= 20), dep[-1][0])
            if abs(float(t.group(1)) - want) > 1e-9: bad += 1; print(f"SELFCHECK|VIOLATION v38 {cand}: T_used={t.group(1)} but depth rule gives {want} ({m.group(1)})")
    # per-day player caps per chain
    CAPS = {"UDB59": 3, "UDB57": 4, "UDBD": 4, "UDG2": 10, "UDG4": 10, "UDG2N": 10, "UDG4N": 10}
    chains = collections.defaultdict(list)
    for name, app, cand, struct, legs, note, stake in rows38: chains[V38_CHAIN.get(name, name)].append(legs)
    for ch, SL in chains.items():
        pc = collections.Counter(l["pid"] for legs in SL for l in legs)
        if pc and max(pc.values()) > CAPS[ch]: bad += 1; print(f"SELFCHECK|VIOLATION v38 {ch}: player cap {CAPS[ch]} exceeded {pc.most_common(1)}")
    for (name,), n in sorted(collections.Counter((r[0],) for r in rows38).items()): print(f"SELFCHECK|PERSET38 {name} SHADOW underdog slips={n}")
    return bad


def tr_independent(conn, d, pid, prop, side, w=10, minp=6):
    """independent tr10 in plain SQL (game_date < d)."""
    rows = conn.execute("""select game_date, avg(won::float8) from (
        select game_date, won from nba_research.legs_graded where app='underdog' and replace(player_id,'nba_','')=%s and prop=%s and side=%s and game_date>=date '2025-07-01' and game_date<%s and won is not null
        union all
        select game_date, won from nba_research.legs_graded_live where app='underdog' and replace(player_id,'nba_','')=%s and prop=%s and side=%s and game_date>=date '2025-07-01' and game_date<%s and won is not null
          and not coalesce(voided,false) and not coalesce(is_playoff,false) and not coalesce(is_playin,false)) u group by 1 order by 1 desc limit %s""", (pid, prop, side, d, pid, prop, side, d, w)).fetchall()
    rows = [r for r in rows if not playoff_day(r[0])]
    if len(rows) < minp: return None
    return sum(float(r[1]) for r in rows) / len(rows)


def build_with_prior(cands, size, ns, team, prior, caps=None):
    """greedy fill; distinct player + team inside a slip, <=SHARE shared players with every earlier slip (prior included),
    caps = (player cap per day, leg (player,prop,side) cap per day, game cap = slips touching one game per day) counted over prior + own slips."""
    pcap, lcap, gcap = caps or (CAP, 99, 99)
    slips = list(prior); out = []; pc = {}; lc = {}; gc = {}
    def count(S):
        for x in S:
            pc[x["pid"]] = pc.get(x["pid"], 0) + 1; k = (x["pid"], x["prop"], x["side"]); lc[k] = lc.get(k, 0) + 1
        for g in {x.get("game") for x in S if x.get("game")}: gc[g] = gc.get(g, 0) + 1
    for S in slips: count(S)
    for _ in range(ns):
        cur, ts, ps = [], set(), set()
        for c in cands:
            if len(cur) == size: break
            t = team.get(c["pid"]); g = c.get("game")
            if t is None or t in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= pcap or lc.get((c["pid"], c["prop"], c["side"]), 0) >= lcap: continue
            if g and gc.get(g, 0) >= gcap and not any(x.get("game") == g for x in cur): continue
            if any(len((ps | {c["pid"]}) & {x["pid"] for x in S}) > SHARE for S in slips): continue
            cur.append(dict(c, team=t)); ts.add(t); ps.add(c["pid"])
        if len(cur) < size: break
        slips.append(cur); out.append(cur); count(cur)
    return out


def pay(app, size, hits, mm):
    kind, tab = PAY[(app, size)]
    v = tab.get(hits, 0.0)
    return v * mm if app == "underdog" else v


# ---------------- X2_ rows only (nba/x2_publish_slips.py): official app rules on the period-aware x2 settlement. Every other row: grade() as before.
X2_PERIOD_WAIT_D = 3      # a leg still 'N' (not gradable) is retried this many days (late period data), then counts as void like the research


def x2_structure(app, structure):
    """final_slips structure code -> the structure name research_x2_settle uses (follows the row, so a shrunk slip grades right)."""
    return "flex" if structure.startswith("F") else "power" if structure.startswith("P") else "standard" if app == "underdog" else "max"


def x2_grade_legs(app, structure, legs, settled):
    """settled: {(name_key, x2 prop, line, 'O'/'U'): status W L V T N}. -> (hits, voids, profit per 1 stake) or None while a leg has no row."""
    import research_x2_settle as SE
    st = []
    for l in legs:
        s = settled.get((l["nk"], l["x2prop"], round(float(l["line"]), 2), "O" if l["side"] == "Over" else "U"))
        if s is None:
            return None
        st.append(s)
    v = float(SE.settle_slip(app, x2_structure(app, structure), [dict(status="V" if s == "N" else s, team=l["x2team"],
        game_id=l["x2game"] or "solo~" + l["nk"], mult=l["x2m"], side="more" if l["side"] == "Over" else "less", player=i,
        line_type="standard") for i, (l, s) in enumerate(zip(legs, st))], mode="conservative"))
    return sum(s == "W" for s in st), sum(s in ("V", "T", "N") for s in st), v - 1.0


def grade_x2(conn, d, app, cand, st, legs, age, tbl="nba_score.final_slips"):   # tbl: the rehearsal table only
    try:
        if conn.execute("select to_regclass('nba_research.x2_settle_legs') is null").fetchone()[0]:
            print(f"FINAL|grade|{d}|{app}|{cand}|DEFER no x2 settlement table"); return
        cols = {r[0] for r in conn.execute("select column_name from information_schema.columns where table_schema='nba_research' "
                                           "and table_name='x2_settle_legs'").fetchall()}
        status = "coalesce(combo_status, status)::text" if "combo_status" in cols else "status::text"
        settled = {(nk, pr, round(float(ln), 2), sd): s for nk, pr, ln, sd, s in conn.execute(
            f"select name_key, prop, line::float8, side::text, {status} from nba_research.x2_settle_legs "
            "where game_date=%s and app=%s and name_key = any(%s)", (d, app, [l["nk"] for l in legs])).fetchall()}
        keys = [(l["nk"], l["x2prop"], round(float(l["line"]), 2), "O" if l["side"] == "Over" else "U") for l in legs]
        if age < X2_PERIOD_WAIT_D and any(settled.get(k) == "N" for k in keys):
            print(f"FINAL|grade|{d}|{app}|{cand}|DEFER a leg is not gradable yet (period data), age {age} d"); return
        g = x2_grade_legs(app, st, legs, settled)
        if g is None:
            print(f"FINAL|grade|{d}|{app}|{cand}|DEFER no x2 settlement row yet for a leg (age {age} d)"); return
        hits, voids, p = g
        conn.execute(f"update {tbl} set status='graded',hits=%s,voids=%s,profit=%s,graded_at=now() where game_date=%s and app=%s "
                     "and cand=%s and status='pending'", (hits, voids, p, d, app, cand))
        print(f"FINAL|grade|{d}|{app}|{cand}|{st}|x2|hits={hits}|voids={voids}|profit={p:+.2f}")
    except Exception as e:  # noqa: BLE001 - an X2 row must never stop the other rows from grading
        print(f"::warning::X2 slip {d} {app} {cand} not graded: {type(e).__name__}: {e}"[:400])


def grade(conn):
    pend = conn.execute("""select game_date, app, cand, structure, legs, (now() at time zone 'America/Los_Angeles')::date - game_date
        from nba_score.final_slips where status='pending'
        and game_date < (now() at time zone 'America/Los_Angeles')::date order by 1""").fetchall()
    logteams = {}
    for d, app, cand, st, legs, age in pend:
        if cand.startswith("X2_"):
            grade_x2(conn, d, app, cand, st, legs, age); continue
        # GUARD 1 (v3.7, incomplete game log): a leg whose team has < 5 player_game_log rows that day is NOT a void yet (log may not be loaded).
        # Defer the whole slip (stays pending) while age < 2 days; after that the team is treated as not played (postponed game) -> void.
        if d not in logteams:
            logteams[d] = {t: n for t, n in conn.execute("select team_id, count(*) from nba_stats.player_game_log where game_date=%s group by 1", (d,)).fetchall()}
        lt = logteams[d]
        missing = sorted({str(lg["team"]) for lg in legs if lg.get("team") is not None and lt.get(str(lg["team"]), 0) < 5})
        if missing and age < 2:
            print(f"FINAL|grade|{d}|{app}|{cand}|DEFER game log not loaded for teams {missing} (age {age} d)"); continue
        size = len(legs); hits = voids = 0; ok = True; mm = 1.0; mmw = 1.0
        for lg in legs:
            r = conn.execute("""select pts,reb,ast,oreb,fg3m,stl,blk,tov,min from nba_stats.player_game_log
                where replace(player_id,'nba_','')=%s and game_date=%s""", (lg["pid"], d)).fetchone()
            # GUARD 2 (v3.7, min=0 / null minutes = DNP): void like a missing row (PP rule 0:00 = DNP void; UD void on DNP)
            if r is None or r[8] is None or float(r[8]) <= 0: voids += 1; continue
            v = {"points": r[0], "rebounds": r[1], "assists": r[2], "reb_ast": (r[1] or 0) + (r[2] or 0), "oreb": r[3], "threes_made": r[4],
                 "pra": (r[0] or 0) + (r[1] or 0) + (r[2] or 0), "pts_reb": (r[0] or 0) + (r[1] or 0), "pts_ast": (r[0] or 0) + (r[2] or 0),
                 "stocks": (r[5] or 0) + (r[6] or 0), "steals": r[5], "blocks": r[6], "turnovers": r[7]}.get(lg["prop"])
            if v is None: ok = False; break
            if v == lg["line"]: voids += 1; continue
            win = v > lg["line"] if lg["side"] == "Over" else v < lg["line"]
            m = (lg["mult"] / 1.7857) if (app == "underdog" and lg.get("mult")) else 1.0
            mm *= m
            if win: hits += 1; mmw *= m
        if not ok:
            conn.execute("update nba_score.final_slips set status='void_review',hits=%s,voids=%s where game_date=%s and app=%s and cand=%s", (hits, voids, d, app, cand))
            print(f"FINAL|grade|{d}|{app}|{cand}|void_review (unsupported prop)"); continue
        if app == "betr":  # r8: Betr payout/push rules unconfirmed -> hits/voids stored, NO profit and never 'graded' (not counted as win/loss)
            conn.execute("update nba_score.final_slips set status='void_review',hits=%s,voids=%s,graded_at=now() where game_date=%s and app=%s and cand=%s", (hits, voids, d, app, cand))
            print(f"FINAL|grade|{d}|{app}|{cand}|void_review (betr payout unconfirmed)|hits={hits}|voids={voids}"); continue
        n = size - voids
        teams = {lg.get("team") for lg in legs}
        p = shrink_profit(app, size, n, hits, mm, mmw)
        conn.execute("update nba_score.final_slips set status='graded',hits=%s,voids=%s,profit=%s,graded_at=now() where game_date=%s and app=%s and cand=%s", (hits, voids, p, d, app, cand))
        print(f"FINAL|grade|{d}|{app}|{cand}|{st}|hits={hits}|voids={voids}|profit={p:+.2f}")


# remaining-leg payout tables after voids (help pages 2026-12-22): UD flex steps one entry down, PP drops one tier; <2 legs refund.
UDF = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}}
PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}}
def shrink_profit(app, size, n, hits, mm, mmw):
    if n < 2: return 0.0   # refund
    if app == "underdog":
        if size == 2: return pay("underdog", 2, hits, mm if hits == 2 else mmw) - 1.0
        if n == 2: return (3.5 * (mm if hits == 2 else 0.0) if hits == 2 else 0.0) - 1.0
        tab = UDF.get(n, {}); return tab.get(hits, 0.0) * (mm if hits == n else mmw) - 1.0
    tab = PPF.get(n) if app == "prizepicks" or app in UNCONF else None
    if n == 2: return (3.0 if hits == 2 else 0.0) - 1.0
    return (tab or {}).get(hits, 0.0) - 1.0


if __name__ == "__main__":
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = 0")
    if MODE == "selfcheck":
        conn.execute("SET default_transaction_read_only = on")
        sys.exit(1 if selfcheck(conn) else 0)
    if not os.environ.get("DRY"): ensure(conn)
    if MODE in ("snapshot", "both"): snapshot(conn)
    if MODE in ("grade", "both") and not os.environ.get("DRY"): grade(conn)


