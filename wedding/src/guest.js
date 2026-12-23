export const guestPage = names => String.raw`<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#12372A"><title>${names}</title>
<link href="https://fonts.googleapis.com/css2?family=Yeseva+One&family=Figtree:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{--ink:#12372a;--leaf:#1f6b4f;--coral:#c9432a;--mango:#f6b042;--bg:#eaf3ed;--line:#c4d8cc}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 Figtree,system-ui,sans-serif;min-height:100dvh}
main{max-width:480px;margin:auto;padding:0 20px calc(32px + env(safe-area-inset-bottom))}
header{background:var(--ink);color:#fff;margin:0 -20px;padding:calc(14px + env(safe-area-inset-top)) 20px 30px;text-align:center}
nav{display:flex;justify-content:flex-end;gap:4px}nav button{background:none;border:0;color:#fff;font:600 15px Figtree,sans-serif;min-width:44px;min-height:44px;border-radius:8px}nav button[aria-pressed=true]{background:#ffffff26}
h1{font:400 clamp(34px,11vw,46px)/1.08 "Yeseva One",Georgia,serif;margin:10px 0 8px;text-wrap:balance}header p{margin:0 auto;max-width:32ch}
label{display:block;font-weight:600;margin:22px 0 6px}input[type=text]{width:100%;font:inherit;padding:13px 14px;border:1.5px solid var(--line);border-radius:10px;background:#fff;color:inherit}
.pick{display:block;width:100%;margin-top:16px;padding:18px;border:0;border-radius:12px;background:var(--coral);color:#fff;font:600 19px Figtree,sans-serif}
button:focus-visible,input:focus-visible{outline:3px solid var(--mango);outline-offset:2px}.note{font-size:15px;margin:12px 0 0}
#bloom{text-align:center;margin-top:26px}#bloom svg{width:190px;height:190px}.petal{fill:#c4d8cc;transition:fill .6s}.petal.on{fill:var(--coral)}.petal.on:nth-child(even){fill:var(--mango)}
.going #fl{animation:sway 5s ease-in-out infinite;transform-origin:100px 100px}@keyframes sway{50%{transform:rotate(12deg)}}@media(prefers-reduced-motion:reduce){.going #fl{animation:none}}
#pct{font:400 30px "Yeseva One",serif;fill:var(--ink)}#msg{font-weight:600;font-size:19px;margin:4px 0}#sub{margin:0}
ul{list-style:none;padding:0;margin:22px 0 0}li{padding:11px 0;border-top:1px solid var(--line)}.r{display:flex;justify-content:space-between;gap:12px}.r span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}.r span:last-child{white-space:nowrap;font-variant-numeric:tabular-nums}
.bar{height:5px;border-radius:3px;background:var(--line);margin-top:7px;overflow:hidden}.bar i{display:block;height:100%;width:0;background:var(--leaf);transition:width .3s}.bad{color:var(--coral);font-weight:600}
</style></head><body><main><header><nav aria-label="Language"><button data-l="en">EN</button><button data-l="es">ES</button><button data-l="pt">PT</button></nav><h1>${names}</h1><p data-t="intro"></p></header>
<label for="who" data-t="who"></label><input id="who" type="text" maxlength="40" autocomplete="name">
<input id="f" type="file" multiple accept="image/*,image/heic,image/heif,video/*,video/quicktime,.heic,.heif,.mov,.dng" hidden><button class="pick" id="pick"></button><p class="note" id="note" data-t="note"></p>
<section id="bloom" hidden aria-live="polite"><svg viewBox="0 0 200 200" aria-hidden="true"><g id="fl"></g><circle cx="100" cy="100" r="37" fill="#fff"/><text id="pct" x="100" y="110" text-anchor="middle">0%</text></svg><p id="msg"></p><p id="sub"></p></section><ul id="list"></ul></main>
<script>
const T={en:{intro:"Share the photos and videos you took. Only the two of us will see them.",who:"Your name",pick:"Choose photos and videos",more:"Add more",note:"Pick as many as you like, big videos too. They're saved exactly as you filmed them.",going:"Uploading",keep:"Keep this page open. If you leave, open it again and it carries on from here.",off:"No connection. It continues by itself when you're back online.",done:"All saved. Thank you!",dsub:"You can close this page now.",wait:"Waiting",ok:"Saved",again:"Choose it again to continue",type:"Not a photo or video",size:"Too large",full:"Storage is full, please tell us",link:"Please scan the QR code again",warn:"Some files need your attention"},
es:{intro:"Comparte las fotos y los videos que tomaste. Solo nosotros dos los veremos.",who:"Tu nombre",pick:"Elegir fotos y videos",more:"Agregar más",note:"Elige todos los que quieras, también videos largos. Se guardan tal como los grabaste.",going:"Subiendo",keep:"Deja esta página abierta. Si sales, vuelve a abrirla y sigue donde iba.",off:"Sin conexión. Continúa solo cuando vuelvas a tener internet.",done:"Todo guardado. ¡Gracias!",dsub:"Ya puedes cerrar esta página.",wait:"En espera",ok:"Guardado",again:"Elígelo otra vez para continuar",type:"No es foto ni video",size:"Demasiado grande",full:"No queda espacio, avísanos",link:"Escanea el código QR otra vez",warn:"Revisa algunos archivos"},
pt:{intro:"Compartilhe as fotos e os vídeos que você fez. Só nós dois vamos ver.",who:"Seu nome",pick:"Escolher fotos e vídeos",more:"Adicionar mais",note:"Escolha quantos quiser, vídeos longos também. Eles são salvos exatamente como você gravou.",going:"Enviando",keep:"Deixe esta página aberta. Se sair, abra de novo e continua de onde parou.",off:"Sem conexão. Continua sozinho quando a internet voltar.",done:"Tudo salvo. Obrigado!",dsub:"Você já pode fechar esta página.",wait:"Na fila",ok:"Salvo",again:"Escolha de novo para continuar",type:"Não é foto nem vídeo",size:"Grande demais",full:"Sem espaço, avise a gente",link:"Escaneie o QR code de novo",warn:"Alguns arquivos precisam de atenção"}};
const $=i=>document.getElementById(i),G=decodeURIComponent(location.pathname.split("/")[2]||""),ls={g(k){try{return localStorage.getItem(k)}catch{}},s(k,v){try{localStorage.setItem(k,v)}catch{}}};
let L=ls.g("l")||(navigator.language||"en").slice(0,2);if(!T[L])L="en";let Q=[],active=0,files=0,wake=null;const MAXP=4,MAXF=3,PS=5242880;
$("who").value=ls.g("who")||"";$("who").oninput=e=>ls.s("who",e.target.value);
for(let i=0;i<16;i++){const p=document.createElementNS("http://www.w3.org/2000/svg","ellipse");p.setAttribute("cx",100);p.setAttribute("cy",35);p.setAttribute("rx",11);p.setAttribute("ry",30);p.setAttribute("transform","rotate("+i*22.5+" 100 100)");p.setAttribute("class","petal");$("fl").append(p)}
// saved queue: survives closing the page
const db=new Promise(r=>{try{const o=indexedDB.open("wedding",1);o.onupgradeneeded=()=>{o.result.createObjectStore("q",{keyPath:"id"});o.result.createObjectStore("b")};o.onsuccess=()=>r(o.result);o.onerror=()=>r(null)}catch{r(null)}});
const tx=async(s,m,f)=>{const d=await db;if(!d)return null;return new Promise(r=>{try{const t=d.transaction(s,m),q=f(t.objectStore(s));t.oncomplete=()=>r(q.result);t.onerror=t.onabort=()=>r(null)}catch{r(null)}})};
const save=it=>tx("q","readwrite",s=>s.put({id:it.id,name:it.name,size:it.size,type:it.type,guest:it.guest,key:it.key,u:it.u,tags:it.tags,st:it.st}));
const drop=id=>{tx("q","readwrite",s=>s.delete(id));tx("b","readwrite",s=>s.delete(id))};
async function keepCopy(it){try{const e=await navigator.storage.estimate();if(e.quota-e.usage<it.size*1.5)return}catch{}if(it.st!=="ok")await tx("b","readwrite",s=>s.put(it.file,it.id));if(it.st==="ok")drop(it.id)}
const mb=n=>n>=1e9?(n/1e9).toFixed(1)+" GB":Math.max(.1,n/1e6).toFixed(n<1e7?1:0)+" MB",loaded=it=>it.st==="ok"?it.size:Math.min(it.size,Object.keys(it.tags).reduce((a,n)=>a+Math.min(PS,it.size-(n-1)*PS),0)+Object.values(it.live||{}).reduce((a,b)=>a+b,0));
function lang(){document.documentElement.lang=L;document.querySelectorAll("[data-t]").forEach(e=>e.textContent=T[L][e.dataset.t]);document.querySelectorAll("nav button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.l===L));draw()}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{L=b.dataset.l;ls.s("l",L);lang()});
function draw(){const t=T[L];$("pick").textContent=Q.length?t.more:t.pick;$("bloom").hidden=!Q.length;
 for(const it of Q){if(!it.el){it.el=document.createElement("li");it.el.innerHTML='<div class="r"><span></span><span></span></div><div class="bar"><i></i></div>';it.el.querySelector("span").textContent=it.name;$("list").append(it.el)}
  const s=it.el.querySelectorAll("span")[1],bad=it.st==="err"||it.st==="again";s.className=bad?"bad":"";s.textContent=it.st==="ok"?t.ok:it.st==="again"?t.again:it.st==="err"?t[it.err]:it.st==="up"?Math.floor(loaded(it)/it.size*100)+"% · "+mb(it.size):t.wait+" · "+mb(it.size);it.el.querySelector("i").style.width=loaded(it)/it.size*100+"%"}
 const v=Q.filter(x=>x.st!=="err"),tot=v.reduce((a,x)=>a+x.size,0),got=v.reduce((a,x)=>a+loaded(x),0),all=v.length&&v.every(x=>x.st==="ok"),busy=v.some(x=>x.st==="up"||x.st==="wait"),pc=all?100:Math.min(99,Math.floor(got/(tot||1)*100));
 $("pct").textContent=pc+"%";document.querySelectorAll(".petal").forEach((p,i)=>p.classList.toggle("on",all||pc/100*16>i+.5));$("bloom").classList.toggle("going",busy&&navigator.onLine);
 $("msg").textContent=all&&v.length===Q.length?t.done:busy?t.going+" "+v.filter(x=>x.st==="ok").length+" / "+v.length:t.warn;$("sub").textContent=all&&v.length===Q.length?t.dsub:!busy?"":navigator.onLine?t.keep:t.off}
let dt;const redraw=()=>{if(!dt)dt=setTimeout(()=>{dt=0;draw()},150)},sleep=ms=>new Promise(r=>{const e=()=>{clearTimeout(t);removeEventListener("online",e);r()},t=setTimeout(e,ms);addEventListener("online",e)});
function send(m,u,body,prog){return new Promise(r=>{const x=new XMLHttpRequest();let last=Date.now(),lb=0;const w=setInterval(()=>{if(Date.now()-last>45e3)x.abort()},5e3),end=(s,b)=>{clearInterval(w);r({s,b})};x.open(m,u);x.setRequestHeader("x-guest",G);
 x.upload.onprogress=e=>{if(e.loaded>lb){lb=e.loaded;last=Date.now()}prog&&prog(e.loaded)};x.onload=()=>{let b={};try{b=JSON.parse(x.response)}catch{}end(x.status,b)};x.onerror=x.onabort=()=>end(0,{});x.send(body)})}
async function tryHard(m,u,body,prog){for(let n=0;;n++){const r=await send(m,u,body,prog);if(r.s===200||(r.s>=400&&r.s<500&&r.s!==429&&r.s!==408)||r.s===507)return r;prog&&prog(0);await sleep(Math.min(20e3,800*2**Math.min(n,5))*(.7+Math.random()*.6))}}
let gate=[];const slot=async()=>{if(active>=MAXP)await new Promise(r=>gate.push(r));else active++},free=()=>{const g=gate.shift();g?g():active--};
async function run(it){files++;it.st="up";it.live={};redraw();let fresh=0;
 for(;;){if(!it.key){const r=await tryHard("POST","/api/start",JSON.stringify({name:it.name,size:it.size,type:it.type,guest:it.guest}));if(r.s!==200){it.st="err";it.err=T.en[r.b.error]?r.b.error:"link";drop(it.id);break}it.key=r.b.key;it.u=r.b.u;it.tags={};await save(it);keepCopy(it)}
  const q="?key="+encodeURIComponent(it.key)+"&u="+encodeURIComponent(it.u),N=Math.ceil(it.size/PS),todo=[];for(let n=1;n<=N;n++)if(!it.tags[n])todo.push(n);let gone=false,lost=false;
  await Promise.all(Array.from({length:MAXP},async()=>{while(todo.length&&!gone&&!lost){const n=todo.shift();await slot();try{const piece=it.file.slice((n-1)*PS,Math.min(it.size,n*PS));try{await piece.slice(0,1).arrayBuffer()}catch{lost=true;continue}
    const r=await tryHard("PUT","/api/part"+q+"&n="+n,piece,b=>{it.live[n]=b;redraw()});delete it.live[n];if(r.s===200){it.tags[n]=r.b.etag;save(it)}else gone=true}finally{free();redraw()}}}));
  if(lost){const c=await tx("b","readonly",s=>s.get(it.id));if(c&&c!==it.file&&c.size===it.size&&!it.swapped){it.file=c;it.swapped=1;continue}it.st="again";save(it);break}
  if(!gone){const r=await tryHard("POST","/api/done"+q,JSON.stringify({size:it.size,parts:Array.from({length:N},(_,i)=>({partNumber:i+1,etag:it.tags[i+1]}))}));if(r.s===200){it.st="ok";drop(it.id);break}}
  if(++fresh>3){it.st="err";it.err="link";break}it.key=null;it.tags={};it.live={}}
 files--;redraw();pump()}
async function pump(){while(files<MAXF){const n=Q.find(x=>x.st==="wait"&&x.file);if(!n)break;run(n)}const busy=Q.some(x=>x.st==="up");if(busy&&!wake&&navigator.wakeLock&&document.visibilityState==="visible"){try{wake=await navigator.wakeLock.request("screen");wake.onrelease=()=>wake=null}catch{}}if(!busy&&wake)wake.release();redraw()}
$("pick").onclick=()=>$("f").click();
$("f").onchange=e=>{try{navigator.storage.persist()}catch{}for(const f of e.target.files){const old=Q.find(x=>x.st==="again"&&x.name===f.name&&x.size===f.size);if(old){old.file=f;old.swapped=0;old.st="wait";keepCopy(old);continue}
 if(Q.some(x=>x.name===f.name&&x.size===f.size&&x.lm===f.lastModified&&x.st!=="err"))continue;Q.push({id:Date.now()+"-"+Math.random().toString(36).slice(2),name:f.name,size:f.size,lm:f.lastModified,type:f.type,guest:$("who").value,file:f,tags:{},st:"wait"})}e.target.value="";draw();pump()};
addEventListener("online",draw);addEventListener("offline",draw);document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible")pump()});
addEventListener("beforeunload",e=>{if(Q.some(x=>x.st==="up"||x.st==="wait"))e.preventDefault()});
(async()=>{lang();for(const r of await tx("q","readonly",s=>s.getAll())||[]){const f=await tx("b","readonly",s=>s.get(r.id));Q.push({...r,file:f&&f.size===r.size?f:null,st:f&&f.size===r.size?"wait":"again"})}draw();pump()})();
</script></body></html>`;
