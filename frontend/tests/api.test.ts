import test from "node:test";
import assert from "node:assert/strict";
import { client } from "../src/api/client.ts";
import { select, isOpen } from "../src/api/selectors.ts";
const data = new Map<string, string>();
Object.defineProperty(globalThis, "localStorage", {
  value: {
    getItem: (k: string) => data.get(k),
    setItem: (k: string, v: string) => data.set(k, v),
  },
});
test("compteurs, qualification, audit et cloisonnement", async () => {
  const db = await client.read("laboratoire"),
    p = new URLSearchParams("severity=Critique&status=Ouverte");
  const result = select(db, p);
  assert.equal(
    result.filtered.length,
    result.alerts.filter((a) => isOpen(a) && a.severity === "Critique").length,
  );
  const id = result.filtered[0].id;
  await client.execute(
    "laboratoire",
    "Analyste",
    {
      type: "triage",
      ids: [id],
      reason: "Revue synthétique",
      status: "Faux positif",
    },
    "1",
  );
  const next = await client.read("laboratoire");
  assert.equal(select(next, p).filtered.length, result.filtered.length - 1);
  assert.equal(next.audit[0].target, id);
  assert.equal(next.alerts.find((a) => a.id === id)?.feedback.length, 1);
  await assert.rejects(
    client.execute("inconnu", "Administrateur", { type: "playbook", id }, "2"),
  );
});
test("permissions et idempotence des dossiers et playbooks", async () => {
  const db = await client.read("laboratoire"),
    id = db.alerts[0].id;
  const actions = [
    { type: "case", ids: [id], reason: "Test" },
    { type: "playbook", id },
  ] as const;
  for (const action of actions) {
    const cmd = action.type === "case" ? { ...action, ids: [id] } : action;
    await assert.rejects(
      client.execute("laboratoire", "Lecture seule", cmd, "refus"),
    );
    await client.execute("laboratoire", "Analyste", cmd, action.type);
    await client.execute("laboratoire", "Analyste", cmd, action.type);
  }
  const next = await client.read("laboratoire");
  assert.equal(next.cases.length, 1);
  assert.equal(next.runs.length, 1);
  const r = db.rules[0],
    cmd = { type: "rule" as const, id: r.id, threshold: 4, enabled: false };
  await assert.rejects(client.execute("laboratoire", "Lecture seule", cmd, "r"));
  await client.execute("laboratoire", "Administrateur", cmd, "r");
  assert.equal((await client.read("laboratoire")).rules[0].version, r.version + 1);
  assert.equal(
    (await client.read("laboratoire")).alerts[0].version,
    db.alerts[0].version,
  );
});

test("les futures détections suivent la nouvelle version et le seuil", async () => {
  const db = await client.read("laboratoire");
  const r = db.rules[0];
  await client.execute(
    "laboratoire",
    "Administrateur",
    { type: "rule", id: r.id, threshold: 10, enabled: true },
    "policy",
  );
  await client.execute(
    "laboratoire",
    "Administrateur",
    { type: "sample", id: r.id, value: 9 },
    "normal",
  );
  assert.equal((await client.read("laboratoire")).alerts.length, db.alerts.length);
  await client.execute(
    "laboratoire",
    "Administrateur",
    { type: "sample", id: r.id, value: 12 },
    "positive",
  );
  const next = await client.read("laboratoire");
  assert.equal(next.alerts.length, db.alerts.length + 1);
  assert.equal(next.alerts.at(-1)?.version, r.version + 1);
  assert.equal(next.alerts[0].version, db.alerts[0].version);
});
