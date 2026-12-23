// The face runtime normally loads its helper file at run time, which a Worker can't do: hand it the bundled one instead.
import { readFileSync, writeFileSync } from "fs";
const src = readFileSync("node_modules/onnxruntime-web/dist/ort.wasm.bundle.min.mjs", "utf8");
const out = src.replace("await Dn(a)", "(globalThis.__ortFactory||await Dn(a))");
if (out === src) throw new Error("onnxruntime-web changed: patch no longer applies");
writeFileSync("src/ort-patched.mjs", out.replace(/\/\/# sourceMappingURL=.*$/m, ""));
let f = readFileSync("node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.mjs", "utf8");
f = f.replace('k="undefined"!=typeof WorkerGlobalScope', 'k=false').replace(/l="object"==typeof process&&/, 'l=false&&').replace(/var isNode = [^;]+;/, "var isNode = false;").replaceAll("import.meta.url", '"file:///ort.mjs"');
writeFileSync("src/ort-factory-patched.mjs", f);
