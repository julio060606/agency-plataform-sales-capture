import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { createLead, type Lead } from "../api/client";
import {
  BUDGET_RANGES,
  PRIORITY_BADGE_CLASSES,
  TIMELINE_OPTIONS,
  type CurrencyCode,
  type ProjectType,
} from "../constants/scoring";

type UiState = "disponible" | "cargando" | "exito" | "error";

export function LeadCapturePage() {
  const [nombre, setNombre] = useState("");
  const [empresa, setEmpresa] = useState("");
  const [tipoProyecto, setTipoProyecto] = useState<ProjectType>("landing");
  const [moneda, setMoneda] = useState<CurrencyCode>("PEN");
  const [rangoPresupuesto, setRangoPresupuesto] = useState<string>(
    BUDGET_RANGES.PEN[0]
  );
  const [plazo, setPlazo] = useState<string>(TIMELINE_OPTIONS[1]);
  const [descripcion, setDescripcion] = useState("");
  const [contacto, setContacto] = useState("");

  const [uiState, setUiState] = useState<UiState>("disponible");
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [createdLead, setCreatedLead] = useState<Lead | null>(null);

  function handleCurrencyChange(nextCurrency: CurrencyCode) {
    setMoneda(nextCurrency);
    setRangoPresupuesto(BUDGET_RANGES[nextCurrency][0]);
  }

  function handleResetForm() {
    setNombre("");
    setEmpresa("");
    setTipoProyecto("landing");
    setMoneda("PEN");
    setRangoPresupuesto(BUDGET_RANGES.PEN[0]);
    setPlazo(TIMELINE_OPTIONS[1]);
    setDescripcion("");
    setContacto("");
    setCreatedLead(null);
    setErrorMessage("");
    setUiState("disponible");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage("");
    setUiState("cargando");

    try {
      const response = await createLead({
        nombre,
        empresa,
        tipo_proyecto: tipoProyecto,
        moneda,
        rango_presupuesto: rangoPresupuesto,
        plazo,
        descripcion,
        contacto,
      });
      setCreatedLead(response.lead);
      setUiState("exito");
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "No se pudo enviar tu solicitud. Intenta nuevamente."
      );
      setUiState("error");
    }
  }

  const descLength = descripcion.trim().length;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <span className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
          Módulo 0 · Captación y Calificación
        </span>
        <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Cuéntanos sobre tu proyecto
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Completa este brief para calcular prioridad, validar presupuesto y
          agendar una sesión de alcance.
        </p>
      </div>

      {uiState === "exito" && createdLead && (
        <section
          aria-label="Solicitud registrada"
          className="rounded-2xl border border-emerald-200 bg-emerald-50 p-6 shadow-sm"
        >
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-600 font-bold text-white">
              ✓
            </div>
            <div className="min-w-0 flex-1 space-y-3">
              <h2 className="text-lg font-semibold text-emerald-900">
                ¡Solicitud registrada con éxito!
              </h2>
              <p className="text-sm text-emerald-800">
                Lead #{createdLead.id} ({createdLead.nombre} —{" "}
                {createdLead.empresa}) registrado en moneda{" "}
                <strong>{createdLead.moneda}</strong> (
                {createdLead.rango_presupuesto}).
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-emerald-900 border border-emerald-200">
                  Puntaje: {createdLead.puntaje}/100
                </span>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    PRIORITY_BADGE_CLASSES[createdLead.nivel_prioridad]
                  }`}
                >
                  Prioridad {createdLead.nivel_prioridad}
                </span>
              </div>
              <div className="flex flex-wrap gap-3 pt-1">
                <button
                  type="button"
                  onClick={handleResetForm}
                  className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
                >
                  Enviar otro proyecto
                </button>
                <Link
                  to="/admin/leads"
                  className="rounded-lg border border-emerald-300 bg-white px-4 py-2 text-sm font-medium text-emerald-900 hover:bg-emerald-100"
                >
                  Ver en Bandeja Comercial
                </Link>
              </div>
            </div>
          </div>
        </section>
      )}

      {uiState === "error" && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-900"
        >
          <div>
            <h2 className="text-sm font-semibold">
              No pudimos registrar tu solicitud
            </h2>
            <p className="mt-1 text-sm text-rose-800">{errorMessage}</p>
          </div>
          <button
            type="button"
            onClick={() => setUiState("disponible")}
            className="rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100"
          >
            Reintentar
          </button>
        </div>
      )}

      {uiState !== "exito" && (
        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8"
        >
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div>
              <label
                htmlFor="nombre"
                className="block text-sm font-medium text-slate-700"
              >
                Nombre completo *
              </label>
              <input
                id="nombre"
                name="nombre"
                type="text"
                required
                value={nombre}
                onChange={(e) => setNombre(e.target.value)}
                placeholder="Ej. Ana Torres"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />
            </div>

            <div>
              <label
                htmlFor="empresa"
                className="block text-sm font-medium text-slate-700"
              >
                Empresa o negocio *
              </label>
              <input
                id="empresa"
                name="empresa"
                type="text"
                required
                value={empresa}
                onChange={(e) => setEmpresa(e.target.value)}
                placeholder="Ej. Clínica Norte"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div>
              <label
                htmlFor="tipo_proyecto"
                className="block text-sm font-medium text-slate-700"
              >
                Tipo de proyecto *
              </label>
              <select
                id="tipo_proyecto"
                name="tipo_proyecto"
                value={tipoProyecto}
                onChange={(e) => setTipoProyecto(e.target.value as ProjectType)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="landing">Landing page de conversión</option>
                <option value="software">Software / plataforma a medida</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="contacto"
                className="block text-sm font-medium text-slate-700"
              >
                WhatsApp o email *
              </label>
              <input
                id="contacto"
                name="contacto"
                type="text"
                required
                value={contacto}
                onChange={(e) => setContacto(e.target.value)}
                placeholder="Ej. +51 999 888 777 o correo@empresa.com"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
            <div>
              <label
                htmlFor="moneda"
                className="block text-sm font-medium text-slate-700"
              >
                Moneda *
              </label>
              <select
                id="moneda"
                name="moneda"
                value={moneda}
                onChange={(e) =>
                  handleCurrencyChange(e.target.value as CurrencyCode)
                }
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="PEN">PEN (S/)</option>
                <option value="USD">USD ($)</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <label
                htmlFor="rango_presupuesto"
                className="block text-sm font-medium text-slate-700"
              >
                Rango de presupuesto *
              </label>
              <select
                id="rango_presupuesto"
                name="rango_presupuesto"
                value={rangoPresupuesto}
                onChange={(e) => setRangoPresupuesto(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                {BUDGET_RANGES[moneda].map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="plazo"
              className="block text-sm font-medium text-slate-700"
            >
              Plazo deseado *
            </label>
            <select
              id="plazo"
              name="plazo"
              value={plazo}
              onChange={(e) => setPlazo(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            >
              {TIMELINE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label
                htmlFor="descripcion"
                className="block text-sm font-medium text-slate-700"
              >
                Descripción del proyecto *
              </label>
              <span className="text-xs text-slate-500">
                {descLength} caracteres (80+ recomendados)
              </span>
            </div>
            <textarea
              id="descripcion"
              name="descripcion"
              rows={4}
              required
              value={descripcion}
              onChange={(e) => setDescripcion(e.target.value)}
              placeholder="Describe objetivo principal, usuarios, funcionalidades clave o integraciones necesarias..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            />
          </div>

          <div className="flex flex-col gap-3 pt-2 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-slate-500">
              Evaluación comercial automática en PEN o USD.
            </p>
            <button
              type="submit"
              disabled={uiState === "cargando"}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {uiState === "cargando" && (
                <span
                  aria-hidden="true"
                  className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"
                />
              )}
              <span>
                {uiState === "cargando" ? "Enviando..." : "Enviar solicitud"}
              </span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
