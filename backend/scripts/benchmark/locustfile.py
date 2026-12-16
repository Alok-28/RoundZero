"""Optional interactive load UI (Locust) for bench_app.py. Mocked inference; not a capacity claim.

Start the benchmark-only server from backend/ (local database only):
    ROUNDZERO_BENCHMARK_MODE=1 uvicorn bench_app:app --app-dir scripts/benchmark --port 8001
Then: locust -f scripts/benchmark/locustfile.py --host http://127.0.0.1:8001
The scripted, reproducible benchmark is api_load.py; prefer it for recorded results.
"""

from uuid import uuid4

from locust import HttpUser, between, task


class InterviewCandidate(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        self.client.headers["Authorization"] = f"Bearer bench-{uuid4()}"

    @task
    def interview_session(self) -> None:
        created = self.client.post("/api/v1/interviews", json={
            "role": "Backend developer", "mode": "technical", "difficulty": "adaptive", "duration_seconds": 900,
            "allow_cloud_processing": True,  # mocked inference; needed when the server is in cloud mode
        }, name="create")
        if created.status_code != 201:
            return
        session_id = created.json()["id"]
        try:
            view = self.client.post(f"/api/v1/interviews/{session_id}/start", name="start")
            for _ in range(3):
                if view.status_code != 200 or view.json()["status"] != "active":
                    break
                view = self.client.post(f"/api/v1/interviews/{session_id}/turns", json={
                    "client_turn_id": str(uuid4()), "expected_version": view.json()["version"],
                    "answer": "I would read the query plan and check indexes.",
                }, name="answer")
            self.client.get(f"/api/v1/interviews/{session_id}", name="recover")
            self.client.post(f"/api/v1/interviews/{session_id}/finish", name="finish")
        finally:
            self.client.delete(f"/api/v1/interviews/{session_id}", name="delete")
