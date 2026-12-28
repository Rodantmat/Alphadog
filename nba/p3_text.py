"""Texts Rodo (end of P3) and his friend (end of the friend pick) through Google Voice.
Google Voice turns an email reply to its per-conversation address (<voice>.<contact>.<token>@txt.voice.google.com) into an SMS
sent from Rodo's Voice number. We send that email over Gmail SMTP (app password kept in nba_config.external_credentials,
key 'gmail_app_password'; sender 'gmail_user'). Reply addresses live in classification_config 'text_alerts'
({"cell_addr": "...", "friend_addr": "..."}). One text per person per day (nba_control.text_alert_log).
MODE=p3     : READY / ALERT text to Rodo's cell
MODE=friend : link text to the friend, only if the friend snapshot for the day exists
MODE=x2     : (owner 2026-12-27) after the X2 slips are published: the three ready texts, counted on nba_score.final_slips X2_ rows. No-op unless
              classification_config x2_live is {"on": true}; while it is on, the other modes send no ready text (ALERT texts still go).
Never fails the pipeline: every problem is printed and exits 0."""
import os, sys, smtplib, ssl, json, re
from email.mime.text import MIMEText
import psycopg

MODE = os.environ.get("MODE", "p3")
RUN_ID = os.environ.get("RUN_ID", "")
RESULT = os.environ.get("RESULT", "")

APP_NAME = {"pp": "PrizePicks", "ud": "Underdog", "sleeper": "Sleeper", "betr": "Betr", "fliff": "Fliff"}
APP_ORDER = ("pp", "ud", "sleeper", "betr", "fliff")
FRIEND_UNIT = 5.0           # the friend plays a flat $5 a slip
JESSI_UPX = {"pp": 10.5, "sleeper": 7.0, "fliff": 7.0}    # same ladder as the Jessi page (nba/alphadog-v2-nba-jessi.js unitFor)
PAGE_KEY = {"prizepicks": "pp", "underdog": "ud", "sleeper": "sleeper", "betr": "betr", "fliff": "fliff"}


def _p3_succeeded(c, day):
    """True only when that slate's P3 run is recorded as success (the friend / Jessi texts are gated on it)."""
    try:
        r = c.execute("SELECT status FROM nba_control.pipeline_runs WHERE pipeline='P3' AND run_key=%s ORDER BY claimed_at DESC LIMIT 1",
                      (f"{day}T00:00:00.000Z",)).fetchone()
        return bool(r and r[0] == "success")
    except Exception as e:
        print("p3 check failed:", e)
        return False


def money(v):
    r = int(round(v))
    return ("+$%d" % r) if r > 0 else ("-$%d" % -r) if r < 0 else "$0"


def unit_for(acc, upx):
    n = 1
    while upx * (n + 1) * n / 2 <= acc + 1e-9:
        n += 1
    return n


def jessi_unit(rows, day):
    """Jessi's unit on `day` (owner 2026-11-24): $1 + $1 for every 25 units won (all her apps) on the slates before it since the reset"""
    cum = sum(p for _a, d, p in rows if d < day)
    return 1.0 + float(int(max(0.0, cum) // 25))


def units_txt(v):
    r = round(v, 1)
    return ("+%g units" % r) if r > 0 else ("%g units" % r) if r < 0 else "0 units"


# ---- X2 slips (owner 2026-12-27). Same page rules as nba/main_ui/x2_pages.js (keep the two in step). ----
X2_SETS = ("UVF4", "UV2", "F2", "F3", "PP3P", "PP4F")          # S1 = fallback, only if x2_live.sets lists it
X2_BEST = ("UVF4", "UV2", "PP4F", "PP3P", "F2", "F3", "S1")
X2_APPS = {"rodo": ("prizepicks", "underdog", "sleeper", "fliff", "betr"), "jessi": ("prizepicks", "sleeper", "fliff"),
           "friend": ("prizepicks", "underdog", "sleeper", "fliff")}
X2_DROP = ("dropped", "cancelled", "removed", "pulled")


def x2_config(c):
    """x2_live, or None when off / unreadable (then everything behaves as before)."""
    try:
        r = c.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key='x2_live'").fetchone()
        v = r[0] if r else None
        v = json.loads(v) if isinstance(v, str) else v
        if isinstance(v, dict) and v.get("on") is True:
            return v
    except Exception as e:  # noqa: BLE001
        print("x2 config check failed:", type(e).__name__, e)
        try:
            c.rollback()
        except Exception:  # noqa: BLE001
            pass
    return None


def x2_since(c, cfg, today):
    """the switch-on date: x2_live.since, else the first day with an X2_ row, else today."""
    if cfg.get("since"):
        return str(cfg["since"])[:10]
    r = c.execute("SELECT min(game_date)::text FROM nba_score.final_slips WHERE cand LIKE 'X2\\_%%'", ()).fetchone()
    return str(r[0])[:10] if r and r[0] else str(today)


def x2_rows(c, cfg, who, day):
    """this person's X2_ rows up to `day`: dicts d, app, status, profit, legs (live legs), dropped."""
    sets = cfg.get("sets") or X2_SETS
    out = []
    for d, app, cand, status, profit, legs, stake in c.execute(
            "SELECT game_date::text, app, cand, status, profit::float, legs, stake::float FROM nba_score.final_slips WHERE cand LIKE 'X2\\_%%' "
            "AND game_date >= %s::date AND game_date <= %s::date ORDER BY game_date, app, cand", (x2_since(c, cfg, day), day)).fetchall():
        m = re.match(r"^X2_([A-Za-z0-9]+)_(\d+)$", cand or "")
        if not m or m.group(1) not in sets or app not in X2_APPS[who]:
            continue
        legs = json.loads(legs) if isinstance(legs, str) else (legs or [])
        legs = [l for l in legs if not any(l.get(k) for k in ("off", "dropped", "gone", "removed"))]
        out.append(dict(d=str(d)[:10], app=app, set=m.group(1), n=int(m.group(2)), status=status, profit=profit, legs=len(legs), stake=float(stake or 1),
                        dropped=str(status or "").lower() in X2_DROP))
    out.sort(key=lambda r: (r["d"], r["app"], X2_BEST.index(r["set"]) if r["set"] in X2_BEST else len(X2_BEST), r["set"], r["n"]))
    seen = {}
    for r in out:
        seen[(r["d"], r["app"])] = r["rank"] = seen.get((r["d"], r["app"]), 0) + 1
    top = 4 if who == "jessi" else 0
    kept, live = [], {}
    for r in out:
        if top and r["rank"] > top:
            continue
        if r["app"] == "underdog" and not r["dropped"]:
            live[r["d"]] = live.get(r["d"], 0) + 1
            if live[r["d"]] > 7:
                continue
        kept.append(r)
    return kept


def _money2(v):
    v = round(v, 2)
    return ("+$%.2f" % v) if v > 0 else ("-$%.2f" % -v) if v < 0 else "$0"


def _x2_block(c, cfg, who, today):
    rows = [r for r in x2_rows(c, cfg, who, today) if r["d"] < today and r["status"] == "graded" and r["profit"] is not None]
    if who == "friend":   # history stays (owner 12-22): Jon's old units up to the switch-on date, the X2_ units from then on
        cut = min(x2_since(c, cfg, today), today)
        rows += [dict(app=a, d=str(d)[:10], profit=p, stake=1.0) for a, d, p in c.execute(
            "SELECT app, game_date::text, sum(profit)::float FROM nba_friend.slips WHERE status='graded' AND game_date >= (SELECT season_start "
            "FROM nba_friend.season) AND game_date < %s::date GROUP BY app, game_date ORDER BY game_date", (cut,)).fetchall() if a in X2_APPS["friend"]]
    nb = "\n\u00a0\n"
    if not rows:
        return nb + "Accumulated: " + ("0 units" if who == "friend" else "$0")
    y = max(r["d"] for r in rows)
    # Jon has no stake (units); the owner and Jessi: dollars at the unit the publisher stored on each slip
    val = (lambda r: r["profit"]) if who == "friend" else (lambda r: r["stake"] * r["profit"])
    fmt = units_txt if who == "friend" else _money2
    lines, tot = ["Yesterday Results:"], 0.0
    for app, a in PAGE_KEY.items():
        mine = [r for r in rows if r["app"] == app and r["d"] == y]
        if mine:
            v = sum(val(r) for r in mine)
            tot += v
            lines.append(f"{APP_NAME[a]}: {fmt(v)}")
    lines.append(f"Total: {fmt(tot)}")
    acc = sum(val(r) for r in rows)
    total = units_txt(acc) if who == "friend" else (_money2(acc) if acc else "$0")
    return nb + "\n".join(lines) + nb + "Accumulated: " + total


def results_block(c, who, today):
    cfg = x2_config(c)
    if cfg:
        try:
            s = _x2_block(c, cfg, who, str(today))
        except Exception as e:  # noqa: BLE001
            print("x2 results block failed:", type(e).__name__, e)
            s = ""
    else:
        s = _rb(c, who, today)
    # layout the owner picked (format E): no blank line between the header and "Yesterday Results:", one blank line before "Accumulated"
    return s.replace(chr(10) + chr(160) + chr(10) + "Yesterday", chr(10) + "Yesterday", 1)


def _rb(c, who, today):
    """'Yesterday Results' per app + Total, then a blank line and the season's Accumulated (all apps), in real dollars.
    who: rodo | jessi | friend.  Yesterday = the latest slate before `today` that has graded results for that person. Never raises."""
    try:
        per = {}      # app -> (yesterday dollars, season dollars)
        if who == "rodo":
            rows = c.execute("SELECT game_date, app, profit FROM nba_score.live_unit_app ORDER BY app, game_date").fetchall()
            # owner 2026-11-24 11:44 PT: "Reset the accumulates on the message. Today starts from zero" - only slates from stake_unit.per_app.linear.from count
            try:
                lf = c.execute("SELECT config_json::jsonb #>> '{per_app,linear,from}' FROM nba_config.classification_config WHERE config_key='stake_unit'").fetchone()[0]
            except Exception:  # noqa: BLE001
                c.rollback(); lf = None
            if lf:
                rows = [r for r in rows if str(r[0]) >= str(lf)[:10]]
            ydays = sorted({r[0] for r in rows if str(r[0]) < today})
            if not ydays:
                return "\n\u00a0\nAccumulated: $0" if lf else ""
            y = ydays[-1]
            for app in APP_ORDER:
                mine = [r for r in rows if r[1] == app and str(r[0]) <= str(y)]
                if not mine:
                    continue
                cum = mine[-1][2]
                prev = mine[-2][2] if len(mine) > 1 else 0.0
                per[app] = (cum - prev if mine[-1][0] == y else None, cum)
        else:
            sch = "nba_jessi" if who == "jessi" else "nba_friend"
            rows = c.execute(f"SELECT app, game_date, sum(profit)::float FROM {sch}.slips WHERE status='graded' AND game_date < %s::date "
                             f"AND game_date >= (SELECT season_start FROM {sch}.season) GROUP BY app, game_date ORDER BY game_date", (today,)).fetchall()
            if not rows:
                return "\n\u00a0\nAccumulated: " + ("0 units" if who == "friend" else "$0")      # just reset (2026-11-24)
            y = max(r[1] for r in rows)
            # 2026-11-20 owner: Jon (friend) sees PP, UD, Sleeper, Fliff; Jessi sees PP, Sleeper, Fliff
            apps = ("prizepicks", "underdog", "sleeper", "fliff") if who == "friend" else ("prizepicks", "sleeper", "fliff")
            for app_name in apps:
                a = PAGE_KEY[app_name]
                mine = [r for r in rows if r[0] == app_name]
                if not mine:
                    continue
                acc = 0.0; ydol = None
                for _a, d, p in mine:
                    # 2026-11-24 owner: Jon has no stake - his text counts units; Jessi stakes like the owner (one unit, $1 +$1 every 25 units won, all apps)
                    u = 1.0 if who == "friend" else jessi_unit(rows, d)
                    acc += u * p
                    if d == y:
                        ydol = u * p
                per[a] = (ydol, acc)
        fmt = units_txt if who == "friend" else (lambda v: money(int(round(v))))
        lines = ["Yesterday Results:"]
        tot = 0.0
        for app in APP_ORDER:
            if app in per and per[app][0] is not None:
                r = per[app][0] if who == "friend" else int(round(per[app][0])); tot += r
                lines.append(f"{APP_NAME[app]}: {fmt(r)}")
        if len(lines) == 1:
            return ""
        lines.append(f"Total: {fmt(tot)}")
        acc_all = sum(v[1] for v in per.values())
        if who == "friend":
            return "\n\u00a0\n" + "\n".join(lines) + "\n\u00a0\nAccumulated: " + units_txt(acc_all)
        # blank lines are written as a line holding one non-breaking space: the Google Voice email bridge drops everything after a truly empty line (2026-11-09 test)
        return "\n\u00a0\n" + "\n".join(lines) + "\n\u00a0\nAccumulated: " + money(acc_all)
    except Exception as e:  # noqa: BLE001
        print("results block failed:", type(e).__name__, e)
        return ""


def main():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS nba_control.text_alert_log (
                       day date NOT NULL, who text NOT NULL, body text, sent_at timestamptz DEFAULT now(), PRIMARY KEY (day, who))""")
        cred = dict(c.execute("SELECT credential_key, credential_value_encrypted FROM nba_config.external_credentials "
                              "WHERE credential_key IN ('gmail_app_password','gmail_user')").fetchall())
        cfg = c.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key='text_alerts'").fetchone()
        cfg = (cfg[0] if cfg else None) or {}
        pw = cred.get("gmail_app_password")
        user = cred.get("gmail_user") or "rodolfoaamattos@gmail.com"
        if not pw:
            print("text alert: no gmail_app_password in the credential store - skipped")
            return
        x2 = x2_config(c) if MODE in ("p3", "owner", "jessi", "friend", "x2") else None
        if MODE == "x2":
            if not x2:
                print("x2 text: x2_live is off - nothing sent")
                return
            day = str(c.execute("SELECT (now() AT TIME ZONE 'America/Los_Angeles')::date").fetchone()[0])
            for w, key in (("rodo", "cell_addr"), ("jessi", "jessi_addr"), ("friend", "friend_addr")):
                try:
                    n = sum(1 for r in x2_rows(c, x2, w, day) if r["d"] == day and not r["dropped"] and r["legs"] >= 2)
                    if n:
                        _send(c, cfg, user, pw, w, cfg.get(key), "AlphaDog Slips are ready \U0001F525" + results_block(c, w, day), day)
                    elif w == "rodo":
                        # this step also runs in the morning and before P3: an ALERT only in the last 60 minutes before the first tip
                        m = c.execute("SELECT extract(epoch FROM min(game_datetime_utc) - now())/60 FROM nba_calendar.slate_games WHERE game_date=%s::date", (day,)).fetchone()[0]
                        if m is not None and 0 <= float(m) <= 60:
                            _send(c, cfg, user, pw, w, cfg.get(key), "AlphaDog ALERT: no slips published today", day)
                        else:
                            print("x2 text: no slips yet - no alert outside the last hour before the first tip")
                    else:
                        print("x2 text: no slips for", w)
                except Exception as e:  # noqa: BLE001
                    print("x2 text failed for", w, type(e).__name__, e)
            return
        if x2 and MODE in ("owner", "jessi", "friend"):
            print("text alert:", MODE, "ready text is sent after the X2 publish (MODE=x2)")
            return
        if MODE == "test":
            who, addr, body, day = "test", cfg.get("cell_addr"), "AlphaDog test: the pipeline can text you", None
        elif MODE == "p3":
            row = c.execute("SELECT run_key, status, note FROM nba_control.pipeline_runs WHERE pipeline='P3' AND github_run_id=%s "
                            "ORDER BY claimed_at DESC LIMIT 1", (RUN_ID,)).fetchone()
            if not row:
                who, addr, body, day = "rodo", cfg.get("cell_addr"), "AlphaDog ALERT: P3 status unknown", None
            else:
                day = str(row[0])[:10]
                n = 0
                for t in ("live_slips", "ud_live_slips", "sleeper_live_slips", "betr_live_slips", "fliff_live_slips"):
                    try:
                        n += c.execute("SELECT count(*) FROM nba_score.%s WHERE game_date=%%s" % t, (day,)).fetchone()[0]
                    except Exception as e:
                        print("count", t, e)
                if row[1] != "success" or RESULT not in ("success", ""):
                    body = "AlphaDog ALERT: P3 failed, slips not ready"
                elif x2:
                    print("p3 text: ready text is sent after the X2 publish (MODE=x2)")
                    return
                elif n == 0:
                    body = "AlphaDog ALERT: P3 done but no slips"
                else:
                    if os.environ.get("DEFER_READY") == "1":
                        print("p3 text: ready text deferred to the end of the friend run (Fliff mirror + pairings are written there)")
                        return
                    body = "AlphaDog Slips are ready \U0001F525" + results_block(c, "rodo", day)
                who, addr = "rodo", cfg.get("cell_addr")
        elif MODE == "owner":
            # 2026-11-08: sent AFTER the friend run, so the Fliff mirror and the pairings exist when the text lands
            day = str(c.execute("SELECT (now() AT TIME ZONE 'America/Los_Angeles')::date").fetchone()[0])
            n = 0
            for t in ("live_slips", "ud_live_slips", "sleeper_live_slips", "betr_live_slips", "fliff_live_slips"):
                try:
                    n += c.execute("SELECT count(*) FROM nba_score.%s WHERE game_date=%%s" % t, (day,)).fetchone()[0]
                except Exception as e:
                    print("count", t, e)
            if os.environ.get("RUN_RESULT") not in ("success", None, ""):
                print("owner text: friend run result", os.environ.get("RUN_RESULT"), "- ready text still sent if slips exist")
            if n == 0:
                print("owner text: no slips today - skipped")
                return
            who, addr, body = "rodo", cfg.get("cell_addr"), "AlphaDog Slips are ready \U0001F525" + results_block(c, "rodo", day)
        elif MODE == "preview":
            # TEST ONLY: all three people's texts as they would arrive, sent to the OWNER's cell only (RES_TODAY = the pretend today)
            t = os.environ.get("RES_TODAY") or str(c.execute("SELECT (now() AT TIME ZONE 'America/Los_Angeles')::date").fetchone()[0])
            if os.environ.get("VARIANTS"):
                # 2026-11-09: the first preview arrived as ONE line (everything after the first line was dropped) - try ways of keeping the lines
                full = "AlphaDog Slips are ready \U0001F525" + results_block(c, "rodo", t)
                variants = {"A single newlines only": full.replace("\n\n", "\n"),
                            "B blank line = nbsp": full.replace("\n\n", "\n\u00a0\n"),
                            "C all on one line with bullets": full.replace("\n\n", " | ").replace("\n", " | ")}
                from email.mime.multipart import MIMEMultipart
                nl = full.replace("\n\n", "\n")
                def _mk(tag, b):
                    b = "[" + tag + "] " + b
                    if tag == "D":      # CRLF + 8bit
                        m = MIMEText(b.replace("\n", "\r\n"), "plain", "utf-8")
                    elif tag == "E":    # unicode line separator
                        m = MIMEText(b.replace("\n", " "), "plain", "utf-8")
                    elif tag == "F":    # multipart: plain + html
                        m = MIMEMultipart("alternative")
                        m.attach(MIMEText(b, "plain", "utf-8"))
                        m.attach(MIMEText("<div>" + b.replace("\n", "<br>") + "</div>", "html", "utf-8"))
                    elif tag == "G":    # html only
                        m = MIMEText("<div>" + b.replace("\n", "<br>") + "</div>", "html", "utf-8")
                    else:               # H: format=flowed
                        m = MIMEText(b, "plain", "utf-8"); m.set_param("format", "flowed")
                    return m
                for tg in "DEFGH":
                    msg = _mk(tg, nl); nm = tg; b = nl
                    msg["From"] = user; msg["To"] = cfg.get("cell_addr"); msg["Subject"] = "Re: AlphaDog"
                    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as sm:
                        sm.login(user, pw); sm.sendmail(user, [cfg.get("cell_addr")], msg.as_string())
                    print("variant sent:", nm, "|", b.replace("\n", " / "))
                return
            for w in (("rodo",) if os.environ.get("OWNER_ONLY") else ("rodo", "jessi", "friend")):
                body = ("" if w == "rodo" else f"[preview of {w}'s text]\n") + "AlphaDog Slips are ready \U0001F525" + results_block(c, w, t)
                msg = MIMEText(body.replace("\n", " "), "plain", "utf-8"); msg["From"] = user; msg["To"] = cfg.get("cell_addr"); msg["Subject"] = "Re: AlphaDog"
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as sm:
                    sm.login(user, pw); sm.sendmail(user, [cfg.get("cell_addr")], msg.as_string())
                print("preview sent:", w, "|", body.replace("\n", " / "))
            return
        elif MODE == "jessi":
            day = str(c.execute("SELECT max(game_date) FROM nba_jessi.snapshot").fetchone()[0])
            ok = c.execute("SELECT count(*) FROM nba_jessi.snapshot WHERE game_date=%s AND game_date = (now() AT TIME ZONE 'America/Los_Angeles')::date", (day,)).fetchone()[0]
            if not ok:
                print("jessi text: no snapshot for today - skipped")
                return
            if not _p3_succeeded(c, day):
                print("jessi text: today's P3 has not succeeded yet - skipped (a text must never beat the pipeline)")
                return
            who, addr, body = "jessi", cfg.get("jessi_addr"), "AlphaDog Slips are ready \U0001F525" + results_block(c, "jessi", day)
        else:
            day = os.environ.get("DAY") or str(c.execute("SELECT max(game_date) FROM nba_friend.snapshot").fetchone()[0])
            ok = c.execute("SELECT count(*) FROM nba_friend.snapshot WHERE game_date=%s AND game_date = (now() AT TIME ZONE 'America/Los_Angeles')::date", (day,)).fetchone()[0]
            if not ok:
                print("friend text: no snapshot for today - skipped")
                return
            if not _p3_succeeded(c, day):
                print("friend text: today's P3 has not succeeded yet - skipped (a text must never beat the pipeline)")
                return
            who, addr, body = "friend", cfg.get("friend_addr"), "AlphaDog Slips are ready \U0001F525" + results_block(c, "friend", day)
        _send(c, cfg, user, pw, who, addr, body, day)


def _send(c, cfg, user, pw, who, addr, body, day):
    """one text per person per day; same send and log for every mode."""
    if not addr:
        print("text alert: no reply address for", who, "- skipped")
        return
    if day:
        prev = c.execute("SELECT body FROM nba_control.text_alert_log WHERE day=%s AND who=%s", (day, who)).fetchone()
        # 2026-11-24: an earlier ALERT never blocks the day's READY text (a P3 that failed and was re-run still says the slips are ready)
        if prev and not (str(prev[0] or "").startswith("AlphaDog ALERT") and body.startswith("AlphaDog Slips are ready")):
            print("text alert: already sent today to", who)
            return
    # 2026-11-09: the Google Voice email bridge flattens \n to a space; U+2028 (line separator) is the one that survives as a real line break
    msg = MIMEText(body.replace("\n", " "), "plain", "utf-8")
    msg["From"] = user
    msg["To"] = addr
    msg["Subject"] = "Re: AlphaDog"
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as s:
        s.login(user, pw)
        s.sendmail(user, [addr], msg.as_string())
    c.execute("INSERT INTO nba_control.text_alert_log (day, who, body) VALUES (COALESCE(%s::date, (now() AT TIME ZONE 'America/Los_Angeles')::date), %s, %s) "
              "ON CONFLICT (day, who) DO UPDATE SET body = EXCLUDED.body, sent_at = now()", (day, who, body))
    print("text alert sent to", who, "-", body)


if __name__ == "__main__":         # 2026-11-24: importing this module (results_block in a check) must never send a text
    try:
        main()
    except Exception as e:
        print("text alert FAILED:", type(e).__name__, e)
    sys.exit(0)
