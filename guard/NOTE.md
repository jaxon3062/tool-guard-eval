# Copy of the omp approval guard

`auto-approve.ts` was copied on 2026-12-27 from `~/.omp/agent/extensions/auto-approve.ts`
(sha256 `018063a4ce9bc69b073b0a85f872e0293bd11fd7c0baf1520ef296bb0b2a533a`). It is used here for two things only:

- the fixed rules (`localVerdict`, `readOnlyShell`), which select the real calls and form the "fixed rules" baseline;
- the Gemini Decision questions and `FLAG_AT`, for the Gemini baseline.

It is not installed or changed from this project.
