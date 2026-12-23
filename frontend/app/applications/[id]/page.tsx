'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import AuthGate from '@/components/auth/auth-gate';
import { deleteApplication, fetchApplication, updateApplication } from '@/lib/application';
import type { Application, ApplicationStatus } from '@/types';
import Card from '@/components/ui/card';
import Button from '@/components/shared/button';

const STATUSES: ApplicationStatus[] = ['interested', 'saved', 'applied', 'assessment', 'interview', 'offer', 'rejected', 'withdrawn'];

export default function ApplicationDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id;
  const [application, setApplication] = useState<Application | null>(null);
  const [status, setStatus] = useState<ApplicationStatus>('interested');
  const [notes, setNotes] = useState('');
  const [deadline, setDeadline] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setIsLoading(true);
    fetchApplication(id)
      .then(data => {
        if (!active) return;
        const app = data as unknown as Application;
        setApplication(app);
        setStatus(app.status);
        setNotes(app.notes ?? '');
        setDeadline(app.deadline ? app.deadline.slice(0, 10) : '');
      })
      .catch(err => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load application');
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  async function save() {
    if (!id) return;
    setIsSaving(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await updateApplication(id, {
        status,
        notes,
        deadline: deadline ? new Date(`${deadline}T00:00:00Z`).toISOString() : null,
      });
      setApplication(prev => (prev ? { ...prev, ...updated } : prev));
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update application');
    } finally {
      setIsSaving(false);
    }
  }

  async function remove() {
    if (!id || !window.confirm('Delete this application from your tracker?')) return;
    setIsSaving(true);
    setError(null);
    try {
      await deleteApplication(id);
      router.replace('/applications');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete application');
      setIsSaving(false);
    }
  }

  return (
    <AuthGate>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-10">
        <Link href="/applications" className="text-sm text-indigo-600 hover:underline">← Back to applications</Link>
        {isLoading ? (
          <p className="text-slate-500">Loading application…</p>
        ) : error && !application ? (
          <p role="alert" className="text-red-700">{error}</p>
        ) : application ? (
          <Card title={application.opportunity?.title || 'Application'}>
            <div className="space-y-4">
              {error && <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
              {saved && <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">Saved.</p>}
              <div>
                <label htmlFor="status" className="mb-1 block text-sm font-medium text-slate-700">Status</label>
                <select id="status" value={status} onChange={e => setStatus(e.target.value as ApplicationStatus)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                  {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="deadline" className="mb-1 block text-sm font-medium text-slate-700">Deadline</label>
                <input id="deadline" type="date" value={deadline} onChange={e => setDeadline(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label htmlFor="notes" className="mb-1 block text-sm font-medium text-slate-700">Notes</label>
                <textarea id="notes" rows={5} value={notes} onChange={e => setNotes(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div className="flex flex-wrap gap-3">
                <Button onClick={save} disabled={isSaving}>{isSaving ? 'Saving…' : 'Save changes'}</Button>
                <button
                  onClick={remove}
                  disabled={isSaving}
                  className="rounded-lg border border-red-200 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
                >
                  Delete
                </button>
              </div>
            </div>
          </Card>
        ) : null}
      </div>
    </AuthGate>
  );
}
