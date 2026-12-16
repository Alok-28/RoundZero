# Text interview API

All routes use `/api/v1` and require a Supabase bearer access token. The canonical answer path is REST.

| Method | Path | Purpose |
|---|---|---|
| POST | `/interviews` | Create a session with `role`, `mode`, `difficulty`, `duration_seconds`, optional owned `resume_id` and `jd_id`, and optional cloud consent |
| GET | `/interviews?limit=20&offset=0` | List the user's sessions |
| GET | `/interviews/{id}` | Recover current state and persisted turns |
| POST | `/interviews/{id}/start` | Generate and save the first question; repeated calls return the current session |
| POST | `/interviews/{id}/turns` | Submit `client_turn_id`, `expected_version`, and `answer` |
| POST | `/interviews/{id}/finish` | End a session idempotently |
| DELETE | `/interviews/{id}` | Delete the session, turns, and checkpoint |
| POST | `/interviews/{id}/audio/transcribe` | Upload consented browser audio and receive editable text without submitting a turn |
| POST | `/interviews/{id}/audio/speak` | Generate WAV for an owned question using local Kokoro ONNX |
| GET | `/interviews/{id}/report` | Generate or read the saved coaching report after completion |
| POST | `/interviews/{id}/report/retry` | Retry a failed report |
| GET | `/interviews/{id}/report.pdf` | Download the owner's ready report as a PDF |
| GET | `/progress` | Assessed skill history, weighted averages and gaps repeated across sessions |
| GET | `/coach/plan` | Latest study actions and next-session recommendation |
| GET | `/resumes` | List up to 100 of the signed-in user's saved resume records |
| DELETE | `/resumes/{id}?delete_linked_interviews=false` | Remove resume analysis and cached context; optionally purge linked interviews |
| GET | `/jobs` | List up to 100 of the signed-in user's saved job descriptions |
| DELETE | `/jobs/{id}?delete_linked_interviews=false` | Remove job context; optionally purge linked interviews |

`mode` is `technical`, `hr`, or `resume`. `difficulty` is `easy`, `medium`, `hard`, or `adaptive`. `duration_seconds` is 300, 900, or 1800. The response includes `status`, `version`, and ordered turns; private expected concepts are never returned. A stale version or concurrent processing state returns 409. Model saturation or failure returns 503. The client should reload `GET /interviews/{id}` and retry with the current version and the same `client_turn_id` when appropriate.

Audio transcription uses multipart form fields `file` and `consent=true`. The file must be 10 MB or less and decode to at most 120 seconds. The response contains `text`, `language`, `duration_seconds`, `model`, `session_version`, and `question_id`. The user can correct `text` before sending it through the canonical `/turns` endpoint.

Question speech accepts JSON `{ "question_id": "<turn UUID>" }`. The question must belong to the authenticated user's session. The response is `audio/wav` with `Cache-Control: no-store`; no audio file is retained. Missing model files or a busy voice worker return 503. A foreign or nonexistent question returns 404.

The report endpoint requires a completed interview. It returns `pending`, `ready`, or `failed` status. A ready report includes an overall coaching score only when at least one answer has verifiable evidence, plus per-question rubric dimensions, exact answer quotes, strengths, gaps, suggested answers and validated source links. A missing or unverifiable quote withholds that question's score. Reports are generated on first read and persisted; repeated reads do not rerun inference. PDF is available only when the report is ready and is returned with `Cache-Control: no-store`.

Progress is derived when a report becomes ready. Only questions with a valid coaching score add a skill point; each point stores the session, skill, average score and assessed-answer count. Overall and per-skill averages weight each point by its answer count. Recurring gaps require the same normalized concept in at least two distinct scored sessions. The coach plan is based on the latest ready report, prioritizes repeated missing concepts, and offers up to three tasks. A report with no scored answers produces an empty plan with an honest recommendation. Both routes require authentication and scope all data to the verified user ID.

Deleting an interview cascades to its turns, checkpoint, evaluations, report, skill progress and study plan. Deleting a resume or job description without `delete_linked_interviews=true` removes its saved analysis/context and invalidates an in-flight linked interview, but historical question and answer text remains. Use `delete_linked_interviews=true` when those linked sessions must also be removed. The UI asks for confirmation and labels the two choices. API responses under `/api/v1` include `Cache-Control: no-store`, `X-Request-ID` and `X-Content-Type-Options: nosniff`.
