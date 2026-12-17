"""Context ablation: full script vs retrieval-based excerpts, same model, same question.

Usage:
  .venv/Scripts/python.exe -B benchmark/run_benchmark.py full
  .venv/Scripts/python.exe -B benchmark/run_benchmark.py retrieval
  .venv/Scripts/python.exe -B benchmark/run_benchmark.py compare
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import pathlib
import re
import sys
import time
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import savant  # noqa: E402
from app.script_store import parse_play, render_full_script  # noqa: E402

RESULTS = ROOT / "benchmark" / "results"
DEV = "What if Romeo received Friar Lawrence's letter before buying the poison?"
SPLIT = "A5S1"
STOP = set("the a an and or of to in is it that this what if be as with for on by his her their he she they i you we not no do does did was were are had has have but so at from into than then them there here when who whom which will would can could should".split())

# Rubric: facts in the script that a strong simulation should notice or cite.
RUBRIC = {
    "A4S1": ["sleeping potion lasts forty-two hours / two and forty hours", "Friar Lawrence's plan for Romeo to meet Juliet at the tomb"],
    "A5S2": ["Friar John was quarantined / suspected infection, the letter never reached Romeo"],
    "A5S1": ["Balthasar tells Romeo Juliet is dead", "Romeo buys poison from the Apothecary"],
    "A5S3": ["Paris keeps vigil at the tomb", "Juliet wakes and finds Romeo dead", "watch arrives / Balthasar and Lawrence detained"],
    "A4S2": ["Capulet moves the wedding to the next morning"],
    "A3S1": ["Romeo kills Tybalt and is banished"],
}


def retrieve(scenes, query: str, k: int = 6):
    terms = [t for t in re.findall(r"[a-z']+", query.lower()) if t not in STOP]
    docs = [Counter(re.findall(r"[a-z']+", s.text.lower())) for s in scenes]
    df = Counter()
    for d in docs:
        for t in set(d):
            df[t] += 1
    scored = []
    for i, (sc, d) in enumerate(zip(scenes, docs)):
        score = 0.0
        for t in terms:
            if d[t]:
                idf = math.log((len(scenes) + 1) / (df[t] + 0.5))
                score += (1 + math.log(d[t])) * idf
        scored.append((score, i))
    scored.sort(reverse=True)
    picked = sorted(i for _, i in scored[:k])
    return [scenes[i] for i in picked]


async def run_full():
    raw = (ROOT / "data" / "romeo_and_juliet.txt").read_text(encoding="utf-8")
    title, scenes = parse_play(raw, title_prefix="Romeo and Juliet")
    full = render_full_script(scenes)
    t0 = time.perf_counter()
    res = await savant.simulate(full, DEV, SPLIT, title)
    res["_meta"]["wall_s"] = round(time.perf_counter() - t0, 1)
    res["_mode"] = "full"
    (RESULTS / "full.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("full:", res["_meta"])


async def run_retrieval():
    raw = (ROOT / "data" / "romeo_and_juliet.txt").read_text(encoding="utf-8")
    title, scenes = parse_play(raw, title_prefix="Romeo and Juliet")
    picked = retrieve(scenes, DEV, 6)
    ids = [s.id for s in picked]
    excerpt = render_full_script(picked)
    messages = savant.build_messages(
        excerpt + "\n\n[NOTE: Only 6 retrieved scenes are shown; other scenes were not provided. Cite only scene ids present above.]",
        DEV, SPLIT, title,
    )
    # Replace the "complete script" claim so the baseline is not misled about its input.
    messages[0]["content"] = messages[0]["content"].replace(
        "You receive the COMPLETE script of a play or film, split into numbered scenes like [A4S1], and one viewer deviation",
        "You receive EXCERPTS of a play or film, split into numbered scenes like [A4S1], and one viewer deviation",
    ).replace("The original events are canon.", "The excerpts are canon. Scenes not shown are unknown to you; do not assume they are unchanged or invent their content.")
    import httpx
    payload = {
        "model": savant.MODEL, "messages": messages,
        "reasoning_effort": os.environ.get("SUBQ_REASONING_EFFORT", "low"),
        "response_format": {"type": "json_schema", "json_schema": {"name": "butterfly_effect", "strict": True, "schema": savant.RESULT_SCHEMA}},
    }
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=20.0)) as c:
        r = await c.post(f"{savant.BASE_URL}/chat/completions", json=payload, headers={"Authorization": f"Bearer {savant.api_key()}"})
    r.raise_for_status()
    data = r.json()
    res = savant._extract_json(data["choices"][0]["message"]["content"])
    usage = data.get("usage", {})
    res["_meta"] = {"model": data.get("model", savant.MODEL), "reasoning_effort": payload["reasoning_effort"],
                    "elapsed_s": round(time.perf_counter() - t0, 2), "prompt_tokens": usage.get("prompt_tokens"),
                    "completion_tokens": usage.get("completion_tokens"), "total_tokens": usage.get("total_tokens"),
                    "retrieved_scene_ids": ids}
    res["_mode"] = "retrieval"
    (RESULTS / "retrieval.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("retrieval:", res["_meta"], ids)


def compare():
    raw = (ROOT / "data" / "romeo_and_juliet.txt").read_text(encoding="utf-8")
    _, scenes = parse_play(raw)
    known = {s.id for s in scenes}
    rows = {}
    for mode in ("full", "retrieval"):
        p = RESULTS / f"{mode}.json"
        if not p.exists():
            print("missing", p)
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        blob = json.dumps(d).lower()
        cited = set()
        invalid = []
        for r in d["ripples"]:
            cited.update(r["evidence_scene_ids"])
        for c in d["overlooked_clues"]:
            cited.add(c["scene_id"])
        for a in d["unchanged_anchors"]:
            cited.add(a["scene_id"])
        invalid = sorted(c for c in cited if c not in known)
        # Objective rubric: did the simulation cite the scenes that hold the facts
        # that decide this deviation? (Full list and rationale in benchmark/README.md)
        rows[mode] = {
            "cited_scene_ids": sorted(cited),
            "invalid_citations": invalid,
            "rubric_scenes_cited": sorted(cited & set(RUBRIC)),
            "rubric_scenes_missed": sorted(set(RUBRIC) - cited),
            "prompt_tokens": d["_meta"].get("prompt_tokens"),
            "completion_tokens": d["_meta"].get("completion_tokens"),
            "elapsed_s": d["_meta"].get("elapsed_s"),
            "retrieved_scene_ids": d["_meta"].get("retrieved_scene_ids"),
            "distinct_ripple_scenes": len({r["scene_id"] for r in d["ripples"]}),
            "clue_scene_ids": [c["scene_id"] for c in d["overlooked_clues"]],
            "anchor_scene_ids": [a["scene_id"] for a in d["unchanged_anchors"]],
        }
    out = json.dumps(rows, indent=2)
    (RESULTS / "comparison.json").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    RESULTS.mkdir(parents=True, exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else "compare"
    if mode == "full":
        asyncio.run(run_full())
    elif mode == "retrieval":
        asyncio.run(run_retrieval())
    else:
        compare()
