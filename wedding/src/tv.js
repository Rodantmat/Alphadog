export const tvPage = names => String.raw`<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${names} · TV</title><link href="https://fonts.googleapis.com/css2?family=Yeseva+One&family=Figtree:wght@500;600&display=swap" rel="stylesheet">
<style>html,body{margin:0;height:100%;background:#0b241b;color:#fff;overflow:hidden;font:500 2.6vh Figtree,sans-serif;cursor:none}.s{position:fixed;inset:0;opacity:0;transition:opacity 1.4s}.s.on{opacity:1}.b{position:absolute;inset:-6vh;background-size:cover;background-position:center;filter:blur(4vh) brightness(.45)}.s img{position:absolute;inset:0;margin:auto;max-width:94vw;max-height:86vh;top:-6vh;object-fit:contain;border-radius:1vh}
footer{position:fixed;left:4vw;right:4vw;bottom:3.4vh;display:flex;justify-content:space-between;gap:4vw;align-items:baseline;text-shadow:0 .2vh 1vh #000}#u{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#h{white-space:nowrap}#e{position:fixed;inset:0;display:grid;place-content:center;text-align:center}#e h1{font:400 11vh "Yeseva One",serif;margin:0 0 2vh}#e p{font-size:4vh;margin:0}video{position:fixed;width:1px;height:1px;opacity:.01}</style></head><body>
<div class="s"><div class="b"></div><img alt=""></div><div class="s"><div class="b"></div><img alt=""></div><div id="e"><h1>${names}</h1><p id="ep"></p></div><footer><span id="u"></span><span id="h"></span></footer><video id="v" muted playsinline loop></video>
<script>
const HOLD=9000,$=i=>document.getElementById(i),S=[...document.querySelectorAll(".s")];let items=[],shown={},cur=0,last=null,ready=false;
async function load(){try{const r=await fetch("/api/wall",{cache:"no-store"});if(!r.ok)return;const d=await r.json();items=d.items;const t=d.account?"Tag @"+d.account+" to be on this screen":"";$("h").textContent=items.length?t:"";$("ep").textContent=t;if(!ready){ready=true}}catch{}}
// a photo never shown before goes next (newest first); after that, whichever has waited longest
function next(){const f=items.filter(x=>!shown[x.id]);if(f.length)return f[f.length-1];return [...items].filter(x=>x.id!==last||items.length===1).sort((a,b)=>shown[a.id]-shown[b.id])[0]}
let seq=1;async function step(){const it=next();if(!it){S.forEach(s=>s.classList.remove("on"));$("e").hidden=false;$("e").style.display="";$("u").textContent="";return setTimeout(step,4000)}
 const n=S[1-cur],im=n.querySelector("img"),src="/w/"+it.id;shown[it.id]=seq++;if(it.id===last&&S[cur].classList.contains("on"))return setTimeout(step,4000);
 const ok=await new Promise(r=>{const p=new Image();p.onload=()=>r(1);p.onerror=()=>r(0);p.src=src;setTimeout(()=>r(0),2e4)});if(!ok)return setTimeout(step,1500);
 im.src=src;n.querySelector(".b").style.backgroundImage="url("+src+")";n.classList.add("on");S[cur].classList.remove("on");cur=1-cur;last=it.id;$("e").style.display="none";$("u").textContent=it.user?"@"+it.user:"";setTimeout(step,HOLD)}
load().then(step);setInterval(load,30e3);setInterval(()=>{if(navigator.onLine)fetch("/tv",{method:"HEAD"}).then(r=>r.ok&&location.reload()).catch(()=>{})},6*36e5);
// stop the stick from going to sleep
const lock=async()=>{try{await navigator.wakeLock.request("screen")}catch{}};lock();document.addEventListener("visibilitychange",()=>document.visibilityState==="visible"&&lock());
try{const c=document.createElement("canvas");c.width=c.height=16;const x=c.getContext("2d");setInterval(()=>{x.fillStyle=Date.now()%2?"#000":"#010101";x.fillRect(0,0,16,16)},1000);$("v").srcObject=c.captureStream(1);$("v").play().catch(()=>{})}catch{}
document.addEventListener("click",()=>{lock();document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen().catch(()=>{})});
document.addEventListener("keydown",e=>{if(e.key==="Enter")document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen().catch(()=>{})});
</script></body></html>`;
