import { scryptSync, timingSafeEqual } from 'node:crypto';
import type { SessionUser, UserRole } from './types';

type DemoAccountRecord = {
  id: string;
  username: string;
  email: string;
  name: string;
  role: UserRole;
  department: string;
  passwordHash: string;
};

function hashForFallback(password: string, salt: string): string {
  return `${salt}:${scryptSync(password, salt, 64).toString('hex')}`;
}

function verifyHash(password: string, stored: string): boolean {
  const [salt, keyHex] = stored.split(':');
  if (!salt || !keyHex) return false;
  const expected = Buffer.from(keyHex, 'hex');
  const actual = scryptSync(password, salt, 64);
  return expected.length === actual.length && timingSafeEqual(actual, expected);
}

const FALLBACK_ACCOUNTS: DemoAccountRecord[] = [
  {
    id: 'demo-nurse-1',
    username: 'nurse',
    email: 'nurse@prathamaid.org',
    name: 'Nurse Priya K.',
    role: 'nurse',
    department: 'OPD Triage Desk 1',
    passwordHash: hashForFallback(process.env.DEMO_NURSE_PASSWORD || 'Nurse@123', 'salt-nurse')
  },
  {
    id: 'demo-doctor-1',
    username: 'doctor',
    email: 'doctor@prathamaid.org',
    name: 'Dr. Arjun',
    role: 'doctor',
    department: 'OPD Consultation Room 1',
    passwordHash: hashForFallback(process.env.DEMO_DOCTOR_PASSWORD || 'Doctor@123', 'salt-doctor')
  },
  {
    id: 'demo-admin-1',
    username: 'admin',
    email: 'admin@prathamaid.org',
    name: 'Admin',
    role: 'admin',
    department: 'Clinical Governance',
    passwordHash: hashForFallback(process.env.DEMO_ADMIN_PASSWORD || 'Admin@123', 'salt-admin')
  },
  {
    id: 'demo-supervisor-1',
    username: 'supervisor',
    email: 'supervisor@prathamaid.org',
    name: 'Shift Supervisor',
    role: 'supervisor',
    department: 'OPD Operations',
    passwordHash: hashForFallback(process.env.DEMO_SUPERVISOR_PASSWORD || 'Supervisor@123', 'salt-sup')
  }
];

export function verifyFallbackCredentials(identifier: string, password: string): SessionUser | null {
  const ident = identifier.trim().toLowerCase();
  const acct = FALLBACK_ACCOUNTS.find((a) => a.email === ident || a.username === ident);
  if (!acct || !verifyHash(password, acct.passwordHash)) return null;
  return {
    id: acct.id,
    username: acct.username,
    name: acct.name,
    email: acct.email,
    role: acct.role,
    department: acct.department,
    expiresAt: new Date(Date.now() + 12 * 60 * 60 * 1000).toISOString()
  };
}
