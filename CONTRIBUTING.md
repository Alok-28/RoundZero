# Contributing to DryRun

Start with the [roadmap](ROADMAP.md) and [starter issues](docs/starter-issues.md).
Check for an existing issue before opening one. Describe the change you plan so others can coordinate.

## First change

1. Fork and clone the project. Run `git rev-parse --show-toplevel` and verify the result is the project directory. Create a branch with `git switch -c fix/short-description`.
2. Follow the [local setup](README.md#run-services-without-docker). For the voice validation tests you only need the backend virtual environment and development dependencies. Skip migrations and server startup for those tests.
3. Read the [architecture overview](docs/architecture/overview.md). Keep the change focused on one milestone. Add a regression test for a bug or a behavior test for a feature.
4. From backend with the environment active, run `python -m pytest tests/test_voice_api.py tests/test_backpressure.py` for a quick check. Run the relevant [full checks](README.md#checks) before submitting. Use a disposable database for integration tests.
5. Review `git diff --cached`. Open a pull request describing the user impact, linked issue, commands, results and skipped checks. Include synthetic screenshots for UI changes.

Keep secrets, recordings, resumes and transcripts out of commits and issues. Use synthetic fixtures and label mocks. Enforce ownership on private data and validate untrusted input. Include migrations for schema changes and record architectural trade-offs in [decisions](docs/decisions).

For usability feedback, choose **Practice feedback** in GitHub Issues. Public reports are optional. For sensitive security reports use private vulnerability reporting if available and avoid posting details publicly.

Contribute only material you can share under the [MIT license](LICENSE). Identify third-party sources and their terms.
