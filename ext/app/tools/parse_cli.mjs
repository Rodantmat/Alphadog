// stdin: JSON [{id, text}] -> stdout JSON [{id, result}] using the Worker's label parser (text fallback path)
import { parseLabel } from "../src/labelparse.js";
let s = ""; for await (const c of process.stdin) s += c;
const jobs = JSON.parse(s);
const out = jobs.map((j) => { try { return { id: j.id, result: parseLabel([{ text: j.text }]) }; } catch (e) { return { id: j.id, error: String(e) }; } });
process.stdout.write(JSON.stringify(out));
