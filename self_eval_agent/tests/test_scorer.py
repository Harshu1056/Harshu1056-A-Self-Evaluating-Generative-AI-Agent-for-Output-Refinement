import json

from utils.scorer import SCORE_FIELDS, parse_critique_json


def critique_payload(**overrides):
    payload = {
        "accuracy_score": 8,
        "consistency_score": 8,
        "completeness_score": 8,
        "clarity_score": 8,
        "hallucination_score": 8,
        "overall_score": 8,
        "refinement_needed": False,
        "issues_found": [],
        "suggestions": [],
    }
    payload.update(overrides)
    return json.dumps(payload)


def assert_fallback(critique):
    assert critique.overall_score == 5.0
    assert critique.refinement_needed is True
    assert all(getattr(critique, field) == 5.0 for field in SCORE_FIELDS)


def test_valid_json_is_parsed_and_recomputed():
    critique = parse_critique_json(
        critique_payload(
            accuracy_score=8,
            consistency_score=9,
            completeness_score=7,
            clarity_score=8,
            hallucination_score=9,
            overall_score=0,
        )
    )

    assert critique.overall_score == 8.2
    assert critique.refinement_needed is False


def test_consistent_zero_to_hundred_scores_are_rescaled():
    critique = parse_critique_json(
        critique_payload(
            accuracy_score=80,
            consistency_score=90,
            completeness_score=70,
            clarity_score=80,
            hallucination_score=90,
            overall_score=82,
        )
    )

    assert critique.overall_score == 8.2
    assert critique.accuracy_score == 8.0


def test_out_of_range_scores_fall_back():
    assert_fallback(parse_critique_json(critique_payload(accuracy_score=101)))


def test_null_score_falls_back():
    assert_fallback(parse_critique_json(critique_payload(clarity_score=None)))


def test_missing_dimension_score_falls_back():
    payload = json.loads(critique_payload())
    del payload["hallucination_score"]
    assert_fallback(parse_critique_json(json.dumps(payload)))


def test_prose_only_output_falls_back():
    assert_fallback(parse_critique_json("The answer could be clearer and needs improvement."))
