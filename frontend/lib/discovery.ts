import type {
  DiscoveryCancelResponse,
  DiscoveryHistoryResponse,
  DiscoveryJob,
  DiscoverySearchRequest,
} from "@/types";
import { fetchWithAuth } from "./api";

export async function startDiscoverySearch(payload: DiscoverySearchRequest): Promise<DiscoveryJob> {
  return fetchWithAuth<DiscoveryJob>("/discovery/search", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getDiscoveryJob(jobId: string): Promise<DiscoveryJob> {
  return fetchWithAuth<DiscoveryJob>(`/discovery/${jobId}`);
}

export async function cancelDiscoveryJob(jobId: string): Promise<DiscoveryCancelResponse> {
  return fetchWithAuth<DiscoveryCancelResponse>(`/discovery/${jobId}/cancel`, {
    method: "POST",
  });
}

export async function getDiscoveryHistory(
  limit = 20,
  offset = 0,
): Promise<DiscoveryHistoryResponse> {
  return fetchWithAuth<DiscoveryHistoryResponse>(`/discovery?limit=${limit}&offset=${offset}`);
}
