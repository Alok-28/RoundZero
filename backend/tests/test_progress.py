from uuid import uuid4

from app.services.progress import _average, _gap_counts


def test_weighted_history_average() -> None:
    assert _average([(80.0, 2), (50.0, 1)]) == 70.0


def test_recurring_gap_counts_distinct_sessions() -> None:
    first, second = uuid4(), uuid4()
    rows = [
        {"session_id": first, "missing_concepts": ["Query plan", "query plan"]},
        {"session_id": second, "missing_concepts": [" QUERY   PLAN ", "Indexes"]},
    ]
    gaps = _gap_counts(rows)
    assert len(gaps) == 1
    assert gaps[0].concept == "Query plan"
    assert gaps[0].session_count == 2
