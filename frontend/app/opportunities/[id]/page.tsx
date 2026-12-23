'use client';

import { useParams, useRouter } from 'next/navigation';
import AuthGate from '@/components/auth/auth-gate';
import OpportunityDetail from '@/components/opportunity/OpportunityDetail';

export default function OpportunityDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id;

  if (!id) return null;

  return (
    <AuthGate>
      <OpportunityDetail opportunityId={id} onClose={() => router.push('/opportunities')} />
    </AuthGate>
  );
}
