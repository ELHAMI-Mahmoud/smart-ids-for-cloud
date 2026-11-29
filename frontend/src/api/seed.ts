import type { Workspace, Severity } from "./types.ts";
export const NOW = Date.UTC(2026, 10, 24, 16);
export const HOUR = 3600000;
export const levels: Severity[] = ["Critique", "Élevée", "Moyenne", "Faible"];
const patterns = [
  [
    "Communication C2 suspectée",
    "Signature",
    "Suricata EVE",
    "Commande et contrôle",
    "T1071.001",
    "occurrences",
  ],
  [
    "Transfert sortant inhabituel",
    "Anomalie",
    "Azure VNet",
    "Non mappée",
    "",
    "Mo / 5 min",
  ],
  [
    "Échecs SSH répétés",
    "Signature",
    "Linux",
    "Accès aux identifiants",
    "T1110",
    "échecs",
  ],
  [
    "Reconnaissance de services",
    "Hybride",
    "Azure VNet",
    "Découverte",
    "T1046",
    "ports",
  ],
  [
    "Connexion Entra inhabituelle",
    "Anomalie",
    "Entra ID",
    "Non mappée",
    "",
    "écart normalisé",
  ],
  [
    "Arrêt du service de journalisation",
    "Signature",
    "Linux",
    "Non mappée",
    "",
    "occurrences",
  ],
];
const connectors = [
  ["Microsoft Sentinel", "HTTPS", "Centralisation SIEM"],
  ["Wazuh", "HTTPS", "Collecte des événements"],
  ["Elastic", "HTTPS", "Indexation ECS"],
  ["Splunk HEC", "HTTPS", "Ingestion SIEM"],
  ["TheHive", "REST", "Gestion des dossiers"],
  ["Shuffle", "Webhook HTTPS", "Orchestration SOAR"],
  ["Cortex", "REST", "Enrichissement"],
  ["Webhooks", "HTTPS", "Notification"],
  ["Syslog / CEF", "Syslog TCP", "Journalisation CEF"],
];
export function seed(id: string): Workspace {
  if (id !== "laboratoire") throw Error("Espace indisponible.");
  const tenant = { id, name: "Laboratoire Azure" };
  const prefix = "SOC";
  const names = ["vm-1", "vm-2", "stockage-journaux"];
  const assets = names.map((name, i) => ({
    id: prefix + "-res-" + i,
    name,
    type: ["VM", "VM", "Stockage"][i],
    ip: "10.20.1." + (4 + i),
    subscription: "sub-" + id,
    group: "rg-" + id,
    region: "France Centre",
    vnet: "vnet-" + id,
    subnet: "laboratoire",
  }));
  const sensors = ["Réseau", "Identité", "Workloads"].map((name, i) => ({
    id: prefix + "-s" + i,
    name,
    enabled: true,
    last: null as number | null,
  }));
  const rules = patterns.map(([name, engine, source, , , unit], i) => ({
    id: prefix + "-r" + i,
    name,
    engine,
    source,
    threshold: [1, 50, 8, 20, 3, 1][i],
    unit,
    enabled: true,
    version: 2,
    modified: NOW - 48 * HOUR,
  }));
  const db: Workspace = {
    tenant,
    assets,
    sensors,
    rules,
    alerts: [],
    events: [],
    cases: [],
    runs: [],
    audit: [],
    members: [],
    keys: ["collector-01"],
    integrations: connectors.map(([name, transport, purpose], i) => ({
      name,
      transport,
      purpose,
      attempts:
        i % 4 === 3
          ? []
          : [
              {
                time: NOW - (i + 1) * HOUR,
                ok: i !== 2,
                detail: "Livraison synthétique",
              },
            ],
    })),
  };
  for (let i = 0; i < 46; i++) {
    const k = i % 6,
      rule = rules[k],
      asset = assets[[0, 1, 1, 0, 1, 0][k]],
      sensor = sensors[[0, 0, 2, 0, 1, 2][k]];
    const aid = prefix + "-" + String(840 + i);
    const end =
      NOW - (i < 32 ? (i / 32) ** 1.6 * 23.6 : (i - 30) * 7) * HOUR - 15000;
    db.alerts.push({
      id: aid,
      title: rule.name,
      asset: asset.id,
      sensor: sensor.id,
      rule: rule.id,
      version: 2,
      threshold: rule.threshold,
      unit: rule.unit,
      severity: levels[[0, 1, 1, 2, 2, 3][k]],
      status:
        i % 7 === 6
          ? "Vrai positif"
          : i % 4 === 3
            ? "En investigation"
            : "Nouvelle",
      risk: [94, 82, 76, 65, 55, 38][k],
      confidence: k === 3 ? 0.87 : null,
      tactic: patterns[k][3],
      technique: patterns[k][4],
      enrichment:
        k === 0
          ? {
              ip: "203.0.113." + (1 + (i % 9)),
              country: "France (scénario)",
              reputation: "Indicateur C2 du scénario",
              source: "Liste de réputation synthétique",
            }
          : undefined,
      grouping:
        "Même ressource, même signature ou modèle, fenêtre de cinq minutes.",
      feedback: [],
    });
    for (let j = 0; j < 2 + (i % 5); j++) {
      const time = end - j * 25000,
        flow = [0, 1, 3].includes(k);
      db.events.push({
        id: aid + "-e" + j,
        alert: aid,
        time,
        received: time + 1800,
        asset: asset.id,
        sensor: sensor.id,
        source: rule.source,
        src: k === 2 || k === 4 ? "198.51.100." + (1 + (i % 9)) : asset.ip,
        dst:
          k === 2 || k === 4
            ? asset.ip
            : k === 3
              ? assets[1].ip
              : "203.0.113." + (1 + (i % 9)),
        proto: flow ? "TCP" : "Journal",
        flow,
        bytes: flow ? (k === 1 ? 65000000 : 9873) * (1 + j) : null,
        count: rule.threshold + j + 1,
        payload: k === 0 ? "HTTP /beacon (extrait synthétique)" : undefined,
      });
      sensor.last = Math.max(sensor.last ?? 0, time + 1800);
    }
  }
  return db;
}
