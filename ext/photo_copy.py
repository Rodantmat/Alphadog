"""Save every product picture that is not yet in our storage to R2 (bucket cpdb-photos, key p/<ab>/<sha1(link)>),
so a new picture does not wait for its first view. Asks our app (which holds the storage) to save each link of cpdb.products img1-3;
cpdb.photo_copy remembers what was handled. Sites that refused or blocked us are never asked; a host that answers 401/403/429
is left alone for the rest of the run; robots.txt is respected; redirects are checked the same way.
Usage: python photo_copy.py [--dry] [max=20000]     Env: DATABASE_URL (never printed)."""
import collections, concurrent.futures as cf, hashlib, os, sys, threading, time, urllib.robotparser
from urllib.parse import urlsplit

import requests

import robots_rules

APP = "https://alphadog-salud.rodolfoaamattos.workers.dev"
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
REFUSED, stopped, robots = set(), set(), {}
lock = threading.Lock()
slots = collections.defaultdict(lambda: threading.Semaphore(2))


def site(h):
    return (h or "").strip().lower().split("@")[-1].split(":")[0].rstrip(".").removeprefix("www.")


def is_refused(h):
    h = site(h)
    return any(h == b or h.endswith("." + b) for b in REFUSED)


def digest(link):
    return hashlib.sha1(link.encode("utf-8")).hexdigest()


def allowed(url, sess):
    p = urlsplit(url); base = f"{p.scheme}://{p.netloc}"
    if base not in robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = sess.get(base + "/robots.txt", timeout=15, headers={"User-Agent": UA}, allow_redirects=False)
            if r.status_code == 429:
                stopped.add(site(p.netloc))
            rp = robots_rules.parse(r.text if r.status_code == 200 else "")   # image servers often answer 403/404: no rules file
        except requests.RequestException:
            rp.parse([])
        robots[base] = rp
    return robots_rules.allowed(robots[base], url, UA)


def copy_one(ean, n, link, sess):
    """Ask our app to save one picture. -> reason ('saved'/'stored' = it is in our storage)."""
    url = "https:" + link if link.startswith("//") else link
    host = site(urlsplit(url).netloc)
    if is_refused(host):
        # never contacts the site: the app answers from our storage, and its own list stops it from fetching there
        try:
            r = sess.get(f"{APP}/photo/{ean}/{n}", params={"v": digest(link), "copy": "1"}, timeout=45)
        except requests.RequestException:
            return "neterr"
        return "stored" if r.status_code == 204 else "refused_missing" if r.status_code == 404 else "neterr"
    if host in stopped:
        return "stopped"
    with lock:
        slot = slots[host]
    with slot:
        if not allowed(url, sess):
            return "robots"
        for i in range(4):
            try:
                r = sess.get(f"{APP}/photo/{ean}/{n}", params={"v": digest(link), "copy": "1"}, timeout=45)
            except requests.RequestException:
                return "neterr"
            if r.status_code == 429:          # our own app's limit: wait for the next minute
                time.sleep(20 * (i + 1)); continue
            if r.status_code == 204:
                return r.headers.get("x-copy", "saved")
            src = r.headers.get("x-source-status")
            if src in ("401", "403", "429"):
                stopped.add(host)
                print(f"site said no, left alone: {host} ({src})", flush=True)
                return "stopped"
            if src:
                return "http" + src
            return "unusable" if r.status_code == 404 else "neterr"
    return "neterr"


def main():
    import psycopg
    args = [a for a in sys.argv[1:] if a != "--dry"]; dry = "--dry" in sys.argv
    limit = int(args[0]) if args else 20000
    db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt"), encoding="utf-8") as f:
        REFUSED.update(site(x) for x in f if x.strip() and not x.startswith("#"))
    REFUSED.update(site(r[0]) for r in db.execute("select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status='blocked'").fetchall())
    REFUSED.discard("")
    db.execute("create table if not exists cpdb.photo_copy (h text primary key, why text not null, at timestamptz default now())")
    # done for good: in storage, or a picture that will not improve; transient problems are tried again after 2 days
    skip = {r[0] for r in db.execute("select h from cpdb.photo_copy where why not in ('neterr','stopped') or at > now() - interval '2 days'").fetchall()}
    todo, seen, counts = [], set(), collections.Counter()
    for ean, n, link in db.execute("select p.ean, t.n, t.u from cpdb.products p, unnest(array[img1,img2,img3]) with ordinality as t(u,n) where coalesce(t.u,'')<>'' and p.ean ~ '^[0-9]{8,14}$' order by t.n, p.n_sources desc nulls last").fetchall():
        d = digest(link)
        if d in seen:
            continue
        seen.add(d)
        if d in skip:
            counts["already_handled"] += 1
        elif not link.startswith(("http", "//")):
            counts["not_a_web_link"] += 1
        else:
            if is_refused(urlsplit(link if link.startswith("http") else "https:" + link).netloc):
                counts["refused_site"] += 1
            counts["to_check"] += 1; todo.append((ean, n, link))
    print(f"product picture links {len(seen):,}; {dict(counts)}", flush=True)
    if dry:
        return
    local = threading.local()

    def one(item):
        if not hasattr(local, "s"):
            local.s = requests.Session()
        return item[2], copy_one(*item, local.s)

    deadline = time.time() + 60 * int(os.environ.get("MAX_MINUTES", "300"))
    stats, batch = collections.Counter(), todo[:limit]
    with cf.ThreadPoolExecutor(8) as pool:
        for i in range(0, len(batch), 500):
            if time.time() > deadline:
                break
            rows = list(pool.map(one, batch[i:i + 500]))
            for link, why in rows:
                stats[why] += 1
            with db.cursor() as cur:
                cur.executemany("insert into cpdb.photo_copy (h, why) values (%s,%s) on conflict (h) do update set why=excluded.why, at=now()",
                                [(digest(link), why) for link, why in rows])
            for h in stopped - REFUSED:      # a site that said no goes on the shared list, for the app and every other job
                db.execute("insert into cpdb.refused_hosts (host) values (%s) on conflict do nothing", (h,))
            REFUSED.update(stopped)
            print(f"{sum(stats.values()):,}/{len(batch):,} {dict(stats)}", flush=True)
    print(f"DONE {dict(stats)}; not yet checked {len(todo) - sum(stats.values()):,}", flush=True)


if __name__ == "__main__":
    main()
