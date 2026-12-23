'use client';

import { useState, useEffect, useCallback } from 'react';
import type { ApplicationListResponse, ApplicationListItem, ApplicationStatus } from '@/types';
import { deleteApplication, fetchApplications, updateApplicationStatus } from '@/lib/application';
import ApplicationCard from './ApplicationCard';
import Card from '@/components/ui/card';
import Button from '@/components/shared/button';

export default function ApplicationTracker() {
  const [applications, setApplications] = useState<ApplicationListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadApplications = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data: ApplicationListResponse = await fetchApplications({
        limit: 50,
        offset: 0,
      });
      setApplications(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load applications');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadApplications();
  }, [loadApplications]);

  const loadMore = async () => {
    if (isLoadingMore || applications.length >= total) return;
    setIsLoadingMore(true);
    setError(null);
    try {
      const data = await fetchApplications({ limit: 50, offset: applications.length });
      setApplications(prev => [...prev, ...data.items]);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load more applications');
    } finally {
      setIsLoadingMore(false);
    }
  };

  const handleStatusChange = async (applicationId: string, newStatus: ApplicationStatus) => {
    setError(null);
    try {
      const updated = await updateApplicationStatus(applicationId, newStatus);
      setApplications(prev => prev.map(app => (app.id === applicationId ? { ...app, ...updated } : app)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update application');
    }
  };

  const handleDelete = async (applicationId: string) => {
    if (!window.confirm('Delete this application from your tracker?')) return;
    setError(null);
    try {
      await deleteApplication(applicationId);
      setApplications(prev => prev.filter(app => app.id !== applicationId));
      setTotal(prev => Math.max(prev - 1, 0));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete application');
    }
  };

  if (isLoading && applications.length === 0) {
    return (
      <div className="min-h-screen p-6 flex items-center justify-center">
        <p className="text-slate-500">Loading applications...</p>
      </div>
    );
  }

  if (!isLoading && applications.length === 0) {
    return (
      <div className="min-h-screen p-6 text-center">
        {error && <p role="alert" className="mb-4 text-red-700">{error}</p>}
        <p className="text-slate-500">No applications yet.</p>
        <p className="text-slate-400 mt-2">Save opportunities to track your application progress.</p>
        <Button href="/opportunities" className="mt-4">Discover Opportunities</Button>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto p-6">
      {error && (
        <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      <Card title={`My Applications (${total})`}>
        <div className="space-y-3">
          {applications.map((app) => (
            <ApplicationCard
              key={app.id}
              application={app}
              onStatusChange={(newStatus) => handleStatusChange(app.id, newStatus)}
              onDelete={() => handleDelete(app.id)}
            />
          ))}
          {applications.length < total && (
            <div className="mt-4 text-center">
              <Button onClick={loadMore} disabled={isLoadingMore} variant="secondary">
                {isLoadingMore ? 'Loading...' : 'Load More'}
              </Button>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
