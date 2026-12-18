export async function api(url: string, body?: unknown) {
  const r = await fetch(url, {
    redirect: "error",
    signal: AbortSignal.timeout(body ? 285000 : 5000),
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!r.ok) throw Error("HTTP " + r.status);
  return r.json() as Promise<unknown>;
}
export const tests = [
  "Técnico",
  "Riesgo",
  "Analista",
  "Sentimiento",
  "Coordinador",
];
export async function validate(node: string, state: string) {
  const questions = Object.fromEntries(
    [
      "señal técnica documentada",
      "riesgo dentro de límites explícitos",
      "validación fuera de muestra",
      "sentimiento favorable documentado",
      "evidencia suficiente para aceptar la hipótesis",
    ].map((q, i) => [
      "q" + i,
      {
        type: "choice",
        instructions: "¿Hay " + q + "? Sin evidencia responde No.",
        criteria: ["Si", "No"],
      },
    ]),
  );
  const r = (await api(node + "/v1/systemone", { state, questions })) as {
    answers: Record<string, { choice: string; answer_confidence: number }>;
    usage?: { truncated: boolean };
  };
  if (r.usage?.truncated) throw Error("Acorta el texto");
  return tests.map((_, i) => {
    const a = r.answers["q" + i];
    if (!Number.isFinite(a.answer_confidence)) throw Error();
    return a.choice === "Si" ? a.answer_confidence : -a.answer_confidence;
  });
}
