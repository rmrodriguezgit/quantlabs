type AppItem = {
  name: string;
  href: string;
  group: string;
  description: string;
  symbol: string;
};
export const apps: AppItem[] = [
  {
    name: "Quant AI",
    href: "/ai/",
    group: "Inteligencia artificial",
    description: "Qwen y LAYA en el servidor NVIDIA T4.",
    symbol: "✦",
  },
  {
    name: "Agent Harness",
    href: "/dashboard/harness/",
    group: "Inteligencia artificial",
    description: "Ejecución y seguimiento de tareas con agentes.",
    symbol: "H",
  },
  {
    name: "AI Loops",
    href: "/dashboard/harness/loops/",
    group: "Inteligencia artificial",
    description: "Flujos recurrentes y evaluación de ejecuciones.",
    symbol: "↻",
  },
  {
    name: "Catálogo de agentes",
    href: "/dashboard/agents/",
    group: "Inteligencia artificial",
    description: "Roles y capacidades de los agentes disponibles.",
    symbol: "A",
  },
  {
    name: "OCEAN",
    href: "/dashboard/ocean/",
    group: "Inteligencia artificial",
    description: "Procesos de investigación y razonamiento.",
    symbol: "O",
  },
  {
    name: "LLM Local",
    href: "/llm/",
    group: "Inteligencia artificial",
    description: "Interfaz existente de modelos del servidor.",
    symbol: "L",
  },
  {
    name: "Polymarket",
    href: "/dashboard/polymarket/",
    group: "Finanzas",
    description: "Mercados, señales y actividad de Polymarket.",
    symbol: "P",
  },
  {
    name: "Validación",
    href: "/dashboard/validation/",
    group: "Finanzas",
    description: "Evidencia y controles de las operaciones.",
    symbol: "✓",
  },
  {
    name: "BitAxe",
    href: "/dashboard/bitaxe/",
    group: "Finanzas",
    description: "Monitor del equipo de minería.",
    symbol: "B",
  },
  {
    name: "Documentos",
    href: "/dashboard/documents/",
    group: "Investigación",
    description: "Análisis y organización de documentos.",
    symbol: "D",
  },
  {
    name: "Research Notebook",
    href: "/research/",
    group: "Investigación",
    description: "Fuentes, notas y cuadernos de investigación.",
    symbol: "R",
  },
  {
    name: "Jupyter Diario",
    href: "/jupyter/",
    group: "Investigación",
    description: "Cuadernos y experimentos de trabajo diario.",
    symbol: "J",
  },
  {
    name: "Jupyter GPU",
    href: "/jupyter-gpu/",
    group: "Investigación",
    description: "Entorno de cuadernos con aceleración GPU.",
    symbol: "G",
  },
  {
    name: "ESCOLA",
    href: "/dashboard/escola/",
    group: "Gestión",
    description: "Herramientas de gestión académica.",
    symbol: "E",
  },
  {
    name: "BUHO Legal",
    href: "/dashboard/buho/",
    group: "Gestión",
    description: "Investigación y análisis jurídico.",
    symbol: "B",
  },
  {
    name: "ECC",
    href: "/dashboard/ecc/",
    group: "Gestión",
    description: "Centro de herramientas ECC.",
    symbol: "E",
  },
  {
    name: "Odoo ERP",
    href: "/odoo",
    group: "Gestión",
    description: "Administración y recursos empresariales.",
    symbol: "O",
  },
  {
    name: "API QuantLab",
    href: "/dashboard/api/",
    group: "Infraestructura",
    description: "Acceso a servicios y documentación de la API.",
    symbol: "⌘",
  },
  {
    name: "Harness CasaOS",
    href: "/dashboard/harness-casaos/",
    group: "Infraestructura",
    description: "Panel de operaciones del entorno Harness.",
    symbol: "C",
  },
  {
    name: "CasaOS Ops",
    href: "/ops/",
    group: "Infraestructura",
    description: "Administración de servicios y aplicaciones.",
    symbol: "S",
  },
];
export const adminApps: AppItem[] = [
  {
    name: "Estado del servidor",
    href: "/dashboard/system/",
    group: "Infraestructura",
    description: "Infraestructura, energía y servicios del servidor.",
    symbol: "S",
  },
];
