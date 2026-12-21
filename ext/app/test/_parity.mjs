import fs from "fs";
const [,, name, mod, fn] = process.argv;
const m = await import(`../src/scoring/${mod}.js`);
const g = JSON.parse(fs.readFileSync(`test/golden_${name}.json`, "utf8"));
let bad = 0, shown = 0;
function diff(a, b, path, out) { if (JSON.stringify(a) === JSON.stringify(b)) return; if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a) === !Array.isArray(b)) { for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) diff(a[k], b[k], path + "." + k, out); } else out.push([path, a, b]); }
for (const { p, e } of g) {
  const got = JSON.parse(JSON.stringify(m[fn](p)));
  const d = []; diff(got, e, "", d);
  if (d.length) { bad++; if (shown++ < 6) console.log(p.ean, p.name, JSON.stringify(d.slice(0, 3)).slice(0, 600)); }
}
console.log(name, "mismatch", bad, "/", g.length);
