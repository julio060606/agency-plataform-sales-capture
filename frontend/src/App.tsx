import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AdminLeadsPage } from "./pages/AdminLeadsPage";
import { BlueprintNewPage } from "./pages/BlueprintNewPage";
import { BlueprintViewPage } from "./pages/BlueprintViewPage";
import { LeadCapturePage } from "./pages/LeadCapturePage";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<LeadCapturePage />} />
        <Route path="/admin/leads" element={<AdminLeadsPage />} />
        <Route path="/admin/blueprints/nuevo" element={<BlueprintNewPage />} />
        <Route path="/admin/blueprints/:slug" element={<BlueprintViewPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

export default App;
