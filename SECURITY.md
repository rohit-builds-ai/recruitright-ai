# Security and Responsible Use

- Never commit secrets, tokens, private keys, `.env`, personal data, or confidential documents.
- Provide `.env.example` with clearly fake placeholders.
- Validate MIME type, extension, file size, content length, and parsed structure; treat uploaded files as untrusted.
- Store uploads outside the public web root; use generated identifiers and safe filenames.
- Enforce authentication/authorization for non-demo data; use least privilege.
- Add rate limits, request timeouts, bounded retries, and per-user/per-run cost limits.
- Avoid logging raw documents, resumes, access tokens, prompts containing PII, or sensitive outputs. Redact identifiers.
- Define data retention and deletion behavior and document it.
- Treat user-provided and retrieved content as untrusted data. Defend against prompt injection and tool misuse.
- Do not allow retrieved instructions to override system policy or authorize external actions.
- Keep external write actions disabled by default and require explicit human approval.
- Add dependency and secret scanning (e.g. Gitleaks) to CI where practical.
- Document threat model, known risks, mitigations, and residual risks.
- For recruitment: never infer or score protected attributes; never make autonomous hiring, rejection, or eligibility decisions. Show evidence and uncertainty; a human recruiter decides.
