"""Save every product picture that is not yet in our storage to R2 (bucket cpdb-photos, key p/<ab>/<sha1(link)>),
so a new picture does not wait for its first view. Lists the bucket, compares with cpdb.products img1-3, copies the rest
(800 px JPEG, the size already stored). Sites that refused or blocked us are never asked; a host that answers 401/403/429
is left alone for the rest of the run; robots.txt is respected; redirects are checked the same way.
Usage: python photo_copy.py [--dry] [max=20000]     Env: DATABASE_URL, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID (never printed)."""
import collections, concurrent.futures as cf, hashlib, io, ipaddress, os, socket, sys, threading, time, urllib.robotparser
from urllib.parse import urljoin, urlsplit

import requests
from PIL import Image, ImageOps

BUCKET = "cpdb-photos"
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
MAX_SRC, SIDE, PUT_GAP, LIST_GAP = 8_000_000, 800, 0.4, 0.3   # Cloudflare API allows 1200 calls / 5 min, shared with deploys
REFUSED, stopped, robots = set(), set(), {}
lock = threading.Lock()
slots = collections.defaultdict(lambda: threading.Semaphore(2))


def site(h):
    return (h or "").strip().lower().split("@")[-1].split(":")[0].rstrip(".").removeprefix("www.")


def is_refused(h):
    h = site(h)
    return any(h == b or h.endswith("." + b) for b in REFUSED)


def key(link):
    h = hashlib.sha1(link.encode("utf-8")).hexdigest()
    return f"p/{h[:2]}/{h}"


def public_host(url):
    p = urlsplit(url)
    try:
        return p.scheme in ("http", "https") and all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname, None))
    except (OSError, ValueError, TypeError):
        return False


def allowed(url, sess):
    p = urlsplit(url); base = f"{p.scheme}://{p.netloc}"
    if base not in robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = sess.get(base + "/robots.txt", timeout=15, headers={"User-Agent": UA}, allow_redirects=False)
            if r.status_code == 429:
                stopped.add(site(p.netloc))
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])   # image servers often answer 403/404: no rules file
        except requests.RequestException:
            rp.parse([])
        robots[base] = rp
    return robots[base].can_fetch(UA, url)


def download(link, sess):
    """-> (bytes | None, reason)"""
    url = "https:" + link if link.startswith("//") else link
    for _ in range(4):
        host = site(urlsplit(url).netloc)
        if is_refused(host):
            return None, "refused"
        if host in stopped:
            return None, "stopped"
        if not public_host(url):
            return None, "badurl"
        with lock:
            slot = slots[host]
        with slot:
            if not allowed(url, sess):
                return None, "robots"
            try:
                with sess.get(url, headers={"User-Agent": UA, "Accept": "image/webp,image/jpeg,image/png,image/*;q=0.8"},
                              timeout=20, stream=True, allow_redirects=False) as r:
                    if r.status_code in (401, 403, 429):
                        stopped.add(host)
                        print(f"site said no, left alone: {host} ({r.status_code})", flush=True)
                        return None, "stopped"
                    if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                        url = urljoin(url, r.headers["location"]); continue
                    if r.status_code != 200:
                        return None, f"http{r.status_code}"
                    buf = bytearray(); t0 = time.time()
                    for chunk in r.iter_content(65536):
                        buf += chunk
                        if len(buf) > MAX_SRC or time.time() - t0 > 40:
                            return None, "toobig"
                    return bytes(buf), "ok"
            except requests.RequestException:
                return None, "neterr"
    return None, "redirects"


def shrink(raw):
    """-> JPEG bytes no larger than SIDE px, or None if this is not a usable picture."""
    try:
        im = Image.open(io.BytesIO(raw))
        if min(im.size) < 60:
            return None
        if im.format == "JPEG" and max(im.size) <= SIDE and len(raw) <= 200_000:
            return raw
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA"); bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.getchannel("A")); im = bg
        im = im.convert("RGB"); im.thumbnail((SIDE, SIDE), Image.LANCZOS)
        out = io.BytesIO(); im.save(out, "JPEG", quality=80, optimize=True)
        return out.getvalue()
    except Exception:
        return None


def api(method, path, **kw):
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/r2/buckets/{BUCKET}/objects{path}"
    headers = {"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}", **kw.pop("headers", {})}
    for i in range(5):
        try:
            r = requests.request(method, url, headers=headers, timeout=60, **kw)
        except requests.RequestException:
            time.sleep(5); continue
        if r.status_code in (401, 403):
            sys.exit(f"STOP: the repo's CLOUDFLARE_API_TOKEN cannot {method} R2 objects (HTTP {r.status_code}).")
        if r.status_code == 200:
            return r.json()
        time.sleep(min(330, int(r.headers.get("retry-after") or 0) or 10 * (i + 1)))
    return None


def stored_hashes():
    have, cursor, pages = set(), None, 0
    while True:
        j = api("GET", "", params={"prefix": "p/", "per_page": 1000, **({"cursor": cursor} if cursor else {})})
        if not j or not j.get("success"):
            sys.exit("STOP: could not list the bucket; nothing copied (better than copying everything again)")
        for o in j.get("result") or []:
            have.add(bytes.fromhex(o["key"].rsplit("/", 1)[-1]))
        pages += 1
        if pages % 200 == 0:
            print(f"listed {len(have):,}", flush=True)
        info = j.get("result_info") or {}
        cursor = info.get("cursor")
        if not cursor or str(info.get("is_truncated", "")).lower() != "true":
            return have
        time.sleep(LIST_GAP)


def main():
    import psycopg
    args = [a for a in sys.argv[1:] if a != "--dry"]; dry = "--dry" in sys.argv
    limit = int(args[0]) if args else 20000
    db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt"), encoding="utf-8") as f:
        REFUSED.update(site(x) for x in f if x.strip() and not x.startswith("#"))
    REFUSED.update(site(r[0]) for r in db.execute("select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status='blocked'").fetchall())
    REFUSED.discard("")
    db.execute("create table if not exists cpdb.photo_fail (h text primary key, why text, at timestamptz default now())")
    skip = {bytes.fromhex(r[0]) for r in db.execute("select h from cpdb.photo_fail where why not in ('neterr','stopped','putfail') or at > now() - interval '7 days'").fetchall()}
    have = stored_hashes()
    todo, seen, counts = [], set(), collections.Counter()
    for (link,) in db.execute("select u from cpdb.products p, unnest(array[img1,img2,img3]) with ordinality as t(u,n) where coalesce(u,'')<>'' order by n, (p.ingredients is null), p.n_sources desc nulls last").fetchall():
        d = hashlib.sha1(link.encode("utf-8")).digest()
        if d in seen:
            continue
        seen.add(d)
        if d in have:
            counts["stored"] += 1
        elif d in skip:
            counts["failed_before"] += 1
        elif not link.startswith(("http", "//")):
            counts["not_a_web_link"] += 1
        elif is_refused(urlsplit(link).netloc):
            counts["refused_site"] += 1
        else:
            counts["missing"] += 1; todo.append(link)
    print(f"objects in storage {len(have):,}; product links {len(seen):,}; {dict(counts)}", flush=True)
    if dry:
        return
    local = threading.local()

    def one(link):
        if not hasattr(local, "s"):
            local.s = requests.Session()
        raw, why = download(link, local.s)
        data = shrink(raw) if raw is not None else None
        if raw is not None and data is None:
            why = "badimage"
        return link, data, why

    deadline = time.time() + 60 * int(os.environ.get("MAX_MINUTES", "300"))
    stats, batch, next_put = collections.Counter(), todo[:limit], 0.0
    with cf.ThreadPoolExecutor(8) as pool:
        for i in range(0, len(batch), 200):
            if time.time() > deadline:
                break
            for link, data, why in pool.map(one, batch[i:i + 200]):
                if data:
                    time.sleep(max(0.0, next_put - time.time())); next_put = time.time() + PUT_GAP
                    j = api("PUT", "/" + key(link), data=data, headers={"Content-Type": "image/jpeg"})
                    why = "ok" if j and j.get("success") else "putfail"
                stats[why] += 1
                if why not in ("ok", "refused"):
                    db.execute("insert into cpdb.photo_fail (h, why) values (%s,%s) on conflict (h) do update set why=excluded.why, at=now()",
                               (key(link).rsplit("/", 1)[-1], why))
            print(f"{sum(stats.values()):,}/{len(batch):,} {dict(stats)}", flush=True)
    print(f"DONE copied {stats['ok']:,}; {dict(stats)}; left {len(todo) - stats['ok']:,}", flush=True)


if __name__ == "__main__":
    main()
