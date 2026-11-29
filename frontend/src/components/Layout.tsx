import { useEffect, useRef, useState } from "react";
import {
  NavLink,
  Outlet,
  useLocation,
  useSearchParams,
} from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  LayoutDashboard,
  ShieldCheck,
  Network,
  SlidersHorizontal,
  Plug,
  ScrollText,
  Activity,
  ChevronRight,
  Menu,
  ShieldAlert,
  Database,
} from "lucide-react";
import { client } from "../api/client";
import { select } from "../api/selectors";
import { download } from "../api/export";

import type { Command, Role } from "../api/types";
const links = [
  ["/", "Vue d’ensemble", LayoutDashboard],
  ["/alertes", "Alertes", ShieldAlert],
  ["/azure", "Journaux Azure", Database],
  ["/ressources", "Ressources Azure", Network],
  ["/regles", "Moteurs et règles", SlidersHorizontal],
  ["/integrations", "Intégrations", Plug],
  ["/parametres", "Paramètres et audit", ScrollText],
] as const;
export default function Layout({ demo = false }: { demo?: boolean }) {
  const [p, set] = useSearchParams(),
    loc = useLocation(),
    qc = useQueryClient();
  const tenant = "laboratoire";
  const role: Role = "Administrateur";
  const azure = !demo || loc.pathname === "/azure";
  const [open, menu] = useState(false),
    [msg, notify] = useState(""),
    [busy, pending] = useState(false);
  useEffect(() => {
    if (
      demo &&
      (p.has("tenant") || !["6", "24", "168"].includes(p.get("period") || ""))
    ) {
      const q = new URLSearchParams(p);
      q.delete("tenant");
      if (!["6", "24", "168"].includes(q.get("period") || ""))
        q.set("period", "24");
      set(q, { replace: true });
    }
  }, [demo, p, set]);
  useEffect(() => {
    function close(e: KeyboardEvent) {
      if (e.key === "Escape") menu(false);
    }
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  const lock = useRef(false);
  const recent = useRef({ key: "", time: 0 });
  const query = useQuery({
    queryKey: ["soc", tenant],
    queryFn: () => client.read(tenant),
    retry: false,
    enabled: !azure,
  });
  async function run(cmd: Command) {
    const key = JSON.stringify([tenant, role, cmd]);
    if (
      lock.current ||
      (recent.current.key === key && Date.now() - recent.current.time < 700)
    )
      return false;
    recent.current = { key, time: Date.now() };
    lock.current = true;
    pending(true);
    try {
      await client.execute(tenant, role, cmd, crypto.randomUUID());
      await qc.invalidateQueries({ queryKey: ["soc", tenant] });
      notify("Modification enregistrée dans la démonstration.");
      return true;
    } catch (err) {
      notify(String(err));
      return false;
    } finally {
      lock.current = false;
      pending(false);
    }
  }
  const title =
    (!demo && loc.pathname === "/parametres"
      ? "Collecte et diagnostics"
      : links.find(([path]) => path === loc.pathname)?.[1]) ?? "Investigation";
  const navParams = new URLSearchParams({
    period: p.get("period") ?? "24",
  });
  return (
    <div className="shell">
      <a className="skip" href="#main">
        Aller au contenu
      </a>
      <aside className={open ? "shown" : ""}>
        <div className="brand">
          <span>
            <ShieldCheck />
          </span>
          Smart IDS
        </div>
        <div className="nav-label">CONSOLE SOC</div>
        <nav>
          {links.map(([path, name, Icon]) => (
            <NavLink
              key={path}
              end={path === "/"}
              to={
                !demo
                  ? path
                  : path +
                    "?" +
                    (path === "/integrations" &&
                    loc.pathname.startsWith("/alertes")
                      ? p
                      : navParams)
              }
              onClick={() => menu(false)}
            >
              <Icon size={19} />
              {!demo && path === "/parametres"
                ? "Collecte et diagnostics"
                : name}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-end">
          <Activity size={18} />
          <div>
            Console locale<small>Microsoft Azure</small>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <button
            className="mobile"
            aria-expanded={open}
            aria-label="Navigation"
            onClick={() => menu(!open)}
          >
            <Menu />
          </button>
          <span className="crumb">
            Console Azure <ChevronRight size={14} /> <b>{title}</b>
          </span>
        </header>
        <main id="main">
          <div className="heading">
            <div>
              <h1>{title}</h1>
              <small>
                {azure
                  ? "Azure Network Watcher · VNet Flow Logs"
                  : "Démonstration synthétique"}
              </small>
            </div>
            {!azure && (
              <div className="period">
                <span>UTC</span>
                <select
                  aria-label="Période"
                  value={p.get("period") ?? "24"}
                  onChange={(e) => {
                    const q = new URLSearchParams(p);
                    q.set("period", e.target.value);
                    q.delete("page");
                    set(q);
                  }}
                >
                  <option value="6">6 dernières heures</option>
                  <option value="24">24 dernières heures</option>
                  <option value="168">7 derniers jours</option>
                </select>
                {loc.pathname === "/" && query.data && (
                  <button
                    onClick={() =>
                      download(
                        query.data!,
                        select(query.data!, p).events,
                        "ECS",
                      )
                    }
                  >
                    Exporter
                  </button>
                )}
              </div>
            )}
          </div>
          {!azure && msg && (
            <div role="status" className="notice">
              {msg} <button onClick={() => notify("")}>Fermer</button>
            </div>
          )}
          {azure ? (
            <Outlet />
          ) : query.isError ? (
            <section role="alert">
              Lecture impossible.{" "}
              <button onClick={() => query.refetch()}>Réessayer</button>
            </section>
          ) : query.data ? (
            <Outlet
              key={tenant + role}
              context={{ db: query.data, role, run, busy }}
            />
          ) : (
            <p role="status">Chargement de la télémétrie…</p>
          )}
          <footer>
            {azure
              ? "Traitement local des journaux fournis"
              : "Données synthétiques · Instantané du 24 novembre 2026 à 16 h UTC"}
          </footer>
        </main>
      </div>
    </div>
  );
}
