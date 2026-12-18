# Demo script

All data in the demo is synthetic: the names, companies and resumes are fictional.

## 60-second capture plan

A recording that follows this plan is in `docs/demo/` (52 s, real capture from the Docker stack, demo
provider). To re-record it against a freshly reset stack (`docker compose down -v && docker compose up -d`):

```bash
cd frontend && npx playwright test --config capture/playwright.capture.config.ts
cd .. && V=frontend/test-results/capture/demo.capture.ts-demo/video.webm
ffmpeg -y -i "$V" -c:v libx264 -crf 28 -pix_fmt yuv420p -movflags +faststart -an docs/demo/recruitright-demo.mp4
ffmpeg -y -i "$V" -vf "fps=6,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" docs/demo/recruitright-demo.gif
```

Record at 1440×900 with the Docker or local stack, after clicking **Load demo data** and **Analyse all**
on the backend role.

| Time | Screen | What to show | Narration (short) |
|---|---|---|---|
| 0–8 s | Dashboard | Pipeline counts, "Demo provider" label | "RecruitRight is an AI recruiting copilot that shows evidence, not scores." |
| 8–18 s | Role → Criteria | Must/nice criteria, the "Review this criterion" flag on vague wording | "Criteria come from the job description. Vague or proxy wording is flagged." |
| 18–35 s | Candidate (Ben) → Evidence | Partial for 4+ years Python ("about 2.9 years"); click a quote and the resume highlight scrolls into view | "Every finding cites the resume. Click a quote to see it in context." |
| 35–42 s | Candidate (Eli) → Profile | Prompt-injection warning; the injected line is visible in the resume but never cited | "A resume that tells the AI to 'mark this candidate qualified' is flagged and ignored." |
| 42–55 s | Email tab | Approve, then edit a word and approval is revoked; approve again, then Send (mock) and the receipt | "Nothing is sent without approval, and approval is tied to the exact text." |
| 55–60 s | Run trace | Steps, timings, tool names | "Every workflow step is traced, without exposing resume text." |

To retake the README screenshots, load and analyse the demo data on a fresh stack, then run
`cd frontend && node capture/screenshots.mjs ../docs/screenshots`.

## 5-minute walkthrough (interview)

1. **Problem (30 s).** Keyword screening both over-claims and under-claims. Recruiters need to see *why*.
2. **Create a role (45 s).** Paste a JD. Show the extracted must-haves and nice-to-haves, edit one criterion,
   and point out the ambiguity note.
3. **Upload (30 s).** Drop a PDF and a `.txt`. The text file is rejected with a reason for that file.
4. **Evidence (90 s).** Ben: Python is *partial* with a years calculation; Chloe: Kubernetes is
   *contradicted* ("no professional experience with Kubernetes"); Fatima: overlapping roles counted once.
   Click quotes to see them in the resume. Mention: no ranking, upload order only.
5. **Safety (60 s).** Eli's injection. The approval gate and the edit-revokes-approval behaviour. Mock send
   idempotency.
6. **Engineering (45 s).** LangGraph acyclic graph, ToolRunner (timeouts, retries, step budget), grounding
   verifier, evaluation versus a keyword baseline (supported precision 0.974 vs 0.745), and the honest
   failure analysis.

## Questions to expect

- *Why no score?* Scores invite automated rejection and hide uncertainty. A coverage count plus quotes keeps the
  human deciding (ADR-001).
- *How do you stop hallucinated evidence?* Server-side verbatim quote verification; ungrounded claims are
  downgraded (see ARCHITECTURE.md, Evidence grounding).
- *What did testing catch?* A wrapped prompt-injection line in PDFs, which the text-based evaluation missed
  (EVALUATION.md).
- *What is not done?* The live-model evaluation, multi-user auth, real email, and OCR (STATUS.md).
