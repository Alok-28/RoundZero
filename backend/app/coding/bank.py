"""The verified problem bank and profile-based selection.

Problems are curated, not generated: model-written test cases are too often wrong to grade against.
Selection is deterministic for a given seed so tests and retries are reproducible.
"""

import json
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from app.schemas.coding import Problem

Difficulty = Literal["easy", "medium", "hard"]

# Role words that make some topics more relevant, on top of tag matches against the resume and JD.
ROLE_TOPICS: dict[str, tuple[str, ...]] = {
    "backend": ("Graphs", "Heaps", "Intervals", "Linked lists", "Arrays & hashing"),
    "frontend": ("Stacks", "Trees", "Two pointers", "Arrays & hashing"),
    "full stack": ("Arrays & hashing", "Stacks", "Trees", "Graphs"),
    "data": ("Arrays & hashing", "Heaps", "Sliding window", "Dynamic programming"),
    "analyst": ("Arrays & hashing", "Sliding window", "Heaps"),
    "machine learning": ("Dynamic programming", "Graphs", "Arrays & hashing", "Heaps"),
    "ml": ("Dynamic programming", "Graphs", "Arrays & hashing", "Heaps"),
    "ai": ("Dynamic programming", "Graphs", "Arrays & hashing"),
    "devops": ("Graphs", "Intervals", "Sliding window"),
    "sde": ("Arrays & hashing", "Trees", "Graphs", "Dynamic programming", "Binary search"),
    "software": ("Arrays & hashing", "Trees", "Graphs", "Dynamic programming", "Binary search"),
}


@lru_cache
def problems() -> tuple[Problem, ...]:
    raw = json.loads((Path(__file__).parent / "problems.json").read_text(encoding="utf-8"))
    return tuple(Problem.model_validate(item) for item in raw)


def get_problem(problem_id: str) -> Problem | None:
    return next((item for item in problems() if item.id == problem_id), None)


def _words(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9+#]+", " ", text.casefold()) + " "


def relevance(problem: Problem, role: str, context: str, weak_topics: set[str], practised_topics: set[str]) -> float:
    """Higher is more relevant. Profile tag matches, role focus, weak topics and unpractised topics."""
    haystack = _words(f"{role} {context}")
    score = sum(1.5 for tag in problem.tags if f" {tag.casefold()} " in haystack)
    role_text = _words(role)
    for word, topics in ROLE_TOPICS.items():
        if f" {word} " in role_text and problem.topic in topics:
            score += 2
    if problem.topic in weak_topics:
        score += 3
    elif problem.topic not in practised_topics:
        score += 1
    return score


def select_problem(
    *, role: str, context: str, difficulty: Difficulty, exclude: set[str], weak_topics: set[str],
    practised_topics: set[str], avoid_topics: set[str], seed: int,
) -> Problem:
    rng = random.Random(seed)
    pool = [item for item in problems() if item.difficulty == difficulty]
    fresh = [item for item in pool if item.id not in exclude] or pool
    ranked = sorted(
        fresh,
        key=lambda item: (
            relevance(item, role, context, weak_topics, practised_topics)
            - (2.5 if item.topic in avoid_topics else 0)
            + rng.random() * 1.5
        ),
        reverse=True,
    )
    return ranked[0]


def next_difficulty(current: Difficulty, passed: int, total: int, hints_used: int) -> Difficulty:
    """Adaptive step for the next problem: clean solves go up, weak attempts come down."""
    order: list[Difficulty] = ["easy", "medium", "hard"]
    index = order.index(current)
    if passed == total and hints_used <= 1:
        index = min(index + 1, 2)
    elif passed * 2 < total:
        index = max(index - 1, 0)
    return order[index]
