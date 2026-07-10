"""
Servidor MCP para Chapter 14 y Chapter 15 de
30 Agents Every AI Engineer Must Build.

Basado en el estilo del ZIP entregado:
- FastMCP 3.x
- Tools ejecutables
- Resources de solo lectura
- Prompts reutilizables
- Transporte HTTP en /mcp

Dominios implementados:
CH14: Financial Advisory Agent + Legal Intelligence Agent
CH15: Education Intelligence Agent + Collective Intelligence Agent

Ejecutar:
    python server.py

Probar visualmente:
    fastmcp dev server.py
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from math import exp, sqrt
from statistics import mean, pstdev
from typing import Any, Literal

from fastmcp import FastMCP

try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None

mcp = FastMCP("Chapter 14-15 MCP Agent Server")


# ---------------------------------------------------------------------------
# Datos simulados / knowledge base local
# ---------------------------------------------------------------------------

LEGAL_KB = [
    {
        "id": "case-001",
        "title": "Hadley v. Baxendale",
        "authority": 0.92,
        "jurisdiction": "common_law",
        "topic": "damages foreseeability contract breach",
        "summary": "Limits consequential damages to losses reasonably foreseeable at contract formation.",
        "citation": "9 Exch. 341 (1854)",
    },
    {
        "id": "case-002",
        "title": "Carlill v. Carbolic Smoke Ball Co.",
        "authority": 0.88,
        "jurisdiction": "common_law",
        "topic": "offer acceptance unilateral contract advertisement",
        "summary": "An advertisement can become a binding unilateral offer when intent and performance conditions are clear.",
        "citation": "[1893] 1 QB 256",
    },
    {
        "id": "case-003",
        "title": "NDA Compliance Internal Policy",
        "authority": 0.70,
        "jurisdiction": "internal",
        "topic": "confidentiality nda personal data compliance",
        "summary": "Requires purpose limitation, data minimization, auditability, and deletion obligations for confidential data.",
        "citation": "POL-NDA-2026-01",
    },
]

COURRICULUM = {
    "python_basics": ["variables", "types", "conditionals", "loops"],
    "data_analysis": ["lists", "dicts", "pandas", "groupby", "visualization"],
    "ai_agents": ["prompting", "tools", "memory", "rag", "mcp"],
}


@dataclass
class RiskProfile:
    ticker: str
    volatility_pct: float
    max_drawdown_pct: float
    var_95_pct: float
    composite_risk: float
    client_adjusted_risk: float
    tolerance: str
    compliance_status: str
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _download_prices(ticker: str, period: str = "6mo") -> list[float]:
    """Devuelve cierres históricos usando yfinance o una serie simulada."""
    if yf is not None:
        try:
            df = yf.download(ticker, period=period, interval="1d", progress=False, auto_adjust=True)
            if not df.empty and "Close" in df and len(df) >= 20:
                return [float(x) for x in df["Close"].squeeze().dropna().tolist()]
        except Exception:
            pass

    # Fallback determinista para trabajar sin internet/API.
    base = 100 + (sum(ord(c) for c in ticker.upper()) % 40)
    prices = []
    for i in range(90):
        drift = 0.03 * i
        wave = 3.5 * ((i % 11) - 5) / 5
        prices.append(round(base + drift + wave, 2))
    return prices


def _returns(prices: list[float]) -> list[float]:
    return [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices)) if prices[i - 1] != 0]


def _max_drawdown(prices: list[float]) -> float:
    peak = prices[0]
    max_dd = 0.0
    for p in prices:
        peak = max(peak, p)
        dd = (p - peak) / peak
        max_dd = min(max_dd, dd)
    return abs(max_dd) * 100


def _risk_multiplier(tolerance: str) -> float:
    return {"baja": 1.35, "media": 1.0, "alta": 0.75}.get(tolerance.lower(), 1.0)


def _keyword_score(query: str, text: str) -> float:
    q = {w.lower().strip(".,;:") for w in query.split() if len(w) > 2}
    t = {w.lower().strip(".,;:") for w in text.split()}
    return len(q & t) / max(1, len(q))


def _bkt_update(prior: float, correct: bool, p_learn: float, p_slip: float, p_guess: float) -> float:
    if correct:
        posterior = (prior * (1 - p_slip)) / max(1e-9, prior * (1 - p_slip) + (1 - prior) * p_guess)
    else:
        posterior = (prior * p_slip) / max(1e-9, prior * p_slip + (1 - prior) * (1 - p_guess))
    return posterior + (1 - posterior) * p_learn


# ---------------------------------------------------------------------------
# CHAPTER 14 — Financial Advisory Agent
# ---------------------------------------------------------------------------

@mcp.tool
def evaluar_riesgo_financiero(ticker: str, tolerancia_cliente: Literal["baja", "media", "alta"] = "media") -> dict:
    """
    Calcula riesgo compuesto de un activo: volatilidad anualizada, VaR 95%,
    máximo drawdown y ajuste por tolerancia del cliente.
    """
    prices = _download_prices(ticker)
    rets = _returns(prices)
    if not rets:
        return {"error": f"No se pudieron calcular retornos para {ticker}"}

    vol = pstdev(rets) * sqrt(252) * 100
    sorted_rets = sorted(rets)
    idx = max(0, int(len(sorted_rets) * 0.05) - 1)
    var95 = abs(sorted_rets[idx]) * 100
    mdd = _max_drawdown(prices)
    composite = round((0.45 * vol) + (0.35 * mdd) + (0.20 * var95), 2)
    adjusted = round(composite * _risk_multiplier(tolerancia_cliente), 2)

    notes = []
    if adjusted > 35:
        status = "requiere_revision_compliance"
        notes.append("Riesgo elevado frente al perfil declarado; no emitir recomendación automática.")
    elif adjusted > 20:
        status = "aprobado_con_advertencias"
        notes.append("Riesgo moderado; incluir advertencia de volatilidad y concentración.")
    else:
        status = "aprobado"
        notes.append("Riesgo compatible con el perfil informado.")

    profile = RiskProfile(
        ticker=ticker.upper(),
        volatility_pct=round(vol, 2),
        max_drawdown_pct=round(mdd, 2),
        var_95_pct=round(var95, 2),
        composite_risk=composite,
        client_adjusted_risk=adjusted,
        tolerance=tolerancia_cliente,
        compliance_status=status,
        notes=notes,
    )
    return asdict(profile)


@mcp.tool
def generar_plan_financiero_supervisado(tickers: list[str], tolerancia_cliente: Literal["baja", "media", "alta"] = "media") -> dict:
    """
    Simula el supervisor multiagente del capítulo 14:
    Market Data Agent + Financial Analysis Agent + Compliance Gate.
    """
    evaluaciones = [evaluar_riesgo_financiero(t, tolerancia_cliente) for t in tickers]
    bloqueados = [e for e in evaluaciones if e.get("compliance_status") == "requiere_revision_compliance"]
    aprobados = [e for e in evaluaciones if not e.get("error") and e.get("compliance_status") != "requiere_revision_compliance"]

    if not aprobados:
        pesos = {}
        postura = "no_aprobado"
    else:
        inv_risk = {e["ticker"]: 1 / max(1, e["client_adjusted_risk"]) for e in aprobados}
        total = sum(inv_risk.values())
        pesos = {k: round(v / total, 4) for k, v in inv_risk.items()}
        postura = "conservadora" if bloqueados else "diversificada"

    return {
        "arquitectura": "Supervisor -> MarketData -> FinancialAnalysis -> ComplianceGate",
        "tolerancia_cliente": tolerancia_cliente,
        "evaluaciones": evaluaciones,
        "pesos_sugeridos_no_personalizados": pesos,
        "activos_bloqueados_por_compliance": [e["ticker"] for e in bloqueados],
        "postura": postura,
        "aviso": "Salida educativa. No es asesoría financiera personalizada ni instrucción de inversión.",
    }


# ---------------------------------------------------------------------------
# CHAPTER 14 — Legal Intelligence Agent
# ---------------------------------------------------------------------------

@mcp.tool
def buscar_precedentes_legales(consulta: str, jurisdiccion: str = "common_law", top_k: int = 3) -> dict:
    """
    Búsqueda legal simulada con ranking híbrido: coincidencia semántica simple
    + peso de autoridad, emulando retrieval legal con autoridad ponderada.
    """
    scored = []
    for doc in LEGAL_KB:
        if jurisdiccion != "todas" and doc["jurisdiction"] != jurisdiccion:
            continue
        text = f"{doc['title']} {doc['topic']} {doc['summary']} {doc['citation']}"
        score = round((0.65 * _keyword_score(consulta, text)) + (0.35 * doc["authority"]), 4)
        scored.append({**doc, "hybrid_score": score})
    ranked = sorted(scored, key=lambda x: x["hybrid_score"], reverse=True)[:top_k]
    return {
        "consulta": consulta,
        "pipeline": "IssueExtraction -> HybridRetrieval -> AuthorityWeightedRanking -> Synthesis",
        "resultados": ranked,
        "nota": "Verificar jurisdicción y vigencia antes de uso profesional.",
    }


@mcp.tool
def analizar_contrato(clausulas: list[str]) -> dict:
    """
    Analiza cláusulas contractuales con revisión paralela de riesgos:
    confidencialidad, datos personales, terminación, responsabilidad y auditoría.
    """
    riesgos = []
    for i, c in enumerate(clausulas, start=1):
        texto = c.lower()
        hallazgos = []
        if "confidencial" in texto and "vigencia" not in texto:
            hallazgos.append("Confidencialidad sin vigencia/plazo claro.")
        if ("datos" in texto or "personal" in texto) and "elimin" not in texto:
            hallazgos.append("Tratamiento de datos sin obligación explícita de eliminación/devolución.")
        if "responsabilidad" in texto and "límite" not in texto and "limite" not in texto:
            hallazgos.append("Responsabilidad sin límite o cap definido.")
        if "terminación" in texto and "notificación" not in texto:
            hallazgos.append("Terminación sin mecanismo de notificación.")
        if hallazgos:
            riesgos.append({"clausula": i, "texto": c, "hallazgos": hallazgos})

    return {
        "pipeline": "ClauseParsing -> RiskDetection -> ParallelComplianceValidation -> RemediationDraft",
        "riesgos_detectados": riesgos,
        "severidad": "alta" if len(riesgos) >= 3 else "media" if riesgos else "baja",
        "recomendaciones": [
            "Agregar definiciones, plazos, obligaciones post-terminación y auditoría.",
            "Incluir controles de privacidad: finalidad, minimización, devolución/eliminación y trazabilidad.",
            "Validar con asesor legal local antes de firma.",
        ],
    }


@mcp.tool
def verificar_citas_legales(citas: list[str]) -> dict:
    """Detecta citas conocidas vs. potencialmente alucinadas en la KB local."""
    known = {doc["citation"].lower(): doc for doc in LEGAL_KB}
    results = []
    for cita in citas:
        doc = known.get(cita.lower())
        results.append({
            "cita": cita,
            "verificada": doc is not None,
            "titulo": doc["title"] if doc else None,
            "accion": "usable_con_revision" if doc else "bloquear_hasta_verificacion_externa",
        })
    return {"resultados": results, "gate": "CitationVerificationGate"}


# ---------------------------------------------------------------------------
# CHAPTER 15 — Education Intelligence Agent
# ---------------------------------------------------------------------------

@mcp.tool
def diagnostico_adaptativo(respuestas: dict[str, bool]) -> dict:
    """
    Placement test simplificado: estima dominio por objetivo y recomienda ruta ZPD.
    respuestas: {'variables': true, 'loops': false, ...}
    """
    mastery = {k: 0.75 if ok else 0.35 for k, ok in respuestas.items()}
    all_objectives = [obj for group in COURRICULUM.values() for obj in group]
    missing = [obj for obj in all_objectives if obj not in mastery]
    for obj in missing:
        mastery[obj] = 0.50

    zpd = [obj for obj, p in mastery.items() if 0.40 <= p <= 0.70]
    strong = [obj for obj, p in mastery.items() if p > 0.70]
    weak = [obj for obj, p in mastery.items() if p < 0.40]

    return {
        "modelo": "POMDP/IRT simplificado",
        "mastery": {k: round(v, 2) for k, v in mastery.items()},
        "zona_desarrollo_proximo": zpd[:5],
        "fortalezas": strong,
        "refuerzo_prioritario": weak,
        "siguiente_objetivo": zpd[0] if zpd else (weak[0] if weak else "mcp"),
    }


@mcp.tool
def actualizar_mastery_bkt(prior: float, respuesta_correcta: bool, p_learn: float = 0.18, p_slip: float = 0.10, p_guess: float = 0.25) -> dict:
    """Actualiza probabilidad de dominio con Bayesian Knowledge Tracing."""
    posterior = _bkt_update(prior, respuesta_correcta, p_learn, p_slip, p_guess)
    return {
        "prior": round(prior, 4),
        "respuesta_correcta": respuesta_correcta,
        "posterior_con_aprendizaje": round(posterior, 4),
        "interpretacion": "dominio_probable" if posterior >= 0.75 else "requiere_practica" if posterior < 0.55 else "en_zpd",
    }


@mcp.tool
def programar_repaso_sm2(calidad: int, intervalo_actual_dias: int = 1, factor_facilidad: float = 2.5) -> dict:
    """
    SM-2 simplificado para repetición espaciada.
    calidad: 0-5, donde 5 = respuesta perfecta.
    """
    calidad = max(0, min(5, calidad))
    if calidad < 3:
        nuevo_intervalo = 1
    elif intervalo_actual_dias <= 1:
        nuevo_intervalo = 6
    else:
        nuevo_intervalo = round(intervalo_actual_dias * factor_facilidad)

    nuevo_ef = factor_facilidad + (0.1 - (5 - calidad) * (0.08 + (5 - calidad) * 0.02))
    nuevo_ef = max(1.3, round(nuevo_ef, 2))
    due = datetime.now(timezone.utc) + timedelta(days=nuevo_intervalo)
    return {
        "algoritmo": "SM-2",
        "calidad": calidad,
        "nuevo_intervalo_dias": nuevo_intervalo,
        "factor_facilidad": nuevo_ef,
        "proximo_repaso_utc": due.date().isoformat(),
    }


@mcp.tool
def detectar_misconcepcion_y_feedback(respuesta_estudiante: str, objetivo: str = "loops") -> dict:
    """
    Detector en dos etapas: patrón de error + retroalimentación pedagógica.
    """
    r = respuesta_estudiante.lower()
    misconceptions = []
    if objetivo == "loops" and "while" in r and "condición" not in r and "condition" not in r:
        misconceptions.append("Uso de while sin explicar condición de parada.")
    if "=" in r and "==" not in r and objetivo in {"conditionals", "loops"}:
        misconceptions.append("Posible confusión entre asignación '=' y comparación '=='.")
    if "memor" in r or "copiar" in r:
        misconceptions.append("Estrategia superficial: memorización sin transferencia.")

    return {
        "objetivo": objetivo,
        "misconcepciones": misconceptions or ["No se detectó misconcepción crítica."],
        "feedback": (
            "Buen avance. Ahora explica la regla con tus palabras y prueba un ejemplo diferente."
            if not misconceptions else
            "Revisa el concepto señalado, corrige el ejemplo y justifica por qué la solución se detiene o compara correctamente."
        ),
        "siguiente_accion": "practica_guiada" if misconceptions else "subir_dificultad",
    }


# ---------------------------------------------------------------------------
# CHAPTER 15 — Collective Intelligence Agent
# ---------------------------------------------------------------------------

@mcp.tool
def consenso_multiagente(problema: str, propuestas: list[dict[str, Any]]) -> dict:
    """
    Motor de consenso ponderado. Cada propuesta debe incluir:
    {'agente': str, 'propuesta': str, 'confianza': float, 'critica': str opcional}
    """
    if not propuestas:
        return {"error": "Se requiere al menos una propuesta."}
    normalized = []
    for p in propuestas:
        conf = float(p.get("confianza", 0.5))
        conf = max(0.0, min(1.0, conf))
        critique_penalty = 0.08 if p.get("critica") else 0.0
        normalized.append({**p, "peso": round(max(0.0, conf - critique_penalty), 4)})
    total = sum(p["peso"] for p in normalized) or 1
    ranked = sorted(normalized, key=lambda p: p["peso"], reverse=True)
    sintesis = " | ".join([f"{p['agente']}: {p['propuesta']}" for p in ranked[:3]])
    return {
        "problema": problema,
        "proceso": "propose -> critique -> synthesize -> weighted_consensus",
        "ranking": [{**p, "peso_normalizado": round(p["peso"] / total, 4)} for p in ranked],
        "sintesis": sintesis,
        "decision": ranked[0]["propuesta"],
        "critic_rotation": "Activar un agente crítico adversarial en la siguiente ronda.",
    }


# ---------------------------------------------------------------------------
# RESOURCES
# ---------------------------------------------------------------------------

@mcp.resource("chapter14://legal-kb")
def legal_kb() -> list[dict]:
    """Knowledge base legal local usada por el Legal Intelligence Agent."""
    return LEGAL_KB


@mcp.resource("chapter15://curriculum")
def curriculum() -> dict:
    """Currículo DAG simplificado para el Education Intelligence Agent."""
    return COURRICULUM


@mcp.resource("server://status")
def server_status() -> dict:
    """Estado actual del servidor MCP."""
    return {
        "server": "Chapter 14-15 MCP Agent Server",
        "utc": datetime.now(timezone.utc).isoformat(),
        "tools": [
            "evaluar_riesgo_financiero",
            "generar_plan_financiero_supervisado",
            "buscar_precedentes_legales",
            "analizar_contrato",
            "verificar_citas_legales",
            "diagnostico_adaptativo",
            "actualizar_mastery_bkt",
            "programar_repaso_sm2",
            "detectar_misconcepcion_y_feedback",
            "consenso_multiagente",
        ],
    }


# ---------------------------------------------------------------------------
# PROMPTS
# ---------------------------------------------------------------------------

@mcp.prompt
def prompt_analista_financiero(tickers: str, tolerancia: str = "media") -> str:
    """Prompt para análisis financiero supervisado con compliance gate."""
    return f"""
Actúa como supervisor de agentes financieros regulados.
1. Usa generar_plan_financiero_supervisado con tickers={tickers} y tolerancia_cliente={tolerancia}.
2. Resume Market Data, Financial Analysis y Compliance Gate.
3. Si un activo queda bloqueado, explica por qué sin recomendar inversión.
4. Cierra con advertencia educativa: no es asesoría financiera personalizada.
"""


@mcp.prompt
def prompt_investigacion_legal(consulta: str) -> str:
    """Prompt para investigación legal con verificación de citas."""
    return f"""
Actúa como Legal Intelligence Agent.
Consulta: {consulta}
1. Extrae el issue legal.
2. Usa buscar_precedentes_legales.
3. Sintetiza reglas y límites.
4. Usa verificar_citas_legales si hay citas.
5. Advierte que debe validarse con asesor legal local.
"""


@mcp.prompt
def prompt_tutor_adaptativo(objetivo: str) -> str:
    """Prompt para tutor adaptativo basado en mastery, BKT y ZPD."""
    return f"""
Actúa como Education Intelligence Agent para el objetivo: {objetivo}.
1. Diagnostica dominio probable.
2. Usa BKT si hay una respuesta evaluable.
3. Detecta misconcepciones y genera feedback breve.
4. Recomienda el siguiente paso en la zona de desarrollo próximo.
"""


@mcp.prompt
def prompt_consenso(problema: str) -> str:
    """Prompt para colaboración multiagente con consenso ponderado."""
    return f"""
Actúa como Collective Intelligence Agent.
Problema: {problema}
Organiza tres agentes: proponente, crítico y sintetizador.
Usa consenso_multiagente para ponderar propuestas y generar una decisión final.
"""


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8001)
