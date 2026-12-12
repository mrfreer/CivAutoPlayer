// Cloudflare Pages Function: POST /api/push
// Accepts authenticated live-frame snapshots from the DigitalOcean Droplet and
// writes a single atomic `live.json` object into the `CIV_LIVE` R2 bucket.

const MAX_BODY_BYTES = 512 * 1024; // 512 KiB max (typical 320x200 PNG base64 is ~55 KiB)

async function timingSafeTokenEqual(provided, expected) {
  const enc = new TextEncoder();
  const [a, b] = await Promise.all([
    crypto.subtle.digest("SHA-256", enc.encode(provided)),
    crypto.subtle.digest("SHA-256", enc.encode(expected)),
  ]);
  return crypto.subtle.timingSafeEqual(a, b);
}

export async function onRequestPost(context) {
  const { request, env } = context;

  if (!env.CIV_LIVE || !env.PUSH_TOKEN) {
    return new Response(JSON.stringify({ ok: false, error: "server_not_configured" }), {
      status: 503,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  }

  const auth = request.headers.get("Authorization") || "";
  const match = auth.match(/^Bearer\s+(.+)$/);
  if (!match || !(await timingSafeTokenEqual(match[1], env.PUSH_TOKEN))) {
    return new Response(JSON.stringify({ ok: false, error: "unauthorized" }), {
      status: 401,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  }

  const contentLength = Number(request.headers.get("Content-Length") || "0");
  if (contentLength > MAX_BODY_BYTES) {
    return new Response(JSON.stringify({ ok: false, error: "payload_too_large" }), {
      status: 413,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  }

  const rawText = await request.text();
  if (rawText.length === 0 || rawText.length > MAX_BODY_BYTES) {
    return new Response(JSON.stringify({ ok: false, error: "invalid_payload_size" }), {
      status: 400,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  }

  let parsed;
  try {
    parsed = JSON.parse(rawText);
  } catch {
    return new Response(JSON.stringify({ ok: false, error: "invalid_json" }), {
      status: 400,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  }

  if (!parsed || typeof parsed !== "object" || typeof parsed.available !== "boolean") {
    return new Response(JSON.stringify({ ok: false, error: "invalid_schema" }), {
      status: 400,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  }

  const rawProgress = parsed.progress && typeof parsed.progress === "object" ? parsed.progress : {};
  const progress = {};
  for (const key of ["phase", "turns", "year"]) {
    const val = rawProgress[key];
    if ((typeof val === "string" || typeof val === "number") && String(val).length < 80) {
      progress[key] = val;
    }
  }

  const clean = {
    available: parsed.available,
    captured_at: typeof parsed.captured_at === "number" ? parsed.captured_at : null,
    refresh_seconds: 3,
    profile: String(parsed.profile || "Science First").slice(0, 60),
    message: String(parsed.message || "").slice(0, 160),
    progress,
  };

  if (clean.available) {
    const b64 = parsed.image_b64;
    if (
      typeof b64 !== "string" ||
      !b64.startsWith("iVBORw0KGgo") ||
      b64.length > MAX_BODY_BYTES ||
      !/^[A-Za-z0-9+/=]+$/.test(b64)
    ) {
      return new Response(JSON.stringify({ ok: false, error: "invalid_png_base64" }), {
        status: 400,
        headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
      });
    }
    clean.image_b64 = b64;
  }

  await env.CIV_LIVE.put("live.json", JSON.stringify(clean), {
    httpMetadata: {
      contentType: "application/json; charset=utf-8",
      cacheControl: "public, max-age=2",
    },
  });

  return new Response(JSON.stringify({ ok: true, captured_at: clean.captured_at }), {
    status: 200,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}
