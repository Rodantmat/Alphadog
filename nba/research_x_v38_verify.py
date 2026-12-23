#!/usr/bin/env python3
"""x_v38_verify: READ-ONLY verification harness for builder v3.8 (candidate nba/research_x_v38_cand_build.py) against the production v3.7 file nba/final_slips_build.py.
Env: PART=core|shims  DATES=2026-12-21,2026-12-22,2026-12-16,2026-12-14
core : per date, DRY replays of OLD and NEW builder in one process (same DB state), proves every v3.7 set (rows incl. legs/note/stake, summary lines, counters) unchanged, control = OLD twice;
       DRY per-set slip counts of the new sets; MODE=selfcheck of the candidate (runpy as __main__) for each date.
shims: re-check and tracker shims (candidate copies with the v3.8 skip patch) run DRY against the candidate builder; old-set output compared with the old shims on the old builder.
Never writes: connection is read-only, DRY=1 everywhere."""
import os, sys, io, re, json, hashlib, runpy, contextlib, importlib.util, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import psycopg
PART = os.environ.get("PART", "core")
DATES = os.environ.get("DATES", "2026-12-21,2026-12-22,2026-12-16,2026-12-14").split(",")

def load(name, fn):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m

def conn_ro():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0"); c.execute("SET default_transaction_read_only = on"); return c

def cap(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try: r = fn(*a, **k)
        except SystemExit as e: r = e.code
    return r, buf.getvalue()

def norm(x): return re.sub(r"age_h=[0-9.]+", "age_h=N", x)   # wall-clock age of the board ticks between runs (BACKFILL warning line only); nothing else is normalised

def sha(x): return hashlib.sha256(x.encode()).hexdigest()[:16]
OK = True
def check(name, ok, detail=""):
    global OK
    print(f"V38V|{'PASS' if ok else 'FAIL'}|{name}|{detail}", flush=True)
    if not ok: OK = False

def is_new_line(ln, V38):
    f = ln.split("|")
    if len(f) < 4: return False
    if "v38_shadow" in ln: return True
    if f[2] in V38: return True                                       # plan log line FINAL|d|NAME|...
    return bool(re.match(r"^(%s)_\d" % "|".join(sorted(V38, key=len, reverse=True)), f[3]))   # FINAL|d|app|cand|DRY|...

def core():
    OLD = load("old_build", "final_slips_build.py"); NEW = load("new_build", "research_x_v38_cand_build.py")
    V38 = NEW.V38
    check("module versions", "v3.8" in NEW.__doc__.splitlines()[0] and "v3.7" in OLD.__doc__.splitlines()[0], f"old={OLD.__doc__.splitlines()[0][:48]} new={NEW.__doc__.splitlines()[0][:48]}")
    check("SPECS: v3.7 specs byte-identical in the candidate", [sp for sp in NEW.SPECS if sp["name"] not in V38] == OLD.SPECS and all(sp["stake"] == 0.0 and sp["role"] == "SHADOW" for sp in NEW.SPECS if sp["name"] in V38),
          f"old={len(OLD.SPECS)} new_total={len(NEW.SPECS)} new_sets={sorted(V38)}")
    conn = conn_ro()
    for d in DATES:
        os.environ["DRY"] = "1"; os.environ["FORCE"] = "1"; os.environ["DATE"] = d
        # control: OLD twice on the same state
        _, o1 = cap(OLD.snapshot, conn); _, o2 = cap(OLD.snapshot, conn); _, n1 = cap(NEW.snapshot, conn)
        o1, o2, n1 = norm(o1), norm(o2), norm(n1)
        L_old = o1.splitlines(); L_new_all = n1.splitlines()
        L_new = [x for x in L_new_all if not is_new_line(x, V38)]
        check(f"{d} control OLD==OLD (DB state stable)", o1 == o2, f"lines={len(L_old)} sha={sha(o1)}")
        check(f"{d} DRY output of every v3.7 line byte-identical (OLD vs NEW minus v3.8 lines)", L_old == L_new, f"old_lines={len(L_old)} new_lines_kept={len(L_new)} old_sha={sha(o1)} new_sha={sha(chr(10).join(L_new)+chr(10))}")
        if L_old != L_new:
            ex = collections.Counter(L_new) - collections.Counter(L_old); mi = collections.Counter(L_old) - collections.Counter(L_new)
            for x in list(ex.elements())[:14]: print("V38V|EXTRA_IN_NEW|" + x[:330])
            for x in list(mi.elements())[:6]: print("V38V|MISSING_IN_NEW|" + x[:330])
            for a, b in list(zip(L_old, L_new))[:6]:
                if a != b: print("V38V|DIFF|old:", a[:300]); print("V38V|DIFF|new:", b[:300])
        # structural: plan() rows of v3.7 sets
        bt = conn.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
        import datetime as dtm
        dd = dtm.date.fromisoformat(d)
        ro, so = OLD.plan(conn, dd, bt, log=lambda s: None); rn, sn = NEW.plan(conn, dd, bt, log=lambda s: None)
        rn_old = [r for r in rn if r[0] not in V38]; rn_new = [r for r in rn if r[0] in V38]
        j = lambda rows: json.dumps(rows, sort_keys=True, default=str)
        check(f"{d} plan() rows of v3.7 sets identical (legs, note, stake, cand)", j(ro) == j(rn_old), f"rows={len(ro)} sha={sha(j(ro))}/{sha(j(rn_old))}")
        check(f"{d} plan() hygiene counters identical", dict(so) == dict(sn), f"{dict(so)}")
        per = collections.Counter(r[0] for r in rn_new); perold = collections.Counter(r[0] for r in rn_old)
        print(f"V38V|COUNTS|{d}|v3.7 sets={json.dumps(dict(perold))}")
        print(f"V38V|COUNTS|{d}|NEW SHADOW sets={json.dumps({n: per.get(n, 0) for n in ['UDG2','UDG4','UDG2N','UDG4N','UDB59','UDH59','UDB57','UDH57','UDBD','UDHD']})}")
        print(f"V38V|COUNTS|{d}|new-set counters={dict(NEW.LAST38.get('st', {}))}")
        for ln in L_new_all:
            if is_new_line(ln, V38) and ln.split("|")[2] in V38: print("V38V|SETLOG|" + ln[:400])
        # candidate rows show the new log fields
        for r in rn_new[:3]: print(f"V38V|SAMPLE|{d}|{r[2]}|stake={r[6]}|{r[5][:420]}")
        # selfcheck of the candidate as __main__
        os.environ["MODE"] = "selfcheck"
        code, so_ = cap(lambda: runpy.run_path(os.path.join(HERE, "research_x_v38_cand_build.py"), run_name="__main__"))
        sc = [x for x in so_.splitlines() if x.startswith("SELFCHECK|")]
        keep = [x for x in sc if re.search(r"RESULT|VIOLATION|v3\.8|PERSET|dry run|unit asserts", x)]
        for x in keep: print("V38V|" + x[:300])
        check(f"{d} MODE=selfcheck exit code 0 / RESULT OK", any("RESULT OK" in x for x in sc), f"exit={code if not isinstance(code, dict) else 'n/a'}")
        os.environ.pop("MODE", None)
        # as-of evidence: graded rows used by the gate vs board time
        n_late = conn.execute("select count(*) from nba_research.legs_graded_live where app='underdog' and game_date<%s and game_date>=date '2025-07-01' and graded_at>%s", (dd, bt)).fetchone()[0]
        print(f"V38V|ASOF|{d}|board_built={bt}|history rows (game_date<D) in legs_graded_live graded AFTER the board time (info; gate never reads game_date>=D)={n_late}")

def shims():
    OLD = load("old_build", "final_slips_build.py"); NEW = load("new_build", "research_x_v38_cand_build.py")
    def run_shim(builder, fn, env):
        sys.modules["final_slips_build"] = builder
        old = {k: os.environ.get(k) for k in env}; os.environ.update(env)
        try: code, out = cap(lambda: runpy.run_path(os.path.join(HERE, fn), run_name="__main__"))
        finally:
            for k, v in old.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
            sys.modules.pop("final_slips_build", None)
        return code, out
    for d in DATES[:3]:
        env = dict(DRY="1", DATE=d, RECHECK_T="60", ANYSTATUS="1", ASOF="2026-12-22T21:30:00+00:00", NOW="2026-12-22T21:30:00+00:00")
        c0, o0 = run_shim(OLD, "final_slips_recheck.py", env); c1, o1 = run_shim(NEW, "research_x_v38_cand_recheck.py", env)
        check(f"{d} recheck shim DRY runs on candidate builder (exit 0) and output identical to old shim on old builder", (c0 in (0, None) or isinstance(c0, dict)) and (c1 in (0, None) or isinstance(c1, dict)) and o0 == o1, f"lines={len(o0.splitlines())} sha={sha(o0)}/{sha(o1)}")
        for x in o1.splitlines()[:4]: print("V38V|RECHECK|" + x[:250])
        if o0 != o1:
            for a, b in list(zip(o0.splitlines(), o1.splitlines()))[:5]:
                if a != b: print("V38V|DIFF|old:", a[:250]); print("V38V|DIFF|new:", b[:250])
    sys.modules["final_slips_build"] = NEW
    rc = load("rc_new", "research_x_v38_cand_recheck.py"); sys.modules.pop("final_slips_build", None)
    ks = sorted(rc.SETS)
    check("recheck _sets(): new plain sets present, gated / depth-aware sets report-only", all(k in rc.SETS for k in ["UDB59_S2", "UDB59_F4", "UDH59_S2", "UDB57_S2", "UDH57_F4", "UDG2N", "UDG4N"]) and not any(k.startswith(("UDG2_", "UDBD", "UDHD")) or k in ("UDG2", "UDG4") for k in rc.SETS), f"keys={ks}")
    conn = conn_ro(); import datetime as dtm
    sys.modules["final_slips_build"] = NEW
    rc2 = load("rc_new2", "research_x_v38_cand_recheck.py"); sys.modules.pop("final_slips_build", None)
    names = NEW.names_map(conn); flags = NEW.ud_flags(conn, dtm.date(2026, 12, 21))
    for k in ["UDB59_S2", "UDH57_F4", "UDG2N", "UDG4N"]:
        try:
            pl = rc2.pool(conn, "2026-12-21", k, names, None, flags); check(f"recheck pool() works for {k}", True, f"pool={len(pl)}")
        except Exception as e: check(f"recheck pool() works for {k}", False, repr(e)[:200])
    env = dict(DRY="1")
    c0, o0 = run_shim(OLD, "final_slips_tracker.py", env); c1, o1 = run_shim(NEW, "research_x_v38_cand_tracker.py", env)
    check("tracker shim DRY runs on candidate builder (no exception)", all(c in (0, None) or isinstance(c, dict) for c in (c0, c1)), f"lines old={len(o0.splitlines())} new={len(o1.splitlines())}")
    oldnames = {sp["name"] for sp in OLD.SPECS}
    def tl(o, keep): return [x for x in o.splitlines() if x.startswith("TRACK|") and any(f"|{n}|" in x or f"|{n}_" in x for n in keep)]
    a = [x for x in o0.splitlines() if x.startswith("TRACK|")]
    b = [x for x in o1.splitlines() if x.startswith("TRACK|")]
    check("tracker output for every v3.7 set identical (v3.8 sets not replayed)", a == b, f"old_lines={len(a)} new_kept={len(b)}")
    if a != b:
        for x, y in list(zip(a, b))[:5]:
            if x != y: print("V38V|DIFF|old:", x[:250]); print("V38V|DIFF|new:", y[:250])
    for x in o1.splitlines():
        if re.search(r"\|(UDB59|UDH59|UDB57|UDH57|UDG2N|UDG4N)(_|\|)", x) and x.startswith("TRACK|"): print("V38V|TRACKNEW|" + x[:260])

if __name__ == "__main__":
    (core if PART == "core" else shims)()
    print(f"V38V|RESULT|{PART}|{'ALL PASS' if OK else 'FAILURES'}")
    sys.exit(0 if OK else 1)
