const API = "/harness-api/v1/loops";
const state = { selectedRun: null, pollTimer: null, catalog: null };

const $ = (id) => document.getElementById(id);

function setStatus(text) {
  $("statusLine").textContent = text;
}

async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${response.status}: ${detail}`);
  }
  return response.json();
}

function shortGoal(goal) {
  if (!goal) return "sin objetivo";
  return goal.length > 72 ? `${goal.slice(0, 72)}...` : goal;
}

async function loadCatalog() {
  try {
    const catalog = await api("/catalog");
    state.catalog = catalog;
    renderCatalog(catalog);
    populateControls(catalog);
    setStatus("Catálogo ECC cargado.");
  } catch (error) {
    setStatus(`Catálogo no disponible: ${error.message}`);
    populateControls({ agents: [{ id: "auto", label: "auto", category: "Auto" }], workflows: [], components: [], templates: [], artifact_types: [], counts: {} });
  }
}

function populateControls(catalog) {
  populateAgentSelect(catalog.agents || []);
  populateSelect($("workflow"), [{ id: "", title: "Sin workflow" }, ...(catalog.workflows || [])], "title");
  populateSelect($("component"), [{ id: "", title: "Sin componente" }, ...(catalog.components || [])], "title");
  populateSelect($("template"), [{ id: "", title: "Sin plantilla" }, ...(catalog.templates || [])], "title");
}

function populateAgentSelect(agents) {
  const select = $("agent");
  select.innerHTML = `<option value="auto">auto · resolver por ECC</option>`;
  const groups = groupBy(agents, "category");
  for (const [category, items] of Object.entries(groups)) {
    const group = document.createElement("optgroup");
    group.label = category;
    for (const agent of items) {
      const option = document.createElement("option");
      option.value = agent.id;
      option.textContent = `${agent.label || agent.id} · ${agent.id}`;
      group.appendChild(option);
    }
    select.appendChild(group);
  }
}

function populateSelect(select, items, labelKey) {
  select.innerHTML = "";
  for (const item of items) {
    const option = document.createElement("option");
    option.value = item.id;
    option.textContent = item[labelKey] || item.id;
    select.appendChild(option);
  }
}

function renderCatalog(catalog) {
  const counts = catalog.counts || {};
  $("catalogBadge").textContent = `${counts.agents || 0} agentes`;
  $("catalogSummary").innerHTML = [
    ["Agentes", counts.agents],
    ["Workflows", counts.workflows],
    ["Componentes", counts.components],
    ["Plantillas", counts.templates],
    ["Artefactos", counts.artifact_types],
    ["Herramientas", counts.tools],
  ].map(([label, value]) => `
    <div class="metric"><strong>${escapeHtml(String(value ?? 0))}</strong><span>${escapeHtml(label)}</span></div>
  `).join("");

  const agentCards = (catalog.agents || []).map((agent) => ({
    title: `${agent.label || agent.id} · ${agent.id}`,
    text: agent.summary || "",
    chips: [agent.category, ...(agent.best_for || []).slice(0, 3)],
  }));
  const artifactCards = (catalog.artifact_types || []).map((artifact) => ({
    title: artifact.title,
    text: artifact.summary,
    chips: [artifact.id, artifact.path],
  }));
  $("catalogGrid").innerHTML = [...agentCards, ...artifactCards].map(renderCatalogCard).join("");
}

function renderCatalogCard(card) {
  return `
    <article class="catalog-card">
      <strong>${escapeHtml(card.title)}</strong>
      <p>${escapeHtml(card.text || "")}</p>
      <div class="chip-row">
        ${(card.chips || []).filter(Boolean).map((chip) => `<span class="chip">${escapeHtml(String(chip))}</span>`).join("")}
      </div>
    </article>
  `;
}

function applyTemplate() {
  const catalog = state.catalog;
  if (!catalog) return;
  const template = (catalog.templates || []).find((item) => item.id === $("template").value);
  if (!template) return;
  $("goal").value = template.goal || $("goal").value;
  $("agent").value = template.agent || "auto";
  $("workflow").value = template.workflow_id || "";
  $("component").value = template.component_id || "";
  setStatus(`Plantilla cargada: ${template.title}`);
}

function groupBy(items, key) {
  return items.reduce((groups, item) => {
    const group = item[key] || "Otros";
    groups[group] ||= [];
    groups[group].push(item);
    return groups;
  }, {});
}

function renderRuns(data) {
  const runs = data.runs || [];
  const jobs = (data.jobs || []).filter((job) => job.status !== "finished");
  const list = $("runsList");
  list.innerHTML = "";

  for (const job of jobs) {
    list.appendChild(renderRunItem({
      id: job.run_id || job.job_id,
      goal: job.goal,
      meta: `${job.status} · ${job.resolved_agent || job.agent} · job ${job.job_id}`,
      isJob: true,
    }));
  }

  for (const run of runs) {
    list.appendChild(renderRunItem({
      id: run.run_id,
      goal: run.goal,
      meta: `${run.status} · ${run.resolved_agent || run.agent || "auto"} · ${run.run_id}`,
      isJob: false,
    }));
  }

  if (!runs.length && !jobs.length) {
    list.innerHTML = `<p class="status">Todavia no hay corridas.</p>`;
  }
}

function renderRunItem(run) {
  const item = document.createElement("div");
  item.className = "run-row";
  const button = document.createElement("button");
  button.className = "run-item";
  button.innerHTML = `<strong>${escapeHtml(shortGoal(run.goal))}</strong><span>${escapeHtml(run.meta)}</span>`;
  button.onclick = () => run.isJob ? setStatus(run.meta) : loadRun(run.id);

  const remove = document.createElement("button");
  remove.className = "icon-btn danger-btn";
  remove.type = "button";
  remove.title = "Borrar corrida";
  remove.setAttribute("aria-label", "Borrar corrida");
  remove.textContent = "×";
  remove.onclick = (event) => {
    event.stopPropagation();
    deleteRun(run.id, run.goal);
  };

  item.appendChild(button);
  item.appendChild(remove);
  return item;
}

function renderRun(data) {
  const summary = data.summary || {};
  const events = data.events || [];
  state.selectedRun = summary.run_id;
  $("runBadge").textContent = summary.run_id || "corrida";
  const timeline = $("timeline");
  timeline.innerHTML = "";

  for (const event of events) {
    const card = document.createElement("article");
    card.className = "event";
    card.innerHTML = `
      <div class="event-head">
        <span>${eventTitle(event)}</span>
        <span>${event.ts || ""}</span>
      </div>
      ${renderEvidence(event)}
    `;
    timeline.appendChild(card);
  }
}

function eventTitle(event) {
  const label = event.event || "event";
  const agent = event.agent ? ` · ${event.agent}` : "";
  const step = event.iteration != null ? ` · paso ${event.iteration}` : "";
  return `${label}${agent}${step}`;
}

function renderEvidence(event) {
  const payload = event.payload || {};
  const sections = [];

  if (event.goal) {
    sections.push(renderBlock("Objetivo", event.goal));
  }

  if (event.event === "start") {
    sections.push(renderFacts([
      ["Estado", "Iniciado"],
      ["Agente", event.agent || "auto"],
      ["Pasos", payload.max_steps],
      ["Simulación", payload.dry_run ? "sí" : "no"],
    ]));
  }

  if (payload.response) {
    sections.push(renderBlock("Respuesta", cleanAgentText(payload.response)));
  }

  if (payload.latest_task) {
    sections.push(renderTask(payload.latest_task));
  }

  if (payload.success != null || payload.error) {
    sections.push(renderFacts([
      ["Resultado", payload.success ? "Completado" : "Falló"],
      ["Error", payload.error],
    ]));
  }

  if (payload.metadata && Object.keys(payload.metadata).length) {
    sections.push(renderMetadata(payload.metadata));
  }

  if (!sections.length) {
    sections.push(renderBlock("Evento", JSON.stringify(payload || event, null, 2)));
  }

  return `
    <div class="evidence-markdown">${sections.join("")}</div>
    <details class="raw-json">
      <summary>JSON técnico <button class="copy-btn" type="button" data-copy="${escapeAttr(JSON.stringify(event, null, 2))}" title="Copiar JSON">⧉</button></summary>
      <pre>${escapeHtml(JSON.stringify(event, null, 2))}</pre>
    </details>
  `;
}

function renderTask(task) {
  if (!task || !Object.keys(task).length) return "";
  const blocks = [
    renderFacts([
      ["Tarea", task.status],
      ["Agente", task.agent],
      ["ID", task.id],
    ]),
  ];

  const metadata = task.metadata || {};
  const events = metadata.events || [];
  if (events.length) {
    blocks.push("<h4>Evidencia del agente</h4>");
    for (const item of events) {
      blocks.push(renderAgentEvent(item));
    }
  }

  if (metadata.usage) {
    blocks.push(renderFacts([
      ["Tokens prompt", metadata.usage.prompt_tokens],
      ["Tokens respuesta", metadata.usage.completion_tokens],
      ["Tokens total", metadata.usage.total_tokens],
      ["Trayectoria", metadata.trajectory_path],
    ]));
  }

  return blocks.join("");
}

function renderAgentEvent(item) {
  const decision = item.decision || {};
  const lines = [];
  if (decision.action) lines.push(`- **Acción:** ${decision.action}`);
  if (decision.route) lines.push(`- **Ruta:** ${decision.route}`);
  if (decision.reason) lines.push(`- **Razón:** ${decision.reason}`);
  if (decision.tool) lines.push(`- **Herramienta:** ${decision.tool}`);
  if (decision.confidence != null) lines.push(`- **Confianza:** ${Math.round(Number(decision.confidence) * 100)}%`);
  if (item.raw) lines.push(`- **Salida:** ${cleanAgentText(item.raw)}`);
  return `
    <section class="agent-event">
      <h5>${escapeHtml(String(item.step || "paso"))}</h5>
      ${markdownToHtml(lines.join("\n") || JSON.stringify(item, null, 2))}
    </section>
  `;
}

function renderMetadata(metadata) {
  const items = [
    ["Título", metadata.title],
    ["Creado", metadata.created_at],
    ["Actualizado", metadata.updated_at],
    ["Contexto", metadata.context_window],
  ];
  if (metadata.dry_run) items.unshift(["Modo", "Simulación"]);
  return renderFacts(items);
}

function renderFacts(items) {
  const visible = items.filter(([, value]) => value !== undefined && value !== null && value !== "");
  if (!visible.length) return "";
  return `
    <dl class="facts">
      ${visible.map(([label, value]) => `
        <div>
          <dt>${escapeHtml(label)}</dt>
          <dd>${escapeHtml(String(value))}</dd>
        </div>
      `).join("")}
    </dl>
  `;
}

function renderBlock(title, content) {
  if (!content) return "";
  const plain = String(content || "");
  return `
    <section class="evidence-block">
      <div class="block-head">
        <h4>${escapeHtml(title)}</h4>
        <button class="copy-btn" type="button" data-copy="${escapeAttr(plain)}" title="Copiar evidencia">⧉</button>
      </div>
      ${markdownToHtml(content)}
    </section>
  `;
}

function cleanAgentText(value) {
  let text = String(value || "").trim();
  try {
    const parsed = JSON.parse(text);
    if (parsed && typeof parsed === "object") {
      text = objectToMarkdown(parsed);
    }
  } catch (error) {
    const finalMatch = text.match(/"final"\s*:\s*"([\s\S]*)$/);
    if (finalMatch) {
      text = finalMatch[1];
    }
    text = text
      .replace(/^{"thought":"[^"]*","action":"respond","final":"/, "")
      .replace(/\\n/g, "\n")
      .replace(/\\"/g, "\"")
      .replace(/"}$/, "");
    if (looksLikeJsonish(text)) {
      text = jsonishToMarkdown(text);
    }
  }
  return text;
}

function looksLikeJsonish(text) {
  return /[{\[]\s*"?[A-Za-z0-9_ -]+"?\s*:/.test(text) || /","[A-Za-z0-9_ -]+"\s*:/.test(text);
}

function jsonishToMarkdown(text) {
  const normalized = text
    .replace(/\\n/g, "\n")
    .replace(/\\"/g, "\"")
    .replace(/^"+|"+$/g, "")
    .trim();
  const rows = [];

  const rootKey = normalized.match(/^\{\s*"([^"]+)"\s*:\s*\{/);
  if (rootKey) rows.push(`#### ${humanLabel(rootKey[1])}`);

  const scalarPattern = /"([^"]+)"\s*:\s*"([^"]*?)(?="\s*[,}\]])/g;
  for (const match of normalized.matchAll(scalarPattern)) {
    rows.push(`- **${humanLabel(match[1])}:** ${cleanMarkdownValue(match[2])}`);
  }

  for (const key of ["metrica_de_exito", "siguiente_accion", "evidencia"]) {
    const loose = normalized.match(new RegExp(`"${key}"\\s*:\\s*"([^"]+)`));
    if (loose) rows.push(`- **${humanLabel(key)}:** ${cleanMarkdownValue(loose[1])}`);
  }

  const arrayPattern = /"([^"]+)"\s*:\s*\[([\s\S]*?)(?=\]\s*[,}]|"\s*:\s*|$)/g;
  for (const match of normalized.matchAll(arrayPattern)) {
    const items = [...match[2].matchAll(/"([^"]+)"/g)].map((item) => item[1]);
    if (!items.length) continue;
    rows.push(`#### ${humanLabel(match[1])}`);
    for (const item of items) rows.push(`- ${cleanMarkdownValue(item)}`);
  }

  if (rows.length) return dedupeMarkdownRows(rows).join("\n");

  return normalized
    .replace(/[{}[\]]/g, "\n")
    .replace(/","/g, "\n")
    .replace(/"\s*:\s*"/g, ": ")
    .replace(/"\s*:\s*/g, ": ")
    .replace(/",/g, "\n")
    .replace(/"/g, "")
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [key, ...rest] = line.split(":");
      if (!rest.length) return `- ${line}`;
      return `- **${humanLabel(key)}:** ${rest.join(":").trim()}`;
    })
    .join("\n");
}

function cleanMarkdownValue(value) {
  return String(value || "")
    .replace(/\\+$/g, "")
    .replace(/\\n/g, " ")
    .trim();
}

function humanLabel(value) {
  const normalized = String(value || "").trim();
  const labels = {
    clarify_objective: "Objetivo clarificado",
    map_constraints: "Restricciones y plan",
    secuencia_de_trabajo: "Secuencia de trabajo",
    riesgos_y_mitigaciones: "Riesgos y mitigaciones",
    metrica_de_exito: "Métrica de éxito",
    siguiente_accion: "Siguiente acción",
  };
  if (labels[normalized]) return labels[normalized];
  return normalized
    .replaceAll("_", " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^./, (char) => char.toUpperCase());
}

function dedupeMarkdownRows(rows) {
  const seen = new Set();
  return rows.filter((row) => {
    if (seen.has(row)) return false;
    seen.add(row);
    return true;
  });
}

function objectToMarkdown(value, depth = 0) {
  if (Array.isArray(value)) {
    return value.map((item) => `- ${objectToMarkdown(item, depth + 1)}`).join("\n");
  }
  if (value && typeof value === "object") {
    return Object.entries(value).map(([key, item]) => {
      const label = key.replaceAll("_", " ");
      if (item && typeof item === "object") {
        return `${"#".repeat(Math.min(depth + 4, 6))} ${label}\n${objectToMarkdown(item, depth + 1)}`;
      }
      return `- **${label}:** ${item}`;
    }).join("\n\n");
  }
  return String(value ?? "");
}

function markdownToHtml(markdown) {
  const lines = String(markdown || "").split(/\n/);
  const html = [];
  let inList = false;
  let paragraph = [];

  const closeList = () => {
    if (inList) {
      html.push("</ul>");
      inList = false;
    }
  };

  const flushParagraph = () => {
    if (!paragraph.length) return;
    html.push(`<p>${inlineMarkdown(paragraph.join(" "))}</p>`);
    paragraph = [];
  };

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const text = line.trim();
    if (!text) {
      flushParagraph();
      closeList();
      continue;
    }

    if (isMarkdownTableStart(lines, index)) {
      flushParagraph();
      closeList();
      const table = collectMarkdownTable(lines, index);
      html.push(renderMarkdownTable(table.rows));
      index = table.nextIndex - 1;
      continue;
    }

    const heading = text.match(/^(#{1,6})\s+(.+)$/);
    if (heading) {
      flushParagraph();
      closeList();
      const level = Math.min(6, Math.max(4, heading[1].length + 2));
      html.push(`<h${level}>${inlineMarkdown(heading[2])}</h${level}>`);
      continue;
    }

    if (looksLikeStandaloneLabel(text)) {
      flushParagraph();
      closeList();
      html.push(`<h5>${inlineMarkdown(text.replace(/:$/, ""))}</h5>`);
      continue;
    }

    if (text.startsWith("- ")) {
      flushParagraph();
      if (!inList) {
        html.push("<ul>");
        inList = true;
      }
      html.push(`<li>${inlineMarkdown(text.slice(2))}</li>`);
      continue;
    }

    closeList();
    paragraph.push(text);
  }

  flushParagraph();
  closeList();
  return html.join("");
}

function looksLikeStandaloneLabel(text) {
  return /^[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ /_-]{2,45}:?$/.test(text) && !text.includes(".");
}

function isMarkdownTableStart(lines, index) {
  const current = (lines[index] || "").trim();
  const next = (lines[index + 1] || "").trim();
  return isPipeRow(current) && isTableDivider(next);
}

function isPipeRow(text) {
  return text.startsWith("|") && text.endsWith("|") && text.split("|").length >= 4;
}

function isTableDivider(text) {
  return isPipeRow(text) && /^(\|\s*:?-{3,}:?\s*)+\|$/.test(text);
}

function collectMarkdownTable(lines, startIndex) {
  const rows = [];
  let index = startIndex;
  while (index < lines.length) {
    const text = (lines[index] || "").trim();
    if (!isPipeRow(text)) break;
    if (!isTableDivider(text)) rows.push(parseTableRow(text));
    index += 1;
  }
  return { rows, nextIndex: index };
}

function parseTableRow(text) {
  return text
    .slice(1, -1)
    .split("|")
    .map((cell) => cell.trim());
}

function renderMarkdownTable(rows) {
  if (!rows.length) return "";
  const [headers, ...body] = rows;
  return `
    <div class="md-table-wrap">
      <table class="md-table">
        <thead>
          <tr>${headers.map((header) => `<th>${inlineMarkdown(header)}</th>`).join("")}</tr>
        </thead>
        <tbody>
          ${body.map((row) => `
            <tr>
              ${headers.map((_, index) => {
                const value = row[index] || "";
                const numeric = /^-?\d+(\.\d+)?%?$/.test(value);
                return `<td${numeric ? ' class="num"' : ""}>${inlineMarkdown(value)}</td>`;
              }).join("")}
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function inlineMarkdown(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function escapeAttr(value) {
  return escapeHtml(value).replaceAll('"', "&quot;");
}

async function copyToClipboard(text, button) {
  const value = String(text || "");
  if (!value) return;
  try {
    await navigator.clipboard.writeText(value);
  } catch (error) {
    const area = document.createElement("textarea");
    area.value = value;
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.focus();
    area.select();
    document.execCommand("copy");
    area.remove();
  }
  if (button) {
    const previous = button.textContent;
    button.textContent = "✓";
    setTimeout(() => { button.textContent = previous; }, 1200);
  }
  setStatus("Evidencia copiada.");
}

async function refresh() {
  try {
    const data = await api("/runs");
    renderRuns(data);
    if (state.selectedRun) {
      await loadRun(state.selectedRun, false);
    }
  } catch (error) {
    setStatus(`Error: ${error.message}`);
  }
}

async function loadRun(runId, announce = true) {
  const data = await api(`/runs/${encodeURIComponent(runId)}`);
  renderRun(data);
  if (announce) setStatus(`Mostrando ${runId}`);
}

async function deleteRun(runId, goal) {
  if (!runId) return;
  const label = shortGoal(goal) || runId;
  const confirmed = window.confirm(`¿Borrar la corrida "${label}"? Esta acción elimina la evidencia JSONL de este loop.`);
  if (!confirmed) return;
  try {
    await api(`/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
    if (state.selectedRun === runId) {
      state.selectedRun = null;
      $("runBadge").textContent = "sin selección";
      $("timeline").innerHTML = "";
    }
    setStatus(`Corrida borrada: ${runId}`);
    await refresh();
  } catch (error) {
    setStatus(`No se pudo borrar: ${error.message}`);
  }
}

async function startLoop() {
  const goal = $("goal").value.trim();
  if (!goal) {
    setStatus("Escribe un objetivo para el loop.");
    return;
  }
  $("startBtn").disabled = true;
  try {
    const job = await api("/runs", {
      method: "POST",
      body: JSON.stringify({
        goal,
        agent: $("agent").value,
        workflow_id: $("workflow").value,
        component_id: $("component").value,
        template_id: $("template").value,
        max_steps: Number($("steps").value || 5),
        dry_run: $("dryRun").checked,
      }),
    });
    setStatus(`Loop iniciado: ${job.job_id}`);
    await refresh();
  } catch (error) {
    setStatus(`Error: ${error.message}`);
  } finally {
    $("startBtn").disabled = false;
  }
}

$("startBtn").addEventListener("click", startLoop);
$("refreshBtn").addEventListener("click", refresh);
$("template").addEventListener("change", applyTemplate);
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-copy]");
  if (!button) return;
  event.preventDefault();
  event.stopPropagation();
  copyToClipboard(button.getAttribute("data-copy"), button);
});
state.pollTimer = setInterval(refresh, 5000);
loadCatalog().finally(refresh);
