import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export type DemoRole = 'nurse' | 'doctor' | 'admin';

export interface RoleProfile {
  role: DemoRole;
  label: string;
  actorName: string;
  department: string;
  description: string;
}

export const ROLE_PROFILES: Record<DemoRole, RoleProfile> = {
  nurse: {
    role: 'nurse',
    label: 'Triage Nurse',
    actorName: 'Nurse Priya K.',
    department: 'OPD Triage Desk 1',
    description: '60-second patient intake, vitals validation, and urgency overrides'
  },
  doctor: {
    role: 'doctor',
    label: 'OPD Doctor',
    actorName: 'Dr. A. Sharma',
    department: 'OPD Consultation Room 1',
    description: 'Prioritized queue management, atomic call-next, and consultations'
  },
  admin: {
    role: 'admin',
    label: 'Admin / Auditor',
    actorName: 'Dr. M. Rao (MS)',
    department: 'Clinical Governance',
    description: 'Emergency recall, safety rules register, audit trail, and exports'
  }
};

interface RoleStoreState {
  role: DemoRole;
  setRole: (role: DemoRole) => void;
}

export const useRoleStore = create<RoleStoreState>()(
  persist(
    (set) => ({
      role: 'nurse',
      setRole: (role) => set({ role })
    }),
    {
      name: 'prathamaid-demo-role'
    }
  )
);
