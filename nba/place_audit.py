"""PLACEMENT PAGE AUDIT (owner 2026-12-06 14:34 PT: "do a deep scrutiny and be sure the directions, as well as all legs specifics, are running properly").

Renders the real placement pages (live and test) in a headless browser - the SAME client code the owner taps - and, for every slip the screen shows,
reads the legs it will place and the exact deep link / Filler job it would send. Then checks each leg against the app's OWN live board:
  PrizePicks: every projection in the link -> partner board: player, stat, line, standard/goblin/demon; link side == screen side; link line == screen line
  Sleeper:    every line_id in the link -> lines/available: player (subject), stat (wager_type), Over/Under (outcome), line value == screen leg
  Underdog / Betr / Fliff: the Filler job body (player, stat, line, side, stake, mode) == the screen leg, and the leg is confirmed on its app's board
Read only: nothing is sent, saved or posted (no /job, no /save). Prints one line per leg and a summary.
"""
import json, os, re, sys, unicodedata, urllib.parse
import psycopg
import requests
from playwright.sync_api import sync_playwright

HOST = "https://rodoslips.rodolfoaamattos.workers.dev"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s)
    return re.sub(r"[^a-z]", "", s)

# canonical prop -> what each app calls it
PP_STAT = {"points": ["points"], "rebounds": ["rebounds"], "assists": ["assists"], "threes_made": ["3-pt made", "3-pt made "],
           "pra": ["pts+rebs+asts"], "pts_reb": ["pts+rebs"], "pts_ast": ["pts+asts"], "reb_ast": ["rebs+asts"], "blocks": ["blocked shots", "blocks"],
           "steals": ["steals"], "stocks": ["blks+stls"], "turnovers": ["turnovers"], "fantasy": ["fantasy score"]}
SL_WAGER = {"points": ["points"], "rebounds": ["rebounds"], "assists": ["assists"], "threes_made": ["threes_made"], "blocks": ["blocks"], "steals": ["steals"],
            "turnovers": ["turnovers"], "stocks": ["blocks_steals", "blocks_and_steals"], "pra": ["points_rebounds_assists", "points_and_rebounds_and_assists"],
            "pts_reb": ["points_rebounds", "points_and_rebounds"], "pts_ast": ["points_assists", "points_and_assists"], "reb_ast": ["rebounds_assists", "rebounds_and_assists"]}

PROBLEMS = []
def bad(kind, app, slip, msg):
    PROBLEMS.append(f"[{kind}] {app} | {slip} | {msg}")
    print(f"   !! {msg}", flush=True)

def proxies():
    p = os.environ.get("PROXY_URL") or ""
    return {"http": p, "https": p} if p else None

def pp_board():
    url = "https://partner-api.prizepicks.com/projections?league_id=7&per_page=1000&single_stat=true"
    h = {"user-agent": UA, "accept": "application/json", "referer": "https://app.prizepicks.com/", "origin": "https://app.prizepicks.com"}
    for px in (None, proxies()):
        try:
            r = requests.get(url, headers=h, proxies=px, timeout=40)
            if r.status_code == 200:
                j = r.json(); break
        except Exception as e:
            print("pp board:", e)
    else:
        return None
    pl = {x["id"]: x["attributes"] for x in j.get("included", []) if x.get("type") == "new_player"}
    out = {}
    for p in j.get("data", []):
        a = p["attributes"]; pid = ((p.get("relationships") or {}).get("new_player") or {}).get("data", {}).get("id")
        out[str(p["id"])] = {"player": (pl.get(pid) or {}).get("name") or (pl.get(pid) or {}).get("display_name"), "stat": str(a.get("stat_type") or ""),
                             "line": float(a.get("line_score")), "odds": a.get("odds_type"), "status": a.get("status")}
    return out

def sl_board():
    h = {"user-agent": UA, "accept": "application/json", "referer": "https://sleeper.com/"}
    r = requests.get("https://api.sleeper.app/lines/available?dynamic=true&include_preseason=true&enable_one_sided_lines=true", headers=h, timeout=60)
    r.raise_for_status()
    pl = requests.get("https://api.sleeper.app/v1/players/nba", headers=h, timeout=60).json()
    names = {str(k): f"{v.get('first_name','')} {v.get('last_name','')}".strip() for k, v in pl.items()}
    ids = {}
    for ln in r.json():
        for o in ln.get("options") or []:
            if o.get("line_id") is None:
                continue
            lv = o.get("outcome_value", o.get("line", ln.get("line")))
            ids[str(o["line_id"])] = {"player": names.get(str(ln.get("subject_id")), "?" + str(ln.get("subject_id"))), "wager": ln.get("wager_type"),
                                     "side": str(o.get("outcome") or "").lower(), "line": float(lv) if lv is not None else None,
                                     "m": o.get("payout_multiplier"), "status": o.get("status") or ln.get("status")}
    return ids

GRAB = r"""() => {
  const out = [];
  const sdx = l => { const v = String(l.selected_side || '').toLowerCase(); return v.startsWith('u') || v.startsWith('l') ? 'u' : 'o'; };
  SL.forEach((s, i) => {
    if (!shown(i)) return;
    const L = kept(i); const now = Date.now();
    const placed = L.filter(l => !(LIVE && legStarted(l, now)));
    let link = null, fill = null;
    try { link = linkOf(s, L); } catch (e) { link = 'ERR ' + e.message; }
    try { fill = fillOf(s, L); } catch (e) { fill = 'ERR ' + e.message; }
    out.push({ i, app: s.source_key, title: (LABEL[s.source_key] || s.source_key) + ' ' + placed.length + '-pick ' + modeLabel(s), mode: s.entry_mode, stake: stakeOf(s),
      checked: !DESEL.has(i), link, fill,
      legs: placed.map(l => ({ p: l.player_name, prop: l.canonical_prop_key, side: sdx(l), raw_side: l.selected_side, line: Number(l.line_value),
        link_line: l.link && l.link.line != null ? Number(l.link.line) : null, link_side: l.link && l.link.side || null, ids: l.link && l.link.ids || null,
        live: l.live_now || null, sub: isSub(i, l), team: l.team_abbr })) });
  });
  return out;
}"""

def audit(kind, url, ppb, slb):
    print(f"\n================ {kind.upper()} PAGE ================", flush=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(user_agent=UA, viewport={"width": 430, "height": 900})
        pg.route("**/job*", lambda r: r.abort())    # never send a fill job
        pg.route("**/save*", lambda r: r.abort())   # never save
        pg.goto(url, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_function("() => typeof D !== 'undefined' && D !== null", timeout=180000)
        slips = pg.evaluate(GRAB)
        b.close()
    print(f"{len(slips)} slips on screen", flush=True)
    n_legs = 0
    for s in slips:
        app, title = s["app"], s["title"]
        print(f"\n-- {title}  (stake ${s['stake']}, mode {s['mode']}, {'checked' if s['checked'] else 'UNCHECKED'})", flush=True)
        legs = s["legs"]; n_legs += len(legs)
        for l in legs:
            print(f"   {('SUB ' if l['sub'] else '')}{l['p']} | {l['prop']} | {'Under' if l['side']=='u' else 'Over'} {l['line']} | live={l['live']} | raw_side={l['raw_side']}", flush=True)
            if l["link_line"] is not None and abs(l["link_line"] - l["line"]) > 1e-9:
                bad(kind, app, title, f"{l['p']}: screen line {l['line']} but link line {l['link_line']}")
            if l["link_side"] and l["link_side"] in ("o", "u") and l["link_side"] != l["side"]:
                bad(kind, app, title, f"{l['p']}: screen side {l['side']} but stored link side {l['link_side']}")
            if l["live"] not in ("ok", "adjusted"):
                bad(kind, app, title, f"{l['p']}: not confirmed on {app} board (live={l['live']})")
        if len(legs) < 2:
            bad(kind, app, title, "fewer than 2 legs would be placed")
        if len({norm(l["p"]) for l in legs}) != len(legs):
            bad(kind, app, title, "same player twice in one slip")
        link, fill = s["link"], s["fill"]
        if app == "prizepicks":
            if not isinstance(link, str) or not link.startswith("http"):
                bad(kind, app, title, f"no deep link ({link})"); continue
            q = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("projections", [""])[0]
            parts = [x for x in q.split(",") if x]
            if len(parts) != len(legs):
                bad(kind, app, title, f"link has {len(parts)} picks, screen has {len(legs)}")
            for part, l in zip(parts, legs):
                pid, sd, ln = part.split("-", 2)
                if sd != l["side"]:
                    bad(kind, app, title, f"{l['p']}: LINK SIDE {sd} vs screen {l['side']}")
                if abs(float(ln) - l["line"]) > 1e-9:
                    bad(kind, app, title, f"{l['p']}: link line {ln} vs screen {l['line']}")
                if ppb is not None:
                    r = ppb.get(pid)
                    if not r:
                        bad(kind, app, title, f"{l['p']}: projection {pid} not on the PrizePicks board now")
                    else:
                        if norm(r["player"]) != norm(l["p"]):
                            bad(kind, app, title, f"{l['p']}: projection {pid} is {r['player']}")
                        if r["stat"].strip().lower() not in PP_STAT.get(l["prop"], [l["prop"]]):
                            bad(kind, app, title, f"{l['p']}: projection {pid} stat '{r['stat']}' vs {l['prop']}")
                        if abs(r["line"] - l["line"]) > 1e-9:
                            bad(kind, app, title, f"{l['p']}: board line {r['line']} vs screen {l['line']}")
                        if r["odds"] != "standard" and sd == "u":
                            bad(kind, app, title, f"{l['p']}: Less on a {r['odds']} projection (PP only allows More)")
                        print(f"     PP ok-check {pid}: {r['player']} {r['stat']} {r['line']} {r['odds']} side={sd}", flush=True)
        elif app == "sleeper":
            if not isinstance(link, str) or not link.startswith("http"):
                bad(kind, app, title, f"no deep link ({link})"); continue
            q = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("deep_link_sub1", [""])[0]
            lids = [x for x in q.split(",") if x]
            if len(lids) != len(legs):
                bad(kind, app, title, f"link has {len(lids)} picks, screen has {len(legs)}")
            for lid, l in zip(lids, legs):
                r = slb.get(lid)
                if not r:
                    bad(kind, app, title, f"{l['p']}: line_id {lid} not on the Sleeper board now"); continue
                want = "under" if l["side"] == "u" else "over"
                ok = True
                if r["side"] != want:
                    bad(kind, app, title, f"{l['p']}: DEEP LINK IS {r['side'].upper()} but screen says {want.upper()} (line_id {lid})"); ok = False
                if norm(r["player"]) != norm(l["p"]):
                    bad(kind, app, title, f"{l['p']}: line_id {lid} is {r['player']}"); ok = False
                if r["wager"] not in SL_WAGER.get(l["prop"], [l["prop"]]):
                    bad(kind, app, title, f"{l['p']}: line_id {lid} stat {r['wager']} vs {l['prop']}"); ok = False
                if r["line"] is None or abs(r["line"] - l["line"]) > 1e-9:
                    bad(kind, app, title, f"{l['p']}: line_id {lid} line {r['line']} vs screen {l['line']}"); ok = False
                print(f"     SL {'ok' if ok else 'XX'} {lid}: {r['player']} {r['wager']} {r['side']} {r['line']} x{r['m']}", flush=True)
        else:
            if link != "job" or not isinstance(fill, dict):
                bad(kind, app, title, f"expected a Filler job, got link={link} fill={str(fill)[:60]}"); continue
            fl = fill.get("legs") or []
            if len(fl) != len(legs):
                bad(kind, app, title, f"Filler job has {len(fl)} legs, screen has {len(legs)}")
            for f, l in zip(fl, legs):
                if f.get("d") != l["side"]:
                    bad(kind, app, title, f"{l['p']}: FILLER SIDE {f.get('d')} vs screen {l['side']}")
                if norm(f.get("p")) != norm(l["p"]) or f.get("pr") != l["prop"] or abs(float(f.get("l")) - l["line"]) > 1e-9:
                    bad(kind, app, title, f"{l['p']}: Filler leg {f} differs from screen")
            if float(fill.get("amt") or 0) != float(s["stake"] or 0):
                bad(kind, app, title, f"Filler stake {fill.get('amt')} vs box {s['stake']}")
            if (fill.get("mode") or None) != (s["mode"] or None):
                bad(kind, app, title, f"Filler mode {fill.get('mode')} vs slip {s['mode']}")
            print(f"     FILL {app}: amt={fill.get('amt')} mode={fill.get('mode')} legs=" + "; ".join(f"{x['p']} {x['pr']} {x['d']}{x['l']}" for x in fl), flush=True)
    return len(slips), n_legs

def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        tok = c.execute("SELECT v FROM nba_place.config WHERE k='token'").fetchone()[0]
    print("::add-mask::" + tok, flush=True)
    ppb = pp_board(); print("PrizePicks board:", "unavailable" if ppb is None else f"{len(ppb)} projections", flush=True)
    slb = sl_board(); print("Sleeper board:", len(slb), "line ids", flush=True)
    tot = {}
    for kind, url in (("live", f"{HOST}/{tok}"), ("test", f"{HOST}/{tok}/test")):
        try:
            tot[kind] = audit(kind, url, ppb, slb)
        except Exception as e:
            bad(kind, "-", "-", f"page audit failed: {e}")
    print("\n================ SUMMARY ================")
    for k, (ns, nl) in tot.items():
        print(f"{k}: {ns} slips, {nl} legs checked")
    print(f"{len(PROBLEMS)} problem(s)")
    for p in PROBLEMS:
        print(" - " + p)

if __name__ == "__main__":
    main()
