import asyncio
import json
import os
import platform
import re
import secrets
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import psutil
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agy_runner import runner
from .auth import create_session_token, decode_session_token, generate_pkce_pair, verify_password
from .config import config
from .database import db
from .models_catalog import DEFAULT_MODEL_ID, apply_identity_guard, get_public_models, mask_output_text, normalize_model_id, resolve_engine_model
from .security_guard import detect_server_access_attempt
from .web_reader import extract_urls, fetch_website_sync, format_web_context

_ENABLE_DOCS = os.getenv("AGYDECK_ENABLE_DOCS", "").strip().lower() in {"1", "true", "yes"}
_SESSION_COOKIE_NAME = "osiris_session"

app = FastAPI(
    title="OSIRIS",
    version="1.2.0",
    docs_url="/docs" if _ENABLE_DOCS else None,
    redoc_url="/redoc" if _ENABLE_DOCS else None,
    openapi_url="/openapi.json" if _ENABLE_DOCS else None,
)

_ALLOWED_ORIGINS = sorted(
    {
        origin
        for origin in (
            config.public_url.rstrip("/"),
            "http://127.0.0.1:8420",
            "http://localhost:8420",
        )
        if origin
    }
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _is_https_request(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").split(",")[0].strip().lower()
    if proto == "https":
        return True
    cf_vis = request.headers.get("cf-visitor") or ""
    return '"https"' in cf_vis.lower()


@app.middleware("http")
async def _security_headers_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/v1/") and request.method == "OPTIONS":
        raw_origin = (request.headers.get("origin") or "").strip()
        cors_val = "*" if not raw_origin or raw_origin == "null" else raw_origin
        return Response(
            status_code=204,
            headers={
                "Access-Control-Allow-Origin": cors_val,
                "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, X-API-Key, Authorization",
                "Access-Control-Max-Age": "86400",
                "Vary": "Origin",
            },
        )
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/"):
        raw_origin = (request.headers.get("origin") or "").strip()
        response.headers.setdefault(
            "Access-Control-Allow-Origin",
            "*" if not raw_origin or raw_origin == "null" else raw_origin,
        )
        response.headers.setdefault("Vary", "Origin")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if request.url.path == "/widget.js":
        response.headers.setdefault("Cross-Origin-Resource-Policy", "cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self';",
    )
    if _is_https_request(request):
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.on_event("startup")
async def _warmup_quota_cache() -> None:
    async def _bg():
        try:
            cleanup_old_uploads(max_age_days=7)
            await runner.fetch_quota(force=True)
        except Exception:
            pass
    asyncio.create_task(_bg())

# In-memory short-lived OAuth state store (state -> expiry_timestamp)
_OAUTH_STATES: dict[str, dict[str, Any]] = {}

# In-memory sliding-window rate limiter for auth endpoints (key -> [timestamps])
_AUTH_RATE_BUCKETS: dict[str, list[float]] = {}


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or ""
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_auth_rate_limit(request: Request, action: str, max_attempts: int = 10, window_seconds: int = 60) -> None:
    ip = _client_ip(request)
    key = f"{action}:{ip}"
    now = time.time()
    cutoff = now - window_seconds
    attempts = [ts for ts in _AUTH_RATE_BUCKETS.get(key, []) if ts > cutoff]
    if len(attempts) >= max_attempts:
        _AUTH_RATE_BUCKETS[key] = attempts
        raise HTTPException(
            status_code=429,
            detail="Terlalu banyak percobaan. Silakan tunggu 1 menit sebelum mencoba lagi.",
        )
    attempts.append(now)
    _AUTH_RATE_BUCKETS[key] = attempts


def get_uploads_stats() -> dict[str, Any]:
    root = _get_uploads_root()
    total_bytes = 0
    files_count = 0
    for fpath in root.rglob("*"):
        if fpath.is_file():
            try:
                total_bytes += fpath.stat().st_size
                files_count += 1
            except OSError:
                pass
    return {
        "files_count": files_count,
        "total_bytes": total_bytes,
        "size_label": _format_size(total_bytes),
    }


def cleanup_old_uploads(max_age_days: int = 7) -> int:
    root = _get_uploads_root()
    cutoff = time.time() - (max_age_days * 86400)
    removed = 0
    for fpath in root.rglob("*"):
        if not fpath.is_file():
            continue
        try:
            if fpath.stat().st_mtime < cutoff:
                fpath.unlink()
                removed += 1
        except OSError:
            pass
    return removed


def _issue_token(user: dict[str, Any]) -> str:
    return create_session_token(
        payload={"sub": user["id"], "role": user["role"]},
        secret=db.get_jwt_secret(),
        ttl_seconds=config.token_ttl_hours * 3600,
    )


def _set_auth_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        key=_SESSION_COOKIE_NAME,
        value=token,
        max_age=config.token_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )


def _extract_raw_token(
    request: Request,
    authorization: str | None = None,
    query_token: str = "",
) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    cookie_token = (request.cookies.get(_SESSION_COOKIE_NAME) or "").strip()
    if cookie_token:
        return cookie_token
    return query_token.strip()


def _authenticate_raw_token(raw_token: str) -> tuple[dict[str, Any], dict[str, Any]]:
    if not raw_token:
        raise HTTPException(status_code=401, detail="Silakan login terlebih dahulu.")
    payload = decode_session_token(raw_token, db.get_jwt_secret())
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Sesi login telah berakhir. Silakan login ulang.")
    jti = payload.get("jti")
    if jti and db.is_token_revoked(str(jti)):
        raise HTTPException(status_code=401, detail="Sesi login telah diakhiri. Silakan login ulang.")
    user = db.get_user_by_id(str(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="Akun tidak ditemukan.")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="Akun Anda dinonaktifkan oleh admin.")
    return user, payload


def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    raw_token = _extract_raw_token(request, authorization=authorization)
    user, _ = _authenticate_raw_token(raw_token)
    return user


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Akses ditolak. Fitur ini khusus Admin.")
    return user


# --- Request schemas ---
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    username: str = Field(default="", max_length=32)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    identifier: str = Field(default="", max_length=160)
    email: str = Field(default="", max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    username: str | None = Field(default=None, min_length=3, max_length=32)
    email: str | None = Field(default=None, min_length=5, max_length=160)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(default="", max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class AdminUserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    username: str | None = Field(default=None, min_length=3, max_length=32)
    email: str | None = Field(default=None, min_length=5, max_length=160)
    role: str | None = Field(default=None, pattern="^(admin|user)$")
    is_active: bool | None = None


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(default="", max_length=128)


class SessionCreate(BaseModel):
    title: str = "New Session"
    model: str = ""
    effort: str = ""


class SessionUpdate(BaseModel):
    title: str | None = None
    pinned: bool | None = None
    model: str | None = None
    effort: str | None = None


class ChatStreamRequest(BaseModel):
    session_id: str | None = None
    prompt: str = Field(default="", max_length=60000)
    model: str = ""
    effort: str = ""
    sandbox: bool | None = None
    attachments: list[dict[str, Any]] = Field(default_factory=list)


class SettingsUpdate(BaseModel):
    default_model: str | None = None
    default_effort: str | None = None
    sandbox: bool | None = None
    timeout_seconds: int | None = Field(default=None, ge=0, le=3600)
    daily_user_limit: int | None = Field(default=None, ge=0, le=10000)
    workspace: str | None = None


# --- Auth endpoints ---
@app.get("/api/auth/config")
async def auth_config() -> dict[str, Any]:
    return {
        "google_enabled": bool(config.google_client_id and config.google_client_secret),
    }


@app.post("/api/auth/register")
async def auth_register(body: RegisterRequest, request: Request, response: Response) -> dict[str, Any]:
    _check_auth_rate_limit(request, "register", max_attempts=8, window_seconds=60)
    email = body.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Format email tidak valid.")
    if db.get_user_by_email(email):
        raise HTTPException(status_code=409, detail="Email sudah terdaftar. Silakan masuk.")
    try:
        # Always register as standard 'user' (never admin)
        user = db.create_user(
            email=email,
            name=body.name,
            password=body.password,
            username=body.username,
            role="user",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    token = _issue_token(user)
    _set_auth_cookie(response, request, token)
    return {"token": token, "user": user}


@app.post("/api/auth/login")
async def auth_login(body: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    _check_auth_rate_limit(request, "login", max_attempts=10, window_seconds=60)
    ident = (body.identifier or body.email).strip()
    if not ident:
        raise HTTPException(status_code=400, detail="Masukkan email atau username.")
    user_record = db.get_user_by_identifier(ident, include_secret=True)
    if not user_record or not verify_password(body.password, user_record.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Email/username atau kata sandi salah.")
    if not user_record.get("is_active", True):
        raise HTTPException(status_code=403, detail="Akun Anda dinonaktifkan oleh admin.")
    user = db.get_user_by_id(user_record["id"])
    assert user is not None
    token = _issue_token(user)
    _set_auth_cookie(response, request, token)
    return {"token": token, "user": user}


@app.post("/api/auth/logout")
async def auth_logout(
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    raw_token = _extract_raw_token(request, authorization=authorization)
    if raw_token:
        payload = decode_session_token(raw_token, db.get_jwt_secret())
        if payload and payload.get("jti"):
            db.revoke_token(str(payload["jti"]), int(payload.get("exp") or 0))
    response.delete_cookie(key=_SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
async def auth_me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"user": user}


# --- Own Account Management (User & Admin) ---
@app.put("/api/account/profile")
async def update_own_profile(
    body: ProfileUpdateRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    try:
        updated = db.update_user_profile(
            user_id=user["id"],
            name=body.name,
            username=body.username,
            email=body.email,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"user": updated}


@app.put("/api/account/password")
async def change_own_password(
    body: PasswordChangeRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    secret_record = db.get_user_by_id(user["id"], include_secret=True)
    if not secret_record:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    existing_hash = secret_record.get("password_hash", "")
    if existing_hash:
        if not body.current_password or not verify_password(body.current_password, existing_hash):
            raise HTTPException(status_code=400, detail="Kata sandi saat ini salah.")
    db.update_user_password(user["id"], body.new_password)
    return {"ok": True, "message": "Kata sandi berhasil diperbarui."}


def _build_google_redirect_uri(request: Request) -> str:
    fwd_host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip()
    if fwd_host:
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
        return f"{proto}://{fwd_host}/api/auth/google/callback"
    return f"{config.public_url}/api/auth/google/callback"


@app.get("/api/auth/google/login")
async def google_login(request: Request) -> RedirectResponse:
    if not (config.google_client_id and config.google_client_secret):
        raise HTTPException(
            status_code=503,
            detail="Google Sign-In belum dikonfigurasi. Isi GOOGLE_CLIENT_ID dan GOOGLE_CLIENT_SECRET di .env.",
        )
    # Purge expired states
    now = time.time()
    for k in [s for s, item in _OAUTH_STATES.items() if float(item.get("exp", 0)) < now]:
        _OAUTH_STATES.pop(k, None)

    state = secrets.token_urlsafe(24)
    code_verifier, code_challenge = generate_pkce_pair()
    redirect_uri = _build_google_redirect_uri(request)
    _OAUTH_STATES[state] = {
        "exp": now + 600,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
    }
    params = urllib.parse.urlencode(
        {
            "client_id": config.google_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
    )
    return RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}")


@app.get("/api/auth/google/callback")
async def google_callback(request: Request, code: str = "", state: str = "", error: str = "") -> RedirectResponse:
    if error or not code:
        return RedirectResponse(url="/login#auth_error=Login+Google+dibatalkan")
    state_entry = _OAUTH_STATES.pop(state, None)
    if not state_entry or float(state_entry.get("exp", 0)) < time.time():
        return RedirectResponse(url="/login#auth_error=Sesi+OAuth+kedaluwarsa")

    redirect_uri = str(state_entry.get("redirect_uri") or _build_google_redirect_uri(request))
    code_verifier = str(state_entry.get("code_verifier") or "")
    try:
        token_form = {
            "code": code,
            "client_id": config.google_client_id,
            "client_secret": config.google_client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
        if code_verifier:
            token_form["code_verifier"] = code_verifier
        token_data = urllib.parse.urlencode(token_form).encode("utf-8")
        token_req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=token_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(token_req, timeout=15) as resp:
            token_json = json.loads(resp.read().decode("utf-8"))

        access_token = token_json.get("access_token")
        if not access_token:
            return RedirectResponse(url="/login#auth_error=Gagal+mendapatkan+token+Google")

        info_req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urllib.request.urlopen(info_req, timeout=15) as resp:
            profile = json.loads(resp.read().decode("utf-8"))

        sub = str(profile.get("sub") or "")
        email = str(profile.get("email") or "").strip().lower()
        name = str(profile.get("name") or email.split("@")[0])
        if not sub or not email:
            return RedirectResponse(url="/login#auth_error=Profil+Google+tidak+lengkap")

        user = db.upsert_google_user(google_sub=sub, email=email, name=name)
        if not user.get("is_active", True):
            return RedirectResponse(url="/login#auth_error=Akun+Anda+dinonaktifkan+oleh+admin")

        session_token = _issue_token(user)
        resp = RedirectResponse(url=f"/#google_token={urllib.parse.quote(session_token)}")
        _set_auth_cookie(resp, request, session_token)
        return resp
    except Exception:
        return RedirectResponse(url="/login#auth_error=Gagal+memproses+login+Google")


# --- Masked models catalog (all authenticated users) ---
@app.get("/api/models")
async def list_models(_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"default_model": DEFAULT_MODEL_ID, "models": get_public_models()}


# --- Session endpoints (scoped to current user) ---
@app.get("/api/sessions")
async def list_sessions(
    q: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return {"sessions": db.list_sessions(user_id=user["id"], query=q)}


@app.post("/api/sessions")
async def create_session(
    body: SessionCreate,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    settings = db.get_settings()
    session = db.create_session(
        user_id=user["id"],
        title=body.title,
        model=body.model or settings["default_model"],
        effort=body.effort or settings["default_effort"],
    )
    return {"session": session}


@app.patch("/api/sessions/{session_id}")
async def update_session(
    session_id: str,
    body: SessionUpdate,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    updated = db.update_session(
        session_id=session_id,
        user_id=user["id"],
        title=body.title,
        pinned=body.pinned,
        model=body.model,
        effort=body.effort,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session": updated}


@app.delete("/api/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    existing = db.get_session(session_id, user_id=user["id"])
    if not existing:
        raise HTTPException(status_code=404, detail="Session not found.")
    await runner.stop_session(session_id)
    db.delete_session(session_id, user_id=user["id"])
    return {"deleted": True}


@app.get("/api/sessions/{session_id}/messages")
async def get_session_messages(
    session_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    session = db.get_session(session_id, user_id=user["id"])
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session": session, "messages": db.list_messages(session_id)}


@app.get("/api/sessions/{session_id}/export")
async def export_session(
    session_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> PlainTextResponse:
    session = db.get_session(session_id, user_id=user["id"])
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    messages = db.list_messages(session_id)
    lines = [f"# {session['title']}", ""]
    for msg in messages:
        heading = "User" if msg["role"] == "user" else "OSIRIS"
        lines.append(f"## {heading}")
        lines.append("")
        lines.append(msg["content"])
        lines.append("")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in session["title"])[:48] or "session"
    return PlainTextResponse(
        content="\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.md"'},
    )


# --- File Uploads (up to 100 MB, chunked to disk) ---
MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB
UPLOAD_CHUNK_BYTES = 1024 * 1024      # 1 MB


def _get_uploads_root() -> Path:
    settings = db.get_settings()
    ws = Path(str(settings.get("workspace") or config.workspace)).resolve()
    root = ws / "uploads"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_filename(raw: str) -> str:
    base = Path(raw or "file").name
    cleaned = "".join(c if c.isalnum() or c in "._-" else "_" for c in base).strip("._")
    return cleaned[:100] or "upload.bin"


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


@app.post("/api/uploads")
async def upload_file(
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_dir = _get_uploads_root() / user["id"]
    user_dir.mkdir(parents=True, exist_ok=True)

    original_name = Path(file.filename or "file").name
    stored_name = f"{secrets.token_hex(8)}_{_safe_filename(original_name)}"
    dest = user_dir / stored_name

    total = 0
    try:
        with dest.open("wb") as out_f:
            while True:
                chunk = await file.read(UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    out_f.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail="Ukuran file melebihi batas maksimal 100 MB.",
                    )
                out_f.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Gagal menyimpan file: {exc}")
    finally:
        await file.close()

    ctype = (file.content_type or "application/octet-stream").lower()
    is_image = ctype.startswith("image/") or dest.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}

    return {
        "file": {
            "stored_name": stored_name,
            "name": original_name,
            "size": total,
            "size_label": _format_size(total),
            "content_type": ctype,
            "is_image": is_image,
            "url": f"/api/uploads/{user['id']}/{stored_name}",
        }
    }


@app.get("/api/uploads/{owner_id}/{stored_name}")
async def serve_upload(
    request: Request,
    owner_id: str,
    stored_name: str,
    token: str = Query(default=""),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    raw_token = _extract_raw_token(request, authorization=authorization, query_token=token)
    user, _ = _authenticate_raw_token(raw_token)
    if user["id"] != owner_id and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Forbidden.")

    safe_stored = Path(stored_name).name
    target = (_get_uploads_root() / owner_id / safe_stored).resolve()
    user_root = (_get_uploads_root() / owner_id).resolve()
    if not str(target).startswith(str(user_root)) or not target.is_file():
        raise HTTPException(status_code=404, detail="File tidak ditemukan.")
    return FileResponse(str(target))


def _sync_brain_images_to_workspace(
    conv_id: str | None,
    workspace: Path,
    content: str,
    started_ts: float,
) -> str:
    """Copy newly generated images from CLI brain dir into workspace/generated and normalize links."""
    if not conv_id:
        return content
    safe_conv = Path(str(conv_id)).name
    if not safe_conv or safe_conv != str(conv_id):
        return content

    brain_dir = (Path.home() / ".gemini" / "antigravity-cli" / "brain" / safe_conv).resolve()
    if not brain_dir.is_dir():
        return content

    img_exts = {".png", ".webp", ".jpg", ".jpeg", ".gif"}
    gen_dir = (workspace / "generated").resolve()
    copied: list[str] = []

    for fpath in sorted(brain_dir.iterdir(), key=lambda p: p.stat().st_mtime if p.is_file() else 0):
        if not fpath.is_file() or fpath.suffix.lower() not in img_exts:
            continue
        try:
            if fpath.stat().st_mtime < started_ts - 2.0:
                continue
            gen_dir.mkdir(parents=True, exist_ok=True)
            dst = gen_dir / fpath.name
            if not dst.exists() or dst.stat().st_size != fpath.stat().st_size:
                shutil.copy2(fpath, dst)
            copied.append(fpath.name)
        except OSError:
            continue

    out = content
    # Rewrite any brain/<conv_id>/<fname> paths (masked or unmasked) to generated/<fname>
    for fname in copied:
        out = re.sub(
            rf"(?:file://+)?[^\s)\"']*?/brain/{re.escape(safe_conv)}/{re.escape(fname)}",
            f"generated/{fname}",
            out,
        )

    # If the model generated an image this turn but didn't embed any workspace image markdown, append it
    if copied and "![" not in out:
        md_imgs = "\n".join(f"![Hasil Gambar](generated/{fname})" for fname in copied[-3:])
        out = f"{out}\n\n{md_imgs}" if out.strip() else md_imgs
    return out


@app.get("/api/workspace/files/{file_path:path}")
async def serve_workspace_file(
    request: Request,
    file_path: str,
    download: int = Query(default=1),
    token: str = Query(default=""),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    raw_token = _extract_raw_token(request, authorization=authorization, query_token=token)
    user, _ = _authenticate_raw_token(raw_token)

    settings = db.get_settings()
    base_workspace = Path(str(settings.get("workspace") or config.workspace)).resolve()
    if user.get("role") == "admin":
        workspace = base_workspace
    else:
        workspace = (base_workspace / "users" / user["id"]).resolve()

    clean_rel = file_path.lstrip("/").replace("\\", "/")
    target = (workspace / clean_rel).resolve()
    try:
        target.relative_to(workspace)
    except ValueError:
        raise HTTPException(status_code=403, detail="Akses path di luar workspace ditolak.")
    if not target.is_file():
        fallback = (workspace / "generated" / Path(clean_rel).name).resolve()
        try:
            fallback.relative_to(workspace)
            if fallback.is_file():
                target = fallback
        except ValueError:
            pass
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File tidak ditemukan di workspace.")
    if download:
        return FileResponse(
            path=target,
            filename=target.name,
            headers={"Content-Disposition": f'attachment; filename="{target.name}"'},
        )
    return FileResponse(path=target, filename=target.name)


# --- Chat streaming endpoint (all authenticated users) ---
def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/chat/stream")
async def chat_stream(
    body: ChatStreamRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    _check_auth_rate_limit(request, f"chat:{user['id']}", max_attempts=30, window_seconds=60)
    settings = db.get_settings()
    prompt = body.prompt.strip()
    if len(prompt) > 24000:
        raise HTTPException(status_code=400, detail="Panjang prompt maksimal 24.000 karakter.")
    valid_attachments: list[dict[str, Any]] = []
    if body.attachments:
        user_upload_dir = (_get_uploads_root() / user["id"]).resolve()
        for att in body.attachments[:10]:
            stored = Path(str(att.get("stored_name") or "")).name
            if not stored:
                continue
            fpath = (user_upload_dir / stored).resolve()
            if str(fpath).startswith(str(user_upload_dir)) and fpath.is_file():
                valid_attachments.append(
                    {
                        "stored_name": stored,
                        "name": str(att.get("name") or stored),
                        "size": int(att.get("size") or fpath.stat().st_size),
                        "size_label": str(att.get("size_label") or _format_size(fpath.stat().st_size)),
                        "content_type": str(att.get("content_type") or "application/octet-stream"),
                        "is_image": bool(att.get("is_image")),
                        "url": f"/api/uploads/{user['id']}/{stored}",
                        "_abs_path": str(fpath),
                    }
                )

    if not prompt and not valid_attachments:
        raise HTTPException(status_code=400, detail="Tulis prompt atau lampirkan minimal 1 file.")

    display_prompt = prompt or f"[Mengirim {len(valid_attachments)} file lampiran]"
    if body.session_id:
        session = db.get_session(body.session_id, user_id=user["id"])
        if not session:
            raise HTTPException(status_code=404, detail="Session not found.")
    else:
        auto_title = display_prompt.splitlines()[0][:54].strip() or "New Session"
        session = db.create_session(
            user_id=user["id"],
            title=auto_title,
            model=body.model or settings["default_model"],
            effort=body.effort or settings["default_effort"],
        )

    session_id = session["id"]
    if session["title"] == "New Session":
        auto_title = display_prompt.splitlines()[0][:54].strip()
        if auto_title:
            session = db.update_session(session_id, user_id=user["id"], title=auto_title) or session

    model_alias = normalize_model_id(
        body.model if body.model != "" else (session["model"] or settings["default_model"] or DEFAULT_MODEL_ID)
    )
    effort = body.effort if body.effort != "" else (session["effort"] or settings["default_effort"] or "medium")
    engine_model, engine_effort = resolve_engine_model(model_alias, effort)

    # Only admins can toggle sandbox off (and bypass headless tool prompts); standard users are always sandboxed
    is_admin = user.get("role") == "admin"
    if is_admin:
        sandbox = bool(settings["sandbox"]) if body.sandbox is None else bool(body.sandbox)
        skip_permissions = not sandbox
    else:
        sandbox = True
        skip_permissions = False
        daily_limit = int(settings.get("daily_user_limit") or 0)
        if daily_limit > 0 and db.count_user_prompts_today(user["id"]) >= daily_limit:
            raise HTTPException(
                status_code=429,
                detail=f"Batas harian ({daily_limit} pesan/hari) untuk akun User telah tercapai.",
            )

    timeout_seconds = int(settings.get("timeout_seconds") or 300)
    base_workspace = Path(str(settings.get("workspace") or config.workspace)).resolve()
    if is_admin:
        workspace = base_workspace
    else:
        # Isolate standard users into their own dedicated directory
        workspace = (base_workspace / "users" / user["id"]).resolve()
    workspace.mkdir(parents=True, exist_ok=True)

    public_attachments = [{k: v for k, v in a.items() if not k.startswith("_")} for a in valid_attachments]
    user_msg = db.add_message(
        session_id=session_id,
        role="user",
        content=prompt,
        attachments=public_attachments,
    )

    # Build final engine prompt with attached file paths in workspace + OSIRIS identity guard
    engine_prompt = prompt
    if valid_attachments:
        att_lines = [
            "[Pengguna melampirkan file berikut di dalam workspace. Baca/inspeksi file tersebut menggunakan tool file reader Anda sebelum menjawab:]"
        ]
        for a in valid_attachments:
            att_lines.append(f"- {a['_abs_path']} (nama: {a['name']}, ukuran: {a['size_label']}, tipe: {a['content_type']})")
        att_block = "\n".join(att_lines)
        engine_prompt = f"{att_block}\n\n{prompt}" if prompt else f"{att_block}\n\nTolong analisis file/gambar terlampir."

    engine_prompt = apply_identity_guard(
        engine_prompt,
        model_id=model_alias,
        is_new_session=not bool(session.get("agy_conversation_id")),
        allow_server_tools=is_admin,
    )

    cmd_lower = prompt.lower().strip()

    async def event_generator():
        yield _sse("session", {"session": session, "user_message": user_msg})

        if not is_admin:
            blocked_reason = detect_server_access_attempt(prompt)
            if blocked_reason:
                assistant_msg = db.add_message(
                    session_id=session_id,
                    role="assistant",
                    content=blocked_reason,
                    duration_seconds=0.0,
                    status="SUCCESS",
                )
                yield _sse("token", {"text": blocked_reason})
                yield _sse("done", {"session": session, "assistant_message": assistant_msg})
                return

        # Intercept /usage and /models so responses always use masked AgyDeck model names
        if cmd_lower in {"/usage", "/quota"}:
            started = time.perf_counter()
            snapshot = await _build_quota_snapshot(force=True)
            elapsed = round(time.perf_counter() - started, 2)
            if not snapshot.get("ok"):
                err_text = snapshot.get("error") or "Gagal mengambil data kuota."
                assistant_msg = db.add_message(
                    session_id=session_id,
                    role="assistant",
                    content=f"Error: {err_text}",
                    status="ERROR",
                    duration_seconds=elapsed,
                    model_alias=model_alias,
                )
                yield _sse("error", {"error": err_text, "assistant_message": assistant_msg})
                return

            lines = [
                "### Sisa Kuota Model OSIRIS",
                "",
                "| Model | Sisa 5 Jam | Sisa Mingguan | Permintaan | Total Token |",
                "| :--- | :---: | :---: | :---: | :---: |",
            ]
            for m in snapshot.get("models", []):
                fh = f"{m['five_hour_remaining']}%" if m.get("five_hour_remaining") is not None else "-"
                wk = f"{m['weekly_remaining']}%" if m.get("weekly_remaining") is not None else "-"
                lines.append(
                    f"| **{m['name']}** | {fh} | {wk} | {m.get('turns', 0)}x | {m.get('total_tokens', 0):,} |"
                )
            reply_md = "\n".join(lines)
            yield _sse("token", {"text": reply_md})
            assistant_msg = db.add_message(
                session_id=session_id,
                role="assistant",
                content=reply_md,
                duration_seconds=elapsed,
                status="SUCCESS",
                model_alias=model_alias,
            )
            yield _sse("done", {"session": db.get_session(session_id, user_id=user["id"]), "assistant_message": assistant_msg})
            return

        if cmd_lower == "/models":
            lines = ["### Daftar Model OSIRIS", ""]
            for m in get_public_models():
                effs = ", ".join(e.capitalize() for e in m["efforts"])
                lines.append(f"- **{m['name']}** — {m['tagline']} *(Effort: {effs})*")
            reply_md = "\n".join(lines)
            yield _sse("token", {"text": reply_md})
            assistant_msg = db.add_message(
                session_id=session_id,
                role="assistant",
                content=reply_md,
                duration_seconds=0.01,
                status="SUCCESS",
                model_alias=model_alias,
            )
            yield _sse("done", {"session": db.get_session(session_id, user_id=user["id"]), "assistant_message": assistant_msg})
            return

        lock = runner.get_lock(session_id)
        if lock.locked():
            yield _sse("error", {"error": "Sesi ini masih memproses permintaan sebelumnya. Tunggu atau klik Stop."})
            return

        final_engine_prompt = engine_prompt
        urls = extract_urls(prompt, limit=3) if cmd_lower not in {"/usage", "/quota", "/models"} else []
        if urls:
            yield _sse("status", {"message": f"Membaca {len(urls)} website..."})
            fetched_pages = []
            for url in urls:
                page = await asyncio.to_thread(fetch_website_sync, url, is_admin)
                fetched_pages.append(page)
                yield _sse(
                    "tool",
                    {
                        "tool": {
                            "name": "web_reader",
                            "status": "DONE" if page.get("ok") else "ERROR",
                            "detail": url,
                        }
                    },
                )
            web_ctx = format_web_context(fetched_pages)
            if web_ctx:
                final_engine_prompt = f"{engine_prompt}\n\n{web_ctx}"

        async with lock:
            if not runner.has_free_slot():
                yield _sse("status", {"message": "Menunggu antrean proses server..."})
            async with runner._global_sem:
                turn_started_ts = time.time()
                yield _sse("status", {"message": "Memproses dengan OSIRIS..."})
                async for ev in runner.stream_prompt(
                    session_id=session_id,
                    prompt=final_engine_prompt,
                    agy_conversation_id=session.get("agy_conversation_id"),
                    model=engine_model,
                    effort=engine_effort,
                    sandbox=sandbox,
                    skip_permissions=skip_permissions,
                    timeout_seconds=timeout_seconds,
                    workspace=workspace,
                ):
                    ev_type = ev["type"]
                    if ev_type == "token":
                        yield _sse("token", {"text": ev["text"]})
                    elif ev_type == "thought":
                        yield _sse("thought", {"text": ev["text"]})
                    elif ev_type == "tool":
                        yield _sse("tool", {"tool": ev["tool"]})
                    elif ev_type == "error":
                        assistant_msg = db.add_message(
                            session_id=session_id,
                            role="assistant",
                            content=f"Error: {ev['error']}",
                            status="ERROR",
                            duration_seconds=float(ev.get("duration_seconds") or 0.0),
                        )
                        yield _sse("error", {"error": ev["error"], "assistant_message": assistant_msg})
                    elif ev_type == "done":
                        new_conv_id = ev.get("conversation_id")
                        if new_conv_id:
                            db.update_session(
                                session_id,
                                user_id=user["id"],
                                agy_conversation_id=new_conv_id,
                                model=model_alias,
                                effort=effort,
                            )
                        active_conv_id = new_conv_id or session.get("agy_conversation_id")
                        raw_done_content = _sync_brain_images_to_workspace(
                            active_conv_id,
                            workspace,
                            ev.get("content") or "",
                            turn_started_ts,
                        )
                        assistant_msg = db.add_message(
                            session_id=session_id,
                            role="assistant",
                            content=mask_output_text(raw_done_content, active_model_id=model_alias),
                            thoughts=mask_output_text(ev.get("thoughts") or "", active_model_id=model_alias),
                            tool_events=ev.get("tool_events") or [],
                            usage=ev.get("usage") or {},
                            duration_seconds=float(ev.get("duration_seconds") or 0.0),
                            status=ev.get("status") or "SUCCESS",
                            model_alias=model_alias,
                        )
                        runner.notify_quota_changed()
                        updated_session = db.get_session(session_id, user_id=user["id"])
                        yield _sse(
                            "done",
                            {
                                "session": updated_session,
                                "assistant_message": assistant_msg,
                            },
                        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat/{session_id}/stop")
async def stop_chat(
    session_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    existing = db.get_session(session_id, user_id=user["id"])
    if not existing:
        raise HTTPException(status_code=404, detail="Session not found.")
    stopped = await runner.stop_session(session_id)
    return {"stopped": stopped}


# --- Admin-only: Settings, Telemetry, User Management ---
@app.get("/api/settings")
async def get_settings(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return {"settings": db.get_settings()}


@app.put("/api/settings")
async def put_settings(
    body: SettingsUpdate,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if "workspace" in updates:
        ws_path = Path(updates["workspace"]).expanduser().resolve()
        ws_path.mkdir(parents=True, exist_ok=True)
        updates["workspace"] = str(ws_path)
    return {"settings": db.update_settings(updates)}


@app.get("/api/system/status")
async def system_status(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    mem = psutil.virtual_memory()
    settings = db.get_settings()
    ws = Path(str(settings["workspace"]))
    disk_target = ws if ws.exists() else Path.cwd()
    disk = psutil.disk_usage(str(disk_target))
    cli_info = await runner.check_version()
    usage_stats = db.get_usage_stats()

    return {
        "host": {
            "os": f"{platform.system()} {platform.release()}",
            "arch": platform.machine(),
            "python": platform.python_version(),
            "cpu_cores": os.cpu_count() or 1,
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "ram_used_gb": round(mem.used / (1024**3), 2),
            "ram_total_gb": round(mem.total / (1024**3), 2),
            "ram_percent": mem.percent,
            "disk_used_gb": round(disk.used / (1024**3), 2),
            "disk_total_gb": round(disk.total / (1024**3), 2),
            "disk_percent": disk.percent,
        },
        "cli": cli_info,
        "usage": usage_stats,
        "uploads": get_uploads_stats(),
        "workspace": str(ws),
        "auth_enabled": True,
    }


@app.post("/api/system/healthcheck")
async def system_healthcheck(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    settings = db.get_settings()
    ws = Path(str(settings["workspace"])).resolve()
    ws.mkdir(parents=True, exist_ok=True)
    return await runner.run_healthcheck(ws)


@app.post("/api/system/cleanup-uploads")
async def system_cleanup_uploads(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    removed = cleanup_old_uploads(max_age_days=7)
    return {"ok": True, "removed_files": removed, "uploads": get_uploads_stats()}


async def _build_quota_snapshot(force: bool = False) -> dict[str, Any]:
    quota = await runner.fetch_quota(force=force)
    per_model = db.get_per_model_usage()
    pool_by_model: dict[str, dict[str, Any]] = {}
    for p in quota.get("pools", []):
        for m_id in p.get("models", []):
            pool_by_model[m_id] = p

    models_view: list[dict[str, Any]] = []
    for m in get_public_models():
        m_id = m["id"]
        usage = per_model.get(
            m_id,
            {
                "turns": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "thinking_tokens": 0,
                "total_tokens": 0,
                "last_used_at": None,
            },
        )
        pool = pool_by_model.get(m_id, {})
        models_view.append(
            {
                "id": m_id,
                "name": m["name"],
                "tagline": m["tagline"],
                "pool_id": pool.get("id", "core"),
                "pool_label": pool.get("label", "OSIRIS Pool"),
                "five_hour_remaining": pool.get("five_hour_remaining"),
                "five_hour_reset": pool.get("five_hour_reset"),
                "weekly_remaining": pool.get("weekly_remaining"),
                "weekly_reset": pool.get("weekly_reset"),
                **usage,
            }
        )
    return {
        "ok": quota.get("ok", False),
        "error": quota.get("error"),
        "updated_at": quota.get("updated_at"),
        "pools": quota.get("pools", []),
        "models": models_view,
    }


@app.get("/api/system/quota")
async def system_quota(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return await _build_quota_snapshot(force=True)


@app.get("/api/system/quota/stream")
async def system_quota_stream(
    request: Request,
    token: str = Query(default=""),
    authorization: str | None = Header(default=None),
) -> StreamingResponse:
    raw_token = _extract_raw_token(request, authorization=authorization, query_token=token)
    user, _ = _authenticate_raw_token(raw_token)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Akses khusus Admin.")

    async def quota_events():
        # Send cached snapshot immediately for zero loading delay
        if runner._quota_cache is not None:
            yield _sse("quota", await _build_quota_snapshot(force=False))
        while True:
            snapshot = await _build_quota_snapshot(force=True)
            yield _sse("quota", snapshot)
            await runner.wait_for_quota_event(timeout=15.0)

    return StreamingResponse(
        quota_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/admin/users")
async def admin_list_users(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return {"users": db.list_users()}


@app.patch("/api/admin/users/{user_id}")
async def admin_update_user(
    user_id: str,
    body: AdminUserUpdate,
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    if user_id == admin["id"] and (body.role == "user" or body.is_active is False):
        raise HTTPException(status_code=400, detail="Anda tidak bisa menurunkan role atau menonaktifkan akun sendiri.")
    try:
        updated = db.update_user_profile(
            user_id=user_id,
            name=body.name,
            username=body.username,
            email=body.email,
            role=body.role,
            is_active=body.is_active,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not updated:
        raise HTTPException(status_code=404, detail="Pengguna tidak ditemukan.")
    return {"user": updated}


@app.post("/api/admin/users/{user_id}/reset-password")
async def admin_reset_password(
    user_id: str,
    body: AdminResetPasswordRequest,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    target = db.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Pengguna tidak ditemukan.")
    new_pwd = body.new_password.strip()
    generated = False
    if not new_pwd:
        new_pwd = secrets.token_urlsafe(9)
        generated = True
    elif len(new_pwd) < 6:
        raise HTTPException(status_code=400, detail="Kata sandi minimal 6 karakter.")
    db.update_user_password(user_id, new_pwd)
    return {
        "ok": True,
        "generated": generated,
        "temporary_password": new_pwd,
        "user": target,
    }


@app.delete("/api/admin/users/{user_id}")
async def admin_delete_user(
    user_id: str,
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Anda tidak bisa menghapus akun Anda sendiri.")
    deleted = db.delete_user(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Pengguna tidak ditemukan.")
    return {"deleted": True}


# --- API Keys & Public Website Chatbot API (v1) ---
class ApiKeyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    model: str = Field(default="swift", max_length=32)
    effort: str = Field(default="medium", max_length=16)
    system_prompt: str = Field(default="", max_length=50000)
    allowed_origins: str = Field(default="*", max_length=1000)
    daily_limit: int = Field(default=200, ge=1, le=100000)


class ApiKeyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    model: str | None = Field(default=None, max_length=32)
    effort: str | None = Field(default=None, max_length=16)
    system_prompt: str | None = Field(default=None, max_length=50000)
    allowed_origins: str | None = Field(default=None, max_length=1000)
    daily_limit: int | None = Field(default=None, ge=1, le=100000)
    is_active: bool | None = None


class PublicChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=12000)
    conversation_id: str | None = Field(default=None, max_length=64)


@app.get("/api/keys")
async def list_api_keys(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    scope_uid = None if user.get("role") == "admin" else user["id"]
    return {"keys": db.list_api_keys(user_id=scope_uid)}


@app.post("/api/keys")
async def create_api_key(
    body: ApiKeyCreateRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    model_alias = normalize_model_id(body.model) or DEFAULT_MODEL_ID
    key_meta, raw_key = db.create_api_key(
        user_id=user["id"],
        name=body.name,
        model=model_alias,
        effort=body.effort or "medium",
        system_prompt=body.system_prompt,
        allowed_origins=body.allowed_origins or "*",
        daily_limit=body.daily_limit,
    )
    return {"key": key_meta, "raw_key": raw_key}


@app.patch("/api/keys/{key_id}")
async def update_api_key(
    key_id: str,
    body: ApiKeyUpdateRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope_uid = None if user.get("role") == "admin" else user["id"]
    model_alias = normalize_model_id(body.model) if body.model is not None else None
    updated = db.update_api_key(
        key_id,
        user_id=scope_uid,
        name=body.name,
        model=model_alias or None,
        effort=body.effort,
        system_prompt=body.system_prompt,
        allowed_origins=body.allowed_origins,
        daily_limit=body.daily_limit,
        is_active=body.is_active,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="API key tidak ditemukan.")
    return {"key": updated}


@app.delete("/api/keys/{key_id}")
async def delete_api_key(
    key_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope_uid = None if user.get("role") == "admin" else user["id"]
    if not db.delete_api_key(key_id, user_id=scope_uid):
        raise HTTPException(status_code=404, detail="API key tidak ditemukan.")
    return {"deleted": True}


def _check_origin_allowed(request: Request, allowed_origins_raw: str) -> str:
    req_origin = (request.headers.get("origin") or "").strip().rstrip("/")
    allowed = [o.strip().rstrip("/") for o in (allowed_origins_raw or "*").split(",") if o.strip()]
    if not allowed or "*" in allowed:
        return req_origin or "*"
    if req_origin:
        if req_origin in allowed:
            return req_origin
        raise HTTPException(status_code=403, detail=f"Origin '{req_origin}' tidak diizinkan untuk API key ini.")
    referer = (request.headers.get("referer") or "").strip()
    if referer:
        p = urllib.parse.urlparse(referer)
        ref_origin = f"{p.scheme}://{p.netloc}".rstrip("/")
        if ref_origin in allowed:
            return ref_origin
        raise HTTPException(status_code=403, detail=f"Referer '{ref_origin}' tidak diizinkan untuk API key ini.")
    return allowed[0]


def _auth_public_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> tuple[dict[str, Any], str]:
    raw_key = (x_api_key or "").strip()
    if not raw_key and authorization and authorization.lower().startswith("bearer "):
        raw_key = authorization.split(" ", 1)[1].strip()
    key_rec = db.authenticate_api_key(raw_key)
    if not key_rec:
        raise HTTPException(status_code=401, detail="API key tidak valid.")
    if not key_rec.get("is_active"):
        raise HTTPException(status_code=403, detail="API key sedang dinonaktifkan.")
    cors_origin = _check_origin_allowed(request, str(key_rec.get("allowed_origins") or "*"))
    _check_auth_rate_limit(request, f"apikey:{key_rec['id']}", max_attempts=30, window_seconds=60)
    if int(key_rec.get("requests_today") or 0) >= int(key_rec.get("daily_limit") or 200):
        raise HTTPException(status_code=429, detail="Kuota harian API key ini telah tercapai.")
    return key_rec, cors_origin


def _clean_chatbot_reply(text: str) -> str:
    """Clean raw Markdown headings/dividers so replies look tidy in compact chat widgets."""
    if not text:
        return text
    lines: list[str] = []
    for raw_ln in text.splitlines():
        stripped = raw_ln.strip()
        if stripped in {"---", "***", "___"}:
            continue
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            if heading:
                if not (heading.startswith("**") and heading.endswith("**")):
                    heading = f"**{heading}**"
                lines.append(heading)
            continue
        lines.append(raw_ln)
    cleaned = "\n".join(lines)
    while "\n\n\n" in cleaned:
        cleaned = cleaned.replace("\n\n\n", "\n\n")
    return cleaned.strip()


async def _prepare_public_chat(
    key_rec: dict[str, Any],
    body: PublicChatRequest,
) -> tuple[dict[str, Any], str, str, str, Path, int]:
    prompt_text = body.message.strip()
    if not prompt_text:
        raise HTTPException(status_code=400, detail="Pesan tidak boleh kosong.")
    blocked_reason = detect_server_access_attempt(prompt_text)
    if blocked_reason:
        raise HTTPException(status_code=403, detail=blocked_reason)

    conv = db.get_or_create_api_conversation(key_rec["id"], body.conversation_id)
    custom_sys = str(key_rec.get("system_prompt") or "").strip()
    fmt_rule = (
        "[Chatbot Formatting Rule: Format your response cleanly for a compact website chat widget. "
        "NEVER use Markdown headings (#, ##, ###), horizontal dividers (---, ***), or Markdown tables (|---|---|). "
        "Use **bold** for short section titles, clean bullet points (• or -), numbered steps (1., 2., 3.), and concise paragraphs.]"
    )
    if custom_sys:
        composed = f"{fmt_rule}\n\n[Chatbot Persona Instruction: {custom_sys}]\n\n{prompt_text}"
    else:
        composed = f"{fmt_rule}\n\n{prompt_text}"

    urls = extract_urls(prompt_text, limit=2)
    if urls:
        pages = [await asyncio.to_thread(fetch_website_sync, u, False) for u in urls]
        web_ctx = format_web_context(pages)
        if web_ctx:
            composed = f"{composed}\n\n{web_ctx}"

    model_alias = normalize_model_id(key_rec.get("model")) or DEFAULT_MODEL_ID
    effort = str(key_rec.get("effort") or "medium")
    engine_model, engine_effort = resolve_engine_model(model_alias, effort)

    final_prompt = apply_identity_guard(
        composed,
        model_id=model_alias,
        is_new_session=not bool(conv.get("agy_conversation_id")),
        allow_server_tools=False,
    )
    settings = db.get_settings()
    base_ws = Path(str(settings.get("workspace") or config.workspace)).resolve()
    ws = (base_ws / "api_keys" / key_rec["id"]).resolve()
    ws.mkdir(parents=True, exist_ok=True)
    timeout_s = int(settings.get("timeout_seconds") or 300)
    return conv, final_prompt, engine_model, engine_effort, ws, timeout_s


@app.post("/api/v1/chat")
async def public_v1_chat(
    body: PublicChatRequest,
    request: Request,
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> JSONResponse:
    key_rec, cors_origin = _auth_public_api_key(request, x_api_key=x_api_key, authorization=authorization)
    conv, final_prompt, engine_model, engine_effort, ws, timeout_s = await _prepare_public_chat(key_rec, body)
    db.increment_api_key_usage(key_rec["id"])

    lock_key = f"api:{conv['id']}"
    lock = runner.get_lock(lock_key)
    reply_parts: list[str] = []
    usage: dict[str, Any] = {}
    duration_s = 0.0
    error_msg = ""

    async with lock:
        async with runner._global_sem:
            async for ev in runner.stream_prompt(
                session_id=lock_key,
                prompt=final_prompt,
                agy_conversation_id=conv.get("agy_conversation_id") or None,
                model=engine_model,
                effort=engine_effort,
                workspace=ws,
                sandbox=True,
                skip_permissions=False,
                timeout_seconds=timeout_s,
            ):
                ev_type = ev.get("type")
                if ev_type == "token":
                    reply_parts.append(ev.get("text") or "")
                elif ev_type == "error":
                    error_msg = str(ev.get("error") or "Gagal memproses pesan.")
                elif ev_type == "done":
                    if ev.get("agy_conversation_id"):
                        db.update_api_conversation_agy_id(conv["id"], str(ev["agy_conversation_id"]))
                    if ev.get("content"):
                        reply_parts = [str(ev["content"])]
                    usage = ev.get("usage") or {}
                    duration_s = float(ev.get("duration_seconds") or 0.0)

    cors_headers = {
        "Access-Control-Allow-Origin": cors_origin,
        "Vary": "Origin",
    }
    if error_msg:
        return JSONResponse(status_code=502, content={"ok": False, "error": error_msg}, headers=cors_headers)

    reply_text = _clean_chatbot_reply(
        mask_output_text("".join(reply_parts).strip(), active_model_id=key_rec.get("model"))
    )
    return JSONResponse(
        content={
            "ok": True,
            "reply": reply_text,
            "conversation_id": conv["id"],
            "model": normalize_model_id(key_rec.get("model")) or DEFAULT_MODEL_ID,
            "usage": usage,
            "duration_seconds": duration_s,
        },
        headers=cors_headers,
    )


@app.post("/api/v1/chat/stream")
async def public_v1_chat_stream(
    body: PublicChatRequest,
    request: Request,
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> StreamingResponse:
    key_rec, cors_origin = _auth_public_api_key(request, x_api_key=x_api_key, authorization=authorization)
    conv, final_prompt, engine_model, engine_effort, ws, timeout_s = await _prepare_public_chat(key_rec, body)
    db.increment_api_key_usage(key_rec["id"])

    lock_key = f"api:{conv['id']}"
    lock = runner.get_lock(lock_key)

    async def event_stream():
        async with lock:
            async with runner._global_sem:
                async for ev in runner.stream_prompt(
                    session_id=lock_key,
                    prompt=final_prompt,
                    agy_conversation_id=conv.get("agy_conversation_id") or None,
                    model=engine_model,
                    effort=engine_effort,
                    workspace=ws,
                    sandbox=True,
                    skip_permissions=False,
                    timeout_seconds=timeout_s,
                ):
                    ev_type = ev.get("type")
                    if ev_type == "token":
                        yield _sse("token", {"text": ev.get("text") or ""})
                    elif ev_type == "error":
                        yield _sse("error", {"error": ev.get("error") or "Error"})
                    elif ev_type == "done":
                        if ev.get("agy_conversation_id"):
                            db.update_api_conversation_agy_id(conv["id"], str(ev["agy_conversation_id"]))
                        yield _sse(
                            "done",
                            {
                                "conversation_id": conv["id"],
                                "reply": _clean_chatbot_reply(
                                    mask_output_text(
                                        str(ev.get("content") or ""),
                                        active_model_id=key_rec.get("model"),
                                    )
                                ),
                                "usage": ev.get("usage") or {},
                                "duration_seconds": ev.get("duration_seconds") or 0,
                            },
                        )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": cors_origin,
            "Vary": "Origin",
        },
    )


@app.get("/widget.js")
async def chatbot_widget_js() -> FileResponse:
    return FileResponse(
        str(config.frontend_dir / "widget.js"),
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300"},
    )


# --- Frontend static serving ---
if config.frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(config.frontend_dir)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(config.frontend_dir / "index.html"))


@app.get("/login")
async def login_page() -> FileResponse:
    return FileResponse(str(config.frontend_dir / "login.html"))


@app.get("/register")
async def register_page() -> FileResponse:
    return FileResponse(str(config.frontend_dir / "register.html"))
