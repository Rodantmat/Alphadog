import { describe, it, expect } from "vitest";
import { reportHandler } from "../src/report.js";
import { mockSql, req } from "./helpers.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

const sqlFor = () => mockSql([[/insert into cpdb\.rate_limits/, [{ n: 1 }]], [/insert into cpdb\.product_reports/, [{ id: 7 }]]]);
const r0 = () => req("/api/report", { method: "POST" });
describe("report", () => {
  it("stores a guest report (no user id) and answers 201", async () => {
    _clearMemoryLimits();
    const sql = sqlFor(); const r = await reportHandler({ sql, user: null }, { ean: "7702011074294", text: "El sodio está mal" }, r0());
    expect(r.status).toBe(201); expect(await r.json()).toMatchObject({ ok: true, id: 7 });
    const ins = sql.calls.find((c) => /product_reports/.test(c.text)); expect(ins.values).toEqual(["7702011074294", null, "El sodio está mal"]);
  });
  it("links the user id when signed in and truncates long text", async () => {
    const sql = sqlFor(); await reportHandler({ sql, user: { userId: "u1" } }, { ean: "7702011074294", text: "x".repeat(900) }, r0());
    const ins = sql.calls.find((c) => /product_reports/.test(c.text)); expect(ins.values[1]).toBe("u1"); expect(ins.values[2]).toHaveLength(500);
  });
  it("rejects invalid barcodes and empty text", async () => {
    await expect(reportHandler({ sql: sqlFor() }, { ean: "7702011074295", text: "mal" }, r0())).rejects.toMatchObject({ status: 400 });
    await expect(reportHandler({ sql: sqlFor() }, { ean: "7702011074294", text: " " }, r0())).rejects.toMatchObject({ status: 400 });
  });
});
