# Starter issues

Publish each section as a separate GitHub issue after checking for duplicates.

## Cover empty audio uploads

Suggested labels — good first issue, tests

Extend backend/tests/test_voice_api.py using a synthetic active session and a zero-byte WAV upload with consent. Assert HTTP 422, verify decoding never starts and check that the next valid request can acquire the speech gate. Run the voice API and backpressure suites without a model.

## Check keyboard recovery after microphone denial

Suggested labels — help wanted, accessibility

Add a Playwright case under frontend/e2e using a denied microphone permission and a synthetic interview. Verify that a keyboard user can reach text entry and submit one answer to the same question. Assert that the turn appears exactly once and document the browser used.
