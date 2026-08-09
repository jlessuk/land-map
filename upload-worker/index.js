/**
 * land-map-upload worker. Two jobs:
 *
 * 1. Large-file R2 uploads — three-step multipart protocol:
 *      POST   /init?key=<objectKey>                              → { uploadId }
 *      PUT    /part?key=<key>&uploadId=<id>&partNumber=<n>        → { etag, partNumber }
 *      POST   /complete?key=<key>&uploadId=<id>  (body = parts[]) → { ok: true }
 *      DELETE /abort?key=<key>&uploadId=<id>                      → { ok: true }
 *
 * 2. News story data + approval queue (D1-backed, replaces committing
 *    generated JSON to git):
 *      POST /ingest              body = story[]   → { inserted, skipped }
 *      GET  /stories                               → approved story[]  (public)
 *      GET  /pending                                → pending story[]
 *      POST /approve/<id>                           → { ok: true }
 *      POST /reject/<id>                            → { ok: true }
 *
 * All routes except GET /stories require:
 *   Authorization: Bearer <UPLOAD_SECRET>
 */

// Maximum part body size: 60 MB. Cloudflare Workers cap at 100 MB per request,
// but we enforce a tighter limit to prevent blowing the R2 10 GB free tier.
const MAX_PART_BYTES = 60 * 1024 * 1024;

// Allowlist of permitted key patterns. Keys must be alphanumeric with limited
// special chars — no path traversal (../) or overwriting sensitive root objects.
const SAFE_KEY_RE = /^[a-zA-Z0-9._\-/]+$/;

function validateKey(key) {
  if (!key) return "Missing key";
  if (!SAFE_KEY_RE.test(key)) return "Invalid key characters";
  if (key.includes("..")) return "Path traversal not allowed";
  if (key.startsWith("/")) return "Key must not start with /";
  return null; // valid
}

const STORY_COLUMNS = [
  "url", "unit_name", "agency", "state_nm", "total_acres",
  "bounds", "headline", "source", "date", "summary", "match_type",
];

const CORS_HEADERS = { "Access-Control-Allow-Origin": "*" };

function json(data, init) {
  return Response.json(data, { ...init, headers: { ...CORS_HEADERS, ...(init && init.headers) } });
}

export default {
  async fetch(request, env) {
    const url  = new URL(request.url);
    const path = url.pathname;

    // GET /stories is the only public route — everything else needs the secret.
    const isPublic = request.method === "GET" && path === "/stories";
    if (!isPublic) {
      const auth = request.headers.get("Authorization") || "";
      if (auth !== `Bearer ${env.UPLOAD_SECRET}`) {
        return new Response("Unauthorized", { status: 401 });
      }
    }

    // ── News story data + approval queue (D1) ───────────────────────────────
    if (path === "/ingest" && request.method === "POST") {
      const stories = await request.json();
      const stmt = env.DB.prepare(
        `INSERT INTO stories (${STORY_COLUMNS.join(", ")})
         VALUES (${STORY_COLUMNS.map(() => "?").join(", ")})
         ON CONFLICT(url) DO NOTHING`
      );
      const batch = stories.map((s) => stmt.bind(...STORY_COLUMNS.map((c) => s[c] ?? null)));
      const results = await env.DB.batch(batch);
      const inserted = results.filter((r) => r.meta.changes > 0).length;
      return json({ inserted, skipped: stories.length - inserted });
    }

    if (path === "/stories" && request.method === "GET") {
      const { results } = await env.DB.prepare(
        "SELECT * FROM stories WHERE status = 'approved' ORDER BY date DESC"
      ).all();
      return json(results);
    }

    if (path === "/pending" && request.method === "GET") {
      const { results } = await env.DB.prepare(
        "SELECT * FROM stories WHERE status = 'pending' ORDER BY created_at ASC"
      ).all();
      return json(results);
    }

    const reviewMatch = path.match(/^\/(approve|reject)\/(\d+)$/);
    if (reviewMatch && request.method === "POST") {
      const [, action, id] = reviewMatch;
      const status = action === "approve" ? "approved" : "rejected";
      await env.DB.prepare(
        "UPDATE stories SET status = ?, reviewed_at = datetime('now') WHERE id = ?"
      ).bind(status, id).run();
      return json({ ok: true });
    }

    // ── R2 uploads — everything below requires ?key= ────────────────────────
    const key = url.searchParams.get("key");
    const keyErr = validateKey(key);
    if (keyErr) return new Response(keyErr, { status: 400 });

    // ── Init multipart upload ──────────────────────────────────────────────
    if (request.method === "POST" && path === "/init") {
      const upload = await env.BUCKET.createMultipartUpload(key);
      return Response.json({ uploadId: upload.uploadId });
    }

    // ── Upload a part ──────────────────────────────────────────────────────
    if (request.method === "PUT" && path === "/part") {
      const uploadId   = url.searchParams.get("uploadId");
      const partNumber = parseInt(url.searchParams.get("partNumber"), 10);
      if (!uploadId || !partNumber) return new Response("Missing params", { status: 400 });

      // Enforce part size limit
      const contentLength = parseInt(request.headers.get("Content-Length") || "0", 10);
      if (contentLength > MAX_PART_BYTES) {
        return new Response(
          `Part too large: ${contentLength} bytes (max ${MAX_PART_BYTES})`,
          { status: 413 }
        );
      }

      const upload = env.BUCKET.resumeMultipartUpload(key, uploadId);
      const part   = await upload.uploadPart(partNumber, request.body);
      return Response.json({ etag: part.etag, partNumber });
    }

    // ── Complete multipart upload ──────────────────────────────────────────
    if (request.method === "POST" && path === "/complete") {
      const uploadId = url.searchParams.get("uploadId");
      if (!uploadId) return new Response("Missing uploadId", { status: 400 });

      const parts  = await request.json();
      const upload = env.BUCKET.resumeMultipartUpload(key, uploadId);
      await upload.complete(parts);
      return Response.json({ ok: true });
    }

    // ── Abort ──────────────────────────────────────────────────────────────
    if (request.method === "DELETE" && path === "/abort") {
      const uploadId = url.searchParams.get("uploadId");
      if (uploadId) {
        const upload = env.BUCKET.resumeMultipartUpload(key, uploadId);
        await upload.abort();
      }
      return Response.json({ ok: true });
    }

    return new Response("Not found", { status: 404 });
  }
};
