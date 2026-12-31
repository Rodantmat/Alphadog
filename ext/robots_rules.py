"""One reading of robots.txt for every crawler: a page is open to us only when the rules allow our own bot AND the names Claude's crawlers use.
(2026-12-29: page_crawl asked only for our own name and crawled a shop that refuses ClaudeBot and anthropic-ai.)
Script mode re-checks the shops on the crawl list: python robots_rules.py [--apply]   Env: DATABASE_URL"""
import re, sys, urllib.robotparser

UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
NAMES = ("ClaudeBot", "anthropic-ai", "Claude-Web", "Claude-User", "Claude-SearchBot")


def parse(text):
    """Python's parser forgets the bot names when a blank line follows them, so blank lines and comments go first."""
    rp = urllib.robotparser.RobotFileParser()
    if is_challenge(text):        # a bot check in place of robots.txt is a refusal, not an empty file
        text = "User-agent: *\nDisallow: /"
    rp.parse([x for x in (re.sub(r"#.*", "", ln).strip() for ln in (text or "").lstrip("\ufeff").splitlines()) if x])
    return rp


def allowed(rp, url, ua=UA):
    return all(rp.can_fetch(a, url) for a in (ua, *NAMES))


CHALLENGE = re.compile(r"<title>\s*(?:one moment, please|just a moment|attention required|checking your browser|verifying (?:that )?you are|un momento)|cf-challenge|cf-chl|_incapsula_resource|captcha-delivery|px-captcha|sgcaptcha", re.I)


def is_challenge(text):
    """A bot check that answers 200 OK (2026-12-31, jotajotafoods.com 'One moment, please...'): it is a refusal like a 403, the site is left alone."""
    return bool(CHALLENGE.search((text or "")[:6000]))


def main():
    from concurrent.futures import ThreadPoolExecutor
    import requests
    from db_retry import Conn
    con = Conn(); doms = [d for (d,) in con.execute("SELECT domain FROM cpdb.domain_registry WHERE status='crawl' ORDER BY 1").fetchall()]

    def one(d):
        base = d if d.startswith("http") else "https://" + d
        try:
            r = requests.get(base + "/robots.txt", headers={"User-Agent": UA}, timeout=15)
        except requests.RequestException:
            return d, "no answer"
        if r.status_code != 200 or "<html" in r.text[:500].lower():
            return d, "no rules"
        rp = parse(r.text)
        return d, "open" if allowed(rp, base + "/") and allowed(rp, base + "/products/x") else "refused"
    with ThreadPoolExecutor(24) as ex:
        res = list(ex.map(one, doms))
    n = {}
    for d, s in res:
        n[s] = n.get(s, 0) + 1
        if s == "refused":
            print("ROBOTS refused", d, flush=True)
            if "--apply" in sys.argv:
                con.execute("UPDATE cpdb.domain_registry SET status='blocked', note='robots.txt refuses us or Claude crawlers (robots_rules)' WHERE domain=%s", (d,))
    print("ROBOTS total", len(res), n, "applied" if "--apply" in sys.argv else "dry run", flush=True)


if __name__ == "__main__":
    main()
