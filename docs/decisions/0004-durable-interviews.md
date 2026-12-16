# Day 4 durable text interviews

- LangGraph routes each answer through a deterministic adaptive router and generates the next question through the Day 3 provider interface. This is a small workflow graph in the API process, not an independent agent service.
- PostgreSQL stores sessions, turns, and checkpoints. A session version changes after the first question and each completed answer. Clients send `expected_version` and a UUID `client_turn_id`; duplicate retries return the saved state, while stale versions return 409.
- A short database transaction claims processing with a token. Model inference runs after commit. Another short transaction saves the answer, next question, checkpoint, and new version. Tokens prevent a stale worker from committing after recovery.
- `GET /interviews/{id}` reconciles processing states older than three minutes and returns durable turns for reconnect. Session ownership is enforced in every query, with RLS enabled on the tables.
- Routing uses answer length and literal concept coverage as provisional signals. It asks a simpler clarification after a weak answer, probes a detail after an adequate answer, and can increase adaptive difficulty after a strong answer. Detailed rubric evaluation and RAG arrive in later milestones; these heuristics are not coaching scores.
- Inference concurrency is bounded to one local call by default. The API returns 503 if the slot is busy. Question budgets are 3, 8, and 15 for 5, 15, and 30 minute targets; explicit finish is idempotent.
- Deleting a resume clears its snapshot from linked workflow checkpoints before deleting the extracted resume context, so interrupted sessions cannot retain that deleted resume context.
