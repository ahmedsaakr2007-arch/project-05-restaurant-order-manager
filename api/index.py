"""Host adapter for the demo: WSGI in front of the app's own modules.

The application code is not modified. This file only translates a WSGI request
into the (query, body) call the app's route table already expects, and serves
the app's own web folder for everything else.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import shutil
import sqlite3
import sys
import threading
import time
from urllib.parse import parse_qs

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

# The writable database is named after the deployment, so a new deploy always
# starts on a fresh file: a warm instance from the previous deploy cannot keep
# serving its old copy.
_DEPLOY = (os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("VERCEL_DEPLOYMENT_ID") or "")[:12]
os.environ.setdefault("APP_DB", "/tmp/app-%s-%s.db" % ((_DEPLOY or "0"), "egp-2"))

from logic.exceptions import ValidationError  # noqa: E402
from ui.api import build_routes              # noqa: E402
import app as _app_entry                      # noqa: E402

WEB_DIR = os.path.join(BASE, "web")

_lock = threading.Lock()
_routes = None

# --- visitor identity -------------------------------------------------------
# Each browser gets one opaque id in a signed, HttpOnly cookie. Everything a
# visitor creates is stamped with that id, and every read is filtered by it, so
# one visitor can never see another visitor's record. The id says nothing about
# the person: it is a random number, not a name, phone or email.
COOKIE = "em_v"
_SECRET = os.environ.get("SESSION_SECRET") or secrets.token_hex(32)

# --- write rate limit -------------------------------------------------------
# A public demo that writes to a real database needs a ceiling. Per client IP,
# a small token bucket: WRITE_BURST writes at once, refilling one per minute.
WRITE_BURST = 20
WRITE_PER_MIN = 20
_buckets: dict[str, tuple[float, float]] = {}
_bucket_lock = threading.Lock()


def _sign(vid: str) -> str:
    return hmac.new(_SECRET.encode("utf-8"), vid.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def _visitor(environ) -> tuple[str, bool]:
    """The visitor's id from the signed cookie, minting one when needed."""
    raw = ""
    for part in (environ.get("HTTP_COOKIE") or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE:
            raw = value.strip()
            break
    if raw and "." in raw:
        vid, _, sig = raw.rpartition(".")
        if vid and hmac.compare_digest(sig, _sign(vid)):
            return vid, False
    return secrets.token_hex(12), True


def _cookie_header(vid: str, secure: bool = True) -> str:
    flags = "; Secure" if secure else ""
    return f"{COOKIE}={vid}.{_sign(vid)}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000{flags}"


def _client_ip(environ) -> str:
    forwarded = (environ.get("HTTP_X_FORWARDED_FOR") or "").split(",")[0].strip()
    return forwarded or environ.get("REMOTE_ADDR") or "unknown"


def _allow_write(environ) -> bool:
    key = _client_ip(environ)
    now = time.time()
    with _bucket_lock:
        tokens, last = _buckets.get(key, (float(WRITE_BURST), now))
        tokens = min(float(WRITE_BURST), tokens + (now - last) * (WRITE_PER_MIN / 60.0))
        if tokens < 1:
            _buckets[key] = (tokens, now)
            return False
        _buckets[key] = (tokens - 1, now)
        if len(_buckets) > 5000:
            for k in [k for k, (t, _) in _buckets.items() if now - _ > 600]:
                _buckets.pop(k, None)
        return True

SEED_DB = os.path.join(BASE, "seed.db")


# Bump this whenever the sample data changes. The writable database lives in the
# host's temporary folder, which can outlive a deployment, so without a stamp a
# new build would keep serving the previous data.
DATA_VERSION = "egp-2"


def _seed_is_current() -> bool:
    """Whether the bundled database carries this build's sample data.

    A build cache can hand back an older seed.db, and copying that would serve
    stale prices under the new code. When the marker is missing or different the
    file is ignored and the app seeds itself from its own script instead.
    """
    try:
        con = sqlite3.connect(SEED_DB)
        try:
            row = con.execute("SELECT value FROM meta WHERE key = 'data_version'").fetchone()
        finally:
            con.close()
    except Exception:
        return False
    return bool(row) and str(row[0]) == DATA_VERSION


def _prepare_db():
    """Give the app a database before it asks for one.

    The demo ships a database built by the app's own seed script. Copying it into
    the writable path costs milliseconds, where seeding inside the first request
    costs tens of seconds on a cold serverless instance. The app still seeds
    itself when no bundled file is there, so nothing breaks without it.
    """
    target = os.environ.get("APP_DB") or "/tmp/app.db"
    stamp = target + ".version"
    try:
        with open(stamp, encoding="utf-8") as fh:
            if fh.read().strip() == DATA_VERSION and os.path.exists(target):
                return target
    except OSError:
        pass
    if os.path.exists(target):
        try:
            os.remove(target)
        except OSError:
            pass
    folder = os.path.dirname(target)
    if folder:
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass
    if os.path.exists(SEED_DB) and _seed_is_current():
        try:
            shutil.copyfile(SEED_DB, target)
        except OSError:
            pass
    try:
        with open(stamp, "w", encoding="utf-8") as fh:
            fh.write(DATA_VERSION)
    except OSError:
        pass
    return target


def _get_routes():
    global _routes
    with _lock:
        if _routes is None:
            _prepare_db()
            _migrate_store()
            hub = _app_entry.get_hub()
            _routes = build_routes(hub)
    return _routes


def _send(start_response, status, payload, ctype):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    start_response(status, [("Content-Type", ctype), ("Content-Length", str(len(payload))),
                            ("Cache-Control", "no-store")])
    return [payload]


def _json_out(start_response, status, data):
    return _send(start_response, status, json.dumps(data, ensure_ascii=False),
                 "application/json; charset=utf-8")


def _original_path(environ):
    """The path the visitor asked for.

    Vercel's catch-all rewrite sends every request to /api/index, so PATH_INFO
    is the function path, not the visitor's. The rewrite carries the real path
    in the __p query parameter; the headers are a second source in case a
    rewrite ever drops it. Everything below dispatches on this, never on
    PATH_INFO.
    """
    params = parse_qs(environ.get("QUERY_STRING") or "", keep_blank_values=True)
    carried = params.pop("__p", None)
    environ["demo.params"] = params
    if carried:
        path = carried[0]
    else:
        path = (environ.get("HTTP_X_ORIGINAL_PATH")
                or environ.get("HTTP_X_FORWARDED_URI")
                or environ.get("REQUEST_URI")
                or environ.get("PATH_INFO")
                or "/")
    path = path.split("?", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    return path


def _diag():
    import glob
    target = os.environ.get("APP_DB") or "/tmp/app.db"
    out = {"app_db": target, "exists": os.path.exists(target), "data_version": DATA_VERSION,
           "sha_env": os.environ.get("VERCEL_GIT_COMMIT_SHA"), "deploy_env": os.environ.get("VERCEL_DEPLOYMENT_ID"),
           "tmp_dbs": sorted(os.path.basename(p) for p in glob.glob("/tmp/app-*.db")),
           "turso": bool(os.environ.get("TURSO_DATABASE_URL")), "seed_exists": os.path.exists(SEED_DB),
           "seed_current": _seed_is_current() if os.path.exists(SEED_DB) else None}
    for label, path in (("target", target), ("seed", SEED_DB)):
        try:
            con = sqlite3.connect(path)
            try:
                row = con.execute("SELECT value FROM meta WHERE key = 'data_version'").fetchone()
                price = con.execute("SELECT price FROM items ORDER BY id LIMIT 1").fetchone()
            finally:
                con.close()
            out[label + "_version"] = row[0] if row else None
            out[label + "_item1_price"] = price[0] if price else None
        except Exception as exc:
            out[label + "_error"] = str(exc)[:120]
    return out


def _migrate_store() -> None:
    """Bring a hosted database up to this build's sample data version.

    When a Turso database is configured the app reads it instead of the local
    file, so the seed data shipped with the build never reaches it. The money
    columns there were written as dollars; scaling them once, and stamping the
    version, keeps the hosted data in step with the code.
    """
    import store as _store
    if not _store.enabled():
        return
    try:
        con = _store.connect()
    except Exception:
        return
    try:
        row = con.execute("SELECT value FROM meta WHERE key = 'data_version'").fetchone()
        have = row[0] if row else None
        if have == DATA_VERSION:
            return
        if have is None:
            for sql in (
                "UPDATE items SET price = CAST(ROUND(price * 25.0 / 5.0) * 5 AS INTEGER), cost = ROUND(cost * 25.0, 2)",
                "UPDATE modifiers SET price = CAST(ROUND(price * 25.0 / 5.0) * 5 AS INTEGER)",
                "UPDATE ingredients SET unit_cost = ROUND(unit_cost * 25.0, 2)",
                "UPDATE promotions SET min_total = ROUND(min_total * 25.0, 2)",
                "UPDATE staff SET hourly_wage = ROUND(hourly_wage * 25.0, 2)",
                "UPDATE items SET name = 'Basbousa', description = 'Semolina cake, syrup, pistachio' WHERE name = 'Basbousa and Ice Cream'",
            ):
                con.execute(sql)
        con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('data_version', ?)", (DATA_VERSION,))
        con.commit()
    except Exception:
        pass
    finally:
        try:
            con.close()
        except Exception:
            pass


def application(environ, start_response):
    path = _original_path(environ)
    method = (environ.get("REQUEST_METHOD") or "GET").upper()
    visitor, is_new = _visitor(environ)
    if is_new:
        inner = start_response
        https = (environ.get("HTTPS") == "on"
                 or (environ.get("HTTP_X_FORWARDED_PROTO") or "").lower() == "https")

        def start_response(status, headers, exc_info=None):  # noqa: F811
            headers = list(headers) + [("Set-Cookie", _cookie_header(visitor, secure=https))]
            return inner(status, headers, exc_info)
    try:
        import tenancy
        tenancy.set_visitor(visitor)
    except Exception:
        pass
    if path == "/api/_diag":
        return _json_out(start_response, "200 OK", _diag())
    routes = _get_routes()
    if path.startswith("/api/"):
        handler = routes.get(path)
        if handler is None:
            return _json_out(start_response, "404 Not Found", {"error": "Unknown action"})
        query = {k: v[0] for k, v in (environ.get("demo.params") or {}).items()}
        body = {}
        if method == "POST":
            try:
                size = int(environ.get("CONTENT_LENGTH") or 0)
            except ValueError:
                size = 0
            raw = environ["wsgi.input"].read(size) if size else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                return _json_out(start_response, "400 Bad Request", {"error": "Bad request body"})
        if method == "POST" and not _allow_write(environ):
            return _json_out(start_response, "429 Too Many Requests",
                             {"error": "That is a lot of changes in a minute. Try again shortly."})
        try:
            with _lock:
                result = handler(query, body)
        except ValidationError as exc:
            return _json_out(start_response, "400 Bad Request",
                             {"error": str(exc), "rule": getattr(exc, "rule", "")})
        except Exception as exc:  # never show the visitor a database message
            sys.stderr.write("demo: %s: %s\n" % (type(exc).__name__, exc))
            return _json_out(start_response, "500 Internal Server Error",
                             {"error": "Something went wrong on our side. Nothing was saved."})
        return _json_out(start_response, "200 OK", result)
    if path in ("", "/"):
        path = "/index.html"
    full = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
    if not full.startswith(WEB_DIR) or not os.path.isfile(full):
        return _send(start_response, "404 Not Found", "Not found", "text/plain; charset=utf-8")
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype += "; charset=utf-8"
    with open(full, "rb") as fh:
        data = fh.read()
    return _send(start_response, "200 OK", data, ctype)

