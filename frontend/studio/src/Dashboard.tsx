import { readCompletion } from "./readCompletion";
import { selectEngine } from "./services/inference";
import { useState, useEffect } from "react";
import { Brand } from "./main";
import { apps, adminApps } from "./apps";
import { api, tests, validate } from "./services/layaClient";
import {
  Activity,
  ShieldCheck,
  Network,
  Boxes,
  ArrowRight,
} from "lucide-react";
const server = "/dashboard/laya",
  titles = ["Quant AI", "Validación LAYA", "Conectar Mac", "Aplicaciones"];
const ideas = [
  "Analiza BTC a 5 minutos con HAR y probabilidad direccional.",
  "Audita mi backtest, sus costes, drawdown y sesgos.",
  "Propón una hipótesis econométrica con ecuación y tabla de pruebas.",
];
export function Dashboard() {
  const [choice, setEngine] = useState("auto");
  const [page, P] = useState(location.pathname.includes("/area/") ? 3 : 0),
    [node, N] = useState(server),
    [status, S] = useState("…"),
    [prompt, T] = useState(ideas[0]),
    [result, R] = useState(""),
    [raw, J] = useState(""),
    [busy, B] = useState(false),
    [err, E] = useState(""),
    [rows, V] = useState<number[]>([]),
    [log, L] = useState(""),
    [search, Q] = useState(""),
    [admin, D] = useState(false);
  const sim = node === "demo";
  useEffect(() => {
    api("/auth/userinfo")
      .then((x) => {
        const u = x as { role: string; roles?: string[] };
        D(u.role === "admin" || !!u.roles?.includes("admin"));
      })
      .catch(() => {});
  }, []);
  useEffect(() => {
    let live = true;
    async function ping() {
      const t = performance.now();
      try {
        const h = (await api(node + "/health")) as { status: string };
        if (live)
          S(
            h.status === "ok"
              ? "● " + Math.round(performance.now() - t) + " ms"
              : "Sin servicio",
          );
      } catch {
        if (live) S("Sin conexión");
      }
    }
    if (sim) {
      S("Demo");
      return;
    }
    ping();
    const id = setInterval(ping, 30000);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, [node]);
  function reset() {
    R("");
    V([]);
    J("");
    E("");
    L("");
  }
  function change(n: string) {
    reset();
    S("…");
    N(n);
  }
  async function run() {
    B(true);
    E("");
    const start = performance.now();
    try {
      if (page === 1) {
        V([]);
        L("");
        V(
          sim ? [0.91, -0.93, 0.82, 0.72, -0.85] : await validate(node, result),
        );
        L(
          new Date().toLocaleTimeString() +
            " · " +
            (sim
              ? "Demo"
              : Math.round(performance.now() - start) + " ms por lote") +
            " · Se requiere Sí con 80 % en cada control",
        );
      } else {
        reset();
        const messages = [
          {
            role: "system",
            content:
              "Responde en español. Pide los datos que falten. No inventes precios.",
          },
          { role: "user", content: prompt },
        ];
        const engine = sim ? "demo" : await selectEngine(choice);
        const r = sim
          ? {
              choices: [
                {
                  message: {
                    content:
                      "Ejemplo simulado · BTC 5m. Retorno +0.24 %, pérdida prevista 2 %, límite 1 %. Revisar exposición.",
                  },
                },
              ],
            }
          : await readCompletion(
              await fetch(
                engine === "gpu"
                  ? "/llm-api/v1/chat/completions"
                  : "/ollama/api/chat",
                {
                  method: "POST",
                  redirect: "error",
                  signal: AbortSignal.timeout(285000),
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify(
                    engine === "gpu"
                      ? {
                          messages,
                          stream: true,
                          max_tokens: 800,
                          stream_options: { include_usage: true },
                        }
                      : {
                          messages,
                          model: engine,
                          think: false,
                          keep_alive: engine === "qwen3:8b" ? -1 : "5m",
                          stream: true,
                          options: {
                            num_thread: 3,
                            num_ctx: 4096,
                            num_predict: 800,
                          },
                        },
                  ),
                },
              ),
              R,
            );
        R("message" in r ? r.message.content : r.choices[0].message.content);
        J(JSON.stringify({ motor: engine, ...r }, null, 2));
      }
    } catch (e) {
      E(String(e) + " · Revisa la conexión o prueba la demo.");
    } finally {
      B(false);
    }
  }
  return (
    <div className="shell">
      <aside>
        <Brand />
        {[Activity, ShieldCheck, Network, Boxes].map((Icon, i) => (
          <button
            key={i}
            className={page === i ? "on" : ""}
            onClick={() => P(i)}
          >
            <Icon />
            {titles[i]}
          </button>
        ))}
        <a href="/llm/">LLM Local ↗</a>
        <a href="/dashboard/area/dashboard-escola/">ESCOLA ↗</a>
        <a href="/dashboard/area/dashboard-buho/">BuHo Legal ↗</a>
        <a href="/auth/me">Mi cuenta</a>
        {admin && <a href="/admin/users">Usuarios</a>}
        <a href="/logout">Cerrar sesión</a>
      </aside>
      <main>
        <header>
          <strong>Command Center</strong>
          <button onClick={() => P(2)}>LAYA · {status}</button>
        </header>
        <section className="desk">
          <small>
            {sim ? "SIMULACIÓN · EJEMPLO FIJO" : "INVESTIGACIÓN PRIVADA"} / 0
            {page + 1}
          </small>
          <h1>{titles[page]}</h1>
          {page === 0 && (
            <>
              <p>
                Elige una plantilla, añade datos y contrasta el análisis con
                LAYA.
              </p>
              <div className="grid gap-4 md:grid-cols-3">
                {["BTC · 5 minutos", "Auditar backtest", "Crear hipótesis"].map(
                  (a, i) => (
                    <button
                      className="tile"
                      key={i}
                      disabled={busy}
                      onClick={() => {
                        reset();
                        T(ideas[i]);
                      }}
                    >
                      0{i + 1}　{a}
                    </button>
                  ),
                )}
              </div>
              <article>
                {!sim && (
                  <label>
                    Modelo　
                    <select
                      className="engine"
                      value={choice}
                      disabled={busy}
                      onChange={(e) => {
                        reset();
                        setEngine(e.target.value);
                      }}
                    >
                      <option value="auto">Automático · Priorizar T4</option>
                      <option value="gpu">Qwen2.5 14B · GPU</option>
                      <option value="qwen3:1.7b">Qwen3 1.7B · Rápido</option>
                      <option value="qwen3:8b">Qwen3 8B · Adaptativo</option>
                    </select>
                  </label>
                )}
                <textarea
                  disabled={busy || sim}
                  value={prompt}
                  onChange={(e) => {
                    reset();
                    T(e.target.value);
                  }}
                />
                <button
                  className="primary"
                  disabled={busy || !prompt.trim()}
                  onClick={run}
                >
                  {busy
                    ? "Procesando…"
                    : sim
                      ? "Ver ejemplo"
                      : "Analizar con Qwen"}
                  <ArrowRight />
                </button>
              </article>
              {result && (
                <article>
                  <h2>Resumen</h2>
                  <pre>{result}</pre>
                  <details>
                    <summary>Métricas y JSON</summary>
                    <pre>{raw}</pre>
                  </details>
                  <button
                    className="outline"
                    disabled={busy}
                    onClick={() => P(1)}
                  >
                    Enviar a LAYA →
                  </button>
                </article>
              )}
            </>
          )}
          {page === 1 && (
            <>
              <p>
                Cinco controles de un mismo modelo. Sin ejecución de órdenes.
              </p>
              <textarea
                placeholder="Pega una señal con datos y límites de riesgo"
                disabled={busy || sim}
                value={result}
                onChange={(e) => {
                  reset();
                  R(e.target.value);
                }}
              />
              <button
                className="primary"
                disabled={busy || (!sim && !result.trim())}
                onClick={run}
              >
                {busy ? "Validando…" : "Validar señal"}
              </button>
              {tests.map((t, i) => (
                <div className="row" key={t}>
                  0{i + 1}　{t}
                  <span>
                    {rows.length
                      ? (rows[i] > 0 ? "Sí" : "No") +
                        " · " +
                        Math.round(Math.abs(rows[i]) * 100) +
                        " %"
                      : "Pendiente"}
                  </span>
                </div>
              ))}
              {log && (
                <article>
                  <h2>
                    {rows.every((a) => a >= 0.8)
                      ? "Autorizado para revisión"
                      : "Bloqueado"}
                  </h2>
                  <pre>{log}</pre>
                </article>
              )}
            </>
          )}
          {page === 2 && (
            <article>
              <h2>LAYA · {status}</h2>
              <p>
                Usa el ProLiant desde tu Mac sin cargar el modelo en la memoria
                local. Qwen permanece en el servidor.
              </p>
              <button disabled={busy} onClick={() => change(server)}>
                Usar ProLiant
              </button>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const u = new URL(
                    String(new FormData(e.currentTarget).get("url")),
                  );
                  if (
                    u.protocol === "https:" ||
                    (u.protocol === "http:" &&
                      ["localhost", "127.0.0.1"].includes(u.hostname))
                  )
                    change(u.origin);
                  else E("Usa HTTPS o localhost");
                }}
              >
                <input
                  type="url"
                  required
                  name="url"
                  defaultValue="http://localhost:8000"
                />
                <button disabled={busy} className="outline">
                  Probar nodo Mac
                </button>
              </form>
              <pre>{node}</pre>
              <details>
                <summary>Guía de conexión y memoria</summary>
                <p>
                  Para un servicio local compatible con /health y /v1/systemone
                  permite el origen https://quantlabs.site y POST con JSON. Si
                  el navegador bloquea la conexión, usa ProLiant. Para probar el
                  servidor desde Terminal abre dos ventanas.
                </p>
                <pre>
                  ssh -NT -L 8000:127.0.0.1:11435 quant-server-codex{"\n"}curl
                  http://localhost:8000/health
                </pre>
                <p>
                  Cierra el túnel con Ctrl+C. La API instalada no ofrece lectura
                  de RAM ni descarga del modelo.
                </p>
              </details>
            </article>
          )}
          {page === 3 && (
            <>
              <input
                placeholder="Buscar módulo"
                value={search}
                onChange={(e) => Q(e.target.value)}
              />
              {[...apps, ...(admin ? adminApps : [])]
                .filter((a) =>
                  (a.name + a.group)
                    .toLowerCase()
                    .includes(search.toLowerCase()),
                )
                .map((a) => (
                  <a className="row" key={a.href} href={a.href}>
                    {a.name}
                    <span>{a.group} ↗</span>
                  </a>
                ))}
            </>
          )}
          {err && <p role="alert">{err}</p>}
          <button disabled={busy} onClick={() => change(sim ? server : "demo")}>
            {sim ? "Volver al servidor" : "Probar modo demo"}
          </button>
          　<a href="/ai/">Quant AI avanzado ↗</a>
        </section>
      </main>
    </div>
  );
}
