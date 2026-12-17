# Interview walkthrough (about 5 minutes)

## 1. The problem (30 s)
AI screening tools often give a score with no reason behind it. Recruiters can't check the score, and a
hallucinated skill can decide who gets an interview. RecruitRight shows **evidence, not scores**. Each
criterion is backed by a quote from the resume, and a person makes every decision.

## 2. Demo (2 min)
Follow `docs/DEMO_SCRIPT.md`:
1. Open the synthetic role and view the criteria extracted from the job description.
2. Open Ava's candidate page. The evidence quotes are highlighted in the resume itself.
3. Open Eli's page. The resume contains a hidden instruction to the AI, which is flagged and ignored.
4. Edit the email draft. It cannot be sent until it is approved. Editing it after approval cancels the
   approval.
5. Show the run trace with each step's timing and retries.

## 3. Design decisions worth discussing (1.5 min)
- **Grounding check:** a quote that is not verbatim in the resume is dropped. This removes hallucinated
  evidence; it does not make the label correct (ADRs in `DECISIONS.md`).
- **The workflow is fixed, not an open-ended agent:** LangGraph runs a set sequence of steps. This keeps
  runs predictable, testable and cheap to run.
- **Approval is bound to a hash of the draft:** approving one draft cannot authorise a different one.
- **Offline demo mode:** a deterministic rules engine lets anyone run, test and evaluate the system
  without an API key. CI does not need any secrets.
- **Protected characteristics** are never used to rank or filter candidates.

## 4. How I know it works (45 s)
- 102 backend tests (92% coverage) and 15 Playwright tests, including axe accessibility checks and a mobile
  layout test.
- An evaluation against a keyword baseline, with a holdout split: accuracy 0.889 vs 0.756 (demo provider).
  The failure analysis is in `EVALUATION.md`.
- A real bug I found through the UI: a hidden AI instruction split across two lines of a PDF got through the
  filter. I wrote failing tests first, then fixed it.

## 5. What I'd do next
Evaluate the system against a live model, add semantic retrieval for paraphrased skills, add OCR, and add
multi-user accounts. I'd also have someone other than me review the tests (see `STATUS.md`).
