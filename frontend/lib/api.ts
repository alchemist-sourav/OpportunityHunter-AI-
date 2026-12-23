import type { HealthStatus } from "@/types";
import { getAccessToken } from "@/lib/supabase-auth";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(input: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${input}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init.headers },
    cache: "no-store",
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: { message: "Unknown error" } }));
    throw new Error(error.error?.message || `Request failed with status ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchWithAuth<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = await getAccessToken();
  if (!token) {
    throw new Error("Your session has expired. Please log in again.");
  }
  return request<T>(endpoint, {
    ...options,
    headers: { ...options.headers, Authorization: `Bearer ${token}` },
  });
}

export async function fetchPublic<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  return request<T>(endpoint, options);
}

export async function fetchHealth(): Promise<HealthStatus> {
  return fetchPublic<HealthStatus>("/api/v1/health");
}
