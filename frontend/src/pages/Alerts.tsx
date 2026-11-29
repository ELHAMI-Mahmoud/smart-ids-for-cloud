import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button } from "../components/ui/button";
import {
  Panel,
  Field,
  AlertRows,
  Badge,
  Empty,
  Table,
} from "../components/shared";
import { useSoc, useFilters } from "../hooks/useSoc";
import { levels } from "../api/seed";
import { date, select } from "../api/selectors";
import { download, serialize, formats, type Format } from "../api/export";
import type { Status, DetectionEvent } from "../api/types";
export function Export({ events }: { events: DetectionEvent[] }) {
  const { db } = useSoc(),
    [format, set] = useState<Format>("ECS");
  return (
    <div className="inline">
      <select
        aria-label="Format d’export"
        value={format}
        onChange={(e) => set(e.target.value as Format)}
      >
        {formats.map((f) => (
          <option key={f}>{f}</option>
        ))}
      </select>
      <Button
        disabled={
          !events.some((e) => format !== "EVE" || e.source === "Suricata EVE")
        }
        onClick={() => download(db, events, format)}
      >
        Exporter
      </Button>
    </div>
  );
}
const decisions: Status[] = [
  "En investigation",
  "Vrai positif",
  "Faux positif",
  "Escaladée",
];
function Actions({ ids }: { ids: string[] }) {
  const { run, role, busy } = useSoc(),
    [reason, set] = useState(""),
    [act, action] = useState<string>(decisions[0]);
  if (role === "Lecture seule")
    return (
      <small>Consultation seule · Traitement réservé aux analystes.</small>
    );
  return (
    <form
      className="tools"
      onSubmit={async (e) => {
        e.preventDefault();
        if (
          await run(
            act === "Créer un dossier"
              ? { type: "case", ids, reason }
              : { type: "triage", ids, reason, status: act as Status },
          )
        )
          set("");
      }}
    >
      <Field label="Décision">
        <select value={act} onChange={(e) => action(e.target.value)}>
          {[...decisions, "Créer un dossier"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </Field>
      <Field label="Justification">
        <input required value={reason} onChange={(e) => set(e.target.value)} />
      </Field>
      <Button
        variant="default"
        disabled={busy || !ids.length || !reason.trim()}
      >
        Appliquer à {ids.length} alerte(s)
      </Button>
    </form>
  );
}
export function Alerts() {
  const { db } = useSoc(),
    { p, update } = useFilters(),
    { events, filtered, matches } = select(db, p);
  const [sel, set] = useState<string[]>([]);
  const selected = sel.filter((id) => filtered.some((a) => a.id === id)),
    sort = p.get("sort") || "Récentes";
  const list = [...filtered].sort((a, b) =>
    sort === "Risque"
      ? b.risk - a.risk
      : sort === "Occurrences"
        ? matches.get(b.id)!.length - matches.get(a.id)!.length
        : matches.get(b.id)![0].time - matches.get(a.id)![0].time,
  );
  const max = Math.max(1, Math.ceil(list.length / 10)),
    page = Math.max(1, Math.min(max, Number(p.get("page")) || 1));
  const options = [
    ["severity", "Gravité", levels],
    ["sensor", "Capteur", db.sensors.map((s) => s.id)],
    ["tactic", "Tactique MITRE", [...new Set(db.alerts.map((a) => a.tactic))]],
    ["status", "Statut", ["Ouverte", "Nouvelle", ...decisions]],
  ] as const;
  return (
    <Panel
      title="File de triage"
      sub={filtered.length + " alertes dans la sélection filtrée"}
      side={
        <Export
          events={events.filter((e) =>
            (selected.length ? selected : filtered.map((a) => a.id)).includes(
              e.alert,
            ),
          )}
        />
      }
    >
      <div className="tools">
        <Field label="Recherche">
          <input
            type="search"
            placeholder="Détection, ID, ressource, IP…"
            value={p.get("q") || ""}
            onChange={(e) => update("q", e.target.value)}
          />
        </Field>
        {options.map(([k, label, values]) => (
          <Field key={k} label={label}>
            <select
              value={p.get(k) || ""}
              onChange={(e) => update(k, e.target.value)}
            >
              <option value="">Tous</option>
              {values.map((v) => (
                <option key={v} value={v}>
                  {db.sensors.find((s) => s.id === v)?.name || v}
                </option>
              ))}
            </select>
          </Field>
        ))}
        <Field label="Tri">
          <select value={sort} onChange={(e) => update("sort", e.target.value)}>
            {["Récentes", "Risque", "Occurrences"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </Field>
      </div>
      <div className="chips">
        {["q", ...options.map((o) => o[0])]
          .filter((k) => p.get(k))
          .map((k) => (
            <button key={k} onClick={() => update(k, "")}>
              {p.get(k)} ×
            </button>
          ))}
      </div>
      <AlertRows
        alerts={list.slice((page - 1) * 10, page * 10)}
        selected={selected}
        toggle={(id) =>
          set(sel.includes(id) ? sel.filter((s) => s !== id) : [...sel, id])
        }
      />
      <div className="pager">
        <button
          disabled={page <= 1}
          onClick={() => update("page", String(page - 1))}
        >
          Précédent
        </button>{" "}
        Page {page} / {max}{" "}
        <button
          disabled={page >= max}
          onClick={() => update("page", String(page + 1))}
        >
          Suivant
        </button>
      </div>
      {selected.length > 0 && (
        <>
          <h3>{selected.length} alertes cochées dans les résultats filtrés</h3>
          <Actions ids={selected} />
        </>
      )}
    </Panel>
  );
}
export function Detail() {
  const { db, role, run, busy } = useSoc(),
    { id } = useParams(),
    { url } = useFilters(),
    a = db.alerts.find((a) => a.id === id);
  if (!a) return <Empty />;
  const es = db.events
      .filter((e) => e.alert === id)
      .sort((a, b) => a.time - b.time),
    first = es[0],
    last = es[es.length - 1],
    asset = db.assets.find((s) => s.id === a.asset)!,
    r = db.rules.find((r) => r.id === a.rule)!;
  return (
    <>
      <Link to={url("/alertes")}>← Retour à la liste</Link>
      <Panel
        title={a.title}
        sub={
          a.id +
          " · " +
          asset.name +
          " · " +
          date(first.time) +
          " — " +
          date(last.time) +
          " UTC"
        }
        side={<Badge value={a.severity} />}
      >
        <div className="fact">
          <b>{a.status}</b>
          <span>Risque {a.risk}/100</span>
          <span>
            Confiance ML ·{" "}
            {a.confidence === null
              ? "Non applicable"
              : Math.round(a.confidence * 100) + " % (synthétique)"}
          </span>
        </div>
        <h3>Pourquoi cette alerte ?</h3>
        <p>
          {r.engine} · {r.source} · version historique {a.version}. {es.length}{" "}
          occurrences observées en cinq minutes.
        </p>
        <p>
          {a.unit === "Mo / 5 min"
            ? "Volume sortant observé " +
              (es.reduce((s, e) => s + (e.bytes ?? 0), 0) / 1e6).toFixed(1) +
              " Mo. Niveau habituel synthétique 12 Mo."
            : "Valeur observée " +
              Math.max(...es.map((e) => e.count)) +
              " " +
              a.unit +
              "."}{" "}
          Référence de déclenchement {a.threshold} {a.unit}.
        </p>
        <p>{a.grouping}</p>
      </Panel>
      <div className="grid">
        <Panel title="Décision de l’analyste">
          <Actions ids={[a.id]} />
          {a.feedback.map((f, i) => (
            <p key={i}>
              {date(f.date)} · {f.author} · {f.decision} · {f.reason}
            </p>
          ))}
        </Panel>
        <Panel title="Dossiers et playbooks">
          {db.cases
            .filter((c) => c.alerts.includes(a.id))
            .map((c) => (
              <details key={c.id}>
                <summary>Ouvrir {c.id}</summary>
                <p>
                  {c.reason} · {date(c.created)}
                </p>
                {c.alerts.map((id) => (
                  <Link key={id} to={url("/alertes/" + id)}>
                    {id}{" "}
                  </Link>
                ))}
              </details>
            ))}
          <Button
            disabled={role === "Lecture seule" || busy}
            onClick={() => run({ type: "playbook", id: a.id })}
          >
            Simuler le playbook
          </Button>
          {db.runs
            .filter((r) => r.alert === id)
            .map((r) => (
              <p key={r.id}>
                {r.id} · {r.status} · {date(r.started)} — {date(r.finished)} ·{" "}
                {r.result}
              </p>
            ))}
        </Panel>
      </div>
      <Panel title="Chronologie et preuves">
        <Table
          headers={[
            "Observation UTC",
            "Occurrence",
            "Source",
            "Destination",
            "Type",
          ]}
          rows={es.map((e) => [date(e.time), e.id, e.src, e.dst, e.source])}
        />
        <details>
          <summary>Événements JSON et payload</summary>
          <pre>
            {JSON.stringify(
              es.map((e) =>
                e.source === "Suricata EVE"
                  ? JSON.parse(serialize(db, [e], "EVE"))
                  : e,
              ),
              null,
              2,
            )}
          </pre>
          <p>{last.payload ?? "Payload indisponible"}</p>
        </details>
      </Panel>
      <div className="grid">
        <Panel title="Contexte Azure et enrichissements">
          <Link to={url("/ressources", { asset: asset.id })}>{asset.name}</Link>
          <p>
            {asset.region} · {asset.group} · {asset.vnet}
          </p>
          <p>
            {a.enrichment
              ? [
                  a.enrichment.ip,
                  a.enrichment.country,
                  a.enrichment.reputation,
                  a.enrichment.source,
                ].join(" · ")
              : "Réputation et géolocalisation indisponibles dans cet instantané."}
          </p>
          <p>CVE · Aucune référence établie.</p>
        </Panel>
        <Panel title="MITRE ATT&CK et alertes liées">
          <p>
            {a.tactic} {a.technique}{" "}
            {a.technique && "· Association synthétique au scénario " + a.title}
          </p>
          <small>Même ressource Azure</small>
          <div className="chips">
            {db.alerts
              .filter((x) => x.asset === a.asset && x.id !== a.id)
              .map((x) => (
                <Link key={x.id} to={url("/alertes/" + x.id)}>
                  {x.id}
                </Link>
              ))}
          </div>
        </Panel>
      </div>
    </>
  );
}
