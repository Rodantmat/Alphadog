"""ACTIONS MINUTES AUDIT (round 7, extra-methods agent). READ-ONLY on GitHub (needs permissions: actions: read), insert-only into
nba_research.x_extra_actions_minutes. Enumerates every workflow run created this month (one query per day, created=YYYY-MM-DD, paged),
estimates billed minutes = sum over jobs of ceil(job seconds / 60) (Linux x1). Run-level estimate ceil((updated_at-run_started_at)/60) is scaled per
workflow by a factor measured on a sample of its runs with the real jobs endpoint (multi-job workflows / rounding).
Env: GITHUB_TOKEN, GITHUB_REPOSITORY, DATABASE_URL, MONTH=YYYY-MM (default current UTC), INCLUDED=3000 (Team plan Linux minutes), SAMPLE=4, DRY=1
"""
import os, sys, json, math, datetime, collections, urllib.request, urllib.error, urllib.parse
TOK = os.environ["GITHUB_TOKEN"]; REPO = os.environ["GITHUB_REPOSITORY"]
INCLUDED = float(os.environ.get("INCLUDED", "3000")); SAMPLE = int(os.environ.get("SAMPLE", "4"))
now = datetime.datetime.now(datetime.timezone.utc)
month = os.environ.get("MONTH") or now.strftime("%Y-%m")
y, mth = map(int, month.split("-")); first = datetime.date(y, mth, 1)
nxt = datetime.date(y + (mth == 12), mth % 12 + 1, 1); dim = (nxt - first).days


def api(path, **q):
    url = f"https://api.github.com/repos/{REPO}/{path}" + ("?" + urllib.parse.urlencode(q) if q else "")
    for att in range(3):
        try:
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOK}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
            with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 502, 503) and att < 2:
                import time; time.sleep(5 * (att + 1)); continue
            raise


def ts(s): return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


runs = {}
last_day = min(nxt - datetime.timedelta(days=1), now.date())
d = first
while d <= last_day:
    pg = 1
    while True:
        j = api("actions/runs", created=d.isoformat(), per_page=100, page=pg)
        for r in j.get("workflow_runs", []): runs[r["id"]] = r
        if len(j.get("workflow_runs", [])) < 100 or pg >= 10: break
        pg += 1
    d += datetime.timedelta(days=1)
print(f"AUDIT|{REPO}|{month}|runs enumerated={len(runs)} through {last_day}")

try:
    rep = api("").get("private") if False else json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{REPO}", headers={"Authorization": f"Bearer {TOK}", "Accept": "application/vnd.github+json"}), timeout=60))
    print(f"AUDIT|repo private={rep.get('private')} visibility={rep.get('visibility')} owner_type={rep.get('owner', {}).get('type')}")
except Exception as e:
    print("AUDIT|repo info unavailable", type(e).__name__)
by = collections.defaultdict(lambda: dict(runs=0, cancelled=0, failed=0, est=0, lo=0, ids=[]))
for r in runs.values():
    w = by[r["name"] or "?"]; w["runs"] += 1
    if r["conclusion"] == "cancelled": w["cancelled"] += 1
    if r["conclusion"] == "failure": w["failed"] += 1
    a, b = ts(r.get("run_started_at")), ts(r.get("updated_at"))
    if r["status"] == "completed" and a and b and b >= a:
        m = max(1, math.ceil((b - a).total_seconds() / 60)); w["est"] += m; w["ids"].append(r["id"])
        # lower bound: a run cancelled within 30 s most probably never got a runner (concurrency cancel of a queued run) -> 0 billed
        if not (r["conclusion"] == "cancelled" and (b - a).total_seconds() < 30): w["lo"] += m
for name, w in by.items():
    ids = w["ids"][-SAMPLE:]; real = est = 0
    for i in ids:
        try:
            jobs = api(f"actions/runs/{i}/jobs", per_page=100).get("jobs", [])
        except Exception as e:
            continue
        rr = runs[i]; a, b = ts(rr["run_started_at"]), ts(rr["updated_at"])
        est += max(1, math.ceil((b - a).total_seconds() / 60))
        for jb in jobs:
            s, c = ts(jb.get("started_at")), ts(jb.get("completed_at"))
            if s and c and jb.get("conclusion") != "skipped": real += max(1, math.ceil((c - s).total_seconds() / 60))
    w["factor"] = (real / est) if est else 1.0
    w["billed"] = w["est"] * w["factor"]; w["billed_lo"] = w["lo"] * w["factor"]
tot = sum(w["billed"] for w in by.values()); tot_lo = sum(w["billed_lo"] for w in by.values())
print(f"AUDIT|lower bound (runs cancelled <30 s counted 0): {tot_lo:.0f} min")
elapsed = (now - datetime.datetime.combine(first, datetime.time(), tzinfo=datetime.timezone.utc)).total_seconds() / 86400.0
proj = tot / elapsed * dim if elapsed > 0 else 0
print(f"AUDIT|billed est total={tot:.0f} min in {elapsed:.2f} days -> projection {proj:.0f} min for {dim} days vs included {INCLUDED:.0f} ({proj/INCLUDED*100:.0f}%)")
print("workflow|runs|cancelled|failed|est_min|factor|billed_min|share%|per_day_now")
rows = sorted(by.items(), key=lambda kv: -kv[1]["billed"])
for name, w in rows[:25]:
    print(f"{name[:60]}|{w['runs']}|{w['cancelled']}|{w['failed']}|{w['est']}|{w['factor']:.2f}|{w['billed']:.0f}|lo={w['billed_lo']:.0f}|{w['billed']/tot*100 if tot else 0:.1f}|{w['billed']/elapsed if elapsed else 0:.1f}")
if not os.environ.get("DRY"):
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("""create table if not exists nba_research.x_extra_actions_minutes(ts timestamptz not null default now(), month text, workflow text, runs int, cancelled int, failed int,
        est_min double precision, factor double precision, billed_min double precision, projected_month_total double precision, included double precision)""")
    for name, w in rows:
        c.execute("insert into nba_research.x_extra_actions_minutes(month,workflow,runs,cancelled,failed,est_min,factor,billed_min,projected_month_total,included) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (month, name, w["runs"], w["cancelled"], w["failed"], w["est"], w["factor"], w["billed"], proj, INCLUDED))
    print("AUDIT|inserted", len(rows), "rows")
