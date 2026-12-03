# PRD: OPD Triage Assistant (ZENITH 2K26, HC-01)

| | |
|---|---|
| **Product** | OPD Triage Assistant for an Overloaded Government Hospital |
| **Document type** | Product Requirements Document + architecture plan (no code) |
| **Status** | Draft v1.0, ready for build kickoff |
| **Target** | Single hospital OPD, ~800 walk-ins/day, 2 doctors, bursty morning peak |
| **Core principle** | Asymmetric safety: never under-triage a true emergency; over-triage is the cheaper error |

---

## 0. Assumptions and open items

The judging criteria and the exact `evaluate.py` contract are **not available yet**. The plan is therefore built around a pluggable evaluator (see section 8.6) and documented assumptions, so that nothing in the architecture changes when the real contract arrives.

| ID | Assumption (default used in this plan) | How it gets resolved |
|---|---|---|
| A-01 | `evaluate.py` takes a predictions file with per-record triage level, department, and an emergency flag, plus an abstain marker | Check the file the moment it is released; adapt only `eval/adapters/` |
| A-02 | Cost matrix: under-triaging a true emergency costs about 20x an over-triage; the exact level-distance weights are unknown, so a parametrised matrix is used (section 8.2) | Replace parameters with the official matrix |
| A-03 | Triage level 1 is most urgent, 5 least urgent (ESI-style) | Confirm against the domain primer |
| A-04 | Department labels are a fixed list found in the data; the list is audited before modelling | Phase 0 data audit |
| A-05 | Temperature unit in the data is not guaranteed; a value like 96 may be a Fahrenheit entry or a corrupt value | Phase 0 data audit decides; the UI always asks the nurse to confirm when ambiguous |
| A-06 | Team size and skill split are unknown; the roadmap is organised into independent workstreams so any split works | Assign workstreams at kickoff |
| A-07 | All data is synthetic; no real PHI is handled | Stated in README; production notes included |
| A-08 | Only the provided arrival log is available for the wait-time stretch goal; service times per level are assumed and stated | Documented in the simulation report |

---

## 1. Product overview

### 1.1 Problem

An OPD sees about 800 walk-ins per day with two doctors. Patients are served first-come first-served, so a patient with chest pain can wait behind dozens of mild cases. The only triage today is a nurse deciding in about 30 seconds.

### 1.2 Vision

A safety-critical clinical decision-support tool that gives the nurse, within a second, a triage level (1 to 5), a recommended department, and the red-flag symptoms found, with a clear explanation, and that turns individual decisions into a live prioritised queue for the doctors.

### 1.3 It is not

This is not "a model that predicts triage level". It is four separated concerns that must never be merged:

1. **Deterministic safety logic:** hard-coded escalation rules that the model cannot override.
2. **Probabilistic inference:** a calibrated model for the long tail of presentations.
3. **Human governance:** nurse override, doctor queue, auditor review.
4. **Operational control:** live queue, ageing, audit trail, drift monitoring, feedback loop.

### 1.4 Goals

| ID | Goal | Measure |
|---|---|---|
| G-1 | Do not miss true emergencies | Emergency recall reported separately; target at least 99% on the test set (stretch: 99.5%), with a confidence interval |
| G-2 | Keep over-triage affordable | Over-triage rate and expected asymmetric cost reported next to recall |
| G-3 | Make unsafe situations visible instead of guessed | Abstention used on invalid critical vitals, low confidence, conflicts; abstentions enriched for emergencies |
| G-4 | Fit the nurse's 60-second window | End-to-end latency p95 under 1 second; rule layer plus model under 100 ms |
| G-5 | Be defensible | Every decision reconstructable from the audit log; every rule has a source citation and tests |
| G-6 | Show operational value | Simulated reduction in mean and p90 wait vs. first-come first-served (stretch goal) |

### 1.5 Non-goals

- Replacing clinical judgement or making diagnoses.
- Integration with any hospital information system, labs, imaging or ECG.
- Real authentication or real PHI handling (schema supports it; the demo does not run it).
- Treating plain accuracy as the objective.

---

## 2. Users and roles

### 2.1 Roles

| Role | Purpose | Primary screen |
|---|---|---|
| **Triage nurse** | Safety-critical user; has about 60 seconds per patient | Nurse view: intake on the left, triage card on the right |
| **Doctor** | Consumes the prioritised queue | Doctor view: live queue, call-next |
| **Admin / auditor** | Governance: rules, recall, logs, calibration | Admin view |
| **Shift supervisor** (optional) | Operational oversight | Queue health strip, overdue alerts, handover summary |

### 2.2 Permission matrix

| Capability | Nurse | Doctor | Admin/auditor | Supervisor |
|---|---|---|---|---|
| Create intake and run triage | Yes | No | No | No |
| Override level upward | Yes (no reason needed) | No | No | No |
| Override level downward | Yes (reason mandatory) | No | No | No |
| Request re-measure of a vital | Yes | No | No | No |
| View live queue | Yes | Yes | Yes | Yes |
| Call next patient / close visit | No | Yes | No | No |
| View rule register and audit log | No | No | Yes | Read-only |
| View metrics, calibration, recall | No | No | Yes | Aggregates only |
| Edit rules | No | No | No (rule changes go through repo and version bump) | No |
| Export override/abstention CSV | No | No | Yes | No |

### 2.3 Authentication

Demo: role switcher. The schema carries `users`, `roles`, `sessions` and every action stores `actor_user_id` from day one, so adding real login later changes no table. Production path (README only): hospital SSO or OTP, encryption at rest, retention policy.

---

## 3. Scope and phasing

| Tier | Contents |
|---|---|
| **Must (MVP)** | Intake form; data-quality validator; red-flag detector (lexicon plus learned); rule engine with register; calibrated model for level, department, emergency probability; safety arbiter with abstention; triage card with explanation; override flow; live queue with ageing; audit log; admin dashboard with emergency recall; evaluator and report |
| **Should** | Shift handover summary; "explain why not" panel; rule coverage report; abstention enrichment analysis; drift-monitoring stub; waiting-room token display |
| **Stretch (in plan, not on the critical path)** | Wait-time simulation on the arrival log (FCFS vs triage-ordered); top-2 department selection UI; optional local LLM symptom extraction behind a feature flag |

---

## 4. Functional requirements

### 4.1 Intake (module `intake`)

| ID | Requirement |
|---|---|
| FR-IN-01 | Form captures age, sex, BP (systolic/diastolic), pulse, temperature, SpO2, free-text chief complaint, known conditions, medication list |
| FR-IN-02 | Every field accepts "not measured"; missing is stored as missing, never as zero |
| FR-IN-03 | Free text accepts Devanagari, Telugu, Latin transliteration, emojis, truncation; no language selector required |
| FR-IN-04 | Form is operable by keyboard only; target 20 seconds to fill; submit triggers triage immediately |
| FR-IN-05 | Submissions carry an idempotency key so a double click never creates two visits |
| FR-IN-06 | Corrections create a new immutable intake version linked to the same visit; nothing is edited in place |

### 4.2 Data-quality validator

| ID | Requirement |
|---|---|
| FR-DQ-01 | Each vital is classified as `valid`, `missing`, `invalid`, or `ambiguous_unit` |
| FR-DQ-02 | Impossible ranges (initial): systolic at most 0 or above 300; diastolic at most 0 or above 200; pulse at most 0 or above 250; temperature below 30 C or above 45 C (after unit handling); SpO2 below 50% or above 100% |
| FR-DQ-03 | Temperature unit heuristic: values from about 85 to 110 are treated as probable Fahrenheit, converted, and marked `ambiguous_unit` for nurse confirmation; the conversion is never silent |
| FR-DQ-04 | Systolic must exceed diastolic; pulse and SpO2 cross-checks produce amber warnings |
| FR-DQ-05 | Invalid or missing critical vitals are never imputed; the UI asks for re-measurement |
| FR-DQ-06 | A data-quality badge (green/amber/red) is attached to every triage card |

Critical vitals: BP, pulse, temperature, SpO2. Non-critical: weight (if present), medication list.

### 4.3 Language and text processing

| ID | Requirement |
|---|---|
| FR-TX-01 | Unicode normalisation (NFC), case folding, whitespace and emoji handling |
| FR-TX-02 | Transliteration-aware matching: character n-grams plus a variant table for common spellings (for example `seene mein dard`, `gundello noppi`) |
| FR-TX-03 | Script and code-mix indicators stored as features and in the language audit |
| FR-TX-04 | Text is never fully translated to English as the primary path |

### 4.4 Red-flag detector

| ID | Requirement |
|---|---|
| FR-RF-01 | Lexicon layer: multilingual, versioned, source-cited, guaranteed to fire on covered terms |
| FR-RF-02 | Covered families: chest pain, breathlessness, bleeding, unconsciousness, seizure, stroke signs, severe abdominal pain, severe allergic reaction, obstetric danger signs, paediatric danger signs (not feeding, lethargy, grunting), elderly danger signs (confusion, fall) |
| FR-RF-03 | Learned layer: text classifier that adds coverage for paraphrases, typos and code-mixing |
| FR-RF-04 | Output lists each red flag with its **layer of origin** (lexicon, learned, or both) |
| FR-RF-05 | Lexicon recall, learned recall and combined recall are evaluated and reported separately |
| FR-RF-06 | Negation handling for common patterns ("no chest pain", "chest pain nahi hai") with the safe default that **ambiguous negation still fires the flag** |

### 4.5 Rule engine (mandatory escalation layer)

| ID | Requirement |
|---|---|
| FR-RL-01 | Rules are declarative data (not code branches), loaded from versioned files, validated against a schema, and stored with a checksum |
| FR-RL-02 | Each rule has: ID, trigger condition, age band, minimum level, source citation, owner, effective date, status, and at least one positive and one negative test case |
| FR-RL-03 | Rules can only **raise** urgency; no rule may produce a less urgent level than the model |
| FR-RL-04 | If several rules fire, the most urgent minimum level wins; all fired rules are logged |
| FR-RL-05 | Rules run **before and independently of** the model and still run if the model service is down |
| FR-RL-06 | The rule register (all rules with citations, versions, fire counts) is visible in the admin view; this is the "teams must show these rules" deliverable |
| FR-RL-07 | Rule coverage report: for each true emergency in the test set, whether at least one rule fired |

### 4.6 Clinical model

| ID | Requirement |
|---|---|
| FR-ML-01 | Outputs: class probabilities for level 1 to 5, department probabilities, emergency probability |
| FR-ML-02 | Probabilities are calibrated on held-out data; calibration is reported (reliability curve and expected calibration error) |
| FR-ML-03 | Final level is chosen by minimising expected asymmetric cost, not by taking the most likely class |
| FR-ML-04 | Emergency flag threshold is derived from the cost ratio (about 1 in 21, roughly 4.8%, when a miss costs 20 and a false alarm costs 1) and then validated empirically |
| FR-ML-05 | Per-decision explanation: top contributing signals in plain language |
| FR-ML-06 | Model artefacts are versioned; every decision stores the model version and feature snapshot |

### 4.7 Safety arbiter and abstention

| ID | Requirement |
|---|---|
| FR-AR-01 | `final_level = most urgent of (model level, highest rule minimum, red-flag minimum if any)` |
| FR-AR-02 | Abstain when: (a) calibrated confidence is below threshold or top two levels are within a narrow margin; (b) a critical vital is invalid or missing and the complaint alone cannot justify a level; (c) model and rules conflict materially |
| FR-AR-03 | An abstention shows "Cannot assess safely, send to nurse now", with reasons, and queues the patient at Level 2 |
| FR-AR-04 | The nurse may accept, re-measure and re-run, or override with level and reason |
| FR-AR-05 | Abstention rate, reasons and emergency enrichment are reported; the rate is capped by a monitored target (section 13) |
| FR-AR-06 | If the model service errors or times out, the arbiter degrades to rules plus red flags; if neither gives a basis for a level, the result is an abstention, never a guess |

### 4.8 Triage card (output)

Always shown, always in the same layout:

1. Triage level, colour-coded and labelled in words (not colour alone).
2. Recommended department (top-2 if uncertain).
3. Red flags detected, with layer of origin.
4. Rules fired, with rule ID and source.
5. Top model signals in plain language.
6. Confidence band: high / medium / low.
7. Data-quality badge.
8. Abstention banner if applicable.
9. "Checked and not present" list of red flags (explain-why-not).
10. Actions: accept, override, request re-measure.

### 4.9 Override

| ID | Requirement |
|---|---|
| FR-OV-01 | Raising urgency: allowed instantly, no reason required, logged |
| FR-OV-02 | Lowering urgency: reason is mandatory (free text plus a coded reason), logged, flagged for weekly safety review |
| FR-OV-03 | Logged fields: timestamp, patient ID, AI level, AI confidence, rules fired, nurse level, reason, nurse ID, model version, rule version |
| FR-OV-04 | Overrides export as a CSV correction set for retraining |

### 4.10 Queue

| ID | Requirement |
|---|---|
| FR-QU-01 | Order by effective priority, then arrival time |
| FR-QU-02 | Ageing: Level 3 to 5 patients are visually flagged and may be promoted **in queue order only** after configurable waits (for example Level 3 after 30 minutes, Level 4 after 60); the clinical level never changes |
| FR-QU-03 | Levels 1 and 2 are never aged down or reordered by ageing |
| FR-QU-04 | "Call next" claims a patient atomically so two doctors can never call the same person |
| FR-QU-05 | Queue health strip: counts per level, oldest waiting patient, red alert if any Level 1 or 2 patient waits beyond a safety threshold |
| FR-QU-06 | Real-time updates to all open views (target under 2 seconds) |
| FR-QU-07 | Abstentions occupy Level 2 position and are visually distinct until a nurse resolves them |

### 4.11 Audit and governance

| ID | Requirement |
|---|---|
| FR-AU-01 | Append-only audit log of every intake, decision, rule firing, override, abstention, queue event and rule or model version change |
| FR-AU-02 | Any decision can be replayed to reproduce the exact card shown at that time |
| FR-AU-03 | Rule and model changes require a version bump and appear in the audit log |
| FR-AU-04 | Weekly metrics: override rate and direction, abstention rate, emergency recall, rule-fire frequency, with a drift alert stub |

### 4.12 Admin dashboard

Rule register; emergency recall (headline, with confidence interval); asymmetric cost; calibration plot; confusion matrix by level; abstention breakdown; override log; rule-fire counts; language-audit summary; export buttons.

### 4.13 Wait-time simulation (stretch)

Replay the arrival log through the queue in accelerated time with two doctors and assumed service times by level; compare first-come first-served with triage-ordered service; report mean wait, p90 wait, time-to-first-clinician for true emergencies, and queue length over time.

---

## 5. Business rules

### 5.1 Triage scale (confirm wording against the domain primer)

| Level | Meaning | Typical handling |
|---|---|---|
| 1 | Resuscitation, immediate life threat | Immediate |
| 2 | Emergent, high risk | Next available doctor, nurse alerted |
| 3 | Urgent | Standard priority |
| 4 | Less urgent | Lower priority |
| 5 | Non-urgent | Lowest priority |

### 5.2 Decision pipeline precedence

1. Data-quality validation.
2. Red-flag detection and rule evaluation (independent of the model).
3. Model inference.
4. Arbiter: take the most urgent of model level and rule minimum.
5. Abstention checks.
6. Queue insertion.
7. Optional nurse override, only path that can lower the level.

### 5.3 Example rule seeds (all to be verified against the primer and cited)

| Rule ID | Trigger | Action |
|---|---|---|
| R-SPO2-01 | Adult SpO2 below 90% | Minimum Level 2 |
| R-SPO2-02 | SpO2 below 85% or cyanosis mentioned | Level 1 |
| R-BP-01 | Systolic BP below 90 with altered consciousness | Level 1 |
| R-HR-01 | Age-banded severe tachycardia or bradycardia | Minimum Level 2 |
| R-TEMP-01 | Infant under 3 months with fever | Minimum Level 2 |
| R-CP-01 | Chest pain with sweating, radiation or breathlessness | Minimum Level 2, Cardiology |
| R-NEURO-01 | Face droop, arm weakness, speech difficulty | Level 1 or 2, Emergency/Neurology |
| R-OB-01 | Pregnancy with bleeding or severe pain | Minimum Level 2, OB/GYN |
| R-PED-01 | Infant with not feeding or lethargy | Minimum Level 2 |
| R-SEIZ-01 | Active seizure or unconsciousness | Level 1 |

Thresholds are placeholders until read from the primer; every final value carries a citation.

### 5.4 Override rules

- Raising: no reason, always allowed.
- Lowering: reason mandatory; if the lowered level is below what a fired rule demanded, the UI shows a stronger confirmation and the event is flagged as high-severity for review.
- Override never deletes the AI result; both are stored.

### 5.5 Abstention queue handling

Abstentions enter at Level 2 with a "needs nurse reassessment" status and a short time limit. Once the nurse finalises (accept, re-measure, override), the queue entry is updated in place with an event record, so the patient does not stay inflated at Level 2.

### 5.6 Department mapping

One primary department per patient. If the top two are close, show both and let the nurse choose. Fallback is General Medicine. Deterministic mappings exist for time-critical red flags (cardiac, stroke, obstetric).

---

## 6. Data flows

### 6.1 Triage flow (happy path)

1. Nurse submits intake. The API assigns an idempotency key check and creates `visit` and `intake_version`.
2. Validator classifies vitals and attaches the data-quality badge.
3. Text normaliser produces normalised text and script/code-mix features.
4. Red-flag detector (lexicon plus learned) returns flags with origin.
5. Rule engine evaluates the versioned rule set and returns fired rules with minimum level.
6. Model service returns calibrated probabilities (level, department, emergency).
7. Arbiter fuses results, checks abstention triggers, builds the card.
8. The decision, rule firings and flags are written in one transaction; an audit event is appended.
9. The queue service inserts or updates the queue entry; subscribers receive a real-time event.
10. The card returns to the nurse (target p95 under 1 second end to end).

### 6.2 Degraded flows

| Situation | Behaviour |
|---|---|
| Model service down or slow | Rules plus red flags decide; if no basis, abstain at Level 2 |
| Optional LLM extraction slow | 500 ms timeout, fall back to lexicon only, log the fallback |
| Database write fails | The card is still shown with a visible "not saved" warning and retried; the nurse is never blocked from acting |
| Real-time channel drops | Doctor view falls back to polling every few seconds and shows a connection indicator |

### 6.3 Override flow

Nurse chooses a new level; if lowering, enters reason; the API records `override` linked to the decision, updates the queue entry, appends an audit event; lowering overrides land in the weekly review list.

### 6.4 Doctor flow

Doctor opens the queue, presses "call next"; the API claims the top eligible entry atomically (skipping locked rows), marks it `in_consultation`, and broadcasts the change; closing the visit records completion time, which feeds wait-time metrics.

### 6.5 Learning loop (offline)

Overrides and abstention outcomes are exported, reviewed, and used as candidates for retraining; nothing retrains automatically. Every new model goes through the evaluation gate in section 8.5 before it can be activated.

---

## 7. Non-functional requirements

| Area | Requirement |
|---|---|
| Latency | End-to-end p95 under 1 s; rule layer plus model under 100 ms; optional LLM capped at 500 ms |
| Throughput | 800 intakes/day with a morning burst of around 150 per hour; design target 10x headroom |
| Availability | Core path works with zero internet; no component outside the Docker stack is required |
| Safety | Rules independent of the model; no silent imputation; abstain instead of guess |
| Auditability | Append-only, replayable, tamper-evident |
| Accessibility | Colour plus text labels, large touch targets, keyboard-first, readable at arm's length |
| Localisation | UI labels in English with a structure ready for other languages; free text is multilingual |
| Security (demo) | Role-based access, synthetic data only, no secrets in the repo |
| Reproducibility | Fixed seeds, pinned dependencies, one command to rebuild models and reports |
| Observability | Structured logs with request IDs; latency histogram; model and rule versions on every log line |

---

## 8. Model, evaluation and metrics plan

### 8.1 Data audit (Phase 0, before any modelling)

Deliverable: a short audit report covering the 30k records.

- Label distributions: level, department, emergency flag (about 4% positives, so roughly 1,200 emergencies).
- Vital distributions and impossible-value rates; temperature unit evidence (decides A-05).
- Language audit: script distribution, code-mix rate, typo and truncation rate, emoji rate.
- Duplicates and near-duplicates (leakage risk across splits).
- Label noise check: 20 sampled complaints with their labels reviewed by hand.
- Department list and any rare or ambiguous departments.
- Missingness patterns and whether missingness correlates with emergencies.

### 8.2 Cost model

Because the official matrix is unknown (A-02), costs are parametrised and kept in one config file.

| True case | Predicted | Cost (default) |
|---|---|---|
| True emergency | Under-triaged by k levels | 20 x k |
| Non-emergency | Over-triaged by k levels | 1 x k |
| Non-emergency | Under-triaged by k levels | 2 x k (lower than emergency cost, higher than over-triage) |
| Any | Abstain | 1 (roughly one level of over-triage), so abstaining is cheap relative to a miss but not free |

Reported alongside: expected cost per patient, and the same figure under a sensitivity range (miss cost 10x, 20x, 40x) to show the design is not fragile to the exact ratio.

### 8.3 Modelling approach

- **Features:** age and age band; sex; vitals with explicit missing and invalid indicators; derived values (shock index, pulse pressure, age-adjusted vital deviations); known conditions and medication count; red-flag indicators; text features (character n-gram TF-IDF reduced with SVD, optional multilingual embeddings); script and code-mix indicators.
- **Models:** gradient boosting (LightGBM or XGBoost) for the level head, department head and a dedicated emergency head. A transparent baseline (logistic regression on the same features) is built first as a floor and for comparison.
- **Decision rule:** pick the level that minimises expected cost under calibrated probabilities (Bayes decision), not the arg-max class.
- **Emergency threshold:** start from p = c_false_alarm / (c_false_alarm + c_miss), about 4.8% for 1 vs 20, then tune on validation data to reach the recall goal.
- **Calibration:** fit on a separate calibration fold; isotonic or temperature scaling, chosen by expected calibration error.
- **Explanations:** per-decision top signals from SHAP, translated into plain-language phrases; the rule trace is shown separately.
- **Optional LLM:** disabled by default; may only turn messy free text into structured symptom tags, with a timeout and fallback; it never assigns a level.

### 8.4 Splits and validation

- Stratified by emergency flag and level; a sealed test set (for example 20%) touched only for final reporting.
- Grouping by duplicate clusters so near-duplicate text does not leak across splits.
- Cross-validation on the training portion; calibration on a held-out fold; thresholds chosen on validation only.
- Recall is reported with a Wilson confidence interval, because 4% prevalence means a small number of positives.

### 8.5 Metrics (report separately and prominently)

| Priority | Metric |
|---|---|
| Headline | Emergency recall (sensitivity) on the hidden true-emergency slice, with interval |
| Headline | Expected asymmetric cost per patient vs. baselines (plain-accuracy model, always-Level-3, first-come first-served equivalent) |
| Core | Under-triage count and rate by level; over-triage rate |
| Core | Calibration error and reliability curve |
| Core | Department accuracy and top-2 accuracy; General Medicine fallback rate |
| Core | Rule coverage: share of true emergencies where a rule fired; share caught by rules only, model only, both |
| Core | Abstention rate, reason breakdown, emergency enrichment among abstentions, cost saved by abstaining |
| Supporting | Red-flag recall: lexicon, learned, combined; false-positive rate |
| Supporting | Performance by age band, sex, script/language, and data-quality state |
| Supporting | Latency distribution |
| Stretch | Simulated mean, p90 wait and time-to-clinician for emergencies |

**Release gate:** a model or rule-set version can be activated only if emergency recall is not lower than the current version's and expected cost does not rise beyond a stated tolerance.

### 8.6 Evaluator adapter

All evaluation goes through a thin adapter layer: our own metrics module computes everything from a standard internal prediction table, and `eval/adapters/` converts that table to whatever format the official `evaluate.py` expects. When the official script is released, only the adapter changes. The official script's score is then reported next to our own report, never instead of it.

---

## 9. Database schema and core entities

Engine: PostgreSQL 16. Conventions: UUID primary keys (time-ordered), `timestamptz` in UTC, snake_case, no soft-deleted clinical data, every table has `created_at`, and clinical tables are insert-only.

### 9.1 Entity relationship overview

```mermaid
erDiagram
    users ||--o{ audit_events : "acts"
    roles ||--o{ users : "has"
    patients ||--o{ visits : "has"
    visits ||--o{ intake_versions : "has"
    intake_versions ||--|| triage_decisions : "produces"
    triage_decisions ||--o{ rule_firings : "includes"
    triage_decisions ||--o{ red_flag_hits : "includes"
    triage_decisions ||--o{ overrides : "may have"
    triage_decisions ||--o| abstentions : "may have"
    visits ||--|| queue_entries : "occupies"
    queue_entries ||--o{ queue_events : "logs"
    rule_sets ||--o{ rules : "contains"
    rules ||--o{ rule_firings : "fires as"
    model_versions ||--o{ triage_decisions : "used by"
    lexicon_versions ||--o{ lexicon_terms : "contains"
    eval_runs ||--o{ eval_metrics : "reports"
    sim_runs ||--o{ sim_results : "reports"
```

### 9.2 Reference and governance tables

| Table | Purpose | Key columns and constraints |
|---|---|---|
| `roles` | Role catalogue | `id` PK; `name` unique, check in (nurse, doctor, admin, supervisor) |
| `users` | Demo and future real users | `id` PK; `display_name` not null; `role_id` FK not null; `is_active` default true |
| `sessions` | Sign-in sessions (role switcher in demo) | `id` PK; `user_id` FK; `started_at`; `ended_at` nullable |
| `departments` | Department list from data audit | `id` PK; `code` unique; `name`; `is_fallback` boolean, exactly one true (partial unique index) |
| `model_versions` | Registered models | `id` PK; `name`; `version`; `artifact_checksum` not null; `trained_at`; `train_data_checksum`; `metrics_json`; `status` check in (candidate, active, retired); unique (`name`, `version`); at most one `active` (partial unique index) |
| `rule_sets` | A released set of rules | `id` PK; `version` unique; `checksum` not null; `effective_from` not null; `status` check in (draft, active, retired); one `active` at a time |
| `rules` | Individual rule within a set | `id` PK; `rule_set_id` FK; `rule_code` (for example R-SPO2-01); `age_band` check in (infant, child, adult, elderly, all); `condition_json` not null; `min_level` smallint check 1..5; `source_citation` not null; `owner` not null; unique (`rule_set_id`, `rule_code`) |
| `lexicon_versions` | Red-flag lexicon release | `id` PK; `version` unique; `checksum`; `status` |
| `lexicon_terms` | Terms and variants | `id` PK; `lexicon_version_id` FK; `flag_code` not null; `term` not null; `script` check in (latin, devanagari, telugu, mixed); `min_level_hint` smallint nullable; `source_citation`; unique (`lexicon_version_id`, `flag_code`, `term`) |

### 9.3 Clinical tables (insert-only)

| Table | Purpose | Key columns and constraints |
|---|---|---|
| `patients` | Synthetic patient identity | `id` PK; `external_ref` unique nullable; `sex` check in (female, male, other, unknown); `birth_year` nullable; no names stored in the demo |
| `visits` | One OPD encounter | `id` PK; `patient_id` FK; `arrival_at` not null; `idempotency_key` unique not null; `status` check in (waiting, in_consultation, completed, left_without_seen); `completed_at` nullable, must be after `arrival_at` |
| `intake_versions` | Immutable intake snapshot | `id` PK; `visit_id` FK; `version_no` int, unique with `visit_id`; `age_years` numeric check 0..120; `age_band` check in (infant, child, adult, elderly); `sbp`, `dbp`, `pulse`, `temp_c`, `spo2` all nullable numerics; `vital_flags_json` (per-vital state: valid, missing, invalid, ambiguous_unit, plus the raw entered value); `complaint_raw` text not null; `complaint_normalised` text; `known_conditions` text array; `medications` text array; `entered_by` FK users |
| `triage_decisions` | Everything the system decided for one intake version | `id` PK; `intake_version_id` FK unique; `model_version_id` FK nullable (null when model unavailable); `rule_set_id` FK not null; `lexicon_version_id` FK not null; `model_level` smallint nullable; `rule_min_level` smallint nullable; `final_level` smallint not null check 1..5; `department_primary` FK; `department_secondary` FK nullable; `emergency_prob` numeric check 0..1; `confidence_band` check in (high, medium, low); `is_abstained` boolean not null; `data_quality` check in (green, amber, red); `explanation_json` not null; `feature_snapshot_json` not null (for replay); `latency_ms` int; `degraded_mode` boolean |
| `rule_firings` | Which rules fired | `id` PK; `decision_id` FK; `rule_id` FK; `evidence_json`; unique (`decision_id`, `rule_id`) |
| `red_flag_hits` | Red flags found | `id` PK; `decision_id` FK; `flag_code`; `origin` check in (lexicon, learned, both); `matched_text`; `score` nullable |
| `abstentions` | Why and how an abstention was resolved | `id` PK; `decision_id` FK unique; `reasons` text array not null, each from a fixed list (low_confidence, critical_vital_invalid, signal_conflict, model_unavailable); `resolved_at` nullable; `resolution` check in (accepted, re_measured, overridden) nullable; `resolved_by` FK nullable |
| `overrides` | Nurse changes | `id` PK; `decision_id` FK; `from_level` smallint; `to_level` smallint check differs from `from_level`; `direction` generated (raise or lower); `reason_code` nullable; `reason_text` nullable; **check: if `direction` = lower then reason is not null**; `overridden_below_rule` boolean; `actor_user_id` FK; `needs_review` boolean |

### 9.4 Queue tables

| Table | Purpose | Key columns and constraints |
|---|---|---|
| `queue_entries` | Current state of each waiting visit | `id` PK; `visit_id` FK unique; `clinical_level` smallint not null; `effective_priority` smallint not null; `ageing_promoted` boolean; `status` check in (waiting, needs_reassessment, in_consultation, done); `claimed_by` FK nullable; `claimed_at` nullable; `enqueued_at` not null |
| `queue_events` | History of every queue change | `id` PK; `queue_entry_id` FK; `event_type` check in (enqueued, level_changed, ageing_promoted, claimed, released, completed); `payload_json`; `at` |

Index plan: partial index on `queue_entries (effective_priority, enqueued_at)` where `status = 'waiting'` so "call next" is an index scan; index on `visits (arrival_at)`; index on `triage_decisions (final_level)`; index on `overrides (needs_review)` where true.

### 9.5 Audit and evaluation tables

| Table | Purpose | Key columns and constraints |
|---|---|---|
| `audit_events` | Append-only global log | `id` PK; `at` not null; `actor_user_id` FK nullable; `event_type`; `entity_type`; `entity_id`; `payload_json`; `prev_hash` and `row_hash` (hash chain for tamper evidence); **database rules/triggers reject UPDATE and DELETE** |
| `eval_runs` | One evaluation execution | `id` PK; `model_version_id` FK; `rule_set_id` FK; `dataset_name`; `split`; `started_at`; `config_json`; `official_score` nullable |
| `eval_metrics` | Metrics per run | `id` PK; `eval_run_id` FK; `metric_name`; `slice_name`; `value`; `ci_low`; `ci_high`; unique (`eval_run_id`, `metric_name`, `slice_name`) |
| `sim_runs` / `sim_results` | Wait-time simulation | `sim_runs`: config (service times, doctors, ageing thresholds), policy (fcfs or triage); `sim_results`: mean wait, p90 wait, time-to-clinician for emergencies, queue length series |

### 9.6 Integrity rules

- Clinical and audit tables: no UPDATE or DELETE grants for the application role (queue tables excepted, where updates are logged to `queue_events`).
- `final_level` must never be less urgent than `rule_min_level` (check constraint: `final_level <= rule_min_level` when the rule level is not null, with 1 most urgent), unless an `overrides` row exists for the decision.
- One active model, one active rule set, one active lexicon at any time.
- Every foreign key has an index; all enums are checked in the database, not only in code.

---

## 10. API surface (contract level)

| Area | Endpoints (method and path) | Notes |
|---|---|---|
| Triage | `POST /api/v1/triage` | Idempotency key header; returns the full card |
| Triage | `POST /api/v1/visits/{id}/re-measure` | New intake version, new decision |
| Override | `POST /api/v1/decisions/{id}/override` | Reason required when lowering |
| Queue | `GET /api/v1/queue`, `POST /api/v1/queue/call-next`, `POST /api/v1/visits/{id}/complete` | Call-next is atomic |
| Real time | `GET /api/v1/stream/queue` | Server-sent events; polling fallback |
| Admin | `GET /api/v1/rules`, `/metrics`, `/audit`, `/overrides`, `/abstentions`, `/calibration` | Read-only |
| Exports | `GET /api/v1/exports/overrides.csv`, `/abstentions.csv` | Admin only |
| Simulation | `POST /api/v1/simulations`, `GET /api/v1/simulations/{id}` | Stretch |
| Health | `GET /healthz`, `GET /readyz` | Model, rules and DB readiness |

Errors use one consistent envelope with a machine-readable code, a human message and a request ID.

---

## 11. Technology stack

| Layer | Choice | Why | Alternative considered |
|---|---|---|---|
| Backend API | Python 3.12, FastAPI, Pydantic v2 | Same language as the ML code; typed contracts; async; auto API docs | Flask (less typing support), Node (splits ML and API) |
| ML | scikit-learn, LightGBM, SHAP, rapidfuzz, optional sentence embeddings (pre-cached) | Strong on tabular plus text; fast CPU inference; explainable | Deep nets (no gain at 30k rows, harder to explain) |
| Text | Unicode normalisation, character n-gram TF-IDF, a transliteration variant table | Robust to code-mixing and typos without translation | Full machine translation (slow, lossy) |
| Rules | YAML rule files, JSON-schema validation, small safe expression evaluator | Declarative, reviewable, testable; no arbitrary code execution | Hard-coded if-statements (not auditable) |
| Database | PostgreSQL 16 | Constraints, JSONB, row locking, triggers for immutability | SQLite (weak concurrency and constraint features for the audit story) |
| Real time | Server-sent events from the API; Postgres as source of truth | Simple, no extra broker at this scale | Redis or Kafka (unnecessary at 800/day) |
| Frontend | React 18, TypeScript, Vite, Tailwind, TanStack Query | Fast single-page UI; typed API client | Streamlit (quick, but weaker for live queue and nurse workflow) |
| Charts | Recharts or Chart.js | Calibration, recall and queue charts | None needed beyond these |
| Packaging | Docker Compose (api, web, db, optional llm) | One command, offline, reproducible | Bare-metal setup (fragile on demo day) |
| Testing | pytest, Hypothesis (property tests for rules), Playwright (UI smoke), k6 or Locust (load) | Covers safety logic, UI and latency | n/a |
| Tooling | Ruff, mypy, pre-commit, GitHub Actions | Quality gates, including the evaluation gate | n/a |
| Optional LLM | Small local model via Ollama, behind a feature flag, default off | Symptom extraction only | Hosted API (breaks offline requirement) |

---

## 12. Folder structure

```
opd-triage/
├── README.md
├── PRD.md
├── docker-compose.yml
├── Makefile                         # one-command targets: setup, audit, train, eval, test, demo
├── .env.example
├── config/
│   ├── cost_matrix.yaml             # asymmetric cost parameters (single source)
│   ├── thresholds.yaml              # abstention, ageing, safety alert thresholds
│   └── age_bands.yaml
├── rules/
│   ├── v1/
│   │   ├── rules.yaml               # escalation rules with citations
│   │   ├── schema.json              # validation schema
│   │   └── tests/                   # positive and negative case per rule
│   └── CHANGELOG.md
├── lexicon/
│   ├── v1/
│   │   ├── red_flags.yaml           # multilingual terms and variants
│   │   └── negations.yaml
│   └── CHANGELOG.md
├── data/
│   ├── raw/                         # provided files (git-ignored)
│   ├── interim/
│   ├── processed/
│   └── README.md                    # data dictionary and audit pointers
├── ml/
│   ├── audit/                       # Phase 0 data and language audit
│   ├── features/                    # vitals, text, age-band features
│   ├── models/                      # baseline, level, department, emergency heads
│   ├── calibration/
│   ├── decision/                    # expected-cost decision rule, abstention policy
│   ├── explain/                     # SHAP and plain-language signal mapping
│   ├── training/
│   └── artifacts/                   # versioned model files (git-ignored, checksummed)
├── eval/
│   ├── metrics/                     # recall, cost, calibration, slices, intervals
│   ├── adapters/                    # converts internal predictions to official evaluate.py format
│   ├── simulation/                  # FCFS vs triage queue replay
│   └── reports/                     # generated report outputs
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/                  # routers: triage, queue, override, admin, exports, stream
│   │   ├── core/                    # config, logging, errors, security, request ids
│   │   ├── domain/
│   │   │   ├── validation/          # data-quality validator
│   │   │   ├── text/                # normalisation, transliteration, language indicators
│   │   │   ├── redflags/            # lexicon and learned detector
│   │   │   ├── rules/               # engine, loader, safe evaluator
│   │   │   ├── model/               # inference wrapper, timeouts, fallback
│   │   │   ├── arbiter/             # fusion, abstention, explanation builder
│   │   │   └── queue/               # ordering, ageing, atomic claim
│   │   ├── db/                      # models, session, repositories
│   │   ├── services/                # orchestration of the triage pipeline, audit writer
│   │   └── schemas/                 # Pydantic request and response models
│   ├── migrations/                  # versioned migrations including immutability triggers
│   └── tests/
│       ├── unit/
│       ├── safety/                  # rule coverage, upward-only property tests, invalid-vital cases
│       ├── integration/
│       └── load/
├── frontend/
│   ├── src/
│   │   ├── views/                   # nurse, doctor, admin
│   │   ├── components/              # triage card, queue table, health strip, rule register
│   │   ├── api/                     # typed client
│   │   ├── hooks/                   # queue stream, role switcher
│   │   └── styles/
│   └── tests/e2e/
├── infra/
│   ├── docker/                      # Dockerfiles
│   └── ci/                          # workflows including evaluation gate
└── docs/
    ├── decisions/                   # architecture decision records
    ├── runbook.md                   # demo-day runbook and recovery steps
    ├── safety-case.md               # claims, evidence, residual risks
    └── production-notes.md          # PHI, auth, retention, scaling notes
```

---

## 13. Failure modes and bottlenecks, with prevention

### 13.1 Clinical safety and model failures

| Failure mode | Impact | Prevention and detection |
|---|---|---|
| Model under-triages a true emergency | Highest-severity failure | Upward-only rules independent of the model; cost-based decision rule; emergency threshold near 4.8% then tuned; emergency recall as release gate; recall dashboard with interval |
| Optimising plain accuracy by accident | Looks good, scores badly | Accuracy never used as the selection metric; cost matrix in config; baseline comparison in every report |
| Poor calibration (a "70%" that means 30%) | Wrong thresholds and abstention | Separate calibration fold; ECE and reliability curves tracked; recalibration is part of every model release |
| Rare emergencies and thin positives (about 4%) | High variance recall estimates | Stratified splits; Wilson intervals; report counts, not only percentages |
| Label noise in synthetic data | Misleading ceiling | Phase 0 label review; noise-robust choices; report per-slice results |
| Over-triage flood (everyone Level 2) | Defeats the purpose of triage | Over-triage rate in the headline report; cost already penalises it; weekly review of level distribution against expected mix |
| Abstention overload (too many Level 2 abstains) | Same as above, and nurse fatigue | Target abstention rate (for example below 8 to 10%) monitored; quick re-measure flow resolves abstentions; resolved abstentions leave the Level 2 position |
| Abstention used as a cop-out | Low value | Enrichment analysis must show abstentions contain more true emergencies than the base rate |
| Distribution drift (new complaint wording, new season) | Silent degradation | Weekly drift stub on override rate, abstention rate, rule-fire frequency, emergency recall; alert thresholds |

### 13.2 Data and input failures

| Failure mode | Impact | Prevention and detection |
|---|---|---|
| Invalid or missing vitals (0 BP, 96 C) | Garbage-in decisions | Validator; no silent imputation; abstain on critical invalid vitals; nurse prompted to re-measure |
| Temperature unit confusion (96 may be Fahrenheit) | Missed fever or false alarm | Unit heuristic with mandatory visible confirmation; unit evidence from the data audit |
| Code-mixed text and typos | Missed symptoms | Character n-grams; variant table; lexicon plus learned layer; recall by language slice |
| Negation errors ("no chest pain") | Wrong flag | Safe default: ambiguous negation still fires the flag |
| Patient under- or over-reports | Wrong level | Vitals and rules do not depend on the narrative alone; conflict detection; nurse override |
| Duplicate submission | Double visits | Idempotency key |
| Leakage through duplicate records | Inflated metrics | Group-aware splits |

### 13.3 System and operational failures

| Failure mode | Impact | Prevention and detection |
|---|---|---|
| Model service crash or timeout | No model output | Rules plus red flags still run; if no basis, abstain; degraded-mode banner and counter |
| Optional LLM slow or hallucinating | Latency and wrong tags | Off by default; 500 ms timeout; extraction only; lexicon fallback |
| Rule file error or bad deployment | Missing safety net | Schema validation at load; checksum recorded; app refuses to start without a valid active rule set; test suite must cover every rule |
| Two doctors call the same patient | Confusion | Atomic claim with row locking and skip-locked semantics |
| Queue starvation of low-acuity patients | Unfairness, walkouts | Ageing that promotes queue position only; health strip; overdue alerts |
| Real-time stream drops | Stale doctor view | Reconnect logic, polling fallback, visible connection indicator |
| Database outage | No persistence | Card still shown with a "not saved" warning; retry queue; readiness probe; backups documented |
| Audit tampering | Loss of trust | Insert-only permissions; deny-update/delete triggers; hash chain; periodic chain verification |
| Demo-day network failure | Failed demo | Fully offline Docker stack; pre-built images; recorded fallback demo; seed script for demo data |
| Model and rule version mismatch | Irreproducible decisions | Versions pinned on every decision; replay tool; one active version enforced in the database |

### 13.4 Bottlenecks at scale

At 800 visits per day the system is far from any limit (roughly one request every 36 seconds on average, bursts of a few per minute), so the real risks are correctness and operations, not throughput. The plan still states what breaks first at larger scale.

| Scale step | First bottleneck | Planned response |
|---|---|---|
| Burst at the single hospital (for example 20 intakes in a minute) | Model inference and DB writes | Model loaded once per process; batch-free single-row inference under 100 ms; connection pooling; one transaction per triage |
| Several counters in one hospital | Concurrent queue claims | Row-level locking with skip-locked; partial index on waiting entries |
| Growing audit table | Slow admin queries | Time-based partitioning; summary tables refreshed periodically; indexes on entity and time |
| Real-time fan-out to many viewers | Open connections | Move from process-local fan-out to Postgres notifications or a small broker |
| 50 to 100 sites | Config divergence, central training, data governance | Per-site config and department maps; central training with local inference; site IDs in every table; per-site retention; regional dashboards; clinical safety board for rule changes |
| Model retraining at scale | Silent regressions | Evaluation gate in CI; shadow mode before activation; staged rollout per site |

---

## 14. Testing strategy

| Level | What is tested |
|---|---|
| Rule unit tests | Every rule has positive and negative cases; 100% of the rule register covered |
| Property tests | Fusion never returns a level less urgent than the rule minimum; invalid critical vitals never reach the model as numbers; ageing never changes the clinical level |
| Data-quality tests | Zero BP, impossible temperature, swapped systolic and diastolic, missing everything, unit ambiguity |
| Text tests | Code-mixed samples, transliteration variants, negations, emojis, truncation |
| Model tests | Metrics reproducible from seed; calibration within tolerance; slices reported |
| Integration | Full pipeline from intake to queue; degraded modes (model down, LLM slow, DB write failure) |
| Concurrency | Many simultaneous "call next" requests never double-claim |
| Load | Burst of triage requests meets p95 under 1 second |
| UI end-to-end | Nurse flow in under 60 seconds; override flow; doctor flow; admin views |
| Replay | A stored decision reproduces the identical card |

---

## 15. Implementation roadmap

Ordered by dependency, not by hours, so any team split can follow it. Each phase has a definition of done.

| Phase | Workstream | Deliverables | Definition of done |
|---|---|---|---|
| 0 | Data and spec | Data audit, language audit, department list, unit evidence, evaluator contract check, cost config | Audit report reviewed; A-01 to A-05 resolved or documented |
| 1 | Safety core | Validator, rule schema and rule register v1 with citations, lexicon v1, rule engine, full rule tests | Every rule tested; engine runs standalone with no model |
| 2 | Baseline | Feature pipeline, transparent baseline model, evaluation harness, first report | Baseline numbers reproducible with one command |
| 3 | Main model | Gradient-boosting heads, calibration, cost-based decision rule, emergency threshold, abstention policy, explanations | Emergency recall target met on validation; calibration reported |
| 4 | Backend | Database migrations with immutability, triage pipeline service, override, queue with atomic claim, audit writer, API | Integration and concurrency tests pass; replay works |
| 5 | Frontend | Nurse, doctor, admin views; triage card; queue stream; role switcher | Nurse flow demonstrably under 60 seconds |
| 6 | Hardening | Degraded modes, load test, drift stub, accessibility pass, Docker packaging, runbook | Offline full-stack demo from a clean machine |
| 7 | Stretch | Wait-time simulation, handover summary, waiting-room display, optional LLM extraction | Simulation report with FCFS vs triage comparison |
| 8 | Release | Final sealed-test evaluation, official evaluator run via adapter, safety case, demo script | All headline metrics reported; demo rehearsed twice |

Critical path: Phase 0, then 1, then 3, then 4 and 5 in parallel. Phase 1 and Phase 2 can run in parallel with each other.

---

## 16. Demo and presentation plan

1. **Open with one patient**: a chest-pain patient arriving behind mild cases; show him reaching Level 2 or higher in under a second with the red flag and rule shown.
2. **Show the failure you prevent**: a case a plain-accuracy model gets wrong, caught by the rule layer.
3. **Show data-quality handling**: enter BP 0 and temperature 96; the system asks for re-measurement instead of guessing, and abstains safely.
4. **Show the queue**: live doctor view, ageing, call-next, queue health strip.
5. **Show governance**: admin view with the rule register, emergency recall with interval, abstention enrichment, override log.
6. **Show impact** (stretch): simulated wait-time reduction vs. first-come first-served.
7. **Lead the numbers with**: emergency recall, asymmetric cost, rule coverage, abstention quality, not accuracy.

Prepare a recorded fallback of the demo and a seeded dataset of five to eight representative cases covering emergency, mild, missing vitals, invalid vitals, paediatric, obstetric, code-mixed text, and conflict.

---

## 17. Risks and items to confirm

| ID | Item | Owner | Needed by |
|---|---|---|---|
| O-1 | Official `evaluate.py` input format and exact cost matrix | Team lead | Start of Phase 2 |
| O-2 | Judging criteria and weightings | Team lead | Before Phase 5 |
| O-3 | Triage-level wording and critical-vital thresholds from the domain primer | Safety workstream | Phase 1 |
| O-4 | Department list and unit evidence from the data audit | Data workstream | Phase 0 |
| O-5 | Team size and workstream assignment | Team lead | Kickoff |
| O-6 | Whether a local LLM is worth enabling (decide after seeing lexicon recall) | ML workstream | After Phase 3 |

---

## 18. Safety statement for the README

This system is decision support. A clinician decides. It does not diagnose, it uses only the information on the intake form, and it uses synthetic data only. When it cannot assess safely, it says so and sends the patient to the nurse immediately.
