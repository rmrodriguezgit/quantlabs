import { selectEngine } from "./services/inference";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowLeft,
  Copy,
  Square,
  Plus,
  MessageSquare,
  SlidersHorizontal,
  GraduationCap,
  Scale,
  Check,
  RotateCcw,
} from "lucide-react";
import { Brand } from "./main";
import "./chat.css";
type Turn = { role: "user" | "assistant"; content: string; modelName?: string };
const models = [
  "qwen3:1.7b",
  "qwen3:8b",
  "qwen2.5:7b",
  "llama3.1:8b",
  "mistral:7b",
  "Qwen2.5 14B",
];
const roles = [
  "General",
  "Programación",
  "Derecho",
  "Medicina",
  "Universidad",
  "Trading",
  "Polymarket",
  "Contabilidad",
  "Asistencia",
];
const ideas = [
  "Compara dos hipótesis de inversión",
  "Explica un modelo de volatilidad",
  "Revisa una función de Python",
];
export function LocalChat() {
  const [choice, M] = useState("auto"),
    [role, R] = useState(roles[0]),
    [turns, T] = useState<Turn[]>([]),
    [draft, D] = useState(""),
    [busy, B] = useState(false),
    [error, E] = useState(""),
    [settings, S] = useState(false),
    [temp, K] = useState(0.4),
    [limit, L] = useState(768),
    [copied, C] = useState(-1),
    [duration, H] = useState(""),
    [available, A] = useState<string[]>([]);
  const controller = useRef<AbortController | null>(null),
    end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    fetch("/ollama/api/tags", { redirect: "error" })
      .then((r) => r.json())
      .then((d) => A(d.models.map((m: { name: string }) => m.name)))
      .catch(() => E("No se pudo consultar Ollama. Comprueba tu sesión."));
  }, []);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [turns, busy]);
  function reset() {
    T([]);
    D("");
    E("");
    H("");
    C(-1);
  }
  async function send(text = draft, previous = turns) {
    if (!text.trim() || busy) return;
    const chat: Turn[] = [...previous, { role: "user", content: text.trim() }];
    T(chat);
    D("");
    B(true);
    E("");
    H("");
    const ctrl = new AbortController();
    controller.current = ctrl;
    const selected = await selectEngine(choice);
    const model = selected === "gpu" ? models[5] : selected;
    const start = performance.now(),
      gpu = model === models[5];
    const messages = [
      {
        role: "system",
        content:
          "Responde en español. Especialidad: " +
          role +
          ". Distingue los hechos de las hipótesis.",
      },
      ...chat.slice(-7).map(({ role, content }) => ({ role, content })),
    ];
    try {
      const r = await fetch(
        gpu ? "/llm-api/v1/chat/completions" : "/ollama/api/chat",
        {
          method: "POST",
          redirect: "error",
          signal: ctrl.signal,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(
            gpu
              ? { messages, stream: true, max_tokens: limit, temperature: temp }
              : {
                  messages,
                  model,
                  keep_alive: "30m",
                  stream: true,
                  ...(model.startsWith("qwen3:") ? { think: false } : {}),
                  options: {
                    num_ctx: 4096,
                    num_thread: 3,
                    num_predict: limit,
                    temperature: temp,
                  },
                },
          ),
        },
      );
      if (!r.ok || !r.body) throw Error("HTTP " + r.status);
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "",
        answer = "";
      while (true) {
        const { done, value } = await reader.read();
        buffer += value || "";
        const lines = buffer.split("\n");
        buffer = done ? "" : lines.pop() || "";
        for (const line of lines) {
          const clean = line.replace(/^data: */, "").trim();
          if (!clean || clean === "[DONE]" || clean.startsWith(":")) continue;
          const chunk = JSON.parse(clean);
          if (chunk.error) throw Error("El motor rechazó la solicitud");
          answer +=
            chunk.message?.content ?? chunk.choices?.[0]?.delta?.content ?? "";
        }
        if (answer)
          T([
            ...chat,
            { role: "assistant", content: answer, modelName: model },
          ]);
        if (done) break;
      }
      if (!answer) throw Error("Sin respuesta");
      H(((performance.now() - start) / 1000).toFixed(1) + " s");
    } catch (e) {
      E(
        ctrl.signal.aborted
          ? "Generación detenida."
          : String(e) + " · Revisa tu sesión o prueba otro modelo.",
      );
      D(text);
    } finally {
      B(false);
      controller.current = null;
    }
  }
  return (
    <div className="shell local">
      <aside>
        <Brand />
        <button disabled={busy} className="on" onClick={reset}>
          <Plus />
          Nueva conversación
        </button>
        <a href="/dashboard/">
          <ArrowLeft />
          Command Center
        </a>
        <a href="/dashboard/area/dashboard-escola/">
          <GraduationCap />
          ESCOLA
        </a>
        <a href="/dashboard/area/dashboard-buho/">
          <Scale />
          BuHo Legal
        </a>
        <a href="/llm/classic.html">Controles avanzados ↗</a>
      </aside>
      <main>
        <header>
          <strong>LLM Local</strong>
          <select
            aria-label="Modelo"
            value={choice}
            disabled={busy}
            onChange={(e) => M(e.target.value)}
          >
            <option value="auto">Automático · Priorizar T4</option>
            {models.map((m, i) => (
              <option
                key={m}
                disabled={
                  i !== 5 && available.length > 0 && !available.includes(m)
                }
                value={m}
              >
                {m} · {i === 5 ? "GPU" : i === 0 ? "Rápido" : "Adaptativo"}
              </option>
            ))}
          </select>
          <button onClick={() => S(!settings)} aria-expanded={settings}>
            <SlidersHorizontal />
            Ajustes
          </button>
        </header>
        {settings && (
          <div className="controls">
            <label>
              Especialidad{" "}
              <select value={role} onChange={(e) => R(e.target.value)}>
                {roles.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            </label>
            <label>
              Temperatura {temp}
              <input
                type="range"
                min="0"
                max="1"
                step=".1"
                value={temp}
                onChange={(e) => K(+e.target.value)}
              />
            </label>
            <label>
              Tokens{" "}
              <select value={limit} onChange={(e) => L(+e.target.value)}>
                {[256, 512, 768, 1024, 2048].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
          </div>
        )}
        <div className="thread">
          {!turns.length && (
            <section className="welcome">
              <MessageSquare />
              <small>QUANTLABS　 /　 {role.toUpperCase()}</small>
              <h1>¿Qué investigamos hoy?</h1>
              <div className="grid gap-3 md:grid-cols-3">
                {ideas.map((idea, i) => (
                  <button key={idea} onClick={() => D(idea + ": ")}>
                    <small>0{i + 1} ↗</small>
                    {idea}
                  </button>
                ))}
              </div>
            </section>
          )}
          {turns.map((t, i) => (
            <section className={t.role} key={i}>
              <small>{t.role === "user" ? "TÚ" : t.modelName}</small>
              <div>{t.content}</div>
              <button
                aria-label="Copiar mensaje"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(t.content);
                    C(i);
                  } catch {
                    E("Copia el texto manualmente.");
                  }
                }}
              >
                {copied === i ? <Check /> : <Copy />}
              </button>
            </section>
          ))}
          {busy && <small>Generando…</small>}
          {error && <p role="alert">{error}</p>}
          <div ref={end} />
        </div>
        <footer>
          {!busy && turns.length > 0 && (
            <button
              onClick={() => {
                const i = turns.map((t) => t.role).lastIndexOf("user");
                send(turns[i].content, turns.slice(0, i));
              }}
            >
              <RotateCcw />
              Reintentar {duration}
            </button>
          )}
          <div className="compose">
            <textarea
              aria-label="Mensaje"
              placeholder="Escribe tu consulta…"
              value={draft}
              onChange={(e) => D(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  send();
                }
              }}
            />
            {busy ? (
              <button
                aria-label="Detener"
                onClick={() => controller.current?.abort()}
              >
                <Square />
              </button>
            ) : (
              <button
                className="primary"
                aria-label="Enviar"
                disabled={!draft.trim()}
                onClick={() => send()}
              >
                <ArrowUp />
              </button>
            )}
          </div>
          <div>
            Enter para enviar · Mayús + Enter para salto de línea · Se envían
            los últimos 7 mensajes
          </div>
        </footer>
      </main>
    </div>
  );
}
