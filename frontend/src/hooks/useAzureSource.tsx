import { createContext, useContext, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { readAzure, type AzureBatch } from "../api/azure";

type Scope = { cidrs: string; mac: string };
type Source = Scope &
  (
    | { kind: "live" }
    | { kind: "import" | "paused"; name: string; batch: AzureBatch }
  );
const key = "smart-ids:azure:source:v1";
const lab: Source = {
  kind: "live",
  cidrs: "10.20.1.4/32",
  mac: "7C:1E:52:8D:EB:C4",
};

function restore(): Source {
  try {
    const s = JSON.parse(sessionStorage.getItem(key) || "null");
    if (
      s &&
      typeof s.cidrs === "string" &&
      typeof s.mac === "string" &&
      (s.kind === "live" ||
        (["paused", "import"].includes(s.kind) &&
          typeof s.name === "string" &&
          Array.isArray(s.batch?.windows) &&
          Array.isArray(s.batch?.alerts)))
    )
      return s;
  } catch {
    /* Le stockage de session peut être désactivé. */
  }
  return lab;
}

function useSourceState() {
  const [source, setSource] = useState<Source>(restore);
  const [storageWarning, warn] = useState("");
  const query = useQuery({
    queryKey: ["azure-live", source.cidrs, source.mac],
    queryFn: ({ signal }) => readAzure(source.cidrs, source.mac, signal),
    enabled: source.kind === "live",
    refetchInterval: 15000,
    retry: false,
  });
  function activate(next: Source) {
    setSource(next);
    try {
      sessionStorage.setItem(key, JSON.stringify(next));
      warn("");
    } catch {
      try {
        sessionStorage.removeItem(key);
      } catch {
        /* Stockage inaccessible. */
      }
      warn(
        "Ce lot est disponible dans la page. Le navigateur ne peut pas le conserver après rechargement.",
      );
    }
  }
  const live = source.kind === "live";
  return {
    source,
    activate,
    data: live ? query.data : source.batch,
    busy: live && query.isFetching,
    error: live ? query.error?.message : undefined,
    retry: query.refetch,
    storageWarning,
  };
}
const Context = createContext<ReturnType<typeof useSourceState> | null>(null);
export function AzureProvider({ children }: { children: ReactNode }) {
  const state = useSourceState();
  return <Context.Provider value={state}>{children}</Context.Provider>;
}
export function useAzureSource() {
  const value = useContext(Context);
  if (!value) throw Error("Source Azure indisponible.");
  return value;
}
