import { Link, NavLink, Outlet } from "react-router-dom";

function navClass({ isActive }: { isActive: boolean }): string {
  return isActive
    ? "rounded-lg bg-slate-900 px-3 py-2 text-white"
    : "rounded-lg px-3 py-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900";
}

export function Layout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 overflow-x-hidden">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
          <Link
            to="/"
            className="flex items-center gap-2 text-lg font-semibold tracking-tight text-slate-900"
          >
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">
              AP
            </span>
            <span>Agency Platform</span>
          </Link>
          <nav
            aria-label="Navegación principal"
            className="flex flex-wrap items-center gap-2 text-sm font-medium"
          >
            <NavLink to="/" end className={navClass}>
              Solicitar Proyecto
            </NavLink>
            <NavLink to="/admin/leads" className={navClass}>
              Bandeja Comercial
            </NavLink>
            <NavLink to="/admin/blueprints/nuevo" className={navClass}>
              Blueprints
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
