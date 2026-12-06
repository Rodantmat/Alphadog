// ALPHADOG NBA PLACEMENT PAGE (owner 2026-12-05 20:18 PT): a clean, read-only copy of the owner's own slips for placing them fast. Same slips as his Slips screen
// (it asks the production main UI for them through a service binding - nothing here builds, saves or changes a slip), shown one card per slip with ONE tap
// per slip that opens the app with the legs filled in: PrizePicks (web link), Sleeper (app link, from the BlueStacks shortcut), Betr (web link), Underdog
// and Fliff (the AlphaDog Filler user script reads the legs from the link and taps them in on the app's own web page). He types the stake and submits.
// A leg whose game started or that changed on the app is swapped the same way his screen does (the strategy's own next legs, then the shared pool,
// or shrink / drop per strategy). /test is a temporary page with test slips from tomorrow's boards (nba_place.test_payload, built by
// nba/place_test_build.py) to check every link before real slips go out. Its only writes go to its own schema nba_place (token, test payload).
// DEPLOY NOTE: the deploy script redeploys a worker when THIS file changes - bump VERSION with any change.
import { withPg, q } from "./main_ui/common.js";
import LOGO_B64 from "./main_ui/client/logo.png.b64.txt";

const VERSION = "alphadog-v2-nba-place-v1.0.2";   // v1.0.2: Betr placed by the AlphaDog Filler (search -> player -> More/Less).   // v1.0.1: the Underdog Prediction flag no longer knocks out Betr / Fliff legs
const APP_ORDER = ["prizepicks", "betr", "underdog", "sleeper", "fliff"];
const APP_LABEL = { prizepicks: "PrizePicks", underdog: "Underdog", sleeper: "Sleeper", fliff: "Fliff", betr: "Betr" };
// leg-gone rule per honest strategy, exactly as the owner's Slips screen (nba/main_ui/client/slips.js.txt LEG_GONE_RULE); every other strategy subs
const LEG_GONE_RULE = { S7: "shrink", S8: "shrink", F6: "shrink", F7: "shrink", S9: "drop", S11: "drop", F10: "drop", NU6: "shrink", NF1: "shrink", NF2: "shrink", NF3: "shrink", NF4: "shrink",
  NF5: "shrink", NF6: "shrink", NF7: "shrink", NF8: "shrink", NF9: "shrink" };
const MAX_PER_GAME = { prizepicks: 2, underdog: 1, sleeper: 2, betr: 2, fliff: 1 };

const notFound = () => new Response("Not found", { status: 404, headers: { "content-type": "text/plain" } });
const json = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
async function tokenOk(sql, token) {
  if (!token) return false;
  const r = await q(sql, "SELECT v FROM nba_place.config WHERE k = 'token'", [], 6000);
  return !!(r[0] && String(r[0].v) === String(token));
}
const ruleOf = st => { const m = /^H_([A-Z]+\d+)_/.exec(String(st || "")); return (m && LEG_GONE_RULE[m[1]]) || "sub"; };
const sideOf = v => { const s = String(v || "").toLowerCase(); return s.startsWith("u") || s.startsWith("l") ? "u" : "o"; };
function changedOf(l) {
  if (l.ud_prediction && String(l.source_key) === "underdog") return "Prediction pick (no Flex)";   // only an Underdog leg (Betr / Fliff legs carry the Underdog row's flag too)
  if (String(l.source_key) === "prizepicks") return l.pp_now && l.pp_now !== "standard" ? ({ goblin: "now a goblin", demon: "now a demon", moved: "line moved", missing: "off the board" }[l.pp_now] || "changed") : null;
  const n = l.live_now; if (!n || n === "ok" || n === "adjusted") return null;
  return { moved: "line moved", missing: "off the board", side: "side not offered", mult_down: "multiplier down" }[n] || "changed";
}
function legOut(l) {
  return { id: String(l.board_row_id || l.final_board_row_id || ""), app: l.source_key, player: l.player_name, pid: String(l.mlb_player_id || l.player_id || ""), prop: l.canonical_prop_key,
    label: l.prop_label || l.canonical_prop_key, side: sideOf(l.selected_side), line: Number(l.line_value), team: l.team_abbr || null, opp: l.opponent_abbr || null, game: l.game_label || null,
    gpk: l.game_pk == null ? null : String(l.game_pk), tip: (l.link && l.link.tip_utc) || l.official_game_time_utc || null, ids: (l.link && l.link.ids) || null,
    lt: String(l.line_type || "regular"), odd: Number(l.is_goblin) === 1 || Number(l.is_demon) === 1, edge: Number(l.edge_0_100), hp: Number(l.hit_probability_0_100 || l.estimated_hit_probability_0_100) || null,
    adj: l.live_now === "adjusted", changed: changedOf(l), udp: !!l.ud_prediction };
}

// the owner's slips, straight from production: the main UI's own Slips-screen route (same build, same live leg check, same cache)
async function productionSlips(env) {
  if (!env.MAINUI) throw new Error("main UI binding missing");
  const r = await env.MAINUI.fetch("https://main-ui/api/slips/high-hit", { method: "POST", headers: { "content-type": "application/json" }, body: "{}" });
  if (!r.ok) throw new Error("main UI HTTP " + r.status);
  const j = await r.json();
  if (!j || j.ok === false) throw new Error((j && j.error) || "main UI answered no slips");
  const slate = j.slate || {};
  const live = String(j.source || "") === "live" || String(slate.mode || "") === "live";
  const slips = (j.generated_slips || []).filter(s => s.play_usd != null && !s.result).map((s, i) => ({
    i, app: s.source_key, title: s.structure_label || s.slip_type, mode: s.entry_mode, size: s.slip_size, stake: Number(s.play_usd), strategy: s.strategy || null, rule: ruleOf(s.strategy),
    track: s.track_label || null, mult: s.estimated_multiplier == null ? null : Number(s.estimated_multiplier), place_by: s.place_by_pt || null, next: Array.isArray(s.next_ranked) ? s.next_ranked.map(String) : [],
    legs: (s.legs || []).map(legOut) }));
  const pool = (j.backup_pool || []).map(legOut);
  return { ok: true, version: VERSION, kind: "live", live, slate: slate.date || null, built: j.snapshot ? (j.snapshot.built_pt || null) : null, checked_at: new Date().toISOString(),
    order: APP_ORDER, labels: APP_LABEL, max_per_game: MAX_PER_GAME, slips, pool, note: live ? null : ("No live slips for today yet" + (slate.date ? " (" + slate.date + ")" : "") + ".") };
}
async function testSlips(sql) {
  const r = await q(sql, "SELECT payload, to_char(built_at AT TIME ZONE 'America/Los_Angeles', 'Mon DD FMHH12:MI AM') t, slate_date::text d FROM nba_place.test_payload ORDER BY id DESC LIMIT 1", [], 8000);
  if (!r.length) return { ok: true, version: VERSION, kind: "test", live: true, slips: [], pool: [], order: APP_ORDER, labels: APP_LABEL, max_per_game: MAX_PER_GAME, note: "No test slips built yet." };
  const p = typeof r[0].payload === "string" ? JSON.parse(r[0].payload) : r[0].payload;
  return { ok: true, version: VERSION, kind: "test", live: true, slate: r[0].d, built: r[0].t, checked_at: new Date().toISOString(), order: APP_ORDER, labels: APP_LABEL, max_per_game: MAX_PER_GAME,
    slips: p.slips || [], pool: p.pool || [], note: p.note || null, board_notes: p.board_notes || null };
}

const HEAD = `<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><link rel="icon" type="image/png" href="/icon.png"><link rel="apple-touch-icon" href="/icon.png"><meta name="theme-color" content="#0e1116"><meta name="mobile-web-app-capable" content="yes">`;
const PAGE = `<!doctype html><html lang="en"><head>${HEAD}<title>{{TITLE}}</title><link rel="manifest" href="{{BASE}}/manifest.webmanifest">
<style>
:root{--bg:#0e1116;--card:#171c24;--ink:#e8edf3;--mut:#8b97a6;--ok:#38c172;--bad:#ef4d4d;--line:#252c37;--acc:#6aa9ff;--warn:#f0b429}
*{box-sizing:border-box}body{margin:0 auto;background:var(--bg);color:var(--ink);font:15px/1.4 -apple-system,system-ui,Segoe UI,Roboto,sans-serif;padding:14px;max-width:680px}
.top{display:flex;align-items:center;gap:10px;margin:2px 0 10px}.top h1{font-size:18px;margin:0;flex:1}.top button{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:8px 12px;font-size:14px}
.meta{color:var(--mut);font-size:12.5px;margin:0 0 10px}.test{background:#3a2a07;color:var(--warn);border-radius:10px;padding:8px 12px;margin:0 0 12px;font-size:13px}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 4px}.tab{background:var(--card);border:1px solid var(--line);color:var(--ink);border-radius:999px;padding:6px 12px;font-size:13px}.tab.on{background:var(--acc);color:#081120;border-color:var(--acc);font-weight:700}
h2{font-size:14px;margin:18px 0 6px;color:var(--mut);text-transform:uppercase;letter-spacing:.05em}
.slip{background:var(--card);border-radius:14px;padding:12px 14px;margin:10px 0;border:1px solid var(--line)}.slip.done{opacity:.45}
.hd{display:flex;align-items:center;gap:8px}.hd .t{font-weight:700;flex:1}.stake{background:#1f2a1f;color:var(--ok);border-radius:999px;padding:3px 10px;font-weight:800;font-size:14px;white-space:nowrap}
.go{display:block;text-align:center;background:var(--acc);color:#081120;font-weight:800;border-radius:11px;padding:12px;margin:10px 0 4px;text-decoration:none;font-size:16px}
.go.off{background:var(--line);color:var(--mut);pointer-events:none}.hint{color:var(--mut);font-size:12px;text-align:center}
.leg{display:flex;gap:10px;align-items:flex-start;padding:7px 0;border-top:1px solid var(--line)}.leg:first-of-type{border-top:0}.leg input{width:20px;height:20px;margin-top:2px;flex:none}
.leg .w{flex:1}.leg b{font-weight:650}.sub{color:var(--mut);font-size:12.5px}.flag{color:var(--bad);font-size:12px}.sb{color:var(--warn);font-size:12px;font-weight:700}.x{text-decoration:line-through;opacity:.5}
.mark{background:none;border:1px solid var(--line);color:var(--mut);border-radius:8px;padding:4px 8px;font-size:12px}
.spin{display:flex;gap:10px;align-items:center;color:var(--mut);padding:24px 0}.dot{width:16px;height:16px;border:3px solid var(--line);border-top-color:var(--acc);border-radius:50%;animation:r .8s linear infinite}@keyframes r{to{transform:rotate(360deg)}}
</style></head><body><div class="top"><img src="/icon.png" width="32" height="32" style="border-radius:8px" alt=""><h1>{{TITLE}}</h1><button id="rf">Refresh</button></div>
<div id="app"><div class="spin"><div class="dot"></div><span>Loading your slips and checking every leg…</span></div></div>
<script>
const KIND='{{KIND}}',BASE='{{BASE}}';
const $=s=>document.querySelector(s);const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const DL=String.fromCharCode(36);const money=v=>v==null?'':DL+Number(v).toFixed(2);
const tipFmt=t=>{if(!t)return'';const d=new Date(t);return isNaN(d)?'':d.toLocaleTimeString([],{hour:'numeric',minute:'2-digit'})};
const PROP={points:'Points',rebounds:'Rebounds',assists:'Assists',threes_made:'3-Pointers Made',pra:'Pts+Rebs+Asts',pts_reb:'Pts+Rebs',pts_ast:'Pts+Asts',reb_ast:'Rebs+Asts',steals:'Steals',blocks:'Blocks',stocks:'Blks+Stls',turnovers:'Turnovers',fantasy_score:'Fantasy Score',fga:'FG Attempted',fg3a:'3PT Attempted',double_double:'Double-Double'};
const propName=l=>PROP[l.prop]||String(l.label||l.prop||'').replace(/_/g,' ');
let D=null,TAB=null;const DONE=new Set(JSON.parse(localStorage.getItem('adp_done_'+KIND)||'[]'));
function started(l){const t=l.tip?Date.parse(l.tip):NaN;return Number.isFinite(t)&&t<=Date.now()}
function alive(s){return s.legs.filter(l=>!l.dropped)}
function gk(l){return l.gpk?('g'+l.gpk):[l.team||'',l.opp||''].sort().join('-')}
function legal(s,c,removed){const k=alive(s);if(c.app!==s.app||c.used||started(c)||c.changed)return false;
  if(removed&&c.side!==removed.side)return false;
  if(s.app==='prizepicks'&&(c.odd||c.lt!=='regular'))return false;
  if(s.app==='underdog'&&s.mode==='flex'&&c.udp)return false;
  if(k.some(x=>x.player===c.player||(c.pid&&x.pid===c.pid)))return false;
  for(const t of D.slips)for(const x of t.legs)if(!x.dropped&&x.player===c.player&&x.side!==c.side)return false;
  if(k.filter(x=>gk(x)===gk(c)).length>=((D.max_per_game||{})[s.app]||2))return false;
  const tm=new Set(k.map(x=>x.team||gk(x)));tm.add(c.team||gk(c));return k.length+1<2||tm.size>=2}
function pickSub(s,removed){if(s.rule==='drop'){s.drop=true;return null}if(s.rule==='shrink')return null;
  const P=D.pool;for(const id of (s.next||[])){const c=P.find(x=>x.id===id);if(c&&legal(s,c,removed))return c}
  let best=null;for(const c of P){if(!legal(s,c,removed))continue;if(!best||(c.edge||-999)>(best.edge||-999))best=c}return best}
function dropLeg(s,l,why){if(l.dropped)return;l.dropped=true;l.why=why;const c=pickSub(s,l);if(c){c.used=true;const n=Object.assign({},c,{sub:true,subFor:l.player});l.subIn=n;s.legs.push(n)}if(alive(s).length<2)s.drop=true;s.changedSlip=true}
function restore(s,l){l.dropped=false;l.why=null;if(l.subIn){const i=s.legs.indexOf(l.subIn);if(i>=0)s.legs.splice(i,1);const p=D.pool.find(x=>x.id===l.subIn.id);if(p)p.used=false;l.subIn=null}s.drop=false}
function sweep(){if(!D.live)return;for(const s of D.slips)for(let i=0;i<s.legs.length;i++){const l=s.legs[i];if(!l.dropped&&(started(l)||l.changed))dropLeg(s,l,started(l)?'game started':l.changed)}}
function b64u(o){return btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'')}
function link(s){const L=alive(s);if(L.length<2)return null;
  if(s.app==='prizepicks'){if(L.some(l=>!(l.ids&&l.ids.projection_id)))return null;return 'https://app.prizepicks.com/board?projections='+L.map(l=>l.ids.projection_id+'-'+l.side+'-'+l.line).join(',')}
  if(s.app==='sleeper'){if(L.some(l=>!(l.ids&&l.ids.line_id)))return null;return 'https://sleeper.onelink.me/GF91?deep_link_value=entry_prefill&af_dp=sleeper://&deep_link_sub1='+L.map(l=>l.ids.line_id).join(',')}
  const fill={a:s.app,k:KIND,n:s.title,amt:s.stake,mode:s.mode,legs:L.map(l=>({p:l.player,pr:l.prop,l:l.line,d:l.side,t:l.team}))};
  if(s.app==='betr')return 'https://picks.betr.app/picks/home/lobby#adfill='+b64u(fill);   // Betr's own referral link only pre-fills in the phone app, not on the web (tested 2026-12-05)
  if(s.app==='underdog')return 'https://app.underdogsports.com/pick-em/higher-lower/all/NBA#adfill='+b64u(fill);
  if(s.app==='fliff')return 'https://sports.getfliff.com/#adfill='+b64u(fill);
  return null}
const HOW={prizepicks:'Opens PrizePicks with the picks in. Enter the stake, submit.',sleeper:'Opens the Sleeper app with the picks in. Enter the stake, submit.',betr:'Opens Betr; the AlphaDog Filler taps the picks in. Enter the stake, submit.',
  underdog:'Opens Underdog; the AlphaDog Filler taps the picks in. Choose Flex/Power, enter the stake, submit.',fliff:'Opens Fliff; the AlphaDog Filler taps the picks in. Enter the stake, submit.'};
function slipHtml(s){const si=D.slips.indexOf(s);if(s.drop)return '<div class="slip done" id="s'+si+'"><div class="hd"><span class="t">'+esc(s.title)+'</span></div><div class="flag">Not played: a leg is gone and this strategy drops the slip (or fewer than 2 legs left).</div></div>';
  const u=link(s),done=DONE.has(s.key);const L=alive(s);
  let h='<div class="slip'+(done?' done':'')+'" id="s'+si+'"><div class="hd"><span class="t">'+esc(D.labels[s.app]||s.app)+' · '+esc(L.length+'-pick ')+esc(s.mode==='flex'?'Flex':(s.mode==='power'?(s.app==='sleeper'||s.app==='fliff'?'Max':'Power'):String(s.mode||'')))+'</span><span class="stake">'+money(s.stake)+'</span></div>';
  if(s.mult)h+='<div class="sub">'+esc(s.title||'')+(s.mult?' · about '+Number(s.mult).toFixed(2)+'x':'')+(s.place_by?' · place by '+esc(s.place_by):'')+'</div>';
  h+=u?'<a class="go" href="'+esc(u)+'" target="_blank" rel="noopener" data-k="'+esc(s.key)+'">Open in '+esc(D.labels[s.app]||s.app)+' ›</a><div class="hint">'+esc(HOW[s.app]||'')+'</div>':'<span class="go off">No link: add these legs by hand</span>';
  s.legs.forEach((l,li)=>{h+='<label class="leg"><input type="checkbox" data-si="'+si+'" data-li="'+li+'"'+(l.dropped?'':' checked')+'><div class="w'+(l.dropped?' x':'')+'"><b>'+esc(l.player)+'</b> · '+(l.side==='u'?'Under':'Over')+' '+esc(l.line)+' '+esc(propName(l))+(l.sub?' <span class="sb">SUB for '+esc(l.subFor)+'</span>':'')+(l.adj?' <span class="sb">LINE MOVED (kept, better)</span>':'')+'<div class="sub">'+esc(l.game||[l.team,l.opp].filter(Boolean).join(' vs '))+(l.tip?' · '+esc(tipFmt(l.tip)):'')+'</div>'+(l.dropped&&l.why?'<div class="flag">'+esc(l.why)+'</div>':'')+'</div></label>'});
  h+='<div style="text-align:right;margin-top:6px"><button class="mark" data-k="'+esc(s.key)+'">'+(done?'Placed ✓ (undo)':'Mark placed')+'</button></div>';
  return h+'</div>'}
function draw(){const apps=D.order.filter(a=>D.slips.some(s=>s.app===a));if(!TAB||!apps.includes(TAB))TAB=apps[0]||null;
  let h='';if(KIND==='test')h+='<div class="test">TEST PAGE - test slips from tomorrow\\'s boards to check every link. Do not submit them unless you want to.</div>';
  h+='<p class="meta">'+(D.slate?'Slate '+esc(D.slate)+' · ':'')+(D.built?'built '+esc(D.built)+' · ':'')+'checked '+esc(new Date(D.checked_at).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}))+'</p>';
  if(D.note)h+='<p class="meta">'+esc(D.note)+'</p>';if(D.board_notes)h+='<p class="meta">'+esc(D.board_notes)+'</p>';
  if(!apps.length){h+='<p class="meta" style="margin-top:20px">No slips to place right now.</p>';$('#app').innerHTML=h;return}
  h+='<div class="tabs">'+apps.map(a=>{const n=D.slips.filter(s=>s.app===a&&!s.drop).length,d=D.slips.filter(s=>s.app===a&&DONE.has(s.key)).length;return '<button class="tab'+(a===TAB?' on':'')+'" data-a="'+a+'">'+esc(D.labels[a])+' '+d+'/'+n+'</button>'}).join('')+'</div>';
  for(const s of D.slips.filter(s=>s.app===TAB))h+=slipHtml(s);
  $('#app').innerHTML=h}
document.addEventListener('click',e=>{const t=e.target;if(!t)return;
  if(t.classList.contains('tab')){TAB=t.dataset.a;draw();return}
  if(t.classList.contains('mark')){const k=t.dataset.k;DONE.has(k)?DONE.delete(k):DONE.add(k);localStorage.setItem('adp_done_'+KIND,JSON.stringify([...DONE]));draw();return}
  if(t.classList.contains('go')){const k=t.dataset.k;if(k&&!DONE.has(k)){DONE.add(k);localStorage.setItem('adp_done_'+KIND,JSON.stringify([...DONE]));setTimeout(draw,400)}}});
document.addEventListener('change',e=>{const t=e.target;if(!t||t.dataset.si==null)return;const s=D.slips[+t.dataset.si],l=s.legs[+t.dataset.li];if(t.checked)restore(s,l);else dropLeg(s,l,'you removed it');draw()});
function load(){fetch(BASE+'/data',{cache:'no-store'}).then(r=>r.ok?r.json():r.text().then(x=>Promise.reject(x.slice(0,160)))).then(d=>{if(!d.ok)throw d.error||'error';
  d.slips.forEach(s=>{s.key=(d.slate||'')+'|'+s.app+'|'+(s.strategy||s.title)+'|'+s.i});D=d;sweep();draw()}).catch(e=>{$('#app').innerHTML='<p class="flag">Could not load ('+esc(e)+'). Tap Refresh.</p>'})}
$('#rf').onclick=()=>{$('#app').innerHTML='<div class="spin"><div class="dot"></div><span>Refreshing…</span></div>';load()};
setInterval(()=>{if(D){sweep();if(!document.querySelector('.leg input:focus'))draw()}},60000);
load();
</script></body></html>`;

const FILLER = `// ==UserScript==
// @name         AlphaDog Filler
// @namespace    alphadog
// @version      1.0.1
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
  async function waitFor(fn,ms){const t0=Date.now();while(Date.now()-t0<ms){try{const v=fn();if(v)return v}catch(e){}await sleep(400)}return null}

  async function underdog(){
    toast('loading Underdog…');
    const inp=await waitFor(()=>document.querySelector('input[placeholder*="Find" i],input[placeholder*="Search" i]'),30000);
    if(!inp){toast('Underdog board did not load - open the NBA Pick\\'em board and tap the link again',false);return}
    await sleep(1500);
    const setv=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;const res=[];
    for(const L of job.legs){
      setv.call(inp,L.p);inp.dispatchEvent(new Event('input',{bubbles:true}));await sleep(1800);
      const words=L.d==='u'?['Under','Lower']:['Over','Higher'];const al=ALIAS[L.pr]||[N(L.pr)];let hit=null;
      for(const w of words){for(const lf of leaves(document,w)){let a=lf;for(let i=0;i<12&&a.parentElement;i++){a=a.parentElement;const t=N(a.innerText);
        const cnt=(t.match(new RegExp('\\\\b'+N(w)+'\\\\b','g'))||[]).length;if(cnt>1)break;
        if(t.includes(N(L.p))&&(' '+t+' ').includes(' '+lineStr(L.l)+' ')&&al.some(x=>t.includes(N(x)))){hit=lf;break}}if(hit)break}if(hit)break}
      if(hit){tap(hit);res.push('ok');await sleep(700)}else res.push('MISS '+L.p+' '+(L.d==='u'?'Under':'Over')+' '+L.l+' '+L.pr);
    }
    setv.call(inp,'');inp.dispatchEvent(new Event('input',{bubbles:true}));
    const miss=res.filter(x=>x!=='ok');
    toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not found:\\n'+miss.map(x=>x.slice(5)).join('\\n')):('All '+res.length+' picks added. Choose '+(job.mode==='flex'?'FLEX':'POWER')+', enter $'+Number(job.amt||1).toFixed(2)+', submit.'),!miss.length);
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
    toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not added:\\n'+miss.map(x=>x.slice(5)).join('\\n')):('All '+res.length+' picks added. Open the cart, enter $'+Number(job.amt||5).toFixed(2)+', submit.'),!miss.length);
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
    const miss=res.filter(x=>x!=='ok');toast(miss.length?('Added '+(res.length-miss.length)+'/'+res.length+'. Not added:\\n'+miss.map(x=>x.slice(5)).join('\\n')):('All '+res.length+' picks added. Open the lineup, enter 
  }
  const run=()=>{const h=location.hostname;(h.includes('underdog')?underdog():h.includes('fliff')?fliff():h.includes('betr')?betr():Promise.resolve()).catch(e=>toast('error: '+e.message,false))};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run);else run();
})();
`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";
    try {
      if (path === "/icon.png") { const bin = Uint8Array.from(atob(String(LOGO_B64).trim()), c => c.charCodeAt(0)); return new Response(bin, { headers: { "content-type": "image/png", "cache-control": "public, max-age=86400" } }); }
      if (path === "/health") return json({ ok: true, worker: "alphadog-v2-nba-place", version: VERSION, hyperdrive: !!env.HYPERDRIVE, mainui: !!env.MAINUI });
      if (path === "/filler.user.js") return new Response(FILLER.replaceAll("{{ORIGIN}}", url.origin), { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "no-store" } });
      const m = path.match(/^\/([A-Za-z0-9_-]{8,64})(\/test)?(\/data|\/manifest\.webmanifest)?$/);
      if (!m) return notFound();
      const token = m[1], test = !!m[2], sub = m[3] || "";
      const ok = await withPg(env, sql => tokenOk(sql, token));
      if (!ok) return notFound();
      const base = "/" + token + (test ? "/test" : "");
      const title = test ? "AlphaDog TEST slips" : "AlphaDog slips";
      if (sub === "/manifest.webmanifest") return new Response(JSON.stringify({ name: title, short_name: test ? "AD test" : "AD slips", start_url: base, scope: "/", display: "standalone",
        background_color: "#0e1116", theme_color: "#0e1116", icons: [{ src: "/icon.png", sizes: "192x192", type: "image/png", purpose: "any" }] }), { headers: { "content-type": "application/manifest+json", "cache-control": "no-store" } });
      if (sub === "/data") {
        if (test) return json(await withPg(env, sql => testSlips(sql)));
        try { return json(await productionSlips(env)); } catch (e) { return json({ ok: false, error: String(e && e.message || e).slice(0, 200) }, 502); }
      }
      return new Response(PAGE.replaceAll("{{TITLE}}", title).replaceAll("{{KIND}}", test ? "test" : "live").replaceAll("{{BASE}}", base),
        { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
    } catch (err) { return json({ ok: false, error: String(err && err.message || err).slice(0, 200) }, 500); }
  }
};
+Number(job.amt||1).toFixed(2)+', submit.'),!miss.length);
  }
  const run=()=>{const h=location.hostname;(h.includes('underdog')?underdog():h.includes('fliff')?fliff():h.includes('betr')?betr():Promise.resolve()).catch(e=>toast('error: '+e.message,false))};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run);else run();
})();
`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";
    try {
      if (path === "/icon.png") { const bin = Uint8Array.from(atob(String(LOGO_B64).trim()), c => c.charCodeAt(0)); return new Response(bin, { headers: { "content-type": "image/png", "cache-control": "public, max-age=86400" } }); }
      if (path === "/health") return json({ ok: true, worker: "alphadog-v2-nba-place", version: VERSION, hyperdrive: !!env.HYPERDRIVE, mainui: !!env.MAINUI });
      if (path === "/filler.user.js") return new Response(FILLER.replaceAll("{{ORIGIN}}", url.origin), { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "no-store" } });
      const m = path.match(/^\/([A-Za-z0-9_-]{8,64})(\/test)?(\/data|\/manifest\.webmanifest)?$/);
      if (!m) return notFound();
      const token = m[1], test = !!m[2], sub = m[3] || "";
      const ok = await withPg(env, sql => tokenOk(sql, token));
      if (!ok) return notFound();
      const base = "/" + token + (test ? "/test" : "");
      const title = test ? "AlphaDog TEST slips" : "AlphaDog slips";
      if (sub === "/manifest.webmanifest") return new Response(JSON.stringify({ name: title, short_name: test ? "AD test" : "AD slips", start_url: base, scope: "/", display: "standalone",
        background_color: "#0e1116", theme_color: "#0e1116", icons: [{ src: "/icon.png", sizes: "192x192", type: "image/png", purpose: "any" }] }), { headers: { "content-type": "application/manifest+json", "cache-control": "no-store" } });
      if (sub === "/data") {
        if (test) return json(await withPg(env, sql => testSlips(sql)));
        try { return json(await productionSlips(env)); } catch (e) { return json({ ok: false, error: String(e && e.message || e).slice(0, 200) }, 502); }
      }
      return new Response(PAGE.replaceAll("{{TITLE}}", title).replaceAll("{{KIND}}", test ? "test" : "live").replaceAll("{{BASE}}", base),
        { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
    } catch (err) { return json({ ok: false, error: String(err && err.message || err).slice(0, 200) }, 500); }
  }
};
