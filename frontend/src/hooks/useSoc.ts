import { useOutletContext, useSearchParams } from "react-router-dom";
import type { Workspace, Role, Command } from "../api/types";
export type Context = {
  db: Workspace;
  role: Role;
  run: (cmd: Command) => Promise<boolean>;
  busy: boolean;
};
export const useSoc = () => useOutletContext<Context>();
export function useFilters() {
  const [p, set] = useSearchParams();
  function params(changes: Record<string, string | null> = {}) {
    const q = new URLSearchParams(p);
    for (const [k, v] of Object.entries(changes)) {
      if (v) q.set(k, v);
      else q.delete(k);
    }
    return q;
  }
  return {
    p,
    update: (k: string, v: string) =>
      set(params({ ...(k !== "page" ? { page: null } : {}), [k]: v })),
    url: (path: string, changes?: Record<string, string | null>) =>
      path + "?" + params(changes),
  };
}
