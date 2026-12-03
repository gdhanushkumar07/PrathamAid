export type UserRole = 'nurse' | 'doctor' | 'admin' | 'supervisor';

/** The signed-in user, as stored in the HTTP-only session cookie and exposed to routes. */
export type SessionUser = {
  id: string;
  username: string;
  name: string;
  email: string;
  role: UserRole;
  department: string;
  backendToken?: string;
  expiresAt?: string;
};

/** Server functions return expected failures as data. */
export type AuthResult = { user: SessionUser; error?: never } | { user?: never; error: string };

export function getDefaultRouteForRole(role: UserRole): string {
  switch (role) {
    case 'nurse':
      return '/dashboard/triage';
    case 'doctor':
      return '/dashboard/queue';
    case 'admin':
    case 'supervisor':
    default:
      return '/dashboard/overview';
  }
}
