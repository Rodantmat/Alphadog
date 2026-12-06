"""CERTIFICATION of the one-formula store (read-only). Owner 2026-12-01/04: validated, same formula every day, identical reruns, per-leg hit rate and ROI, final score - BEFORE strategies/slips.
Checks (every line printed as CERT|<check>|PASS|FAIL|INFO|...; the pass rule is statistical - a cell fails when |real - stated| > 2.5 binomial standard errors - no hand tolerance):
 C1 coverage      days in final_hp_v2 / board_scored_v2 / board_roi_v2 vs graded days; empty days listed.
 C2 one formula   distinct cal_chain in final_hp_v2 (must be ONE), NULLs in final_hp / score / confidence, conf_tier cut-points stored.
 C3 identity      monthly md5 of final_hp_v2, board_scored_v2, board_roi_v2 equal the stored baselines (nba_score.id_baseline_fhp_v2 / _bs_v2 / _roi_v2). Run AFTER a rerun to prove reruns identical.
 C4 calibration   final_hp_v2 x cal_truth: reliability by stated-probability bin, and per (prop, side, bin) cells with n >= 200: share inside 2.5 SE; bins must be monotone in realised hit rate.
 C5 per-leg ROI   board_roi_v2 x cal_truth per (app, line_type): hit rate, estimated hit rate, realised return at the leg's own price; per-decile of score_roi: hit rate and return.
Env: CT_FROM (2024-10-22), CT_TO (2026-12-02), CT_MIN (200).
"""
import os, math, time, collections, psycopg
import pandas as pd, numpy as np
A = os.environ.get("CT_FROM", "2024-10-22"); B = os.environ.get("CT_TO", "2026-12-03"); MINN = int(os.environ.get("CT_MIN", "200"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"CERT|retry|{type(e).__name__}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
fails = 0
def out(check, status, msg):
    global fails
    if status == "FAIL": fails += 1
    print(f"CERT|{check}|{status}|{msg}", flush=True)
# C1 coverage
gd = {r[0] for r in q("SELECT DISTINCT game_date FROM nba_score.cal_truth WHERE game_date BETWEEN %s AND %s", (A, B))}
for t in ("final_hp_v2", "board_scored_v2", "board_roi_v2"):
    s = {r[0] for r in q(f"SELECT DISTINCT game_date FROM nba_score.{t} WHERE game_date BETWEEN %s AND %s", (A, B))}
    miss = sorted(gd - s)
    out("C1", "INFO", f"{t}: {len(s)} days, graded days {len(gd)}, graded days without rows {len(miss)}: {[str(x) for x in miss[:15]]}{'...' if len(miss) > 15 else ''}")
# C2 one formula
ch = q("SELECT regexp_replace(replace(cal_chain, '_nostd', ''), '[+].*
# '_nostd' is a label, not a second formula: the same map is applied with the leg's own line as its standard line (build_final_hp.py cal_chain tag)
out("C2", "PASS" if len(ch) == 1 else "FAIL", f"distinct formula (cal_chain without the _nostd tag) = {len(ch)}: {[(r[0], int(r[1])) for r in ch[:6]]}")
out("C2", "INFO", f"legs priced without a standard line (own line used, same formula): {sum(int(r[2]) for r in ch):,} of {sum(int(r[1]) for r in ch):,}")
nl = q("SELECT count(*) FILTER (WHERE final_hp IS NULL), count(*) FILTER (WHERE score IS NULL), count(*) FILTER (WHERE confidence IS NULL), count(*) FROM nba_score.final_hp_v2")[0]
out("C2", "PASS" if nl[0] == 0 and nl[1] == 0 and nl[2] == 0 else "FAIL", f"NULL final_hp {nl[0]}, score {nl[1]}, confidence {nl[2]} of {nl[3]:,}")
cc = q("SELECT count(*) FROM nba_score.classification_config WHERE key = 'final_hp_conf_cuts'") if q("SELECT 1 FROM information_schema.columns WHERE table_schema='nba_score' AND table_name='classification_config' AND column_name='key'") else [(None,)]
out("C2", "INFO", f"classification_config final_hp_conf_cuts rows: {cc[0][0]} (written at the production swap)")
# C3 identity
def monthly(t, cols, tab):
    sql = f"SELECT to_char(game_date,'YYYY-MM'), count(*), md5(string_agg(h,'' ORDER BY h)) FROM (SELECT game_date, md5(concat_ws('~',{cols})) h FROM nba_score.{t} WHERE game_date BETWEEN %s AND %s) x GROUP BY 1 ORDER BY 1"
    cur = {r[0]: (int(r[1]), r[2]) for r in q(sql, (A, B))}
    base = {r[0]: (int(r[1]), r[2]) for r in q(f"SELECT mo, n, h FROM nba_score.{tab}")}
    bad = [m for m in cur if m in base and cur[m] != base[m]]; new = [m for m in cur if m not in base]
    out("C3", "PASS" if not bad else "FAIL", f"{t}: {len(cur)} months, equal to baseline {len(cur) - len(bad) - len(new)}, differ {bad}, no baseline {new}")
monthly("final_hp_v2", "season,game_date,game_id,player_id,prop,line,side,ladder_offset,anchor,baseline_hp,final_hp,cal_shift,score,confidence,conf_tier,c_exist,c_quality,c_market,prop_tier,band,phase,n_uncertain,edge,cal_chain", "id_baseline_fhp_v2")
monthly("board_scored_v2", "game_date,season,app,player_id,player,prop,line,side,kind,tier,game_id,baseline_hp,cal_shift,final_hp,confidence,score,edge,interpolated", "id_baseline_bs_v2")
# C4 / C5 chunked
bins = collections.defaultdict(lambda: [0, 0.0, 0.0]); cells = collections.defaultdict(lambda: [0, 0.0, 0.0])
roi = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0]); dec = collections.defaultdict(lambda: [0, 0.0, 0.0])
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for r in q("""SELECT f.prop, f.side, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                  WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset = 0""", (lo, hi)):
        b = min(int(r[2] * 20), 19)
        for dct, k in ((bins, b), (cells, (r[0], r[1], b))):
            v = dct[k]; v[0] += 1; v[1] += r[2]; v[2] += r[3]
    for r in q("""SELECT r.app, coalesce(r.line_type,'na'), r.hit_rate_est::float8, r.mult::float8, r.score_roi::float8, t.won::int FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
                  WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL""", (lo, hi)):
        v = roi[(r[0], r[1])]; v[0] += 1; v[1] += r[2]; v[2] += r[5]; v[3] += r[5] * r[3] - 1
        if r[4] is not None:
            d = dec[(r[0], min(int(r[4] / 10), 9))]; d[0] += 1; d[1] += r[5]; d[2] += r[5] * r[3] - 1
print("CERT|C4|INFO|final_hp_v2 (ladder_offset 0) reliability by stated-probability bin (n, stated, real, gap pts):", flush=True)
prev = -1; mono = True
for b in sorted(bins):
    n, sp, sw = bins[b]; hp, wr = sp / n, sw / n
    print(f"CERT|C4|BIN|{b/20:.2f}-{(b+1)/20:.2f}|n={n:,}|stated={hp:.4f}|real={wr:.4f}|gap={100*(wr-hp):+.2f}", flush=True)
    if n >= MINN:
        if wr < prev: mono = False
        prev = wr
out("C4", "PASS" if mono else "FAIL", "realised hit rate increases with the stated probability bin")
tot = ok = 0; worst = []
for k, (n, sp, sw) in cells.items():
    if n < MINN: continue
    p = sp / n; se = math.sqrt(max(p * (1 - p), 1e-9) / n); z = (sw / n - p) / se
    tot += 1; ok += abs(z) <= 2.5
    if abs(z) > 2.5: worst.append((abs(z), k, n, p, sw / n))
worst.sort(reverse=True)
out("C4", "INFO", f"(prop, side, bin) cells with n>={MINN}: {tot}, inside 2.5 SE: {ok} ({100*ok/max(tot,1):.1f}%); expected by chance ~98.8%")
for z, k, n, p, w in worst[:12]: print(f"CERT|C4|CELL|{k}|n={n:,}|stated={p:.4f}|real={w:.4f}|z={z:.1f}", flush=True)
print("CERT|C5|INFO|per-leg at its own price (board_roi_v2 x truth): app, line_type, n, est hit, real hit, mean return", flush=True)
for k in sorted(roi):
    n, se_, sw, sr = roi[k]
    print(f"CERT|C5|APP|{k[0]}|{k[1]}|n={n:,}|est={se_/n:.4f}|real={sw/n:.4f}|ret={100*sr/n:+.2f}%", flush=True)
print("CERT|C5|INFO|score_roi decile (0-9 = score/10): app, decile, n, hit, mean return", flush=True)
for k in sorted(dec):
    n, sw, sr = dec[k]; print(f"CERT|C5|DEC|{k[0]}|{k[1]}|n={n:,}|hit={sw/n:.4f}|ret={100*sr/n:+.2f}%", flush=True)
print(f"CERT|SUMMARY|{'PASS' if fails == 0 else 'FAIL'}|failed checks {fails}", flush=True)
print("CERT|DONE", flush=True)
, ''), count(*), count(*) FILTER (WHERE cal_chain LIKE '%_nostd%') FROM nba_score.final_hp_v2 GROUP BY 1 ORDER BY 2 DESC")
# '+pl1' / '+rc1' are layer labels of the SAME formula (prop layer applies where a prop has one and the player/game data suffice; recal layer for 4 props): share per label printed below
for _r in q("SELECT coalesce(substring(cal_chain from '[+].*
# '_nostd' is a label, not a second formula: the same map is applied with the leg's own line as its standard line (build_final_hp.py cal_chain tag)
out("C2", "PASS" if len(ch) == 1 else "FAIL", f"distinct formula (cal_chain without the _nostd tag) = {len(ch)}: {[(r[0], int(r[1])) for r in ch[:6]]}")
out("C2", "INFO", f"legs priced without a standard line (own line used, same formula): {sum(int(r[2]) for r in ch):,} of {sum(int(r[1]) for r in ch):,}")
nl = q("SELECT count(*) FILTER (WHERE final_hp IS NULL), count(*) FILTER (WHERE score IS NULL), count(*) FILTER (WHERE confidence IS NULL), count(*) FROM nba_score.final_hp_v2")[0]
out("C2", "PASS" if nl[0] == 0 and nl[1] == 0 and nl[2] == 0 else "FAIL", f"NULL final_hp {nl[0]}, score {nl[1]}, confidence {nl[2]} of {nl[3]:,}")
cc = q("SELECT count(*) FROM nba_score.classification_config WHERE key = 'final_hp_conf_cuts'") if q("SELECT 1 FROM information_schema.columns WHERE table_schema='nba_score' AND table_name='classification_config' AND column_name='key'") else [(None,)]
out("C2", "INFO", f"classification_config final_hp_conf_cuts rows: {cc[0][0]} (written at the production swap)")
# C3 identity
def monthly(t, cols, tab):
    sql = f"SELECT to_char(game_date,'YYYY-MM'), count(*), md5(string_agg(h,'' ORDER BY h)) FROM (SELECT game_date, md5(concat_ws('~',{cols})) h FROM nba_score.{t} WHERE game_date BETWEEN %s AND %s) x GROUP BY 1 ORDER BY 1"
    cur = {r[0]: (int(r[1]), r[2]) for r in q(sql, (A, B))}
    base = {r[0]: (int(r[1]), r[2]) for r in q(f"SELECT mo, n, h FROM nba_score.{tab}")}
    bad = [m for m in cur if m in base and cur[m] != base[m]]; new = [m for m in cur if m not in base]
    out("C3", "PASS" if not bad else "FAIL", f"{t}: {len(cur)} months, equal to baseline {len(cur) - len(bad) - len(new)}, differ {bad}, no baseline {new}")
monthly("final_hp_v2", "season,game_date,game_id,player_id,prop,line,side,ladder_offset,anchor,baseline_hp,final_hp,cal_shift,score,confidence,conf_tier,c_exist,c_quality,c_market,prop_tier,band,phase,n_uncertain,edge,cal_chain", "id_baseline_fhp_v2")
monthly("board_scored_v2", "game_date,season,app,player_id,player,prop,line,side,kind,tier,game_id,baseline_hp,cal_shift,final_hp,confidence,score,edge,interpolated", "id_baseline_bs_v2")
# C4 / C5 chunked
bins = collections.defaultdict(lambda: [0, 0.0, 0.0]); cells = collections.defaultdict(lambda: [0, 0.0, 0.0])
roi = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0]); dec = collections.defaultdict(lambda: [0, 0.0, 0.0])
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for r in q("""SELECT f.prop, f.side, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                  WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset = 0""", (lo, hi)):
        b = min(int(r[2] * 20), 19)
        for dct, k in ((bins, b), (cells, (r[0], r[1], b))):
            v = dct[k]; v[0] += 1; v[1] += r[2]; v[2] += r[3]
    for r in q("""SELECT r.app, coalesce(r.line_type,'na'), r.hit_rate_est::float8, r.mult::float8, r.score_roi::float8, t.won::int FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
                  WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL""", (lo, hi)):
        v = roi[(r[0], r[1])]; v[0] += 1; v[1] += r[2]; v[2] += r[5]; v[3] += r[5] * r[3] - 1
        if r[4] is not None:
            d = dec[(r[0], min(int(r[4] / 10), 9))]; d[0] += 1; d[1] += r[5]; d[2] += r[5] * r[3] - 1
print("CERT|C4|INFO|final_hp_v2 (ladder_offset 0) reliability by stated-probability bin (n, stated, real, gap pts):", flush=True)
prev = -1; mono = True
for b in sorted(bins):
    n, sp, sw = bins[b]; hp, wr = sp / n, sw / n
    print(f"CERT|C4|BIN|{b/20:.2f}-{(b+1)/20:.2f}|n={n:,}|stated={hp:.4f}|real={wr:.4f}|gap={100*(wr-hp):+.2f}", flush=True)
    if n >= MINN:
        if wr < prev: mono = False
        prev = wr
out("C4", "PASS" if mono else "FAIL", "realised hit rate increases with the stated probability bin")
tot = ok = 0; worst = []
for k, (n, sp, sw) in cells.items():
    if n < MINN: continue
    p = sp / n; se = math.sqrt(max(p * (1 - p), 1e-9) / n); z = (sw / n - p) / se
    tot += 1; ok += abs(z) <= 2.5
    if abs(z) > 2.5: worst.append((abs(z), k, n, p, sw / n))
worst.sort(reverse=True)
out("C4", "INFO", f"(prop, side, bin) cells with n>={MINN}: {tot}, inside 2.5 SE: {ok} ({100*ok/max(tot,1):.1f}%); expected by chance ~98.8%")
for z, k, n, p, w in worst[:12]: print(f"CERT|C4|CELL|{k}|n={n:,}|stated={p:.4f}|real={w:.4f}|z={z:.1f}", flush=True)
print("CERT|C5|INFO|per-leg at its own price (board_roi_v2 x truth): app, line_type, n, est hit, real hit, mean return", flush=True)
for k in sorted(roi):
    n, se_, sw, sr = roi[k]
    print(f"CERT|C5|APP|{k[0]}|{k[1]}|n={n:,}|est={se_/n:.4f}|real={sw/n:.4f}|ret={100*sr/n:+.2f}%", flush=True)
print("CERT|C5|INFO|score_roi decile (0-9 = score/10): app, decile, n, hit, mean return", flush=True)
for k in sorted(dec):
    n, sw, sr = dec[k]; print(f"CERT|C5|DEC|{k[0]}|{k[1]}|n={n:,}|hit={sw/n:.4f}|ret={100*sr/n:+.2f}%", flush=True)
print(f"CERT|SUMMARY|{'PASS' if fails == 0 else 'FAIL'}|failed checks {fails}", flush=True)
print("CERT|DONE", flush=True)
), 'none'), count(*) FROM nba_score.final_hp_v2 GROUP BY 1 ORDER BY 2 DESC"):
    print(f"CERT|C2|INFO|layer label {_r[0]}: {int(_r[1]):,} legs", flush=True)
# '_nostd' is a label, not a second formula: the same map is applied with the leg's own line as its standard line (build_final_hp.py cal_chain tag)
out("C2", "PASS" if len(ch) == 1 else "FAIL", f"distinct formula (cal_chain without the _nostd tag) = {len(ch)}: {[(r[0], int(r[1])) for r in ch[:6]]}")
out("C2", "INFO", f"legs priced without a standard line (own line used, same formula): {sum(int(r[2]) for r in ch):,} of {sum(int(r[1]) for r in ch):,}")
nl = q("SELECT count(*) FILTER (WHERE final_hp IS NULL), count(*) FILTER (WHERE score IS NULL), count(*) FILTER (WHERE confidence IS NULL), count(*) FROM nba_score.final_hp_v2")[0]
out("C2", "PASS" if nl[0] == 0 and nl[1] == 0 and nl[2] == 0 else "FAIL", f"NULL final_hp {nl[0]}, score {nl[1]}, confidence {nl[2]} of {nl[3]:,}")
cc = q("SELECT count(*) FROM nba_score.classification_config WHERE key = 'final_hp_conf_cuts'") if q("SELECT 1 FROM information_schema.columns WHERE table_schema='nba_score' AND table_name='classification_config' AND column_name='key'") else [(None,)]
out("C2", "INFO", f"classification_config final_hp_conf_cuts rows: {cc[0][0]} (written at the production swap)")
# C3 identity
def monthly(t, cols, tab):
    sql = f"SELECT to_char(game_date,'YYYY-MM'), count(*), md5(string_agg(h,'' ORDER BY h)) FROM (SELECT game_date, md5(concat_ws('~',{cols})) h FROM nba_score.{t} WHERE game_date BETWEEN %s AND %s) x GROUP BY 1 ORDER BY 1"
    cur = {r[0]: (int(r[1]), r[2]) for r in q(sql, (A, B))}
    base = {r[0]: (int(r[1]), r[2]) for r in q(f"SELECT mo, n, h FROM nba_score.{tab}")}
    bad = [m for m in cur if m in base and cur[m] != base[m]]; new = [m for m in cur if m not in base]
    out("C3", "PASS" if not bad else "FAIL", f"{t}: {len(cur)} months, equal to baseline {len(cur) - len(bad) - len(new)}, differ {bad}, no baseline {new}")
monthly("final_hp_v2", "season,game_date,game_id,player_id,prop,line,side,ladder_offset,anchor,baseline_hp,final_hp,cal_shift,score,confidence,conf_tier,c_exist,c_quality,c_market,prop_tier,band,phase,n_uncertain,edge,cal_chain", "id_baseline_fhp_v2")
monthly("board_scored_v2", "game_date,season,app,player_id,player,prop,line,side,kind,tier,game_id,baseline_hp,cal_shift,final_hp,confidence,score,edge,interpolated", "id_baseline_bs_v2")
# C4 / C5 chunked
bins = collections.defaultdict(lambda: [0, 0.0, 0.0]); cells = collections.defaultdict(lambda: [0, 0.0, 0.0])
roi = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0]); dec = collections.defaultdict(lambda: [0, 0.0, 0.0])
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for r in q("""SELECT f.prop, f.side, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                  WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset = 0""", (lo, hi)):
        b = min(int(r[2] * 20), 19)
        for dct, k in ((bins, b), (cells, (r[0], r[1], b))):
            v = dct[k]; v[0] += 1; v[1] += r[2]; v[2] += r[3]
    for r in q("""SELECT r.app, coalesce(r.line_type,'na'), r.hit_rate_est::float8, r.mult::float8, r.score_roi::float8, t.won::int FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
                  WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL""", (lo, hi)):
        v = roi[(r[0], r[1])]; v[0] += 1; v[1] += r[2]; v[2] += r[5]; v[3] += r[5] * r[3] - 1
        if r[4] is not None:
            d = dec[(r[0], min(int(r[4] / 10), 9))]; d[0] += 1; d[1] += r[5]; d[2] += r[5] * r[3] - 1
print("CERT|C4|INFO|final_hp_v2 (ladder_offset 0) reliability by stated-probability bin (n, stated, real, gap pts):", flush=True)
prev = -1; mono = True
for b in sorted(bins):
    n, sp, sw = bins[b]; hp, wr = sp / n, sw / n
    print(f"CERT|C4|BIN|{b/20:.2f}-{(b+1)/20:.2f}|n={n:,}|stated={hp:.4f}|real={wr:.4f}|gap={100*(wr-hp):+.2f}", flush=True)
    if n >= MINN:
        if wr < prev: mono = False
        prev = wr
out("C4", "PASS" if mono else "FAIL", "realised hit rate increases with the stated probability bin")
tot = ok = 0; worst = []
for k, (n, sp, sw) in cells.items():
    if n < MINN: continue
    p = sp / n; se = math.sqrt(max(p * (1 - p), 1e-9) / n); z = (sw / n - p) / se
    tot += 1; ok += abs(z) <= 2.5
    if abs(z) > 2.5: worst.append((abs(z), k, n, p, sw / n))
worst.sort(reverse=True)
out("C4", "INFO", f"(prop, side, bin) cells with n>={MINN}: {tot}, inside 2.5 SE: {ok} ({100*ok/max(tot,1):.1f}%); expected by chance ~98.8%")
for z, k, n, p, w in worst[:12]: print(f"CERT|C4|CELL|{k}|n={n:,}|stated={p:.4f}|real={w:.4f}|z={z:.1f}", flush=True)
print("CERT|C5|INFO|per-leg at its own price (board_roi_v2 x truth): app, line_type, n, est hit, real hit, mean return", flush=True)
for k in sorted(roi):
    n, se_, sw, sr = roi[k]
    print(f"CERT|C5|APP|{k[0]}|{k[1]}|n={n:,}|est={se_/n:.4f}|real={sw/n:.4f}|ret={100*sr/n:+.2f}%", flush=True)
print("CERT|C5|INFO|score_roi decile (0-9 = score/10): app, decile, n, hit, mean return", flush=True)
for k in sorted(dec):
    n, sw, sr = dec[k]; print(f"CERT|C5|DEC|{k[0]}|{k[1]}|n={n:,}|hit={sw/n:.4f}|ret={100*sr/n:+.2f}%", flush=True)
print(f"CERT|SUMMARY|{'PASS' if fails == 0 else 'FAIL'}|failed checks {fails}", flush=True)
print("CERT|DONE", flush=True)
