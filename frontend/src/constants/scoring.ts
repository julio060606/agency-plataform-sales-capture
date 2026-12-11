export type CurrencyCode = "PEN" | "USD";
export type ProjectType = "landing" | "software";
export type LeadStatus =
  | "Nuevo"
  | "Calificado"
  | "Propuesta"
  | "Cerrado"
  | "Descartado";
export type PriorityLevel = "alta" | "media" | "baja";

export const BUDGET_RANGES: Record<CurrencyCode, readonly string[]> = {
  PEN: [
    "< S/ 1,500",
    "S/ 1,500 - S/ 5,000",
    "S/ 5,000 - S/ 15,000",
    "> S/ 15,000",
  ],
  USD: [
    "< $400 USD",
    "$400 - $1,350 USD",
    "$1,350 - $4,000 USD",
    "> $4,000 USD",
  ],
};

export const TIMELINE_OPTIONS: readonly string[] = [
  "Urgente (< 2 semanas)",
  "1-2 meses",
  "3+ meses / Flexible",
];

export const LEAD_STATUSES: readonly LeadStatus[] = [
  "Nuevo",
  "Calificado",
  "Propuesta",
  "Cerrado",
  "Descartado",
];

export const FILTER_OPTIONS: readonly ("Todos" | LeadStatus)[] = [
  "Todos",
  ...LEAD_STATUSES,
];

export const NEXT_LOGICAL_STATUS: Record<LeadStatus, LeadStatus> = {
  Nuevo: "Calificado",
  Calificado: "Propuesta",
  Propuesta: "Cerrado",
  Cerrado: "Cerrado",
  Descartado: "Nuevo",
};

export const STATUS_BADGE_CLASSES: Record<LeadStatus, string> = {
  Nuevo: "bg-sky-100 text-sky-800 border border-sky-200",
  Calificado: "bg-indigo-100 text-indigo-800 border border-indigo-200",
  Propuesta: "bg-amber-100 text-amber-800 border border-amber-200",
  Cerrado: "bg-emerald-100 text-emerald-800 border border-emerald-200",
  Descartado: "bg-rose-100 text-rose-800 border border-rose-200",
};

export const PRIORITY_BADGE_CLASSES: Record<PriorityLevel, string> = {
  alta: "bg-emerald-100 text-emerald-800",
  media: "bg-amber-100 text-amber-800",
  baja: "bg-slate-100 text-slate-700",
};

export const BLUEPRINT_FILE_ORDER = [
  "01_alcance_mvp.md",
  "02_sitemap_y_flujos.md",
  "03_design_tokens.json",
  "04_engram_seed.md",
] as const;

export type BlueprintFilename = (typeof BLUEPRINT_FILE_ORDER)[number];
