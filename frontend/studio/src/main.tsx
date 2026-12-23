import { createRoot } from "react-dom/client";
import { useState } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Activity,
  Layers,
  ShieldCheck,
  Cpu,
  Network,
} from "lucide-react";
import { ObserverDashboard } from "./ObserverDashboard";
import { Dashboard } from "./Dashboard";
import "./style.css";
export function Brand() {
  return (
    <a href="/" className="brand">
      <svg
        width="35"
        height="35"
        viewBox="0 0 36 36"
        fill="none"
        stroke="currentColor"
        strokeWidth="4"
      >
        <circle cx="16" cy="16" r="12" />
        <path d="M16 16L32 32M9 17l5-6 5 4 8-9" />
      </svg>
      QuantLabs
    </a>
  );
}
function Terrain({ phase }: { phase: number }) {
  return (
    <svg
      className="terrain"
      viewBox="0 0 680 500"
      aria-label="Superficie de volatilidad simulada"
    >
      <defs>
        <linearGradient id="wave">
          <stop stopColor="#2563eb" stopOpacity=".1" />
          <stop offset=".38" stopColor="#48aaff" />
          <stop offset=".7" stopColor="#56ffce" />
          <stop offset="1" stopColor="#10b981" stopOpacity=".22" />
        </linearGradient>
      </defs>
      {Array.from({ length: 80 }, (_, i) => {
        let z = i / 80;
        return (
          <polyline
            key={i}
            fill="none"
            stroke="url(#wave)"
            strokeWidth="1.15"
            points={Array.from({ length: 141 }, (_, j) => {
              let x = j / 140,
                y =
                  260 +
                  z * 185 -
                  190 *
                    Math.exp(
                      -20 *
                        ((x - 0.56 - 0.13 * Math.sin(z * 5 + phase)) ** 2 +
                          (z - 0.4) ** 2),
                    ) -
                  63 * Math.sin(x * 10 + z * 5 + phase) * Math.sin(x * 3.14) -
                  65 * x;
              return [x * 600 + 80 * z, y].join(",");
            }).join(" ")}
          />
        );
      })}
    </svg>
  );
}
const steps = ["Mercado", "Quant AI", "LAYA", "Veredicto"];
function Home() {
  const [p, set] = useState(1);
  return (
    <main className="home">
      <header>
        <Brand />
        <nav>
          {["Arquitectura", "LAYA", "Quant AI", "Hardware"].map((a, i) => (
            <a key={a} href={"#cap" + i}>
              {a}
            </a>
          ))}
        </nav>
        <a className="outline" href="/dashboard/">
          Iniciar sesión <ArrowUpRight />
        </a>
      </header>
      <section className="hero">
        <div>
          <small>●　V2.0　 /　 LOCAL-FIRST</small>
          <h1>
            Investigación
            <br />
            cuantitativa.
            <br />
            <em>IA local.</em>
          </h1>
          <p>
            Explora la volatilidad del mercado con Qwen y contrasta tus
            hipótesis con LAYA en tu propia infraestructura.
          </p>
          <a className="primary" href="/dashboard/">
            Abrir Command Center <ArrowRight />
          </a>
        </div>
        <figure>
          <Terrain phase={p} />
          <small>FIG. 0{p + 1}　 /　 SIMULACIÓN</small>
          <figcaption>
            {
              [
                "BTC · Retornos a 5 minutos",
                "HAR · Superficie de volatilidad",
                "Riesgo · Cinco controles",
                "Revisión · Evidencia insuficiente",
              ][p]
            }
          </figcaption>
        </figure>
      </section>
      <div className="steps">
        {steps.map((s, i) => (
          <button
            key={s}
            className={i === p ? "on" : ""}
            onClick={() => set(i)}
          >
            <small>0{i + 1}</small>
            {s}
            <ArrowRight />
          </button>
        ))}
      </div>
      <section className="caps">
        {[Layers, ShieldCheck, Cpu, Network].map((Icon, i) => (
          <article key={i} id={"cap" + i}>
            <Icon />
            <h2>
              {
                [
                  "Arquitectura híbrida",
                  "LAYA Engine",
                  "Quant AI",
                  "Hardware privado",
                ][i]
              }
            </h2>
            <p>
              {
                [
                  "Investiga desde tu Mac y delega la inferencia al ProLiant por una conexión privada.",
                  "Contrasta la señal con el riesgo, la evidencia y el contexto antes de tomar una decisión.",
                  "Compara ventanas de volatilidad realizada y examina supuestos de modelos HAR y t de Student.",
                  "Usa Qwen en la NVIDIA Tesla T4 o conecta un servicio LAYA compatible desde Apple Silicon.",
                ][i]
              }
            </p>
          </article>
        ))}
      </section>
    </main>
  );
}
import { LocalChat } from "./LocalChat";
import { apps } from "./apps";
const path = location.pathname;
const area = apps.find(
  (a) =>
    path ===
    "/dashboard/area/" + a.href.split("/").filter(Boolean).join("-") + "/",
);
const chat = path.startsWith("/llm/") || area?.href === "/llm/";
if (chat) document.title = "LLM Local · QuantLabs";
if (area && !chat) document.title = area.name + " · QuantLabs";
createRoot(document.getElementById("root")!).render(
  chat ? (
    <LocalChat />
  ) : area ? (
    <>
      <header className="modulebar">
        <a href="/dashboard/">← QuantLabs</a>
        <strong>{area.name}</strong>
        <a href="/llm/">LLM Local ↗</a>
      </header>
      <iframe
        className="module"
        title={area.name}
        src={area.href}
        onLoad={(e) => {
          try {
            if (e.currentTarget.contentWindow?.location.pathname === "/login")
              location.assign("/login");
          } catch {}
        }}
      />
    </>
  ) : path.startsWith("/dashboard") ? (
    (path.startsWith("/dashboard/legacy") ? <Dashboard /> : <ObserverDashboard />)
  ) : (
    <Home />
  ),
);
