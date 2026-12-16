import re
from collections.abc import Callable
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.schemas.question import QuestionRequest
from app.services.questions import QuestionResult


class InterviewState(TypedDict, total=False):
    role: str
    mode: Literal["technical", "hr", "resume"]
    difficulty: str
    candidate_context: str
    previous_questions: list[str]
    last_answer: str | None
    expected_concepts: list[str]
    current_topic: str
    followups: int
    answered_count: int
    question_budget: int
    elapsed_seconds: int
    duration_seconds: int
    allow_cloud_processing: bool
    adaptive_enabled: bool
    decision: dict[str, Any]
    next_question: dict[str, Any]
    model: str


def route_answer(state: InterviewState) -> dict[str, Any]:
    difficulty = state.get("difficulty", "medium")
    if difficulty == "adaptive":
        difficulty = "medium"
    if state.get("last_answer") is None:
        return {"finish": False, "difficulty": difficulty, "topic_hint": None, "instruction": None}
    if state["answered_count"] >= state["question_budget"] or state["elapsed_seconds"] >= state["duration_seconds"]:
        return {"finish": True}

    answer = state["last_answer"] or ""
    words = re.findall(r"\b\w+\b", answer.lower())
    concepts = state.get("expected_concepts", [])
    coverage = sum(concept.lower() in answer.lower() for concept in concepts) / max(1, len(concepts))
    followups = state.get("followups", 0)
    levels = ["easy", "medium", "hard"]
    current = levels.index(difficulty)
    if (len(words) < 20 or coverage == 0) and followups < 1:
        return {
            "finish": False,
            "difficulty": levels[max(0, current - 1)] if state.get("adaptive_enabled") else difficulty,
            "topic_hint": state.get("current_topic"),
            "instruction": "Ask one simpler clarification based on the last answer.",
        }
    if 20 <= len(words) < 40 and followups < 2:
        return {
            "finish": False,
            "difficulty": difficulty,
            "topic_hint": state.get("current_topic"),
            "instruction": "Probe one specific detail from the last answer.",
        }
    return {
        "finish": False,
        "difficulty": (
            levels[min(2, current + 1)]
            if state.get("adaptive_enabled") and coverage >= 0.7 and len(words) >= 40
            else difficulty
        ),
        "topic_hint": None,
        "instruction": "Move to a different relevant topic.",
    }


def build_interview_graph(generate: Callable[[QuestionRequest], QuestionResult]):
    graph = StateGraph(InterviewState)

    def adaptive_router(state: InterviewState) -> InterviewState:
        return {"decision": route_answer(state)}

    def interviewer(state: InterviewState) -> InterviewState:
        decision = state["decision"]
        result = generate(
            QuestionRequest(
                role=state["role"],
                mode=state["mode"],
                difficulty=decision["difficulty"],
                candidate_context=state.get("candidate_context", ""),
                previous_questions=state.get("previous_questions", []),
                last_answer=state.get("last_answer"),
                topic_hint=decision.get("topic_hint"),
                follow_up_instruction=decision.get("instruction"),
                allow_cloud_processing=state.get("allow_cloud_processing", False),
            )
        )
        return {"next_question": result.question.model_dump(), "model": result.model}

    graph.add_node("adaptive_router", adaptive_router)
    graph.add_node("interviewer", interviewer)
    graph.add_edge(START, "adaptive_router")
    graph.add_conditional_edges(
        "adaptive_router",
        lambda state: "finish" if state["decision"]["finish"] else "ask",
        {"finish": END, "ask": "interviewer"},
    )
    graph.add_edge("interviewer", END)
    return graph.compile()
