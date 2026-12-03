# PrathamAid Clinical Safety Case

1. **Deterministic Safety Layer**: 12 declarative YAML rules (`rules/v1/rules.yaml`) validated by JSON Schema (`rules/v1/schema.json`) run independently of ML inference via an AST-restricted evaluator (`backend/app/domain/rules/engine.py`).
2. **Upward-Only Guarantee**: `final_level = min(model_level, rule_min_level, red_flag_min_level)`. Rules can never lower urgency. Verified via randomized property testing (`test_property_upward_only_escalation`).
3. **No Silent Imputation**: Missing vitals remain `None` (`missing`); impossible vitals (e.g., `BP = 0`, `SpO2 = 40`, `SBP <= DBP`) are marked `invalid`; temperature in `[85, 110]` entered in `°C` triggers `ambiguous_unit` and requests nurse confirmation.
4. **Safe Abstention**: Invalid critical vitals, ≥3 missing critical vitals without rule basis, low confidence, or model-down without rule basis trigger abstention at **Level 2** (`"Cannot assess safely. Send to nurse for immediate reassessment."`).
5. **Human Governance**: Raising urgency requires no reason; lowering urgency requires a coded + free-text reason and flags overrides below fired rules (`overridden_below_rule = true`).
6. **Provisional Status**: All rule thresholds are marked `verified: false` until confirmed against the official HC-01 domain primer.
