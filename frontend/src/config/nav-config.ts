import { NavGroup } from '@/types';

/**
 * PrathamAid Role-Based Navigation Configuration
 */
export const navGroups: NavGroup[] = [
  {
    label: 'Clinical Operations',
    items: [
      {
        title: 'Overview',
        url: '/dashboard/overview',
        icon: 'dashboard',
        shortcut: ['g', 'o'],
        access: { role: 'admin,supervisor' },
        items: []
      },
      {
        title: 'Nurse Triage',
        url: '/dashboard/triage',
        icon: 'firstAid',
        shortcut: ['g', 't'],
        access: { role: 'nurse,admin' },
        items: []
      },
      {
        title: 'Doctor Queue',
        url: '/dashboard/queue',
        icon: 'stethoscope',
        shortcut: ['g', 'q'],
        access: { role: 'nurse,doctor,admin,supervisor' },
        items: []
      },
      {
        title: 'Patients',
        url: '/dashboard/patients',
        icon: 'teams',
        shortcut: ['g', 'p'],
        access: { role: 'nurse,doctor,admin,supervisor' },
        items: []
      }
    ]
  },
  {
    label: 'Safety & Governance',
    items: [
      {
        title: 'Analytics & Evaluation',
        url: '/dashboard/analytics',
        icon: 'chartBar',
        shortcut: ['g', 'a'],
        access: { role: 'admin' },
        items: []
      },
      {
        title: 'Safety Rules',
        url: '/dashboard/safety-rules',
        icon: 'shieldCheck',
        shortcut: ['g', 'r'],
        access: { role: 'admin' },
        items: []
      },
      {
        title: 'Audit Logs',
        url: '/dashboard/audit',
        icon: 'history',
        shortcut: ['g', 'l'],
        access: { role: 'admin' },
        items: []
      },
      {
        title: 'User Management',
        url: '/dashboard/users',
        icon: 'userCheck',
        shortcut: ['g', 'u'],
        access: { role: 'admin' },
        items: []
      }
    ]
  },
  {
    label: 'System',
    items: [
      {
        title: 'Settings',
        url: '/dashboard/settings',
        icon: 'settings',
        shortcut: ['g', 's'],
        access: { role: 'nurse,doctor,admin,supervisor' },
        items: []
      }
    ]
  }
];
