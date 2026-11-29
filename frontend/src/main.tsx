import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import Layout from "./components/Layout";
import Azure from "./pages/Azure";
import Overview from "./pages/Overview";
import { Alerts, Detail } from "./pages/Alerts";
import { Assets, Rules, Integrations, Settings } from "./pages/Operations";
import { AzureProvider } from "./hooks/useAzureSource";
import {
  AzureOverview,
  AzureFrame,
  AzureAlerts,
  AzureDetail,
  AzureOperations,
} from "./pages/AzureDashboard";
import "./style.css";

const demo = /^\/demo(?:\/|$)/.test(window.location.pathname);
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={new QueryClient()}>
    <BrowserRouter basename={demo ? "/demo" : "/"}>
      <Routes>
        {demo ? (
          <Route element={<Layout demo />}>
            <Route
              path="azure"
              element={<a href="/azure">Ouvrir les journaux Azure</a>}
            />
            <Route index element={<Overview />} />
            <Route path="alertes" element={<Alerts />} />
            <Route path="alertes/:id" element={<Detail />} />
            <Route path="ressources" element={<Assets />} />
            <Route path="regles" element={<Rules />} />
            <Route path="integrations" element={<Integrations />} />
            <Route path="parametres" element={<Settings />} />
            <Route path="*" element={<p>Page introuvable.</p>} />
          </Route>
        ) : (
          <Route element={<Layout />}>
            <Route
              element={
                <AzureProvider>
                  <AzureFrame />
                </AzureProvider>
              }
            >
              <Route index element={<AzureOverview />} />
              <Route path="azure" element={<Azure />} />
              <Route path="alertes" element={<AzureAlerts />} />
              <Route path="alertes/:id" element={<AzureDetail />} />
              {["ressources", "regles", "integrations", "parametres"].map(
                (path) => (
                  <Route key={path} path={path} element={<AzureOperations />} />
                ),
              )}
            </Route>
            <Route path="*" element={<p>Page introuvable.</p>} />
          </Route>
        )}
      </Routes>
    </BrowserRouter>
  </QueryClientProvider>,
);
