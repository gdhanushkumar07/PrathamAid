import { getIronSession } from 'iron-session';
import { getCookie, getCookies, setCookie } from '@tanstack/react-start/server';
import type { SessionUser } from './types';

type SessionData = {
  user?: SessionUser;
};

// Fallback secret for local dev and synthetic hackathon demo deployments.
// In production hospital deployments, set SESSION_SECRET (>= 32 chars) in environment.
const DEMO_SESSION_SECRET = 'prathamaid-hc01-synthetic-demo-session-secret-32chars';

export function getAppSession(ttlSeconds = 60 * 60 * 12) {
  const envSecret = process.env.SESSION_SECRET;
  const password = envSecret && envSecret.length >= 32 ? envSecret : DEMO_SESSION_SECRET;

  return getIronSession<SessionData>(
    { read: getCookie, write: setCookie, names: () => Object.keys(getCookies()) },
    {
      cookieName: 'prathamaid_ui_session',
      password,
      ttl: ttlSeconds,
      cookieOptions: {
        httpOnly: true,
        sameSite: 'lax',
        secure: import.meta.env.PROD,
        path: '/'
      }
    }
  );
}
