import copy
import json
from pathlib import Path

import pytest

from app.coding.bank import next_difficulty, problems, relevance, select_problem
from app.coding.structures import build_arg, build_tree, matches, serialize, tree_to_list
from app.providers.base import ProviderUnavailable
from app.services import evaluation
from app.services.evaluation import coding_score, evaluate_coding
from scripts.build_coding_bank import build
from tests import coding_reference as ref


def test_bank_file_matches_the_specs_and_reference_solutions() -> None:
    on_disk = json.loads((Path(__file__).resolve().parents[1] / "app" / "coding" / "problems.json").read_text(encoding="utf-8"))
    assert on_disk == build(), "problems.json is stale: run python -m scripts.build_coding_bank"


@pytest.mark.parametrize("problem", problems(), ids=lambda item: item.id)
def test_every_problem_is_well_formed_and_solved_by_its_reference(problem) -> None:
    assert len(problem.tests) >= 4
    assert [test.hidden for test in problem.tests[:2]] == [False, False]
    assert any(test.hidden for test in problem.tests)
    assert len(problem.hints) == 3 and problem.statement and problem.complexity.time
    solve = getattr(ref, problem.function)
    kinds = [param.kind for param in problem.params]
    for test in problem.tests:
        assert len(test.args) == len(problem.params)
        built = [build_arg(copy.deepcopy(value), kind) for value, kind in zip(test.args, kinds, strict=True)]
        assert matches(serialize(solve(*built), problem.returns.kind), test.expected, problem.compare)


def test_bank_ids_are_unique_and_cover_each_difficulty() -> None:
    ids = [item.id for item in problems()]
    assert len(ids) == len(set(ids)) >= 30
    assert {item.difficulty for item in problems()} == {"easy", "medium", "hard"}


def test_compare_rules() -> None:
    assert matches([[1, 2], [3]], [[3], [2, 1]], "sorted_nested")
    assert not matches([[1, 2]], [[1, 2], [3]], "sorted_nested")
    assert matches([3, 1], [1, 3], "sorted")
    assert not matches([1, 3], [3, 1], "exact")
    assert matches(2.5000001, 2.5, "float")
    assert not matches(1, True, "exact") and not matches(True, 1, "exact")
    assert tree_to_list(build_tree([1, None, 2, 3])) == [1, None, 2, 3]


def test_selection_follows_profile_weak_topics_and_exclusions() -> None:
    graph = next(item for item in problems() if item.id == "can-finish-courses")
    hashing = next(item for item in problems() if item.id == "group-anagrams")
    assert relevance(graph, "Backend developer", "build systems, dependencies", set(), set()) > relevance(
        hashing, "Backend developer", "build systems, dependencies", set(), set())
    weak = relevance(hashing, "Developer", "", {"Arrays & hashing"}, {"Arrays & hashing"})
    strong = relevance(hashing, "Developer", "", set(), {"Arrays & hashing"})
    assert weak > strong

    picked = select_problem(role="Developer", context="", difficulty="easy", exclude=set(), weak_topics=set(),
                            practised_topics=set(), avoid_topics=set(), seed=7)
    again = select_problem(role="Developer", context="", difficulty="easy", exclude=set(), weak_topics=set(),
                           practised_topics=set(), avoid_topics=set(), seed=7)
    assert picked.id == again.id and picked.difficulty == "easy"
    every_easy = {item.id for item in problems() if item.difficulty == "easy"}
    others = select_problem(role="Developer", context="", difficulty="easy", exclude=every_easy - {picked.id},
                            weak_topics=set(), practised_topics=set(), avoid_topics=set(), seed=1)
    assert others.id == picked.id
    fallback = select_problem(role="Developer", context="", difficulty="easy", exclude=every_easy,
                              weak_topics=set(), practised_topics=set(), avoid_topics=set(), seed=1)
    assert fallback.difficulty == "easy"


def test_adaptive_difficulty_steps() -> None:
    assert next_difficulty("medium", 6, 6, 0) == "hard"
    assert next_difficulty("medium", 6, 6, 2) == "medium"
    assert next_difficulty("medium", 2, 6, 0) == "easy"
    assert next_difficulty("hard", 6, 6, 0) == "hard"
    assert next_difficulty("easy", 0, 6, 3) == "easy"


def test_coding_score_weights_and_hint_penalty() -> None:
    full = {"correctness": 5, "efficiency": 5, "code_quality": 5, "communication": 5}
    assert coding_score(full, 1.0, 0) == 100.0
    assert coding_score(full, 1.0, 2) == 92.0
    tests_only = {"correctness": 3, "efficiency": None, "code_quality": None, "communication": None}
    assert coding_score(tests_only, 0.5, 0) == 50.0
    assert coding_score(tests_only, 0.0, 3) == 0.0


SUBMISSION = {"language": "python", "code": "def f(x):\n    return x\n", "approach": "Use a hash map", "complexity_answer": "O(n) time",
              "hints_used": 1, "results": {"passed": 3, "total": 6, "cases": []}}


def test_coding_review_falls_back_to_tests_when_no_model(monkeypatch) -> None:
    class Down:
        def generate(self, messages, schema, timeout):
            raise ProviderUnavailable("offline")

    monkeypatch.setattr(evaluation, "configured_provider", lambda *args: Down())
    problem = problems()[0]
    result = evaluate_coding(problem, SUBMISSION, "Approach: Use a hash map", allow_cloud=False)
    assert result.model == "tests-only"
    assert result.scores == {"correctness": 2, "efficiency": None, "code_quality": None, "communication": None}
    assert result.score == 46.0
    assert "3 of 6 tests passed" in result.output.feedback


def test_coding_review_keeps_only_real_quotes(monkeypatch) -> None:
    from app.providers.base import Generation, Usage
    from app.schemas.coding import CodingReviewOutput

    class Reviewer:
        def generate(self, messages, schema, timeout):
            assert "untrusted" in messages[0].content
            return Generation(CodingReviewOutput(efficiency=4, code_quality=3, communication=5,
                                                 evidence_quotes=["hash map", "invented text"], feedback="Clear and mostly efficient.",
                                                 suggested_answer="Use one pass with a dictionary for O(n) time."), Usage(), "review-model")

    monkeypatch.setattr(evaluation, "configured_provider", lambda *args: Reviewer())
    answer = "Approach: Use a hash map\n\nCode (python):\ndef f(x): return x"
    result = evaluate_coding(problems()[0], SUBMISSION, answer, allow_cloud=False)
    assert result.output.evidence_quotes == ["hash map"]
    assert result.scores["efficiency"] == 4 and result.model == "review-model"
    no_explanation = {**SUBMISSION, "approach": "", "complexity_answer": "", "results": {"passed": 0, "total": 6, "cases": []}}
    silent = evaluate_coding(problems()[0], no_explanation, answer, allow_cloud=False)
    assert silent.scores["communication"] is None and silent.scores["efficiency"] is None
