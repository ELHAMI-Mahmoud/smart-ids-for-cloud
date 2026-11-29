import { useEffect, useRef, useState } from "react";
import { Panel, Table, Field } from "../components/shared";
import { Button } from "../components/ui/button";
import { readAzure, exportAzure } from "../api/azure";
import { Link } from "react-router-dom";
import { useAzureSource } from "../hooks/useAzureSource";

export default function Azure() {
  const { source, activate, data, busy } = useAzureSource();
  const [mode, setMode] = useState("import"),
    [cidrs, setCidrs] = useState(source.cidrs),
    [mac, setMac] = useState(source.mac);
  const [file, choose] = useState<File>(),
    [error, warn] = useState(""),
    [loading, wait] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  async function submit() {
    warn("");
    if (mode === "live") {
      activate({ kind: "live", cidrs: cidrs.trim(), mac: mac.trim() });
      return;
    }
    if (!file) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    wait(true);
    try {
      const batch = await readAzure(cidrs, mac, controller.signal, file);
      if (!controller.signal.aborted)
        activate({ kind: "import", name: file.name, cidrs, mac, batch });
    } catch (e) {
      if (!controller.signal.aborted)
        warn(e instanceof Error ? e.message : "Échec de lecture.");
    } finally {
      if (!controller.signal.aborted) wait(false);
    }
  }
  return (
    <>
      <Panel
        title="Source des journaux"
        sub="Les règles analysent les flux retenus sur des fenêtres de cinq minutes UTC."
      >
        <form
          className="tools"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <Field label="Mode de lecture">
            <select
              value={mode}
              onChange={(e) => {
                setMode(e.target.value);
                request.current?.abort();
                warn("");
                wait(false);
              }}
            >
              <option value="import">Import manuel</option>
              <option value="live">Suivi du dossier Azure</option>
            </select>
          </Field>
          <Field label="CIDR du laboratoire">
            <input
              required
              value={cidrs}
              onChange={(e) => setCidrs(e.target.value)}
              placeholder="10.20.1.4/32"
            />
          </Field>
          <Field label="MAC de l’interface">
            <input
              required
              value={mac}
              onChange={(e) => setMac(e.target.value)}
              placeholder="AA:BB:CC:DD:EE:FF"
            />
          </Field>
          {mode === "import" && (
            <Field label="Export VNet Flow Logs">
              <input
                type="file"
                accept=".json,application/json"
                required
                onChange={(e) => choose(e.target.files?.[0])}
              />
            </Field>
          )}
          <Button
            variant="default"
            disabled={loading || (mode === "import" && !file)}
          >
            {mode === "import" ? "Analyser le fichier" : "Démarrer le suivi"}
          </Button>
          {mode === "live" && source.kind === "live" && data && (
            <Button
              type="button"
              onClick={() => {
                activate({
                  kind: "paused",
                  cidrs: source.cidrs,
                  mac: source.mac,
                  name: "Suivi suspendu",
                  batch: data,
                });
              }}
            >
              Arrêter le suivi
            </Button>
          )}
        </form>
        <small>
          {mode === "import"
            ? "Un export PT1H.json de 20 Mio maximum. Les CIDR multiples sont séparés par des espaces."
            : "Lecture des six derniers fichiers dans data/azure_live toutes les 15 secondes. Le collecteur Blob doit alimenter ce dossier."}
        </small>
      </Panel>
      {(loading || busy) && <p role="status">Lecture en cours…</p>}
      {error && (
        <p role="alert" className="notice">
          {error} {data && "Dernier résultat conservé."}
        </p>
      )}
      {data && (
        <>
          <Panel
            title="État de la collecte"
            side={
              <Link className="more" to="/">
                Voir le tableau de bord →
              </Link>
            }
          >
            <p>
              {data.files} fichier(s) · {data.retained} observations retenues ·
              Lecture {data.checked}
            </p>
            {data.files === 0 && (
              <p>En attente d’un fichier JSON dans le dossier de suivi.</p>
            )}
            {data.files > 0 && !data.retained && (
              <p>
                Aucune observation exploitable. Vérifiez le format VNet, les
                CIDR et la MAC dans les diagnostics.
              </p>
            )}
            <p>Dernier flux retenu · {data.latest ?? "Aucun"}</p>
            {source.kind === "live" &&
              data.latest &&
              Date.now() - Date.parse(data.latest) > 600000 && (
                <p className="notice">
                  Dernier flux datant de plus de dix minutes. Vérifiez la
                  fraîcheur de la collecte.
                </p>
              )}
            {data.issues.map((s) => (
              <p key={s}>{s}</p>
            ))}
            <details>
              <summary>Diagnostics et exclusions</summary>
              <Table
                headers={["Statut", "Motif", "Nombre"]}
                rows={data.diagnostics.map((d) => [
                  d.status,
                  d.reason || "Observation exploitable",
                  d.count,
                ])}
              />
            </details>
          </Panel>
          <Panel
            title="Alertes des journaux Azure"
            sub={data.alerts.length + " alerte(s) par règles"}
            side={
              <div className="inline">
                <Button
                  disabled={!data.alerts.length}
                  onClick={() => exportAzure(data.alerts, "ecs")}
                >
                  Exporter ECS
                </Button>
                <Button
                  disabled={!data.alerts.length}
                  onClick={() => exportAzure(data.alerts, "json")}
                >
                  Exporter JSON
                </Button>
              </div>
            }
          >
            <Table
              headers={[
                "Fenêtre UTC",
                "Règle",
                "Source",
                "Destination",
                "Valeur",
                "Seuil",
              ]}
              rows={data.alerts.map((a) => [
                a.window,
                a.rule,
                a.src_ip,
                a.dst_ip,
                a.value + " " + a.unit,
                a.threshold,
              ])}
            />
          </Panel>
          <Panel title="Fenêtres observées">
            <Table
              headers={["Fenêtre UTC", "Hôte", "Flux", "Octets sortants"]}
              rows={data.windows.map((w) => [
                w.window,
                w.host,
                w.flow_count,
                w.bytes_out,
              ])}
            />
          </Panel>
        </>
      )}
    </>
  );
}
