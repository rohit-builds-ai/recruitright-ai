# Evaluation results (generated)

- Generated: 2026-12-17 12:25:53  |  Provider: `demo`  |  Dataset: `v1` (12 synthetic resumes, 90 labelled criterion judgements)
- Labels: single annotator (project author); see `evals/datasets/v1/dataset.json` for the rubric.

## Criterion-to-evidence matching vs keyword baseline

| Split | Method | N | Status accuracy | Macro-F1 | Supported precision | False 'supported' | Gap-detection recall |
|---|---|---:|---:|---:|---:|---:|---:|
| all | baseline | 90 | 0.756 | 0.412 | 0.745 | 14 | 0.696 |
| all | system | 90 | 0.889 | 0.892 | 0.974 | 1 | 0.978 |
| dev | baseline | 66 | 0.758 | 0.414 | 0.707 | 12 | 0.667 |
| dev | system | 66 | 0.909 | 0.909 | 0.963 | 1 | 0.972 |
| holdout | baseline | 24 | 0.75 | 0.402 | 0.857 | 2 | 0.8 |
| holdout | system | 24 | 0.833 | 0.837 | 1.0 | 0 | 1.0 |

- Evidence hit rate (expected passage appears in returned quotes): **0.915** (n=59)
- Quotes returned: 109; ungrounded quotes dropped by verifier: 0

## Extraction

- Job-description criteria: precision **1.0**, recall **1.0** (n=15 expected criteria)
- Resume skills: precision **0.99**, recall **1.0**, F1 **0.995**
- Total years within ±0.5y: **10/12**; degree detection: **10/12**

## Agent workflow (end-to-end through the API)

- Runs: 12; task success rate: **1.0**; statuses: {'completed': 12}
- Average steps per task: 10.75 (max 11); tool-call success rate: 1.0
- Run latency p50 / p95: 317.2 / 343.2 ms (Latency is in-process wall time with the deterministic demo provider and SQLite; it excludes network/model latency and is not representative of a live LLM provider.)
- Approval gate: {'send_without_approval_blocked': 12, 'approved_send_ok': 12, 'duplicate_send_noop': 12, 'n': 12}; mock sends recorded: 12
- Cost per task: $0 (deterministic demo provider; no model calls).

## Matching errors (system vs label)

| Resume | Criterion | Label | System | Baseline | Explanation |
|---|---|---|---|---|---|
| backend_03_chloe.txt | B4 | partial | not_found | not_found | No mention of REST APIs was found in the resume. Absence in the resume is not evidence that the candidate lack |
| backend_04_dev.txt | B2 | supported | partial | supported | PostgreSQL is listed in the skills section, but no work or project description shows it being used. |
| backend_04_dev.txt | B3 | supported | partial | supported | Docker, Kubernetes are listed in the skills section, but no work or project description shows them being used. |
| backend_04_dev.txt | B4 | supported | partial | supported | REST APIs is listed in the skills section, but no work or project description shows it being used. |
| backend_04_dev.txt | B5 | supported | not_found | not_found | No degree was found in an education section. The criterion accepts equivalent experience; review work history. |
| frontend_02_hugo.txt | F1 | partial | supported | supported | About 6.6 years of React experience across 1 role(s) (requirement: 3+). Calculated from the date ranges in the |
| holdout_01_kai.txt | B5 | supported | not_found | not_found | No degree was found in an education section. The criterion accepts equivalent experience; review work history. |
| holdout_01_kai.txt | B7 | partial | not_found | not_found | No mention of AWS was found in the resume. Absence in the resume is not evidence that the candidate lacks the  |
| holdout_02_lena.txt | B7 | supported | not_found | not_found | No mention of AWS was found in the resume. Absence in the resume is not evidence that the candidate lacks the  |
| holdout_03_omar.txt | B1 | supported | partial | supported | Python is mentioned, but the duration of that experience could not be determined from dated roles. |
