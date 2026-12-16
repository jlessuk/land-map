// Route-level tests for worker/index.js, run with Node's built-in test runner.
// D1 and R2 are replaced by small in-memory fakes.
import { test } from "node:test";
import assert from "node:assert/strict";
import worker from "../worker/index.js";

const SECRET = "test-secret";
const BASE = "https://worker.test";

function fakeEnv({ secret = SECRET, changes = 1 } = {}) {
  const queries = [];
  const DB = {
    prepare(sql) {
      queries.push(sql);
      const stmt = {
        bind: () => stmt,
        all: async () => ({ results: [] }),
        run: async () => ({ meta: { changes } }),
      };
      return stmt;
    },
    batch: async (stmts) => stmts.map(() => ({ meta: { changes: 1 } })),
  };
  const BUCKET = {
    createMultipartUpload: async () => ({ uploadId: "u1" }),
    resumeMultipartUpload: () => ({ uploadPart: async (n) => ({ etag: "e", partNumber: n }) }),
  };
  return { UPLOAD_SECRET: secret, DB, BUCKET, queries };
}

function call(path, { method = "GET", auth = SECRET, body, headers = {} } = {}, env = fakeEnv()) {
  const h = new Headers(headers);
  if (auth) h.set("Authorization", `Bearer ${auth}`);
  // A plain object, so tests control Content-Length exactly.
  const request = {
    method,
    url: BASE + path,
    headers: h,
    body: body ?? null,
    json: async () => body,
  };
  return worker.fetch(request, env);
}

test("OPTIONS preflight is answered without auth", async () => {
  const res = await call("/ingest", { method: "OPTIONS", auth: null });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), "*");
});

test("GET /stories is public, cached, and returns only public columns", async () => {
  const env = fakeEnv();
  const res = await call("/stories", { auth: null }, env);
  assert.equal(res.status, 200);
  assert.match(res.headers.get("Cache-Control"), /max-age=300/);
  const sql = env.queries.at(-1);
  assert.doesNotMatch(sql, /SELECT \*/);
  assert.doesNotMatch(sql, /\bquery\b|created_at|reviewed_at/);
});

test("private routes reject a missing or wrong secret", async () => {
  assert.equal((await call("/pending", { auth: null })).status, 401);
  assert.equal((await call("/pending", { auth: "nope" })).status, 401);
  assert.equal((await call("/pending")).status, 200);
});

test("401 carries CORS headers so the review page can read it", async () => {
  const res = await call("/pending", { auth: "nope" });
  assert.equal(res.status, 401);
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), "*");
});

test("auth fails closed when UPLOAD_SECRET is not configured", async () => {
  const env = fakeEnv({ secret: undefined });
  assert.equal((await call("/pending", { auth: "undefined" }, env)).status, 401);
});

test("/ingest validates its body", async () => {
  const ok = { url: "https://example.com/a", headline: "H", source: "S" };
  assert.equal((await call("/ingest", { method: "POST", body: { not: "an array" } })).status, 400);
  assert.equal((await call("/ingest", { method: "POST", body: [{ ...ok, url: "javascript:x" }] })).status, 400);
  assert.equal((await call("/ingest", { method: "POST", body: Array(501).fill(ok) })).status, 400);
  assert.equal((await call("/ingest", { method: "POST", body: [{ ...ok, date: { bad: 1 } }] })).status, 400);
  const res = await call("/ingest", { method: "POST", body: [ok] });
  assert.deepEqual(await res.json(), { inserted: 1, skipped: 0 });
});

test("/approve validates its body", async () => {
  // Same shape src/review.js sends.
  const ok = {
    unit_name: "Yellowstone National Park", agency: "NPS", state_nm: null, total_acres: 2219791,
    bounds: JSON.stringify([-111.15, 44.13, -109.83, 45.11]), summary: "S", tags: ["sale-risk"],
  };
  const approve = (body) => call("/approve/1", { method: "POST", body });
  assert.equal((await approve(null)).status, 400);
  assert.equal((await approve({ ...ok, unit_name: "" })).status, 400);
  assert.equal((await approve({ ...ok, bounds: "not json" })).status, 400);
  assert.equal((await approve({ ...ok, bounds: [1, 2, 3, 4] })).status, 400);
  assert.equal((await approve({ ...ok, tags: "sale-risk" })).status, 400);
  assert.equal((await approve({ ...ok, tags: [1] })).status, 400);
  assert.equal((await approve({ ...ok, summary: { x: 1 } })).status, 400);
  assert.equal((await approve({ ...ok, total_acres: "big" })).status, 400);
  assert.equal((await approve(ok)).status, 200);
  assert.equal((await approve({ unit_name: "X" })).status, 200);
});

test("/complete rejects a non-array body", async () => {
  const res = await call("/complete?key=a.pmtiles&uploadId=u1", { method: "POST", body: { not: "parts" } });
  assert.equal(res.status, 400);
});

test("R2 keys are validated", async () => {
  assert.equal((await call("/init?key=../escape", { method: "POST" })).status, 400);
  assert.equal((await call("/init?key=/rooted", { method: "POST" })).status, 400);
  assert.equal((await call("/init?key=bad%20key", { method: "POST" })).status, 400);
  assert.equal((await call("/init?key=tiles/a.pmtiles", { method: "POST" })).status, 200);
});

test("/part requires Content-Length and enforces the size cap", async () => {
  const path = "/part?key=a.pmtiles&uploadId=u1&partNumber=1";
  assert.equal((await call(path, { method: "PUT" })).status, 411);
  assert.equal((await call(path, { method: "PUT", headers: { "Content-Length": String(61 * 1024 * 1024) } })).status, 413);
  assert.equal((await call(path, { method: "PUT", headers: { "Content-Length": "10" } })).status, 200);
});

test("approve and reject only act on pending stories", async () => {
  const handled = fakeEnv({ changes: 0 });   // the UPDATE matched no pending row
  assert.equal((await call("/reject/1", { method: "POST" }, handled)).status, 404);
  assert.equal((await call("/approve/1", { method: "POST", body: { unit_name: "X" } }, handled)).status, 404);
  assert.equal((await call("/reject/1", { method: "POST" })).status, 200);
});
