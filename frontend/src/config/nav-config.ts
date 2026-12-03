import { NavGroup } from '@/types';

/**
 * PrathamAid Navigation Configuration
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
        items: []
      },
      {
        title: 'Patients',
        url: '/dashboard/patients',
        icon: 'teams',
        shortcut: ['g', 'p'],
        items: []
      }
    ]
  },
  {
    label: 'Safety & Intelligence',
    items: [
      {
        title: 'Safety Rules',
        url: '/dashboard/safety-rules',
        icon: 'shieldCheck',
        shortcut: ['g', 'r'],
        access: { role: 'admin' },
        items: []
      },
      {
        title: 'Analytics & Evaluation',
        url: '/dashboard/analytics',
        icon: 'chartBar',
        shortcut: ['g', 'a'],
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
        items: []
      }
    ]
  }
];
