const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const PRESETS = [
  "What if Romeo received Friar Lawrence’s letter before buying the poison?",
  "What if Juliet woke up before Romeo drank the poison?",
  "What if Tybalt never recognized Romeo at the Capulet feast?",
  "What if the Apothecary refused to sell Romeo the poison?",
];

let SCENES = new Map();
let loadingTimer = null;
let research = true;
let sources = null;
const QUESTIONS = [
  "What if the Soviet Union collapsed in 1941?",
  "What if Earth had no Moon?",
  "What if the printing press arrived 200 years later?",
];

function setMode(value) {
  research = value;
  $("researchMode").setAttribute("aria-pressed", String(value));
  $("scriptMode").setAttribute("aria-pressed", String(!value));
  $("storyStats").classList.toggle("hidden", value);
  $("sceneControls").classList.toggle("hidden", value);
  $("modeLabel").textContent = value ? "Counterfactual research" : "Full-script simulation";
  $("intro").textContent = value ? "Ask a “what if” about history, science or fiction. Follow the consequences and inspect the sources behind each turn." : "Savant reads every scene of Romeo and Juliet together, then traces the consequences of your change.";
  $("hint").textContent = value ? "Savant plans the research. Topic titles go to English Wikipedia. Avoid private details." : "All 24 scenes in one Savant request.";
  $("deviation").value = "";
  $("deviation").placeholder = (value ? QUESTIONS : PRESETS)[0];
  $("result").classList.add("hidden");
  $("exampleBtn").textContent = value ? "▶ Explore saved WWII simulation" : "▶ See a finished example";
  hideError();
  renderPresets();
}

async function init() {
  const query = new URLSearchParams(location.search);
  setMode(query.get("demo") !== "1" && query.get("mode") !== "script");
  $("researchMode").addEventListener("click", () => setMode(true));
  $("scriptMode").addEventListener("click", () => setMode(false));
  try {
    const res = await fetch("/api/story");
    const story = await res.json();
    $("statScenes").textContent = story.scene_count;
    $("statWords").textContent = story.words.toLocaleString();
    SCENES = new Map(story.scenes.map((s) => [s.id, s]));
    const sel = $("splitScene");
    for (const s of story.scenes) {
      const opt = document.createElement("option");
      opt.value = s.id;
      opt.textContent = `${s.label}  (${s.id})`;
      sel.appendChild(opt);
    }
  } catch (err) {
    showError("Could not load the script. Is the server running? " + err);
  }
  $("runBtn").addEventListener("click", run);
  $("exampleBtn").addEventListener("click", loadExample);
  $("deviation").addEventListener("keydown", (e) => { if (e.key === "Enter") run(); });
  $("modalClose").addEventListener("click", closeModal);
  $("sceneModal").addEventListener("click", (e) => { if (e.target.id === "sceneModal") closeModal(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });
  if (query.get("demo")) loadExample();
}

function renderPresets() {
  const wrap = $("presets");
  wrap.replaceChildren();
  for (const text of (research ? QUESTIONS : PRESETS)) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "preset";
    b.textContent = "“" + text.replace(/^What if /, "What if ") + "”";
    b.addEventListener("click", () => { $("deviation").value = text; $("deviation").focus(); });
    wrap.appendChild(b);
  }
}

async function loadExample() {
  hideError();
  const mode = research;
  try {
    const res = await fetch(mode ? "/api/demo?mode=research" : "/api/demo");
    if (!res.ok) throw new Error("The saved example is unavailable.");
    const data = await res.json();
    if (mode !== research || $("runBtn").disabled) return;
    $("deviation").value = data._request?.deviation || "";
    $("splitScene").value = data._request?.split_scene || "";
    renderResult(data);
  } catch (err) {
    showError(err.message || String(err));
  }
}

async function run() {
  if ($("runBtn").disabled) return;
  const deviation = $("deviation").value.trim();
  if (deviation.length < 8) { showError("Describe your deviation first — e.g. “What if the letter arrived in time?”"); return; }
  hideError();
  $("result").classList.add("hidden");
  $("loading").classList.remove("hidden");
  $("runBtn").disabled = true;
  $("exampleBtn").disabled = true;
  $("researchMode").disabled = $("scriptMode").disabled = true;
  $("loadingTitle").textContent = research ? "Starting research…" : "Savant is reading the whole script…";
  $("stages").classList.toggle("hidden", research);
  if (!research) startStages();
  $("runBtn").querySelector(".btn-label").textContent = "Simulating…";
  try {
    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ deviation, mode: research ? "research" : "script", split_scene: research ? null : $("splitScene").value || null }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || ("HTTP " + res.status));
    const deadline = Date.now() + (research ? 930000 : 630000);
    while (Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 3000));
      const poll = await fetch(`/api/simulate/${encodeURIComponent(data.job_id)}`, {
        cache: "no-store", signal: AbortSignal.timeout(15000),
      });
      const result = await poll.json();
      if (poll.status === 202) {
        if (research && result.stage) $("loadingTitle").textContent = result.stage;
        continue;
      }
      if (!poll.ok) throw new Error(result.detail || "Simulation unavailable.");
      renderResult(result);
      return;
    }
    throw new Error("Simulation timed out.");
  } catch (err) {
    showError("Simulation failed: " + (err.message || err));
  } finally {
    stopStages();
    $("loading").classList.add("hidden");
    $("runBtn").disabled = false;
    $("exampleBtn").disabled = false;
    $("researchMode").disabled = $("scriptMode").disabled = false;
    $("runBtn").querySelector(".btn-label").textContent = "Rewrite history";
  }
}

function startStages() {
  const items = [...document.querySelectorAll("#stages li")];
  items.forEach((li) => { li.classList.remove("active", "done"); });
  let i = 0;
  const tick = () => {
    items.forEach((li, k) => { li.classList.toggle("done", k < i); li.classList.toggle("active", k === i); });
    i = Math.min(i + 1, items.length - 1);
  };
  tick();
  loadingTimer = setInterval(tick, 1400);
}
function stopStages() { clearInterval(loadingTimer); document.querySelectorAll("#stages li").forEach((li) => li.classList.add("done")); }

function showError(msg) { const el = $("error"); el.textContent = msg; el.classList.remove("hidden"); }
function hideError() { $("error").classList.add("hidden"); }

function sceneChip(id) {
  if (sources) {
    const source = sources[id];
    if (!source || !/^https:\/\/en\.wikipedia\.org\/wiki\//.test(source.url)) return `<span>${esc(id)} · unverified</span>`;
    return `<a class="source-link" href="${esc(source.url)}" target="_blank" rel="noopener noreferrer" title="Wikipedia · ${esc(source.title)}"><span class="ref-id">[${esc(id.slice(1))}]</span> ${esc(source.title)}<span aria-hidden="true"> ↗</span></a>`;
  }
  const meta = SCENES.get(id);
  if (!meta) return `<span>${esc(id)} · unverified</span>`;
  const label = meta ? meta.label : id;
  return `<button type="button" class="scene-chip" data-scene="${esc(id)}" title="${esc(label)}">${esc(id)} · ${esc(label)}</button>`;
}

function renderResult(d) {
  sources = d._sources || null;
  $("reading").classList.toggle("hidden", !sources);
  $("reading").open = false;
  if (sources) {
    $("readingLabel").textContent = `Explore all ${Object.keys(sources).length} research sources`;
    $("sourceList").innerHTML = Object.keys(sources).map(sceneChip).join("");
  }
  $("evidenceHint").textContent = sources ? "Open a source to check the baseline facts." : "Click any scene reference to read the original script.";
  const split = d.split || {};
  $("resultTitle").textContent = d.title || "An alternate timeline";
  $("resultHook").textContent = d.hook || "";
  const question = d._request?.deviation || "";
  $("resultEyebrow").textContent = question && question !== d.title ? question : "Alternate timeline";

  const meta = [];
  const m = d._meta || {};
  meta.push(sources ? `${Object.keys(sources).length} Wikipedia articles · ${m.source_words.toLocaleString()} words` : "Full script · 24 scenes");
  if (m.prompt_tokens) meta.push(m.prompt_tokens.toLocaleString() + " input tokens");
  if (m.elapsed_s) meta.push(`${Math.round(m.elapsed_s)}s analysis`);
  const invalid = d._validation?.invalid_citations || [];
  if (invalid.length) meta.push(`${invalid.length} unverified citation(s)`);
  $("resultMeta").innerHTML = meta.map((x) => `<span>${esc(x)}</span>`).join("");

  $("splitOriginal").textContent = split.original || "";
  $("splitAlternate").textContent = split.alternate || "";
  $("splitWhy").textContent = split.why_this_moment || "";
  const smeta = SCENES.get(split.scene_id);
  if (sources) $("splitSceneLabel").innerHTML = sceneChip(split.scene_id);
  else $("splitSceneLabel").textContent = smeta ? smeta.label + " · " + split.scene_id : split.scene_id || "";

  const anchors = d.unchanged_anchors || [];
  $("anchorsWrap").classList.toggle("hidden", anchors.length === 0);
  $("anchors").innerHTML = anchors.map((a) => `
    <div class="anchor">
      <p>${esc(a.event)}</p>
      <p class="why">${esc(a.reason)}</p>
      <div>${sceneChip(a.scene_id)}</div>
    </div>`).join("");

  const ripples = d.ripples || [];
  $("timeline").innerHTML = ripples.map((r, index) => {
    const topic = sources?.[r.scene_id]?.title || SCENES.get(r.scene_id)?.label || r.scene_id;
    const chain = (r.causal_chain || []).map((c) => `<li>${esc(c)}</li>`).join("");
    const ev = [...new Set([r.scene_id, ...(r.evidence_scene_ids || [])])].map(sceneChip).join("");
    return `
    <article class="ripple-card" data-status="${esc(r.status)}">
      <div class="ripple-head">
        <span class="step">${String(index + 1).padStart(2, "0")}</span>
        <h4>${esc(topic)}</h4>
        <span class="conf ${esc(r.confidence)}">${esc(r.confidence)} confidence</span>
      </div>
      <div class="compare">
        <div class="orig"><span class="mini-label">${sources ? "BASELINE" : "ORIGINAL"}</span><p>${esc(r.original_event)}</p></div>
        <div class="alt"><span class="mini-label alt">ALTERNATE</span><p>${esc(r.alternate_event)}</p></div>
      </div>
      ${chain ? `<details class="reasoning"><summary>Why this changes</summary><ol class="chain">${chain}</ol></details>` : ""}
      ${ev ? `<div class="evidence"><span>${sources ? "Sources" : "Scenes"}</span>${ev}</div>` : ""}
    </article>`;
  }).join("");

  $("clues").innerHTML = (d.overlooked_clues || []).map((c) => `
    <div class="clue">
      <div class="q">${esc(c.clue)}</div>
      <p>${esc(c.why_it_matters)}</p>
      ${sceneChip(c.scene_id)}
    </div>`).join("");
  $("ending").textContent = d.alternate_ending || "";

  const resultEl = $("result");
  resultEl.classList.remove("hidden");
  resultEl.querySelectorAll(".scene-chip").forEach((btn) => btn.addEventListener("click", () => openScene(btn.dataset.scene)));
  resultEl.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function openScene(id) {
  try {
    const res = await fetch("/api/scenes/" + encodeURIComponent(id));
    if (!res.ok) throw new Error("Scene not found");
    const sc = await res.json();
    $("modalLabel").textContent = `${sc.label} · ${sc.id}`;
    $("modalText").textContent = sc.text;
    $("sceneModal").classList.remove("hidden");
  } catch (err) {
    showError(err.message || String(err));
  }
}
function closeModal() { $("sceneModal").classList.add("hidden"); }

init();
