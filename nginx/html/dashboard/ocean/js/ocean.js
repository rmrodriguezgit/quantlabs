(function () {
  const API_BASE = "/harness-api/v1/ocean";
  const TOKEN_KEY = "quantlabs_ocean_tokens_v1";
  const CHAT_KEY = "quantlabs_ocean_chats_v2";
  const CURRENT_KEY = "quantlabs_ocean_current_chat_v2";

  const $ = (id) => document.getElementById(id);
  const esc = (value) => String(value || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");

  const MODES = [
    {
      id: "auto",
      label: "Auto cognitivo",
      agent: "auto",
      hint: "El router elige entre Socrático, Crítico, Interaccionista, Complejo, Metacognitivo e Investigador.",
      prompt: "Analiza mi solicitud y elige el agente OCEAN adecuado. Responde breve, accionable y con siguiente paso.",
      actions: [
        ["Elegir agente", "Elige el mejor agente OCEAN para esta situación y explícame por qué."],
        ["Mejorar pregunta", "Ayúdame a convertir esta idea en una pregunta mejor formulada."],
        ["Siguiente paso", "Dame el siguiente paso cognitivo más útil y cómo verificarlo."]
      ]
    },
    {
      id: "socratico",
      label: "Socrático",
      agent: "SOCRATICO",
      hint: "Comprender conceptos mediante preguntas, ejemplos y mini ejercicios.",
      prompt: "Actúa como agente Socrático. Guíame con preguntas, ejemplos simples y un ejercicio corto.",
      actions: [
        ["Explicar concepto", "No entiendo este concepto. Guíame paso a paso con preguntas."],
        ["Ejemplo simple", "Dame un ejemplo simple y luego pregúntame algo para comprobar comprensión."],
        ["Mini ejercicio", "Convierte este tema en un ejercicio de 10 minutos."]
      ]
    },
    {
      id: "critico",
      label: "Crítico",
      agent: "CRITICO",
      hint: "Detectar supuestos, riesgos, contradicciones y puntos débiles.",
      prompt: "Actúa como agente Crítico. Evalúa supuestos, evidencia, riesgos, sesgos y mejora la propuesta.",
      actions: [
        ["Auditar idea", "Audita esta idea con rigor y dime qué puede fallar."],
        ["Contraargumentos", "Dame los mejores contraargumentos y cómo responderlos."],
        ["Mejor versión", "Reescribe esta propuesta en una versión más sólida."]
      ]
    },
    {
      id: "interaccionista",
      label: "Interaccionista",
      agent: "INTERACCIONISTA",
      hint: "Comunicación, acuerdos, mediación, equipos y relaciones.",
      prompt: "Actúa como agente Interaccionista. Distingue hechos de interpretaciones y propone una estrategia de comunicación.",
      actions: [
        ["Preparar mensaje", "Ayúdame a redactar un mensaje claro y cuidadoso para esta situación."],
        ["Mediar conflicto", "Analiza este conflicto y propone un acuerdo posible."],
        ["Reunión", "Diseña una conversación o reunión con objetivos, preguntas y cierre."]
      ]
    },
    {
      id: "complejo",
      label: "Complejo",
      agent: "COMPLEJO",
      hint: "Mapear sistemas, variables, tensiones, escenarios y efectos secundarios.",
      prompt: "Actúa como agente Complejo. Mapea variables, actores, bucles, escenarios e intervención de bajo riesgo.",
      actions: [
        ["Mapa del sistema", "Mapea este sistema con actores, variables y dependencias."],
        ["Escenarios", "Dame tres escenarios y señales tempranas para monitorear."],
        ["Intervención", "Propón una intervención pequeña para aprender sin causar daño."]
      ]
    },
    {
      id: "metacognitivo",
      label: "Metacognitivo",
      agent: "METACOGNITIVO",
      hint: "Mejorar cómo piensas, aprendes, estudias y decides.",
      prompt: "Actúa como agente Metacognitivo. Identifica estrategia mental, sesgos, práctica y criterio de mejora.",
      actions: [
        ["Plan de aprendizaje", "Crea un plan de aprendizaje con práctica, feedback y criterio de dominio."],
        ["Detectar sesgos", "Ayúdame a detectar sesgos o bloqueos en mi forma de pensar."],
        ["Rutina breve", "Diseña una rutina de 15 minutos para mejorar en esta tarea."]
      ]
    },
    {
      id: "investigador",
      label: "Investigador",
      agent: "INVESTIGADOR",
      hint: "Preguntas de investigación, fuentes, hipótesis, método y evidencia.",
      prompt: "Actúa como agente Investigador. Define pregunta, hipótesis, fuentes, método y entregable.",
      actions: [
        ["Pregunta de investigación", "Convierte esta inquietud en pregunta de investigación verificable."],
        ["Fuentes", "Dime qué fuentes necesito y cómo evaluar su calidad."],
        ["Método", "Diseña método, variables y entregable para investigar esto."]
      ]
    }
  ];

  const state = {
    tokens: {},
    busy: false,
    controller: null,
    timeoutId: null,
    chats: [],
    currentId: "",
    messageDom: new Map(),
    nextDomId: 1,
  };

  const els = {
    provider: $("providerSelect"),
    model: $("modelInput"),
    agent: $("agentSelect"),
    temp: $("temperatureInput"),
    mode: $("cognitiveMode"),
    modeHint: $("modeHint"),
    quickActions: $("quickActions"),
    chat: $("chatLog"),
    form: $("chatForm"),
    prompt: $("promptInput"),
    send: $("sendBtn"),
    stop: $("stopBtn"),
    chatList: $("chatList"),
    chatSearch: $("chatSearch"),
    newConversation: $("newConversation"),
    activeTitle: $("activeConversationTitle"),
    responseStatus: $("responseStatus"),
    routerBtn: $("routerBtn"),
    routerNav: $("routerNav"),
    telemetryBtn: $("telemetryBtn"),
    telemetryNav: $("telemetryNav"),
    credentialsNav: $("credentialsNav"),
    modal: $("credentialsModal"),
    routerModal: $("routerModal"),
    telemetryModal: $("telemetryModal"),
    closeModal: $("closeModal"),
    closeRouterModal: $("closeRouterModal"),
    closeTelemetryModal: $("closeTelemetryModal"),
    saveTokens: $("saveTokens"),
    forgetTokens: $("forgetTokens"),
    openaiToken: $("openaiToken"),
    anthropicToken: $("anthropicToken"),
    deepseekToken: $("deepseekToken"),
    status: $("statusPill"),
    routeBadge: $("routeBadge"),
    modelBadge: $("modelBadge"),
    latencyBadge: $("latencyBadge"),
    lastAgent: $("lastAgent"),
    lastRoute: $("lastRoute"),
    lastModel: $("lastModel"),
    lastTokens: $("lastTokens"),
  };

  function readJson(key, fallback) {
    try { return JSON.parse(localStorage.getItem(key) || ""); } catch (_) { return fallback; }
  }

  function saveChats() {
    localStorage.setItem(CHAT_KEY, JSON.stringify(state.chats));
    localStorage.setItem(CURRENT_KEY, state.currentId || "");
  }

  function currentChat() {
    return state.chats.find((chat) => chat.id === state.currentId) || state.chats[0];
  }

  function createChat(title = "Nueva conversación OCEAN") {
    const now = new Date().toISOString();
    const chat = { id: crypto.randomUUID ? crypto.randomUUID() : `ocean-${Date.now()}`, title, messages: [], created_at: now, updated_at: now };
    state.chats.unshift(chat);
    state.currentId = chat.id;
    saveChats();
    renderChatList();
    renderCurrentChat();
    return chat;
  }

  function loadChats() {
    state.chats = readJson(CHAT_KEY, []);
    state.currentId = localStorage.getItem(CURRENT_KEY) || "";
    if (!state.chats.length) createChat();
    if (!state.chats.some((chat) => chat.id === state.currentId)) state.currentId = state.chats[0].id;
    saveChats();
  }

  function deriveTitle(text) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean) return "Nueva conversación OCEAN";
    const words = clean.split(" ").filter((word) => word.length > 2).slice(0, 7).join(" ");
    return words.charAt(0).toUpperCase() + words.slice(1, 64);
  }

  function maybeAutoTitle(text) {
    const chat = currentChat();
    if (!chat || chat.messages.length > 1 || !/^nueva conversación ocean$/i.test(chat.title || "")) return;
    chat.title = deriveTitle(text);
    chat.updated_at = new Date().toISOString();
    saveChats();
    renderChatList();
  }

  function renderChatList() {
    const term = (els.chatSearch?.value || "").toLowerCase().trim();
    const visible = term ? state.chats.filter((chat) => String(chat.title || "").toLowerCase().includes(term)) : state.chats;
    if (els.chatList) {
      els.chatList.innerHTML = visible.map((chat) => {
        const initial = String(chat.title || "O").trim().charAt(0).toUpperCase() || "O";
        const count = `${chat.messages.length} mensaje${chat.messages.length === 1 ? "" : "s"}`;
        return `<div class="chat-row ${chat.id === state.currentId ? "active" : ""}" data-id="${esc(chat.id)}">
          <span class="chat-dot">${esc(initial)}</span>
          <div class="chat-copy"><div class="chat-title" title="${esc(chat.title)}">${esc(chat.title)}</div><small>${esc(count)}</small></div>
          <div class="chat-actions"><button class="icon-btn rename-chat" type="button" title="Renombrar">Edit</button><button class="icon-btn delete-chat" type="button" title="Borrar">Del</button></div>
        </div>`;
      }).join("") || '<div class="empty">Sin conversaciones.</div>';
    }
    const chat = currentChat();
    if (els.activeTitle) els.activeTitle.textContent = chat?.title || "OCEAN";
  }

  function setStatus(text, kind = "idle", detail = "") {
    if (els.status) els.status.textContent = text;
    if (els.responseStatus) {
      els.responseStatus.className = `response-status ${kind}`;
      els.responseStatus.innerHTML = `<span></span><strong>OCEAN</strong><small>${esc(detail || text)}</small>`;
    }
  }

  function usageText(usage) {
    if (!usage || typeof usage !== "object") return "--";
    const total = usage.total_tokens || usage.total || usage.output_tokens || usage.completion_tokens;
    return total ? String(total) : "--";
  }

  function providerToken() {
    if (els.provider.value === "openai") return state.tokens.openai || "";
    if (els.provider.value === "anthropic") return state.tokens.anthropic || "";
    if (els.provider.value === "deepseek") return state.tokens.deepseek || "";
    return "";
  }

  function defaultModel(provider) {
    if (provider === "openai") return "gpt-4o-mini";
    if (provider === "anthropic") return "claude-3-5-haiku-20241022";
    if (provider === "deepseek") return "deepseek-chat";
    return "";
  }

  function actionButtons(role, incomplete) {
    if (role === "user") {
      return '<button class="message-action" type="button" data-action="retry" title="Volver a preguntar">↻</button><button class="message-action" type="button" data-action="edit" title="Editar">✎</button>';
    }
    return `${incomplete ? '<button class="message-action primary" type="button" data-action="continue" title="Continuar">⤵</button>' : ""}<button class="message-action" type="button" data-action="copy" title="Copiar">⧉</button>`;
  }

  function appendMessage(role, text, meta = {}, persist = true) {
    const domId = String(state.nextDomId++);
    state.messageDom.set(domId, { role, text, meta });
    const wrap = document.createElement("div");
    wrap.className = `message ${role}`;
    wrap.dataset.messageId = domId;
    const label = role === "user" ? "Tu petición" : (meta.agent || "OCEAN");
    const extra = meta.extra ? ` · ${esc(meta.extra)}` : "";
    wrap.innerHTML = `<div class="message-meta"><span>${esc(label)}</span><span>${extra}</span><div class="message-actions">${actionButtons(role, meta.incomplete)}</div></div><div class="bubble">${esc(text)}</div>`;
    els.chat.appendChild(wrap);
    els.chat.scrollTop = els.chat.scrollHeight;
    if (persist) {
      const chat = currentChat();
      if (chat) {
        chat.messages.push({ role, text, meta, created_at: new Date().toISOString() });
        chat.updated_at = new Date().toISOString();
        saveChats();
        renderChatList();
      }
    }
    return domId;
  }

  function renderCurrentChat() {
    const chat = currentChat();
    state.messageDom.clear();
    state.nextDomId = 1;
    if (els.chat) els.chat.innerHTML = "";
    if (!chat || !chat.messages.length) {
      appendMessage("assistant", "OCEAN está listo. Elige un modo cognitivo, escribe tu pregunta o abre un flujo paralelo hacia Harness/ECC sin perder esta conversación.", { agent: "OCEAN", extra: "memoria local" }, false);
    } else {
      chat.messages.forEach((message) => appendMessage(message.role, message.text, message.meta || {}, false));
    }
    renderChatList();
  }

  function renderModes() {
    if (els.mode) els.mode.innerHTML = MODES.map((mode) => `<option value="${esc(mode.id)}">${esc(mode.label)}</option>`).join("");
    setMode(new URLSearchParams(location.search).get("mode") || "auto");
  }

  function activeMode() {
    return MODES.find((mode) => mode.id === els.mode?.value) || MODES[0];
  }

  function setMode(modeId) {
    const mode = MODES.find((item) => item.id === modeId) || MODES[0];
    if (els.mode) els.mode.value = mode.id;
    if (els.modeHint) els.modeHint.textContent = mode.hint;
    if (els.agent) els.agent.value = mode.agent;
    if (els.prompt) els.prompt.placeholder = mode.prompt;
    if (els.quickActions) {
      els.quickActions.innerHTML = mode.actions.map(([label, prompt]) => `<button type="button" data-prompt="${esc(prompt)}">${esc(label)}</button>`).join("");
    }
  }

  function fillModal() {
    els.openaiToken.value = state.tokens.openai || "";
    els.anthropicToken.value = state.tokens.anthropic || "";
    els.deepseekToken.value = state.tokens.deepseek || "";
  }

  function showModal(modal, focusTarget) {
    modal.classList.remove("hidden");
    if (focusTarget) focusTarget.focus();
  }

  function hideModal(modal) {
    modal.classList.add("hidden");
  }

  function setBusy(value) {
    state.busy = value;
    els.send.disabled = value;
    els.stop.disabled = !value;
    els.prompt.disabled = value;
  }

  function buildModePrompt(message) {
    const mode = activeMode();
    return `[Modo OCEAN: ${mode.label}]
Agente recomendado: ${mode.agent}
Instrucciones del modo: ${mode.prompt}

Solicitud:
${message}`;
  }

  async function sendMessage(rawMessage, options = {}) {
    const provider = els.provider.value;
    const token = providerToken();
    if (provider !== "local" && !token) {
      fillModal();
      showModal(els.modal, els.openaiToken);
      setStatus("Falta token del proveedor", "error", "Guarda credenciales o usa LLM local");
      return;
    }
    const outbound = options.raw ? rawMessage : buildModePrompt(rawMessage);
    const display = options.displayMessage || rawMessage;
    const selectedAgent = options.agent || els.agent.value || activeMode().agent;

    setBusy(true);
    state.controller = new AbortController();
    state.timeoutId = setTimeout(() => state.controller?.abort(), 115000);
    setStatus("Procesando", "request", "OCEAN está generando respuesta");
    appendMessage("user", display, { extra: provider, rawMessage: outbound });
    maybeAutoTitle(display);

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: outbound,
          provider,
          token,
          model: els.model.value.trim(),
          agent: selectedAgent,
          temperature: Number(els.temp.value || 0.45),
          max_tokens: options.maxTokens || 160,
          buffered: options.buffered !== false,
        }),
        signal: state.controller.signal,
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || data.error || `HTTP ${response.status}`);
      appendMessage("assistant", data.response || "", {
        agent: data.agent?.label || data.agent_type || "OCEAN",
        extra: `${data.route_source || "router"} · ${data.elapsed_ms || "--"} ms${data.incomplete ? " · incompleta" : ""}`,
        incomplete: data.incomplete,
        agentType: data.agent_type,
        originalPrompt: outbound,
      });
      els.routeBadge.textContent = data.agent_type || "AUTO";
      els.modelBadge.textContent = data.provider || provider;
      els.latencyBadge.textContent = `${data.elapsed_ms || "--"} ms`;
      els.lastAgent.textContent = data.agent?.label || data.agent_type || "--";
      els.lastRoute.textContent = data.route_source || "--";
      els.lastModel.textContent = data.model || els.model.value || "local";
      els.lastTokens.textContent = usageText(data.usage);
      setStatus("Respuesta lista", "response", "Respuesta recibida correctamente");
    } catch (error) {
      const message = error.name === "AbortError"
        ? "El buffer se detuvo antes de completar la respuesta. Usa continuar para pedir otro bloque."
        : `No fue posible consultar OCEAN: ${error.message}`;
      appendMessage("assistant", message, { agent: "OCEAN", extra: error.name === "AbortError" ? "timeout preventivo" : "error" });
      setStatus(error.name === "AbortError" ? "Timeout preventivo" : "Error de consulta", "error", message);
    } finally {
      clearTimeout(state.timeoutId);
      state.timeoutId = null;
      state.controller = null;
      setBusy(false);
    }
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Copiado", "response", "Respuesta copiada");
    } catch (_) {
      setStatus("No se pudo copiar", "error", "Clipboard no disponible");
    }
  }

  function openHarness(mode, prompt) {
    window.open(`/dashboard/harness/?mode=${encodeURIComponent(mode)}&prompt=${encodeURIComponent(prompt)}`, "_blank", "noopener");
  }

  function openEcc(component, workflow, target, context) {
    window.open(`/dashboard/ecc/?component=${encodeURIComponent(component)}&workflow=${encodeURIComponent(workflow)}&target=${encodeURIComponent(target)}&context=${encodeURIComponent(context)}`, "_blank", "noopener");
  }

  function bindBridge() {
    document.querySelectorAll("[data-ocean-bridge]").forEach((button) => {
      button.addEventListener("click", () => {
        const current = els.prompt.value.trim() || currentChat()?.messages?.at(-1)?.text || "Diseña un flujo pedagógico con OCEAN como capa cognitiva.";
        if (button.dataset.oceanBridge === "academic") openHarness("academic", `Coordina ESCOLA + OCEAN con esta necesidad: ${current}`);
        if (button.dataset.oceanBridge === "ecc") openEcc("ocean", "agentic-engineering", "OCEAN como componente cognitivo independiente", current);
        if (button.dataset.oceanBridge === "research") window.open(`/dashboard/research/?topic=${encodeURIComponent(current)}`, "_blank", "noopener");
      });
    });
  }

  async function loadMetadata() {
    try {
      const res = await fetch(`${API_BASE}/models`, { credentials: "same-origin", cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      els.modelBadge.textContent = data.local_model ? "LLM local" : "local";
      setStatus("OCEAN listo", "idle", "Listo para trabajo cognitivo");
    } catch (error) {
      setStatus(`Sin metadata: ${error.message}`, "error", "No fue posible consultar metadata");
    }
  }

  function preloadFromUrl() {
    const params = new URLSearchParams(location.search);
    const prompt = params.get("prompt");
    const agent = params.get("agent");
    if (prompt) els.prompt.value = prompt;
    if (agent && els.agent && [...els.agent.options].some((option) => option.value === agent)) els.agent.value = agent;
  }

  function bindEvents() {
    els.form.addEventListener("submit", (event) => {
      event.preventDefault();
      const message = els.prompt.value.trim();
      if (!message || state.busy) return;
      els.prompt.value = "";
      sendMessage(message);
    });
    els.stop.addEventListener("click", () => state.controller?.abort());
    els.mode?.addEventListener("change", () => setMode(els.mode.value));
    els.quickActions?.addEventListener("click", (event) => {
      const button = event.target.closest("[data-prompt]");
      if (!button) return;
      els.prompt.value = button.dataset.prompt || "";
      els.prompt.focus();
    });
    els.newConversation?.addEventListener("click", () => createChat());
    els.chatSearch?.addEventListener("input", renderChatList);
    els.chatList?.addEventListener("click", (event) => {
      const row = event.target.closest(".chat-row");
      if (!row) return;
      const id = row.dataset.id;
      if (event.target.closest(".rename-chat")) {
        const chat = state.chats.find((item) => item.id === id);
        const title = window.prompt("Nombre de la conversación", chat?.title || "");
        if (title && chat) {
          chat.title = title.trim();
          chat.updated_at = new Date().toISOString();
          saveChats();
          renderChatList();
          renderCurrentChat();
        }
        return;
      }
      if (event.target.closest(".delete-chat")) {
        if (!window.confirm("¿Borrar esta conversación OCEAN?")) return;
        state.chats = state.chats.filter((item) => item.id !== id);
        if (!state.chats.length) createChat();
        else {
          state.currentId = state.chats[0].id;
          saveChats();
          renderCurrentChat();
        }
        return;
      }
      state.currentId = id;
      saveChats();
      renderCurrentChat();
    });
    els.chat.addEventListener("click", (event) => {
      const button = event.target.closest("[data-action]");
      if (!button || state.busy) return;
      const item = state.messageDom.get(button.closest(".message")?.dataset.messageId || "");
      if (!item) return;
      const raw = item.meta?.rawMessage || item.meta?.originalPrompt || item.text;
      if (button.dataset.action === "copy") copyText(item.text);
      if (button.dataset.action === "retry") sendMessage(raw, { raw: true, displayMessage: item.text });
      if (button.dataset.action === "edit") { els.prompt.value = item.text; els.prompt.focus(); }
      if (button.dataset.action === "continue") {
        sendMessage(`Continúa exactamente desde donde se cortó. No repitas lo anterior.\n\n${item.text}`, {
          raw: true,
          displayMessage: "Continúa tu respuesta anterior.",
          agent: item.meta?.agentType || els.agent.value,
          maxTokens: 220,
        });
      }
    });
    els.provider.addEventListener("change", () => {
      if (!els.model.value.trim()) els.model.value = defaultModel(els.provider.value);
      els.modelBadge.textContent = els.provider.value === "local" ? "local" : els.provider.value;
    });
    els.routerBtn?.addEventListener("click", () => showModal(els.routerModal, els.provider));
    els.routerNav?.addEventListener("click", () => showModal(els.routerModal, els.provider));
    els.telemetryBtn?.addEventListener("click", () => showModal(els.telemetryModal, els.closeTelemetryModal));
    els.telemetryNav?.addEventListener("click", () => showModal(els.telemetryModal, els.closeTelemetryModal));
    els.credentialsNav?.addEventListener("click", () => { fillModal(); showModal(els.modal, els.openaiToken); });
    els.closeModal.addEventListener("click", () => hideModal(els.modal));
    els.closeRouterModal.addEventListener("click", () => hideModal(els.routerModal));
    els.closeTelemetryModal.addEventListener("click", () => hideModal(els.telemetryModal));
    [els.modal, els.routerModal, els.telemetryModal].forEach((modal) => modal.addEventListener("click", (event) => { if (event.target === modal) hideModal(modal); }));
    els.saveTokens.addEventListener("click", () => {
      state.tokens = { openai: els.openaiToken.value.trim(), anthropic: els.anthropicToken.value.trim(), deepseek: els.deepseekToken.value.trim() };
      localStorage.setItem(TOKEN_KEY, JSON.stringify(state.tokens));
      hideModal(els.modal);
      setStatus("Credenciales guardadas", "response", "Credenciales guardadas en este navegador");
    });
    els.forgetTokens.addEventListener("click", () => {
      state.tokens = {};
      localStorage.removeItem(TOKEN_KEY);
      fillModal();
      setStatus("Credenciales borradas", "idle", "Tokens eliminados de este navegador");
    });
  }

  state.tokens = readJson(TOKEN_KEY, {});
  loadChats();
  renderModes();
  bindEvents();
  bindBridge();
  preloadFromUrl();
  renderCurrentChat();
  loadMetadata();
})();
