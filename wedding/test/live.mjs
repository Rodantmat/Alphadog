// Load test against the live page: one 5 GB video and 8 other guests at the same time. Everything it uploads is deleted at the end.
import { chromium } from "playwright"; import { execSync } from "child_process";
const U = process.argv[2] || "https://jessi-rodo.rodolfoaamattos.workers.dev/", wait = ms => new Promise(r => setTimeout(r, ms));
execSync("head -c 5G /dev/urandom > /tmp/five.MOV; head -c 200M /dev/urandom > /tmp/clip.mp4; for i in $(seq 25); do head -c 4M /dev/urandom > /tmp/p$i.jpg; done");
const photos = Array.from({ length: 25 }, (_, i) => `/tmp/p${i + 1}.jpg`), b = await chromium.launch(); let bad = 0;
const guest = async (name, files) => {
  const c = await b.newContext(), p = await c.newPage(), t = Date.now(); await p.goto(U); await p.fill("#who", "TEST " + name); await p.setInputFiles("#f", files);
  for (;;) { const s = await p.evaluate(() => Q.map(x => x.st)); if (s.length === files.length && s.every(x => x === "ok" || x === "err")) break; if (Date.now() - t > 15 * 60e3) break; await wait(1000); }
  const r = await p.evaluate(() => ({ ok: Q.filter(x => x.st === "ok").length, n: Q.length, gb: Q.reduce((a, x) => a + x.size, 0) / 1e9 })), sec = (Date.now() - t) / 1000;
  const gone = await p.evaluate(async () => { let n = 0; for (const it of Q) { const r = await fetch("/api/done?key=" + encodeURIComponent(it.key) + "&u=" + encodeURIComponent(it.u), { method: "POST", headers: { "x-guest": G }, body: JSON.stringify({ size: 1, parts: [] }) }); if (r.status === 410) n++; } return n; });
  const pass = r.ok === r.n && gone === r.n; if (!pass) bad++; console.log(`==${pass ? "PASS" : "FAIL"} ${name}: ${r.ok}/${r.n} files, ${r.gb.toFixed(2)} GB in ${sec.toFixed(0)} s, test files removed ${gone}`); await c.close();
};
await Promise.all([guest("5 GB video", ["/tmp/five.MOV"]), ...Array.from({ length: 8 }, (_, i) => guest("guest " + (i + 1), ["/tmp/clip.mp4", ...photos]))]);
await b.close(); console.log("==RESULT", bad ? bad + " failed" : "all passed"); process.exit(bad ? 1 : 0);
