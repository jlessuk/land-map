/**
 * Temporary upload worker for large R2 files.
 * Exposes a three-step multipart upload protocol:
 *
 *   POST /init?key=<objectKey>
 *     → { uploadId }
 *
 *   PUT /part?key=<key>&uploadId=<id>&partNumber=<n>   (body = chunk bytes)
 *     → { etag, partNumber }
 *
 *   POST /complete?key=<key>&uploadId=<id>   (body = JSON [{ partNumber, etag }, ...])
 *     → { ok: true }
 *
 *   DELETE /abort?key=<key>&uploadId=<id>
 *     → { ok: true }
 *
 * Secured by a shared secret in the Authorization header:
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

export default {
  async fetch(request, env) {
    // ── Auth check ─────────────────────────────────────────────────────────
    const auth = request.headers.get("Authorization") || "";
    if (auth !== `Bearer ${env.UPLOAD_SECRET}`) {
      return new Response("Unauthorized", { status: 401 });
    }

    const url = new URL(request.url);
    const key = url.searchParams.get("key");

    // ── Key validation ──────────────────────────────────────────────────────
    const keyErr = validateKey(key);
    if (keyErr) return new Response(keyErr, { status: 400 });

    const path = url.pathname;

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
