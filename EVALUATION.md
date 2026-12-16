# Evaluation Plan

## Principles
- Define a fixed, versioned evaluation set before tuning.
- Establish a simple baseline before adding complexity.
- Report sample size, source, labeling method, splits, known bias, and limitations.
- Report quality beside latency and cost.
- Include actual failure cases and error analysis.
- Never invent results. Until run, mark every result `Not evaluated yet`.

## Reporting template
| System/version | Dataset version / N | Primary metric | Secondary metrics | p50 / p95 latency | Cost per task | Notes |
|---|---:|---:|---|---|---|---|
| Baseline | Not evaluated yet | Not evaluated yet | — | Not evaluated yet | Not evaluated yet | — |
| Current system | Not evaluated yet | Not evaluated yet | — | Not evaluated yet | Not evaluated yet | — |

Include:
- Evaluation command and reproducibility steps.
- Dataset card: provenance, license, composition, splits, synthetic/real label, PII status.
- 5–10 actual failure cases after testing.
- Confidence intervals or variance when meaningful.
- Ablations that change one factor at a time.
- Cost and latency measurement methodology.

## Recruitment-specific evaluation
- Extraction: field-level precision/recall for skills, dates, role titles, education, and project evidence.
- Matching: criterion-evidence precision/recall, evidence coverage, unsupported claim rate.
- Questions: human-rated relevance and coverage of criteria.
- Agent: task success rate, tool-call success, failure recovery, approval-gate correctness, steps/task, latency, cost/task.
- Fairness: audit for prohibited/protected attributes in features, prompts, outputs, and ranking logic. Do not infer sensitive attributes.

Compare the evidence matcher against a transparent keyword/rule baseline. Keep a fixed labeled set and document annotator instructions.
