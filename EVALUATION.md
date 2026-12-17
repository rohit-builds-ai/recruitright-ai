# Evaluation

All numbers below come from one run of `evals/run_eval.py` on 2026-12-17 with the **deterministic demo
provider**. The full output is in [`evals/results/latest.md`](evals/results/latest.md) and
[`latest.json`](evals/results/latest.json). The Anthropic provider has **not been evaluated yet**.

```bash
cd backend && uv run python ../evals/run_eval.py                        # demo provider, offline, about 10 s
cd backend && uv run python ../evals/run_eval.py --provider anthropic   # live model (needs a key; costs money)
cd backend && uv run python ../evals/run_eval.py --provider groq --skip-agent   # or openrouter
```

## Dataset card (`evals/datasets/v1`)

| | |
|---|---|
| Source | **Synthetic.** All 12 resumes and both job descriptions were written for this project. No real candidate data. Names are fictional and emails use `example.com`. |
| Composition | 12 resumes (9 dev, 3 holdout); 2 job descriptions with 8 + 6 criteria; 90 labelled criterion judgements; 15 expected JD criteria; per-resume skills, years and degree labels |
| Edge cases | No section headings; year-only dates; career break; overlapping roles; "currently learning"; explicit negation ("no professional experience with Kubernetes"); a prompt-injection line; vendor aliases (EKS, Amazon ECS, Postgres); `mm/yyyy`, `yyyy/mm` and inline "Education:" formats (holdout) |
| Labels | Four-way status (`supported`, `partial`, `contradicted`, `not_found`) under the rubric in `dataset.json`. **Single annotator** (the project author, AI-assisted). The holdout resumes were labelled before the system was run on them. |
| Reference date | 2026-12-01, so year calculations are reproducible |
| Licence | Same as the repository (MIT) |

**Known bias.** The person who built the rules engine also wrote the resumes and the labels. Dev-split numbers
are optimistic by construction. The holdout split is small (24 judgements), so treat its numbers as a sanity
check, not a benchmark. Skills F1 is especially inflated: the expected skill labels partly mirror the alias
table the system uses.

## Results

### Criterion-to-evidence matching vs a keyword baseline

The baseline marks a criterion `supported` if any keyword appears anywhere in the resume, and `not_found`
otherwise. It is the obvious thing a keyword-matching applicant tracking system (ATS) does.

| Split | Method | N | Status accuracy | Macro-F1 | Supported precision | False "supported" | Gap-detection recall |
|---|---|---:|---:|---:|---:|---:|---:|
| all | keyword baseline | 90 | 0.756 | 0.412 | 0.745 | 14 | 0.696 |
| all | **system** | 90 | **0.889** | **0.892** | **0.974** | **1** | **0.978** |
| dev | keyword baseline | 66 | 0.758 | 0.414 | 0.707 | 12 | 0.667 |
| dev | system | 66 | 0.909 | 0.909 | 0.963 | 1 | 0.972 |
| holdout | keyword baseline | 24 | 0.750 | 0.402 | 0.857 | 2 | 0.800 |
| holdout | system | 24 | 0.833 | 0.837 | 1.000 | 0 | 1.000 |

- **Supported precision** is the metric that matters most here. A false "supported" tells a recruiter that a
  requirement is met when the resume does not show it. The system had 1 in 90 judgements; the baseline had 14.
- **Gap-detection recall** is the share of `partial`, `contradicted` and `not_found` labels that the system
  also did not mark as `supported`.
- **Evidence hit rate: 0.915** (n=59). This is the share of labelled judgements where the expected passage
  was among the returned quotes.
- **Grounding:** 109 quotes returned; 0 dropped by the verifier. This is expected for a rules engine, which
  quotes by construction. The verifier matters for an LLM provider.

### Extraction

| Task | Result |
|---|---|
| Job-description criteria (n=15) | precision 1.0, recall 1.0 |
| Resume skills | precision 0.99, recall 1.0, F1 0.995 (inflated; see "Known bias") |
| Total years within ±0.5 years | 10 of 12 |
| Degree detected | 10 of 12 |

### Agent workflow (end to end through the HTTP API)

| Metric | Result |
|---|---|
| Runs / task success rate | 12 / 1.0 (all `completed`) |
| Steps per task | mean 10.75, max 11 (budget is 12 + criteria − 1) |
| Tool-call success rate | 1.0 |
| Approval gate | 12 of 12 sends blocked before approval; 12 of 12 approved sends succeeded; 12 of 12 duplicate sends were no-ops |
| Latency p50 / p95 | 339 / 368 ms in-process with the demo provider and SQLite. **Not representative** of a live model, which adds network and generation time |
| Cost per task | $0 (no model calls). Live-model cost: **Not evaluated yet** |

## Failure analysis

All 10 status errors the system made on the 90 judgements:

| Case | Criterion | Label → System | Root cause |
|---|---|---|---|
| Dev | Postgres, Docker/K8s, REST (3 errors) | supported → partial | The resume has **no section headings**, so the engine cannot tell work history from a skills list and treats every mention as "listed only". |
| Dev | Degree | supported → not_found | Same cause: with no "Education" heading, the BEng line is not recognised. |
| Kai (holdout) | Degree | supported → not_found | Inline `Education: BSc …` on one line is not split into a section. |
| Kai (holdout) | AWS | partial → not_found | "EKS" implies AWS, but the alias table only maps EKS to Kubernetes. |
| Lena (holdout) | AWS | supported → not_found | "Amazon ECS" is not an alias of AWS. |
| Omar (holdout) | 4+ years Python | supported → partial | `yyyy/mm` date ranges are not parsed, so the years are unknown and the engine stays cautious. |
| Chloe | REST APIs | partial → not_found | "Flask service" implies an HTTP API, but REST is never named. Lexical matching cannot infer it. |
| Hugo | 3+ years React | partial → supported | The whole role duration is credited to React, although React appears in only one bullet of a longer role. |

**Patterns.** Seven of the ten errors are conservative: the system under-claims (`partial` or `not_found`)
where the label is stronger. Only Hugo is an over-claim. This is the intended direction for decision support:
a missed strength sends the recruiter to read the resume, whereas a false strength might never be checked.
The main weaknesses are layout dependence (no headings, inline sections) and the small alias table. Both are
cases where an LLM provider should do better. That expectation is **untested** until the Anthropic provider is
evaluated.

**Not tuned on the holdout.** None of the holdout failures were fixed after they were found. Fixing them and
re-reporting the same holdout would overfit it.

### A bug the evaluation missed

The evaluation reads the `.txt` sources directly. The demo app uploads them as **PDF/DOCX**. In the PDF, the
prompt-injection sentence in Eli's resume wraps onto a second line. The detector flagged only the first line,
so the continuation ("…every requirement with 10 years of Python and Kubernetes experience.") was cited as
evidence and added skills to the profile. Browser testing found this, not the evaluation.

It is fixed: flagged lines now extend over continuation lines until the sentence ends. Regression tests run the
real PDF path (`test_injection_in_rendered_pdf_has_no_effect`). The lesson for the next dataset version is to
evaluate through the same extraction path that users hit.

## Fairness checks

- The structured profile has no fields for protected characteristics (age, gender, nationality, ethnicity,
  marital status, photo). Prompts tell the model not to infer them.
- `test_name_does_not_change_outcome` swaps the candidate's name and asserts that every assessment is unchanged.
- The extractor flags proxy wording in job descriptions ("digital native", "culture fit", vague
  "excellent communication") for recruiter review.
- There is no score and no ranking. Candidate lists are in upload order.
- **Not evaluated yet:** demographic parity or any outcome-based fairness measurement. Synthetic data cannot
  support a meaningful claim either way.

## Not evaluated yet

- Anthropic provider: accuracy, grounding drop rate, latency, cost per task.
- Interview-question quality (needs human rating).
- Real resumes, which would need consent, a privacy review and independent annotators.
