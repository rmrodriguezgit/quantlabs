export async function selectEngine(choice: string): Promise<string> {
  if (choice !== "auto") return choice;
  try {
    const response = await fetch("/llm-api/slots", {
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(3000),
    });
    if (response.ok) {
      const slots: unknown = await response.json();
      if (
        Array.isArray(slots) &&
        slots.some((slot) => slot?.is_processing === false)
      )
        return "gpu";
    }
  } catch {
    /* A stopped or busy GPU server should not block Ollama inference. */
  }
  return "qwen3:1.7b";
}
