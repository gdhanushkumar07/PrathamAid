export const API_BASE_URL =
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL) ||
  'http://127.0.0.1:8000/api/v1';

export const BACKEND_ROOT_URL = API_BASE_URL.replace(/\/api\/v1\/?$/, '');

let currentAuthToken: string | null = null;
export function setApiAuthToken(token: string | null) {
  currentAuthToken = token;
}

export interface TriageIntakePayload {
  age_years: number;
  sex: 'female' | 'male' | 'other' | 'unknown';
  sbp: number | null;
  dbp: number | null;
  pulse: number | null;
  temperature: number | null;
  temperature_unit: 'C' | 'F';
  spo2: number | null;
  chief_complaint: string;
  known_conditions: string[];
  medications: string[];
  actor_role: 'nurse' | 'doctor' | 'admin';
  actor_name: string;
  simulate_model_down?: boolean;
}

export interface VitalValidationResult {
  vital: string;
  raw_value: number | null;
  unit: string | null;
  normalized_value: number | null;
  status: 'valid' | 'missing' | 'invalid' | 'ambiguous_unit';
  message: string | null;
}

export interface DataQualityReport {
  badge: 'green' | 'amber' | 'red';
  vitals: Record<string, VitalValidationResult>;
  warnings: string[];
  errors: string[];
  requires_remeasurement: boolean;
  missing_critical_count: number;
  invalid_critical_count: number;
}

export interface RedFlagHit {
  flag_code: string;
  label: string;
  origin: 'lexicon' | 'learned' | 'both';
  matched_text: string;
  min_level_hint?: number | null;
  department_hint?: string | null;
  score?: number | null;
}

export interface RuleFiring {
  rule_id: string;
  name: string;
  trigger_description: string;
  min_level: number;
  recommended_department?: string | null;
  source_citation: string;
  verified: boolean;
  evidence: Record<string, unknown>;
}

export interface ModelSignal {
  signal: string;
  impact: 'increases_urgency' | 'decreases_urgency' | 'neutral';
  detail: string;
}

export interface TriageDecisionResponse {
  visit_id: string;
  token_id: string;
  decision_id: string;
  intake_version_id: string;
  version_no: number;
  created_at: string;
  final_level: number;
  priority_label: string;
  recommended_department: string;
  secondary_department?: string | null;
  emergency_probability: number | null;
  confidence_band: 'high' | 'medium' | 'low';
  model_level: number | null;
  rule_min_level: number | null;
  degraded_mode: boolean;
  is_abstained: boolean;
  abstention_banner?: string | null;
  abstention_reasons: string[];
  data_quality: DataQualityReport;
  red_flags: RedFlagHit[];
  checked_and_not_present: string[];
  fired_rules: RuleFiring[];
  model_signals: ModelSignal[];
  language_info: Record<string, unknown>;
  model_version: string;
  rule_set_version: string;
  lexicon_version: string;
  latency_ms: number;
  queue_status: 'waiting' | 'needs_reassessment' | 'in_consultation' | 'done';
  is_demo_model: boolean;
}

export interface QueueEntry {
  queue_entry_id: string;
  visit_id: string;
  decision_id: string;
  token_id: string;
  age_years: number;
  sex: string;
  clinical_level: number;
  effective_priority: number;
  priority_label: string;
  chief_complaint: string;
  recommended_department: string;
  arrival_at: string;
  enqueued_at: string;
  waiting_minutes: number;
  overdue_safety: boolean;
  ageing_promoted: boolean;
  is_abstained: boolean;
  red_flags: RedFlagHit[];
  fired_rules: RuleFiring[];
  data_quality_badge: 'green' | 'amber' | 'red';
  queue_status: 'waiting' | 'needs_reassessment' | 'in_consultation' | 'done';
  assigned_doctor?: string | null;
  claimed_at?: string | null;
}

export interface QueueResponse {
  health: {
    total_waiting: number;
    in_consultation: number;
    needs_reassessment: number;
    overdue_count: number;
    by_level: Record<string, number>;
    oldest_wait_minutes: number;
  };
  items: QueueEntry[];
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init?.headers as Record<string, string>) || {})
  };
  if (currentAuthToken) {
    headers['Authorization'] = `Bearer ${currentAuthToken}`;
  }
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: 'include',
    headers
  });
  if (!res.ok) {
    let msg = `API error ${res.status}`;
    try {
      const err = await res.json();
      msg = err?.detail?.message || err?.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const prathamApi = {
  submitTriage: (payload: TriageIntakePayload, idempotencyKey: string) =>
    apiFetch<TriageDecisionResponse>('/triage', {
      method: 'POST',
      headers: { 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify(payload)
    }),

  remeasureVisit: (visitId: string, payload: TriageIntakePayload) =>
    apiFetch<TriageDecisionResponse>(`/visits/${visitId}/re-measure`, {
      method: 'POST',
      body: JSON.stringify(payload)
    }),

  overrideDecision: (
    decisionId: string,
    body: {
      new_level: number;
      reason_code?: string;
      reason_text?: string;
      actor_name: string;
      actor_role: string;
    }
  ) =>
    apiFetch<{
      override_id: string;
      from_level: number;
      to_level: number;
      direction: 'raise' | 'lower';
      overridden_below_rule: boolean;
      message: string;
    }>(`/decisions/${decisionId}/override`, {
      method: 'POST',
      body: JSON.stringify(body)
    }),

  getQueue: (includeDone = false) =>
    apiFetch<QueueResponse>(`/queue?include_done=${includeDone}`),

  callNext: (doctorName: string, departmentFilter?: string) =>
    apiFetch<QueueEntry>('/queue/call-next', {
      method: 'POST',
      body: JSON.stringify({ doctor_name: doctorName, department_filter: departmentFilter })
    }),

  startConsultation: (visitId: string, doctorName: string) =>
    apiFetch<QueueEntry>(`/visits/${visitId}/start`, {
      method: 'POST',
      body: JSON.stringify({ doctor_name: doctorName })
    }),

  completeConsultation: (visitId: string, doctorName: string, notes?: string) =>
    apiFetch<{ status: string; visit_id: string; token_id: string }>(`/visits/${visitId}/complete`, {
      method: 'POST',
      body: JSON.stringify({ doctor_name: doctorName, notes })
    }),

  getPatients: (search = '', level?: number) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (level) params.set('level', String(level));
    return apiFetch<{ items: any[] }>(`/patients?${params.toString()}`);
  },

  getPatientDetail: (visitId: string) => apiFetch<any>(`/patients/${visitId}`),

  getRules: () => apiFetch<any>('/rules'),

  getMetrics: () => apiFetch<any>('/metrics'),

  getAuditLogs: (params?: { event_type?: string; role?: string; token_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.event_type) qs.set('event_type', params.event_type);
    if (params?.role) qs.set('role', params.role);
    if (params?.token_id) qs.set('token_id', params.token_id);
    return apiFetch<{ items: any[] }>(`/audit?${qs.toString()}`);
  },

  getOverrides: () => apiFetch<{ items: any[] }>('/overrides'),
  getAbstentions: () => apiFetch<{ items: any[] }>('/abstentions'),

  getUsers: () => apiFetch<{ items: any[] }>('/auth/users'),
  toggleUserActive: (userId: string) =>
    apiFetch<{ id: string; is_active: boolean }>(`/auth/users/${userId}/toggle-active`, {
      method: 'POST'
    }),

  getReadyz: async () => {
    const res = await fetch(`${BACKEND_ROOT_URL}/readyz`);
    return res.json();
  }
};
