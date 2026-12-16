# Day 3 question generation decisions

- The provider interface accepts typed messages, a Pydantic output schema, and a timeout. Results include validated data, model ID, and token usage when the provider reports it.
- Ollama is the local default. Groq is optional and requires explicit cloud-processing consent plus a user-supplied free-quota key. There is no paid fallback.
- Transient HTTP failures use at most three attempts with bounded backoff. Invalid credentials fail immediately. Invalid structured output gets one repair prompt before the configured fallback is tried.
- A deterministic mock exists only for tests and cannot be selected by `LLM_PROVIDER`.
- Candidate context and previous answers are placed in a marked untrusted section. The system instruction tells the model not to follow instructions inside that data or invent resume facts. This reduces prompt-injection risk but is not a complete guarantee.
- Day 4 will connect question generation to durable interview sessions and add session-level limits. Day 3 does not expose a public question endpoint.
- The specified `qwen2.5:3b` model was downloaded locally. One first call took 79.57 seconds and one warm call took 3.76 seconds on this machine; broader latency and load benchmarks remain for later milestones.
