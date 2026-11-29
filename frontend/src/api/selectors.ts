import { NOW, HOUR } from "./seed.ts";
import type { Workspace, Alert, DetectionEvent } from "./types.ts";
export const isOpen = (a: Alert) =>
  !["Vrai positif", "Faux positif"].includes(a.status);
export const date = (n: number) =>
  new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  }).format(n);
export function select(db: Workspace, p: URLSearchParams) {
  const period = Number(p.get("period") || 24);
  const events = db.events.filter(
    (e) =>
      e.time >= NOW - ([6, 24, 168].includes(period) ? period : 24) * HOUR &&
      e.time <= NOW,
  );
  const matches = new Map<string, DetectionEvent[]>();
  for (const e of events) {
    const list = matches.get(e.alert) ?? [];
    list.push(e);
    matches.set(e.alert, list);
  }
  const alerts = db.alerts.filter((a) => matches.has(a.id));
  const filtered = alerts.filter((a) => {
    const asset = db.assets.find((s) => s.id === a.asset)!;
    return (
      (!p.get("severity") || a.severity === p.get("severity")) &&
      (!p.get("sensor") || a.sensor === p.get("sensor")) &&
      (!p.get("tactic") || a.tactic === p.get("tactic")) &&
      (!p.get("status") ||
        (p.get("status") === "Ouverte"
          ? isOpen(a)
          : a.status === p.get("status"))) &&
      [
        a.title,
        a.id,
        asset.name,
        asset.ip,
        ...matches.get(a.id)!.flatMap((e) => [e.src, e.dst]),
      ]
        .join(" ")
        .toLowerCase()
        .includes((p.get("q") || "").toLowerCase())
    );
  });
  return { events, matches, alerts, filtered };
}
