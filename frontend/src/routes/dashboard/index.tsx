import { createFileRoute, redirect } from '@tanstack/react-router';
import { getDefaultRouteForRole } from '@/features/auth/api/types';

export const Route = createFileRoute('/dashboard/')({
  beforeLoad: ({ context }) => {
    const role = context.user?.role ?? 'nurse';
    throw redirect({ to: getDefaultRouteForRole(role) });
  }
});
