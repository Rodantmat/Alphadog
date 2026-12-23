// ALPHADOG NBA PLACEMENT PAGE (owner 2026-12-05 20:18 PT, reworked 21:37 PT): a clean copy of the owner's own Slips screen for placing slips fast.
// The slips, the shared leg bank (backup pool) and the payout tables come from the production main UI's own Slips-screen route
// (/api/slips/high-hit, through a service binding), so every open re-checks every leg on each app's board exactly like his screen.
// The page applies the main screen's leg logic: a leg that is gone (game started, off the board, line moved, now a goblin / demon, or scratched
// by hand) is SUBBED from the strategy's next ranked legs then the shared bank, or the slip SHRINKS or is DROPPED, per strategy (LEG_GONE_RULE).
// All slips on one screen, one collapsible section per app; the slip title is the deep link (auto-fill); stake, multiplier, prospected ROI
// and the Flex partial-hit multipliers are shown; a Save button at the end saves the checked slips through the main UI's own save route
// (/api/slips/save - the same body the main screen sends). /test is a temporary page with test slips from tomorrow's boards
// (nba_place.test_payload, built by nba/place_test_build.py); its Save writes to nba_place.test_saved only, never to production.
// DEPLOY NOTE: the deploy script redeploys a worker when THIS file changes - bump VERSION with any change.
import { withPg, q } from "./main_ui/common.js";
import * as PRICING from "./main_ui/pricing.js";
import { overlayLive } from "./main_ui/livecheck.js";
import { oldSlipsOn } from "./main_ui/old_slips.js";
import LOGO_B64 from "./main_ui/client/logo.png.b64.txt";

const VERSION = "alphadog-v2-nba-place-v2.3.0";   // v2.3.0 (2026-12-22): old strategies off; final slips never substituted. prior: v2.2.0: stake box per app; Filler 2.1 sets the stake and Flex / Max. v2.1.1: Betr whole lines (5.0). v2.1.0: Betr / Underdog / Fliff filled in the OPEN app tab (job queue + Filler 2: clears first, Underdog opens More picks). v2.0.2: dropped slips hidden like the main screen, leg-check list collapsed. v2.0.1: app checkbox (all slips of an app). v2.0.0: main-screen layout and leg logic, Save. v1.0.3: Underdog filler opens each player from search
// wrangler (esbuild keep-names) puts __name(...) calls inside the bodies: the browser needs a no-op __name first (same as main_ui/assets.js)
const PRICING_JS = "var __name = typeof __name === 'function' ? __name : function (f) { return f; };\n" + Object.values(PRICING).filter(f => typeof f === "function").map(f => f.toString()).join("\n");
if (!/function nbaPayout\(/.test(PRICING_JS) || !/function nbaEv\(/.test(PRICING_JS)) throw new Error("pricing.js did not serialize");

const notFound = () => new Response("Not found", { status: 404, headers: { "content-type": "text/plain" } });
const json = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
async function tokenOk(sql, token) {
  if (!token) return false;
  const r = await q(sql, "SELECT v FROM nba_place.config WHERE k = 'token'", [], 6000);
  return !!(r[0] && String(r[0].v) === String(token));
}

// the main UI's Slips-screen answer (same build, same live leg check on every call, same cache)
async function mainSlips(env) {
  if (!env.MAINUI) throw new Error("main UI binding missing");
  const r = await env.MAINUI.fetch("https://main-ui/api/slips/high-hit", { method: "POST", headers: { "content-type": "application/json" }, body: "{}" });
  if (!r.ok) throw new Error("main UI HTTP " + r.status);
  const j = await r.json();
  if (!j || j.ok === false) throw new Error((j && j.error) || "main UI answered no slips");
  return j;
}
async function liveData(env) {
  const j = await mainSlips(env);
  const slate = j.slate || {};
  // only the slips the main screen says to PLAY (a stake) and not graded yet - the screen is the guide, nothing else appears
  const slips = (j.generated_slips || []).filter(s => s.play_usd != null && !s.result);
  return { ok: true, version: VERSION, kind: "live", live: String(j.source || "") === "live" && slate.mode !== "replay", slate: slate.date || null,
    checked_at: new Date().toISOString(), slips, pool: j.backup_pool || [], pricing: j.pricing || null, max_per_game: j.max_per_game || null, pp_live: j.pp_live || null,
    note: slips.length ? null : "No slips to play right now" + (slate.date ? " (slate " + slate.date + ")" : "") + "." };
}
async function testData(env, sql) {
  const r = await q(sql, "SELECT payload, to_char(built_at AT TIME ZONE 'America/Los_Angeles', 'Mon DD FMHH12:MI AM') t, slate_date::text d FROM nba_place.test_payload ORDER BY id DESC LIMIT 1", [], 8000);
  const p = r.length ? (typeof r[0].payload === "string" ? JSON.parse(r[0].payload) : r[0].payload) : {};
  let pricing = null, mpg = null;
  try { const j = await mainSlips(env); pricing = j.pricing || null; mpg = j.max_per_game || null; } catch (_e) { /* priced as unknown */ }
  // the SAME live leg check the main screen runs (main_ui/livecheck.js: every app's own board, Fliff included) on the test slips and their bank
  const out = { ok: true, source: "live", generated_slips: (await oldSlipsOn(sql)) ? (p.slips || []) : [], backup_pool: p.pool || [] };
  try { if (out.generated_slips.length) await overlayLive(sql, out, null); } catch (e) { out.pp_live = { error: String(e && e.message || e).slice(0, 120) }; }
  return { ok: true, version: VERSION, kind: "test", live: true, slate: r.length ? r[0].d : null, built: r.length ? r[0].t : null, checked_at: new Date().toISOString(),
    slips: out.generated_slips, pool: out.backup_pool, pricing, max_per_game: mpg || p.max_per_game || null, pp_live: out.pp_live || null,
    note: r.length ? (p.note || null) : "No test slips built yet.", board_notes: p.board_notes || null };
}
// FILL JOBS (owner 2026-12-05 22:27 PT: "it needs to use an already open tab"): the page queues the slip for an app; the AlphaDog Filler in his open app
// tab takes the newest one while he looks at that tab (it asks every 2 s only while the tab is visible). Only the newest job per app counts; jobs expire after 15 min.
async function jobRoute(env, request, url) {
  return withPg(env, async sql => {
    if (request.method === "POST") {
      const b = await request.json().catch(() => null);
      const app = String(b && b.app || "");
      if (!["betr", "underdog", "fliff"].includes(app) || !b.fill || !Array.isArray(b.fill.legs)) return { ok: false, error: "bad job" };
      await q(sql, "UPDATE nba_place.jobs SET taken_at = now() WHERE app = $1 AND taken_at IS NULL", [app], 6000);
      const r = await q(sql, "INSERT INTO nba_place.jobs (app, kind, fill) VALUES ($1, $2, $3::text::jsonb) RETURNING id", [app, String(b.fill.k || ""), JSON.stringify(b.fill)], 6000);
      return { ok: true, id: Number(r[0].id) };
    }
    const app = String(url.searchParams.get("app") || "");
    const r = await q(sql, "UPDATE nba_place.jobs SET taken_at = now() WHERE id = (SELECT id FROM nba_place.jobs WHERE app = $1 AND taken_at IS NULL AND created_at > now() - interval '15 minutes' ORDER BY id DESC LIMIT 1) RETURNING fill", [app], 6000);
    return { ok: true, job: r.length ? (typeof r[0].fill === "string" ? JSON.parse(r[0].fill) : r[0].fill) : null };
  });
}
// SAVE: live -> the main UI's own save route (the exact body his Slips screen sends); test -> this page's own table only
async function saveSlips(env, test, body) {
  const slips = Array.isArray(body && body.slips) ? body.slips.slice(0, 50) : [];
  if (!slips.length) return { ok: false, error: "no slips" };
  if (!test) {
    const r = await env.MAINUI.fetch("https://main-ui/api/slips/save", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ slips, selected_leg_count: slips.reduce((a, s) => a + (s.legs || []).length, 0), saved_by: "nba_main_ui" }) });
    const j = await r.json().catch(() => ({ ok: false, error: "main UI HTTP " + r.status }));
    return j;
  }
  return withPg(env, async sql => {
    const ids = [];
    for (const s of slips) {
      const x = await q(sql, "INSERT INTO nba_place.test_saved (source_key, entry_mode, slip_size, structure_label, strategy, estimated_multiplier, real_multiplier, real_multiplier_flex_tiers, legs_json) VALUES ($1,$2,$3,$4,$5,$6,$7,$8::text::jsonb,$9::text::jsonb) RETURNING id",
        [s.source_key || null, s.entry_mode || null, (s.legs || []).length, s.structure_label || null, s.strategy || null, s.estimated_multiplier == null ? null : Number(s.estimated_multiplier),
         s.real_multiplier == null ? null : Number(s.real_multiplier), s.real_multiplier_flex_tiers ? JSON.stringify(s.real_multiplier_flex_tiers) : null, JSON.stringify(s.legs || [])], 8000);
      if (x[0]) ids.push(Number(x[0].id));
    }
    return { ok: true, test: true, saved_count: ids.length, saved_slips: ids.map(id => ({ slip_id: id })) };
  });
}

const HEAD = `<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><link rel="icon" type="image/png" href="/icon.png"><link rel="apple-touch-icon" href="/icon.png"><meta name="theme-color" content="#0e1116"><meta name="mobile-web-app-capable" content="yes">`;
const CSS = `:root{--bg:#0e1116;--card:#171c24;--ink:#e8edf3;--mut:#8b97a6;--ok:#38c172;--bad:#ef4d4d;--line:#252c37;--acc:#6aa9ff;--warn:#f0b429}
*{box-sizing:border-box}body{margin:0 auto;background:var(--bg);color:var(--ink);font:15px/1.4 -apple-system,system-ui,Segoe UI,Roboto,sans-serif;padding:14px;max-width:720px}
.top{display:flex;align-items:center;gap:10px;margin:2px 0 10px}.top h1{font-size:18px;margin:0;flex:1}.top button{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:8px 12px;font-size:14px}
.meta{color:var(--mut);font-size:12.5px;margin:0 0 8px}.meta.warn{color:var(--warn)}.test{background:#3a2a07;color:var(--warn);border-radius:10px;padding:8px 12px;margin:0 0 12px;font-size:13px}
details.app{margin:10px 0}details.app>summary{cursor:pointer;font-weight:900;font-size:17px;padding:8px 2px;list-style-position:inside}.cnt{color:var(--mut);font-weight:600;font-size:13px}
.slip{background:var(--card);border-radius:14px;padding:12px 14px;margin:8px 0;border:1px solid var(--line)}.slip.uns{opacity:.55}.slip.off{opacity:.6}
.appsv{width:20px;height:20px;vertical-align:-4px;margin-right:4px}.hd{display:flex;align-items:center;gap:10px}.hd input{width:22px;height:22px;flex:none}.hd .t{font-weight:800;flex:1;font-size:16px}a.lk{color:var(--acc);text-decoration:underline}
.stake{background:#1f2a1f;color:var(--ok);border-radius:999px;padding:3px 10px;font-weight:800;font-size:14px;white-space:nowrap}
.meta2{font-size:13px;margin:6px 0 2px}.pos{color:var(--ok)}.neg{color:var(--bad)}
.leg{display:flex;gap:10px;align-items:center;padding:7px 0;border-top:1px solid var(--line)}.leg .w{flex:1}.leg b{font-weight:650}.leg.gone .w{text-decoration:line-through;opacity:.5}.leg.subrow{background:rgba(255,200,0,.08)}
.sub{color:var(--mut);font-size:12.5px}.flag{color:var(--bad);font-size:12.5px}.fx{color:var(--mut);font-size:12px}
.tg{font-size:10.5px;font-weight:800;margin-right:6px;padding:1px 5px;border-radius:5px}.tg.sub{background:#4a3d0a;color:#ffd75e}.tg.bad{background:#4a1515;color:#ff8a8a}.tg.ok{background:#12391f;color:#7ee787}
.stakes{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 10px}.stakes label{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:6px 8px;font-size:13px;display:flex;align-items:center;gap:4px}.stakes span{color:var(--mut)}.stakes input{width:58px;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px;font-size:14px}
.sent{color:var(--ok);font-size:13px;font-weight:700;margin:4px 0}.sc{background:none;border:1px solid var(--line);color:var(--mut);border-radius:8px;padding:5px 9px;font-size:12px;flex:none}
.savebtn{display:block;width:100%;margin:18px 0 6px;background:var(--ok);color:#06210f;font-weight:900;font-size:17px;border:0;border-radius:12px;padding:14px}
.spin{display:flex;gap:10px;align-items:center;color:var(--mut);padding:24px 0}.dot{width:16px;height:16px;border:3px solid var(--line);border-top-color:var(--acc);border-radius:50%;animation:r .8s linear infinite}@keyframes r{to{transform:rotate(360deg)}}`;
const CLIENT = String.raw`const KIND='{{KIND}}',BASE='{{BASE}}',FILLER_URL='{{FILLER}}';
const $=s=>document.querySelector(s);const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const DL=String.fromCharCode(36);const money=v=>v==null?'':DL+Number(v).toFixed(2);
const ORDER=['prizepicks','betr','underdog','sleeper','fliff'],LABEL={prizepicks:'PrizePicks',underdog:'Underdog',sleeper:'Sleeper',fliff:'Fliff',betr:'Betr'};
const PROP={points:'Points',rebounds:'Rebounds',assists:'Assists',threes_made:'3-Pointers Made',pra:'Pts+Rebs+Asts',pts_reb:'Pts+Rebs',pts_ast:'Pts+Asts',reb_ast:'Rebs+Asts',steals:'Steals',blocks:'Blocks',stocks:'Blks+Stls',turnovers:'Turnovers',fantasy_score:'Fantasy Score',fga:'FG Attempted',fg3a:'3PT Attempted',double_double:'Double-Double'};
const propName=l=>PROP[l.canonical_prop_key]||String(l.prop_label||l.canonical_prop_key||'').replace(/_/g,' ');
const tipOf=l=>(l&&l.link&&l.link.tip_utc)||(l&&l.official_game_time_utc)||null;
const tipFmt=t=>{if(!t)return'';const d=new Date(t);return isNaN(d)?'':d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit',timeZone:'America/Los_Angeles'})+' PT'};
let PR=null,MPG={prizepicks:2,underdog:1,sleeper:2,betr:2,fliff:2},SL=[],POOL=[],LIVE=false,D=null;
const UN=new Map(),SUBS=new Map(),AUTO=new Set(),DESEL=new Set(),OPEN=new Set(ORDER);
// STAKE PER APP (owner 2026-12-05 23:09 PT): one box per app at the top, pre-filled Fliff $10, Sleeper / PrizePicks $5, Underdog / Betr $2; kept in this browser
const STAKE_DEF={prizepicks:5,betr:2,underdog:2,sleeper:5,fliff:10};let STAKE=Object.assign({},STAKE_DEF);try{Object.assign(STAKE,JSON.parse(localStorage.getItem('adp_stake')||'{}'))}catch(e){}
const stakeOf=s=>{const v=Number(STAKE[s.source_key]);return v>0?v:Number(s.play_usd)||1};
// ===== the main Slips screen's leg logic (nba/main_ui/client/slips.js.txt) =====
const LEG_GONE_RULE={S7:'shrink',S8:'shrink',F6:'shrink',F7:'shrink',S9:'drop',S11:'drop',F10:'drop',NU6:'shrink',NF1:'shrink',NF2:'shrink',NF3:'shrink',NF4:'shrink',NF5:'shrink',NF6:'shrink',NF7:'shrink',NF8:'shrink',NF9:'shrink'};
function legGoneRule(s){if(s&&s.final_slip)return 'drop';const m=/^H_([A-Z]+\d+)_/.exec(String(s&&s.strategy||''));return m&&LEG_GONE_RULE[m[1]]||'sub'}
function legStarted(l,now){const t=tipOf(l);const ms=t?Date.parse(t):NaN;return Number.isFinite(ms)&&ms<=now}
function ppChanged(l,s){if(l&&l.ud_prediction&&s&&String(s.source_key||'')==='underdog'&&String(s.entry_mode||'')==='flex')return true;if(!l)return false;if(String(l.source_key||'')==='prizepicks')return !!l.pp_now&&l.pp_now!=='standard';return !!l.live_now&&l.live_now!=='ok'&&l.live_now!=='adjusted'}
function ppNowLabel(l){if(l&&l.ud_prediction&&String(l.source_key||'')==='underdog')return 'PREDICTION - NO FLEX';const n=String(l&&(String(l.source_key||'')==='prizepicks'?l.pp_now:l.live_now)||'');return n==='goblin'?'NOW GOBLIN':n==='demon'?'NOW DEMON':n==='moved'?'LINE MOVED':n==='missing'?'OFF BOARD':n==='side'?'MORE ONLY':n==='mult_down'?'MULTIPLIER DOWN':'CHANGED'}
const pidOf=l=>String(l.mlb_player_id||l.player_id||l.player_name);
const sideOf=x=>{const v=String(x&&x.selected_side||'').toLowerCase();return v.startsWith('u')||v.startsWith('l')?'U':(v.startsWith('o')||v.startsWith('m')||v.startsWith('h')?'O':'')};
const poolEdge=l=>{const e=Number(l&&l.edge_0_100);return Number.isFinite(e)?e:-999};
function legal(leg,kept,s){
  if(!leg)return false;
  if(LIVE&&legStarted(leg,Date.now()))return false;
  if(s&&String(leg.source_key||'')!==String(s.source_key||''))return false;
  if(s&&String(s.source_key||'')==='underdog'&&String(s.entry_mode||'')==='flex'&&leg.ud_prediction)return false;
  for(const l of kept)if(pidOf(l)===pidOf(leg))return false;
  const pid=pidOf(leg),side=String(leg.selected_side||'').toLowerCase();
  for(const x of SL)for(const l of (x.legs||[]))if(pidOf(l)===pid&&String(l.selected_side||'').toLowerCase()!==side)return false;
  const gk=l=>{const a=String(l.team_abbr||''),b=String(l.opponent_abbr||'');return a&&b?[a,b].sort().join('-'):String(l.game_label||'').replace(/[^A-Za-z]/g,' ').trim().split(/\s+/).filter(t=>t.length<=3&&t===t.toUpperCase()).sort().join('-')};
  let same=0;for(const l of kept){const p1=l.game_pk,p2=leg.game_pk;if((p1!=null&&p2!=null&&String(p1)===String(p2))||(gk(l)&&gk(l)===gk(leg)))same++}
  if(same>=Number(MPG[String(s&&s.source_key||'')]||2))return false;
  const teams=new Set(kept.map(l=>String(l.team_id||l.team_abbr||l.game_pk)));teams.add(String(leg.team_id||leg.team_abbr||leg.game_pk));
  return kept.length+1<2||teams.size>=2;
}
function takeSub(kept,s,removed){
  const rule=legGoneRule(s);if(rule==='drop'){s._drop=true;return null}if(rule==='shrink'){s._shrink=true;return null}
  const pp=String(s.source_key||'')==='prizepicks';
  const want=pp?'regular':(removed&&removed.line_type?String(removed.line_type):null);
  const odd=c=>Number(c.is_goblin)===1||Number(c.is_demon)===1||String(c.line_type||'regular')!=='regular';
  if(Array.isArray(s.next_ranked))for(const id of s.next_ranked){
    const i=POOL.findIndex(l=>String(l.board_row_id)===String(id));if(i<0)continue;const c=POOL[i];
    if(!legal(c,kept,s))continue;if(pp&&odd(c))continue;if(want&&String(c.line_type||'regular')!==want)continue;if(removed&&sideOf(c)!==sideOf(removed))continue;
    return POOL.splice(i,1)[0];
  }
  let best=-1,any=-1;const ws=removed?sideOf(removed):'';
  for(let i=0;i<POOL.length;i++){const l=POOL[i];if(!legal(l,kept,s))continue;if(ws&&sideOf(l)!==ws)continue;
    if(any<0||poolEdge(l)>poolEdge(POOL[any]))any=i;
    if(want&&String(l.line_type||'regular')===want&&(best<0||poolEdge(l)>poolEdge(POOL[best])))best=i}
  const pick=pp?best:(best>=0?best:any);
  if(pp&&pick>=0&&odd(POOL[pick]))return null;
  return pick>=0?POOL.splice(pick,1)[0]:null;
}
function backToPool(l){if(!l||POOL.some(x=>String(x.board_row_id)===String(l.board_row_id)))return;POOL.push(l);POOL.sort((a,b)=>poolEdge(b)-poolEdge(a))}
function st(i){if(!UN.has(i))UN.set(i,new Set());if(!SUBS.has(i))SUBS.set(i,new Map());return [UN.get(i),SUBS.get(i)]}
function scratch(i,li){const s=SL[i];const [un,subs]=st(i);if(un.has(li))return;un.add(li);
  if(!subs.has(li)){const kept=s.legs.filter((l,k)=>!un.has(k));const sub=takeSub(kept,s,s.legs[li]);if(sub){s.legs.push(sub);subs.set(li,sub)}}}
function restore(i,li){const s=SL[i];const [un,subs]=st(i);un.delete(li);AUTO.delete(i+'|'+li);
  if(subs.has(li)){const sub=subs.get(li);subs.delete(li);const p=s.legs.findIndex(l=>String(l.board_row_id)===String(sub.board_row_id));
    if(p>=0){if(subs.has(p))restore(i,p);   // the substitute had its own substitute: hand that back too
      s.legs.splice(p,1);const sh=k=>k>p?k-1:k;
      UN.set(i,new Set([...UN.get(i)].filter(k=>k!==p).map(sh)));
      SUBS.set(i,new Map([...SUBS.get(i)].filter(([k])=>k!==p).map(([k,v])=>[sh(k),v])));
      for(const k of [...AUTO]){const [a,b]=k.split('|').map(Number);if(a===i&&b>=p){AUTO.delete(k);if(b>p)AUTO.add(i+'|'+(b-1))}}}
    backToPool(sub)}
  if(!UN.get(i).size){s._drop=false;s._shrink=false}}
function autoSwap(){if(!LIVE)return false;let ch=false;const now=Date.now();
  SL.forEach((s,i)=>{const [un,subs]=st(i);for(let li=0;li<s.legs.length;li++){if(un.has(li)||!(legStarted(s.legs[li],now)||ppChanged(s.legs[li],s)))continue;
    un.add(li);AUTO.add(i+'|'+li);ch=true;const kept=s.legs.filter((l,k)=>!un.has(k));const sub=takeSub(kept,s,s.legs[li]);if(sub){s.legs.push(sub);subs.set(li,sub)}}});
  return ch}
const kept=i=>{const un=UN.get(i);return SL[i].legs.filter((l,k)=>!(un&&un.has(k)))};
const isSub=(i,l)=>{const m=SUBS.get(i);if(!m)return false;for(const x of m.values())if(String(x.board_row_id)===String(l.board_row_id))return true;return false};
// ===== payout math: the main UI's own pricing.js (serialized) =====
{{PRICING}}
const modeOf=s=>s.entry_mode==='flex'?'flex':'power';
function priceOf(s,L){if(!PR||L.length<2)return {mult:null,tiers:null,roi:null};
  let mult=null,tiers=null,roi=null;
  try{tiers=nbaTiers(PR,s.source_key,modeOf(s),L);mult=tiers?(tiers[L.length]||null):null}catch(e){}
  try{const pr=L.map(l=>Number(l.hit_probability_0_100)/100);if(pr.every(p=>p>0&&p<1)){const e=nbaEv(PR,s.source_key,modeOf(s),L,pr);if(e)roi=e.ev*100}}catch(e){}
  return {mult,tiers,roi}}
const modeLabel=s=>{try{return nbaModeLabel(s.source_key,modeOf(s))}catch(e){return s.entry_mode==='flex'?'Flex':'Power'}};
// ===== deep link (title) =====
const sd=l=>sideOf(l)==='U'?'u':'o';
function linkOf(s,L){const now=Date.now();const U=L.filter(l=>!(LIVE&&legStarted(l,now)));if(U.length<2)return null;const app=s.source_key;
  const ids=l=>l.link&&l.link.ids;const ln=l=>(l.link&&l.link.line!=null)?l.link.line:l.line_value;
  if(app==='prizepicks'){if(U.some(l=>!(ids(l)&&ids(l).projection_id)))return null;return 'https://app.prizepicks.com/board?projections='+U.map(l=>ids(l).projection_id+'-'+sd(l)+'-'+ln(l)).join(',')}
  if(app==='sleeper'){if(U.some(l=>!(ids(l)&&ids(l).line_id)))return null;return 'https://sleeper.onelink.me/GF91?deep_link_value=entry_prefill&af_dp=sleeper://&deep_link_sub1='+U.map(l=>ids(l).line_id).join(',')}
  if(app==='betr'||app==='underdog'||app==='fliff')return 'job';   // filled in your OPEN app tab by the AlphaDog Filler (no new tab)
  return null}
function fillOf(s,L){const now=Date.now();const U=L.filter(l=>!(LIVE&&legStarted(l,now)));
  return {a:s.source_key,k:KIND,n:LABEL[s.source_key]+' '+U.length+'-pick '+modeLabel(s),amt:stakeOf(s),mode:s.entry_mode,legs:U.map(l=>({p:l.player_name,pr:l.canonical_prop_key,l:Number(l.line_value),d:sd(l),t:l.team_abbr}))}}
const SENT=new Map();
async function sendJob(i){const s=SL[i];const f=fillOf(s,kept(i));SENT.set(i,'sending');draw();
  try{const j=await (await fetch(BASE+'/job',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({app:s.source_key,fill:f})})).json();
    SENT.set(i,j.ok?'sent':'failed: '+(j.error||'?'))}catch(e){SENT.set(i,'failed: '+(e.message||e))}draw()}
// ===== screen =====
function shown(i){const s=SL[i];if((s._drop||kept(i).length<2)&&!s._manual)return false;return true}   // as the main screen: a slip the logic drops (or left under 2 legs) is not shown; one you broke by hand stays, to restore
function legHtml(i,li,l,un){const gone=un&&un.has(li);const now=Date.now();
  let tag='';if(isSub(i,l))tag+='<span class="tg sub">SUB</span>';
  if(AUTO.has(i+'|'+li))tag+='<span class="tg bad">'+(ppChanged(l,SL[i])&&!legStarted(l,now)?ppNowLabel(l):'STARTED')+'</span>';
  else if(gone)tag+='<span class="tg bad">SCRATCHED</span>';
  if(l.line_from!=null&&Number(l.line_from)!==Number(l.line_value))tag+='<span class="tg ok">LINE ADJUSTED '+esc(l.line_from)+' → '+esc(l.line_value)+'</span>';
  if(String(l.dnp_risk||'')==='HIGH')tag+='<span class="tg bad" title="'+esc(l.dnp_risk_reason||'')+'">⚠ SCRATCH RISK</span>';
  const f=Number(l.leg_factor);const fx=String(l.source_key)!=='prizepicks'&&Number.isFinite(f)&&Math.abs(f-1)>1e-9?' <span class="fx">'+f.toFixed(2)+'x</span>':'';
  const hp=Number(l.hit_probability_0_100);
  return '<div class="leg'+(gone?' gone':'')+(isSub(i,l)?' subrow':'')+'"><div class="w">'+tag+'<b>'+esc(l.player_name)+'</b> · '+(sideOf(l)==='U'?'Under':'Over')+' '+esc(l.line_value)+' '+esc(propName(l))+fx
    +'<div class="sub">'+esc(l.game_label||[l.team_abbr,l.opponent_abbr].filter(Boolean).join(' vs '))+(tipOf(l)?' · '+esc(tipFmt(tipOf(l))):'')+(Number.isFinite(hp)&&hp>0?' · '+hp.toFixed(1)+'%':'')+'</div></div>'
    +(AUTO.has(i+'|'+li)?'':'<button class="sc" data-i="'+i+'" data-li="'+li+'">'+(gone?'Restore':'Scratch')+'</button>')+'</div>'}
function slipHtml(i){const s=SL[i];const un=UN.get(i);const L=kept(i);
  const title=LABEL[s.source_key]+' · '+L.length+'-pick '+modeLabel(s);
  if(s._drop||L.length<2){return '<div class="slip off"><div class="hd"><span class="t">'+esc(LABEL[s.source_key]+' · '+s.slip_size+'-pick '+modeLabel(s))+'</span></div><div class="flag">'+(s._drop?'Not played - a leg is gone and this strategy drops the slip.':'Not played - fewer than 2 legs left.')+' Restore a leg to bring it back.</div>'+s.legs.map((l,li)=>legHtml(i,li,l,un)).join('')+'</div>'}
  const p=priceOf(s,L),u=linkOf(s,L),sel=!DESEL.has(i);
  const shrunk=L.length<Number(s.slip_size);
  let h='<div class="slip'+(sel?'':' uns')+'"><div class="hd"><input type="checkbox" class="sv" data-i="'+i+'"'+(sel?' checked':'')+'>'
    +(u==='job'?'<a class="t lk job" href="#" data-i="'+i+'">'+esc(title)+' ›</a>':u?'<a class="t lk" href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(title)+' ›</a>':'<span class="t">'+esc(title)+' <span class="flag">(no link - add by hand)</span></span>')
    +'<span class="stake">'+money(stakeOf(s))+'</span></div>';
  const bits=[];if(p.mult)bits.push('<b>'+(Math.round(p.mult*100)/100)+'x</b>');
  if(p.roi!=null)bits.push('<b class="'+(p.roi>=0?'pos':'neg')+'">'+(p.roi>=0?'+':'')+p.roi.toFixed(1)+'% ROI</b>');
  if(modeOf(s)==='flex'&&p.tiers){const ks=Object.keys(p.tiers).map(Number).sort((a,b)=>b-a);if(ks.length)bits.push('Flex pays '+ks.map(k=>k+'/'+L.length+' '+(Math.round(p.tiers[k]*100)/100)+'x').join(' · '))}
  if(s.place_by_pt)bits.push('place by '+esc(s.place_by_pt));
  h+='<div class="meta2">'+bits.join(' &nbsp;·&nbsp; ')+'</div>';
  if(SENT.has(i)){const v=SENT.get(i);h+='<div class="'+(v==='sent'?'sent':'flag')+'">'+(v==='sent'?'✓ Sent - switch to your '+esc(LABEL[s.source_key])+' tab, it fills in a couple of seconds':v==='sending'?'sending…':esc(v))+'</div>'}
  const notes=[];if(s.stake_label)notes.push(esc(s.stake_label));if(s._shrink)notes.push('leg gone - played one pick smaller (this strategy\'s rule)');else if(shrunk)notes.push('no substitute left - '+L.length+'-pick instead of '+s.slip_size);
  if(s.track_label)notes.push(esc(s.track_label));
  if(notes.length)h+='<div class="sub">'+notes.join(' • ')+'</div>';
  h+=s.legs.map((l,li)=>legHtml(i,li,l,un)).join('');
  return h+'</div>'}
function draw(){if(!D)return;let h='';
  if(KIND==='test')h+='<div class="test">TEST PAGE - test slips from tomorrow\'s boards. Save here only writes to the test table, never to your real slips.</div>';
  h+='<p class="meta">'+(D.slate?'Slate '+esc(D.slate)+' · ':'')+(D.built?'built '+esc(D.built)+' · ':'')+'checked '+esc(tipFmt(D.checked_at))+'</p>';
  const pl=D.pp_live;if(pl&&pl.checked_at){const fl=pl.flagged||[];h+=fl.length?'<details class="meta warn"><summary>Legs checked on each app\'s board: '+fl.length+' changed and handled (tap for the list)</summary>'+esc(fl.join('; '))+'</details>':'<p class="meta">Legs checked on each app\'s board: every leg still on the board</p>'}
  else if(pl&&pl.error)h+='<p class="meta warn">Live leg check did not run ('+esc(pl.error)+') - check each leg in the app.</p>';
  if(D.note)h+='<p class="meta">'+esc(D.note)+'</p>';if(D.board_notes)h+='<p class="meta">'+esc(D.board_notes)+'</p>';
  if(!PR)h+='<p class="meta warn">Payout tables not loaded - multipliers and ROI not shown.</p>';
  h+='<div class="stakes">'+ORDER.map(a=>'<label>'+esc(LABEL[a])+' <span>'+DL+'</span><input class="stk" data-a="'+a+'" type="number" min="0" step="0.5" inputmode="decimal" value="'+esc(STAKE[a])+'"></label>').join('')+'</div>';
  const idx=SL.map((s,i)=>i).filter(shown);
  if(!idx.length){$('#app').innerHTML=h+'<p class="meta" style="margin-top:20px">No slips to place right now.</p>';return}
  for(const a of ORDER){const xs=idx.filter(i=>SL[i].source_key===a);if(!xs.length)continue;
    const play=xs.filter(i=>!SL[i]._drop&&kept(i).length>=2).length;
    const allOn=xs.filter(i=>!SL[i]._drop&&kept(i).length>=2).every(i=>!DESEL.has(i));
    h+='<details class="app" data-a="'+a+'"'+(OPEN.has(a)?' open':'')+'><summary><input type="checkbox" class="appsv" data-a="'+a+'"'+(allOn?' checked':'')+' title="check / uncheck every '+esc(LABEL[a])+' slip"> '+esc(LABEL[a])+' <span class="cnt">('+play+' slip'+(play===1?'':'s')+')</span></summary>'+xs.map(slipHtml).join('')+'</details>'}
  const n=idx.filter(i=>!DESEL.has(i)&&!SL[i]._drop&&kept(i).length>=2).length;
  h+='<p class="meta" style="margin-top:14px">Betr, Underdog and Fliff titles send the slip to your open app tab (AlphaDog Filler 2). <a href="'+esc(FILLER_URL)+'" style="color:var(--acc)">Install / update the Filler</a></p>';
  h+='<button id="save" class="savebtn">💾 Save '+n+' checked slip'+(n===1?'':'s')+'</button><div id="saveMsg" class="meta" style="text-align:center"></div>';
  $('#app').innerHTML=h}
document.addEventListener('toggle',e=>{const d=e.target;if(d&&d.classList&&d.classList.contains('app')){if(d.open)OPEN.add(d.dataset.a);else OPEN.delete(d.dataset.a)}},true);
document.addEventListener('click',e=>{const t=e.target;if(!t)return;
  if(t.classList.contains('sc')){const i=+t.dataset.i,li=+t.dataset.li;const un=UN.get(i);if(un&&un.has(li))restore(i,li);else scratch(i,li);SL[i]._manual=!!SL[i]._drop||kept(i).length<2;draw();return}
  if(t.classList.contains('appsv')){e.preventDefault();const a=t.dataset.a;const xs=SL.map((s,i)=>i).filter(i=>SL[i].source_key===a);const on=xs.every(i=>!DESEL.has(i));
    for(const i of xs){if(on)DESEL.add(i);else DESEL.delete(i)}draw();return}   // app checkbox: checks / unchecks every slip of that app (the summary does not open or close)
  if(t.classList.contains('job')){e.preventDefault();sendJob(+t.dataset.i);return}
  if(t.id==='save'){save();return}});
document.addEventListener('change',e=>{const t=e.target;if(t&&t.classList.contains('stk')){const v=Number(t.value);if(v>0){STAKE[t.dataset.a]=v;try{localStorage.setItem('adp_stake',JSON.stringify(STAKE))}catch(_e){}}draw();return}
  if(t&&t.classList.contains('sv')){const i=+t.dataset.i;if(t.checked)DESEL.delete(i);else DESEL.add(i);draw()}});
async function save(){const b=$('#save'),m=$('#saveMsg');
  const out=SL.map((s,i)=>({s,i})).filter(x=>shown(x.i)&&!DESEL.has(x.i)&&!x.s._drop&&kept(x.i).length>=2).map(({s,i})=>{const L=kept(i);const p=priceOf(s,L);const fl=modeOf(s)==='flex';
    const o=Object.assign({},s,{legs:L,slip_size:L.length,slip_type:L.length+'-pick',estimated_multiplier:p.mult||s.estimated_multiplier,
      real_multiplier:fl?null:(p.mult||null),real_multiplier_flex_tiers:fl&&p.tiers&&Object.keys(p.tiers).length?p.tiers:null,structure_label:L.length+'-pick '+modeLabel(s)});
    delete o._drop;delete o._shrink;delete o._manual;return o});
  if(!out.length){m.textContent='Check at least one slip to save.';return}
  b.disabled=true;b.textContent='Saving…';
  try{const j=await (await fetch(BASE+'/save',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({slips:out})})).json();
    if(!j.ok){m.textContent='Save failed: '+(j.error||'unknown');return}
    const rep=(j.saved_slips||[]).filter(x=>x.replaced_earlier_save).length;
    m.innerHTML='<b class="pos">✅ Saved '+(j.saved_count!=null?j.saved_count:(j.saved_slips||[]).length)+' slip(s)'+(KIND==='test'?' to the TEST table':'')+'.</b>'+(rep?' ('+rep+' replaced the same slip saved earlier today.)':'')+((j.skipped||[]).length?' '+(j.skipped||[]).length+' not changed (already graded).':'')}
  catch(e){m.textContent='Save failed: '+(e.message||e)}
  finally{b.disabled=false;b.textContent='💾 Save checked slips'}}
function load(){fetch(BASE+'/data',{cache:'no-store'}).then(r=>r.ok?r.json():r.text().then(x=>Promise.reject(x.slice(0,160)))).then(d=>{if(!d.ok)throw d.error||'error';
  D=d;PR=d.pricing||null;if(d.max_per_game)MPG=d.max_per_game;SL=d.slips||[];POOL=(d.pool||[]).slice().sort((a,b)=>poolEdge(b)-poolEdge(a));LIVE=!!d.live;
  UN.clear();SUBS.clear();AUTO.clear();DESEL.clear();autoSwap();draw()}).catch(e=>{$('#app').innerHTML='<p class="flag">Could not load ('+esc(e)+'). Tap Refresh.</p>'})}
$('#rf').onclick=()=>{$('#app').innerHTML='<div class="spin"><div class="dot"></div><span>Checking every leg on each app\'s board…</span></div>';load()};
setInterval(()=>{try{if(D&&autoSwap())draw()}catch(e){}},60000);
load();
`;
function pageHtml(title, kind, base) {
  const js = CLIENT.replace("{{KIND}}", kind).replace("{{BASE}}", base).replace("{{FILLER}}", "/" + base.split("/")[1] + "/filler.user.js").replace("{{PRICING}}", () => PRICING_JS);
  return `<!doctype html><html lang="en"><head>${HEAD}<title>${title}</title><link rel="manifest" href="${base}/manifest.webmanifest"><style>${CSS}</style></head><body>`
    + `<div class="top"><img src="/icon.png" width="32" height="32" style="border-radius:8px" alt=""><h1>${title}</h1><button id="rf">Refresh</button></div>`
    + `<div id="app"><div class="spin"><div class="dot"></div><span>Checking every leg on each app's board…</span></div></div><script>${js}</script></body></html>`;
}

const FILLER_OLD = `// ==UserScript==
// @name         AlphaDog Filler
// @namespace    alphadog
// @version      1.0.2
// @description  Taps an AlphaDog slip's legs into Underdog / Fliff / Betr from the placement page link. Never submits - you enter the stake and submit.
// @match        https://app.underdogsports.com/*
// @match        https://app.underdogfantasy.com/*
// @match        https://sports.getfliff.com/*
// @match        https://picks.betr.app/*
// @run-at       document-start
// @noframes
// @grant        none
// @updateURL    {{ORIGIN}}/filler.user.js
// @downloadURL  {{ORIGIN}}/filler.user.js
// ==/UserScript==
(function(){
  const KEY='alphadog_fill';
  const m=location.hash.match(/adfill=([A-Za-z0-9_-]+)/);
  if(m){try{sessionStorage.setItem(KEY,m[1]);history.replaceState(null,'',location.pathname+location.search)}catch(e){}}
  const raw=sessionStorage.getItem(KEY);if(!raw)return;sessionStorage.removeItem(KEY);
  let job;try{job=JSON.parse(decodeURIComponent(escape(atob(raw.replace(/-/g,'+').replace(/_/g,'/')))))}catch(e){return}
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const N=s=>String(s||'').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().replace(/[^a-z0-9.+ ]/g,' ').replace(/\\s+/g,' ').trim();
  function toast(msg,ok){let t=document.getElementById('adf_t');if(!t){t=document.createElement('div');t.id='adf_t';t.style.cssText='position:fixed;z-index:2147483647;left:50%;top:14px;transform:translateX(-50%);max-width:92vw;padding:12px 16px;border-radius:12px;font:600 14px system-ui;box-shadow:0 6px 24px rgba(0,0,0,.4);white-space:pre-line';(document.body||document.documentElement).appendChild(t)}
    t.style.background=ok===false?'#5a1d1d':(ok?'#1d4a2c':'#1c2633');t.style.color='#fff';t.textContent='AlphaDog · '+msg}
  function tap(el){const r=el.getBoundingClientRect(),o={bubbles:true,cancelable:true,view:el.ownerDocument.defaultView,clientX:r.x+r.width/2,clientY:r.y+r.height/2,pointerId:1,pointerType:'mouse',isPrimary:true,button:0};
    const W=el.ownerDocument.defaultView;['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>el.dispatchEvent(new (t.startsWith('pointer')?W.PointerEvent:W.MouseEvent)(t,o)))}
  const leaves=(doc,txt)=>[...doc.querySelectorAll('*')].filter(e=>e.children.length===0&&N(e.textContent)===N(txt));
  const ALIAS={points:['points'],rebounds:['rebounds'],assists:['assists'],threes_made:['3 pointers made','3pt made','3 pointers','threes'],pra:['pts + rebs + asts','points + rebounds + assists','pts + reb + ast','pra'],
    pts_reb:['pts + rebs','points + rebounds','pts + reb'],pts_ast:['pts + asts','points + assists','pts + ast'],reb_ast:['rebs + asts','rebounds + assists','reb + ast'],steals:['steals'],blocks:['blocks','blocked shots'],
    stocks:['blks + stls','blocks + steals','stl + blk'],turnovers:['turnovers'],fantasy_score:['fantasy points','fantasy score']};
  const FLIFF_CHIP={points:'Points',rebounds:'Rebounds',assists:'Assists',threes_made:'3pt Made',pra:'Pts + Reb + Ast',reb_ast:'Reb + Ast',pts_reb:'Pts + Reb',pts_ast:'Pts + Ast',steals:'Steals',blocks:'Blocked Shots',stocks:'Stl + Blk'};
  const lineStr=v=>String(Number(v));
  const USD=v=>String.fromCharCode(36)+Number(v).toFixed(2);
  async function waitFor(fn,ms){const t0=Date.now();while(Date.now()-t0<ms){try{const v=fn();if(v)return v}catch(e){}await sleep(400)}return null}

  async function underdog(){
    toast('loading Underdog…');
    const findInp=()=>document.querySelector('input[placeholder*="Find" i],input[placeholder*="Search" i]');
    if(!(await waitFor(findInp,30000))){toast('Underdog did not load - tap the link again',false);return}
    await sleep(1500);
    const setv=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;const res=[];
    const picked=()=>N((document.body.innerText.split(/Your picks/i)[1]||'').split(/Remove all|entry amount/i)[0]);
    for(const L of job.legs){
      if(picked().includes(N(L.p))){res.push('ok');continue}   // already in the slip - tapping again would remove it
      const inp=findInp();setv.call(inp,'');inp.dispatchEvent(new Event('input',{bubbles:true}));await sleep(300);
      setv.call(inp,L.p);inp.dispatchEvent(new Event('input',{bubbles:true}));
      const hitBtn=await waitFor(()=>leaves(document,L.p).map(e=>e.closest('button')).find(Boolean),8000);
      if(!hitBtn){res.push('MISS '+L.p+' (not on Underdog)');continue}
      hitBtn.click();
      const al=ALIAS[L.pr]||[N(L.pr)],ln=lineStr(L.l),words=L.d==='u'?['under','lower']:['over','higher'];
      const find=()=>{const B=N(document.body.innerText),k=B.indexOf('all search results');if(k<0||!B.slice(k+19).startsWith(N(L.p)))return null;   // results now show this player
        for(const w of words)for(const lf of leaves(document,w)){let a=lf;for(let i=0;i<12&&a.parentElement;i++){a=a.parentElement;const t=N(a.innerText);
          if((t.match(new RegExp('\\\\b'+w+'\\\\b','g'))||[]).length>1)break;if(al.some(x=>t.startsWith(ln+' '+N(x)+' ')))return lf}}return null};
      const hit=await waitFor(find,9000);
      if(hit){tap(hit);res.push('ok');await sleep(900)}else res.push('MISS '+L.p+' '+(L.d==='u'?'Under':'Over')+' '+L.l+' '+L.pr+' (line not offered)');
    }
    const inp=findInp();if(inp){setv.call(inp,'');inp.dispatchEvent(new Event('input',{bubbles:true}))}
    const miss=res.filter(x=>x!=='ok');
    toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not found:\\n'+miss.map(x=>x.slice(5)).join('\\n')):('All '+res.length+' picks added. Choose '+(job.mode==='flex'?'FLEX':'POWER')+', enter '+USD(job.amt||1)+', submit.'),!miss.length);
  }
  async function fliff(){
    toast('loading Fliff…');
    const getDoc=()=>{const f=document.querySelector('iframe');try{return f&&f.contentDocument&&f.contentDocument.body&&f.contentDocument.body.innerText.length>50?f.contentDocument:null}catch(e){return null}};
    const d=await waitFor(()=>getDoc()||(document.body&&document.body.innerText.length>200&&document.querySelector('.swipeable-market-card,.cart-mini__btn')?document:null),40000);
    if(!d){toast('Fliff did not load - tap the link again',false);return}
    const click=async t=>{const e=leaves(d,t)[0];if(e){tap(e);await sleep(1300);return true}return false};
    await click('Home');await click('NBA');
    const res=[];
    for(const L of job.legs){
      const chip=FLIFF_CHIP[L.pr];if(!chip||!(await click(chip))){res.push('MISS '+L.p+' (no '+L.pr+' tab)');continue}
      const card=await waitFor(()=>[...d.querySelectorAll('.swipeable-market-card')].find(c=>{const nm=c.querySelector('.market-card__player-name');return nm&&N(nm.textContent)===N(L.p)}),6000);
      if(!card){res.push('MISS '+L.p+' '+L.pr);continue}
      const ln=card.querySelector('.market-line__text');const cur=ln?parseFloat(ln.textContent):NaN;
      if(!(Math.abs(cur-Number(L.l))<1e-9)){res.push('MISS '+L.p+' line is '+(isNaN(cur)?'?':cur)+' not '+L.l);continue}
      const btn=card.querySelectorAll('.market-card__proposal-btn')[L.d==='u'?1:0];if(!btn){res.push('MISS '+L.p);continue}
      tap(btn);res.push('ok');await sleep(900);
    }
    const miss=res.filter(x=>x!=='ok');
    toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not added:\\n'+miss.map(x=>x.slice(5)).join('\\n')):('All '+res.length+' picks added. Open the cart, enter '+USD(job.amt||5)+', submit.'),!miss.length);
  }
  async function betr(){
    toast('loading Betr…');
    const BL={points:'points',rebounds:'rebounds',assists:'assists',threes_made:'3pt made',pra:'pts+reb+ast',pts_reb:'pts+reb',pts_ast:'pts+ast',reb_ast:'reb+ast',steals:'steals',blocks:'blocks',stocks:'stl+blk',turnovers:'turnovers',fantasy_score:'fantasy points'};
    const T=s=>String(s||'').toLowerCase().replace(/\\s+/g,' ').trim();
    const blocks=()=>{const out=[];for(const e of leaves(document,'More')){let a=e;for(let i=0;i<10&&a.parentElement;i++){a=a.parentElement;const t=T(a.innerText);if(!/^more( less)?$/.test(t)){out.push({t,el:a,more:e});break}}}return out};
    const goSearch=async()=>{if(location.pathname.indexOf('FantasySearch')<0){const s=leaves(document,'Search')[0];if(s){tap(s);await sleep(1500)}}return await waitFor(()=>document.querySelector('input[placeholder="Search"]'),15000)};
    await waitFor(()=>document.body&&document.body.innerText.length>300,40000);await sleep(2000);
    const setv=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;const res=[];
    for(const L of job.legs){
      const label=BL[L.pr]||T(L.pr),ln=lineStr(L.l),want=L.d==='u'?'less':'more';
      const inp=await goSearch();if(!inp){res.push('MISS '+L.p+' (search did not open)');continue}
      const parts=N(L.p).replace(/\\b(jr|sr|ii|iii|iv)\\.?$/,'').trim().split(' ');const last=parts[parts.length-1],fi=parts[0].charAt(0);
      inp.focus();setv.call(inp,last);inp.dispatchEvent(new Event('input',{bubbles:true}));await sleep(2200);
      const row=[...document.querySelectorAll('*')].find(e=>e.children.length===0&&(()=>{const t=N(e.textContent);return t.startsWith(fi+'. ')&&t.includes(last)})());
      if(!row){res.push('MISS '+L.p+' (not on Betr)');continue}
      tap(row);
      const okp=await waitFor(()=>blocks().some(x=>/^[0-9]/.test(x.t))?true:null,12000);await sleep(600);if(!okp){res.push('MISS '+L.p+' (no projections)');history.back();await sleep(1500);continue}
      let b=blocks().find(x=>x.t.startsWith(ln+' '+label+' more'));
      if(!b){const any=blocks().find(x=>x.t.replace(/^[0-9.]+ /,'').startsWith(label+' more'));
        if(any){let c=any.el;for(let i=0;i<4&&c.parentElement;i++){c=c.parentElement;const chip=[...c.querySelectorAll('*')].find(e=>e.children.length===0&&T(e.textContent)===ln);if(chip){tap(chip);await sleep(1200);break}}
          b=blocks().find(x=>x.t.startsWith(ln+' '+label+' more'))}}
      if(!b){res.push('MISS '+L.p+' '+ln+' '+label+' (line not offered)');history.back();await sleep(1500);continue}
      const btn=want==='more'?b.more:[...b.el.querySelectorAll('*')].find(e=>e.children.length===0&&T(e.textContent)==='less');
      if(!btn){res.push('MISS '+L.p+' '+ln+' '+label+' (Less not offered)');history.back();await sleep(1500);continue}
      tap(btn);res.push('ok');await sleep(900);history.back();await sleep(1500);
    }
    const miss=res.filter(x=>x!=='ok');toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not added:\\n'+miss.map(x=>x.slice(5)).join('\\n')):('All '+res.length+' picks added. Open the lineup, enter '+USD(job.amt||1)+', submit.'),!miss.length);
  }
  const run=()=>{const h=location.hostname;(h.includes('underdog')?underdog():h.includes('fliff')?fliff():h.includes('betr')?betr():Promise.resolve()).catch(e=>toast('error: '+e.message,false))};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run);else run();
})();
`;

const FILLER = String.raw`// ==UserScript==
// @name         AlphaDog Filler
// @namespace    alphadog
// @version      2.1.0
// @description  Fills an AlphaDog slip into your OPEN Underdog / Fliff / Betr tab: tap the slip on your AlphaDog page, switch to the app tab, it clears what is there and taps the legs in. Never submits - you enter the stake and submit.
// @match        https://app.underdogsports.com/*
// @match        https://app.underdogfantasy.com/*
// @match        https://sports.getfliff.com/*
// @match        https://picks.betr.app/*
// @run-at       document-idle
// @noframes
// @grant        GM_xmlhttpRequest
// @connect      {{HOST}}
// @updateURL    {{ORIGIN}}/{{TOKEN}}/filler.user.js
// @downloadURL  {{ORIGIN}}/{{TOKEN}}/filler.user.js
// ==/UserScript==
(function(){
  const API='{{ORIGIN}}/{{TOKEN}}';
  const H=location.hostname,APP=H.includes('underdog')?'underdog':H.includes('fliff')?'fliff':H.includes('betr')?'betr':null;if(!APP)return;
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const N=s=>String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/[^a-z0-9.+ ]/g,' ').replace(/\s+/g,' ').trim();
  const T=s=>String(s||'').toLowerCase().replace(/\s+/g,' ').trim();
  function toast(msg,ok){let t=document.getElementById('adf_t');if(!t){t=document.createElement('div');t.id='adf_t';t.style.cssText='position:fixed;z-index:2147483647;left:50%;top:14px;transform:translateX(-50%);max-width:92vw;padding:12px 16px;border-radius:12px;font:600 14px system-ui;box-shadow:0 6px 24px rgba(0,0,0,.4);white-space:pre-line;cursor:pointer';t.onclick=()=>t.remove();document.body.appendChild(t)}
    t.style.background=ok===false?'#5a1d1d':(ok?'#1d4a2c':'#1c2633');t.style.color='#fff';t.textContent='AlphaDog · '+msg}
  function tap(el){const W=el.ownerDocument.defaultView;const r=el.getBoundingClientRect(),o={bubbles:true,cancelable:true,view:W,clientX:r.x+r.width/2,clientY:r.y+r.height/2,pointerId:1,pointerType:'mouse',isPrimary:true,button:0};
    ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>el.dispatchEvent(new (t.startsWith('pointer')?W.PointerEvent:W.MouseEvent)(t,o)))}
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0};
  const leaves=(doc,txt)=>[...doc.querySelectorAll('body *')].filter(e=>e.children.length===0&&N(e.textContent)===N(txt)&&vis(e));
  const leafRe=(doc,re)=>[...doc.querySelectorAll('body *')].filter(e=>e.children.length===0&&re.test(String(e.textContent||'').trim())&&vis(e));
  async function waitFor(fn,ms){const t0=Date.now();while(Date.now()-t0<ms){try{const v=fn();if(v)return v}catch(e){}await sleep(300)}return null}
  const ALIAS={points:['points'],rebounds:['rebounds'],assists:['assists'],threes_made:['3 pointers made','3pt made','3 pointers','threes'],pra:['pts + rebs + asts','points + rebounds + assists','pts + reb + ast','pra'],
    pts_reb:['pts + rebs','points + rebounds','pts + reb'],pts_ast:['pts + asts','points + assists','pts + ast'],reb_ast:['rebs + asts','rebounds + assists','reb + ast'],steals:['steals'],blocks:['blocks','blocked shots'],
    stocks:['blks + stls','blocks + steals','stl + blk'],turnovers:['turnovers'],fantasy_score:['fantasy points','fantasy score']};
  const lineStr=v=>String(Number(v));
  const USD=v=>String.fromCharCode(36)+Number(v).toFixed(2);
  const done=(res,amt,what)=>{const miss=res.filter(x=>x!=='ok');toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not added:\n'+miss.map(x=>x.slice(5)).join('\n')):('All '+res.length+' picks added. '+what+', enter '+USD(amt)+', submit.'),!miss.length)};
  const doneSet=(res,msg)=>{const miss=res.filter(x=>x!=='ok');toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not added:\n'+miss.map(x=>x.slice(5)).join('\n')+'\n'+msg):('All '+res.length+' picks added. '+msg),!miss.length)};

  // ---------------- Underdog
  async function underdog(job){
    const findInp=()=>document.querySelector('input[placeholder*="Find" i],input[placeholder*="Search" i]');
    if(!(await waitFor(findInp,30000))){toast('Underdog did not load - switch away and back to this tab',false);return}
    // CLEAR what is already in "Your picks"
    const rm=leafRe(document,/^Remove all$/i)[0];
    if(rm){toast('clearing the old picks…');tap(rm.closest('button')||rm);const yes=await waitFor(()=>leafRe(document,/^Yes, remove all$/i)[0],4000);if(yes){tap(yes.closest('button')||yes)}await waitFor(()=>!leafRe(document,/^Remove all$/i).length,5000);await sleep(600)}
    else{const one=document.querySelectorAll('[class*="remove" i] button,button[aria-label*="remove" i]');for(const b of one){if(vis(b)){tap(b);await sleep(500)}}}
    const setv=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;const res=[];
    for(const L of job.legs){
      toast('adding '+L.p+'…');
      const inp=findInp();setv.call(inp,'');inp.dispatchEvent(new Event('input',{bubbles:true}));await sleep(300);
      setv.call(inp,L.p);inp.dispatchEvent(new Event('input',{bubbles:true}));
      const hitBtn=await waitFor(()=>leaves(document,L.p).map(e=>e.closest('button')).find(Boolean),8000);
      if(!hitBtn){res.push('MISS '+L.p+' (not on Underdog)');continue}
      hitBtn.click();
      const ready=()=>{const B=N(document.body.innerText),k=B.indexOf('all search results');return k>=0&&B.slice(k+19).startsWith(N(L.p))};
      if(!(await waitFor(ready,9000))){res.push('MISS '+L.p+' (player page did not open)');continue}
      await sleep(500);
      // open the collapsed card: "More picks (N)" holds the other prop lines
      const more=leafRe(document,/^More picks/i)[0];if(more){tap(more.closest('button')||more);await waitFor(()=>leafRe(document,/^Fewer picks/i)[0],4000);await sleep(400)}
      const al=ALIAS[L.pr]||[N(L.pr)],ln=lineStr(L.l),words=L.d==='u'?['under','lower']:['over','higher'];
      const find=()=>{for(const w of words)for(const lf of leaves(document,w)){let a=lf;for(let i=0;i<12&&a.parentElement;i++){a=a.parentElement;const t=N(a.innerText);
          if((t.match(new RegExp('\\b'+w+'\\b','g'))||[]).length>1)break;if(al.some(x=>t.startsWith(ln+' '+N(x)+' ')))return lf}}return null};
      const hit=await waitFor(find,5000);
      if(hit){tap(hit.closest('button')||hit);res.push('ok');await sleep(900)}else res.push('MISS '+L.p+' '+(L.d==='u'?'Under':'Over')+' '+L.l+' '+L.pr+' (line not offered)');
    }
    const inp=findInp();if(inp){setv.call(inp,'');inp.dispatchEvent(new Event('input',{bubbles:true}))}
    // STAKE + FLEX / MAX (owner 2026-12-05 23:09 PT: "so the only thing I need to do is hit submit")
    const amt=document.querySelector('input[placeholder="Enter amount" i]');if(amt){amt.focus();setv.call(amt,String(job.amt||1));amt.dispatchEvent(new Event('input',{bubbles:true}));amt.dispatchEvent(new Event('change',{bubbles:true}));await sleep(500)}
    const rd=document.querySelector('input[type=radio][value='+(job.mode==='flex'?'insurance':'default')+']');if(rd&&rd.closest('label')){rd.closest('label').click();await sleep(500)}
    const modeOk=!rd||rd.checked;
    doneSet(res,'Underdog '+(job.mode==='flex'?'FLEX':'MAX')+(modeOk?'':' (could not select it - pick it)')+', '+USD(job.amt||1)+' entered - check and tap Play.');
  }

  // ---------------- Fliff (the app may sit in a same-origin iframe, or in the page itself in phone mode)
  const FLIFF_CHIP={points:'Points',rebounds:'Rebounds',assists:'Assists',threes_made:'3pt Made',pra:'Pts + Reb + Ast',reb_ast:'Reb + Ast',pts_reb:'Pts + Reb',pts_ast:'Pts + Ast',steals:'Steals',blocks:'Blocked Shots',stocks:'Stl + Blk'};
  function fliffDoc(){const docs=[document];for(const f of document.querySelectorAll('iframe')){try{if(f.contentDocument)docs.push(f.contentDocument)}catch(e){}}
    return docs.find(d=>d.body&&(d.querySelector('.cart-mini__btn,.swipeable-market-card')||leaves(d,'In play').length))||null}
  async function fliff(job){
    const d=await waitFor(fliffDoc,40000);
    if(!d){toast('Fliff did not load - switch away and back to this tab',false);return}
    const click=async(t,ms)=>{const e=await waitFor(()=>leaves(d,t)[0],ms||6000);if(e){tap(e);await sleep(900);return true}return false};
    // CLEAR the cart
    const cart=d.querySelector('.cart-mini__btn');
    if(cart&&vis(cart)){toast('clearing the old picks…');tap(cart);if(await click('Clear cart',5000)){await click('Yes',4000)}await sleep(800);
      const x=leafRe(d,/^(Close|Back)$/i)[0];if(x)tap(x);await sleep(500)}
    if(d.querySelector('.cart-mini__btn')&&vis(d.querySelector('.cart-mini__btn'))){toast('Could not empty the Fliff cart - clear it, then switch tabs and back',false);return}
    if(!(await click('NBA',10000))){toast('NBA board not found on Fliff',false);return}
    const res=[];
    for(const L of job.legs){
      toast('adding '+L.p+'…');
      const chip=FLIFF_CHIP[L.pr];if(!chip||!(await click(chip,8000))){res.push('MISS '+L.p+' (no '+L.pr+' tab)');continue}
      const card=await waitFor(()=>[...d.querySelectorAll('.swipeable-market-card')].find(c=>{const nm=c.querySelector('.market-card__player-name');return nm&&N(nm.textContent)===N(L.p)}),8000);
      if(!card){res.push('MISS '+L.p+' '+L.pr+' (not on the board)');continue}
      const ln=card.querySelector('.market-line__text');const cur=ln?parseFloat(ln.textContent):NaN;
      if(!(Math.abs(cur-Number(L.l))<1e-9)){res.push('MISS '+L.p+' line is '+(isNaN(cur)?'?':cur)+' not '+L.l);continue}
      const btn=card.querySelectorAll('.market-card__proposal-btn')[L.d==='u'?1:0];if(!btn){res.push('MISS '+L.p+' (side not offered)');continue}
      card.scrollIntoView({block:'center'});await sleep(200);tap(btn);res.push('ok');await sleep(900);
    }
    // STAKE: open the cart, Flex if the slip is Flex, type the amount on Fliff's keypad (backspace first)
    const cartB=d.querySelector('.cart-mini__btn');if(cartB){tap(cartB);await waitFor(()=>d.querySelector('.inputs__entry-input'),5000);await sleep(800)}
    if(job.mode==='flex'){const dd=d.querySelector('.entry-type-dropdown');if(dd){tap(dd);await sleep(800);const f=leafRe(d,/^Flex/i)[0];if(f){tap(f);await sleep(800)}}}
    const keys=()=>[...d.querySelectorAll('.keyboard-numeric-key')].filter(vis);
    if(keys().length){const bs=keys().find(k=>!k.innerText.trim());for(let n=0;n<8&&bs;n++){tap(bs);await sleep(120)}
      for(const ch of String(job.amt||5)){const k=keys().find(x=>x.innerText.trim()===ch);if(k){tap(k);await sleep(250)}}}
    const shown=(d.querySelector('.inputs__entry-input')||{}).value||'';
    doneSet(res,'Fliff '+(job.mode==='flex'?'FLEX':'MAX')+', '+(N(shown).replace(/[^0-9.]/g,'')===String(Number(job.amt||5))?USD(job.amt||5)+' entered':'enter '+USD(job.amt||5))+' - check and tap Submit.');
  }

  // ---------------- Betr
  async function betr(job){
    const BL={points:'points',rebounds:'rebounds',assists:'assists',threes_made:'3pt made',pra:'pts+reb+ast',pts_reb:'pts+reb',pts_ast:'pts+ast',reb_ast:'reb+ast',steals:'steals',blocks:'blocks',stocks:'stl+blk',turnovers:'turnovers',fantasy_score:'fantasy points'};
    await waitFor(()=>document.body&&document.body.innerText.length>200,40000);await sleep(800);
    // CLEAR the lineup: the "Wins up to" bar opens the pick slip; its trash icon (top right) empties it
    const bar=()=>leafRe(document,/^Wins up to/i)[0];
    if(bar()){toast('clearing the old picks…');tap(bar());
      await waitFor(()=>location.pathname.indexOf('pick-slip')>=0,6000);await sleep(1200);
      const ch=leafRe(document,/^Remove$/i)[0];if(ch){tap(ch);await sleep(800)}   // "Projection types have changed" box
      const top=()=>[...document.querySelectorAll('svg')].filter(s=>{const r=s.getBoundingClientRect();return r.width>0&&r.y<90}).sort((a,b)=>b.getBoundingClientRect().x-a.getBoundingClientRect().x);
      const trash=top()[0];if(trash){tap(trash.parentElement||trash);await sleep(900);
        const yes=await waitFor(()=>leafRe(document,/^(Yes|Remove all|Clear|Clear all|Delete|Confirm|Remove)$/i)[0],3000);if(yes){tap(yes);await sleep(900)}}
      if(location.pathname.indexOf('pick-slip')>=0){history.back();await sleep(1500)}
      await waitFor(()=>!bar(),4000);
      if(bar()){toast('Could not empty the Betr lineup - clear it, then switch tabs and back',false);return}}
    const goSearch=async()=>{if(location.pathname.indexOf('FantasySearch')<0){const s=leaves(document,'Search')[0];if(s){tap(s);await sleep(1500)}}return await waitFor(()=>document.querySelector('input[placeholder="Search"]'),15000)};
    const blocks=()=>{const out=[];for(const e of leaves(document,'More')){let a=e;for(let i=0;i<10&&a.parentElement;i++){a=a.parentElement;const t=T(a.innerText);if(!/^more( less)?$/.test(t)){out.push({t,el:a,more:e});break}}}return out};
    const setv=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;const res=[];
    for(const L of job.legs){
      toast('adding '+L.p+'…');
      const label=BL[L.pr]||T(L.pr),ln=Number(L.l)%1===0?Number(L.l).toFixed(1):lineStr(L.l),want=L.d==='u'?'less':'more';   // Betr writes whole lines as "5.0"
      const inp=await goSearch();if(!inp){res.push('MISS '+L.p+' (search did not open)');continue}
      const parts=N(L.p).replace(/\b(jr|sr|ii|iii|iv)\.?$/,'').trim().split(' ');const last=parts[parts.length-1],fi=parts[0].charAt(0);
      inp.focus();setv.call(inp,last);inp.dispatchEvent(new Event('input',{bubbles:true}));await sleep(2200);
      const row=[...document.querySelectorAll('body *')].find(e=>e.children.length===0&&(()=>{const t=N(e.textContent);return t.startsWith(fi+'. ')&&t.includes(last)})());
      if(!row){res.push('MISS '+L.p+' (not on Betr)');continue}
      tap(row);
      const okp=await waitFor(()=>blocks().some(x=>/^[0-9]/.test(x.t))?true:null,12000);await sleep(600);if(!okp){res.push('MISS '+L.p+' (no projections)');history.back();await sleep(1500);continue}
      let b=blocks().find(x=>x.t.startsWith(ln+' '+label+' more'));
      if(!b){const any=blocks().find(x=>x.t.replace(/^[0-9.]+ /,'').startsWith(label+' more'));
        if(any){let c=any.el;for(let i=0;i<4&&c.parentElement;i++){c=c.parentElement;const chip=[...c.querySelectorAll('*')].find(e=>e.children.length===0&&T(e.textContent)===ln);if(chip){tap(chip);await sleep(1200);break}}
          b=blocks().find(x=>x.t.startsWith(ln+' '+label+' more'))}}
      if(!b){res.push('MISS '+L.p+' '+ln+' '+label+' (line not offered)');history.back();await sleep(1500);continue}
      const btn=want==='more'?b.more:[...b.el.querySelectorAll('*')].find(e=>e.children.length===0&&T(e.textContent)==='less');
      if(!btn){res.push('MISS '+L.p+' '+ln+' '+label+' (Less not offered)');history.back();await sleep(1500);continue}
      tap(btn);res.push('ok');await sleep(900);history.back();await sleep(1500);
    }
    // STAKE + PERFECT / FLEX: open the pick slip, pick the tab, type the amount (Betr's entry box takes key presses)
    if(bar()){tap(bar());await waitFor(()=>location.pathname.indexOf('pick-slip')>=0,6000);await sleep(1500);
      const ch2=leafRe(document,/^Remove$/i)[0];if(ch2&&/Projection types/i.test(document.body.innerText)){/* leave the changed-projection box to the owner */}
      const tab=leaves(document,job.mode==='flex'?'Flex':'Perfect')[0];if(tab){tap(tab);await sleep(900)}
      const box=[...document.querySelectorAll('input')].find(x=>vis(x)&&x.inputMode==='decimal');
      if(box){box.focus();const key=k=>{box.dispatchEvent(new KeyboardEvent('keydown',{key:k,code:k==='Backspace'?'Backspace':(k==='.'?'Period':'Digit'+k),bubbles:true,cancelable:true}));box.dispatchEvent(new KeyboardEvent('keyup',{key:k,bubbles:true}))};
        for(let n=0;n<8;n++){key('Backspace');await sleep(80)}for(const c of String(job.amt||1)){key(c);await sleep(150)}await sleep(600)}
      const pe=leafRe(document,/^Place entry/i)[0];const ok=pe&&N(pe.textContent).replace(/[^0-9.]/g,'')===String(Number(job.amt||1));
      doneSet(res,'Betr '+(job.mode==='flex'?'FLEX':'PERFECT')+', '+(ok?USD(job.amt||1)+' entered':'enter '+USD(job.amt||1))+' - check and tap Place entry.');}
    else done(res,job.amt||1,'Open the lineup');
  }

  // ---------------- jobs: the AlphaDog page queues a slip for this app; this tab takes it while you are looking at it
  let busy=false;
  async function runJob(job){if(busy||!job||!job.legs)return;busy=true;
    try{toast('loading '+(job.n||'slip')+'…');await (APP==='underdog'?underdog(job):APP==='fliff'?fliff(job):betr(job))}catch(e){toast('error: '+e.message,false)}finally{busy=false}}
  function poll(){if(busy||document.visibilityState!=='visible')return;
    GM_xmlhttpRequest({method:'GET',url:API+'/job?app='+APP,headers:{'cache-control':'no-store'},timeout:8000,onload:r=>{try{const j=JSON.parse(r.responseText);if(j&&j.job)runJob(j.job)}catch(e){}}})}
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')poll()});
  window.addEventListener('focus',poll);
  setInterval(poll,2000);poll();
})();
`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";
    try {
      if (path === "/icon.png") { const bin = Uint8Array.from(atob(String(LOGO_B64).trim()), c => c.charCodeAt(0)); return new Response(bin, { headers: { "content-type": "image/png", "cache-control": "public, max-age=86400" } }); }
      if (path === "/health") return json({ ok: true, worker: "alphadog-v2-nba-place", version: VERSION, hyperdrive: !!env.HYPERDRIVE, mainui: !!env.MAINUI });
      if (path === "/filler.user.js") return new Response("// AlphaDog Filler moved: install it from the link at the bottom of your AlphaDog slips page.", { status: 410, headers: { "content-type": "text/plain" } });
      const m = path.match(/^\/([A-Za-z0-9_-]{8,64})(\/test)?(\/data|\/save|\/job|\/filler\.user\.js|\/manifest\.webmanifest)?$/);
      if (!m) return notFound();
      const token = m[1], test = !!m[2], sub = m[3] || "";
      const ok = await withPg(env, sql => tokenOk(sql, token));
      if (!ok) return notFound();
      if (sub === "/filler.user.js") return new Response(FILLER.replaceAll("{{ORIGIN}}", url.origin).replaceAll("{{HOST}}", url.host).replaceAll("{{TOKEN}}", token), { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "no-store" } });
      if (sub === "/job") return json(await jobRoute(env, request, url));
      const base = "/" + token + (test ? "/test" : "");
      const title = test ? "AlphaDog TEST slips" : "AlphaDog slips";
      if (sub === "/manifest.webmanifest") return new Response(JSON.stringify({ name: title, short_name: test ? "AD test" : "AD slips", start_url: base, scope: "/", display: "standalone",
        background_color: "#0e1116", theme_color: "#0e1116", icons: [{ src: "/icon.png", sizes: "192x192", type: "image/png", purpose: "any" }] }), { headers: { "content-type": "application/manifest+json", "cache-control": "no-store" } });
      if (sub === "/data") {
        try { return json(test ? await withPg(env, sql => testData(env, sql)) : await liveData(env)); } catch (e) { return json({ ok: false, error: String(e && e.message || e).slice(0, 200) }, 502); }
      }
      if (sub === "/save") {
        if (request.method !== "POST") return json({ ok: false, error: "POST only" }, 405);
        const body = await request.json().catch(() => null);
        try { return json(await saveSlips(env, test, body)); } catch (e) { return json({ ok: false, error: String(e && e.message || e).slice(0, 200) }, 500); }
      }
      return new Response(pageHtml(title, test ? "test" : "live", base), { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
    } catch (err) { return json({ ok: false, error: String(err && err.message || err).slice(0, 200) }, 500); }
  }
};
