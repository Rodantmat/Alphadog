import { describe, it, expect } from "vitest";
import { photo, urlHash, photoKey } from "../src/photo.js";

const LINK = "https://tienda.example/a.jpg";
const jpg = () => { const b = new Uint8Array(2000); b[0] = 0xff; b[1] = 0xd8; return b; };
const bucket = () => { const m = new Map(); return { m, async get(k) { const v = m.get(k); return v ? { arrayBuffer: async () => v.slice().buffer } : null; }, async put(k, v) { m.set(k, v); } }; };
const sqlWith = (row) => () => Object.assign(async () => (row ? [row] : []), { end: async () => {} });
const u = (h, ean = "7702011074294", n = 1) => new URL(`https://app.example/photo/${ean}/${n}?v=${h}`);

describe("photo", () => {
  it("serves a stored picture without the database or the store", async () => {
    const PHOTOS = bucket(); PHOTOS.m.set(photoKey(urlHash(LINK)), jpg());
    const r = await photo({ PHOTOS }, u(urlHash(LINK)), { openSql: () => { throw new Error("db"); }, fetch: () => { throw new Error("net"); } });
    expect(r.status).toBe(200); expect(r.headers.get("content-type")).toBe("image/jpeg");
  });
  it("fetches a new picture once and keeps it", async () => {
    const PHOTOS = bucket(); let n = 0;
    const deps = { openSql: sqlWith({ img1: LINK }), fetch: async () => { n++; return new Response(jpg()); } };
    expect((await photo({ PHOTOS }, u(urlHash(LINK)), deps)).status).toBe(200);
    expect((await photo({ PHOTOS }, u(urlHash(LINK)), deps)).status).toBe(200);
    expect(n).toBe(1); expect([...PHOTOS.m.keys()]).toEqual([photoKey(urlHash(LINK))]);
  });
  it("never fetches a link the product does not have, a refusing site, or a non-picture", async () => {
    let n = 0; const net = async () => { n++; return new Response("<html>".repeat(500)); };
    const PHOTOS = bucket();
    expect((await photo({ PHOTOS }, u(urlHash("https://evil.example/x.jpg")), { openSql: sqlWith({ img1: LINK }), fetch: net })).status).toBe(404);
    const bad = "https://zenu.com.co/x.jpg";
    expect((await photo({ PHOTOS }, u(urlHash(bad)), { openSql: sqlWith({ img1: bad }), fetch: net })).status).toBe(404);
    expect(n).toBe(0);
    expect((await photo({ PHOTOS }, u(urlHash(LINK)), { openSql: sqlWith({ img1: LINK }), fetch: net })).status).toBe(404);
    expect(PHOTOS.m.size).toBe(0);
  });
  it("404s a bad address", async () => {
    expect((await photo({ PHOTOS: bucket() }, new URL("https://app.example/photo/abc/1?v=1"), {})).status).toBe(404);
  });
});

import { isRefused } from "../src/photo.js";
describe("sites that refused us", () => {
  it("matches with or without www and on subdomains", () => {
    for (const h of ["saludmarket.com.co", "www.farmalisto.com.co", "img.farmacosta.com.co"]) expect(isRefused(h)).toBe(true);
    expect(isRefused("images.openfoodfacts.org")).toBe(false);
  });
});

describe("copy mode", () => {
  it("saves a missing picture and answers without bytes, then reports it as stored", async () => {
    const PHOTOS = bucket(); PHOTOS.head = async (k) => (PHOTOS.m.has(k) ? {} : null);
    const deps = { openSql: sqlWith({ img1: LINK }), fetch: async () => new Response(jpg()) };
    const first = await photo({ PHOTOS }, u(urlHash(LINK) + "&copy=1"), deps);
    expect([first.status, first.headers.get("x-copy")]).toEqual([204, "saved"]);
    const again = await photo({ PHOTOS }, u(urlHash(LINK) + "&copy=1"), deps);
    expect([again.status, again.headers.get("x-copy")]).toEqual([204, "stored"]);
  });
});

describe("sites listed as refusing in the database", () => {
  it("are never fetched", async () => {
    let n = 0;
    const r = await photo({ PHOTOS: bucket() }, u(urlHash(LINK)), { openSql: sqlWith({ img1: LINK, refused: [new URL(LINK).hostname] }), fetch: async () => { n++; return new Response(jpg()); } });
    expect([r.status, n]).toEqual([404, 0]);
  });
});
