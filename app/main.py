"""FastAPI backend for The Butterfly Effect."""
from __future__ import annotations

import asyncio
import json
import pathlib
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import savant
from app.script_store import Scene, parse_play, render_full_script

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
STATIC = ROOT / "static"
CACHE_FILE = DATA / "demo_response.json"

app = FastAPI(title="The Butterfly Effect")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_lock = asyncio.Lock()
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
async def demo() -> dict[str, Any]:
    if not CACHE_FILE.exists():
        raise HTTPException(404, "No saved demo yet")
    return json.loads(CACHE_FILE.read_text(encoding="utf-8"))


def validate_result(result: dict[str, Any], known: set[str]) -> dict[str, Any]:
    """Flag citations that do not exist in the script, so the UI can be honest about them."""
    split = result.get("split") or {}
    if split.get("scene_id") not in known:
        raise HTTPException(502, f"Savant returned an unknown split scene: {split.get('scene_id')}")
    invalid: list[str] = []
    for item in result.get("ripples", []):
        for sid in item.get("evidence_scene_ids", []):
            if sid not in known and sid not in invalid:
                invalid.append(sid)
    for item in result.get("overlooked_clues", []):
        if item.get("scene_id") not in known:
            invalid.append(str(item.get("scene_id")))
    for item in result.get("unchanged_anchors", []):
        if item.get("scene_id") not in known:
            invalid.append(str(item.get("scene_id")))
    result["_validation"] = {"invalid_citations": invalid, "citations_checked": True}
    return result


@app.post("/api/simulate")
async def simulate(req: SimulateRequest) -> dict[str, Any]:
    s = load_story()
    if req.split_scene and req.split_scene not in s["by_id"]:
        raise HTTPException(422, "Unknown split scene")
    async with _lock:
        try:
            result = await savant.simulate(s["full"], req.deviation, req.split_scene, s["title"])
        except Exception as exc:  # surfaced to the UI with a readable message
            raise HTTPException(502, f"Simulation failed: {exc}") from exc
    result = validate_result(result, set(s["by_id"]))
    result["_request"] = {"deviation": req.deviation, "split_scene": req.split_scene}
    result["_saved_at"] = __import__("datetime").datetime.now().isoformat(timespec="seconds")
    if not result["_validation"]["invalid_citations"]:
        CACHE_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
