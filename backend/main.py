import json
import os
import platform
from pathlib import Path
from typing import Any

import psutil
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agy_runner import runner
from .config import config
from .database import db
from .models_catalog import DEFAULT_MODEL_ID, get_public_models, normalize_model_id, resolve_engine_model

app = FastAPI(title="AgyDeck", version="1.0.0")


# --- Auth helper ---
def verify_auth(x_access_token: str | None = Header(default=None)) -> None:
    if not config.access_token:
        return
    if x_access_token != config.access_token:
        raise HTTPException(status_code=401, detail="Invalid or missing access token.")


# --- Request schemas ---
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
    prompt: str = Field(..., min_length=1, max_length=60000)
    model: str = ""
    effort: str = ""
    sandbox: bool | None = None


class SettingsUpdate(BaseModel):
    default_model: str | None = None
    default_effort: str | None = None
    sandbox: bool | None = None
    timeout_seconds: int | None = Field(default=None, ge=0, le=3600)
    workspace: str | None = None


class AuthCheckRequest(BaseModel):
    token: str = ""


# --- Auth endpoints ---
@app.get("/api/auth/status")
async def auth_status() -> dict[str, Any]:
    return {"auth_required": bool(config.access_token)}


@app.post("/api/auth/verify")
async def auth_verify(body: AuthCheckRequest) -> dict[str, Any]:
    if not config.access_token:
        return {"ok": True}
    if body.token.strip() != config.access_token:
        raise HTTPException(status_code=401, detail="Access token tidak valid.")
    return {"ok": True}


# --- Masked models catalog ---
@app.get("/api/models", dependencies=[Depends(verify_auth)])
async def list_models() -> dict[str, Any]:
    return {"default_model": DEFAULT_MODEL_ID, "models": get_public_models()}


# --- Session endpoints ---
@app.get("/api/sessions", dependencies=[Depends(verify_auth)])
async def list_sessions(q: str = Query(default="")) -> dict[str, Any]:
    return {"sessions": db.list_sessions(q)}


@app.post("/api/sessions", dependencies=[Depends(verify_auth)])
async def create_session(body: SessionCreate) -> dict[str, Any]:
    settings = db.get_settings()
    session = db.create_session(
        title=body.title,
        model=body.model or settings["default_model"],
        effort=body.effort or settings["default_effort"],
    )
    return {"session": session}


@app.patch("/api/sessions/{session_id}", dependencies=[Depends(verify_auth)])
async def update_session(session_id: str, body: SessionUpdate) -> dict[str, Any]:
    updated = db.update_session(
        session_id=session_id,
        title=body.title,
        pinned=body.pinned,
        model=body.model,
        effort=body.effort,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session": updated}


@app.delete("/api/sessions/{session_id}", dependencies=[Depends(verify_auth)])
async def delete_session(session_id: str) -> dict[str, Any]:
    await runner.stop_session(session_id)
    deleted = db.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"deleted": True}


@app.get("/api/sessions/{session_id}/messages", dependencies=[Depends(verify_auth)])
async def get_session_messages(session_id: str) -> dict[str, Any]:
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session": session, "messages": db.list_messages(session_id)}


@app.get("/api/sessions/{session_id}/export", dependencies=[Depends(verify_auth)])
async def export_session(session_id: str) -> PlainTextResponse:
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    messages = db.list_messages(session_id)
    lines = [f"# {session['title']}", ""]
    for msg in messages:
        heading = "User" if msg["role"] == "user" else "AgyDeck"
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


# --- Chat streaming endpoint ---
def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/chat/stream", dependencies=[Depends(verify_auth)])
async def chat_stream(body: ChatStreamRequest) -> StreamingResponse:
    settings = db.get_settings()
    prompt = body.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt tidak boleh kosong.")

    if body.session_id:
        session = db.get_session(body.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found.")
    else:
        auto_title = prompt.splitlines()[0][:54].strip() or "New Session"
        session = db.create_session(
            title=auto_title,
            model=body.model or settings["default_model"],
            effort=body.effort or settings["default_effort"],
        )

    session_id = session["id"]
    if session["title"] == "New Session":
        auto_title = prompt.splitlines()[0][:54].strip()
        if auto_title:
            session = db.update_session(session_id, title=auto_title) or session

    model_alias = normalize_model_id(
        body.model if body.model != "" else (session["model"] or settings["default_model"] or DEFAULT_MODEL_ID)
    )
    effort = body.effort if body.effort != "" else (session["effort"] or settings["default_effort"] or "medium")
    engine_model, engine_effort = resolve_engine_model(model_alias, effort)
    sandbox = settings["sandbox"] if body.sandbox is None else body.sandbox
    timeout_seconds = int(settings.get("timeout_seconds") or 300)
    workspace = Path(str(settings.get("workspace") or config.workspace)).resolve()

    user_msg = db.add_message(session_id=session_id, role="user", content=prompt)

    async def event_generator():
        yield _sse("session", {"session": session, "user_message": user_msg})
        lock = runner.get_lock(session_id)
        if lock.locked():
            yield _sse("error", {"error": "Sesi ini masih memproses permintaan sebelumnya. Tunggu atau klik Stop."})
            return

        async with lock:
            async for ev in runner.stream_prompt(
                session_id=session_id,
                prompt=prompt,
                agy_conversation_id=session.get("agy_conversation_id"),
                model=engine_model,
                effort=engine_effort,
                sandbox=sandbox,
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
                            agy_conversation_id=new_conv_id,
                            model=model_alias,
                            effort=effort,
                        )
                    assistant_msg = db.add_message(
                        session_id=session_id,
                        role="assistant",
                        content=ev.get("content") or "",
                        thoughts=ev.get("thoughts") or "",
                        tool_events=ev.get("tool_events") or [],
                        usage=ev.get("usage") or {},
                        duration_seconds=float(ev.get("duration_seconds") or 0.0),
                        status=ev.get("status") or "SUCCESS",
                    )
                    updated_session = db.get_session(session_id)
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


@app.post("/api/chat/{session_id}/stop", dependencies=[Depends(verify_auth)])
async def stop_chat(session_id: str) -> dict[str, Any]:
    stopped = await runner.stop_session(session_id)
    return {"stopped": stopped}


# --- Settings endpoints ---
@app.get("/api/settings", dependencies=[Depends(verify_auth)])
async def get_settings() -> dict[str, Any]:
    return {"settings": db.get_settings()}


@app.put("/api/settings", dependencies=[Depends(verify_auth)])
async def put_settings(body: SettingsUpdate) -> dict[str, Any]:
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if "workspace" in updates:
        ws_path = Path(updates["workspace"]).expanduser().resolve()
        ws_path.mkdir(parents=True, exist_ok=True)
        updates["workspace"] = str(ws_path)
    return {"settings": db.update_settings(updates)}


# --- Real system & runtime telemetry ---
@app.get("/api/system/status", dependencies=[Depends(verify_auth)])
async def system_status() -> dict[str, Any]:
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
        "workspace": str(ws),
        "auth_enabled": bool(config.access_token),
    }


@app.post("/api/system/healthcheck", dependencies=[Depends(verify_auth)])
async def system_healthcheck() -> dict[str, Any]:
    settings = db.get_settings()
    ws = Path(str(settings["workspace"])).resolve()
    ws.mkdir(parents=True, exist_ok=True)
    return await runner.run_healthcheck(ws)


# --- Frontend static serving ---
if config.frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(config.frontend_dir)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(config.frontend_dir / "index.html"))
