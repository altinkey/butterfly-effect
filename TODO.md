# The Butterfly Effect

**Selected for [SubQ Contextmaxxing](https://subq.ai/contextmax)** · Most Viral / Grand Prize

> Change one moment in a movie. See which scenes unravel, which survive, and why.

After a movie, fans ask “What if they’d done this instead?” A viewer might forget an earlier promise, a hidden motive, or who knew a secret. Give Savant the complete script and one change. Show a plausible alternate story alongside the original, highlighting the easily missed details that make the difference.

**Context is not permanent memory.** Supply the script in the analysis request, leaving room for instructions and output. Savant can miss details. Cite the original scenes and label invented events as predictions, not facts. The model can see the ending; the characters cannot.

## Status

**Checkpoint:** Local MVP built and verified (FastAPI + vanilla JS, live Savant runs). 26 s demo recorded (`docs/demo.mp4`, `docs/screenshot.jpeg`). Public repo: https://github.com/altinkey/butterfly-effect. Next: post on X and submit the entry form.

## Phase 1 — Define the first story and benchmark

- [x] Select The Butterfly Effect.
- [x] Choose a complete original, public-domain, or licensed script for the public demo. → *Romeo and Juliet*, Project Gutenberg #1513 (`data/romeo_and_juliet.txt`).
- [x] Number the scenes and verify the whole script fits in one Savant request. → 24 scenes, 25,395 words, 39,937 prompt tokens in one live call.
- [x] Pick one decision with consequences spread across distant scenes. Record the relevant clues and at least one independent event that should stay unchanged. → Romeo gets the letter before buying poison. Clues: `A4S1` potion lasts 42 hours, `A4S2` wedding moved up, `A5S2` Friar John quarantined. Anchor: Paris still keeps his vigil (`A5S3`).
- [ ] Define the comparison: same question, full script versus retrieved excerpts. Score overlooked clues, unsupported claims, and character knowledge errors. → *Partially done:* `benchmark/run_benchmark.py` ran both modes and scored citation coverage of 6 decision-critical scenes (full 6/6, retrieval 3/6). No systematic scoring of unsupported claims or character-knowledge errors yet.

Example: **What if Romeo received the letter before buying poison?** He would know Juliet’s death was staged. But would Paris still visit the tomb? His reason for going hasn’t changed. That surviving event could drive the next twist.

## Phase 2 — Simulate one change

- [x] Accept a viewer’s “what if” and identify the precise scene where the timelines split. → `POST /api/simulate`; split shown in the split panel.
- [x] Send the full script, scene IDs and deviation to Savant together. Preserve events before the split. → yes, strict rule 2 in `app/savant.py`.
- [x] Trace consequences through motives, relationships, timing and what each character knows at that point. → live run covers Paris's independent vigil, Friar Lawrence's uncertainty, the watch.
- [x] For each affected scene, show the original event, supporting scene IDs, alternate event and causal link to the previous change. → ripple cards in `static/app.js`.
- [x] Flag uncertain branches and explain which outcome depends on which assumption. Check citations against the script. → confidence chips + `validate_result` (0 invalid in live runs).

## Phase 3 — Make the reveal shareable

- [ ] Show synchronized original and alternate timelines with a visible split. Let viewers open the earlier clue behind each twist. → *Partially done:* single ripple timeline with split panel, unchanged anchors, clue cards and clickable original-scene modal. Not yet two side-by-side synchronized lanes.
- [x] Let viewers change the decision and replay the ripple effect. → editable query + presets + split-scene hint; each run re-sends the full script.
- [x] Run the Phase 1 comparison and report measured results, including mistakes. → `benchmark/README.md` (full 6/6 vs retrieval 3/6, caveats listed).
- [x] Record a short demo: viewer question → split → surprising consequence → earlier scene that explains it. → `docs/demo.mp4` (25.7 s, 1264×720, 30 fps, silent screen capture; uses the cached real Savant result, noted in README).

## Phase 4 — Submit

**Deadline: December 18, 2026, 11:59 p.m. PT.** [Official rules](https://subq.ai/contextmax/rules)

- [x] Publish the code in a public repo. Explain Savant’s long-context role in the README and credit third-party materials. → https://github.com/altinkey/butterfly-effect (public, account `altinkey`).
- [ ] Post the demo and repo link publicly on X with @subquadratic, #BuiltWithSavant and #contest.
- [ ] Submit both links through the [entry form](https://subq.ai/contextmax#entry-form).

## Idea archive — all 17 competition concepts

Only The Butterfly Effect is selected for development.

### Grand Prize

1. **DOMINO — The Consequence Engine:** Map how a business decision ripples through code, contracts, policies and customer commitments.
2. **Before It Happened:** Look for early warning signals in records cut off before a known failure, then compare with the historical outcome.
3. **Project Genesis:** Reconstruct an abandoned project’s original intent, missing features and recovery plan from code, history and notes.

### Best Coding Application

4. **Code Archaeologist:** Explain why code exists using commits, issues, rejected approaches and past incidents.
5. **Ghost Contract:** Find incompatible assumptions across components, such as time zones, units and API expectations.
6. **Repo Surgeon:** Simulate a repository-wide migration, map dependencies and plan verification and rollback.

### Best Document Intelligence

7. **Promise Tracker:** Follow public commitments through years of filings to identify fulfilled, revised or dropped targets.
8. **Contradiction Atlas:** Connect conflicting passages across large collections while distinguishing exceptions and superseded rules.
9. **The Missing Experiment:** Identify unanswered questions and missing comparisons within an open research collection.
10. **Fineprint:** Find incompatible obligations across contracts, licenses, insurance and vendor terms.

### Best Agent Workflow

11. **Agent Black Box:** Replay long agent sessions to trace instruction drift, repeated mistakes and unsupported success claims.
12. **The Council:** Give a supervisor full specialist-agent histories to reconcile conflicting decisions and integration problems.
13. **Phoenix:** Recover a failed session by reconstructing the goal, valid progress, failed attempts and next safe step.

### Most Viral

14. **The Butterfly Effect — SELECTED:** Change one story decision and trace the alternate timeline using the complete script.
15. **Who Knew What?:** Track character knowledge, secrets, alibis and information transfers at each point in a mystery.
16. **Your Digital Biography:** Turn personal archives into a timeline of forgotten goals, recurring interests and changing perspectives.
17. **The Internet Time Machine:** Answer questions from a date-limited archive and compare the evidence with later outcomes.
