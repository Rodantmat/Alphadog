import { describe, it, expect } from "vitest";
import { createHandler } from "../src/router.js";
import { ENV, req } from "./helpers.js";

describe("GET /api/app-config", () => {
  const handle = createHandler({ openSql: () => { throw new Error("no db needed"); }, fetch, mailer: null });
  it("serves data-only config with a 5 minute public cache", async () => {
    const r = await handle(req("/api/app-config"), ENV, {});
    expect(r.status).toBe(200);
    expect(r.headers.get("cache-control")).toBe("public, max-age=300, s-maxage=300");
    const j = await r.json();
    expect(j.demo_eans).toHaveLength(6);
    expect(j.flags.authEnabled).toBe(false);
    expect(typeof j.min_app_version).toBe("string");
    expect(j.store_names.dl_alpina_com).toBe("Alpina");
    expect(Object.keys(j.strings)).toEqual(["es-CO", "en", "pt", "fr"]);
  });
});
