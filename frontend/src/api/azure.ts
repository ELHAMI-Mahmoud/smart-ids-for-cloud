export interface AzureAlert {
  id: string;
  window: string;
  src_ip: string;
  dst_ip: string;
  rule: string;
  value: number;
  threshold: number;
  unit: string;
}
export interface AzureBatch {
  alerts: AzureAlert[];
  observations?: {
    timestamp: string;
    src_ip: string;
    dst_ip: string;
    dst_port: number;
    protocol: number;
    direction: string;
    bytes: number;
  }[];
  windows: {
    window: string;
    host: string;
    flow_count: number;
    bytes_out: number;
  }[];
  diagnostics: { status: string; reason: string; count: number }[];
  files: number;
  retained: number;
  latest: string | null;
  checked: string;
  issues: string[];
}
export async function readAzure(
  cidrs: string,
  mac: string,
  signal: AbortSignal,
  file?: File,
): Promise<AzureBatch> {
  const query = new URLSearchParams({ cidrs, mac });
  const endpoint = new URL(
    "/api/azure/" + (file ? "import" : "live"),
    window.location.origin,
  );
  const help =
    "Ouvrez la console sur le port 8765. Si le projet tourne sur une VM, utilisez le transfert de ce port vers votre poste.";
  const response = await fetch(endpoint.href + "?" + query, {
    signal,
    method: file ? "POST" : "GET",
    body: file,
    cache: "no-store",
  }).catch((error: unknown) => {
    if (signal.aborted) throw error;
    throw Error(`Aucune réponse de ${endpoint.href}. ${help}`);
  });
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw Error(
      response.status === 413
        ? "Le serveur refuse un fichier de cette taille."
        : `Réponse HTTP ${response.status} au format inattendu depuis ${endpoint.href}. ${help}`,
    );
  const data = await response.json();
  if (!response.ok)
    throw Error(data.error || "Lecture des journaux impossible.");
  return data;
}
export function exportAzure(alerts: AzureAlert[], format: "ecs" | "json") {
  const content =
    format === "ecs"
      ? alerts
          .map((a) =>
            JSON.stringify({
              "@timestamp": a.window,
              event: {
                id: a.id,
                kind: "alert",
                module: "smart_ids",
                dataset: "smart_ids.azure_flow",
              },
              rule: { name: a.rule },
              source: { ip: a.src_ip },
              ...(a.dst_ip === "Toutes"
                ? {}
                : { destination: { ip: a.dst_ip } }),
              smart_ids: {
                value: a.value,
                threshold: a.threshold,
                unit: a.unit,
              },
            }),
          )
          .join("\n")
      : JSON.stringify({ schema: "smart_ids.alerts.v1", alerts }, null, 2);
  const url = URL.createObjectURL(
    new Blob([content], {
      type: format === "ecs" ? "application/x-ndjson" : "application/json",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "smart-ids-azure." + (format === "ecs" ? "ndjson" : "json");
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
