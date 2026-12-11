import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LeadListItem } from "../api/client";
import { AppRoutes } from "../App";

function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Agency Platform SPA", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("switches currency ranges dynamically and submits public lead on /", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () =>
      jsonResponse(
        {
          status: "ok",
          webhook_sent: false,
          lead: {
            id: 1,
            nombre: "Lucia Vega",
            empresa: "Vega Lab",
            tipo_proyecto: "software",
            moneda: "USD",
            rango_presupuesto: "> $4,000 USD",
            plazo: "1-2 meses",
            descripcion:
              "Plataforma web B2B con reportes ejecutivos y alertas automaticas por correo.",
            contacto: "lucia@vegalab.com",
            puntaje: 100,
            nivel_prioridad: "alta",
            estado: "Nuevo",
            borrador_respuesta: null,
            created_at: "2026-12-10T10:00:00Z",
            updated_at: "2026-12-10T10:00:00Z",
          },
        },
        201
      )
    );
    globalThis.fetch = fetchMock as typeof fetch;

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(screen.getByRole("option", { name: "< S/ 1,500" })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/Moneda/i), "USD");
    expect(screen.getByRole("option", { name: "> $4,000 USD" })).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Nombre completo/i), "Lucia Vega");
    await user.type(screen.getByLabelText(/Empresa o negocio/i), "Vega Lab");
    await user.selectOptions(screen.getByLabelText(/Tipo de proyecto/i), "software");
    await user.type(screen.getByLabelText(/WhatsApp o email/i), "lucia@vegalab.com");
    await user.selectOptions(
      screen.getByLabelText(/Rango de presupuesto/i),
      "> $4,000 USD"
    );
    await user.type(
      screen.getByLabelText(/Descripción del proyecto/i),
      "Plataforma web B2B con reportes ejecutivos y alertas automaticas por correo."
    );

    await user.click(screen.getByRole("button", { name: /Enviar solicitud/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/¡Solicitud registrada con éxito!/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/Puntaje: 100\/100/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("filters SPA without mutating window.history, enforces justification modal, and toggles collapsible draft/history", async () => {
    const user = userEvent.setup();
    const pushSpy = vi.spyOn(window.history, "pushState");
    const replaceSpy = vi.spyOn(window.history, "replaceState");

    let currentLeads: LeadListItem[] = [
      {
        id: 10,
        nombre: "Carlos Mendoza",
        empresa: "Ferreteria Central",
        tipo_proyecto: "landing",
        moneda: "PEN",
        rango_presupuesto: "S/ 5,000 - S/ 15,000",
        plazo: "1-2 meses",
        descripcion: "Landing comercial para campana mayorista en Lima.",
        contacto: "+51 999 888 777",
        puntaje: 75,
        nivel_prioridad: "alta",
        estado: "Nuevo",
        borrador_respuesta: null,
        created_at: "2026-12-10T10:00:00Z",
        updated_at: "2026-12-10T10:00:00Z",
        last_status_change: null,
        status_history_count: 0,
      },
    ];

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.startsWith("/api/v1/leads?") && method === "GET") {
        const filtered = url.includes("estado=Calificado")
          ? currentLeads.filter((l) => l.estado === "Calificado")
          : currentLeads;
        return jsonResponse({ items: filtered, total: filtered.length });
      }
      if (url === "/api/v1/leads" && method === "GET") {
        return jsonResponse({ items: currentLeads, total: currentLeads.length });
      }
      if (url === "/api/v1/leads/10/status" && method === "PATCH") {
        const body = JSON.parse(String(init?.body ?? "{}"));
        const historyEntry = {
          id: 1,
          lead_id: 10,
          estado_anterior: "Nuevo",
          estado_nuevo: body.estado,
          justificacion: body.justificacion,
          created_at: "2026-12-10T12:00:00Z",
        };
        currentLeads = currentLeads.map((l) =>
          l.id === 10
            ? {
                ...l,
                estado: body.estado,
                last_status_change: historyEntry,
                status_history_count: 1,
              }
            : l
        );
        return jsonResponse({
          status: "ok",
          lead: currentLeads[0],
          history_entry: historyEntry,
        });
      }
      if (url === "/api/v1/leads/10/draft" && method === "POST") {
        return jsonResponse({
          status: "ok",
          lead_id: 10,
          draft: "Hola Carlos, revisamos tu proyecto en PEN.",
          mode: "fallback",
          provider: "gemini",
          model: "gemini-2.5-flash",
          reason: "Modo fallback controlado: falta LLM_API_KEY.",
        });
      }
      if (url === "/api/v1/leads/10" && method === "GET") {
        return jsonResponse({
          ...currentLeads[0],
          status_history: currentLeads[0].last_status_change
            ? [currentLeads[0].last_status_change]
            : [],
        });
      }
      throw new Error(`Unexpected fetch: ${method} ${url}`);
    });
    globalThis.fetch = fetchMock as typeof fetch;

    render(
      <MemoryRouter initialEntries={["/admin/leads"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    await screen.findByText(/Carlos Mendoza/i);

    // SPA filter must NOT mutate browser history
    await user.click(screen.getByRole("button", { name: "Calificado" }));
    await waitFor(() => {
      expect(
        screen.getByText(/No hay leads registrados para el filtro "Calificado"/i)
      ).toBeInTheDocument();
    });
    expect(pushSpy).not.toHaveBeenCalled();
    expect(replaceSpy).not.toHaveBeenCalled();
    expect(window.location.search).toBe("");

    await user.click(screen.getByRole("button", { name: "Todos" }));
    await screen.findByText(/Carlos Mendoza/i);

    // Open status modal: logical next status pre-selected ("Calificado"), justification required
    await user.click(
      screen.getByRole("button", { name: /Avanzar \/ Cambiar estado/i })
    );
    const select = screen.getByLabelText(/Nuevo estado/i) as HTMLSelectElement;
    expect(select.value).toBe("Calificado");
    expect(screen.getByRole("option", { name: "Descartado" })).toBeInTheDocument();

    // Empty justification blocked client-side without calling PATCH
    await user.click(screen.getByRole("button", { name: /Confirmar cambio/i }));
    expect(
      screen.getByText(/La justificación es obligatoria/i)
    ).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/Justificación del cambio/i),
      "Validado por llamada comercial."
    );
    await user.click(screen.getByRole("button", { name: /Confirmar cambio/i }));

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    expect(screen.getByText(/Validado por llamada comercial\./i)).toBeInTheDocument();

    // Collapsible AI draft accordion
    await user.click(screen.getByRole("button", { name: /Generar borrador IA/i }));
    await screen.findByText(/Hola Carlos, revisamos tu proyecto en PEN\./i);
    expect(screen.getByText(/^Fallback controlado$/i)).toBeInTheDocument();
    expect(screen.getByText(/falta LLM_API_KEY/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Ocultar Borrador IA/i }));
    expect(
      screen.queryByText(/Hola Carlos, revisamos tu proyecto en PEN\./i)
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Ver Borrador IA/i }));
    expect(
      screen.getByText(/Hola Carlos, revisamos tu proyecto en PEN\./i)
    ).toBeInTheDocument();

    // Collapsible history section
    await user.click(
      screen.getByRole("button", { name: /Historial de cambios \(1\)/i })
    );
    await screen.findByText(/Historial de cambios de estado/i);
  });

  it("clears both React state and fileInputRef.current.value when clicking X on attached file", async () => {
    const user = userEvent.setup();
    globalThis.fetch = vi.fn(async () =>
      jsonResponse({ items: [], total: 0 })
    ) as typeof fetch;

    render(
      <MemoryRouter initialEntries={["/admin/blueprints/nuevo"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    const fileInput = screen.getByLabelText(
      /Subir archivo/i
    ) as HTMLInputElement;
    const file = new File(["# Brief\nDetalle de prueba"], "brief_cliente.md", {
      type: "text/markdown",
    });

    await user.upload(fileInput, file);
    expect(screen.getByTestId("attached-file-card")).toBeInTheDocument();
    expect(screen.getByText("brief_cliente.md")).toBeInTheDocument();
    expect(fileInput.files?.length).toBe(1);

    await user.click(screen.getByRole("button", { name: /Quitar archivo/i }));
    expect(screen.queryByTestId("attached-file-card")).not.toBeInTheDocument();
    expect(fileInput.value).toBe("");
  });

  it("downloads zip with Content-Disposition filename and shows PowerShell/Bash copyable modal", async () => {
    const user = userEvent.setup();
    const createObjectUrlMock = vi.fn(() => "blob:mock-zip");
    const revokeObjectUrlMock = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {
      value: createObjectUrlMock,
      configurable: true,
      writable: true,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      value: revokeObjectUrlMock,
      configurable: true,
      writable: true,
    });
    const anchorClickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => {});

    const writeTextMock = vi.fn(async () => {});
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: writeTextMock },
      configurable: true,
    });

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/v1/blueprints/acme-corp") {
        return jsonResponse({
          slug: "acme-corp",
          run: {
            id: 1,
            slug_cliente: "acme-corp",
            lead_id: null,
            fuente_tipo: "paste",
            archivo_origen: "pasted_brief.txt",
            output_dir: "output/acme-corp",
            mode: "fallback",
            reason: "Modo fallback controlado.",
            created_at: "2026-12-10T10:00:00Z",
          },
          files: {
            "01_alcance_mvp.md": "# Alcance",
            "02_sitemap_y_flujos.md": "# Sitemap",
            "03_design_tokens.json": '{"colors":{"primary":"#4f46e5"}}',
            "04_engram_seed.md": "# Seed",
          },
        });
      }
      if (url === "/api/v1/blueprints/acme-corp/download") {
        return new Response(new Blob(["PK-zip-bytes"], { type: "application/zip" }), {
          status: 200,
          headers: {
            "Content-Type": "application/zip",
            "Content-Disposition":
              'attachment; filename="acme-corp_custom.zip"',
          },
        });
      }
      throw new Error(`Unexpected fetch: ${url}`);
    });
    globalThis.fetch = fetchMock as typeof fetch;

    render(
      <MemoryRouter initialEntries={["/admin/blueprints/acme-corp"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    await screen.findByText(/Blueprint: acme-corp/i);
    await user.click(screen.getByRole("button", { name: /Descargar \.zip/i }));

    await screen.findByText(/Descarga iniciada: acme-corp_custom\.zip/i);
    expect(createObjectUrlMock).toHaveBeenCalledTimes(1);
    expect(anchorClickSpy).toHaveBeenCalledTimes(1);
    expect(revokeObjectUrlMock).toHaveBeenCalledTimes(1);

    expect(screen.getByTestId("zip-command-preview")).toHaveTextContent(
      'Expand-Archive -Path ".\\acme-corp_custom.zip"'
    );

    await user.click(screen.getByRole("button", { name: "Bash / Mac" }));
    expect(screen.getByTestId("zip-command-preview")).toHaveTextContent(
      'unzip "acme-corp_custom.zip"'
    );

    await user.click(screen.getByRole("button", { name: /Copiar comando/i }));
    expect(writeTextMock).toHaveBeenCalledWith(
      'unzip "acme-corp_custom.zip" -d "./acme-corp_files"'
    );
  });
});
