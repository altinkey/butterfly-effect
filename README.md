# 🦋 The Butterfly Effect

**Change one moment. Rewrite everything.**

> Entry for the [SubQ Contextmaxxing Competition](https://subq.ai/contextmax) — Most Viral / Grand Prize.

**What if the Soviet Union collapsed in 1941?** [Watch the 34-second research walkthrough](docs/research-demo.mp4) (recorded before the timeline redesign).

![Current research timeline with baseline and alternate events, numbered citations and expandable reasoning](docs/timeline.jpeg)

Read the two outcomes side by side, open **Why this changes** for the causal sequence, or follow a numbered citation to its source. On narrow screens the baseline appears directly above its alternate outcome.

**Research** opens by default. Ask a counterfactual about history, science or fiction. Savant first proposes up to ten English Wikipedia article titles. The backend requests those titles with three concurrent requests at most, follows article redirects, skips disambiguation pages and duplicates, and takes up to 32,000 characters per article. With at least three usable articles, Savant reads the collected text together in one analysis request. Open the source list or the links on each ripple to check the baseline. The model may choose weak sources, miss relevant articles or infer the wrong consequences. The app checks reference IDs, not whether an article proves a claim. This is a single encyclopedia, not independent corroboration. Niche questions may fail.

**Live example:** Savant analyzed 49,706 words from 10 articles (67,025 prompt tokens, 4,336 completion tokens, 144.32 seconds for analysis alone). The video replays [that saved response](data/research_demo.json). Use `/?demo=research` to open it locally. For a fresh run, **Rewrite history** uses your SubQ credits. Your question goes to SubQ and generated titles go to Wikimedia. Avoid private details.

**Script** preserves the original experiment. Savant reads the whole play and traces which scenes change and which events survive. Open `/?demo=1` for the saved Shakespeare run.

▶ **[Watch the 26-second demo (MP4, silent screen capture)](docs/demo.mp4)** — recorded from the local app using the cached real Savant response. A live full-script run takes about 4–5 minutes; the demo skips that wait.

## How Script mode works

1. Loads a complete play script into numbered, citable scenes (`A4S1`, `A5S3`, …).
2. Sends **the entire script in one request** together with the viewer's "what if" question to **`subq-savant-1.4`**.
3. Savant returns a structured alternate timeline:
   - where the timeline **splits** (original moment vs changed moment),
   - **ripples** through later scenes (original event vs alternate event, causal chain, evidence scene ids, confidence),
   - **unchanged anchors** — events that still happen because the deviation doesn't touch their causes,
   - **overlooked clues** from earlier scenes that change the outcome,
   - an **alternate ending**.
4. The web UI renders the split, the ripple timeline, and clickable scene chips that open the actual text of the original script.

Example (cached real Savant output, included in `data/demo_response.json`):

> **Deviation:** What if Romeo received Friar Lawrence's letter before buying the poison?
>
> Savant reads all 24 scenes (25,395 words). It concludes that Romeo skips the poison, Friar Lawrence still walks to the tomb expecting nobody to know, **Paris still keeps his vigil** because his grief is independent of the letter, and the final scene turns from double suicide into a hurried escape from the approaching watch. It points to three easily missed clues, including Capulet moving the wedding to the next morning (`A4S2`).

## How Script mode uses SubQ Savant

- **One request, full context:** the backend (`app/savant.py`) sends the whole script (`render_full_script`, 24 scenes, ~40k prompt tokens) every time. There is no chunking, no RAG, no vector database.
- **Model:** `subq-savant-1.4` via the OpenAI-compatible Chat Completions endpoint (`https://api.subq.ai/v1/chat/completions`).
- **Structured output:** a strict JSON schema (`RESULT_SCHEMA`) with per-scene evidence ids, causal chains and confidence levels. Every citation is validated against the real scene ids after the call (`app/main.py: validate_result`); unknown citations are flagged in the UI.
- **Reasoning budget:** `reasoning_effort` defaults to `low` for demo latency; set `SUBQ_REASONING_EFFORT=high` (or `max`) for deeper runs. The default `high` run is kept in `benchmark/results/full_default_effort.json`.

### Why long context matters here

The interesting clues are **far apart**: the sleeping potion's duration is in Act IV scene 1, the undelivered letter in Act V scene 2, Paris's vigil in Act V scene 3, and the rushed wedding in Act IV scene 2. Retrieval has to guess which passages matter before it knows what the question will need. Savant sees them all at once, so it can keep an independent event like Paris's vigil unchanged while rewriting everything that depends on Romeo's knowledge. See [`benchmark/`](benchmark/README.md) for a same-model, same-question full-context vs. retrieval-excerpts comparison.

## Script mode limits

- **Context is not memory.** The script is supplied in the request; Savant does not permanently remember it between calls.
- **Alternate events are simulated, not canon.** The prompt requires original-script citations for constraints and marks uncertain branches with confidence levels, but the model can still reason incorrectly or miss a detail. Citation validation only checks that scene ids exist, not that the interpretation is right.
- **The model has seen the ending; the characters have not.** The system prompt forbids characters from using knowledge they haven't acquired by that point in the alternate timeline.
- **Latency:** a full-script structured run takes roughly 3–5 minutes on the preview API (measured below). "See a finished example" loads a cached real response instantly.

## Run locally

```powershell
# from the project folder, with Python 3.12+
python -m venv .venv
.venv\Scripts\python.exe -m pip install --cache-dir .\pip-cache -r requirements.txt

# set your SubQ key (https://console.subq.ai)
$env:SUBQ_API_KEY = "sk-..."
# or copy .env.example to .env
# (SUBQ_API_KEY_FILE in .env can point to a one-line key file instead)
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload
```

Open <http://127.0.0.1:8765>.

For the tested Windows x64 CPython 3.12 environment, use `--require-hashes -r requirements-win312.lock` instead of `-r requirements.txt` in the install command. Run offline tests with `.venv\Scripts\python.exe -m unittest discover -s tests -v`.

### Live simulation API

`POST /api/simulate` accepts `{"mode":"research","deviation":"What if Earth had no Moon?"}`. Omitting `mode` preserves the `script` API default. Scene hints only apply to scripts. The response is **202** with a `job_id`. Poll `GET /api/simulate/{job_id}` every three seconds: **202** with a stage while running, **200** with the timeline, **502** on failure, or **404** after expiry. Treat the URL as private. Results expire 15 minutes after completion. `/api/demo` and `/api/demo?mode=research` are read-only.

Run **one worker**: jobs and limits live in process memory and reset on restart. Only one simulation runs at a time, with a 10-minute script or 15-minute research deadline and three starts per client IP per rolling hour. Busy or rate-limited requests return **429** with `Retry-After`. For public deployments, restrict access to the paid endpoint, trust forwarded IPs only from your proxy, and keep job URLs out of access logs. IP limits alone do not cap total spending.

### Using a different script

Replace `data/romeo_and_juliet.txt` with another plain-text script in the same Gutenberg format (ALL-CAPS `ACT` / `SCENE` headings). The parser in `app/script_store.py` turns headings into stable `A#S#` scene ids. `data/demo_response.json` is the cached example shown by "See a finished example".

## Script measurements (actual runs)

| Run | Model / effort | Prompt tokens | Completion tokens | Wall time | Citation check |
|---|---|---:|---:|---:|---|
| Full script — default effort | `subq-savant-1.4` / default (`high`) | 39,937 | 15,625 | 316.8 s | all scene ids valid |
| Full script — low effort (demo) | `subq-savant-1.4` / `low` | 39,937 | 10,840 | 267.0 s | all scene ids valid |
| Retrieved excerpts (6 scenes) | `subq-savant-1.4` / `low` | 12,442 | 10,399 | 175.2 s | all scene ids valid |

> Completion tokens include Savant's reasoning tokens. Timings were measured on 2026-12-17 from a local Windows machine and will vary with API load.

**Benchmark result:** on the fixed question above, the full-script run cited **6/6** decision-critical scenes (`A4S1`, `A5S2`, `A5S1`, `A5S3`, `A4S2`, `A3S1`); the retrieval baseline (top 6 scenes) cited **3/6**, missing the potion's duration/plan, the moved wedding and the banishment. Details and caveats: [`benchmark/README.md`](benchmark/README.md).

## Project layout

```text
app/
  main.py          FastAPI routes, citation validation, demo cache
  research.py      Savant topic planning and Wikipedia article retrieval
  savant.py        Savant client, system prompt, strict JSON schema, key loading
  script_store.py  Gutenberg script parser → citable scenes + full-script renderer
static/
  index.html       single-page UI
  style.css        cinematic dark theme, responsive down to mobile
  app.js           loading stages, ripple timeline, evidence modal
data/
  romeo_and_juliet.txt   Project Gutenberg eBook #1513 (public domain)
  demo_response.json     cached real Savant output for the example button
benchmark/
  run_benchmark.py       context ablation: full script vs top-6 retrieved scenes
  results/               raw outputs + comparison.json
docs/
  research-demo.mp4      34-second research walkthrough
  demo.mp4               26-second walkthrough (uses the cached example)
  screenshot.jpeg        result screen
```

## Credits

- [Wikipedia contributors](https://en.wikipedia.org/wiki/Wikipedia:Copyrights), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Source links accompany each research result. Article text is extracted and truncated for analysis.

- *Romeo and Juliet* by William Shakespeare — Project Gutenberg eBook #1513, public domain.
- Long-context inference by [SubQ Savant](https://subq.ai/) (`subq-savant-1.4`).

Built for the Contextmaxxing Competition. `#BuiltWithSavant #contest`
