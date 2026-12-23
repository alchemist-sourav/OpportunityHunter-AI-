import type { ApplicationListResponse, ApplicationListItem } from "@/types";
import { fetchWithAuth } from "./api";

export async function fetchApplications(params: {
  limit?: number;
  offset?: number;
}): Promise<ApplicationListResponse> {
  const searchParams = new URLSearchParams();
  if (params.limit !== undefined) {
    searchParams.append('limit', String(params.limit));
  }
  if (params.offset !== undefined) {
    searchParams.append('offset', String(params.offset));
  }
  return fetchWithAuth<ApplicationListResponse>(`/applications?${searchParams.toString()}`);
}

export async function fetchApplication(applicationId: string): Promise<ApplicationListItem> {
  return fetchWithAuth<ApplicationListItem>(`/applications/${applicationId}`);
}

export async function updateApplication(
  applicationId: string,
  payload: { status?: string; notes?: string; deadline?: string | null }
): Promise<ApplicationListItem> {
  return fetchWithAuth<ApplicationListItem>(`/applications/${applicationId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function updateApplicationStatus(
  applicationId: string,
  status: string
): Promise<ApplicationListItem> {
  return updateApplication(applicationId, { status });
}

export async function deleteApplication(applicationId: string): Promise<void> {
  await fetchWithAuth<void>(`/applications/${applicationId}`, {
    method: 'DELETE',
  });
}
