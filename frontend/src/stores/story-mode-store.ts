import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export interface StoryStep {
  id: string;
  title: string;
  description: string;
  route: string;
  hash?: string;
  hint?: string;
}

export const STORY_STEPS: StoryStep[] = [
  {
    id: 'problem',
    title: '1. The Hospital Bottleneck (HC-01)',
    description:
      'A government hospital OPD sees ~800 walk-ins daily with only 2 doctors. Under first-come-first-served queues, a chest-pain emergency can wait behind dozens of mild cases.',
    route: '/',
    hash: 'problem',
    hint: 'Look at P1–P3: Unprioritized queues, multilingual overload, and missing vitals checks.'
  },
  {
    id: 'how-it-works',
    title: '2. Safety-First Architecture',
    description:
      'PrathamAid separates deterministic safety rules from ML: Data Quality Gate → Multilingual Red-Flag Detector → Independent YAML Rules + Cost-Sensitive ML → Safety Arbiter.',
    route: '/',
    hash: 'how-it-works',
    hint: 'Rules can only raise urgency and still run even if the ML model is unavailable.'
  },
  {
    id: 'login',
    title: '3. Role-Based Sign-In & Demo Access',
    description:
      'Every role (Nurse, Doctor, Admin, Supervisor) has server-enforced permissions. Use the Demo Access buttons on this page to sign in with one click.',
    route: '/login',
    hint: 'Click "Continue as Nurse" to test 60-second triage, or "Continue as Admin" to see all modules.'
  },
  {
    id: 'triage',
    title: '4. 60-Second Nurse Triage Workspace',
    description:
      'Try the "Chest Pain (Hindi Translit)" preset to see multilingual red-flag detection, or "Invalid Vital (Abstention)" to see Level 2 safety abstention.',
    route: '/dashboard/triage',
    hint: 'Requires Nurse or Admin sign-in. Every vital supports "Not measured" (never silent 0).'
  },
  {
    id: 'queue',
    title: '5. Prioritized Doctor Queue',
    description:
      'Patients are ordered by clinical urgency (L1 → L5) then arrival time. Doctors use atomic "Call Next Patient" so two doctors never claim the same patient.',
    route: '/dashboard/queue',
    hint: 'Abstained patients are highlighted at Level 2 until reassessed by a nurse.'
  },
  {
    id: 'analytics',
    title: '6. Clinical Intelligence & Safety Rules',
    description:
      'Admins monitor Emergency Recall, 20x asymmetric cost, calibration curves, and the versioned YAML safety rules register.',
    route: '/dashboard/analytics',
    hint: 'Admin role only. Demo metrics are clearly labeled until the 30k HC-01 dataset is attached.'
  },
  {
    id: 'audit',
    title: '7. Immutable Audit Trail & Replay',
    description:
      'Every intake, rule firing, nurse override, and consultation is hash-chained and exportable as CSV so any triage decision can be reconstructed.',
    route: '/dashboard/audit',
    hint: 'You have completed the PrathamAid tour! Explore freely or exit Story Mode.'
  }
];

interface StoryModeState {
  active: boolean;
  stepIndex: number;
  hasSeenPrompt: boolean;
  startStory: () => void;
  stopStory: () => void;
  dismissPrompt: () => void;
  setStep: (index: number) => void;
  nextStep: () => void;
  prevStep: () => void;
}

export const useStoryModeStore = create<StoryModeState>()(
  persist(
    (set, get) => ({
      active: false,
      stepIndex: 0,
      hasSeenPrompt: false,
      startStory: () => set({ active: true, stepIndex: 0, hasSeenPrompt: true }),
      stopStory: () => set({ active: false, hasSeenPrompt: true }),
      dismissPrompt: () => set({ hasSeenPrompt: true }),
      setStep: (index) =>
        set({ stepIndex: Math.max(0, Math.min(STORY_STEPS.length - 1, index)) }),
      nextStep: () => {
        const next = get().stepIndex + 1;
        if (next >= STORY_STEPS.length) {
          set({ active: false, hasSeenPrompt: true });
        } else {
          set({ stepIndex: next });
        }
      },
      prevStep: () => set({ stepIndex: Math.max(0, get().stepIndex - 1) })
    }),
    {
      name: 'prathamaid-story-mode'
    }
  )
);
