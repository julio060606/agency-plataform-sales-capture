import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  downloadLeadBrief,
  generateBlueprintFromLead,
  generateLeadDraft,
  getLeadDetail,
  listLeads,
  patchLeadStatus,
  type DraftResponse,
  type LeadListItem,
  type LeadStatusHistoryItem,
} from "../api/client";
import {
  FILTER_OPTIONS,
  LEAD_STATUSES,
  NEXT_LOGICAL_STATUS,
  PRIORITY_BADGE_CLASSES,
  STATUS_BADGE_CLASSES,
  type LeadStatus,
} from "../constants/scoring";

type FetchState = "cargando" | "exito" | "error";

export function AdminLeadsPage() {
  const navigate = useNavigate();
  const [selectedEstado, setSelectedEstado] = useState<"Todos" | LeadStatus>(
    "Todos"
  );
  const [leads, setLeads] = useState<LeadListItem[]>([]);
  const [fetchState, setFetchState] = useState<FetchState>("cargando");
  const [fetchError, setFetchError] = useState<string>("");

  // Modal de cambio de estado con justificación obligatoria
  const [modalLead, setModalLead] = useState<LeadListItem | null>(null);
  const [modalNextEstado, setModalNextEstado] =
    useState<LeadStatus>("Calificado");
  const [modalJustificacion, setModalJustificacion] = useState<string>("");
  const [modalStatus, setModalStatus] = useState<
    "disponible" | "cargando" | "error"
  >("disponible");
  const [modalError, setModalError] = useState<string>("");

  // Acordeón Borrador IA por lead
  const [draftOpen, setDraftOpen] = useState<Record<number, boolean>>({});
  const [draftMeta, setDraftMeta] = useState<Record<number, DraftResponse>>({});
  const [draftLoading, setDraftLoading] = useState<Record<number, boolean>>({});

  // Sección replegable de historial por lead
  const [historyOpen, setHistoryOpen] = useState<Record<number, boolean>>({});
  const [historyLoading, setHistoryLoading] = useState<Record<number, boolean>>(
    {}
  );
  const [historyItems, setHistoryItems] = useState<
    Record<number, LeadStatusHistoryItem[]>
  >({});
  const [historyError, setHistoryError] = useState<Record<number, string>>({});

  // Acciones por tarjeta (brief / blueprint / errores)
  const [blueprintLoading, setBlueprintLoading] = useState<
    Record<number, boolean>
  >({});
  const [briefLoading, setBriefLoading] = useState<Record<number, boolean>>({});
  const [cardError, setCardError] = useState<Record<number, string>>({});

  const loadLeads = useCallback(async (estadoFilter: "Todos" | LeadStatus) => {
    setFetchState("cargando");
    setFetchError("");
    try {
      const res = await listLeads(estadoFilter);
      setLeads(res.items);
      setFetchState("exito");
    } catch (err) {
      setFetchError(
        err instanceof Error ? err.message : "Error al cargar leads."
      );
      setFetchState("error");
    }
  }, []);

  useEffect(() => {
    void loadLeads(selectedEstado);
  }, [loadLeads, selectedEstado]);

  function openStatusModal(lead: LeadListItem) {
    setModalLead(lead);
    setModalNextEstado(NEXT_LOGICAL_STATUS[lead.estado]);
    setModalJustificacion("");
    setModalStatus("disponible");
    setModalError("");
  }

  function closeStatusModal() {
    if (modalStatus === "cargando") return;
    setModalLead(null);
    setModalError("");
  }

  async function handleStatusSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!modalLead) return;

    const cleanedJustificacion = modalJustificacion.trim();
    if (!cleanedJustificacion) {
      setModalStatus("error");
      setModalError("La justificación es obligatoria para cambiar de estado.");
      return;
    }

    setModalStatus("cargando");
    setModalError("");
    try {
      const res = await patchLeadStatus(modalLead.id, {
        estado: modalNextEstado,
        justificacion: cleanedJustificacion,
      });
      setHistoryItems((prev) => {
        const existing = prev[modalLead.id];
        if (!existing) return prev;
        return {
          ...prev,
          [modalLead.id]: [res.history_entry, ...existing],
        };
      });
      setModalLead(null);
      setModalStatus("disponible");
      await loadLeads(selectedEstado);
    } catch (err) {
      setModalStatus("error");
      setModalError(
        err instanceof Error ? err.message : "No se pudo actualizar el estado."
      );
    }
  }

  async function handleGenerateDraft(lead: LeadListItem) {
    setCardError((prev) => ({ ...prev, [lead.id]: "" }));
    setDraftLoading((prev) => ({ ...prev, [lead.id]: true }));
    try {
      const res = await generateLeadDraft(lead.id);
      setDraftMeta((prev) => ({ ...prev, [lead.id]: res }));
      setDraftOpen((prev) => ({ ...prev, [lead.id]: true }));
      setLeads((prev) =>
        prev.map((item) =>
          item.id === lead.id
            ? { ...item, borrador_respuesta: res.draft }
            : item
        )
      );
    } catch (err) {
      setCardError((prev) => ({
        ...prev,
        [lead.id]:
          err instanceof Error
            ? err.message
            : "Error al generar borrador de respuesta.",
      }));
    } finally {
      setDraftLoading((prev) => ({ ...prev, [lead.id]: false }));
    }
  }

  async function handleToggleHistory(leadId: number) {
    const currentlyOpen = Boolean(historyOpen[leadId]);
    if (currentlyOpen) {
      setHistoryOpen((prev) => ({ ...prev, [leadId]: false }));
      return;
    }
    setHistoryOpen((prev) => ({ ...prev, [leadId]: true }));
    setHistoryLoading((prev) => ({ ...prev, [leadId]: true }));
    setHistoryError((prev) => ({ ...prev, [leadId]: "" }));
    try {
      const detail = await getLeadDetail(leadId);
      setHistoryItems((prev) => ({ ...prev, [leadId]: detail.status_history }));
    } catch (err) {
      setHistoryError((prev) => ({
        ...prev,
        [leadId]:
          err instanceof Error
            ? err.message
            : "No se pudo cargar el historial de cambios.",
      }));
    } finally {
      setHistoryLoading((prev) => ({ ...prev, [leadId]: false }));
    }
  }

  async function handleExportBrief(leadId: number) {
    setCardError((prev) => ({ ...prev, [leadId]: "" }));
    setBriefLoading((prev) => ({ ...prev, [leadId]: true }));
    try {
      await downloadLeadBrief(leadId);
    } catch (err) {
      setCardError((prev) => ({
        ...prev,
        [leadId]:
          err instanceof Error
            ? err.message
            : "No se pudo descargar input_brief.md.",
      }));
    } finally {
      setBriefLoading((prev) => ({ ...prev, [leadId]: false }));
    }
  }

  async function handleGenerateBlueprint(leadId: number) {
    setCardError((prev) => ({ ...prev, [leadId]: "" }));
    setBlueprintLoading((prev) => ({ ...prev, [leadId]: true }));
    try {
      const res = await generateBlueprintFromLead(leadId);
      navigate(`/admin/blueprints/${res.run.slug_cliente}`);
    } catch (err) {
      setCardError((prev) => ({
        ...prev,
        [leadId]:
          err instanceof Error ? err.message : "No se pudo generar Blueprint.",
      }));
      setBlueprintLoading((prev) => ({ ...prev, [leadId]: false }));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <span className="inline-flex items-center rounded-full bg-slate-200 px-3 py-1 text-xs font-medium text-slate-700">
            Módulo 0 · Gestión HITL
          </span>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
            Bandeja Comercial
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Filtra en SPA por estado, registra transiciones justificadas, genera
            borradores IA y lanza Blueprints.
          </p>
        </div>
        <Link
          to="/"
          className="inline-flex items-center justify-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          + Nuevo Lead
        </Link>
      </div>

      {/* Filtros SPA sin ensuciar window.history */}
      <div
        role="group"
        aria-label="Filtrar leads por estado"
        className="flex flex-wrap items-center gap-2"
      >
        {FILTER_OPTIONS.map((opt) => {
          const active = selectedEstado === opt;
          return (
            <button
              key={opt}
              type="button"
              aria-pressed={active}
              onClick={() => setSelectedEstado(opt)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                active
                  ? "bg-slate-900 text-white"
                  : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              {opt}
            </button>
          );
        })}
      </div>

      {fetchState === "cargando" && (
        <div
          role="status"
          className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600"
        >
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
          <span>Cargando leads...</span>
        </div>
      )}

      {fetchState === "error" && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-5 text-rose-900"
        >
          <div>
            <h2 className="text-sm font-semibold">
              No pudimos cargar la bandeja comercial
            </h2>
            <p className="mt-1 text-sm text-rose-800">{fetchError}</p>
          </div>
          <button
            type="button"
            onClick={() => void loadLeads(selectedEstado)}
            className="rounded-lg border border-rose-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100"
          >
            Reintentar
          </button>
        </div>
      )}

      {fetchState === "exito" && leads.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-sm font-medium text-slate-700">
            No hay leads registrados para el filtro "{selectedEstado}".
          </p>
          <Link
            to="/"
            className="mt-3 inline-block text-sm font-semibold text-indigo-600 hover:text-indigo-700"
          >
            Registrar primer lead →
          </Link>
        </div>
      )}

      {fetchState === "exito" && leads.length > 0 && (
        <div className="space-y-4">
          {leads.map((lead) => {
            const isDraftOpen = Boolean(draftOpen[lead.id]);
            const draftInfo = draftMeta[lead.id];
            const hasDraft = Boolean(
              draftInfo?.draft || lead.borrador_respuesta
            );
            const isHistoryOpen = Boolean(historyOpen[lead.id]);

            return (
              <article
                key={lead.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-semibold text-slate-400">
                        #{lead.id}
                      </span>
                      <h2 className="break-words text-lg font-semibold text-slate-900">
                        {lead.nombre} · {lead.empresa}
                      </h2>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          PRIORITY_BADGE_CLASSES[lead.nivel_prioridad]
                        }`}
                      >
                        Prioridad {lead.nivel_prioridad} ({lead.puntaje}/100)
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          STATUS_BADGE_CLASSES[lead.estado]
                        }`}
                      >
                        {lead.estado}
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600">
                      <span>
                        <strong>Proyecto:</strong> {lead.tipo_proyecto}
                      </span>
                      <span>
                        <strong>Moneda:</strong> {lead.moneda}
                      </span>
                      <span>
                        <strong>Presupuesto:</strong> {lead.rango_presupuesto}
                      </span>
                      <span>
                        <strong>Plazo:</strong> {lead.plazo}
                      </span>
                      <span>
                        <strong>Contacto:</strong> {lead.contacto}
                      </span>
                    </div>

                    <p className="break-words text-sm text-slate-700">
                      {lead.descripcion}
                    </p>

                    {lead.last_status_change && (
                      <p className="text-xs text-slate-500">
                        Último cambio:{" "}
                        <strong>
                          {lead.last_status_change.estado_anterior} →{" "}
                          {lead.last_status_change.estado_nuevo}
                        </strong>{" "}
                        ({lead.last_status_change.justificacion})
                      </p>
                    )}
                  </div>

                  <div className="flex shrink-0 flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => openStatusModal(lead)}
                      className="rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
                    >
                      Avanzar / Cambiar estado
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(draftLoading[lead.id])}
                      onClick={() => void handleGenerateDraft(lead)}
                      className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {draftLoading[lead.id]
                        ? "Generando..."
                        : "Generar borrador IA"}
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(blueprintLoading[lead.id])}
                      onClick={() => void handleGenerateBlueprint(lead.id)}
                      className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {blueprintLoading[lead.id]
                        ? "Generando Blueprint..."
                        : "Generar Blueprint"}
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(briefLoading[lead.id])}
                      onClick={() => void handleExportBrief(lead.id)}
                      className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60"
                    >
                      {briefLoading[lead.id]
                        ? "Descargando..."
                        : "Exportar input_brief.md"}
                    </button>
                  </div>
                </div>

                {/* Controles de acordeones */}
                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                  {hasDraft && (
                    <button
                      type="button"
                      aria-expanded={isDraftOpen}
                      onClick={() =>
                        setDraftOpen((prev) => ({
                          ...prev,
                          [lead.id]: !isDraftOpen,
                        }))
                      }
                      className="rounded-md bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
                    >
                      {isDraftOpen
                        ? "Ocultar Borrador IA"
                        : "Ver Borrador IA"}
                    </button>
                  )}

                  <button
                    type="button"
                    aria-expanded={isHistoryOpen}
                    onClick={() => void handleToggleHistory(lead.id)}
                    className="rounded-md bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
                  >
                    {isHistoryOpen
                      ? `Ocultar historial (${lead.status_history_count})`
                      : `Historial de cambios (${lead.status_history_count})`}
                  </button>
                </div>

                {/* Acordeón replegable de Borrador IA */}
                {hasDraft && isDraftOpen && (
                  <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                        Borrador de respuesta
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          draftInfo?.mode === "fallback"
                            ? "bg-amber-100 text-amber-800"
                            : draftInfo?.mode === "llm"
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-slate-200 text-slate-700"
                        }`}
                      >
                        {draftInfo?.mode === "fallback"
                          ? "Fallback controlado"
                          : draftInfo?.mode === "llm"
                            ? `IA (${draftInfo.model})`
                            : "Guardado"}
                      </span>
                    </div>

                    {draftInfo?.mode === "fallback" && draftInfo.reason && (
                      <p className="mb-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
                        {draftInfo.reason}
                      </p>
                    )}

                    <pre className="whitespace-pre-wrap break-words font-sans text-sm text-slate-800">
                      {draftInfo?.draft ?? lead.borrador_respuesta ?? ""}
                    </pre>
                  </div>
                )}

                {/* Sección replegable de historial de cambios */}
                {isHistoryOpen && (
                  <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                      Historial de cambios de estado
                    </h3>
                    {historyLoading[lead.id] && (
                      <p className="mt-2 text-xs text-slate-500">
                        Cargando historial...
                      </p>
                    )}
                    {historyError[lead.id] && (
                      <p className="mt-2 text-xs text-rose-700">
                        {historyError[lead.id]}
                      </p>
                    )}
                    {!historyLoading[lead.id] &&
                      !historyError[lead.id] &&
                      (historyItems[lead.id]?.length ?? 0) === 0 && (
                        <p className="mt-2 text-xs text-slate-500">
                          Aún no hay cambios de estado registrados para este
                          lead.
                        </p>
                      )}
                    {!historyLoading[lead.id] &&
                      (historyItems[lead.id]?.length ?? 0) > 0 && (
                        <ul className="mt-3 space-y-2">
                          {historyItems[lead.id].map((entry) => (
                            <li
                              key={entry.id}
                              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-semibold text-slate-800">
                                  {entry.estado_anterior} →{" "}
                                  {entry.estado_nuevo}
                                </span>
                                <span className="text-slate-400">
                                  {entry.created_at}
                                </span>
                              </div>
                              <p className="mt-1 text-slate-600">
                                {entry.justificacion}
                              </p>
                            </li>
                          ))}
                        </ul>
                      )}
                  </div>
                )}

                {cardError[lead.id] && (
                  <div
                    role="alert"
                    className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
                  >
                    {cardError[lead.id]}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}

      {/* Modal obligatorio de cambio de estado */}
      {modalLead && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="status-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <h2
              id="status-modal-title"
              className="text-lg font-semibold text-slate-900"
            >
              Cambiar estado · {modalLead.nombre}
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Estado actual: <strong>{modalLead.estado}</strong>. Se requiere una
              justificación para registrar la auditoría.
            </p>

            <form onSubmit={handleStatusSubmit} className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="modal-estado-select"
                  className="block text-sm font-medium text-slate-700"
                >
                  Nuevo estado *
                </label>
                <select
                  id="modal-estado-select"
                  value={modalNextEstado}
                  onChange={(e) =>
                    setModalNextEstado(e.target.value as LeadStatus)
                  }
                  className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
                >
                  {LEAD_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="modal-justificacion"
                  className="block text-sm font-medium text-slate-700"
                >
                  Justificación del cambio *
                </label>
                <textarea
                  id="modal-justificacion"
                  rows={3}
                  value={modalJustificacion}
                  onChange={(e) => setModalJustificacion(e.target.value)}
                  placeholder="Ej. Presupuesto validado en llamada de descubrimiento."
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
                />
              </div>

              {modalStatus === "error" && modalError && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
                >
                  {modalError}
                </div>
              )}

              <div className="flex flex-wrap justify-end gap-2 pt-1">
                <button
                  type="button"
                  disabled={modalStatus === "cargando"}
                  onClick={closeStatusModal}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={modalStatus === "cargando"}
                  className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {modalStatus === "cargando"
                    ? "Guardando..."
                    : "Confirmar cambio"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
