"""Generate 320px WebP thumbnails for cpdb.products and store them in R2 bucket cpdb-thumbs (4th image fallback, /thumb/<key>).
Popular products first, resumable (cpdb.thumb_log + products.img_r2), hard caps on total bytes and R2 writes (free tier: 10 GB, 1M Class A/month).
Env: DATABASE_URL, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID (existing repo secrets; never printed)."""
import collections, concurrent.futures as cf, io, ipaddress, os, re, socket, sys, threading, time
from urllib.parse import urljoin, urlsplit

import psycopg
import requests
from PIL import Image, ImageOps

BUCKET = "cpdb-thumbs"
MAX_TOTAL_BYTES = 3_000_000_000      # our thumbnails, all time (30% of the free 10 GB; other buckets share it)
MAX_ACCOUNT_BYTES = 8_000_000_000    # stop if the whole account's R2 storage (when readable) is above this
MAX_WRITES_MONTH = 250_000           # PUT attempts per calendar month (25% of the free 1M Class A)
MAX_WRITES_RUN = 30_000
MAX_OBJECT_BYTES = 80_000
MAX_SOURCE_BYTES = 8_000_000
PUT_INTERVAL = 0.7                   # s between PUTs: ~430 per 5 min, well under the Cloudflare API limit of 1200 shared with deploys
BLOCK_AFTER = 5                      # consecutive 403/429 from a host: leave that host alone for the rest of the run
UA = {"User-Agent": "cpdb-thumbs/1.0", "Accept": "image/webp,image/jpeg,image/png,image/*;q=0.8"}

TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")
ACCOUNT = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
API = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}"
AUTH = {"Authorization": f"Bearer {TOKEN}"}

Image.MAX_IMAGE_PIXELS = 40_000_000
lock = threading.Lock()
streak = collections.Counter()
blocked = set()
host_slots = collections.defaultdict(lambda: threading.Semaphore(3))
local = threading.local()


def session():
    if not hasattr(local, "s"):
        local.s = requests.Session()
    return local.s


def public_host(url):
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname, None))
    except (OSError, ValueError):
        return False


def download(url):
    """-> (bytes | None, reason). 403/429 are never retried."""
    if url.startswith("//"):
        url = "https:" + url
    for _ in range(4):
        host = urlsplit(url).hostname or ""
        if host in blocked:
            return None, "blocked"
        if not public_host(url):
            return None, "badurl"
        with lock:
            slot = host_slots[host]
        with slot:
            try:
                with session().get(url, headers=UA, timeout=20, stream=True, allow_redirects=False) as r:
                    if r.status_code in (403, 429):
                        with lock:
                            streak[host] += 1
                            if streak[host] >= BLOCK_AFTER and host not in blocked:
                                blocked.add(host)
                                print(f"source blocks us, skipping host for this run: {host} ({r.status_code})", flush=True)
                        return None, "blocked"
                    if r.is_redirect:
                        url = urljoin(url, r.headers["location"])
                        continue
                    if r.status_code != 200:
                        return None, f"http{r.status_code}"
                    buf = bytearray()
                    t0 = time.time()
                    for chunk in r.iter_content(65536):
                        buf += chunk
                        if len(buf) > MAX_SOURCE_BYTES or time.time() - t0 > 40:
                            return None, "toobig"
                    with lock:
                        streak[host] = 0
                    return bytes(buf), "ok"
            except requests.RequestException:
                return None, "neterr"
    return None, "redirects"


def make_thumb(raw):
    """-> webp bytes, or None if the source is not a usable picture."""
    try:
        im = Image.open(io.BytesIO(raw))
        im = ImageOps.exif_transpose(im)
        if min(im.size) < 60:
            return None
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.getchannel("A"))
            im = bg
        else:
            im = im.convert("RGB")
        im.thumbnail((320, 320), Image.LANCZOS)
        for q in (72, 55, 40):
            out = io.BytesIO()
            im.save(out, "WEBP", quality=q, method=4)
            if out.tell() <= MAX_OBJECT_BYTES:
                return out.getvalue()
        return None
    except Exception:
        return None


def prepare(row):
    ean, urls = row[0], [u for u in row[1:] if u]
    why = "nosrc"
    for u in urls:
        raw, reason = download(u)
        if raw is not None:
            t = make_thumb(raw)
            if t:
                return ean, t, "ok"
            reason = "badimage"
        if why != "blocked" and why != "neterr":
            why = reason
    return ean, None, why


next_put = [0.0]


def put(key, data):
    """-> (ok, attempts). Runs in the main thread only, paced. A permission error ends the job."""
    attempts = 0
    for _ in range(3):
        time.sleep(max(0.0, next_put[0] - time.time()))
        next_put[0] = time.time() + PUT_INTERVAL
        attempts += 1
        try:
            r = requests.put(f"{API}/objects/{key}", headers={**AUTH, "Content-Type": "image/webp"}, data=data, timeout=60)
        except requests.RequestException:
            time.sleep(5)
            continue
        if r.status_code in (401, 403):
            sys.exit(f"STOP: the repo's CLOUDFLARE_API_TOKEN cannot write R2 objects (HTTP {r.status_code}). R2 credentials are missing.")
        if r.status_code == 200 and r.json().get("success"):
            return True, attempts
        wait = r.headers.get("retry-after", "")
        time.sleep(min(int(wait), 330) if wait.isdigit() else 30 if r.status_code == 429 else 5)
    return False, attempts


def account_bytes():
    """Whole-account R2 storage from the analytics API; None if this token cannot read it."""
    q = """query($a:String!,$s:Time!){viewer{accounts(filter:{accountTag:$a}){r2StorageAdaptiveGroups(limit:100,filter:{datetime_geq:$s}){
           max{payloadSize metadataSize} dimensions{bucketName}}}}}"""
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 2 * 86400))
    try:
        r = requests.post("https://api.cloudflare.com/client/v4/graphql", headers=AUTH, json={"query": q, "variables": {"a": ACCOUNT, "s": since}}, timeout=30).json()
        g = r["data"]["viewer"]["accounts"][0]["r2StorageAdaptiveGroups"]
        return sum(x["max"]["payloadSize"] + x["max"]["metadataSize"] for x in g)
    except Exception:
        return None


def usage(db):
    return db.execute("""select coalesce((select sum(bytes) from (select distinct on (ean) bytes from cpdb.thumb_log where status='ok' order by ean, at desc) x),0),
      coalesce((select sum(writes) from cpdb.thumb_log where at >= date_trunc('month', now())),0)""").fetchone()


def main():
    if not TOKEN or not ACCOUNT:
        sys.exit("STOP: CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID secrets are not set.")
    limit = min(int(os.environ.get("LIMIT") or MAX_WRITES_RUN), MAX_WRITES_RUN)
    deadline = time.time() + 60 * int(os.environ.get("MAX_MINUTES") or 320)

    r = requests.get(API, headers=AUTH, timeout=30)
    if r.status_code != 200:
        sys.exit(f"STOP: cannot read bucket {BUCKET} with the repo's Cloudflare token (HTTP {r.status_code}).")

    db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    db.execute("""create table if not exists cpdb.thumb_log (ean text not null, status text not null, bytes int not null default 0,
                  writes int not null default 0, at timestamptz not null default now())""")
    db.execute("create index if not exists thumb_log_ean on cpdb.thumb_log (ean)")
    # a reload that cleared img_r2 is repaired from the log, without writing to R2 again
    healed = db.execute("""update cpdb.products p set img_r2 = p.ean || '.webp' where p.img_r2 is null
                           and exists (select 1 from cpdb.thumb_log l where l.ean = p.ean and l.status = 'ok')""").rowcount
    total, month = usage(db)
    acct = account_bytes()
    print(f"before: our bytes {total:,} / {MAX_TOTAL_BYTES:,}; writes this month {month:,} / {MAX_WRITES_MONTH:,}; "
          f"account R2 bytes {'unreadable' if acct is None else format(acct, ',')}; repaired {healed}", flush=True)
    if acct is not None and acct > MAX_ACCOUNT_BYTES:
        print("account storage above the safety cap, nothing done")
        return
    limit = min(limit, MAX_WRITES_MONTH - month)
    if limit <= 0 or total + MAX_OBJECT_BYTES > MAX_TOTAL_BYTES:
        print("cap reached, nothing done")
        return

    # popular first: sold in most stores, then most sources. Failed pictures are not retried; blocked/network ones after 14 days.
    rows = db.execute("""select p.ean, p.img1, p.img2, p.img3 from cpdb.products p
        left join cpdb.price_summary s on s.ean = p.ean
        where p.img_r2 is null and coalesce(p.img1, p.img2, p.img3) is not null and p.ean ~ '^[0-9]{6,14}$'
          and not exists (select 1 from cpdb.thumb_log l where l.ean = p.ean and l.status <> 'ok'
                          and (l.status not in ('blocked','neterr','putfail') or l.at > now() - interval '14 days'))
        order by coalesce(s.n_stores, 0) desc, coalesce(p.n_sources, 0) desc, p.updated_at desc nulls last, p.ean
        limit %s""", (limit,)).fetchall()
    print(f"candidates this run: {len(rows):,}", flush=True)

    stats = collections.Counter()
    writes = added = 0
    queue = iter(rows)
    with cf.ThreadPoolExecutor(10) as pool:
        pending = set()
        while True:
            stop = time.time() > deadline or writes >= limit or total + added + MAX_OBJECT_BYTES > MAX_TOTAL_BYTES
            while not stop and len(pending) < 30:
                row = next(queue, None)
                if row is None:
                    break
                pending.add(pool.submit(prepare, row))
            if stop or not pending:
                break
            done, pending = cf.wait(pending, return_when=cf.FIRST_COMPLETED)
            for f in done:
                ean, data, status = f.result()
                n = size = 0
                if data and writes < limit and total + added + len(data) <= MAX_TOTAL_BYTES:
                    ok, n = put(f"{ean}.webp", data)
                    writes += n
                    status = "ok" if ok else "putfail"
                    if ok:
                        size = len(data)
                        added += size
                elif data:
                    continue
                db.execute("insert into cpdb.thumb_log (ean, status, bytes, writes) values (%s,%s,%s,%s)", (ean, status, size, n))
                if status == "ok":
                    db.execute("update cpdb.products set img_r2 = %s where ean = %s and img_r2 is null", (f"{ean}.webp", ean))
                stats[status] += 1
                seen = sum(stats.values())
                if seen % 500 == 0:
                    print(f"{seen:,} done {dict(stats)} added {added:,} bytes", flush=True)
        for f in pending:
            f.cancel()

    total, month = usage(db)
    left = db.execute("select count(*) from cpdb.products where img_r2 is null and coalesce(img1,img2,img3) is not null").fetchone()[0]
    have = db.execute("select count(*) from cpdb.products where img_r2 is not null").fetchone()[0]
    line = (f"thumbs run: {dict(stats)}; added {added:,} bytes (avg {added // max(1, stats['ok']):,}); total {total:,} bytes; "
            f"writes this month {month:,}; with thumbnail {have:,}; still without {left:,}; blocked hosts {sorted(blocked)}")
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(line + "\n")


if __name__ == "__main__":
    main()
