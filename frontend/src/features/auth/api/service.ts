import { createServerFn } from '@tanstack/react-start';
import * as z from 'zod';
import { verifyFallbackCredentials } from './accounts.server';
import { getAppSession } from './session.server';
import type { AuthResult, SessionUser, UserRole } from './types';

const BACKEND_API_URL =
  process.env.VITE_API_BASE_URL ||
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL) ||
  'http://127.0.0.1:8000/api/v1';

/** The signed-in user, or null if unauthenticated / expired. */
export const getCurrentUser = createServerFn({ method: 'GET' }).handler(
  async (): Promise<SessionUser | null> => {
    try {
      const session = await getAppSession();
      const user = session.user;
      if (!user) return null;
      if (user.expiresAt && new Date(user.expiresAt).getTime() <= Date.now()) {
        session.destroy();
        return null;
      }
      return user;
    } catch {
      return null;
    }
  }
);

export const signInSchema = z.object({
  identifier: z.string().trim().min(1, { message: 'Enter your email or username' }),
  password: z.string().min(1, { message: 'Enter your password' }),
  rememberMe: z.boolean().optional().default(false)
});

export const signIn = createServerFn({ method: 'POST' })
  .validator(signInSchema)
  .handler(async ({ data }): Promise<AuthResult> => {
    let sessionUser: SessionUser | null = null;

    try {
      const res = await fetch(`${BACKEND_API_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          identifier: data.identifier,
          password: data.password,
          remember_me: Boolean(data.rememberMe)
        })
      });

      if (res.status === 401 || res.status === 403) {
        const err = await res.json().catch(() => ({}));
        return { error: err?.detail?.message || 'Invalid email/username or password.' };
      }

      if (res.ok) {
        const body = await res.json();
        sessionUser = {
          id: body.user.id,
          username: body.user.username,
          name: body.user.display_name,
          email: body.user.email,
          role: body.user.role as UserRole,
          department: body.user.department,
          backendToken: body.token,
          expiresAt: body.expires_at
        };
      }
    } catch {
      // Backend unreachable (e.g. standalone Vercel preview): fall back to server-side demo accounts
      sessionUser = verifyFallbackCredentials(data.identifier, data.password);
    }

    if (!sessionUser) {
      return { error: 'Invalid email/username or password.' };
    }

    const ttl = data.rememberMe ? 60 * 60 * 24 * 7 : 60 * 60 * 12;
    const session = await getAppSession(ttl);
    session.user = sessionUser;
    await session.save();
    return { user: sessionUser };
  });

export const demoLoginSchema = z.object({
  role: z.enum(['nurse', 'doctor', 'admin', 'supervisor'])
});

const DEMO_CREDENTIAL_MAP: Record<UserRole, { identifier: string; password: string }> = {
  nurse: {
    identifier: 'nurse@prathamaid.org',
    password: process.env.DEMO_NURSE_PASSWORD || 'Nurse@123'
  },
  doctor: {
    identifier: 'doctor@prathamaid.org',
    password: process.env.DEMO_DOCTOR_PASSWORD || 'Doctor@123'
  },
  admin: {
    identifier: 'admin@prathamaid.org',
    password: process.env.DEMO_ADMIN_PASSWORD || 'Admin@123'
  },
  supervisor: {
    identifier: 'supervisor@prathamaid.org',
    password: process.env.DEMO_SUPERVISOR_PASSWORD || 'Supervisor@123'
  }
};

export const demoLogin = createServerFn({ method: 'POST' })
  .validator(demoLoginSchema)
  .handler(async ({ data }): Promise<AuthResult> => {
    const creds = DEMO_CREDENTIAL_MAP[data.role];
    return signIn({
      data: {
        identifier: creds.identifier,
        password: creds.password,
        rememberMe: false
      }
    });
  });

export const signUpSchema = z.object({
  name: z.string().trim().min(1, { message: 'Enter your name' }),
  email: z.email({ message: 'Enter a valid email address' }),
  password: z.string().min(8, { message: 'Use at least 8 characters' })
});

export const signUp = createServerFn({ method: 'POST' })
  .validator(signUpSchema)
  .handler(async (): Promise<AuthResult> => {
    return { error: 'Self-registration is disabled in hospital OPD mode. Contact Admin.' };
  });

export const signOut = createServerFn({ method: 'POST' }).handler(async () => {
  try {
    const session = await getAppSession();
    const token = session.user?.backendToken;
    if (token) {
      await fetch(`${BACKEND_API_URL}/auth/logout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      }).catch(() => {});
    }
    session.destroy();
  } catch {
    // ignore
  }
});
