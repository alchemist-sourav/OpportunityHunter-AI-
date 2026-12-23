'use client';

import { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { fetchPublicOpportunities } from '@/lib/public_opportunity';
import type { OpportunityListItem } from '@/types';
import OpportunityCard from '@/components/opportunity/OpportunityCard';
import Card from '@/components/ui/card';
import Button from '@/components/shared/button';

const VERIFICATION_STATUSES = ['unverified', 'active', 'expired', 'closed', 'inaccessible', 'uncertain'];
const OPPORTUNITY_TYPES = ['internship', 'fresher_job', 'full_time_job', 'freelance_project'];
const REMOTE_PREFERENCES = ['remote_only', 'hybrid', 'onsite_only', 'no_preference'];
const EXPERIENCE_LEVELS = ['student', 'fresher', 'junior', 'experienced'];

interface PublicExplorerFilters {
  category: string;
  verification_status: string;
  location: string;
  remote_preference: string;
  experience_level: string;
  skills: string;
  search: string;
  min_salary: string;
  max_salary: string;
}

const initialFilters: PublicExplorerFilters = {
  category: '',
  verification_status: '',
  location: '',
  remote_preference: '',
  experience_level: '',
  skills: '',
  search: '',
  min_salary: '',
  max_salary: '',
};

function parseSalary(value: string): number | undefined {
  if (value.trim() === '') return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : undefined;
}

export default function PublicExplorerPage() {
  const router = useRouter();
  const [opportunities, setOpportunities] = useState<OpportunityListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(0);
  const [limit] = useState(20);
  const [filters, setFilters] = useState<PublicExplorerFilters>(initialFilters);
  const [appliedFilters, setAppliedFilters] = useState<PublicExplorerFilters>(initialFilters);

  const loadOpportunities = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchPublicOpportunities({
        category: appliedFilters.category || undefined,
        verification_status: appliedFilters.verification_status || undefined,
        location: appliedFilters.location || undefined,
        remote_preference: appliedFilters.remote_preference || undefined,
        experience_level: appliedFilters.experience_level || undefined,
        skills: appliedFilters.skills || undefined,
        search: appliedFilters.search || undefined,
        min_salary: parseSalary(appliedFilters.min_salary),
        max_salary: parseSalary(appliedFilters.max_salary),
        limit,
        offset: page * limit,
      });
      setOpportunities(prev => (page === 0 ? data.items : [...prev, ...data.items]));
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load opportunities');
    } finally {
      setIsLoading(false);
    }
  }, [appliedFilters, page, limit]);

  useEffect(() => {
    loadOpportunities();
  }, [loadOpportunities]);

  const handleFilterChange = (key: keyof PublicExplorerFilters, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  };

  const applyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(0);
    setAppliedFilters(filters);
  };

  const loadMore = () => {
    if (!isLoading && opportunities.length < total) {
      setPage(prev => prev + 1);
    }
  };

  const clearFilters = () => {
    setFilters(initialFilters);
    setAppliedFilters(initialFilters);
    setPage(0);
  };

  const handleViewDetail = (opportunityId: string) => {
    router.push(`/public/opportunities/${opportunityId}`);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-slate-900">Public Opportunity Explorer</h1>
            <p className="text-slate-500">Discover opportunities from companies worldwide</p>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/login" className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
              Sign In
            </Link>
            <Link href="/register" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
              Sign Up
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto p-6">
        <Card title="Filters">
          <form onSubmit={applyFilters} className="space-y-6">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Category</label>
                <select
                  value={filters.category}
                  onChange={(e) => handleFilterChange('category', e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">All Categories</option>
                  {OPPORTUNITY_TYPES.map(t => (
                    <option key={t} value={t}>{t.replace('_', ' ')}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Verification Status</label>
                <select
                  value={filters.verification_status}
                  onChange={(e) => handleFilterChange('verification_status', e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">All</option>
                  {VERIFICATION_STATUSES.map(s => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Location</label>
                <input
                  type="text"
                  value={filters.location}
                  onChange={(e) => handleFilterChange('location', e.target.value)}
                  placeholder="City, state, country..."
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Remote</label>
                <select
                  value={filters.remote_preference}
                  onChange={(e) => handleFilterChange('remote_preference', e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">All</option>
                  {REMOTE_PREFERENCES.map(p => (
                    <option key={p} value={p}>{p.replace('_', ' ')}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Experience Level</label>
                <select
                  value={filters.experience_level}
                  onChange={(e) => handleFilterChange('experience_level', e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">All Levels</option>
                  {EXPERIENCE_LEVELS.map(l => (
                    <option key={l} value={l}>{l}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Skills</label>
                <input
                  type="text"
                  value={filters.skills}
                  onChange={(e) => handleFilterChange('skills', e.target.value)}
                  placeholder="Comma-separated skills"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Search</label>
                <input
                  type="text"
                  value={filters.search}
                  onChange={(e) => handleFilterChange('search', e.target.value)}
                  placeholder="Title, company, or description..."
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Min Salary</label>
                  <input
                    type="number"
                    value={filters.min_salary}
                    onChange={(e) => handleFilterChange('min_salary', e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                    min={0}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Max Salary</label>
                  <input
                    type="number"
                    value={filters.max_salary}
                    onChange={(e) => handleFilterChange('max_salary', e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                    min={0}
                  />
                </div>
              </div>
            </div>
            <div className="flex gap-3">
              <Button type="submit" variant="primary">Apply Filters</Button>
              <Button type="button" onClick={clearFilters} variant="secondary">Clear Filters</Button>
            </div>
          </form>
        </Card>

        <div className="mt-8">
          {error && (
            <div className="mb-4 p-4 bg-red-50 border border-red-200 rounded-lg text-red-800" role="alert">
              {error}
            </div>
          )}
          <Card title={`Opportunities (${total})`}>
            {isLoading && opportunities.length === 0 ? (
              <div className="text-center py-8 text-slate-500">Loading opportunities...</div>
            ) : opportunities.length === 0 ? (
              <div className="text-center py-8 text-slate-500">
                <p>No opportunities found.</p>
                <p className="mt-2">Try adjusting your filters or search above.</p>
              </div>
            ) : (
              <div className="space-y-3">
                {opportunities.map((opp) => (
                  <OpportunityCard
                    key={opp.id}
                    opportunity={opp}
                    onClick={() => handleViewDetail(opp.id)}
                    isVerifying={false}
                  />
                ))}
                {(opportunities.length < total || isLoading) && (
                  <div className="mt-4 text-center">
                    <Button
                      onClick={loadMore}
                      disabled={isLoading || opportunities.length >= total}
                      variant="secondary"
                    >
                      {isLoading ? 'Loading...' : 'Load More'}
                    </Button>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      </main>
    </div>
  );
}
