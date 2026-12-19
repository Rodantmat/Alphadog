"""Ingest INVIMA sanitary alerts (alertas sanitarias) for food (da), cosmetics/cleaning (dc) and medicines (dm)
into cpdb.invima_alerts. Public pages, robots.txt allows /alertas-sanitarias; ~1 request/second.
Usage: python invima_alerts.py [max_pages_per_area]   (default 200; stops early when a page brings nothing new)."""
import os, re, sys, time, html, datetime
import requests, psycopg

BASE = "https://www.invima.gov.co"
UA = "Mozilla/5.0 (compatible; cpdb-research/1.0; +https://github.com/Rodantmat/colombia-product-db)"
AREAS = {"da": "Alimentos y bebidas", "dc": "Cosméticos, aseo y plaguicidas", "dm": "Medicamentos"}
MAXP = int(sys.argv[1]) if len(sys.argv) > 1 else 200
REG = re.compile(r"\b(?:RSA|RSAV|RSA[A-Z]|NSOC|NSOH|NSOA|INVIMA|PSA|RSiA|RS)[-\s]?[A-Z0-9]{0,4}[-\s]?\d{3,}[-\dA-Z]*", re.I)
LINK = re.compile(r'<h2[^>]*>\s*<a[^>]+href="(/alertas-sanitarias/[^"?#]+)"[^>]*>(.*?)</a>', re.S | re.I)
DATE = re.compile(r"(\d{2})-(\d{2})-(\d{4})\s*·\s*([^<\n]+)")
PDF = re.compile(r'href="(/alertas-sanitarias/\d+/pdf)"')

sess = requests.Session(); sess.headers["User-Agent"] = UA
last = [0.0]


def get(url):
    wait = 1.0 - (time.time() - last[0])
    if wait > 0:
        time.sleep(wait)
    last[0] = time.time()
    for _ in range(3):
        try:
            r = sess.get(url, timeout=40)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429):
                print("blocked", r.status_code, url, flush=True); return None
        except requests.RequestException as e:
            print("err", e, flush=True)
        time.sleep(5)
    return None


def text_of(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    return re.sub(r"\s+", " ", t).strip()


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    known = {r[0] for r in con.execute("select url from cpdb.invima_alerts where alert_date is not null")}
    new = 0
    for code, area in AREAS.items():
        for p in range(1, MAXP + 1):
            url = f"{BASE}/alertas-sanitarias" + (f"/page/{p}" if p > 1 else "") + f"?tipo=alerta&direccion={code}"
            page = get(url)
            if not page:
                break
            ms = list(LINK.finditer(page))
            if not ms:
                break
            items = []
            for i, m in enumerate(ms):
                seg = page[m.end(): ms[i + 1].start() if i + 1 < len(ms) else m.end() + 4000]
                items.append((m.group(1), m.group(2), DATE.search(text_of(seg))))
            fresh = 0
            for href, title, lm in items:
                full = BASE + href
                if full in known:
                    continue
                d = get(full)
                if not d:
                    continue
                body = text_of(d)
                tt = text_of(title)[:40]
                k = body.rfind(tt) if tt else -1
                if k > 0:
                    body = body[k:]  # drop site navigation before the alert content
                m = lm or DATE.search(text_of(d[:200000]))
                dt, kind = None, None
                if m:
                    try:
                        dt = datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                    except ValueError:
                        pass
                    kind = re.sub(r"\s*(PDF|Alimentos y bebidas|Medicamentos|Cosm[ée]ticos|Dispositivos).*$", "", m.group(4)).strip()[:120]
                pdf = PDF.search(d)
                regs = sorted({re.sub(r"\s+", "", x).upper() for x in REG.findall(body)})[:40]
                con.execute("""insert into cpdb.invima_alerts(url,title,alert_date,kind,area,pdf_url,registros,body)
                    values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict (url) do update set title=excluded.title,
                    alert_date=excluded.alert_date, kind=excluded.kind, registros=excluded.registros,
                    body=excluded.body, fetched_at=now()""",
                    (full, text_of(title)[:600], dt, kind, area, BASE + pdf.group(1) if pdf else None, regs, body[:20000]))
                known.add(full); fresh += 1; new += 1
            print(code, "page", p, "items", len(items), "new", fresh, flush=True)
            if fresh == 0 and p > 2:
                break
    print("done new alerts:", new, flush=True)
    # link alerts to our products through the registro sanitario printed in store listings
    con.execute("""create table if not exists cpdb.alert_matches (url text, ean text, match_type text, registro text,
        matched_at timestamptz default now(), primary key(url, ean))""")
    cur = con.execute(r"""insert into cpdb.alert_matches(url, ean, match_type, registro)
        select distinct on (al.url, reg.ean) al.url, reg.ean, 'registro', al.r from (
          select distinct l.ean, upper(regexp_replace(m[1],'\s','','g')) r
          from cpdb.listings l, regexp_matches(coalesce(l.specs::text,'')||' '||coalesce(l.description,''),
            '((?:RSA|RSAV|NSOC|NSOH|NSOA|PSA|INVIMA|RS)[A-Z]?[-\s]?[A-Z0-9]{0,4}[-\s]?\d{3,}[-\dA-Z]*)','gi') m
          where l.ean is not null) reg
        join (select url, unnest(registros) r from cpdb.invima_alerts) al on reg.r = al.r
        on conflict do nothing""")
    print("new alert-product matches:", cur.rowcount, flush=True)


if __name__ == "__main__":
    main()
