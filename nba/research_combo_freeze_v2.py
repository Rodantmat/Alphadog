"""Freeze the owner-elected round-2 combo sets (2026-11-29). Write-once per app; read-only afterwards."""
import os, json, hashlib, psycopg
ELECT = {"prizepicks": "roi1", "sleeper": "live_plus", "fliff": "allwin", "betr": "small_div"}
c = psycopg.connect(os.environ["DATABASE_URL"])
c.execute("""CREATE TABLE IF NOT EXISTS nba_score.combo_frozen_v2 (
  app text PRIMARY KEY, opt text NOT NULL, elected_on date NOT NULL, policy text NOT NULL,
  fingerprint text NOT NULL, payload text NOT NULL, frozen_at timestamptz DEFAULT now())""")
for app, opt in ELECT.items():
    ex = c.execute("SELECT opt, fingerprint FROM nba_score.combo_frozen_v2 WHERE app=%s", (app,)).fetchone()
    if ex:
        print(f"FRZ|{app} already frozen as {ex[0]} fp={ex[1][:16]} - untouched"); continue
    row = c.execute("SELECT payload FROM nba_score.combo_result_v2 WHERE app=%s AND opt=%s", (app, opt)).fetchone()
    assert row, f"missing {app}/{opt}"
    p = json.loads(row[0])
    core = dict(app=app, opt=opt, order=p["order"], specs=p["specs"], final=p["final"], policy="shrink")
    fp = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    c.execute("INSERT INTO nba_score.combo_frozen_v2 (app,opt,elected_on,policy,fingerprint,payload) VALUES (%s,%s,'2026-11-29','shrink',%s,%s)",
              (app, opt, fp, json.dumps(p)))
    print(f"FRZ|{app} {opt} frozen fp={fp} strategies={len(p['order'])}")
c.commit()
for r in c.execute("SELECT app,opt,elected_on,policy,fingerprint FROM nba_score.combo_frozen_v2 ORDER BY app"):
    print("FRZ|TABLE", r)
c.close()
