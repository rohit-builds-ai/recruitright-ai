# QA

This folder records the QA pass that `QA_FRAMEWORK_FINAL.md` requires.

- **`QA_REPORT.md`:** the final report, using the framework's section 15 template. It is the only report:
  section 14 of the framework lists one file per area, but at this project's size those areas are sections
  of this one report.
- **`BUG_REPORTS.md`:** the defect log, using the framework's section 12.2 fields.
- **`probes/blackbox_probes.py`:** black-box checks against a running stack.
- **`evidence/`:** raw logs and probe output, from the code committed as `fa8b19a`. The E2E log was
  captured after that commit; the others were captured from the same code just before it. The output of the
  first probe run, which had the failures, was not saved.

The pass was **not independent**: the agent that built the product also ran it. See the note at the top of
`QA_REPORT.md`. The release decision belongs to the project owner (section 20 of the report).
