"""Synthetic test of the proposed grade() guards (nba/research/x_grade_guards.patch). Loads the ORIGINAL and PATCHED builder text from the repo
(files given as argv[1], argv[2]) with a fake psycopg and fake connection; no DB access."""
import sys, types, re, datetime
sys.modules["psycopg"] = types.ModuleType("psycopg")
def load(path):
    m = types.ModuleType("b"); m.__dict__["__name__"] = "b"
    exec(compile(open(path).read(), path, "exec"), m.__dict__); return m
class Cur:
    def __init__(s, rows): s.rows = rows
    def fetchall(s): return s.rows
    def fetchone(s): return s.rows[0] if s.rows else None
class Fake:
    def __init__(s, pend, log, today):
        s.pend, s.log, s.today, s.updates = pend, log, today, []   # log: {(date, pid): (pts,reb,ast,oreb,fg3m,stl,blk,tov,min,team)}
    def execute(s, sql, p=()):
        q = " ".join(sql.split())
        if q.startswith("select game_date, app, cand, structure, legs"):
            rows = [(d, a, c, st, lg, (s.today - d).days) if "date - game_date" in q else (d, a, c, st, lg) for d, a, c, st, lg in s.pend]
            return Cur(rows)
        if q.startswith("select team_id, count(*)"):
            cnt = {}
            for (d, pid), v in s.log.items():
                if d == p[0]: cnt[v[9]] = cnt.get(v[9], 0) + 1
            return Cur(list(cnt.items()))
        if q.startswith("select pts,reb"):
            v = s.log.get((p[1], p[0])); return Cur([v[:9]] if v else [])
        if q.startswith("update nba_score.final_slips"):
            s.updates.append((q.split("set ")[1].split(" where")[0][:40], p)); return Cur([])
        raise Exception("unexpected sql " + q[:60])
def run(mod, pend, log, today):
    f = Fake(pend, log, today); out = []
    import io, contextlib
    b = io.StringIO()
    with contextlib.redirect_stdout(b): mod.grade(f)
    return f.updates, b.getvalue()
D = datetime.date(2026, 12, 20); T = datetime.date(2026, 12, 21)
def leg(pid, team, line=10.5): return dict(pid=pid, prop="points", side="Over", line=line, mult=1.7857, team=team)
def teamrows(team, n, base=1):  # n loaded players of the team
    return {(D, f"{team}p{i}"): (15, 3, 3, 1, 1, 1, 0, 2, 30.0, team) for i in range(base, base + n)}
orig, pat = load(sys.argv[1]), load(sys.argv[2])
fails = 0
def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name, extra); fails += 0 if cond else 1
slip = lambda *legs: [(D, "underdog", "UD2_1", "S2", list(legs))]
# S1: whole day not loaded (empty log): original grades as void-all (status graded, profit 0) - patched defers
legs = [leg("A1", "A"), leg("B1", "B")]
u0, _ = run(orig, slip(*legs), {}, T); u1, o1 = run(pat, slip(*legs), {}, T)
check("S1 empty log: original writes graded (wrong, profit 0 forever)", len(u0) == 1 and "graded" in u0[0][0], str(u0))
check("S1 empty log: patched defers, no write", u1 == [] and "DEFER" in o1)
# S2: log loaded for A only (partial load): patched defers, original grades B1 as void
log = teamrows("A", 8); log.update(teamrows("B", 0))
u0, _ = run(orig, slip(*legs), log, T); u1, o1 = run(pat, slip(*legs), log, T)
check("S2 partial load (team B missing)", len(u0) == 1 and u1 == [] and "teams ['B']" in o1)
# S3: full log, both players played -> identical results
log = {**teamrows("A", 8), **teamrows("B", 8)}; log[(D, "A1")] = log.pop((D, "Ap1")); log[(D, "B1")] = log.pop((D, "Bp1"))
u0, _ = run(orig, slip(*legs), log, T); u1, _ = run(pat, slip(*legs), log, T)
check("S3 complete log: patched == original", u0 == u1 and len(u1) == 1, str(u1))
# S4: min=0 row: original grades the 0-stat row (a loss), patched voids (2-pick Standard refunds on <2 legs)
log4 = dict(log); log4[(D, "B1")] = (0, 0, 0, 0, 0, 0, 0, 0, 0.0, "B")
u0, _ = run(orig, slip(*legs), log4, T); u1, _ = run(pat, slip(*legs), log4, T)
check("S4 min=0 row: voided by patch", "voids" in u1[0][0] and u1[0][1][1] == 1 and u0[0][1][1] == 0, f"orig={u0[0][1]} patched={u1[0][1]}")
# S5: postponed game (team B never in log), slip age 3 days -> patched stops deferring and voids
log5 = teamrows("A", 8); log5[(D, "A1")] = log5.pop((D, "Ap1"))
u1, o1 = run(pat, slip(*legs), log5, D + datetime.timedelta(days=3))
check("S5 postponed/never loaded after 2 days: graded with void", len(u1) == 1 and u1[0][1][1] == 1, str(u1))
# S6: leg without team key is not checked (no crash, no defer)
legs6 = [dict(leg("A1", "A"), team=None), leg("B1", "B")]
u1, o1 = run(pat, slip(*legs6), log, T)
check("S6 legs with team=None do not block grading", len(u1) == 1, str(u1))
print("RESULT", "FAIL" if fails else "OK"); sys.exit(1 if fails else 0)
