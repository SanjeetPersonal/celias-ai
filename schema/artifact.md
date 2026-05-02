# Artifact Factory Schema (v0.1)

The Artifact Factory generates the documentation artifacts hospital AI governance committees and ONC HTI-1-certified Health IT vendors require: model cards (CHAI-aligned, HTI-1 § 170.315(b)(11) source-attribute compatible) and bias subgroup performance reports.

## Why this exists

Three forces make these artifacts table stakes:

1. **ONC HTI-1 final rule** requires 31 source attributes for predictive Decision Support Interventions in certified Health IT.
2. **CHAI assurance labs** are establishing model cards as the de facto standard for healthcare AI documentation.
3. **Hospital AI governance committees** universally request a model card and bias report as part of vendor onboarding diligence.

Producing these by hand takes 20-40 hours of analyst time per product. The Artifact Factory generates a polished first draft in seconds, leaving the customer's compliance lead and counsel to review and approve.

## Artifact types

| Type | Purpose | Format |
|---|---|---|
| `model_card` | Counsel-reviewable, CHAI-aligned summary of intended use, training data, performance, fairness, limitations | Markdown (V0); PDF later |
| `bias_subgroup_report` | Per-subgroup performance metrics across demographic strata, comparison tables, fairness assessment | Markdown (V0); PDF later |
| `posture_summary` | Customer-facing summary of regulatory posture for board / security review | Markdown |

## Model card fields

Mirrors HTI-1 § 170.315(b)(11) source attributes plus CHAI extensions:

1. **Identity:** product name, vendor, version, last updated, intended environment
2. **Intended use:** clinical context, intended population, contraindications
3. **Output:** what the model produces, output specification, decision boundary
4. **Training data:** sources, time period, sample size, geographic and demographic composition, exclusion criteria
5. **Validation methodology:** internal and external validation, sample sizes, methodology
6. **Performance metrics:** sensitivity, specificity, PPV, NPV, AUC, calibration, by clinically-relevant subgroups
7. **Fairness assessment:** subgroup performance gaps, mitigation steps, residual concerns
8. **Limitations:** known failure modes, edge cases, do-not-use scenarios
9. **Maintenance:** update cadence, drift monitoring, performance re-evaluation
10. **Regulatory:** FDA status, ONC certification scope, state-specific obligations
11. **Contact:** clinical lead, technical lead, compliance contact for questions

## Bias subgroup report fields

| Field | Notes |
|---|---|
| `product_name` | |
| `evaluation_period` | Date range of data evaluated |
| `subgroup_axes` | E.g. age, sex, race/ethnicity, primary language |
| `metrics_per_axis` | Per-subgroup metrics: sample size, sensitivity, specificity, PPV, NPV, calibration |
| `gap_analysis` | Differences across subgroups, statistical significance |
| `mitigations` | Documented steps to address detected gaps |
| `residual_risk` | Honest assessment of unresolved bias concerns |
| `methodology` | How metrics were computed, what dataset, what controls |

## Inputs

The Factory needs:

- A `CustomerProfile` (for product identity, vendor types, AI behavior summary)
- The current `PostureReport` for regulatory context
- Customer-supplied performance data (sample sizes, metrics, methodology) — passed in as a `PerformanceData` object

The Factory does NOT invent performance numbers. If the customer hasn't measured subgroup performance, the report flags it as a gap rather than fabricating data.

## Counsel review propagation

Every generated artifact carries `counsel_review_status: pending-outside-counsel` and the standard Celias disclaimer. Customers must have outside counsel review before submitting to a regulator or hospital.

## Output discipline

- Markdown is the primary V0 output; suitable for customer paste-into-Word or PDF rendering downstream.
- The Factory never claims performance numbers it cannot trace back to the supplied PerformanceData.
- Missing input fields surface as `[GAP — please provide]` placeholders, not silent omissions.
