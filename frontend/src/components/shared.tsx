import { cloneElement, useId, type ReactElement, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, ShieldAlert } from "lucide-react";
import { levels } from "../api/seed";
import { date, select } from "../api/selectors";
import type { Alert } from "../api/types";
import { useSoc, useFilters } from "../hooks/useSoc";
export function Badge({ value }: { value: string }) {
  return (
    <span className={"badge b" + levels.findIndex((s) => s === value)}>
      <i />
      {value}
    </span>
  );
}
export function Panel({
  title,
  sub,
  side,
  children,
}: {
  title: string;
  sub?: string;
  side?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{title}</h2>
          {sub && <small>{sub}</small>}
        </div>
        {side}
      </div>
      {children}
    </section>
  );
}
export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactElement<{ id?: string }>;
}) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {cloneElement(children, { id })}
    </div>
  );
}
export function Table({
  headers,
  rows,
}: {
  headers: string[];
  rows: ReactNode[][];
}) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {headers.map((s, i) => (
              <th key={i}>{s}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((s, j) => (
                <td key={j}>{s}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && (
        <p className="empty">Aucun résultat sur ce périmètre.</p>
      )}
    </div>
  );
}
export function AlertRows({
  alerts,
  selected,
  toggle,
}: {
  alerts: Alert[];
  selected?: string[];
  toggle?: (id: string) => void;
}) {
  const { db } = useSoc(),
    { p, url } = useFilters(),
    { matches } = select(db, p);
  return (
    <Table
      headers={[
        ...(toggle ? ["Choix"] : []),
        "Détection",
        "Ressource",
        "Gravité",
        "Statut",
        "Dernière observation",
        "Occ.",
      ]}
      rows={alerts.map((a) => [
        ...(toggle
          ? [
              <input
                type="checkbox"
                aria-label={"Sélectionner " + a.id}
                checked={selected?.includes(a.id)}
                onChange={() => toggle(a.id)}
              />,
            ]
          : []),
        <Link className="alert-title" to={url("/alertes/" + a.id)}>
          {a.title}
          <small>
            {a.id} · {db.rules.find((r) => r.id === a.rule)?.source}
          </small>
        </Link>,
        db.assets.find((s) => s.id === a.asset)?.name,
        <Badge value={a.severity} />,
        a.status,
        date(Math.max(...(matches.get(a.id) || []).map((e) => e.time))),
        matches.get(a.id)?.length,
      ])}
    />
  );
}
export function More() {
  const { url } = useFilters();
  return (
    <Link className="more" to={url("/alertes")}>
      Toutes les alertes <ArrowUpRight size={15} />
    </Link>
  );
}
export function Empty() {
  return (
    <div className="panel empty">
      <ShieldAlert /> Ressource inaccessible.
    </div>
  );
}
