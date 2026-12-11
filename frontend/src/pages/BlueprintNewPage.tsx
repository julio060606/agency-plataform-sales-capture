import { useCallback, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  generateBlueprintManual,
  listBlueprints,
  type BlueprintRun,
} from "../api/client";

type FormUiState = "disponible" | "cargando" | "exito" | "error";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

export function BlueprintNewPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [nombreCliente, setNombreCliente] = useState("");
  const [textoBrief, setTextoBrief] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [uiState, setUiState] = useState<FormUiState>("disponible");
  const [errorMessage, setErrorMessage] = useState("");

  const [runs, setRuns] = useState<BlueprintRun[]>([]);
  const [runsLoading, setRunsLoading] = useState(true);
  const [runsError, setRunsError] = useState("");

  const loadRuns = useCallback(async () => {
    setRunsLoading(true);
    setRunsError("");
    try {
      const res = await listBlueprints();
      setRuns(res.items);
    } catch (err) {
      setRunsError(
        err instanceof Error ? err.message : "No se pudo cargar el historial."
      );
    } finally {
      setRunsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRuns();
  }, [loadRuns]);

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
  }

  function handleClearFile() {
    setSelectedFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage("");
    setUiState("cargando");

    const formData = new FormData();
    formData.append("nombre_cliente", nombreCliente);
    formData.append("texto_brief", textoBrief);
    if (selectedFile) {
      formData.append("archivo", selectedFile);
    }

    try {
      const res = await generateBlueprintManual(formData);
      setUiState("exito");
      navigate(`/admin/blueprints/${res.run.slug_cliente}`);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "No se pudo generar el Blueprint."
      );
      setUiState("error");
    }
  }

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
      <section className="space-y-5 lg:col-span-2">
        <div>
          <span className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
            Módulo 2 · Brief-to-Blueprint (ADR-001)
          </span>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
            Subir Brief o Resumen de Reunión
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Acepta archivos{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">
              .md
            </code>
            ,{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">
              .txt
            </code>{" "}
            o{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">
              .json
            </code>
            , o texto pegado directamente.
          </p>
        </div>

        {uiState === "error" && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-900"
          >
            <div>
              <h2 className="text-sm font-semibold">
                Error al procesar el brief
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

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
        >
          <div>
            <label
              htmlFor="nombre_cliente"
              className="block text-sm font-medium text-slate-700"
            >
              Nombre del cliente / proyecto (opcional)
            </label>
            <input
              id="nombre_cliente"
              name="nombre_cliente"
              type="text"
              value={nombreCliente}
              onChange={(e) => setNombreCliente(e.target.value)}
              placeholder="Ej. Clínica Norte"
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            />
          </div>

          <div>
            <label
              htmlFor="archivo"
              className="block text-sm font-medium text-slate-700"
            >
              Subir archivo (.md, .txt, .json)
            </label>
            <input
              ref={fileInputRef}
              id="archivo"
              name="archivo"
              type="file"
              accept=".md,.txt,.json"
              onChange={handleFileChange}
              className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-indigo-700"
            />

            {selectedFile && (
              <div
                data-testid="attached-file-card"
                className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2.5"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-indigo-950">
                    {selectedFile.name}
                  </p>
                  <p className="text-xs text-indigo-700">
                    {formatBytes(selectedFile.size)}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleClearFile}
                  aria-label="Quitar archivo"
                  title="Quitar archivo"
                  className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-indigo-300 bg-white text-xs font-bold text-indigo-900 hover:bg-indigo-100"
                >
                  X
                </button>
              </div>
            )}
          </div>

          <div>
            <label
              htmlFor="texto_brief"
              className="block text-sm font-medium text-slate-700"
            >
              O pega aquí el brief / resumen de reunión
            </label>
            <textarea
              id="texto_brief"
              name="texto_brief"
              rows={7}
              value={textoBrief}
              onChange={(e) => setTextoBrief(e.target.value)}
              placeholder="Pega requerimientos, objetivos, presupuesto en PEN/USD o acuerdos clave..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <Link
              to="/admin/leads"
              className="text-xs font-medium text-slate-600 hover:text-slate-900"
            >
              ← Volver a Bandeja Comercial
            </Link>
            <button
              type="submit"
              disabled={uiState === "cargando"}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {uiState === "cargando" && (
                <span
                  aria-hidden="true"
                  className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"
                />
              )}
              <span>
                {uiState === "cargando"
                  ? "Generando Blueprint..."
                  : "Generar Blueprint"}
              </span>
            </button>
          </div>
        </form>
      </section>

      <aside className="space-y-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700">
            Historial de Ejecuciones
          </h2>
          {runsLoading && (
            <p className="mt-3 text-xs text-slate-500">Cargando historial...</p>
          )}
          {!runsLoading && runsError && (
            <div className="mt-3 space-y-2">
              <p className="text-xs text-rose-700">{runsError}</p>
              <button
                type="button"
                onClick={() => void loadRuns()}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
              >
                Reintentar
              </button>
            </div>
          )}
          {!runsLoading && !runsError && runs.length === 0 && (
            <p className="mt-3 text-xs text-slate-500">
              Aún no se han generado Blueprints.
            </p>
          )}
          {!runsLoading && !runsError && runs.length > 0 && (
            <ul className="mt-3 divide-y divide-slate-100">
              {runs.map((run) => (
                <li key={run.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <Link
                      to={`/admin/blueprints/${run.slug_cliente}`}
                      className="truncate text-sm font-semibold text-indigo-600 hover:text-indigo-700"
                    >
                      {run.slug_cliente}
                    </Link>
                    <span
                      className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        run.mode === "llm"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {run.mode === "llm" ? "IA" : "Fallback"}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-xs text-slate-500">
                    {run.fuente_tipo} · {run.archivo_origen}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </aside>
    </div>
  );
}
