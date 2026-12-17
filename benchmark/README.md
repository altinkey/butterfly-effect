# Benchmark — does the full script change the answer?

**Question (fixed):** *"What if Romeo received Friar Lawrence's letter before buying the poison?"*
**Hint given to both runs:** split around `A5S1`. **Schema:** identical strict `RESULT_SCHEMA`.
**Model:** `subq-savant-1.4`, `reasoning_effort=low` for both, so the only variable is what the model can see.

| | Full context | Retrieval baseline |
|---|---|---|
| Input | All 24 scenes (25,395 words) in one request | Top 6 scenes by keyword/BM25-style scoring |
| Scenes shown | all | `A1S2, A2S4, A3S3, A5S1, A5S2, A5S3` |
| Prompt tokens | 39,937 | 12,442 |
| Completion tokens (incl. reasoning) | 10,840 | 10,399 |
| Wall time | 267.0 s | 175.2 s |
| Invalid citations | none | none |

## Rubric

Six scenes hold the facts that decide how this deviation plays out. A simulation is counted as citing a scene if it appears in ripple evidence, unchanged anchors or overlooked clues.

| Scene | Fact that decides the outcome | Full | Retrieval |
|---|---|:--:|:--:|
| `A4S1` | Friar Lawrence's plan, and the potion lasts "two and forty hours" | ✅ | ❌ |
| `A5S2` | Friar John quarantined; the letter never reached Romeo | ✅ | ✅ |
| `A5S1` | Balthasar's false report; Romeo asks for letters, then buys poison | ✅ | ✅ |
| `A5S3` | Paris's vigil; Juliet wakes; the watch arrives | ✅ | ✅ |
| `A4S2` | Capulet moves the wedding to the next morning | ✅ | ❌ |
| `A3S1` | Romeo kills Tybalt and is banished | ✅ | ❌ |

**Result:** full context cited **6/6** decision-critical scenes; retrieval cited **3/6**. The three misses matter concretely:

- Without `A4S1`, the retrieval run knows the potion plan only second-hand from Friar Lawrence's final confession (`A5S3`) and never sees its timing (`two and forty hours`) or the instruction that Romeo should take Juliet to Mantua.
- Without `A3S1`, it cannot ground why Paris draws on Romeo as a banished killer, or why Romeo's return is illegal.
- Without `A4S2`, it misses the moved wedding that compresses the whole timeline.

The retrieval run is still coherent because the retrieved Act V scenes contain enough of the ending to reconstruct a plausible summary. That is exactly the trap: **retrieval gets the gist; full context gets the constraints that decide the branches.** It also influences the "overlooked clues": the full-context run points to the forty-two-hour potion (`A4S1`), the moved wedding (`A4S2`) and Friar Lawrence's rescue plan (`A5S2`); the retrieval run cannot cite any of Act IV.

## Caveats (honest)

- This is a **single question** with a hand-written rubric of six scenes, not a statistically powered evaluation. It demonstrates a mechanism; it is not a general benchmark.
- Citation presence is scored, not citation correctness. I read both outputs; neither fabricated scene ids. The full-context output also contains its own errors: it repeats several ripples under the same scene id (`A5S3`), and its `A5S2` ripple is speculative.
- The retrieval baseline is deliberately simple (lexical top-6, no reranking, no iterative retrieval). A stronger agentic RAG system would do better, at the cost of extra calls and latency, and still has to decide what to retrieve before knowing which detail will matter.
- Only one deviation was run. A second natural-language deviation run (no split hint) is the obvious next evaluation.

## Reproduce

```powershell
.venv\Scripts\python.exe -B benchmark\run_benchmark.py full        # ~4-5 min
.venv\Scripts\python.exe -B benchmark\run_benchmark.py retrieval   # ~3 min
.venv\Scripts\python.exe -B benchmark\run_benchmark.py compare     # instant
```

Raw outputs: `benchmark/results/full.json`, `results/retrieval.json`, `results/comparison.json`.
A default-effort (`high`) full-context run is archived in `results/full_default_effort.json` (316.8 s, 15,625 completion tokens, all citations valid).
