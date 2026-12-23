'use client';

import Link from 'next/link';
import AuthGate from '@/components/auth/auth-gate';
import ApplicationTracker from '@/components/application/ApplicationList';

export default function ApplicationsPage() {
  return (
    <AuthGate>
      <div className="min-h-screen bg-slate-50">
        <header className="border-b border-slate-200 bg-white px-6 py-4">
          <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-3xl font-bold text-slate-900">Application Tracker</h1>
              <p className="text-slate-500">Track your application progress and stay on top of deadlines</p>
            </div>
            <Link
              href="/opportunities"
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Discover Opportunities
            </Link>
          </div>
        </header>

        <main className="max-w-7xl mx-auto p-6">
          <ApplicationTracker />
        </main>
      </div>
    </AuthGate>
  );
}
