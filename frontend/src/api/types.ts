export type Role = "Lecture seule" | "Analyste" | "Administrateur";
export type Severity = "Critique" | "Élevée" | "Moyenne" | "Faible";
export type Status =
  | "Nouvelle"
  | "En investigation"
  | "Escaladée"
  | "Vrai positif"
  | "Faux positif";
export interface Tenant {
  id: string;
  name: string;
}
export interface Asset {
  id: string;
  name: string;
  type: string;
  ip: string;
  subscription: string;
  group: string;
  region: string;
  vnet: string;
  subnet: string;
  namespace?: string;
}
export interface Sensor {
  id: string;
  name: string;
  enabled: boolean;
  last: number | null;
}
export interface DetectionRule {
  id: string;
  name: string;
  engine: string;
  source: string;
  version: number;
  enabled: boolean;
  threshold: number;
  unit: string;
  modified: number;
}
export interface DetectionEvent {
  id: string;
  alert: string;
  time: number;
  received: number;
  asset: string;
  sensor: string;
  source: string;
  src: string;
  dst: string;
  proto: string;
  bytes: number | null;
  count: number;
  flow: boolean;
  payload?: string;
}
export interface Feedback {
  author: string;
  date: number;
  reason: string;
  decision: Status;
}
export interface Alert {
  id: string;
  title: string;
  asset: string;
  sensor: string;
  rule: string;
  version: number;
  threshold: number;
  unit: string;
  severity: Severity;
  status: Status;
  risk: number;
  confidence: number | null;
  tactic: string;
  technique: string;
  grouping: string;
  enrichment?: {
    ip: string;
    country: string;
    reputation: string;
    source: string;
  };
  feedback: Feedback[];
}
export interface Case {
  id: string;
  alerts: string[];
  reason: string;
  created: number;
}
export interface PlaybookRun {
  id: string;
  alert: string;
  started: number;
  finished: number;
  status: string;
  result: string;
}
export interface Integration {
  name: string;
  transport: string;
  purpose: string;
  attempts: { time: number; ok: boolean; detail: string }[];
}
export interface AuditEntry {
  date: number;
  author: string;
  action: string;
  target: string;
  tenant: string;
  result: string;
}
export interface Workspace {
  tenant: Tenant;
  assets: Asset[];
  sensors: Sensor[];
  rules: DetectionRule[];
  events: DetectionEvent[];
  alerts: Alert[];
  cases: Case[];
  runs: PlaybookRun[];
  integrations: Integration[];
  audit: AuditEntry[];
  members: { name: string; role: Role }[];
  keys: string[];
}
export type Command =
  | { type: "grant"; id: string; role: Role }
  | { type: "triage"; ids: string[]; status: Status; reason: string }
  | { type: "case"; ids: string[]; reason: string }
  | { type: "playbook"; id: string }
  | { type: "rule"; id: string; threshold: number; enabled: boolean }
  | { type: "sample"; id: string; value: number }
  | { type: "integration"; id: string; retry: boolean }
  | { type: "sensor"; id: string; enabled: boolean }
  | { type: "key"; id: string; remove: boolean };
export interface Client {
  read(tenant: string): Promise<Workspace>;
  execute(
    tenant: string,
    role: Role,
    command: Command,
    requestId: string,
  ): Promise<void>;
}
export interface WebhookEnvelope {
  tenant: string;
  event: "alert.updated";
  alertId: string;
  timestamp: number;
  deliveryId: string;
}

export interface RestCommandRequest {
  tenant: string;
  command: Command;
  requestId: string;
}
