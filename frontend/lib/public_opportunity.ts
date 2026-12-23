import type {
  OpportunityListItem,
  PublicOpportunityDetail,
} from "@/types";
import { fetchPublic } from "./api";

export async function fetchPublicOpportunities(params: {
  category?: string;
  verification_status?: string;
  location?: string;
  remote_preference?: string;
  experience_level?: string;
  skills?: string;
  search?: string;
  min_salary?: number | null;
  max_salary?: number | null;
  limit?: number;
  offset?: number;
} = {}): Promise<{
  total: number;
  items: OpportunityListItem[];
  limit: number;
  offset: number;
}> {
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      searchParams.append(key, String(value));
    }
  });
  return fetchPublic<{
    total: number;
    items: OpportunityListItem[];
    limit: number;
    offset: number;
  }>(`/public/opportunities?${searchParams.toString()}`);
}

export async function fetchPublicOpportunity(opportunityId: string): Promise<PublicOpportunityDetail> {
  return fetchPublic<PublicOpportunityDetail>(`/public/opportunities/${opportunityId}`);
}
