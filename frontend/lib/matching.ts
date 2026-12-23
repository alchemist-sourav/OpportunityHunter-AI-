import type {
  MatchingRecommendationsResponse,
  MatchingRecommendationsRequest,
  MatchDetail,
  MatchingRecalculateResponse,
} from "@/types";
import { fetchWithAuth } from "./api";

export async function fetchRecommendations(params: MatchingRecommendationsRequest = {}): Promise<{
  total: number;
  items: any[];
  limit: number;
  offset: number;
}> {
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      searchParams.append(key, String(value));
    }
  });
  return fetchWithAuth(`/matching/recommendations?${searchParams.toString()}`);
}

export async function fetchOpportunityMatch(opportunityId: string): Promise<any> {
  return fetchWithAuth(`/matching/${opportunityId}`);
}

export async function recalculateMatches(): Promise<{
  recalculated_count: number;
  message: string;
}> {
  return fetchWithAuth(`/matching/recalculate`, {
    method: 'POST',
  });
}
