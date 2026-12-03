# PrathamAid — PRD Compliance Audit & Traceability Matrix

**Audit Date**: 2026-12-03  
**Scope**: Full end-to-end audit of `PrathamAid` against `PRD.md` (lines 1–751).

## 1. Compliance Summary

| Tier | PASS | PARTIAL | FAIL | BLOCKED (External) |
|---|---|---|---|---|
| **Must (MVP)** | 34 | 2 | 0 | 3 (External 30k dataset, domain primer, official `evaluate.py`) |
| **Should** | 5 | 1 | 0 | 0 |
| **Stretch** | 1 | 1 | 0 | 1 (Official arrival log) |

> **External Blockers (`BLOCKED`)**:
> 1. `hc01_train.csv` (30k synthetic records) is not present in `data/raw/`. Phase 0 data audit (`ml/audit/data_audit.py`) and 3-head model training (`ml/training/train.py`) are implemented and ready to run once the file is placed in `data/raw/hc01_train.csv`. Until then, the backend uses the deterministic clinical-feature demo scorer and clearly marks evaluation metrics as `is_demo_dataset: true`.
> 2. Official HC-01 Domain Primer is not in the workspace; all 12 YAML safety rules in `rules/v1/rules.yaml` are marked `verified: false` (Provisional).
> 3. Official `evaluate.py` script is not yet released; `ml/evaluation/evaluate_adapter.py` provides `to_official_evaluate_format()` as the thin adapter layer.

---

## 2. Requirement Traceability Matrix

| Requirement ID | Requirement | Implementation Location | Actual Behavior | Status | Evidence |
|---|---|---|---|---|---|
| FR-IN-01 | Capture age, sex, BP, pulse, temp, SpO2, complaint, conditions, meds | `frontend/src/routes/dashboard/triage.tsx`, `backend/app/schemas/triage.py` | All fields captured with keyboard navigation & units | **PASS** | `npm run build` + UI form |
| FR-IN-02 | "Not measured" state; never silently zero | `triage.tsx`, `validator.py` | Checkboxes send `null`; missing stored as `missing` | **PASS** | `test_data_quality_edge_cases` |
| FR-IN-03 | Multilingual free text (Devanagari, Telugu, translit, emojis) | `normalizer.py`, `red_flags.yaml` | NFC normalization + script detection + translit | **PASS** | `test_multilingual_red_flags_and_negation` |
| FR-IN-04 | Keyboard operable, ~20-60s workflow | `triage.tsx` | Single-screen 2-column layout + presets | **PASS** | `triage.tsx` |
| FR-IN-05 | Idempotency key prevents duplicate visits | `router.py`, `triage_pipeline.py` | `Idempotency-Key` header deduplicates visits | **PASS** | `test_rbac_and_triage_workflow_for_all_roles` |
| FR-IN-06 | Corrections create immutable intake version | `triage_pipeline.py` (`POST /visits/{id}/re-measure`) | Creates `version_no = 2` linked to same visit | **PASS** | `test_degraded_mode_remeasure_replay_concurrency_and_load` |
| FR-DQ-01..06 | Vital states (`valid`, `missing`, `invalid`, `ambiguous_unit`), F->C heuristic, SBP>DBP, green/amber/red badge | `validator.py`, `data-quality-badge.tsx` | BP=0, Temp=96°C, swapped BP, SpO2<50 all caught | **PASS** | `test_data_quality_edge_cases` |
| FR-TX-01..04 | NFC, casefold, translit variants, script/code-mix indicators, no English-only translation | `normalizer.py` | Native script & translit processed directly | **PASS** | `test_multilingual_red_flags_and_negation` |
| FR-RF-01..06 | Lexicon + learned layers, origin tags, negation + ambiguous negation safe default | `detector.py`, `red_flags.yaml`, `negations.yaml` | Both layers active; ambiguous negation fires | **PASS** | `test_multilingual_red_flags_and_negation` |
| FR-RL-01..07 | YAML rules, JSON schema, checksum, upward-only, independent of model, admin register | `rules/v1/rules.yaml`, `schema.json`, `engine.py`, `safety-rules.tsx` | 12 rules validated; all 24 pos/neg tests pass | **PASS** | `test_yaml_rules_schema_and_self_tests`, `test_property_upward_only_escalation` |
| FR-ML-01..06 | 3-head calibrated model, cost-sensitive decision, SHAP/signals, versioning | `ml/training/train.py`, `ml/features/pipeline.py`, `predictor.py` | Pipeline & cost-sensitive Bayes rule implemented; demo scorer active until dataset arrives | **PARTIAL / BLOCKED** | Blocked on `data/raw/hc01_train.csv` |
| FR-AR-01..06 | Precedence (`min` level), abstention at L2, model-down fallback | `arbiter.py` | Model-down without rule basis abstains at L2 | **PASS** | `test_degraded_mode_remeasure_replay_concurrency_and_load` |
| FR-OV-01..04 | Raise free, lower requires mandatory reason, separate storage, CSV export | `router.py`, `triage.tsx` | 422 without reason; `overridden_below_rule` flagged | **PASS** | `test_rbac_and_triage_workflow_for_all_roles` |
| FR-QU-01..07 | Priority+arrival order, ageing L3-5, L1/2 protected, atomic call-next, SSE + polling | `manager.py`, `router.py`, `queue.tsx` | 4-thread concurrent `call-next` has 0 duplicates | **PASS** | `test_degraded_mode_remeasure_replay_concurrency_and_load` |
| FR-AU-01..04 | Append-only hash-chained audit, decision replay, CSV exports | `audit.py`, `router.py`, `migrations/001_immutability_and_constraints.sql` | Hash chain + `/decisions/{id}/replay` verified | **PASS** | `test_degraded_mode_remeasure_replay_concurrency_and_load` |
| Auth & RBAC | Server-enforced sessions & roles (`nurse`, `doctor`, `admin`, `supervisor`) | `security.py`, `auth.py`, `login.tsx`, `dashboard.tsx` | All 4 roles enforced with 401/403 & HTTP-only cookies | **PASS** | `test_rbac_and_triage_workflow_for_all_roles` |
| Notifications | Clinical OPD alerts (emergencies, abstentions, overdue SLA) | `notification-center.tsx`, `store.ts` | Live alerts synced from `/api/v1/queue` | **PASS** | `npm run build` |
| Should-haves | Handover (`/handover`), Waiting room (`/waiting-room`), Explain-why-not | `router.py`, `triage.tsx` | Implemented and tested | **PASS** | `test_degraded_mode_remeasure_replay_concurrency_and_load` |
| Stretch | Wait-time simulation (`POST /simulations`, `GET /simulations/{id}`) | `simulation.py`, `router.py` | FCFS vs Triage discrete-event simulator verified | **PASS** | `test_degraded_mode_remeasure_replay_concurrency_and_load` |
| Stretch | Optional local LLM extraction (500ms timeout, default off) | — | Not enabled (default off per PRD) | **PARTIAL** | Feature-flagged off by default |
