"""Shops that live as sub-addresses of one store platform (mercasur.caxtor.co, 2027-01-01). Lists the sub-addresses that public archives know
(Common Crawl index, certificate transparency log crt.sh) and gives them to cpdb.found_domains; discovery_loop.py then checks robots.txt and probes them.
No store is contacted here. Usage: python platform_hosts.py <base,base,...> [--apply]   Env: DATABASE_URL"""
import json, os, re, sys, time
import requests

UA = {"User-Agent": "ColombiaProductDB/1.0 (+https://github.com/Rodantmat/colombia-product-db)"}
SKIP = re.compile(r"^(?:www|mail|ftp|cpanel|webmail|webdisk|autodiscover|cpcalendars|cpcontacts|api|cdn|img|static|admin|dev|test|qa|staging|ns\d|smtp|pop|imap|erp|pos|app|help|blog|status|soporte|demo)\d*\.", re.I)


def clean(names, base):
    out = set()
    for n in names:
        n = n.strip().lower().lstrip("*.")
        if n.endswith("." + base) and re.fullmatch(r"[a-z0-9.-]+", n) and not SKIP.match(n):
            out.add(n[4:] if n.startswith("www.") else n)
    return out


def archive(base, n=6):
    got = set()
    for c in requests.get("https://index.commoncrawl.org/collinfo.json", timeout=60, headers=UA).json()[:n]:
        for _ in range(3):
            r = requests.get(c["cdx-api"], params={"url": "*." + base, "output": "json", "fl": "url", "limit": 15000}, timeout=180, headers=UA)
            if r.status_code in (200, 404):
                break
            time.sleep(20)
        if r.status_code == 200:
            got |= {re.sub(r"^https?://|[:/?].*$", "", json.loads(l)["url"]) for l in r.text.splitlines() if l.startswith("{")}
        print("ARCH", base, c["id"], r.status_code, len(got), flush=True); time.sleep(3)
    return got


def certs(base):
    for _ in range(3):
        r = requests.get("https://crt.sh/", params={"q": "%." + base, "output": "json"}, timeout=120, headers=UA)
        if r.status_code == 200:
            return {n for x in r.json() for n in x.get("name_value", "").split("\n")}
        time.sleep(30)
    print("CERT", base, r.status_code); return set()


def main():
    import psycopg
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    known = {d for (d,) in con.execute("SELECT domain FROM cpdb.domain_registry").fetchall()}
    for base in sys.argv[1].split(","):
        names = set()
        for f in (archive, certs):
            try:
                names |= f(base)
            except Exception as e:
                print("ERR", base, f.__name__, type(e).__name__, str(e)[:100], flush=True)
        hosts = clean(names, base); new = sorted(hosts - known)
        print("PLAT", base, "hosts", len(hosts), "new", len(new), new[:80], flush=True)
        if "--apply" in sys.argv:
            for d in new:
                con.execute("INSERT INTO cpdb.found_domains (domain, hits, first_seen) VALUES (%s, 5, now()) ON CONFLICT DO NOTHING", (d,))


if __name__ == "__main__":
    main()
