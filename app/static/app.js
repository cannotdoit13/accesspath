const result = document.querySelector("#route-result");
const edgesBox = document.querySelector("#edges");

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[c]);
}

document.querySelector("#route-form").addEventListener("submit", async event => {
  event.preventDefault();
  result.innerHTML = '<div class="result">Calculating…</div>';
  const response = await fetch("/api/routes", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({query: document.querySelector("#query").value})
  });
  const body = await response.json();
  if (!response.ok) {
    result.innerHTML = `<div class="result error"><strong>Could not route:</strong> ${escapeHtml(body.detail)}</div>`;
    return;
  }
  const steps = body.edges.map(edge =>
    `<li>${escapeHtml(edge.name)} — ${edge.distance_m}m (${escapeHtml(edge.type)})</li>`
  ).join("");
  const constraints = JSON.stringify(body.parsed_intent.hard_constraints);
  result.innerHTML = `<div class="result">
    <strong>${body.verified ? "✓ Independently verified" : "Verification failed"}</strong>
    <p>${body.total_distance_m}m · graph version ${body.graph_version} · route #${body.route_id}</p>
    <p class="muted">Parsed hard constraints: ${escapeHtml(constraints)}</p>
    <ol>${steps}</ol>
    <details><summary>Evidence and limitations</summary>
      <ul>${body.explanation.map(x => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
      <ul>${body.limitations.map(x => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
    </details>
  </div>`;
});

async function loadEdges() {
  const response = await fetch("/api/admin/edges");
  const edges = await response.json();
  edgesBox.innerHTML = edges.map(edge => `<div class="edge">
    <div><strong>${escapeHtml(edge.name)}</strong><br>
      <span class="${edge.is_open ? "open" : "closed"}">${edge.is_open ? "Open" : "Closed"}</span>
      <span class="muted"> · ${escapeHtml(edge.type)} · ${edge.width_m}m · v${edge.version}</span>
    </div>
    <button data-id="${edge.id}" data-open="${edge.is_open}">${edge.is_open ? "Close" : "Reopen"}</button>
  </div>`).join("");
  edgesBox.querySelectorAll("button").forEach(button => button.addEventListener("click", async () => {
    const currentlyOpen = button.dataset.open === "true";
    const reason = prompt(`Reason to ${currentlyOpen ? "close" : "reopen"} this edge:`);
    if (!reason) return;
    await fetch(`/api/admin/edges/${button.dataset.id}`, {
      method: "PATCH",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({is_open: !currentlyOpen, reason, actor: "local-admin-ui"})
    });
    loadEdges();
  }));
}

document.querySelector("#refresh").addEventListener("click", loadEdges);
loadEdges();
