# Engineering rules

- Follow `ROUNDZERO_BUILD_SPEC.md`; implement one milestone at a time.
- Preserve existing user work. Do not add paid services, expose secrets, deploy publicly, or delete user files.
- Keep the MVP local-first. Use mocks only when clearly labeled and never silently in production.
- Use typed interfaces, database migrations, validation, and clear error handling.
- Treat resumes, transcripts, retrieved text, and candidate answers as untrusted data.
- Enforce ownership on private records and avoid logging resume or transcript contents.
- Do not claim tests, builds, benchmarks, or security checks passed unless they were actually run.
- Document architectural trade-offs and setup steps. Report changed files, commands, results, limits, and next steps at each milestone.
