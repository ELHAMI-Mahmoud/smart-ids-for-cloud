import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Server, Cloud } from "lucide-react";
import { useSoc, useFilters } from "../hooks/useSoc";
import { select, date } from "../api/selectors";
import { Empty, Field, Panel, Table } from "../components/shared";
import { Button } from "../components/ui/button";
import { Export } from "./Alerts";
import type { DetectionRule } from "../api/types";
export function Assets() {
  const { db } = useSoc(),
    { p, update, url } = useFilters(),
    { events } = select(db, p);
  const a = db.assets.find((a) => a.id === (p.get("asset") || db.assets[0].id));
  if (!a) return <Empty />;
  const flows = events.filter(
      (e) => e.flow && (e.src === a.ip || e.dst === a.ip),
    ),
    peers = [...new Set(flows.map((e) => (e.src === a.ip ? e.dst : e.src)))];
  return (
    <>
      <Panel
        title="Inventaire Azure"
        sub={db.tenant.name + " · " + db.assets.length + " ressources"}
      >
        <div className="chips">
          {db.assets.map((s) => (
            <button
              aria-pressed={s.id === a.id}
              key={s.id}
              onClick={() => update("asset", s.id)}
            >
              {s.name}
            </button>
          ))}
        </div>
        <h3>{a.name}</h3>
        <p>
          {a.type} · {a.ip} · {a.subscription} · {a.group} · {a.region}
        </p>
        <p>
          {a.vnet} / {a.subnet}
          {a.namespace && " · Namespace " + a.namespace}
        </p>
      </Panel>
      <Panel
        title="Carte des communications"
        sub="Pairs observés sur la période sélectionnée"
      >
        {peers.map((peer) => (
          <div className="edge" key={peer}>
            <Server size={17} />
            {flows.some((e) => e.src === a.ip && e.dst === peer) ? a.ip : peer}
            <ArrowRight size={20} />
            <Cloud size={18} />
            {flows.some((e) => e.src === a.ip && e.dst === peer) ? peer : a.ip}
          </div>
        ))}
        {!peers.length && <p>Aucune communication observée.</p>}
      </Panel>
      <Panel title="Flux et alertes associés">
        <Table
          headers={[
            "Source",
            "Destination",
            "Direction",
            "Protocole",
            "Octets",
            "Observation UTC",
            "Alerte",
          ]}
          rows={flows.map((e) => [
            e.src,
            e.dst,
            e.src === a.ip ? "Sortant" : "Entrant",
            e.proto,
            e.bytes,
            date(e.time),
            <Link to={url("/alertes/" + e.alert)}>{e.alert}</Link>,
          ])}
        />
      </Panel>
    </>
  );
}
function Rule({ r }: { r: DetectionRule }) {
  const { db, role, run, busy } = useSoc(),
    { p } = useFilters(),
    { events } = select(db, p),
    [threshold, set] = useState(r.threshold),
    [enabled, enable] = useState(r.enabled),
    [value, observe] = useState(r.threshold + 1);
  return (
    <Panel
      title={r.name}
      sub={r.source + " · " + r.engine + " · v" + r.version}
    >
      <p>
        {r.enabled ? "Active" : "Désactivée"} · {date(r.modified)} ·{" "}
        {
          events.filter(
            (e) => db.alerts.find((a) => a.id === e.alert)?.rule === r.id,
          ).length
        }{" "}
        déclenchements
      </p>
      <div className="tools">
        <Field label={"Seuil (" + r.unit + ")"}>
          <input
            disabled={role !== "Administrateur"}
            type="number"
            value={threshold}
            onChange={(e) => set(Number(e.target.value))}
          />
        </Field>
        <label>
          <input
            type="checkbox"
            checked={enabled}
            disabled={role !== "Administrateur"}
            onChange={(e) => enable(e.target.checked)}
          />{" "}
          Active
        </label>
        <Button
          disabled={
            role !== "Administrateur" ||
            busy ||
            threshold <= 0 ||
            (enabled === r.enabled && threshold === r.threshold)
          }
          onClick={() => run({ type: "rule", id: r.id, threshold, enabled })}
        >
          Enregistrer
        </Button>
      </div>
      <details>
        <summary>Tester une nouvelle observation synthétique</summary>
        <div className="tools">
          <Field label={r.unit}>
            <input
              type="number"
              min="0"
              value={value}
              onChange={(e) => observe(Number(e.target.value))}
            />
          </Field>
          <Button
            disabled={role !== "Administrateur" || busy}
            onClick={() => run({ type: "sample", id: r.id, value })}
          >
            Simuler la détection
          </Button>
        </div>
        <p>
          {!r.enabled
            ? "Règle désactivée"
            : value >= r.threshold
              ? "Une nouvelle alerte sera créée."
              : "Valeur sous le seuil."}
        </p>
      </details>
    </Panel>
  );
}
export function Rules() {
  const { db } = useSoc();
  return (
    <>
      <p className="notice">
        Les modifications s’appliquent aux futures détections. Chaque alerte
        conserve sa version historique.
      </p>
      <div className="grid">
        {db.rules.map((r) => (
          <Rule key={r.id} r={r} />
        ))}
      </div>
    </>
  );
}
export function Integrations() {
  const { db, role, run, busy } = useSoc(),
    { p } = useFilters(),
    { filtered, events } = select(db, p);
  return (
    <>
      <Panel
        title="Exports synthétiques"
        sub="Événements de la période et des filtres actifs"
      >
        <Export
          events={events.filter((e) => filtered.some((a) => a.id === e.alert))}
        />
        <small>
          EVE inclut uniquement les événements Suricata. ECS, OCSF et CEF
          couvrent les champs communs de la démonstration.
        </small>
      </Panel>
      <div className="grid">
        {db.integrations.map((i) => {
          const good = i.attempts.find((a) => a.ok),
            bad = i.attempts.find((a) => !a.ok);
          return (
            <Panel
              key={i.name}
              title={i.name}
              sub={i.purpose + " · " + i.transport}
            >
              <b>
                {!i.attempts.length
                  ? "Non testé"
                  : i.attempts[0].ok
                    ? "Opérationnel"
                    : "Échec"}
              </b>
              <p>
                Dernier succès · {good ? date(good.time) : "Aucun"}
                <br />
                Dernier échec · {bad ? date(bad.time) : "Aucun"}
              </p>
              <div className="inline">
                {[false, true].map((retry) => (
                  <Button
                    key={String(retry)}
                    disabled={
                      role !== "Administrateur" || busy || (retry && !bad)
                    }
                    onClick={() =>
                      run({ type: "integration", id: i.name, retry })
                    }
                  >
                    {retry ? "Relancer l’envoi" : "Tester la connexion"} ·
                    simulation
                  </Button>
                ))}
              </div>
              <details>
                <summary>Tentatives ({i.attempts.length})</summary>
                {i.attempts.map((a, j) => (
                  <p key={j}>
                    {date(a.time)} · {a.ok ? "Succès" : "Échec"} · {a.detail}
                  </p>
                ))}
              </details>
            </Panel>
          );
        })}
      </div>
    </>
  );
}
export function Settings() {
  const { db, role, run, busy } = useSoc();
  const admin = role === "Administrateur";
  return (
    <>
      <div className="grid">
        <Panel title="Capteurs">
          {db.sensors.map((s) => (
            <div className="setting" key={s.id}>
              <div>
                {s.name}
                <small>
                  {s.enabled ? "Activé" : "Désactivé"} ·{" "}
                  {s.last ? date(s.last) : "Aucune télémétrie"}
                </small>
              </div>
              <Button
                disabled={!admin || busy}
                onClick={() =>
                  run({ type: "sensor", id: s.id, enabled: !s.enabled })
                }
              >
                {s.enabled ? "Désactiver" : "Activer"}
              </Button>
            </div>
          ))}
        </Panel>
        <Panel title="Clés API fictives">
          {db.keys.map((k) => (
            <div className="setting" key={k}>
              {k} · ••••••••
              <Button
                disabled={!admin || busy}
                onClick={() => run({ type: "key", id: k, remove: true })}
              >
                Révoquer
              </Button>
            </div>
          ))}
          <Button
            disabled={!admin || busy}
            onClick={() =>
              run({
                type: "key",
                id: "demo-" + (db.audit.length + 1),
                remove: false,
              })
            }
          >
            Créer une clé fictive
          </Button>
        </Panel>
      </div>
      <Panel title="Journal d’audit">
        <Table
          headers={["Horodatage UTC", "Auteur", "Action", "Cible", "Résultat"]}
          rows={db.audit.map((a) => [
            date(a.date),
            a.author,
            a.action,
            a.target,

            a.result,
          ])}
        />
      </Panel>
    </>
  );
}
