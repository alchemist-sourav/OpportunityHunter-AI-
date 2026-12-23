'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { fetchPublicOpportunity } from '@/lib/public_opportunity';
import type { PublicOpportunityDetail } from '@/types';
import Card from '@/components/ui/card';

export default function PublicOpportunityDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params?.id;
  const [opportunity, setOpportunity] = useState<PublicOpportunityDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setIsLoading(true);
    fetchPublicOpportunity(id)
      .then(data => {
        if (active) setOpportunity(data);
      })
      .catch(err => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load opportunity');
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  if (isLoading) {
    return <div className="mx-auto max-w-3xl px-4 py-16 text-slate-500">Loading opportunity…</div>;
  }

  if (error || !opportunity) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-16">
        <p role="alert" className="text-red-700">{error ?? 'Opportunity not found.'}</p>
        <Link href="/public" className="text-indigo-600 hover:underline">Back to public opportunities</Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-10">
      <Link href="/public" className="text-sm text-indigo-600 hover:underline">← Back to public opportunities</Link>
      <Card title={opportunity.title || 'Untitled Position'}>
        <div className="space-y-4">
          <p className="text-slate-600">{opportunity.company_name || 'Unknown Company'}</p>
          <div className="flex flex-wrap gap-2 text-xs">
            {opportunity.opportunity_type && (
              <span className="rounded-full bg-indigo-100 px-3 py-1 text-indigo-700">{opportunity.opportunity_type.replace('_', ' ')}</span>
            )}
            <span className="rounded-full bg-slate-100 px-3 py-1 text-slate-700">{opportunity.verification_status}</span>
            {opportunity.source_domain && (
              <span className="rounded-full bg-slate-100 px-3 py-1 text-slate-700">{opportunity.source_domain}</span>
            )}
          </div>
          <dl className="grid gap-3 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-slate-500">Location</dt>
              <dd>{opportunity.location || 'Not specified'}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate-500">Remote</dt>
              <dd className="capitalize">{opportunity.remote_preference || 'Not specified'}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate-500">Salary</dt>
              <dd>
                {opportunity.salary_min || opportunity.salary_max
                  ? `${opportunity.salary_currency || 'USD'} ${(opportunity.salary_min ?? '').toLocaleString()}${opportunity.salary_min && opportunity.salary_max ? ' - ' : ''}${opportunity.salary_max ? opportunity.salary_max.toLocaleString() : ''}`
                  : 'Not specified'}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-slate-500">Experience</dt>
              <dd className="capitalize">{opportunity.experience_level || 'Not specified'}</dd>
            </div>
          </dl>
          {opportunity.description && (
            <div>
              <h2 className="mb-1 text-sm font-medium text-slate-500">Description</h2>
              <p className="whitespace-pre-wrap text-slate-700">{opportunity.description}</p>
            </div>
          )}
          {opportunity.required_skills.length > 0 && (
            <div>
              <h2 className="mb-2 text-sm font-medium text-slate-500">Required Skills</h2>
              <div className="flex flex-wrap gap-2">
                {opportunity.required_skills.map(skill => (
                  <span key={skill} className="rounded-full bg-indigo-100 px-3 py-1 text-sm text-indigo-700">{skill}</span>
                ))}
              </div>
            </div>
          )}
          <div className="flex flex-wrap gap-3 pt-2">
            {opportunity.application_url && (
              <a
                href={opportunity.application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Apply
              </a>
            )}
            <Link href="/register" className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
              Create an account to save
            </Link>
          </div>
        </div>
      </Card>
    </div>
  );
}
