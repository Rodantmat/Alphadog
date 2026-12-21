import { describe, it, expect } from "vitest";
import { searchHandler } from "../src/search.js";
import { scanMissHandler } from "../src/scanmiss.js";
import { mockSql, req } from "./helpers.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

const row = { ean: "7702011074294", name: "Gomas", brand: "X", quantity: "1 kg", category: "c", img1: "a", img2: null, img3: null, img_r2: "t.webp" };
describe("search", () => {
  it("short queries return nothing without hitting the DB", async () => {
    const sql = mockSql(); const r = await (await searchHandler({ sql }, new URL("https://x/api/search?q=a"))).json();
    expect(r.results).toEqual([]); expect(sql.calls).toHaveLength(0);
  });
  it("name search escapes LIKE wildcards and returns image chains", async () => {
    const sql = mockSql([[/ilike/, [row]]]);
    const r = await (await searchHandler({ sql }, new URL("https://x/api/search?q=100%25_x"))).json();
    expect(sql.calls[0].values[0]).toBe("%100\\%\\_x%"); expect(r.results[0].image.thumb).toBe("/thumb/t.webp");
  });
  it("barcode search validates the check digit", async () => {
    const sql = mockSql([[/ean in/, [row]]]);
    await expect(searchHandler({ sql }, new URL("https://x/api/search?q=7702011074295"))).rejects.toMatchObject({ status: 400 });
    expect((await (await searchHandler({ sql }, new URL("https://x/api/search?q=7702011074294"))).json()).results).toHaveLength(1);
  });
});
describe("scan-miss", () => {
  const sqlFor = (known) => mockSql([[/insert into cpdb\.rate_limits/, [{ n: 1 }]], [/select 1 as x from cpdb\.products/, known ? [{ x: 1 }] : []], [/insert into cpdb\.scan_misses/, [{ n: 2 }]]]);
  it("queues an unknown valid barcode", async () => {
    const r = await scanMissHandler({ sql: sqlFor(false) }, { ean: "7702011074294", note: "x".repeat(500) }, req("/api/scan-miss", { method: "POST" }));
    expect(r.status).toBe(202); expect(await r.json()).toMatchObject({ queued: true, times_seen: 2 });
  });
  it("does not queue known products or invalid codes", async () => {
    expect((await (await scanMissHandler({ sql: sqlFor(true) }, { ean: "7702011074294" }, req("/x"))).json()).reason).toBe("already_known");
    await expect(scanMissHandler({ sql: sqlFor(false) }, { ean: "123" }, req("/x"))).rejects.toMatchObject({ status: 400 });
  });
  it("is rate limited", async () => {
    const sql = mockSql([[/insert into cpdb\.rate_limits/, [{ n: 31 }]]]);
    await expect(scanMissHandler({ sql }, { ean: "7702011074294" }, req("/x"))).rejects.toMatchObject({ status: 429 });
    _clearMemoryLimits();
  });
});
