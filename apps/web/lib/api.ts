import { accessToken } from "./auth";
import { env } from "./env";

export class ApiProblem extends Error {
  constructor(public status: number, public problem: Record<string, unknown>) {
    super(String(problem.detail ?? problem.title ?? "API request failed"));
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await accessToken();
  const response = await fetch(`${env.apiBaseUrl}${path}`, {
    ...init,
    cache: init.method && init.method !== "GET" ? "no-store" : "no-store",
    headers: { "content-type": "application/json", ...(token ? { authorization: `Bearer ${token}` } : {}), ...init.headers }
  });
  if (!response.ok) {
    let problem: Record<string, unknown> = { title: response.statusText };
    try { problem = await response.json() as Record<string, unknown>; } catch { /* safe fallback */ }
    throw new ApiProblem(response.status, problem);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export type Workspace = { id: string; name: string; slug: string; status: string; role?: string };
export type Source = { id: string; name: string; source_type: string; base_url?: string; health_status: string; enabled: boolean; version: number };
export type Dataset = { id: string; title: string; description?: string; published: boolean; updated_at: string };
export type Job = { id: string; external_dataset_id: string; state: string; progress: number; updated_at: string; error_message?: string };
