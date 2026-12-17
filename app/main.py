"""FastAPI backend for The Butterfly Effect."""
from __future__ import annotations

import asyncio
import json
import logging
import pathlib
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import research, savant
from app.script_store import Scene, parse_play, render_full_script

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
STATIC = ROOT / "static"
CACHE_FILE = DATA / "demo_response.json"

app = FastAPI(title="The Butterfly Effect")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

logger = logging.getLogger(__name__)
WINDOW = 3600
RESULT_TTL = 900
JOB_TIMEOUT = 600
_starts: dict[str, list[float]] = {}


@dataclass
class Job:
    stage: str = "Starting simulation…"
    error: str = "Simulation unavailable. Please try again later."
    task: asyncio.Task | None = None
    result: dict[str, Any] | None = None
    expires: float = float("inf")


_jobs: dict[str, Job] = {}
_script_cache: dict[str, Any] | None = None


def load_story() -> dict[str, Any]:
    global _script_cache
    if _script_cache is None:
        raw = (DATA / "romeo_and_juliet.txt").read_text(encoding="utf-8")
        title, scenes = parse_play(raw, title_prefix="Romeo and Juliet")
        by_id = {s.id: s for s in scenes}
        full = render_full_script(scenes)
        _script_cache = {
            "title": title,
            "scenes": scenes,
            "by_id": by_id,
            "full": full,
            "words": sum(s.words for s in scenes),
        }
    return _script_cache


class SimulateRequest(BaseModel):
    mode: Literal["script", "research"] = "script"
    deviation: str = Field(min_length=8, max_length=600)
    split_scene: str | None = None


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/story")
async def story() -> dict[str, Any]:
    s = load_story()
    return {
        "title": s["title"],
        "words": s["words"],
        "scene_count": len(s["scenes"]),
        "scenes": [{"id": x.id, "label": x.label, "words": x.words} for x in s["scenes"]],
    }


@app.get("/api/scenes/{scene_id}")
async def scene(scene_id: str) -> dict[str, Any]:
    s = load_story()
    sc: Scene | None = s["by_id"].get(scene_id)
    if not sc:
        raise HTTPException(404, "Scene not found")
    return sc.as_dict()


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"ok": True, "savant_model": savant.MODEL}


@app.get("/api/demo")
async def demo(mode: Literal["script", "research"] = "script") -> dict[str, Any]:
    path = DATA / "research_demo.json" if mode == "research" else CACHE_FILE
    if not path.exists():
        raise HTTPException(404, "No saved demo yet")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_result(result: dict[str, Any], known: set[str]) -> dict[str, Any]:
    """Flag citations that do not exist in the script, so the UI can be honest about them."""
    split = result.get("split") or {}
    if split.get("scene_id") not in known:
        raise HTTPException(502, "Invalid split scene")
    invalid: list[str] = []
    for item in result.get("ripples", []):
        for sid in [item.get("scene_id"), *item.get("evidence_scene_ids", [])]:
            if sid not in known and sid not in invalid:
                invalid.append(str(sid))
    for item in result.get("overlooked_clues", []):
        if item.get("scene_id") not in known:
            invalid.append(str(item.get("scene_id")))
    for item in result.get("unchanged_anchors", []):
        if item.get("scene_id") not in known:
            invalid.append(str(item.get("scene_id")))
    result["_validation"] = {"invalid_citations": invalid, "citations_checked": True}
    return result


async def _generate(job_id: str, req: SimulateRequest, s: dict[str, Any]) -> None:
    job = _jobs[job_id]
    try:
        async with asyncio.timeout(900 if req.mode == "research" else JOB_TIMEOUT):
            if req.mode == "research":
                result = await research.run(req.deviation, lambda msg: setattr(job, "stage", msg))
                validate_result(result, set(result["_sources"]))
                if result["_validation"]["invalid_citations"]:
                    raise research.InsufficientSources()
            else:
                result = await savant.simulate(s["full"], req.deviation, req.split_scene, s["title"])
                result.pop("_sources", None)
                validate_result(result, set(s["by_id"]))
        result["_request"] = req.model_dump()
        result["_saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        job.result = result
    except research.InsufficientSources:
        job.error = "Insufficient usable sources or citations. Try naming a specific event, person or time period."
    except Exception as exc:
        logger.warning("Simulation failed: %s", type(exc).__name__)
    finally:
        job.expires = time.monotonic() + RESULT_TTL
        asyncio.get_running_loop().call_later(RESULT_TTL, _jobs.pop, job_id, None)


@app.post("/api/simulate", status_code=202)
async def simulate(req: SimulateRequest, request: Request) -> dict[str, str]:
    if req.mode == "research" and req.split_scene:
        raise HTTPException(422, "Scene hints apply only to Script mode")
    s = load_story() if req.mode == "script" else {}
    if req.split_scene and req.split_scene not in s["by_id"]:
        raise HTTPException(422, "Unknown split scene")
    # Single event loop: no await between admission check and task registration.
    if any(j.task and not j.task.done() for j in _jobs.values()):
        raise HTTPException(429, "Another simulation is running. Try again later.", headers={"Retry-After": "15"})
    now = time.monotonic()
    for host, times in list(_starts.items()):
        if times[-1] <= now - WINDOW:
            del _starts[host]
    ip = request.client.host if request.client else "unknown"
    recent = [t for t in _starts.get(ip, []) if t > now - WINDOW]
    if len(recent) >= 3:
        raise HTTPException(429, "Three simulations per hour allowed. Try again later.",
                            headers={"Retry-After": str(int(recent[0] + WINDOW - now) + 1)})
    _starts[ip] = [*recent, now]
    job_id = secrets.token_urlsafe(32)
    job = _jobs[job_id] = Job()
    job.task = asyncio.create_task(_generate(job_id, req, s))
    return {"job_id": job_id}


@app.get("/api/simulate/{job_id}")
async def poll(job_id: str) -> JSONResponse:
    job = _jobs.get(job_id)
    headers = {"Cache-Control": "no-store"}
    if not job or job.expires <= time.monotonic():
        raise HTTPException(404, "Simulation expired or not found.", headers=headers)
    if job.task and not job.task.done():
        return JSONResponse({"status": "running", "stage": job.stage}, 202, headers=headers)
    if job.result is None:
        raise HTTPException(502, job.error, headers=headers)
    return JSONResponse(job.result, headers=headers)
