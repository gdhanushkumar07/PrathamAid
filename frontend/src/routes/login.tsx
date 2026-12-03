import { createFileRoute, redirect } from '@tanstack/react-router';
import * as z from 'zod';
import SignInViewPage from '@/features/auth/components/sign-in-view';
import { getDefaultRouteForRole } from '@/features/auth/api/types';

export const Route = createFileRoute('/login')({
  validateSearch: z.object({ redirect: z.string().optional() }),
  beforeLoad: ({ context }) => {
    if (context.user) {
      throw redirect({ to: getDefaultRouteForRole(context.user.role) });
    }
  },
  head: () => ({
    meta: [{ title: 'Sign In · PrathamAid' }]
  }),
  component: LoginPage
});

function LoginPage() {
  const { redirect: redirectTo } = Route.useSearch();
  return <SignInViewPage redirectTo={redirectTo} />;
}
