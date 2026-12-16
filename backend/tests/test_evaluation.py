from uuid import uuid4

import pytest

from app.providers.base import ProviderOutputError
from app.schemas.report import EvaluationOutput
from app.services.evaluation import validate_evidence, weighted_score


def sample(**changes) -> EvaluationOutput:
    return EvaluationOutput.model_validate({
        "accuracy": 4, "relevance": 3, "completeness": 5, "clarity": 4,
        "star": 2, "specificity": 3, "evidence_quotes": ["I used SQL"],
        "feedback": "Explain the query plan in more detail.",
        "suggested_answer": "Inspect the plan and compare query timings.",
        **changes,
    })


def test_technical_weighted_score_and_missing_source() -> None:
    value = sample(accuracy=5)
    assert weighted_score(value, "technical", True)[0] == 88.0
    score, dimensions = weighted_score(value, "technical", False)
    assert dimensions["accuracy"] is None
    assert score == 80.0


def test_hr_score_and_unassessable_answer() -> None:
    score, _ = weighted_score(sample(), "hr", False)
    assert score == 57.0
    empty = sample(accuracy=None, relevance=None, completeness=None, clarity=None, star=None, specificity=None)
    assert weighted_score(empty, "hr", False)[0] is None
    no_quote_score, no_quote_dimensions = weighted_score(sample(evidence_quotes=[]), "technical", True)
    assert no_quote_score is None
    assert all(value is None for value in no_quote_dimensions.values())


def test_evidence_must_match_answer_and_retrieved_ids() -> None:
    valid = sample(source_ids=[])
    validate_evidence(valid, "I used SQL to inspect the plan.", [])
    with pytest.raises(ProviderOutputError):
        validate_evidence(sample(evidence_quotes=["I invented data"]), "I used SQL", [])
    with pytest.raises(ProviderOutputError):
        validate_evidence(sample(source_ids=[uuid4()]), "I used SQL", [])
