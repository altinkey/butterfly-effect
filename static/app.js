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

async function init() {
  renderPresets();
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
  if (new URLSearchParams(location.search).get("demo") === "1") loadExample();
}

function renderPresets() {
  const wrap = $("presets");
  for (const text of PRESETS) {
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
  try {
    const res = await fetch("/api/demo");
    if (!res.ok) throw new Error("The saved example is unavailable.");
    const data = await res.json();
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
  startStages();
  $("runBtn").querySelector(".btn-label").textContent = "Simulating…";
  try {
    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ deviation, split_scene: $("splitScene").value || null }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || ("HTTP " + res.status));
    const deadline = Date.now() + 630000;
    while (Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 3000));
      const poll = await fetch(`/api/simulate/${encodeURIComponent(data.job_id)}`, {
        cache: "no-store", signal: AbortSignal.timeout(15000),
      });
      if (poll.status === 202) continue;
      const result = await poll.json();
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
  const meta = SCENES.get(id);
  if (!meta) return `<span>${esc(id)} · unverified</span>`;
  const label = meta ? meta.label : id;
  return `<button type="button" class="scene-chip" data-scene="${esc(id)}" title="${esc(label)}">${esc(id)} · ${esc(label)}</button>`;
}

function renderResult(d) {
  const split = d.split || {};
  $("resultTitle").textContent = d.title || "An alternate timeline";
  $("resultHook").textContent = d.hook || "";
  $("resultEyebrow").textContent = "ALTERNATE TIMELINE · " + (d._request?.deviation || "");

  const meta = [];
  const m = d._meta || {};
  if (m.model) meta.push("model: " + m.model);
  if (m.elapsed_s) meta.push(m.elapsed_s + "s");
  if (m.prompt_tokens) meta.push(m.prompt_tokens.toLocaleString() + " prompt tokens");
  if (m.completion_tokens) meta.push(m.completion_tokens.toLocaleString() + " output tokens");
  meta.push("1 request · full script");
  const invalid = d._validation?.invalid_citations || [];
  meta.push(invalid.length ? `${invalid.length} unverified citation(s)` : "all citations verified");
  $("resultMeta").innerHTML = meta.map((x) => `<span>${esc(x)}</span>`).join("");

  $("splitOriginal").textContent = split.original || "";
  $("splitAlternate").textContent = split.alternate || "";
  $("splitWhy").textContent = split.why_this_moment || "";
  const smeta = SCENES.get(split.scene_id);
  $("splitSceneLabel").textContent = smeta ? smeta.label + " · " + split.scene_id : split.scene_id || "";

  const anchors = d.unchanged_anchors || [];
  $("anchorsWrap").classList.toggle("hidden", anchors.length === 0);
  $("anchors").innerHTML = anchors.map((a) => `
    <div class="anchor">
      <div>${sceneChip(a.scene_id)}</div>
      <p>${esc(a.event)}</p>
      <p class="why">${esc(a.reason)}</p>
    </div>`).join("");

  const ripples = d.ripples || [];
  $("timeline").innerHTML = ripples.map((r) => {
    const meta = SCENES.get(r.scene_id)?.label || r.scene_id;
    const chain = (r.causal_chain || []).map((c) => `<li>${esc(c)}</li>`).join("");
    const ev = (r.evidence_scene_ids || []).map(sceneChip).join("");
    return `
    <article class="ripple-card" data-status="${esc(r.status)}">
      <div class="ripple-head">
        ${sceneChip(r.scene_id)}
        <span class="status ${esc(r.status)}">${esc(r.status.replace("_", " "))}</span>
        <span class="conf ${esc(r.confidence)}">confidence: ${esc(r.confidence)}</span>
      </div>
      <div class="compare">
        <div class="orig"><span class="mini-label">ORIGINAL · ${esc(meta)}</span><p>${esc(r.original_event)}</p></div>
        <div class="alt"><span class="mini-label alt">ALTERNATE</span><p>${esc(r.alternate_event)}</p></div>
      </div>
      ${chain ? `<ul class="chain">${chain}</ul>` : ""}
      ${ev ? `<div class="evidence"><span>Evidence in script:</span>${ev}</div>` : ""}
    </article>`;
  }).join("");

  $("clues").innerHTML = (d.overlooked_clues || []).map((c) => `
    <div class="clue">
      ${sceneChip(c.scene_id)}
      <div class="q">${esc(c.clue)}</div>
      <p>${esc(c.why_it_matters)}</p>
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
