import asyncio
import json
import shutil
import time
from pathlib import Path
from typing import Any, AsyncGenerator

from .config import config
from .models_catalog import mask_output_text


class AgyRunner:
    def __init__(self) -> None:
        self._active_procs: dict[str, asyncio.subprocess.Process] = {}
        self._session_locks: dict[str, asyncio.Lock] = {}
        self._global_sem: asyncio.Semaphore = asyncio.Semaphore(config.max_concurrent)
        self._quota_cache: dict[str, Any] | None = None
        self._quota_cache_ts: float = 0.0
        self._quota_event: asyncio.Event = asyncio.Event()

    def active_count(self) -> int:
        return sum(1 for p in self._active_procs.values() if p.returncode is None)

    def has_free_slot(self) -> bool:
        return not self._global_sem.locked()

    def notify_quota_changed(self) -> None:
        self._quota_cache_ts = 0.0
        self._quota_event.set()
        self._quota_event = asyncio.Event()

    async def wait_for_quota_event(self, timeout: float = 15.0) -> None:
        ev = self._quota_event
        try:
            await asyncio.wait_for(ev.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            pass

    async def fetch_quota(self, force: bool = False) -> dict[str, Any]:
        now = time.time()
        if not force and self._quota_cache is not None and (now - self._quota_cache_ts) < 15.0:
            return self._quota_cache

        if config.demo_mode:
            result = {
                "ok": True,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "pools": [
                    {
                        "id": "core",
                        "label": "OSIRIS Core Pool",
                        "models": ["swift", "fox", "falcon", "wolf"],
                        "five_hour_remaining": 100,
                        "five_hour_reset": None,
                        "weekly_remaining": 100,
                        "weekly_reset": None,
                    },
                    {
                        "id": "pro",
                        "label": "OSIRIS Pro Pool",
                        "models": ["panther", "orca"],
                        "five_hour_remaining": 100,
                        "five_hour_reset": None,
                        "weekly_remaining": 100,
                        "weekly_reset": None,
                    },
                ],
            }
            self._quota_cache = result
            self._quota_cache_ts = now
            return result

        binary = self.resolve_binary()
        if not binary:
            return {"ok": False, "error": "Engine binary tidak ditemukan.", "pools": []}

        try:
            proc = await asyncio.create_subprocess_exec(
                binary,
                "usage",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15.0)
            if proc.returncode != 0:
                err = stderr.decode("utf-8", errors="replace").strip() or "Gagal mengambil data kuota."
                return {"ok": False, "error": err, "pools": []}

            raw = stdout.decode("utf-8", errors="replace").strip()
            pools_map: dict[str, dict[str, Any]] = {
                "core": {
                    "id": "core",
                    "label": "OSIRIS Core Pool",
                    "models": ["swift", "fox", "falcon", "wolf"],
                    "five_hour_remaining": None,
                    "five_hour_reset": None,
                    "weekly_remaining": None,
                    "weekly_reset": None,
                },
                "pro": {
                    "id": "pro",
                    "label": "OSIRIS Pro Pool",
                    "models": ["panther", "orca"],
                    "five_hour_remaining": None,
                    "five_hour_reset": None,
                    "weekly_remaining": None,
                    "weekly_reset": None,
                },
            }

            for line in raw.splitlines():
                parts = [p.strip() for p in line.split("\t")]
                if len(parts) < 3:
                    continue
                group_raw, metric_raw, pct_raw = parts[0].lower(), parts[1].lower(), parts[2]
                reset_raw = parts[3] if len(parts) >= 4 else ""
                if reset_raw.startswith("1970-01-01"):
                    reset_raw = ""
                try:
                    pct = int(pct_raw.replace("%", "").strip())
                except ValueError:
                    continue

                pool_key = "core" if "gemini" in group_raw else "pro"
                pool = pools_map[pool_key]
                if "five hour" in metric_raw or "5" in metric_raw:
                    pool["five_hour_remaining"] = pct
                    pool["five_hour_reset"] = reset_raw or None
                elif "week" in metric_raw:
                    pool["weekly_remaining"] = pct
                    pool["weekly_reset"] = reset_raw or None

            result = {
                "ok": True,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "pools": list(pools_map.values()),
            }
            self._quota_cache = result
            self._quota_cache_ts = now
            return result
        except Exception as exc:
            return {"ok": False, "error": str(exc), "pools": []}

    def get_lock(self, session_id: str) -> asyncio.Lock:
        if session_id not in self._session_locks:
            self._session_locks[session_id] = asyncio.Lock()
        return self._session_locks[session_id]

    def resolve_binary(self) -> str | None:
        return shutil.which(config.agy_bin)

    def is_running(self, session_id: str) -> bool:
        proc = self._active_procs.get(session_id)
        return proc is not None and proc.returncode is None

    async def stop_session(self, session_id: str) -> bool:
        proc = self._active_procs.get(session_id)
        if proc is None or proc.returncode is not None:
            return False
        try:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=3.0)
            except asyncio.TimeoutError:
                proc.kill()
        except ProcessLookupError:
            pass
        return True

    async def check_version(self) -> dict[str, Any]:
        binary = self.resolve_binary()
        if not binary:
            return {
                "installed": False,
                "binary_path": None,
                "version": None,
                "demo_mode": config.demo_mode,
            }
        try:
            proc = await asyncio.create_subprocess_exec(
                binary,
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5.0)
            raw = (stdout or stderr).decode("utf-8", errors="replace").strip()
            first_line = raw.splitlines()[0] if raw else "installed"
            return {
                "installed": True,
                "binary_path": binary,
                "version": first_line,
                "demo_mode": config.demo_mode,
            }
        except Exception as exc:
            return {
                "installed": True,
                "binary_path": binary,
                "version": f"error: {exc}",
                "demo_mode": config.demo_mode,
            }

    async def run_healthcheck(self, workspace: Path) -> dict[str, Any]:
        if config.demo_mode:
            return {
                "ok": True,
                "mode": "demo",
                "message": "Demo mode active. Simulated responses are enabled.",
            }
        binary = self.resolve_binary()
        if not binary:
            return {
                "ok": False,
                "mode": "engine",
                "message": f"OSIRIS engine binary '{config.agy_bin}' was not found in PATH.",
            }
        started = time.perf_counter()
        try:
            proc = await asyncio.create_subprocess_exec(
                binary,
                "-p",
                "Reply with OK only.",
                "--output-format",
                "json",
                "--print-timeout",
                "30s",
                cwd=str(workspace),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=35.0)
            elapsed = round(time.perf_counter() - started, 2)
            out_text = stdout.decode("utf-8", errors="replace").strip()
            err_text = stderr.decode("utf-8", errors="replace").strip()
            if proc.returncode != 0:
                return {
                    "ok": False,
                    "mode": "engine",
                    "duration_seconds": elapsed,
                    "message": err_text or out_text or f"Exited with code {proc.returncode}",
                }
            payload = json.loads(out_text) if out_text.startswith("{") else {"response": out_text}
            return {
                "ok": payload.get("status", "SUCCESS") == "SUCCESS",
                "mode": "engine",
                "duration_seconds": elapsed,
                "message": (payload.get("response") or "Connected to OSIRIS Engine.").strip(),
            }
        except Exception as exc:
            return {
                "ok": False,
                "mode": "engine",
                "message": str(exc),
            }

    async def stream_prompt(
        self,
        session_id: str,
        prompt: str,
        agy_conversation_id: str | None = None,
        model: str = "",
        effort: str = "",
        sandbox: bool = True,
        skip_permissions: bool = False,
        timeout_seconds: int = 300,
        workspace: Path | None = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        if config.demo_mode:
            async for ev in self._stream_demo(prompt, agy_conversation_id):
                yield ev
            return

        binary = self.resolve_binary()
        if not binary:
            yield {
                "type": "error",
                "error": (
                    f"OSIRIS engine ('{config.agy_bin}') tidak ditemukan di PATH server. "
                    "Pastikan OSIRIS engine sudah terpasang atau aktifkan AGYDECK_DEMO_MODE=true untuk pengujian UI."
                ),
            }
            return

        cwd = workspace or config.workspace
        cwd.mkdir(parents=True, exist_ok=True)

        cmd: list[str] = [
            binary,
            "-p",
            prompt,
            "--output-format",
            "stream-json",
        ]
        if agy_conversation_id:
            cmd += ["--conversation", agy_conversation_id]
        if model.strip():
            cmd += ["--model", model.strip()]
        if effort.strip():
            cmd += ["--effort", effort.strip()]
        if sandbox:
            cmd.extend(["--sandbox", "--disable-slash-commands"])
        elif skip_permissions:
            cmd.append("--dangerously-skip-permissions")
        if timeout_seconds > 0:
            cmd += ["--print-timeout", f"{timeout_seconds}s"]

        started = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self._active_procs[session_id] = proc

        collected_text: list[str] = []
        collected_thoughts: list[str] = []
        tool_events: list[dict[str, Any]] = []
        final_conv_id: str | None = agy_conversation_id
        final_usage: dict[str, Any] = {}
        final_status = "SUCCESS"
        final_error = ""

        try:
            assert proc.stdout is not None
            while True:
                line_bytes = await proc.stdout.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8", errors="replace").strip()
                if not line:
                    continue

                parsed = self._parse_stream_line(line)
                kind = parsed["type"]

                if kind == "conversation_id" and parsed.get("conversation_id"):
                    final_conv_id = parsed["conversation_id"]
                elif kind == "thought":
                    chunk = parsed.get("text", "")
                    if chunk:
                        collected_thoughts.append(chunk)
                        yield {"type": "thought", "text": chunk}
                elif kind == "tool":
                    tool_item = {
                        "name": parsed.get("name", "tool"),
                        "status": parsed.get("status", "running"),
                        "detail": parsed.get("detail", ""),
                    }
                    tool_events.append(tool_item)
                    yield {"type": "tool", "tool": tool_item}
                elif kind == "token":
                    chunk = mask_output_text(parsed.get("text", ""))
                    if chunk:
                        collected_text.append(chunk)
                        yield {"type": "token", "text": chunk}
                elif kind == "result":
                    if parsed.get("conversation_id"):
                        final_conv_id = parsed["conversation_id"]
                    if parsed.get("usage"):
                        final_usage = parsed["usage"]
                    if parsed.get("status"):
                        final_status = parsed["status"]
                    if parsed.get("error"):
                        final_error = mask_output_text(str(parsed["error"]))
                    full_resp = mask_output_text(parsed.get("response", ""))
                    if full_resp and not collected_text:
                        collected_text.append(full_resp)
                        yield {"type": "token", "text": full_resp}

            stderr_bytes = await proc.stderr.read() if proc.stderr else b""
            await proc.wait()
            elapsed = round(time.perf_counter() - started, 2)
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            if proc.returncode != 0 and final_status == "SUCCESS":
                if proc.returncode in (-15, -9, 130, 143):
                    final_status = "INTERRUPTED"
                else:
                    final_status = "ERROR"
                    final_error = final_error or stderr_text or f"Process exited with code {proc.returncode}"

            if final_status == "ERROR" and not collected_text:
                yield {
                    "type": "error",
                    "error": final_error or "OSIRIS engine returned an error.",
                    "status": final_status,
                    "duration_seconds": elapsed,
                }
                return

            yield {
                "type": "done",
                "content": "".join(collected_text),
                "thoughts": "".join(collected_thoughts),
                "tool_events": tool_events,
                "conversation_id": final_conv_id,
                "usage": final_usage,
                "duration_seconds": elapsed,
                "status": final_status,
                "stderr": stderr_text,
            }
        finally:
            self._active_procs.pop(session_id, None)

    def _parse_stream_line(self, line: str) -> dict[str, Any]:
        if not line.startswith("{"):
            return {"type": "token", "text": line + "\n"}
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return {"type": "token", "text": line + "\n"}

        if not isinstance(obj, dict):
            return {"type": "token", "text": str(obj)}

        ev_type = str(obj.get("event") or obj.get("type") or "").lower()

        # agy v1.5+ stream-json: {"event": "result", "result": {...}}
        if ev_type == "result" and isinstance(obj.get("result"), dict):
            res = obj["result"]
            return {
                "type": "result",
                "conversation_id": res.get("conversation_id") or obj.get("conversation_id"),
                "status": res.get("status", "SUCCESS"),
                "response": res.get("response", ""),
                "error": res.get("error", ""),
                "usage": res.get("usage") or {},
            }

        # agy v1.5+ stream-json: {"event": "step_update", "step_update": {...}}
        if ev_type == "step_update" and isinstance(obj.get("step_update"), dict):
            su = obj["step_update"]
            step_type = str(su.get("step_type") or "").lower()
            if su.get("text_delta"):
                return {"type": "token", "text": str(su["text_delta"])}
            thought_delta = su.get("thought_delta") or su.get("thinking_delta") or su.get("thinking")
            if thought_delta:
                return {"type": "thought", "text": str(thought_delta)}
            if step_type and step_type not in {"user_input", "agent_response"}:
                tool_name = (
                    su.get("tool_name")
                    or su.get("name")
                    or (su.get("tool") if isinstance(su.get("tool"), str) else None)
                    or step_type
                )
                detail = (
                    su.get("command")
                    or su.get("path")
                    or su.get("query")
                    or su.get("summary")
                    or su.get("message")
                    or ""
                )
                return {
                    "type": "tool",
                    "name": str(tool_name),
                    "status": str(su.get("state") or "ACTIVE"),
                    "detail": str(detail)[:240],
                }
            return {"type": "noop"}

        if "status" in obj and ("response" in obj or "error" in obj or "usage" in obj):
            return {
                "type": "result",
                "conversation_id": obj.get("conversation_id"),
                "status": obj.get("status"),
                "response": obj.get("response", ""),
                "error": obj.get("error", ""),
                "usage": obj.get("usage") or {},
            }

        if ev_type in {"thought", "thinking", "reasoning"}:
            text = obj.get("text") or obj.get("delta") or obj.get("content") or ""
            return {"type": "thought", "text": str(text)}

        if ev_type in {"tool_call", "tool_use", "tool_result", "tool"}:
            return {
                "type": "tool",
                "name": str(obj.get("name") or obj.get("tool") or "tool"),
                "status": str(obj.get("status") or ev_type),
                "detail": str(obj.get("args") or obj.get("input") or obj.get("output") or "")[:240],
            }

        if ev_type in {"init", "session", "metadata"} and obj.get("conversation_id"):
            return {"type": "conversation_id", "conversation_id": obj.get("conversation_id")}

        text = obj.get("delta") or obj.get("text") or obj.get("content") or obj.get("message")
        if isinstance(text, str) and text:
            return {"type": "token", "text": text}

        return {"type": "noop"}

    async def _stream_demo(
        self,
        prompt: str,
        agy_conversation_id: str | None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        started = time.perf_counter()
        conv_id = agy_conversation_id or f"demo-{int(time.time())}"
        yield {
            "type": "thought",
            "text": "Demo mode aktif: mensimulasikan streaming respons dari model OSIRIS.\n",
        }
        await asyncio.sleep(0.25)

        reply = (
            f"**OSIRIS Demo Mode** menerima prompt Anda:\n\n"
            f"> {prompt}\n\n"
            "Saat dijalankan di server dengan OSIRIS Engine aktif, "
            "respons ini akan berasal langsung dari **model OSIRIS** secara real-time."
        )
        words = reply.split(" ")
        for idx, word in enumerate(words):
            chunk = word + (" " if idx < len(words) - 1 else "")
            yield {"type": "token", "text": chunk}
            await asyncio.sleep(0.025)

        elapsed = round(time.perf_counter() - started, 2)
        yield {
            "type": "done",
            "content": reply,
            "thoughts": "Demo mode aktif: mensimulasikan streaming respons dari model OSIRIS.\n",
            "tool_events": [],
            "conversation_id": conv_id,
            "usage": {
                "input_tokens": max(12, len(prompt.split()) * 2),
                "output_tokens": len(words),
                "thinking_tokens": 14,
                "total_tokens": max(12, len(prompt.split()) * 2) + len(words) + 14,
            },
            "duration_seconds": elapsed,
            "status": "SUCCESS",
            "stderr": "",
        }


runner = AgyRunner()
