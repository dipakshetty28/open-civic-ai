import { redirect } from "next/navigation";
import { api, type Workspace } from "@/lib/api";

export async function resolveWorkspace(searchParams: Promise<{ workspace?: string }>): Promise<{ workspaces: Workspace[]; workspace?: Workspace }> {
  const params = await searchParams;
  let workspaces: Workspace[];
  try { workspaces = await api<Workspace[]>("/api/v1/workspaces"); } catch { redirect("/"); }
  return { workspaces, workspace: workspaces.find(w => w.id === params.workspace) ?? workspaces[0] };
}
