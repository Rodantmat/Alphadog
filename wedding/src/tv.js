export const tvPage = names => String.raw`<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${names} · TV</title><link href="https://fonts.googleapis.com/css2?family=Yeseva+One&family=Figtree:wght@500;600&display=swap" rel="stylesheet">
<style>html,body{margin:0;height:100%;background:#0b241b;color:#fff;overflow:hidden;font:500 2.6vh Figtree,sans-serif;cursor:none}.s{position:fixed;inset:0;opacity:0;transition:opacity 1.4s}.s.on{opacity:1}.b{position:absolute;inset:-6vh;background-size:cover;background-position:center;filter:blur(4vh) brightness(.45)}.s img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}.s img.fill{object-fit:cover}
footer{position:fixed;left:4vw;right:4vw;bottom:3.4vh;display:flex;justify-content:space-between;gap:4vw;align-items:baseline;text-shadow:0 .2vh 1vh #000}#u{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#h{white-space:nowrap}#e{position:fixed;inset:0;display:grid;place-content:center;text-align:center}#e h1{font:400 11vh "Yeseva One",serif;margin:0 0 2vh}#e p{font-size:4vh;margin:0}video{position:fixed;width:1px;height:1px;opacity:.01}</style></head><body>
<div class="s"><div class="b"></div><img alt=""></div><div class="s"><div class="b"></div><img alt=""></div><div id="e"><h1>${names}</h1><p id="ep"></p></div><footer><span id="u"></span><span id="h"></span></footer><video id="v" muted playsinline loop></video>
<script>
const HOLD=9000,$=i=>document.getElementById(i),S=[...document.querySelectorAll(".s")];let KEY=decodeURIComponent(location.pathname.split("/")[2]||"");
try{KEY=KEY||localStorage.getItem("wallword")||(prompt("Type the wall word")||"").trim().toLowerCase();localStorage.setItem("wallword",KEY)}catch{}let items=[],shown={},cur=0,last=null,ready=false;
async function load(){try{const r=await fetch("/api/wall?k="+encodeURIComponent(KEY),{cache:"no-store"});if(r.status===403){try{localStorage.removeItem("wallword")}catch{}return}if(!r.ok)return;const d=await r.json();items=d.items;fresh(items);const t=d.hint||"";$("h").textContent=items.length?t:"";$("ep").textContent=t;if(!ready){ready=true}}catch{}}
// play the server's order (it holds the mix); photos that just arrived jump in every other turn
let pos=0,queue=[],known=null,jumped=false;
function fresh(list){const ids=new Set(list.map(x=>x.id));if(known){for(const x of list)if(!known.has(x.id)&&!queue.some(q=>q.id===x.id))queue.push(x)}known=ids;queue=queue.filter(q=>ids.has(q.id))}
function next(){if(!items.length)return null;if(queue.length&&!jumped){jumped=true;return queue.shift()}jumped=false;let it=items[pos++%items.length];if(it.id===last&&items.length>1)it=items[pos++%items.length];return it}
async function step(){const it=next();if(!it){S.forEach(s=>s.classList.remove("on"));$("e").hidden=false;$("e").style.display="";$("u").textContent="";return setTimeout(step,4000)}
 const n=S[1-cur],im=n.querySelector("img"),src="/w/"+it.id;if(it.id===last&&S[cur].classList.contains("on"))return setTimeout(step,4000);
 const ok=await new Promise(r=>{const p=new Image();p.onload=()=>r(1);p.onerror=()=>r(0);p.src=src;setTimeout(()=>r(0),2e4)});if(!ok)return setTimeout(step,1500);
 im.src=src;n.querySelector(".b").style.backgroundImage="url("+src+")";n.classList.add("on");S[cur].classList.remove("on");cur=1-cur;last=it.id;$("e").style.display="none";$("u").textContent=it.user?"Photo: "+it.user:"";im.className=it.fill?"fill":"";setTimeout(step,HOLD)}
load().then(step);setInterval(load,30e3);setInterval(()=>{if(navigator.onLine)fetch(location.pathname,{method:"HEAD"}).then(r=>r.ok&&location.reload()).catch(()=>{})},6*36e5);
// stop the stick from going to sleep
const lock=async()=>{try{await navigator.wakeLock.request("screen")}catch{}};lock();document.addEventListener("visibilitychange",()=>document.visibilityState==="visible"&&lock());
try{const c=document.createElement("canvas");c.width=c.height=16;const x=c.getContext("2d");setInterval(()=>{x.fillStyle=Date.now()%2?"#000":"#010101";x.fillRect(0,0,16,16)},1000);$("v").srcObject=c.captureStream(1);$("v").play().catch(()=>{})}catch{}
document.addEventListener("click",()=>{lock();document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen().catch(()=>{})});
document.addEventListener("keydown",e=>{if(e.key==="Enter")document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen().catch(()=>{})});
</script></body></html>`;
