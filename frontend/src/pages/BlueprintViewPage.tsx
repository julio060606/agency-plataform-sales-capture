import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import {
  downloadBlueprintZip,
  getBlueprintDetail,
  updateBlueprintTokens,
  type BlueprintDetailResponse,
} from "../api/client";
import {
  BLUEPRINT_FILE_ORDER,
  type BlueprintFilename,
} from "../constants/scoring";

type PageLoadState = "cargando" | "exito" | "error";
type SaveTokenState = "disponible" | "cargando" | "exito" | "error";

export function BlueprintViewPage() {
  const { slug = "" } = useParams<{ slug: string }>();

  const [loadState, setLoadState] = useState<PageLoadState>("cargando");
  const [loadError, setLoadError] = useState("");
  const [detail, setDetail] = useState<BlueprintDetailResponse | null>(null);
  const [activeTab, setActiveTab] =
    useState<BlueprintFilename>("01_alcance_mvp.md");

  const [tokensRaw, setTokensRaw] = useState("");
  const [tokenState, setTokenState] = useState<SaveTokenState>("disponible");
  const [tokenError, setTokenError] = useState("");

  const [zipLoading, setZipLoading] = useState(false);
  const [zipError, setZipError] = useState("");
  const [downloadedFilename, setDownloadedFilename] = useState<string | null>(
    null
  );
  const [commandTab, setCommandTab] = useState<"powershell" | "bash">(
    "powershell"
  );
  const [copiedCommand, setCopiedCommand] = useState(false);

  const loadBlueprint = useCallback(async () => {
    setLoadState("cargando");
    setLoadError("");
    try {
      const data = await getBlueprintDetail(slug);
      setDetail(data);
      setTokensRaw(data.files["03_design_tokens.json"] ?? "{}");
      setLoadState("exito");
    } catch (err) {
      setLoadError(
        err instanceof Error ? err.message : "No se pudo cargar el Blueprint."
      );
      setLoadState("error");
    }
  }, [slug]);

  useEffect(() => {
    void loadBlueprint();
  }, [loadBlueprint]);

  async function handleSaveTokens(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setTokenError("");

    let parsed: unknown;
    try {
      parsed = JSON.parse(tokensRaw);
    } catch {
      setTokenState("error");
      setTokenError("El contenido no es un JSON válido. Corrige la sintaxis.");
      return;
    }

    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      setTokenState("error");
      setTokenError("03_design_tokens.json debe ser un objeto JSON.");
      return;
    }

    setTokenState("cargando");
    try {
      const res = await updateBlueprintTokens(slug, tokensRaw);
      const formatted = `${JSON.stringify(res.tokens, null, 2)}\n`;
      setTokensRaw(formatted);
      setDetail((prev) =>
        prev
          ? {
              ...prev,
              files: {
                ...prev.files,
                "03_design_tokens.json": formatted,
              },
            }
          : prev
      );
      setTokenState("exito");
    } catch (err) {
      setTokenState("error");
      setTokenError(
        err instanceof Error ? err.message : "No se pudo guardar el JSON."
      );
    }
  }

  async function handleDownloadZip() {
    setZipError("");
    setZipLoading(true);
    setCopiedCommand(false);
    try {
      const { filename } = await downloadBlueprintZip(slug);
      setDownloadedFilename(filename);
    } catch (err) {
      setZipError(
        err instanceof Error ? err.message : "No se pudo descargar el .zip."
      );
    } finally {
      setZipLoading(false);
    }
  }

  const unzipFolder = `${slug || "blueprint"}_files`;
  const activeCommand = downloadedFilename
    ? commandTab === "powershell"
      ? `Expand-Archive -Path ".\\${downloadedFilename}" -DestinationPath ".\\${unzipFolder}" -Force`
      : `unzip "${downloadedFilename}" -d "./${unzipFolder}"`
    : "";

  async function handleCopyCommand() {
    if (!activeCommand) return;
    await navigator.clipboard.writeText(activeCommand);
    setCopiedCommand(true);
  }

  if (loadState === "cargando") {
    return (
      <div
        role="status"
        className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600"
      >
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
        <span>Cargando Blueprint "{slug}"...</span>
      </div>
    );
  }

  if (loadState === "error" || !detail) {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-5 text-rose-900"
      >
        <div>
          <h1 className="text-sm font-semibold">
            No pudimos abrir el Blueprint
          </h1>
          <p className="mt-1 text-sm text-rose-800">{loadError}</p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/admin/blueprints/nuevo"
            className="rounded-lg border border-rose-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100"
          >
            Volver
          </Link>
          <button
            type="button"
            onClick={() => void loadBlueprint()}
            className="rounded-lg bg-rose-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-800"
          >
            Reintentar
          </button>
        </div>
      </div>
    );
  }

  const { run, files } = detail;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
              Módulo 2 · Visor HITL
            </span>
            {run && (
              <span
                className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${
                  run.mode === "llm"
                    ? "bg-emerald-100 text-emerald-800"
                    : "bg-amber-100 text-amber-800"
                }`}
              >
                {run.mode === "llm"
                  ? "Generado con IA"
                  : "Fallback controlado"}
              </span>
            )}
          </div>
          <h1 className="mt-2 truncate text-2xl font-bold tracking-tight text-slate-900">
            Blueprint: {detail.slug}
          </h1>
          {run && (
            <p className="mt-1 text-xs text-slate-500">
              Origen: {run.fuente_tipo} ({run.archivo_origen})
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          <Link
            to="/admin/blueprints/nuevo"
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            Nuevo Blueprint
          </Link>
          <button
            type="button"
            disabled={zipLoading}
            onClick={() => void handleDownloadZip()}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {zipLoading ? "Descargando .zip..." : "Descargar .zip"}
          </button>
        </div>
      </div>

      {run?.mode === "fallback" && run.reason && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <strong>Aviso de generación:</strong> {run.reason}
        </div>
      )}

      {zipError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {zipError}
        </div>
      )}

      {/* Pestañas para los 4 archivos deterministas */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div
          role="tablist"
          aria-label="Archivos del Blueprint"
          className="flex flex-wrap gap-1 border-b border-slate-200 p-2"
        >
          {BLUEPRINT_FILE_ORDER.map((filename) => {
            const active = activeTab === filename;
            return (
              <button
                key={filename}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(filename)}
                className={`rounded-lg px-3 py-2 text-xs font-semibold transition ${
                  active
                    ? "bg-indigo-600 text-white"
                    : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {filename}
              </button>
            );
          })}
        </div>

        <div className="p-5">
          {activeTab !== "03_design_tokens.json" ? (
            <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap break-words rounded-xl bg-slate-50 p-4 font-mono text-xs text-slate-800">
              {files[activeTab] ?? ""}
            </pre>
          ) : (
            <form onSubmit={handleSaveTokens} className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor="tokens-editor"
                  className="text-sm font-semibold text-slate-900"
                >
                  Editor HITL · 03_design_tokens.json
                </label>
                <span className="text-xs text-slate-500">
                  Validación JSON antes de sobrescribir
                </span>
              </div>

              {tokenState === "exito" && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                  Design tokens guardados correctamente en 03_design_tokens.json.
                </div>
              )}

              {tokenState === "error" && tokenError && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
                >
                  {tokenError}
                </div>
              )}

              <textarea
                id="tokens-editor"
                rows={16}
                value={tokensRaw}
                onChange={(e) => {
                  setTokensRaw(e.target.value);
                  if (tokenState !== "disponible") setTokenState("disponible");
                }}
                className="w-full rounded-xl border border-slate-300 bg-slate-50 p-3 font-mono text-xs text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={tokenState === "cargando"}
                  className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {tokenState === "cargando"
                    ? "Guardando..."
                    : "Guardar Design Tokens"}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>

      {/* Modal post-descarga .zip */}
      {downloadedFilename && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="zip-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2
                  id="zip-modal-title"
                  className="text-lg font-semibold text-slate-900"
                >
                  Descarga iniciada: {downloadedFilename}
                </h2>
                <p className="mt-1 text-xs text-slate-600">
                  Descomprime el archivo en tu carpeta de trabajo con uno de los
                  siguientes comandos:
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDownloadedFilename(null)}
                aria-label="Cerrar modal"
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-100"
              >
                Cerrar
              </button>
            </div>

            <div className="mt-4 flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setCommandTab("powershell");
                  setCopiedCommand(false);
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  commandTab === "powershell"
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                PowerShell
              </button>
              <button
                type="button"
                onClick={() => {
                  setCommandTab("bash");
                  setCopiedCommand(false);
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  commandTab === "bash"
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                Bash / Mac
              </button>
            </div>

            <pre
              data-testid="zip-command-preview"
              className="mt-3 overflow-x-auto rounded-xl bg-slate-900 p-3.5 font-mono text-xs text-slate-100"
            >
              {activeCommand}
            </pre>

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => void handleCopyCommand()}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                {copiedCommand ? "¡Comando copiado!" : "Copiar comando"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
