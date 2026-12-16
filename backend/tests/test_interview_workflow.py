from app.schemas.question import Question
from app.services.questions import QuestionResult
from app.workflows.interview import build_interview_graph, route_answer


def base_state() -> dict:
    return {
        "role": "Backend developer",
        "mode": "technical",
        "difficulty": "medium",
        "adaptive_enabled": True,
        "candidate_context": "Python and SQL",
        "previous_questions": [],
        "last_answer": None,
        "followups": 0,
        "answered_count": 0,
        "question_budget": 3,
        "elapsed_seconds": 0,
        "duration_seconds": 300,
        "allow_cloud_processing": False,
    }


def test_graph_asks_one_initial_question() -> None:
    calls = []

    def generate(request):
        calls.append(request)
        return QuestionResult(
            Question(
                question_text="How would you investigate a slow SQL query?",
                topic="SQL",
                difficulty=request.difficulty,
                expected_concepts=["indexes"],
            ),
            "mock-test-only",
            None,
            None,
        )

    result = build_interview_graph(generate).invoke(base_state())

    assert result["next_question"]["topic"] == "SQL"
    assert len(calls) == 1
    assert calls[0].allow_cloud_processing is False


def test_router_follows_up_weak_answer_and_respects_budget() -> None:
    state = {**base_state(), "last_answer": "I do not know", "expected_concepts": ["indexes"], "current_topic": "SQL", "answered_count": 1}

    decision = route_answer(state)

    assert decision["topic_hint"] == "SQL"
    assert decision["difficulty"] == "easy"
    assert route_answer({**state, "answered_count": 3})["finish"] is True


def test_fixed_difficulty_does_not_change() -> None:
    state = {**base_state(), "adaptive_enabled": False, "last_answer": "short", "expected_concepts": ["indexes"], "current_topic": "SQL", "answered_count": 1}

    assert route_answer(state)["difficulty"] == "medium"
