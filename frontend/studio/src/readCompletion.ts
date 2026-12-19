export async function readCompletion(
  r: Response,
  onText: (text: string) => void,
) {
  if (!r.ok || !r.body) throw Error("HTTP " + r.status);
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "",
    answer = "";
  let metadata: Record<string, unknown> = {};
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
      if (chunk.done || chunk.timings || chunk.usage) metadata = chunk;
      answer +=
        chunk.message?.content ?? chunk.choices?.[0]?.delta?.content ?? "";
    }
    if (answer) onText(answer);
    if (done) break;
  }
  if (!answer) throw Error("Sin respuesta");
  return { message: { content: answer }, metrics: metadata };
}
