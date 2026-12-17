# Versioned releases

## v0.1.0 draft

Both package manifests currently declare 0.1.0. This is a proposed first release.

- Practice technical, behavioral, resume and coding interviews.
- Review editable speech transcripts and export coaching reports.
- Voice availability depends on local model setup. Browser coding results are for practice.

## Maintainer checklist

1. Work from a dedicated project repository. Inspect tracked files for private data, configuration and generated assets. Review redistribution terms for PyMuPDF, browser runtimes, models and knowledge sources.
2. Use major versions for breaking changes, minor for compatible features and patch for fixes. Document any pre-1.0 incompatibilities. Align backend/pyproject.toml, frontend/package.json and its lockfile.
3. Verify [setup and checks](../README.md#checks) on a clean checkout. Exercise migrations on a disposable database and the primary Playwright journey. Record the commit, environment, results, skipped checks, migration steps and known limitations in the release notes.
4. After approval, create an annotated tag such as `git tag -a v0.1.0 -m "DryRun v0.1.0"` at the verified commit. Push only that tag to the confirmed project remote and draft a GitHub release from it.
5. Review the source archive and notes before publishing. Link the published release in the README and update the roadmap. Never reuse a published tag.
