#!/usr/bin/env python3
"""Xiaochai Image API command-line helper (images, video, speech/music).

Only uses the Python standard library (3.8+).
API key lookup order: env XIAOCHAI_API_KEY -> ~/.config/xiaochai/key
Base URL: env XIAOCHAI_BASE_URL, default https://api-hk.rainbowchaii.com/api/canvas/v1

Commands:
  login                         save an API key (hidden prompt, never echoed)
  balance                       show account balance
  models [--type T] [--q WORD]  list models with live prices (no key needed)
  image  -m MODEL -p PROMPT [--size WxH] [--quality Q] [-n N] [--ref FILE_OR_URL ...]
  video  -m MODEL -p PROMPT [--seconds S] [--aspect R] [--resolution R] [--ref ...]
  audio  -m MODEL -p TEXT [--voice V] [--instructions I] [--speed X] [--format F] [--set k=v ...]
  get    ID                     fetch a finished/unfinished image, video_* or audio_* task
Common: -o/--out DIR (default ./xiaochai-output), --task-id ID, --json (machine-readable output)
"""
import argparse
import base64
import getpass
import json
import mimetypes
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = os.environ.get("XIAOCHAI_BASE_URL", "https://api-hk.rainbowchaii.com/api/canvas/v1").rstrip("/")
KEY_FILE = os.path.expanduser("~/.config/xiaochai/key")
SITE = "https://rainbowchaii.com/open/"
UA = "xiaochai-image-skill/1.0"
JSON_OUT = False


def _ssl_context():
    """python.org builds on macOS often ship without CA certs; fall back to system / certifi bundles."""
    ctx = ssl.create_default_context()
    if ctx.get_ca_certs():
        return ctx
    for path in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):
        if os.path.exists(path):
            try:
                ctx.load_verify_locations(path)
                return ctx
            except ssl.SSLError:
                pass
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=_ssl_context())))


def die(msg, code=1):
    if JSON_OUT:
        print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    else:
        print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def get_key(required=True):
    k = os.environ.get("XIAOCHAI_API_KEY", "").strip()
    if not k and os.path.exists(KEY_FILE):
        k = open(KEY_FILE, encoding="utf-8").read().strip()
    if not k and required:
        die("No API key. Get one at %s (console -> API Key), then run: python3 %s login  "
            "(or set env XIAOCHAI_API_KEY)" % (SITE, os.path.abspath(__file__)))
    return k


HINTS = {
    401: "invalid API key",
    402: "insufficient balance or key quota - recharge at " + SITE,
    403: "key disabled/expired or not allowed to use this model",
    409: "task_id already used (not charged)",
    429: "too many concurrent requests (not charged) - wait and retry",
    503: "model temporarily unavailable - try another model",
}


def request(method, path, body=None, headers=None, timeout=900, auth=True, raw=None):
    url = path if path.startswith("http") else BASE + path
    h = {"User-Agent": UA}
    if auth:
        h["Authorization"] = "Bearer " + get_key()
    data = None
    if raw is not None:
        data = raw
    elif body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode("utf-8", "replace")
            return json.loads(txt) if txt.strip() else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(txt).get("error", {})
            msg = msg.get("message") if isinstance(msg, dict) else msg
        except Exception:
            msg = txt[:300]
        die("HTTP %d: %s%s" % (e.code, msg, (" (" + HINTS[e.code] + ")") if e.code in HINTS else ""))
    except urllib.error.URLError as e:
        raise ConnectionError(str(e.reason))


def download(url, out_dir, stem, default_ext):
    os.makedirs(out_dir, exist_ok=True)
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
    if not ext or len(ext) > 6:
        ext = default_ext
    path = os.path.join(out_dir, stem + ext)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
                while True:
                    chunk = r.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
            return os.path.abspath(path)
        except Exception as e:  # network blips: retry
            if attempt == 3:
                die("download failed (%s): %s" % (url, e))
            time.sleep(3 * (attempt + 1))


def save_b64(b64, out_dir, stem):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, stem + ".png")
    with open(path, "wb") as f:
        f.write(base64.b64decode(b64))
    return os.path.abspath(path)


def read_ref(ref):
    """Return (filename, bytes, mime) for a local file or URL."""
    if ref.startswith(("http://", "https://")):
        req = urllib.request.Request(ref, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
            mime = r.headers.get_content_type()
        name = os.path.basename(urllib.parse.urlparse(ref).path) or "ref"
    else:
        p = os.path.expanduser(ref)
        if not os.path.isfile(p):
            die("reference file not found: " + ref)
        data = open(p, "rb").read()
        name = os.path.basename(p)
        mime = mimetypes.guess_type(p)[0] or "application/octet-stream"
    return name, data, mime


def as_data_uri(ref):
    if ref.startswith(("http://", "https://")):
        return ref  # API accepts URLs directly
    name, data, mime = read_ref(ref)
    return "data:%s;base64,%s" % (mime, base64.b64encode(data).decode())


def multipart(fields, files):
    boundary = "----xiaochai" + uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        if v is None:
            continue
        out.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode())
    for field, (name, data, mime) in files:
        out.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
                    % (boundary, field, name, mime)).encode() + data + b"\r\n")
    out.append(("--%s--\r\n" % boundary).encode())
    return b"".join(out), "multipart/form-data; boundary=" + boundary


def emit(result, human_lines):
    if JSON_OUT:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("\n".join(human_lines))


def model_info(model_id):
    try:
        data = request("GET", "/models", auth=False, timeout=60).get("data", [])
    except ConnectionError:
        return None
    for m in data:
        if m.get("id") == model_id:
            return m
    die("unknown model '%s'. Run: python3 %s models" % (model_id, os.path.abspath(__file__)))


# ---------------- commands ----------------

def cmd_login(a):
    print("Paste your sk-xc- API key and press Enter. Nothing will appear while you paste - that is normal.")
    print("粘贴 sk-xc- 开头的密钥后直接按回车。粘贴时屏幕上不显示任何字，这是正常的。")
    k = getpass.getpass("API key: ").strip()
    if not k.startswith("sk-xc-"):
        die("that does not look like a Xiaochai key (should start with sk-xc-)")
    os.makedirs(os.path.dirname(KEY_FILE), exist_ok=True)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(k + "\n")
    os.environ["XIAOCHAI_API_KEY"] = k
    print("Saved to %s (permission 600). Testing..." % KEY_FILE)
    cmd_balance(a)


def cmd_balance(a):
    root = BASE[:-3] if BASE.endswith("/v1") else BASE
    r = request("GET", root + "/open-api/balance", timeout=60)
    avail = r.get("availableCny", r.get("balanceCny"))
    free = [g for g in (r.get("freeImages") or []) if g.get("remaining")]
    lines = ["Available for this key: CNY %s (account balance CNY %s)" % (avail, r.get("balanceCny"))]
    for g in free:
        lines.append("Free images left: %s (models: %s, 1 image per request)" % (g["remaining"], ", ".join(g.get("models") or [])))
    lines.append("Recharge / manage keys: " + SITE)
    emit({"ok": True, "available_cny": avail, "balance_cny": r.get("balanceCny"), "free_images": free,
          "key_quota_cny": r.get("keyQuotaCny"), "key_spent_cny": r.get("keySpentCny")}, lines)


def cmd_models(a):
    data = request("GET", "/models", auth=False, timeout=60).get("data", [])
    rows = []
    for m in data:
        if a.type and m.get("type") != a.type:
            continue
        if a.q and a.q.lower() not in (m.get("id", "") + m.get("name", "") + m.get("description", "")).lower():
            continue
        if not m.get("available", True) and not a.all:
            continue
        rows.append(m)
    if JSON_OUT:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    for m in rows:
        price = m.get("price_cny")
        if price is None and isinstance(m.get("price"), dict):
            price = "in %s / out %s per 1M tokens" % (m["price"].get("input"), m["price"].get("output"))
        extra = ""
        if m.get("type") == "video" and m.get("seconds"):
            extra = " | %s-%ss %s" % (m["seconds"][0], m["seconds"][-1], "/".join(m.get("aspect_ratios") or []))
        if m.get("queue"):
            extra += " | queue %s" % m["queue"]
        print("%-34s %-6s CNY %s/%s  %s%s\n    %s" % (m.get("id"), m.get("type"), price, m.get("unit", ""),
                                                    m.get("name", ""), extra, (m.get("description") or "")[:160]))
    print("\n%d models. Prices are live; billed per image / per second or clip / per usage. Failures are refunded." % len(rows))


def finish_images(resp, a, model):
    paths = []
    stem = a.name or time.strftime("%Y%m%d-%H%M%S")
    for i, item in enumerate(resp.get("data") or []):
        s = stem if len(resp["data"]) == 1 else "%s-%d" % (stem, i + 1)
        if item.get("url"):
            paths.append(download(item["url"], a.out, s, ".png"))
        elif item.get("b64_json"):
            paths.append(save_b64(item["b64_json"], a.out, s))
    tid = resp.get("task_id") or resp.get("id")
    emit({"ok": True, "model": model, "id": resp.get("id"), "task_id": resp.get("task_id"), "files": paths},
         ["Saved %d image(s):" % len(paths)] + ["  " + p for p in paths] + ["task id: %s" % tid])


def cmd_image(a):
    info = model_info(a.model)
    if info and info.get("type") != "image":
        die("%s is a %s model; use the '%s' command" % (a.model, info.get("type"), info.get("type")))
    task_id = a.task_id or "skill-" + uuid.uuid4().hex[:20]
    if not JSON_OUT and info:
        print("Model %s (%s), CNY %s per %s. Generating... (task id %s)"
              % (a.model, info.get("name"), info.get("price_cny"), info.get("unit"), task_id), file=sys.stderr)
    try:
        if a.ref:
            fields = {"model": a.model, "prompt": a.prompt, "size": a.size, "quality": a.quality,
                      "n": str(a.n) if a.n else None, "response_format": "url", "task_id": task_id}
            files = [("image", read_ref(r)) for r in a.ref]
            raw, ctype = multipart(fields, files)
            resp = request("POST", "/images/edits", raw=raw, headers={"Content-Type": ctype}, timeout=a.timeout)
        else:
            body = {"model": a.model, "prompt": a.prompt, "response_format": "url", "task_id": task_id}
            if a.size:
                body["size"] = a.size
            if a.quality:
                body["quality"] = a.quality
            if a.n:
                body["n"] = a.n
            resp = request("POST", "/images/generations", body=body, timeout=a.timeout)
    except (ConnectionError, TimeoutError, OSError) as e:
        print("Connection dropped (%s). The server keeps generating; polling task %s ..." % (e, task_id), file=sys.stderr)
        resp = poll_image(task_id)
    finish_images(resp, a, a.model)


def poll_image(task_id, max_wait=1800):
    t0 = time.time()
    while True:
        try:
            r = request("GET", "/images/%s?response_format=url" % urllib.parse.quote(task_id), timeout=120)
        except ConnectionError:
            r = {"status": "processing"}
        st = r.get("status")
        if r.get("data") and st in (None, "succeeded"):
            return r
        if st == "failed":
            die("generation failed (refunded): %s" % json.dumps(r.get("error"), ensure_ascii=False))
        if time.time() - t0 > max_wait:
            die("still processing after %ds; check later with: get %s" % (max_wait, task_id))
        time.sleep(10)


def poll_async(kind, tid, max_wait):
    path = "/videos/%s" % tid if kind == "video" else "/audio/generations/%s" % tid
    t0 = time.time()
    last = None
    while True:
        try:
            r = request("GET", path, timeout=120)
        except ConnectionError:
            r = {"status": "in_progress"}
        st = r.get("status")
        if st != last and not JSON_OUT:
            print("status: %s (%ds)" % (st, time.time() - t0), file=sys.stderr)
            last = st
        if st in ("completed", "succeeded"):
            return r
        if st in ("failed", "cancelled", "expired"):
            err = r.get("error") or {}
            die("%s failed (refunded): %s" % (kind, err.get("message") if isinstance(err, dict) else err))
        if time.time() - t0 > max_wait:
            die("still running after %ds. Check later with: get %s" % (max_wait, tid))
        time.sleep(15)


def cmd_video(a):
    info = model_info(a.model)
    if info and info.get("type") != "video":
        die("%s is not a video model" % a.model)
    body = {"model": a.model, "prompt": a.prompt}
    for k in ("seconds", "aspect_ratio", "resolution"):
        if getattr(a, k):
            body[k] = getattr(a, k)
    if a.ref:
        body["images"] = [as_data_uri(r) for r in a.ref]
    if not JSON_OUT and info:
        eta = info.get("eta_seconds")
        print("Model %s (%s), CNY %s per %s.%s" % (a.model, info.get("name"), info.get("price_cny"), info.get("unit"),
              " Usually ~%d min." % max(1, eta // 60) if eta else ""), file=sys.stderr)
    r = request("POST", "/videos", body=body, timeout=300)
    tid = r.get("id")
    if not JSON_OUT:
        print("Submitted %s, charged up front CNY %s (refunded on failure)." % (tid, r.get("price_cny")), file=sys.stderr)
    if a.no_wait:
        emit({"ok": True, "id": tid, "status": r.get("status")}, ["Task %s submitted. Check with: get %s" % (tid, tid)])
        return
    done_video(poll_async("video", tid, a.max_wait), a)


def done_video(r, a):
    url = r.get("url") or (r.get("video") or {}).get("url")
    if not url:
        die("finished but no video url: " + json.dumps(r, ensure_ascii=False)[:300])
    p = download(url, a.out, a.name or r.get("id", "video"), ".mp4")
    emit({"ok": True, "id": r.get("id"), "file": p, "price_cny": r.get("price_cny")}, ["Saved video: " + p])


def cmd_audio(a):
    info = model_info(a.model)
    if info and info.get("type") != "audio":
        die("%s is not an audio model" % a.model)
    body = {"model": a.model, "prompt": a.prompt}
    for k in ("voice", "instructions", "speed", "format"):
        if getattr(a, k) is not None:
            body[k] = getattr(a, k)
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        try:
            body[k] = json.loads(v)
        except ValueError:
            body[k] = v
    if a.ref:
        body["audios"] = [as_data_uri(r) for r in a.ref]
    r = request("POST", "/audio/generations", body=body, timeout=300)
    tid = r.get("id")
    if r.get("status") not in ("completed", "succeeded"):
        r = poll_async("audio", tid, a.max_wait)
    done_audio(r, a)


def done_audio(r, a):
    urls = [f.get("url") for f in (r.get("files") or []) if f.get("url")] or ([r["url"]] if r.get("url") else [])
    stem = a.name or r.get("id", "audio")
    paths = [download(u, a.out, stem if len(urls) == 1 else "%s-%d" % (stem, i + 1), ".mp3") for i, u in enumerate(urls)]
    emit({"ok": True, "id": r.get("id"), "files": paths, "price_cny": r.get("price_cny")},
         ["Saved %d audio file(s):" % len(paths)] + ["  " + p for p in paths] +
         ["price: CNY %s%s" % (r.get("price_cny"), "" if r.get("price_final", True) else " (estimate)")])


def cmd_get(a):
    if a.id.startswith("video_"):
        r = request("GET", "/videos/" + a.id, timeout=120)
        if r.get("status") == "completed":
            done_video(r, a)
        else:
            emit({"ok": True, "id": a.id, "status": r.get("status")}, ["%s: %s" % (a.id, r.get("status"))])
    elif a.id.startswith("audio_"):
        r = request("GET", "/audio/generations/" + a.id, timeout=120)
        if r.get("status") in ("completed", "succeeded"):
            done_audio(r, a)
        else:
            emit({"ok": True, "id": a.id, "status": r.get("status")}, ["%s: %s" % (a.id, r.get("status"))])
    else:
        r = request("GET", "/images/%s?response_format=url" % urllib.parse.quote(a.id), timeout=120)
        if r.get("data"):
            finish_images(r, a, r.get("model"))
        else:
            emit({"ok": True, "id": a.id, "status": r.get("status")}, ["%s: %s" % (a.id, r.get("status"))])


def main():
    global JSON_OUT
    p = argparse.ArgumentParser(description="Xiaochai Image API helper", formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("-o", "--out", default="xiaochai-output", help="output folder")
        sp.add_argument("--name", help="output file name without extension")
        sp.add_argument("--json", action="store_true", help="machine-readable output")

    sp = sub.add_parser("login"); sp.add_argument("--json", action="store_true")
    sp = sub.add_parser("balance"); sp.add_argument("--json", action="store_true")
    sp = sub.add_parser("models")
    sp.add_argument("--type", choices=["image", "video", "audio", "text"])
    sp.add_argument("--q", help="filter by keyword")
    sp.add_argument("--all", action="store_true", help="include unavailable models")
    sp.add_argument("--json", action="store_true")

    sp = sub.add_parser("image"); common(sp)
    sp.add_argument("-m", "--model", required=True)
    sp.add_argument("-p", "--prompt", required=True)
    sp.add_argument("--size", help="e.g. 1024x1024, 1536x1024, 1024x1536, 2048x2048, 3840x2160")
    sp.add_argument("--quality", help="model specific, e.g. low/medium/high")
    sp.add_argument("-n", type=int, help="images per request (max 4, default 1)")
    sp.add_argument("--ref", nargs="+", help="reference image file(s) or URL(s) -> image edit")
    sp.add_argument("--task-id")
    sp.add_argument("--timeout", type=int, default=900)

    sp = sub.add_parser("video"); common(sp)
    sp.add_argument("-m", "--model", required=True)
    sp.add_argument("-p", "--prompt", required=True)
    sp.add_argument("--seconds", type=int)
    sp.add_argument("--aspect", dest="aspect_ratio")
    sp.add_argument("--resolution")
    sp.add_argument("--ref", nargs="+", help="reference image file(s) or URL(s)")
    sp.add_argument("--no-wait", action="store_true")
    sp.add_argument("--max-wait", type=int, default=2400)

    sp = sub.add_parser("audio"); common(sp)
    sp.add_argument("-m", "--model", required=True)
    sp.add_argument("-p", "--prompt", required=True, help="text to read, or a music/sfx description")
    sp.add_argument("--voice")
    sp.add_argument("--instructions")
    sp.add_argument("--speed", type=float)
    sp.add_argument("--format")
    sp.add_argument("--ref", nargs="+", help="reference audio (voice clone / seed-audio)")
    sp.add_argument("--set", nargs="+", metavar="k=v", help="extra fields, e.g. lyrics=... instrumental=true voice_consent=true")
    sp.add_argument("--max-wait", type=int, default=1200)

    sp = sub.add_parser("get"); common(sp)
    sp.add_argument("id")

    a = p.parse_args()
    JSON_OUT = getattr(a, "json", False)
    try:
        {"login": cmd_login, "balance": cmd_balance, "models": cmd_models, "image": cmd_image,
         "video": cmd_video, "audio": cmd_audio, "get": cmd_get}[a.cmd](a)
    except (ConnectionError, OSError) as e:
        die("network error: %s" % e)


if __name__ == "__main__":
    main()
