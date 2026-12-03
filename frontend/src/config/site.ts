export const siteConfig = {
  name: 'PrathamAid',
  subtitle: 'OPD Triage & Queue Command',
  hospitalName: 'Govt. General Hospital · OPD Block A',
  shiftName: 'Shift A (08:00–14:00)',
  url: 'http://localhost:3000',
  description:
    'PrathamAid — Intelligent OPD Triage & Hospital Queue Management System. Safety-first clinical decision support with deterministic escalation rules, calibrated ML, and live priority queue.',
  ogImage: '/tanstack-dashboard.png',
  keywords: ['PrathamAid', 'OPD Triage', 'Clinical Decision Support', 'Hospital Queue', 'HC-01'],
  links: {
    github: 'https://github.com/Kiranism/tanstack-start-dashboard',
    demo: 'http://localhost:3000'
  }
} as const;

export type SiteConfig = typeof siteConfig;
