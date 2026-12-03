import { create } from 'zustand';
import type { NotificationStatus, NotificationAction } from '@/components/ui/notification-card';
import type { QueueResponse } from '@/api/prathamaid';

export type Notification = {
  id: string;
  title: string;
  body: string;
  status: NotificationStatus;
  createdAt: string;
  actions?: NotificationAction[];
};

type NotificationState = {
  notifications: Notification[];
  readIds: Record<string, boolean>;
  syncFromQueue: (queue: QueueResponse) => void;
  markAsRead: (id: string) => void;
  markAllAsRead: () => void;
  removeNotification: (id: string) => void;
  addNotification: (notification: Omit<Notification, 'status'>) => void;
  unreadCount: () => number;
};

const initialClinicalNotifications: Notification[] = [
  {
    id: 'clinical-safety-1',
    title: 'Safety Rules Active (v1.0.0)',
    body: 'Deterministic escalation rules and multilingual red-flag detector are monitoring all OPD intakes.',
    status: 'read',
    createdAt: new Date(Date.now() - 1000 * 60 * 15).toISOString(),
    actions: [{ id: 'view-queue', label: 'Open Queue', type: 'redirect', style: 'primary' }]
  }
];

export const useNotificationStore = create<NotificationState>()((set, get) => ({
  notifications: initialClinicalNotifications,
  readIds: { 'clinical-safety-1': true },

  syncFromQueue: (queue) => {
    const readIds = get().readIds;
    const derived: Notification[] = [];

    for (const item of queue.items) {
      if (item.is_abstained) {
        const id = `abstain-${item.decision_id}`;
        derived.push({
          id,
          title: `Abstention: ${item.token_id} Needs Reassessment`,
          body: `Held at Level 2 (${item.recommended_department}). "${item.chief_complaint}"`,
          status: readIds[id] ? 'read' : 'unread',
          createdAt: item.enqueued_at,
          actions: [{ id: 'open-triage', label: 'Re-measure', type: 'redirect', style: 'primary' }]
        });
      } else if (item.overdue_safety) {
        const id = `overdue-${item.queue_entry_id}`;
        derived.push({
          id,
          title: `Overdue SLA: ${item.token_id} (Level ${item.clinical_level})`,
          body: `Waiting ${item.waiting_minutes} min in ${item.recommended_department}.`,
          status: readIds[id] ? 'read' : 'unread',
          createdAt: item.enqueued_at,
          actions: [{ id: 'view-queue', label: 'View Queue', type: 'redirect', style: 'primary' }]
        });
      } else if (item.clinical_level <= 2 && item.queue_status === 'waiting') {
        const id = `emerg-${item.decision_id}`;
        derived.push({
          id,
          title: `Emergency L${item.clinical_level}: ${item.token_id}`,
          body: `${item.recommended_department} · ${item.chief_complaint}`,
          status: readIds[id] ? 'read' : 'unread',
          createdAt: item.enqueued_at,
          actions: [{ id: 'view-queue', label: 'Open Queue', type: 'redirect', style: 'primary' }]
        });
      }
    }

    if (derived.length === 0) {
      derived.push(...initialClinicalNotifications);
    }

    set({ notifications: derived });
  },

  markAsRead: (id) =>
    set((state) => ({
      readIds: { ...state.readIds, [id]: true },
      notifications: state.notifications.map((n) =>
        n.id === id ? { ...n, status: 'read' as const } : n
      )
    })),

  markAllAsRead: () =>
    set((state) => {
      const nextRead = { ...state.readIds };
      for (const n of state.notifications) nextRead[n.id] = true;
      return {
        readIds: nextRead,
        notifications: state.notifications.map((n) => ({
          ...n,
          status: 'read' as const
        }))
      };
    }),

  removeNotification: (id) =>
    set((state) => ({
      notifications: state.notifications.filter((n) => n.id !== id)
    })),

  addNotification: (notification) =>
    set((state) => ({
      notifications: [{ ...notification, status: 'unread' as const }, ...state.notifications]
    })),

  unreadCount: () => get().notifications.filter((n) => n.status === 'unread').length
}));
