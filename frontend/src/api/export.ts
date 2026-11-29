import type { DetectionEvent, Workspace } from "./types.ts";
export const formats = ["EVE", "ECS", "OCSF", "CEF"] as const;
export type Format = (typeof formats)[number];
export function serialize(
  db: Workspace,
  events: DetectionEvent[],
  format: Format,
) {
  const rows = events
    .filter((e) => format !== "EVE" || e.source === "Suricata EVE")
    .map((e) => {
      const a = db.alerts.find((a) => a.id === e.alert)!;
      const time = new Date(e.time).toISOString();
      switch (format) {
        case "EVE":
          return JSON.stringify({
            timestamp: time,
            event_type: "alert",
            src_ip: e.src,
            dest_ip: e.dst,
            proto: e.proto,
            alert: { signature: a.title, rev: a.version },
          });
        case "ECS":
          return JSON.stringify({
            "@timestamp": time,
            event: { id: e.id, dataset: e.source },
            source: { ip: e.src },
            destination: { ip: e.dst },
            rule: { name: a.title },
            organization: { id: db.tenant.id },
          });
        case "OCSF":
          return JSON.stringify({
            class_uid: 2004,
            category_uid: 2,
            time: e.time,
            finding_info: { uid: a.id, title: a.title },
            metadata: { uid: e.id },
            cloud: { account: { uid: db.tenant.id } },
          });
        case "CEF":
          return (
            "CEF:0|Smart IDS|Azure SOC|1|" +
            a.rule +
            "|" +
            a.title +
            "|" +
            Math.ceil(a.risk / 10) +
            "|src=" +
            e.src +
            " dst=" +
            e.dst +
            " externalId=" +
            e.id +
            " rt=" +
            e.time
          );
      }
    });
  return rows.join("\n");
}
export function download(
  db: Workspace,
  events: DetectionEvent[],
  format: Format,
) {
  const url = URL.createObjectURL(
    new Blob([serialize(db, events, format)], {
      type: "text/plain;charset=utf-8",
    }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download =
    db.tenant.id +
    "-synthetique-" +
    format +
    (format === "CEF" ? ".cef" : ".ndjson");
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
