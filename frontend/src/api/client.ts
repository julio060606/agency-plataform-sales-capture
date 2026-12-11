import type {
  CurrencyCode,
  LeadStatus,
  PriorityLevel,
  ProjectType,
} from "../constants/scoring";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(
  /\/+$/,
  ""
);

function buildUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}

export interface LeadStatusHistoryItem {
  id: number;
  lead_id: number;
  estado_anterior: string;
  estado_nuevo: string;
  justificacion: string;
  created_at: string;
}

export interface Lead {
  id: number;
  nombre: string;
  empresa: string;
  tipo_proyecto: ProjectType;
  moneda: CurrencyCode;
  rango_presupuesto: string;
  plazo: string;
  descripcion: string;
  contacto: string;
  puntaje: number;
  nivel_prioridad: PriorityLevel;
  estado: LeadStatus;
  borrador_respuesta: string | null;
  created_at: string;
  updated_at: string;
}

export interface LeadListItem extends Lead {
  last_status_change: LeadStatusHistoryItem | null;
  status_history_count: number;
}

export interface LeadDetail extends Lead {
  status_history: LeadStatusHistoryItem[];
}

export interface CreateLeadPayload {
  nombre: string;
  empresa: string;
  tipo_proyecto: ProjectType;
  moneda: CurrencyCode;
  rango_presupuesto: string;
  plazo: string;
  descripcion: string;
  contacto: string;
}

export interface CreateLeadResponse {
  status: string;
  lead: Lead;
  webhook_sent: boolean;
}

export interface DraftResponse {
  status: string;
  lead_id: number;
  draft: string;
  mode: "llm" | "fallback";
  provider: string;
  model: string;
  reason: string | null;
}

export interface BlueprintRun {
  id: number;
  slug_cliente: string;
  lead_id: number | null;
  fuente_tipo: "lead" | "upload" | "paste";
  archivo_origen: string;
  output_dir: string;
  mode: "llm" | "fallback";
  reason: string | null;
  created_at: string;
}

export interface BlueprintGenerationResponse {
  status: string;
  run: BlueprintRun;
  files: Record<string, string>;
  mode: "llm" | "fallback";
  reason: string | null;
}

export interface BlueprintDetailResponse {
  slug: string;
  run: BlueprintRun | null;
  files: Record<string, string>;
}

async function parseErrorMessage(resp: Response): Promise<string> {
  try {
    const data = await resp.json();
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      const first = data.detail[0];
      if (typeof first?.msg === "string") {
        return first.msg;
      }
    }
    if (typeof data?.message === "string" && data.message.trim()) {
      return data.message;
    }
  } catch {
    // Fallback to HTTP status text
  }
  return `Error HTTP ${resp.status}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(buildUrl(path), init);
  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  return (await resp.json()) as T;
}

export function parseContentDispositionFilename(
  header: string | null,
  fallback: string
): string {
  if (!header) {
    return fallback;
  }
  const utf8Match = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(header);
  if (utf8Match?.[1]) {
    const decoded = decodeURIComponent(utf8Match[1].trim().replace(/['"]/g, ""));
    const base = decoded.split(/[\\/]/).pop()?.trim();
    if (base) return base;
  }
  const simpleMatch = /filename\s*=\s*"?([^";]+)"?/i.exec(header);
  if (simpleMatch?.[1]) {
    const base = simpleMatch[1].trim().split(/[\\/]/).pop()?.trim();
    if (base) return base;
  }
  return fallback;
}

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

export function createLead(
  payload: CreateLeadPayload
): Promise<CreateLeadResponse> {
  return requestJson<CreateLeadResponse>("/api/v1/leads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function listLeads(
  estado?: string
): Promise<{ items: LeadListItem[]; total: number }> {
  const query =
    estado && estado !== "Todos"
      ? `?estado=${encodeURIComponent(estado)}`
      : "";
  return requestJson<{ items: LeadListItem[]; total: number }>(
    `/api/v1/leads${query}`
  );
}

export function getLeadDetail(leadId: number): Promise<LeadDetail> {
  return requestJson<LeadDetail>(`/api/v1/leads/${leadId}`);
}

export function patchLeadStatus(
  leadId: number,
  payload: { estado: LeadStatus; justificacion: string }
): Promise<{
  status: string;
  lead: Lead;
  history_entry: LeadStatusHistoryItem;
}> {
  return requestJson(`/api/v1/leads/${leadId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function generateLeadDraft(leadId: number): Promise<DraftResponse> {
  return requestJson<DraftResponse>(`/api/v1/leads/${leadId}/draft`, {
    method: "POST",
  });
}

export async function downloadLeadBrief(leadId: number): Promise<string> {
  const resp = await fetch(buildUrl(`/api/v1/leads/${leadId}/brief`));
  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  const filename = parseContentDispositionFilename(
    resp.headers.get("content-disposition"),
    "input_brief.md"
  );
  const blob = await resp.blob();
  triggerBrowserDownload(blob, filename);
  return filename;
}

export function generateBlueprintFromLead(
  leadId: number
): Promise<BlueprintGenerationResponse> {
  return requestJson<BlueprintGenerationResponse>(
    `/api/v1/blueprints/from-lead/${leadId}`,
    { method: "POST" }
  );
}

export function listBlueprints(): Promise<{
  items: BlueprintRun[];
  total: number;
}> {
  return requestJson<{ items: BlueprintRun[]; total: number }>(
    "/api/v1/blueprints"
  );
}

export function generateBlueprintManual(
  formData: FormData
): Promise<BlueprintGenerationResponse> {
  return requestJson<BlueprintGenerationResponse>("/api/v1/blueprints/manual", {
    method: "POST",
    body: formData,
  });
}

export function getBlueprintDetail(
  slug: string
): Promise<BlueprintDetailResponse> {
  return requestJson<BlueprintDetailResponse>(
    `/api/v1/blueprints/${encodeURIComponent(slug)}`
  );
}

export function updateBlueprintTokens(
  slug: string,
  tokensJson: string
): Promise<{ status: string; slug: string; tokens: Record<string, unknown> }> {
  return requestJson(`/api/v1/blueprints/${encodeURIComponent(slug)}/tokens`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ tokens_json: tokensJson }),
  });
}

export async function downloadBlueprintZip(
  slug: string
): Promise<{ filename: string }> {
  const resp = await fetch(
    buildUrl(`/api/v1/blueprints/${encodeURIComponent(slug)}/download`)
  );
  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  const fallback = `${slug}_blueprint.zip`;
  const filename = parseContentDispositionFilename(
    resp.headers.get("content-disposition"),
    fallback
  );
  const blob = await resp.blob();
  triggerBrowserDownload(blob, filename);
  return { filename };
}
