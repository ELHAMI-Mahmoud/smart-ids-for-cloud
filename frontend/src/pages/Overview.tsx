import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { Activity, Layers, ShieldAlert, Network } from "lucide-react";
import { isOpen, date, select } from "../api/selectors";
import { NOW, HOUR, levels } from "../api/seed";
import { useFilters, useSoc } from "../hooks/useSoc";
import { AlertRows, Panel, More, Table } from "../components/shared";
const colors = ["#e67c90", "#dc9564", "#ccaf62", "#739bd7"];
export default function Overview() {
  const { db } = useSoc(),
    { p, url } = useFilters(),
    { events, alerts } = select(db, p),
    opened = alerts.filter(isOpen);
  const navigate = useNavigate(),
    [search, searchFor] = useState("");
  const [dir, set] = useState<"src" | "dst">("src");
  const dist = levels.map((name, i) => ({
    name,
    value: opened.filter((a) => a.severity === name).length,
    color: colors[i],
  }));
  const hours = Number(p.get("period") || 24),
    width = ((hours || 24) * HOUR) / 12;
  const trend = Array.from({ length: 12 }, (_, i) => {
    const t = NOW - width * (12 - i),
      es = events.filter((e) => e.time >= t && e.time < t + width);
    return {
      time: new Date(t)
        .toISOString()
        .slice(hours > 24 ? 5 : 11, hours > 24 ? 10 : 16),
      total: es.length,
      correlated: new Set(es.map((e) => e.alert)).size,
      open: new Set(
        es
          .filter((e) => opened.some((a) => a.id === e.alert))
          .map((e) => e.alert),
      ).size,
      volume: es.reduce((sum, e) => sum + (e.bytes ?? 0), 0),
      high: es.filter((e) =>
        alerts.some((a) => a.id === e.alert && levels.indexOf(a.severity) < 2),
      ).length,
    };
  });
  const top = new Map<string, number>();
  events
    .filter((e) => e.flow)
    .forEach((e) => top.set(e[dir], (top.get(e[dir]) ?? 0) + 1));
  const online = db.sensors.filter(
    (s) => s.enabled && s.last && NOW - s.last < HOUR,
  ).length;
  const latest = Math.max(
    ...db.sensors.filter((s) => s.last).map((s) => s.last!),
  );
  const cards = [
    [
      "Événements détectés",
      events.length,
      "Occurrences dans la période",
      Activity,
    ],
    ["Alertes corrélées", alerts.length, "Au moins une occurrence", Layers],
    [
      "Alertes ouvertes",
      opened.length,
      "En attente de qualification",
      ShieldAlert,
    ],
    [
      "Trafic réseau",
      (events.reduce((sum, e) => sum + (e.bytes ?? 0), 0) / 1e6).toLocaleString(
        "fr-FR",
        { maximumFractionDigits: 0 },
      ) + " Mo",
      "Volume des flux détectés",
      Network,
    ],
  ] as const;
  return (
    <>
      <div className="kpis">
        {cards.map(([label, n, help, Icon], i) => (
          <section key={label}>
            <div>
              {label}
              <Icon size={18} />
            </div>
            <div className="metric-value">
              <strong>{n}</strong>
              <svg aria-hidden="true" viewBox="0 0 90 35">
                <polyline
                  points={trend
                    .map((t, j) => {
                      const k = (
                        ["total", "correlated", "open", "volume"] as const
                      )[i];
                      return (
                        j * 8 +
                        "," +
                        (33 -
                          (30 * t[k]) / Math.max(1, ...trend.map((t) => t[k])))
                      );
                    })
                    .join(" ")}
                  fill="none"
                  stroke={["#8771c8", "#dc8294", "#7499cc", "#519b8a"][i]}
                  strokeWidth="2"
                />
              </svg>
            </div>
            <small>{help}</small>
          </section>
        ))}
      </div>
      <div className="grid major">
        <Panel
          title="Activité des détections"
          sub="Occurrences synthétiques par intervalle UTC"
          side={
            <span className="legend">
              ● Tous événements　·　Élevés ou critiques
            </span>
          }
        >
          <div className="chart">
            <ResponsiveContainer width="100%" height={215}>
              <AreaChart data={trend}>
                <defs>
                  <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#6566d9" stopOpacity={0.32} />
                    <stop
                      offset="100%"
                      stopColor="#6566d9"
                      stopOpacity={0.03}
                    />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 5" vertical={false} />
                <XAxis dataKey="time" tickLine={false} axisLine={false} />
                <YAxis width={30} tickLine={false} axisLine={false} />
                <Tooltip />
                <Area
                  name="Événements"
                  dataKey="total"
                  type="monotone"
                  stroke="#8b65d0"
                  strokeWidth={3}
                  fill="url(#fill)"
                />
                <Area
                  name="Gravité élevée ou critique"
                  dataKey="high"
                  stroke="#d45b78"
                  fill="none"
                  strokeWidth={1.8}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <details>
            <summary>Données du graphique</summary>
            <Table
              headers={["Intervalle UTC", "Événements", "Élevés ou critiques"]}
              rows={trend.map((t) => [t.time, t.total, t.high])}
            />
          </details>
        </Panel>
        <Panel
          title="Gravité des alertes"
          sub="Alertes encore ouvertes sur la période"
        >
          <div className="breakdown">
            <div className="donut">
              <PieChart width={152} height={152}>
                <Pie
                  data={dist}
                  dataKey="value"
                  innerRadius={54}
                  outerRadius={69}
                  startAngle={90}
                  endAngle={-270}
                  paddingAngle={2}
                  isAnimationActive={false}
                >
                  {dist.map((s) => (
                    <Cell key={s.name} fill={s.color} />
                  ))}
                </Pie>
              </PieChart>
              <strong>
                {opened.length}
                <small>ouvertes</small>
              </strong>
            </div>
            <div className="severitylinks">
              {dist.map((s) => (
                <Link
                  key={s.name}
                  to={url("/alertes", {
                    severity: s.name,
                    status: "Ouverte",
                    page: null,
                    q: null,
                    sensor: null,
                    tactic: null,
                  })}
                >
                  <i style={{ background: s.color }} />
                  {s.name}
                  <b>{s.value}</b>
                </Link>
              ))}
            </div>
          </div>
          <p className="severity-note">
            {dist[0].value} alertes critiques à examiner
          </p>
        </Panel>
      </div>
      <Panel
        title="Alertes prioritaires"
        sub="Alertes ouvertes par score de risque décroissant"
        side={<More />}
      >
        <form
          className="quick-search"
          onSubmit={(e) => {
            e.preventDefault();
            navigate(url("/alertes", { q: search, page: null }));
          }}
        >
          <input
            aria-label="Rechercher dans toutes les alertes"
            placeholder="Rechercher une détection ou une IP…"
            type="search"
            value={search}
            onChange={(e) => searchFor(e.target.value)}
          />
          <button>Rechercher</button>
        </form>
        <AlertRows
          alerts={[...opened].sort((a, b) => b.risk - a.risk).slice(0, 5)}
        />
      </Panel>
      <div className="grid">
        <Panel
          title="Principaux flux réseau"
          sub="Classement par nombre de flux détectés"
          side={
            <select
              aria-label="Classement des IP"
              value={dir}
              onChange={(e) => set(e.target.value as typeof dir)}
            >
              <option value="src">IP sources</option>
              <option value="dst">IP destinations</option>
            </select>
          }
        >
          <Table
            headers={["Adresse IP", "Flux"]}
            rows={[...top].sort((a, b) => b[1] - a[1]).slice(0, 5)}
          />
        </Panel>
        <Panel title="Signatures les plus déclenchées">
          <Table
            headers={["Signature", "Occurrences"]}
            rows={db.rules
              .filter((r) => r.engine === "Signature")
              .map(
                (r) =>
                  [
                    r.name,
                    events.filter((e) =>
                      alerts.some((a) => a.id === e.alert && a.rule === r.id),
                    ).length,
                  ] as [string, number],
              )
              .sort((a, b) => b[1] - a[1])}
          />
        </Panel>
      </div>
      <Panel title="Santé du moteur">
        <p>
          {online} / {db.sensors.length} capteurs en ligne ·{" "}
          {(events.length / (hours * 3600)).toFixed(4)} EPS moyens · Latence
          moyenne{" "}
          {events.length
            ? (
                events.reduce((s, e) => s + e.received - e.time, 0) /
                events.length /
                1000
              ).toFixed(1) + " s"
            : "indisponible"}{" "}
          · Dernière réception{" "}
          {Number.isFinite(latest) ? date(latest) : "Aucune télémétrie"}
        </p>
        {online < db.sensors.length && (
          <p className="notice">Télémétrie partielle ou périmée.</p>
        )}
      </Panel>
    </>
  );
}
