import type {
  Opportunity,
  OpportunityListItem,
  OpportunityListResponse,
  OpportunityExtractRequest,
  OpportunityExtractResponse,
  OpportunityVerifyRequest,
  OpportunityVerifyResponse,
  OpportunitySourcesResponse,
  OpportunitySource,
} from "@/types";
import { fetchWithAuth } from "./api";

export async function fetchOpportunities(params: {
  category?: string;
  verification_status?: string;
  source_domain?: string;
  location?: string;
  remote_preference?: string;
  skills?: string;
  search?: string;
  is_public?: boolean;
  limit?: number;
  offset?: number;
} = {}): Promise<OpportunityListResponse> {
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      searchParams.append(key, String(value));
    }
  });
  return fetchWithAuth<OpportunityListResponse>(`/opportunities?${searchParams.toString()}`);
}

export async function fetchOpportunity(opportunityId: string): Promise<Opportunity> {
  return fetchWithAuth<Opportunity>(`/opportunities/${opportunityId}`);
}

export async function extractFromDiscoveryJob(payload: OpportunityExtractRequest): Promise<OpportunityExtractResponse> {
  return fetchWithAuth<OpportunityExtractResponse>(`/opportunities/extract/${payload.job_id}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function verifyOpportunity(opportunityId: string): Promise<OpportunityVerifyResponse> {
  return fetchWithAuth<OpportunityVerifyResponse>(`/opportunities/${opportunityId}/verify`, {
    method: 'POST',
  });
}

export async function batchVerifyOpportunities(payload: OpportunityVerifyRequest): Promise<OpportunityVerifyResponse> {
  return fetchWithAuth<OpportunityVerifyResponse>(`/opportunities/verify/batch`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function fetchOpportunitySources(opportunityId: string): Promise<OpportunitySource[]> {
  const response = await fetchWithAuth<OpportunitySourcesResponse>(
    `/opportunities/${opportunityId}/sources`
  );
  return response.sources;
}
