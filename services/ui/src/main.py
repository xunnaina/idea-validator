"""M1 Web UI: serves interactive frontend with runtime API_BASE_URL injection."""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse

app = FastAPI(title="ui", version="1.0.0")


def get_api_base_url() -> str:
    return os.getenv("API_BASE_URL", "http://localhost:8001")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.get("/config.js", response_class=PlainTextResponse)
def runtime_config() -> str:
    return f'window.APP_CONFIG = {{ API_BASE_URL: "{get_api_base_url()}" }};'


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Idea Generator with Go / No-Go</title>
  <script src="/config.js"></script>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #0b1120; color: #e2e8f0; }
    header { background: #111827; padding: 1rem 2rem; border-bottom: 1px solid #1f2937; display: flex; justify-content: space-between; align-items: center; }
    main { max-width: 1100px; margin: 1.5rem auto; padding: 0 1rem; display: grid; grid-template-columns: 320px 1fr; gap: 1.5rem; }
    .panel { background: #111827; border: 1px solid #1f2937; border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1rem; }
    label { display: block; font-size: 0.85rem; color: #94a3b8; margin-top: 0.6rem; }
    input, select, textarea { width: 100%; box-sizing: border-box; padding: 0.5rem; margin-top: 0.25rem; border-radius: 6px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; }
    button { margin-top: 0.8rem; padding: 0.55rem 1rem; border: none; border-radius: 6px; background: #2563eb; color: #fff; cursor: pointer; font-weight: 600; }
    button.secondary { background: #334155; }
    .badge { display: inline-block; padding: 0.25rem 0.6rem; border-radius: 999px; font-weight: 700; font-size: 0.85rem; }
    .GO { background: #14532d; color: #86efac; }
    .PIVOT { background: #78350f; color: #fcd34d; }
    .NO-GO { background: #7f1d1d; color: #fca5a5; }
    .INSUFFICIENT_EVIDENCE { background: #334155; color: #cbd5e1; }
    .log { font-family: monospace; font-size: 0.8rem; background: #020617; padding: 0.75rem; border-radius: 6px; max-height: 180px; overflow-y: auto; }
  </style>
</head>
<body>
<header>
  <div><strong>Idea Generator &amp; Validator</strong> <span style="color:#64748b">CS4032</span></div>
  <div id="apiStatus" style="font-size:0.85rem;color:#94a3b8"></div>
</header>
<main>
  <aside>
    <div class="panel">
      <h3>Student Profile</h3>
      <label>User ID <input id="userId" value="u_demo" /></label>
      <label>Skills <input id="skills" value="python, react" /></label>
      <label>Hours / Week <input id="hours" type="number" value="15" /></label>
      <label>Weeks Available <input id="weeks" type="number" value="12" /></label>
      <label>Team Size <input id="team" type="number" value="2" /></label>
      <label>Goal
        <select id="goal">
          <option value="portfolio">Portfolio</option>
          <option value="startup">Startup</option>
          <option value="course_project">Course Project</option>
        </select>
      </label>
      <button onclick="saveProfile()">Save Profile</button>
    </div>
  </aside>
  <section>
    <div class="panel">
      <h3>Discover or Validate</h3>
      <label>Niche (for Discover) <input id="niche" value="devtools" /></label>
      <button onclick="runDiscover()">Discover Ideas</button>
      <hr style="border-color:#1f2937;margin:1rem 0" />
      <label>Idea Title <input id="ideaTitle" placeholder="e.g., Automated Lab Grader" /></label>
      <label>Idea Summary <textarea id="ideaSummary" rows="2" placeholder="Target users and problem solved"></textarea></label>
      <label><input type="checkbox" id="deepSearch" style="width:auto" /> Request Deep Search (may require budget approval)</label>
      <button onclick="runValidate()">Validate Idea</button>
    </div>
    <div class="panel" id="promptPanel" style="display:none">
      <h3>Action Required</h3>
      <p id="promptText"></p>
      <div id="answerBox" style="display:none">
        <input id="answerInput" placeholder="Enter clarification..." />
        <button onclick="submitAnswer()">Submit Answer</button>
      </div>
      <div id="approveBox" style="display:none">
        <button onclick="submitApprove(true)">Approve Deep Search</button>
        <button class="secondary" onclick="submitApprove(false)">Decline</button>
      </div>
    </div>
    <div class="panel">
      <h3>Live Agent Progress</h3>
      <div id="liveLog" class="log">Waiting for run...</div>
    </div>
    <div class="panel" id="verdictPanel" style="display:none">
      <h3>Verdict Card</h3>
      <div id="verdictContent"></div>
      <button class="secondary" onclick="challengeClaim()">Challenge Claim</button>
      <button onclick="applyWhatIf()">Apply Best What-If (v2)</button>
    </div>
  </section>
</main>
<script>
const API = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "http://localhost:8001";
document.getElementById("apiStatus").innerText = "API: " + API;
let currentRunId = null;

function getProfilePayload() {
  return {
    skills: document.getElementById("skills").value.split(",").map(s => s.trim()).filter(Boolean),
    hours_per_week: Number(document.getElementById("hours").value),
    weeks_available: Number(document.getElementById("weeks").value),
    team_size: Number(document.getElementById("team").value),
    goal: document.getElementById("goal").value
  };
}

async function saveProfile() {
  const uid = document.getElementById("userId").value;
  await fetch(API + "/profile/" + uid, { method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(getProfilePayload()) });
  alert("Profile saved");
}

async function runDiscover() {
  const res = await fetch(API + "/discover", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({ user_id: document.getElementById("userId").value, niche: document.getElementById("niche").value, profile: getProfilePayload() })
  });
  const data = await res.json();
  currentRunId = data.run_id;
  document.getElementById("liveLog").innerText = JSON.stringify(data.result, null, 2);
}

async function runValidate() {
  const res = await fetch(API + "/validate", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      user_id: document.getElementById("userId").value,
      idea_title: document.getElementById("ideaTitle").value,
      idea_summary: document.getElementById("ideaSummary").value,
      profile: getProfilePayload(),
      deep_search: document.getElementById("deepSearch").checked
    })
  });
  handleRunResponse(await res.json());
}

function handleRunResponse(data) {
  currentRunId = data.run_id;
  const pp = document.getElementById("promptPanel");
  pp.style.display = "none";
  if (data.status === "WAITING_ANSWER") {
    pp.style.display = "block";
    document.getElementById("promptText").innerText = data.prompt;
    document.getElementById("answerBox").style.display = "block";
    document.getElementById("approveBox").style.display = "none";
  } else if (data.status === "WAITING_APPROVAL") {
    pp.style.display = "block";
    document.getElementById("promptText").innerText = data.prompt;
    document.getElementById("approveBox").style.display = "block";
    document.getElementById("answerBox").style.display = "none";
  } else if (data.result) {
    renderVerdict(data.result);
    loadEvents(currentRunId);
  }
}

async function submitAnswer() {
  const res = await fetch(API + "/runs/" + currentRunId + "/answer", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({ answer: document.getElementById("answerInput").value })
  });
  handleRunResponse(await res.json());
}

async function submitApprove(ok) {
  const res = await fetch(API + "/runs/" + currentRunId + "/approve", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({ approved: ok })
  });
  handleRunResponse(await res.json());
}

async function loadEvents(runId) {
  const res = await fetch(API + "/runs/" + runId);
  const run = await res.json();
  document.getElementById("liveLog").innerText = (run.events || []).map(e => `[${e.agent}] ${e.tool} ($${e.cost_usd})`).join("\\n");
}

function renderVerdict(v) {
  document.getElementById("verdictPanel").style.display = "block";
  document.getElementById("verdictContent").innerHTML = `
    <p><span class="badge ${v.verdict}">${v.verdict}</span> (${v.stability || "STABLE"}) — Score: <strong>${v.score ?? "N/A"}</strong> | Confidence: ${v.confidence}</p>
    <p>${v.reason}</p>
    <pre style="font-size:0.8rem;overflow:auto">${JSON.stringify({ gates: v.gates, sensitivity: v.sensitivity, what_would_make_go: v.what_would_make_go }, null, 2)}</pre>
  `;
}

async function challengeClaim() {
  if (!currentRunId) return;
  const res = await fetch(API + "/ideas/" + currentRunId + "/challenge", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({ claim: "Strong demand and low competition" })
  });
  const data = await res.json();
  renderVerdict(data.result);
}

async function applyWhatIf() {
  if (!currentRunId) return;
  const res = await fetch(API + "/ideas/" + currentRunId + "/whatif", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({ overrides: { competition: 3.5 } })
  });
  const data = await res.json();
  renderVerdict(data.result);
}
</script>
</body>
</html>"""
