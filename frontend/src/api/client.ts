import { seed, NOW } from "./seed.ts";
import type { Client, Command, Workspace, Role } from "./types.ts";
const key = (tenant: string) => "smart-ids:soc:v1:" + tenant;
function load(tenant: string): { db: Workspace; done: string[] } {
  const initial = seed(tenant);
  const stored = localStorage.getItem(key(tenant));
  if (!stored) return { db: initial, done: [] };
  const saved = JSON.parse(stored);
  return { db: { ...initial, ...saved.db }, done: saved.done };
}
export const permitted = (role: Role, type: Command["type"]) =>
  role === "Administrateur" ||
  (role === "Analyste" && ["case", "triage", "playbook"].includes(type));
export const client: Client = {
  async read(tenant) {
    return load(tenant).db;
  },
  async execute(tenant, role, cmd, requestId) {
    const { db, done } = load(tenant);
    if (!permitted(role, cmd.type)) throw Error("Permissions insuffisantes.");
    if (done.includes(requestId)) return;
    const now = Date.now(),
      author = "Session locale";
    const target = "ids" in cmd ? cmd.ids.join(", ") : cmd.id;
    if (
      cmd.type === "triage" ||
      cmd.type === "case" ||
      cmd.type === "playbook"
    ) {
      const ids = cmd.type === "playbook" ? [cmd.id] : cmd.ids;
      if (!ids.length || ids.some((id) => !db.alerts.some((a) => a.id === id)))
        throw Error("Alerte inaccessible.");
      if ("reason" in cmd && !cmd.reason.trim())
        throw Error("Justification requise.");
    }
    switch (cmd.type) {
      case "triage":
        for (const a of db.alerts.filter((a) => cmd.ids.includes(a.id))) {
          a.status = cmd.status;
          a.feedback.push({
            author,
            date: now,
            reason: cmd.reason,
            decision: cmd.status,
          });
        }
        break;
      case "case":
        db.cases.push({
          id: "DOS-" + (db.cases.length + 1),
          created: now,
          alerts: [...new Set(cmd.ids)],
          reason: cmd.reason,
        });
        break;
      case "playbook":
        db.runs.push({
          id: "RUN-" + (db.runs.length + 1),
          alert: cmd.id,
          started: now,
          finished: now,
          status: "Terminée",
          result: "Collecte de contexte simulée réussie.",
        });
        break;
      case "rule": {
        const r = db.rules.find((r) => r.id === cmd.id);
        if (!r || !Number.isFinite(cmd.threshold) || cmd.threshold <= 0)
          throw Error("Seuil positif et règle du tenant requis.");
        Object.assign(r, {
          version: r.version + 1,
          modified: now,
          enabled: cmd.enabled,
          threshold: cmd.threshold,
        });
        break;
      }
      case "sample": {
        const rule = db.rules.find((r) => r.id === cmd.id);
        if (!rule || !Number.isFinite(cmd.value) || cmd.value < 0)
          throw Error("Observation invalide.");
        if (!rule.enabled || cmd.value < rule.threshold) break;
        const template = db.alerts.find((a) => a.rule === rule.id)!;
        const source = db.events.find((e) => e.alert === template.id)!;
        const id = db.tenant.id + "-sim-" + (db.audit.length + 1);
        db.alerts.push({
          ...template,
          id,
          version: rule.version,
          threshold: rule.threshold,
          status: "Nouvelle",
          feedback: [],
        });
        db.events.push({
          ...source,
          id: id + "-e1",
          alert: id,
          count: cmd.value,
          bytes: rule.unit === "Mo / 5 min" ? cmd.value * 1e6 : source.bytes,
          time: NOW - 2000,
          received: NOW - 200,
        });
        break;
      }
      case "integration": {
        const i = db.integrations.find((i) => i.name === cmd.id);
        if (!i) throw Error("Connecteur inaccessible.");
        i.attempts.unshift({
          time: now,
          ok: true,
          detail: cmd.retry ? "Relance simulée" : "Test simulé",
        });
        break;
      }
      case "sensor": {
        const s = db.sensors.find((s) => s.id === cmd.id);
        if (!s) throw Error("Capteur inaccessible.");
        s.enabled = cmd.enabled;
        break;
      }
      case "grant": {
        const member = db.members.find((m) => m.name === cmd.id);
        if (
          !member ||
          !["Lecture seule", "Analyste", "Administrateur"].includes(cmd.role)
        )
          throw Error("Attribution de rôle invalide.");
        member.role = cmd.role;
        break;
      }
      case "key":
        if (cmd.remove) db.keys = db.keys.filter((k) => k !== cmd.id);
        else if (!db.keys.includes(cmd.id)) db.keys.push(cmd.id);
        break;
    }
    db.audit.unshift({
      date: now,
      author,
      tenant,
      action: cmd.type === "triage" ? cmd.status : cmd.type,
      target,
      result: "Réussi",
    });
    localStorage.setItem(
      key(tenant),
      JSON.stringify({ db, done: [...done, requestId] }),
    );
  },
};
