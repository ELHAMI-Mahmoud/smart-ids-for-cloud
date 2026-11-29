import {
  Link,
  Outlet,
  useLocation,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { Activity, Database, ShieldAlert, Network } from "lucide-react";
import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { Panel, Field, Table } from "../components/shared";
import { Button } from "../components/ui/button";
import { useAzureSource } from "../hooks/useAzureSource";
import { exportAzure, type AzureBatch, type AzureAlert } from "../api/azure";

const fmt = (n: number) => n.toLocaleString("fr-FR");
const utc = (t: string) =>
  new Date(t).toISOString().replace("T", " ").slice(0, 19);

export function AzureFrame() {
  const { data, source, busy, error, retry, storageWarning } = useAzureSource();
  const config = useLocation().pathname === "/azure";
  const name = source.kind === "live" ? "Dossier data/azure_live" : source.name;
  return (
    <>
      <section className="source-strip" aria-label="Source active">
        <div>
          <b>
            {source.kind === "import"
              ? "Import manuel"
              : source.kind === "live"
                ? "Suivi du dossier"
                : "Suivi suspendu"}
          </b>
          <small>
            {name} · {source.cidrs} · {source.mac}
          </small>
        </div>
        {!config && (
          <Link className="more" to="/azure">
            Changer de source →
          </Link>
        )}
      </section>
      {error && (
        <p role="alert" className="notice">
          {error} {data && "Dernier lot disponible affiché."}{" "}
          <button onClick={() => void retry()}>Réessayer</button>
        </p>
      )}
      {storageWarning && <p role="status">{storageWarning}</p>}
      {!config &&
        source.kind === "live" &&
        data?.latest &&
        Date.now() - Date.parse(data.latest) > 600000 && (
          <p className="notice">
            Dernier flux observé le {utc(data.latest)} UTC. Vérifiez la collecte
            si vous attendez du trafic récent.
          </p>
        )}
      {!data && busy && !config && (
        <p role="status">Lecture des journaux Azure…</p>
      )}
      {(data || config) && <Outlet />}
    </>
  );
}

function AlertTable({ alerts }: { alerts: AzureAlert[] }) {
  return (
    <Table
      headers={[
        "Détection",
        "Fenêtre UTC",
        "Source",
        "Destination",
        "Valeur observée",
        "Seuil",
      ]}
      rows={alerts.map((a) => [
        <Link className="alert-title" to={"/alertes/" + a.id}>
          {a.rule}
        </Link>,
        utc(a.window),
        a.src_ip,
        a.dst_ip,
        fmt(a.value) + " " + a.unit,
        fmt(a.threshold),
      ])}
    />
  );
}
function Diagnostics({ data }: { data: AzureBatch }) {
  return (
    <Panel
      title="Diagnostic des journaux"
      sub="Décompte établi par le lecteur VNet Flow Logs"
    >
      <Table
        headers={["Statut", "Motif", "Nombre"]}
        rows={data.diagnostics.map((d) => [
          d.status,
          d.reason || "Observation exploitable",
          fmt(d.count),
        ])}
      />
      {data.issues.map((s) => (
        <p key={s}>{s}</p>
      ))}
    </Panel>
  );
}
function Observations({ data }: { data: AzureBatch }) {
  return (
    <Panel
      title="Flux observés"
      sub="Jusqu’aux 200 observations retenues les plus récentes"
    >
      {data.observations ? (
        <Table
          headers={[
            "Heure UTC",
            "Source",
            "Destination",
            "Port destination",
            "Protocole IP",
            "Direction",
            "Octets",
          ]}
          rows={data.observations.map((o) => [
            utc(o.timestamp),
            o.src_ip,
            o.dst_ip,
            o.dst_port,
            o.protocol === 6 ? "TCP" : o.protocol === 17 ? "UDP" : o.protocol,
            o.direction === "outbound" ? "Sortant" : "Entrant",
            fmt(o.bytes),
          ])}
        />
      ) : (
        <p>
          Le détail des flux est indisponible pour ce lot. Relisez la source
          avec la version à jour du serveur.
        </p>
      )}
    </Panel>
  );
}
export function AzureOverview() {
  const data = useAzureSource().data!;
  const series = new Map<string, number>();
  let volume = 0;
  for (const w of data.windows) {
    series.set(w.window, (series.get(w.window) ?? 0) + w.flow_count);
    volume += w.bytes_out;
  }
  const trend = Array.from(series, ([stamp, total]) => ({
    time: utc(stamp).slice(0, 16),
    total,
  })).sort((a, b) => a.time.localeCompare(b.time));
  const cards = [
    [
      "Observations retenues",
      fmt(data.retained),
      "Tuples exploitables du lot",
      Activity,
    ],
    [
      "Alertes par règles",
      fmt(data.alerts.length),
      "Sur les fenêtres observées",
      ShieldAlert,
    ],
    [
      "Trafic sortant",
      fmt(volume / 1e6) + " Mo",
      "Somme des octets sortants",
      Network,
    ],
    ["Fichiers lus", fmt(data.files), "Exports de la source active", Database],
  ] as const;
  return (
    <>
      <div className="kpis">
        {cards.map(([label, value, help, Icon]) => (
          <section key={label}>
            <div>
              {label}
              <Icon size={18} />
            </div>
            <strong>{value}</strong>
            <small>{help}</small>
          </section>
        ))}
      </div>
      {!data.retained && (
        <p className="notice">
          {data.files
            ? "Aucune observation exploitable dans ce périmètre."
            : "En attente d’un export Azure."}{" "}
          <Link to="/azure">Vérifier la source</Link>
        </p>
      )}
      <div className="grid major">
        <Panel
          title="Activité réseau"
          sub="Observations retenues par fenêtre de cinq minutes UTC"
        >
          {trend.length > 0 && (
            <ResponsiveContainer width="100%" height={175}>
              <BarChart data={trend}>
                <CartesianGrid vertical={false} strokeDasharray="3 5" />
                <XAxis dataKey="time" />
                <YAxis allowDecimals={false} width={32} />
                <Tooltip />
                <Bar
                  dataKey="total"
                  name="Observations"
                  fill="#7665bc"
                  maxBarSize={48}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
          <details>
            <summary>Données du graphique</summary>
            <Table
              headers={["Fenêtre UTC", "Observations"]}
              rows={trend.map((t) => [t.time, t.total])}
            />
          </details>
        </Panel>
        <Diagnostics data={data} />
      </div>
      <Panel
        title="Alertes du lot"
        sub="Déclenchements des règles sur cinq minutes"
        side={
          <Link className="more" to="/alertes">
            Toutes les alertes →
          </Link>
        }
      >
        <AlertTable alerts={data.alerts.slice(0, 5)} />
      </Panel>
      <Observations data={data} />
    </>
  );
}

export function AzureAlerts() {
  const data = useAzureSource().data!,
    [params, set] = useSearchParams();
  const search = params.get("q") || "";
  const alerts = data.alerts.filter((a) =>
    [a.rule, a.src_ip, a.dst_ip]
      .join(" ")
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  return (
    <Panel title="Alertes du lot" sub={alerts.length + " résultat(s)"}>
      <Field label="Rechercher une règle ou une IP">
        <input
          type="search"
          value={search}
          onChange={(e) =>
            set(e.target.value ? { q: e.target.value } : {}, { replace: true })
          }
        />
      </Field>
      <AlertTable alerts={alerts} />
    </Panel>
  );
}
export function AzureDetail() {
  const { id } = useParams(),
    data = useAzureSource().data!,
    alert = data.alerts.find((a) => a.id === id);
  return (
    <>
      <Link to="/alertes">← Liste des alertes</Link>
      {alert ? (
        <Panel
          title={alert.rule}
          sub={utc(alert.window) + " UTC · Fenêtre de cinq minutes"}
        >
          <p>
            La règle a mesuré{" "}
            <b>
              {fmt(alert.value)} {alert.unit}
            </b>{" "}
            pour un seuil de {fmt(alert.threshold)} {alert.unit}.
          </p>
          <Table
            headers={["Source", "Destination"]}
            rows={[[alert.src_ip, alert.dst_ip]]}
          />
          <details>
            <summary>Preuve JSON</summary>
            <pre>{JSON.stringify(alert, null, 2)}</pre>
          </details>
        </Panel>
      ) : (
        <p>Alerte absente de la source active.</p>
      )}
    </>
  );
}
export function AzureOperations() {
  const { data: batch, source } = useAzureSource(),
    data = batch!,
    path = useLocation().pathname;
  if (path === "/ressources")
    return (
      <>
        <Panel
          title="Hôtes observés"
          sub="Fenêtres issues du trafic du périmètre sélectionné"
        >
          <Table
            headers={["Hôte", "Fenêtre UTC", "Observations", "Octets sortants"]}
            rows={data.windows.map((w) => [
              w.host,
              utc(w.window),
              fmt(w.flow_count),
              fmt(w.bytes_out),
            ])}
          />
        </Panel>
        <Observations data={data} />
      </>
    );
  if (path === "/integrations")
    return (
      <Panel
        title="Exporter les alertes Azure"
        sub={data.alerts.length + " alerte(s) dans la source active"}
      >
        <div className="inline">
          {(["ecs", "json"] as const).map((f) => (
            <Button
              key={f}
              disabled={!data.alerts.length}
              onClick={() => exportAzure(data.alerts, f)}
            >
              Exporter {f.toUpperCase()}
            </Button>
          ))}
        </div>
        <p>Transfert vers un SIEM ou un SOAR à configurer.</p>
      </Panel>
    );
  if (path === "/regles")
    return (
      <Panel
        title="Règles déclenchées"
        sub="Seuils enregistrés dans les alertes du lot"
      >
        <Table
          headers={["Règle", "Seuil", "Déclenchements"]}
          rows={[...new Set(data.alerts.map((a) => a.rule))].map((name) => {
            const matches = data.alerts.filter((a) => a.rule === name);
            return [
              name,
              fmt(matches[0].threshold) + " " + matches[0].unit,
              matches.length,
            ];
          })}
        />
      </Panel>
    );
  return (
    <>
      <Panel
        title="Dernière lecture"
        side={<Link to="/azure">Configurer la source</Link>}
      >
        <p>
          {utc(data.checked)} UTC · {data.files} fichier(s)
        </p>
        <p>
          Dernier flux retenu ·{" "}
          {data.latest ? utc(data.latest) + " UTC" : "Aucun"}
        </p>
        <p>
          {source.cidrs} · {source.mac}
        </p>
      </Panel>
      <Diagnostics data={data} />
    </>
  );
}
