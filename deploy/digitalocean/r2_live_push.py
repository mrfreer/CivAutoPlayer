"""Zero-dependency Cloudflare R2 live-frame pusher for the DigitalOcean Droplet.

Reads only the bounded, public snapshot files produced by ``civ-live-view.service``
(``/run/civ-live/status.json`` and ``/run/civ-live/latest.png``) and pushes a single
atomic ``live.json`` snapshot outbound every 3 seconds (stdlib only).

Recommended mode — Cloudflare Pages Function push endpoint (stays inside all free tiers):
    CIV_PUSH_URL           e.g. ``https://civ.freerschool.com/api/push``
    CIV_PUSH_TOKEN         Bearer token matching the Pages Function ``PUSH_TOKEN`` secret

Optional direct R2 S3 mode (AWS SigV4):
    R2_ACCOUNT_ID          Cloudflare 32-hex account ID
    R2_BUCKET              Target R2 bucket name (e.g. ``civ-live``)
    R2_ACCESS_KEY_ID       R2 S3-compatible Access Key ID (scoped to that bucket only)
    R2_SECRET_ACCESS_KEY   R2 S3-compatible Secret Access Key

Common optional settings:
    CIV_LIVE_DIRECTORY     Source folder (default: ``/run/civ-live``)
    R2_PUSH_INTERVAL       Poll interval in seconds (default: ``3``)
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

MAX_PNG_BYTES = 360 * 1024  # 360 KiB raw PNG -> ~480 KiB base64 JSON
MAX_STATUS_BYTES = 8192


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sigv4_put(
    *,
    account_id: str,
    bucket: str,
    object_key: str,
    body: bytes,
    content_type: str,
    cache_control: str,
    access_key: str,
    secret_key: str,
    timeout: float = 8.0,
) -> None:
    host = f"{account_id}.r2.cloudflarestorage.com"
    canonical_uri = f"/{bucket}/{object_key.lstrip('/')}"
    url = f"https://{host}{canonical_uri}"

    now = _dt.datetime.now(_dt.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    region = "auto"
    service = "s3"

    payload_hash = hashlib.sha256(body).hexdigest()
    canonical_headers = (
        f"cache-control:{cache_control}\n"
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-amz-content-sha256:{payload_hash}\n"
        f"x-amz-date:{amz_date}\n"
    )
    signed_headers = "cache-control;content-type;host;x-amz-content-sha256;x-amz-date"
    canonical_request = "\n".join(
        ["PUT", canonical_uri, "", canonical_headers, signed_headers, payload_hash]
    )

    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )

    k_date = _sign(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _sign(k_date, region)
    k_service = _sign(k_region, service)
    k_signing = _sign(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth_header = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )

    req = urllib.request.Request(
        url,
        data=body,
        method="PUT",
        headers={
            "Authorization": auth_header,
            "Cache-Control": cache_control,
            "Content-Type": content_type,
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if not (200 <= resp.status < 300):
            raise RuntimeError(f"R2 PUT {object_key} failed with HTTP {resp.status}")


def _http_push(*, push_url: str, push_token: str, payload: bytes, timeout: float = 8.0) -> None:
    req = urllib.request.Request(
        push_url,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {push_token}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "CivAutoPlayer-LivePush/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if not (200 <= resp.status < 300):
            raise RuntimeError(f"Push POST failed with HTTP {resp.status}")


def _sanitize_status(raw: dict) -> dict:
    """Keep strictly public, bounded fields matching live_view.py."""
    progress = raw.get("progress") if isinstance(raw.get("progress"), dict) else {}
    clean_progress = {
        k: v
        for k, v in progress.items()
        if k in ("phase", "turns", "year")
        and isinstance(v, (str, int, float))
        and len(str(v)) < 80
    }
    raw_profile = raw.get("profile")
    profile = "Science First" if raw_profile in ("science", "Science first", "Science First", None, "") else str(raw_profile)[:60]
    return {
        "available": bool(raw.get("available")),
        "captured_at": raw.get("captured_at") if isinstance(raw.get("captured_at"), (int, float)) else None,
        "refresh_seconds": 3,
        "profile": profile,
        "message": str(raw.get("message") or "")[:160],
        "progress": clean_progress,
    }


def _read_snapshot(live_dir: Path) -> tuple[object, dict | None]:
    status_path = live_dir / "status.json"
    png_path = live_dir / "latest.png"
    if not status_path.is_file() or status_path.stat().st_size > MAX_STATUS_BYTES:
        return None, None
    raw = json.loads(status_path.read_text(encoding="utf-8"))
    clean = _sanitize_status(raw)
    if not clean["available"]:
        return ("offline", clean["message"]), clean
    stamp = clean.get("captured_at")
    if stamp is None or not png_path.is_file():
        return None, None
    png_bytes = png_path.read_bytes()
    if not (8 <= len(png_bytes) <= MAX_PNG_BYTES and png_bytes.startswith(b"\x89PNG\r\n\x1a\n")):
        return None, None
    clean["image_b64"] = base64.b64encode(png_bytes).decode("ascii")
    return stamp, clean


def main() -> int:
    push_url = os.environ.get("CIV_PUSH_URL", "").strip()
    push_token = os.environ.get("CIV_PUSH_TOKEN", "").strip()
    use_http_push = bool(push_url and push_token)

    if not use_http_push:
        account_id = os.environ["R2_ACCOUNT_ID"].strip()
        bucket = os.environ["R2_BUCKET"].strip()
        access_key = os.environ["R2_ACCESS_KEY_ID"].strip()
        secret_key = os.environ["R2_SECRET_ACCESS_KEY"].strip()
    else:
        account_id = bucket = access_key = secret_key = ""

    live_dir = Path(os.environ.get("CIV_LIVE_DIRECTORY", "/run/civ-live"))
    interval = max(2.0, float(os.environ.get("R2_PUSH_INTERVAL", "3")))

    last_pushed_stamp: object = None
    target_desc = push_url if use_http_push else f"r2://{bucket}"
    print(f"Starting Civ live pusher -> {target_desc} from {live_dir} every {interval:.1f}s", flush=True)

    while True:
        t0 = time.monotonic()
        try:
            stamp, snapshot = _read_snapshot(live_dir)
            if snapshot is not None and stamp != last_pushed_stamp:
                payload = json.dumps(snapshot, separators=(",", ":")).encode("utf-8")
                if use_http_push:
                    _http_push(push_url=push_url, push_token=push_token, payload=payload)
                else:
                    _sigv4_put(
                        account_id=account_id,
                        bucket=bucket,
                        object_key="live.json",
                        body=payload,
                        content_type="application/json; charset=utf-8",
                        cache_control="public, max-age=2",
                        access_key=access_key,
                        secret_key=secret_key,
                    )
                last_pushed_stamp = stamp
        except (OSError, ValueError, urllib.error.URLError, RuntimeError) as exc:
            print(f"Live push retryable error: {exc}", file=sys.stderr, flush=True)

        elapsed = time.monotonic() - t0
        time.sleep(max(0.5, interval - elapsed))


if __name__ == "__main__":
    raise SystemExit(main())
