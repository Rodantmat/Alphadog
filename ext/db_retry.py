"""One autocommit connection that survives a database restart (2026-12-29: 'terminating connection due to administrator command' ended two
discovery runs and three label-reading runs with hours of work behind them). Every statement is its own transaction, so a retry is safe
for the jobs that use it (upserts and conditional updates)."""
import os, time
import psycopg


class Conn:
    def __init__(self, dsn=None, tries=8, wait=15):
        self.dsn, self.tries, self.wait = dsn or os.environ["DATABASE_URL"], tries, wait
        self._open()

    def _open(self):
        self.con = psycopg.connect(self.dsn, autocommit=True); self.cur = self.con.cursor()

    def _run(self, how, *a, **k):
        for i in range(self.tries):
            try:
                cur = self.con.cursor(); getattr(cur, how)(*a, **k); self.cur = cur
                return cur
            except (psycopg.OperationalError, psycopg.InterfaceError) as e:
                if isinstance(e, (psycopg.errors.QueryCanceled, psycopg.errors.LockNotAvailable, psycopg.errors.DeadlockDetected)) or i == self.tries - 1:
                    raise
                print("DB reconnect", type(e).__name__, flush=True)
                for j in range(self.tries):
                    time.sleep(self.wait)
                    try:
                        self._open(); break
                    except psycopg.OperationalError:
                        pass

    def execute(self, *a, **k):
        return self._run("execute", *a, **k)

    def executemany(self, *a, **k):
        return self._run("executemany", *a, **k)

    def cursor(self):
        return self

    def __getattr__(self, n):                      # fetchall, fetchone, rowcount ... of the last statement
        return getattr(self.cur, n)
