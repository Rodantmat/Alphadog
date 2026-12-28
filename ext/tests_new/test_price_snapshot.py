"""Runs price_snapshot against a throwaway local Postgres (skipped where the server binaries are absent)."""
import os; os.environ["PRICE_HOURS"] = "1000000"   # fixed dates below
import glob, os, shutil, subprocess, sys, tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
psycopg = pytest.importorskip("psycopg")
import price_snapshot as ps

BIN = next(iter(sorted(glob.glob("/usr/lib/postgresql/*/bin"), reverse=True)), None) or os.path.dirname(shutil.which("pg_ctl") or "")

# the view as it was before this change, so CREATE OR REPLACE is proven to keep the column types
OLD_VIEW = """create view cpdb.price_summary as
with cur as (select distinct on (ean, source) ean, source, price_cop, last_seen from cpdb.price_obs
  where last_seen > current_date - 45 order by ean, source, first_seen desc)
select ean, count(*) n_stores, min(price_cop) min_cop, max(price_cop) max_cop, round(avg(price_cop)) avg_cop,
  percentile_cont(0.5) within group (order by price_cop::float8) median_cop,
  (array_agg(source order by price_cop))[1] cheapest_store, max(last_seen) last_seen from cur group by ean"""


@pytest.fixture()
def con():
    if not BIN or not os.path.exists(os.path.join(BIN, "initdb")):
        pytest.skip("no postgres server binaries")
    d = tempfile.mkdtemp(prefix="pg")
    pre = []
    if os.geteuid() == 0:
        shutil.chown(d, "postgres")
        pre = ["runuser", "-u", "postgres", "--"]
    data = os.path.join(d, "data")
    subprocess.run(pre + [f"{BIN}/initdb", "-D", data, "-A", "trust", "-U", "postgres"], check=True, capture_output=True)
    subprocess.run(pre + [f"{BIN}/pg_ctl", "-D", data, "-w", "-l", f"{d}/log", "-o", f"-k {d} -c listen_addresses=''", "start"], check=True, capture_output=True)
    try:
        with psycopg.connect(f"host={d} user=postgres dbname=postgres", autocommit=True) as c:
            c.execute("create schema cpdb")
            c.execute("create table cpdb.listings(source text, ean text, price_cop numeric, crawled_at timestamptz)")
            c.execute("create table cpdb.price_obs(ean text, source text, price_cop numeric(12,2), first_seen date, last_seen date, primary key(ean, source, first_seen))")
            c.execute(OLD_VIEW)
            yield c
    finally:
        subprocess.run(pre + [f"{BIN}/pg_ctl", "-D", data, "-m", "immediate", "stop"], capture_output=True)
        shutil.rmtree(d, ignore_errors=True)


def add(c, ean, source, price, days_ago=0):
    c.execute("insert into cpdb.listings values (%s,%s,%s, now() - make_interval(days => %s))", (source, ean, price, days_ago))


def summary(c, ean):
    r = c.execute("select n_stores, min_cop, max_cop, avg_cop, median_cop, cheapest_store from cpdb.price_summary where ean=%s", (ean,)).fetchone()
    return r and (r[0], float(r[1]), float(r[2]), float(r[3]), r[4], r[5])


def test_filters_aliases_outliers(con):
    add(con, "1", "jumbo", 9000); add(con, "1", "metro", 9000)          # same site: one store
    add(con, "1", "olimpica", 10000); add(con, "1", "d1", 11000)
    add(con, "1", "alpina", 5.5)                                         # price per ml
    add(con, "1", "dl_booz_cl", 9990)                                    # Chilean pesos
    add(con, "1", "dl_caretobeauty_com", 2000)                           # euros
    add(con, "1", "locatel", 90000)                                      # box sold under the unit EAN
    add(con, "2", "olimpica", 2000); add(con, "2", "locatel", 20000)     # only 2 stores: cannot tell, keep both
    ps.run(con)
    assert summary(con, "1") == (3, 9000, 11000, 10000, 10000, "jumbo")
    assert summary(con, "2") == (2, 2000, 20000, 11000, 11000, "olimpica")
    stored = {r[0] for r in con.execute("select source from cpdb.price_obs where ean='1'")}
    assert stored == {"jumbo", "metro", "olimpica", "d1", "locatel"}


def test_closed_stores_never_in_summary(con):
    for s in ps.CLOSED_SOURCES:
        add(con, "6", s, 1000)
    add(con, "6", "colsubsidio", 4000); add(con, "6", "d1", 5000)         # the drugstores are open
    add(con, "7", "colsubsidio_mercado", 1000)                            # only a closed store: no summary row
    con.execute("insert into cpdb.price_obs values ('8','merqueo',900,current_date,current_date)")
    ps.run(con)
    assert summary(con, "6") == (2, 4000, 5000, 4500, 4500, "colsubsidio")
    assert summary(con, "7") is None and summary(con, "8") is None
    assert con.execute("select count(*) from cpdb.price_obs where ean='8'").fetchone()[0] == 1


def test_history_extends_and_opens(con):
    add(con, "3", "d1", 5000, 3)
    assert ps.run(con) == (0, 1)
    con.execute("update cpdb.listings set crawled_at = now() - interval '2 days'")
    assert ps.run(con) == (1, 0)
    con.execute("update cpdb.listings set crawled_at = now(), price_cop = 5200")
    assert ps.run(con) == (0, 1)
    assert summary(con, "3") == (1, 5200, 5200, 5200, 5200, "d1")
    assert con.execute("select count(*) from cpdb.price_obs where ean='3'").fetchone()[0] == 2


def test_old_bad_rows_are_ignored_not_deleted(con):
    con.execute("insert into cpdb.price_obs values ('4','alpina',29.7,current_date,current_date),('4','d1',4000,current_date,current_date),('4','olimpica',4100,current_date-60,current_date-60)")
    ps.run(con)
    assert summary(con, "4") == (1, 4000, 4000, 4000, 4000, "d1")
    assert con.execute("select count(*) from cpdb.price_obs where ean='4'").fetchone()[0] == 3


def test_role_that_does_not_own_the_view_still_saves_history(con):
    con.execute("create role loader")
    con.execute("grant usage, create on schema cpdb to loader")
    con.execute("grant select, insert, update on all tables in schema cpdb to loader")
    add(con, "5", "d1", 4000)
    con.execute("set role loader")
    assert ps.run(con) == (0, 1)
