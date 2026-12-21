// Server-delivered "new product" screen. Runs inside the app's WebScreen (native bridge) and updates without reinstalling the app.
(() => {
  const params = new URLSearchParams(location.search);
  const ean = (params.get("ean") || "").replace(/\D/g, "");
  const lang = (navigator.language || "es").slice(0, 2);
  const T = {
    es: { title: "Producto nuevo", intro: "Aún no lo tenemos. Tómale foto a la tabla nutricional y a los ingredientes: calculamos el puntaje al instante y ayudas a que otros lo encuentren.", s1: "1. Tabla nutricional", s1d: "Que se vea toda la tabla, recta y con buena luz.", s2: "2. Ingredientes", s2d: "La lista completa, de cerca.", shoot: "Tomar foto", lib: "Elegir de la galería", photos: "Fotos tomadas", lines: "líneas leídas", rm: "Quitar", name: "Nombre del producto (opcional)", go: "Calcular puntaje", busy: "Leyendo y calculando…", again: "Tomar otra foto", cont: "Ver resultado de todos modos", nonative: "Esta pantalla funciona dentro de la app AlphaDog. Ábrela desde tu celular.", err: "No pudimos conectar. Revisa tu internet e intenta de nuevo.", code: "Código",
      r_nutrition: "No pudimos leer la tabla nutricional. Toma otra foto más cerca, con la tabla recta y sin reflejos.", r_nutrition_sharper: "La tabla se leyó pero los números no cuadran. Toma otra foto más nítida y de frente.", r_ingredients: "Falta la lista de ingredientes. Toma una foto de esa parte.", unreadable: "No pudimos leer la etiqueta. Prueba con más luz y la etiqueta bien plana." },
    en: { title: "New product", intro: "We don't have this yet. Photograph the nutrition table and the ingredients: we score it instantly and help others find it.", s1: "1. Nutrition table", s1d: "Show the whole table, straight and well lit.", s2: "2. Ingredients", s2d: "The full list, up close.", shoot: "Take photo", lib: "Choose from gallery", photos: "Photos taken", lines: "lines read", rm: "Remove", name: "Product name (optional)", go: "Calculate score", busy: "Reading and calculating…", again: "Take another photo", cont: "See result anyway", nonative: "This screen works inside the AlphaDog app.", err: "Could not connect. Check your internet and try again.", code: "Code",
      r_nutrition: "We couldn't read the nutrition table. Retake it closer, straight and without glare.", r_nutrition_sharper: "The table was read but the numbers don't add up. Retake it sharper and head-on.", r_ingredients: "The ingredient list is missing. Photograph that part.", unreadable: "We couldn't read the label. Try more light and a flat label." },
    pt: { title: "Produto novo", intro: "Ainda não temos. Fotografe a tabela nutricional e os ingredientes: calculamos a nota na hora.", s1: "1. Tabela nutricional", s1d: "Mostre a tabela inteira, reta e bem iluminada.", s2: "2. Ingredientes", s2d: "A lista completa, de perto.", shoot: "Tirar foto", lib: "Escolher da galeria", photos: "Fotos", lines: "linhas lidas", rm: "Remover", name: "Nome do produto (opcional)", go: "Calcular nota", busy: "Lendo e calculando…", again: "Tirar outra foto", cont: "Ver resultado mesmo assim", nonative: "Esta tela funciona dentro do app AlphaDog.", err: "Sem conexão. Tente de novo.", code: "Código", r_nutrition: "Não conseguimos ler a tabela. Fotografe mais perto, reta e sem reflexo.", r_nutrition_sharper: "Os números não batem. Fotografe com mais nitidez.", r_ingredients: "Falta a lista de ingredientes.", unreadable: "Não conseguimos ler o rótulo." },
    fr: { title: "Nouveau produit", intro: "Nous ne l'avons pas encore. Photographiez le tableau nutritionnel et les ingrédients : nous calculons la note tout de suite.", s1: "1. Tableau nutritionnel", s1d: "Tout le tableau, droit et bien éclairé.", s2: "2. Ingrédients", s2d: "La liste complète, de près.", shoot: "Prendre une photo", lib: "Choisir dans la galerie", photos: "Photos", lines: "lignes lues", rm: "Retirer", name: "Nom du produit (facultatif)", go: "Calculer la note", busy: "Lecture et calcul…", again: "Reprendre une photo", cont: "Voir le résultat quand même", nonative: "Cet écran fonctionne dans l'app AlphaDog.", err: "Connexion impossible. Réessayez.", code: "Code", r_nutrition: "Tableau illisible. Reprenez de plus près, droit et sans reflet.", r_nutrition_sharper: "Les chiffres ne correspondent pas. Photo plus nette.", r_ingredients: "Liste d'ingrédients manquante.", unreadable: "Étiquette illisible." },
  };
  const t = T[lang] || T.es;
  const app = document.getElementById("app");
  const native = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.native;
  const waiting = new Map(); let seq = 0;
  window.__nativeReply = (id, payload) => { const r = waiting.get(id); if (r) { waiting.delete(id); r(payload); } };
  const call = (cmd, extra = {}) => new Promise((res) => { const id = ++seq; waiting.set(id, res); native.postMessage({ id, cmd, ...extra }); });
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  let photos = [], busy = false, notes = [], done = false, name = "";

  function render() {
    if (!native) { app.innerHTML = `<h1>${t.title}</h1><p>${t.nonative}</p>`; return; }
    app.innerHTML = `
      <h1>${t.title}</h1><p>${t.intro}</p><div class="code">${t.code}: ${esc(ean)}</div>
      <div class="steps"><div class="step"><b>${t.s1}</b>${t.s1d}</div><div class="step"><b>${t.s2}</b>${t.s2d}</div></div>
      <button id="shoot" ${busy ? "disabled" : ""}>${photos.length ? t.again : t.shoot}</button>
      <button id="lib" class="q" ${busy ? "disabled" : ""}>${t.lib}</button>
      ${photos.length ? `<h2 style="font-size:1rem;margin:.8rem 0 0">${t.photos}</h2><ul class="ph">${photos.map((p, i) => `<li><span>#${i + 1} · ${p.lines.length} ${t.lines}</span><button data-rm="${i}" class="q">${t.rm}</button></li>`).join("")}</ul>` : ""}
      ${photos.length ? `<label for="nm">${t.name}</label><input id="nm" maxlength="120" value="${esc(name)}" autocomplete="off">` : ""}
      ${notes.map((n) => `<div class="msg warn">${esc(n)}</div>`).join("")}
      ${photos.length ? `<button id="go" ${busy ? "disabled" : ""}>${busy ? `<span class="spin"></span>${t.busy}` : t.go}</button>` : ""}
      ${done ? `<button id="cont" class="q">${t.cont}</button>` : ""}`;
    app.querySelector("#shoot")?.addEventListener("click", () => capture("camera"));
    app.querySelector("#lib")?.addEventListener("click", () => capture("library"));
    app.querySelectorAll("[data-rm]").forEach((b) => b.addEventListener("click", () => { photos.splice(+b.dataset.rm, 1); render(); }));
    app.querySelector("#nm")?.addEventListener("input", (e) => { name = e.target.value; });
    app.querySelector("#go")?.addEventListener("click", submit);
    app.querySelector("#cont")?.addEventListener("click", () => native.postMessage({ id: 0, cmd: "done" }));
  }

  async function capture(source) {
    notes = []; busy = true; render();
    const r = await call("ocr", { source });
    busy = false;
    if (r && Array.isArray(r.photos)) photos.push(...r.photos.filter((p) => p.lines && p.lines.length));
    render();
  }

  async function submit() {
    notes = []; busy = true; done = false; render();
    try {
      const resp = await fetch("/api/contribute", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ean, name: name.trim() || undefined, photos }) });
      const b = await resp.json();
      busy = false;
      if (!resp.ok) { notes = [t.err]; render(); return; }
      const hints = (b.retake || []).map((h) => t["r_" + h]).filter(Boolean);
      if (b.ok && !hints.length) { call("haptic"); native.postMessage({ id: 0, cmd: "done" }); return; }
      notes = b.ok ? hints : [t.unreadable, ...hints];
      done = !!b.ok;
      if (b.ok) call("haptic");
      render();
    } catch (e) { busy = false; notes = [t.err]; render(); }
  }
  render();
})();
